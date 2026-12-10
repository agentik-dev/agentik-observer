"""Auggie sessions in the observer (packet au1b-auggie-sight).

R1: `sources` finds live `auggie` processes, the bare binary and the Node launcher form
(`node <path>/auggie ...`), excluding `--help`, `--version`, `login`, `logout` and `mcp`;
reads the harness's meter under `$XDG_STATE_HOME/agentik-harness/statusline/`; and binds an
unbound `auggie` pid by its `lsof` cwd only under `allow_lsof`.
R2: the `auggie` badge in `status`, `watch`, `report` and `inspect`, its hosts line, and the
optional `auggie-usage.json` quota row. Every process list here is a fixture: no test reads
this machine's processes.
"""
import json
import os
import re
import unittest
from unittest import mock

from observer import guard, roots, sources, verdict
from tests import kit

NOW = sources.parse_iso("2026-10-16T12:00:00Z")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
HEAD = "  PID  PPID     ELAPSED COMMAND"


def strip_ansi(text):
    return ANSI.sub("", text)


def harness_meter(sid, workspace, updated_at_epoch, **fields):
    """The document agentik-harness's `_build_auggie_state` writes, its keys alone."""
    doc = {
        "session_id": sid,
        "host": "auggie",
        "workspace": workspace,
        "model": "Claude Opus 5.5",
        "estimated_tokens": 42000,
        "ceiling_tokens": 140000,
        "mark": "OK",
        "band": "steady",
        "updated_at_epoch": round(updated_at_epoch, 3),
    }
    doc.update(fields)
    return doc


class AuggieCase(kit.FixtureCase):
    def setUp(self):
        super().setUp()
        self.alpha = os.path.join(self.repos, "alpha")
        self.beacon = os.path.join(self.repos, "beacon")
        self.calls = []

    def put_meter(self, harness_root, safe_sid, doc):
        sdir = os.path.join(harness_root, "statusline")
        os.makedirs(sdir, exist_ok=True)
        path = os.path.join(sdir, "auggie-%s.json" % safe_sid)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return path

    def fake_run(self, lsof_text=""):
        def run(argv, timeout=guard.TIMEOUT):
            self.calls.append(list(argv))
            if argv[0] == "lsof":
                return guard.Result(0, lsof_text, "")
            return guard.Result(127, "", "absent")
        return run

    def gather(self, ps_text, harness_root, allow_lsof=False, lsof_text="", ttys=None):
        with mock.patch.object(guard, "run", side_effect=self.fake_run(lsof_text)):
            return sources.gather(
                os.path.join(self.tmp, "no-session"), os.path.join(self.tmp, "no-relay"),
                ps_text, NOW, harness_root=harness_root, allow_lsof=allow_lsof,
                ps_ttys_map=ttys or {},
            )


class TestAuggieSources(AuggieCase):
    """R1."""

    def test_node_launcher_form_is_an_auggie_process(self):
        ps_text = "\n".join([
            HEAD,
            " 7101     1       05:00 node /opt/homebrew/bin/auggie --session-id aug-n --workspace %s -m m1" % self.alpha,
            " 7102     1       05:00 /usr/local/bin/node --no-warnings /usr/local/lib/node_modules/@augmentcode/auggie/cli.mjs",
            " 7103     1       00:05 node /opt/homebrew/bin/auggie --help",
            " 7104     1       00:05 node /opt/homebrew/bin/auggie --version",
            " 7105     1       00:05 node /opt/homebrew/bin/auggie login",
            " 7106     1       00:05 node /opt/homebrew/bin/auggie logout",
            " 7107     1       00:05 node /opt/homebrew/bin/auggie mcp serve",
            " 7108     1       00:05 node /srv/app/server.js --session-id aug-x",
            " 7109     1       00:05 node",
            " 7110     1       00:05 /bin/zsh -c node /opt/homebrew/bin/auggie --session-id aug-z",
            " 7111     1       00:05 /opt/homebrew/bin/auggie --print hello",
        ])
        rows = {r["pid"]: r for r in sources.processes(ps_text)}
        self.assertTrue(rows[7101]["auggie"])
        self.assertEqual(rows[7101]["sid"], "aug-n")
        self.assertEqual(rows[7101]["cwd"], self.alpha)
        self.assertEqual(rows[7101]["model"], "m1")
        self.assertTrue(rows[7102]["auggie"])
        self.assertIsNone(rows[7102]["sid"])
        for pid in (7103, 7104, 7105, 7106, 7107, 7108, 7109, 7110):
            self.assertFalse(rows[pid]["auggie"], pid)
        self.assertTrue(rows[7111]["auggie"])
        for row in rows.values():
            self.assertFalse(row["claude"], row["pid"])
            self.assertFalse(row["agy"], row["pid"])

    def test_meter_under_xdg_state_home_in_the_harness_shape(self):
        xdg = os.path.join(self.tmp, "xdg")
        env = dict(os.environ)
        env.pop("AGENTIK_HARNESS_STATE", None)
        env["XDG_STATE_HOME"] = xdg
        with mock.patch.dict(os.environ, env, clear=True):
            hroot = roots.harness_root()
        self.assertEqual(hroot, os.path.join(xdg, "agentik-harness"))
        # the harness names the file by the safe sid and keeps the raw one inside
        self.put_meter(hroot, "aug_7", harness_meter("aug:7", self.alpha, NOW - 30))
        ps_text = "\n".join([HEAD, " 7201     1       05:00 node /opt/homebrew/bin/auggie --session-id aug:7"])
        sessions, _meta = self.gather(ps_text, hroot, ttys={7201: "ttys004"})
        by_sid = {s["sid"]: s for s in sessions}
        s = by_sid["aug:7"]
        self.assertEqual(s["host"], "auggie")
        self.assertEqual(s["process"]["pid"], 7201)
        self.assertEqual(s["meter"]["estimated_tokens"], 42000)
        self.assertEqual(s["meter"]["mark"], "OK")
        self.assertEqual(verdict.decide(s, NOW).name, "busy")

    def test_unbound_pid_bound_by_lsof_cwd_only_under_allow_lsof(self):
        hroot = os.path.join(self.tmp, "harness")
        self.put_meter(hroot, "aug-b", harness_meter("aug-b", self.beacon, NOW - 60))
        ps_text = "\n".join([HEAD, " 7301     1       10:00 node /opt/homebrew/bin/auggie"])
        lsof_text = "p7301\nfcwd\nn%s\n" % self.beacon

        sessions, meta = self.gather(ps_text, hroot, allow_lsof=False, lsof_text=lsof_text)
        self.assertFalse([c for c in self.calls if c[0] == "lsof"])
        by_sid = {s["sid"]: s for s in sessions}
        self.assertIsNone(by_sid["aug-b"].get("process"))
        self.assertEqual(meta["anonymous_auggies"], 1)

        self.calls[:] = []
        sessions, meta = self.gather(ps_text, hroot, allow_lsof=True, lsof_text=lsof_text)
        lsofs = [c for c in self.calls if c[0] == "lsof"]
        self.assertEqual(len(lsofs), 1)
        self.assertIn("7301", " ".join(lsofs[0]))
        by_sid = {s["sid"]: s for s in sessions}
        self.assertEqual(by_sid["aug-b"]["process"]["pid"], 7301)
        self.assertEqual(meta["anonymous_auggies"], 0)


if __name__ == "__main__":
    unittest.main()
