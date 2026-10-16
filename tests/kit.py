"""The fixture kit: the fixture tree, copied to a temporary folder per test.

`FixtureCase.setUp` copies `tests/fixtures/` to a temporary folder, maps the
`/opt/work` prefix in the state files to the copy's `repos/`, sets the mtimes
`sessions.json` lists, makes `repos/alpha` and `repos/beacon` git repositories
with a dated history (once per run, in a template the tests copy), writes a fake `agentik-agents` that prints
`agents-status.json` on a PATH of its own, points the three state roots at the
copy (the observer's own at an empty folder there), and runs on UTC. Nothing
reads or writes the live state under ~/.local/state.
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest import mock

from observer import cli, sources, verdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures")
with open(os.path.join(FIXTURES, "sessions.json"), encoding="utf-8") as _fh:
    MAP = json.load(_fh)
NOW = MAP["now_epoch"]
NOW_ISO = MAP["now"]
PREFIX = "/opt/work"
GIT = shutil.which("git") or "/usr/bin/git"
# (repo, committed at, subject); the commits are made at test time
HISTORY = (("alpha", "2026-10-16T10:30:00+00:00", "act 2, the schema map"),
           ("alpha", "2026-10-16T11:45:00+00:00", "act 3, the importer's dry run over the sample set"),
           ("beacon", "2026-10-16T11:15:00+00:00", "act 4, serve merged; the plan rebuilt from main"))


def sid(label):
    return MAP["sessions"][label]["sid"]


def label_of(sid_):
    for name, row in MAP["sessions"].items():
        if row["sid"] == sid_:
            return name
    return None


def _git(repo, *args, when=None):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    subprocess.run([GIT, "-C", repo, "-c", "user.name=fixture", "-c", "user.email=fixture",
                    "-c", "commit.gpgsign=false"] + list(args),
                   check=True, capture_output=True, env=env, timeout=30)


_TEMPLATE = []


def template():
    """The fixture tree with its two repos made git repositories, built once per run.

    Its state files keep the `/opt/work` prefix; each test maps it in its own copy.
    """
    if _TEMPLATE:
        return _TEMPLATE[0]
    folder = tempfile.mkdtemp(prefix="observer-template-")
    atexit.register(shutil.rmtree, folder, True)
    base = os.path.join(folder, "f")
    shutil.copytree(FIXTURES, base, copy_function=shutil.copyfile)
    repos = os.path.join(base, "repos")
    for repo in ("alpha", "beacon"):
        _git(os.path.join(repos, repo), "init", "-q", "--template=")
    for repo, when, subject in HISTORY:
        path = os.path.join(repos, repo)
        with open(os.path.join(path, "log.txt"), "a", encoding="utf-8") as fh:
            fh.write(subject + "\n")
        _git(path, "add", "-A")
        _git(path, "commit", "-q", "-m", subject, when=when)
    _TEMPLATE.append(base)
    return base


def call(*argv):
    """Run the CLI in process: (code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(argv))
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    return code, out.getvalue(), err.getvalue()


class FixtureCase(unittest.TestCase):
    RELAY = "relay"      # or "relay-stopped"
    TAIL = False         # put the transcript tail at the nostamps session's path
    AGENTS = True        # a fake agentik-agents on PATH

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="observer-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.base = os.path.join(self.tmp, "f")
        shutil.copytree(template(), self.base, symlinks=True, copy_function=shutil.copyfile)
        self.repos = os.path.join(self.base, "repos")
        self._map_prefix()
        for rel, when in MAP["mtimes"].items():
            at = sources.parse_iso(when)
            os.utime(os.path.join(self.base, rel), (at, at))
        if self.TAIL:
            self.put_tail()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        if self.AGENTS:
            self.fake_agents()
        self.observer_state = os.path.join(self.tmp, "observer")
        self.session_root = os.path.join(self.base, "state", "session")
        self.relay_root = os.path.join(self.base, "state", self.RELAY)
        self.addCleanup(time.tzset)
        env = mock.patch.dict(os.environ, {
            "AGENTIK_SESSION_STATE": self.session_root,
            "AGENTIK_RELAY_STATE": self.relay_root,
            "AGENTIK_OBSERVER_STATE": self.observer_state,
            "PATH": os.pathsep.join([self.bin, os.path.dirname(GIT), "/usr/bin", "/bin"]),
            "TZ": "UTC",
        })
        env.start()
        self.addCleanup(env.stop)
        time.tzset()
        self.ps_path = os.path.join(self.base, "ps.txt")
        with open(self.ps_path, encoding="utf-8") as fh:
            self.ps_text = fh.read()

    def _map_prefix(self):
        state = os.path.join(self.base, "state")
        for folder, _dirs, files in os.walk(state):
            for name in files:
                if not name.endswith((".json", ".jsonl")):
                    continue
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                if PREFIX in text:
                    stat = os.stat(path)
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(text.replace(PREFIX, self.repos))
                    os.utime(path, (stat.st_atime, stat.st_mtime))

    def put_tail(self):
        target = os.path.join(self.repos, ".claude", "projects", "-opt-work-beacon", sid("nostamps") + ".jsonl")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy(os.path.join(FIXTURES, "transcript-tail.jsonl"), target)
        return target

    def fake_agents(self):
        path = os.path.join(self.bin, "agentik-agents")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\n/bin/cat '%s'\n" % os.path.join(FIXTURES, "agents-status.json"))
        os.chmod(path, 0o755)
        return path

    def session_dir(self, label):
        return os.path.join(self.session_root, "sessions", sid(label))

    def gather(self, ps_text=None, agents=None):
        sessions, meta = sources.gather(self.session_root, self.relay_root,
                                        self.ps_text if ps_text is None else ps_text, NOW, agents=agents)
        return {s["sid"]: s for s in sessions}, meta

    def decide(self, label, ps_text=None, mutate=None):
        sessions, _meta = self.gather(ps_text)
        session = sessions[sid(label)]
        if mutate:
            mutate(session)
        return verdict.decide(session, NOW)

    def cli(self, *argv):
        return call(*argv)

    def hooks(self):
        return ["--ps", self.ps_path, "--now", NOW_ISO]
