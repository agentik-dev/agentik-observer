"""The guard (observer-r1 sections 3.8 and 6, criteria 4 and 5)."""
import os
import re
import tempfile
import unittest
from unittest import mock

from observer import guard

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, "observer")

# `open(` with a mode that writes: w, a, x or +
WRITE_OPEN = re.compile(r"""open\([^)]*?["'][rbt]*[wax+][rwabxt+]*["']""")
# the tokens of a write or a child, allowed in guard.py alone
GUARD_ONLY = ("subprocess", "os.replace", "os.rename", "os.makedirs", "os.mkdir",
              "os.remove", "os.unlink", "os.fdopen", "tempfile", ".write_text(",
              ".write_bytes(", "shutil.copy", "shutil.move", "shutil.rmtree")
# the tokens of a signal or a shell, allowed nowhere
NOWHERE = ("os.kill", "os.killpg", "import signal", "os.system", "os.popen", "os.exec",
           "os.spawn", "import pty", "shell=True")


def sources():
    for name in sorted(os.listdir(PACKAGE)):
        if name.endswith(".py"):
            with open(os.path.join(PACKAGE, name), encoding="utf-8") as fh:
                yield name, fh.read()


class TestSourceGrep(unittest.TestCase):
    def test_subprocess_in_guard_alone(self):
        found = {name for name, text in sources() if "subprocess" in text}
        self.assertEqual(found, {"guard.py"})

    def test_write_open_and_replace_in_guard_alone(self):
        writers = {name for name, text in sources() if WRITE_OPEN.search(text)}
        replacers = {name for name, text in sources() if "os.replace" in text}
        self.assertLessEqual(writers, {"guard.py"})
        self.assertEqual(replacers, {"guard.py"})

    def test_write_and_child_tokens_in_guard_alone(self):
        for token in GUARD_ONLY:
            found = {name for name, text in sources() if token in text}
            self.assertLessEqual(found, {"guard.py"}, token)

    def test_no_signal_no_shell_anywhere(self):
        for token in NOWHERE:
            found = {name for name, text in sources() if token in text}
            self.assertEqual(found, set(), token)

    def test_the_pattern_sees_a_write_mode(self):
        self.assertTrue(WRITE_OPEN.search('open(path, "w")'))
        self.assertTrue(WRITE_OPEN.search("open(path, mode='ab')"))
        self.assertTrue(WRITE_OPEN.search('open(path, "r+")'))
        self.assertFalse(WRITE_OPEN.search('open(path, "rb")'))


class TestRun(unittest.TestCase):
    REFUSED = (
        ["claude"],
        ["claude", "-p", "hello"],
        ["git", "push"],
        ["git", "status"],
        ["git", "status", "--porcelain"],
        ["git", "--no-optional-locks", "status"],
        ["git", "-c", "core.fsmonitor=x", "--no-optional-locks", "status", "--porcelain"],
        ["git", "worktree", "add", "elsewhere"],
        ["git", "log", "--output=elsewhere"],
        ["git", "log", "-p"],
        ["git", "commit", "-m", "x"],
        ["git"],
        ["agentik-agents", "fanout"],
        ["agentik-agents"],
        ["tmux", "ls"],
        ["kill", "-9", "1"],
        ["/bin/ps"],
        "ps -ax",
        [],
    )

    def test_refuses_and_starts_nothing(self):
        with mock.patch.object(guard.subprocess, "run", side_effect=AssertionError("started")):
            for argv in self.REFUSED:
                with self.assertRaises(guard.GuardError, msg=repr(argv)):
                    guard.run(argv)

    def test_allows_the_reads_the_design_names(self):
        for argv in (["ps", "-axo", "pid,ppid,etime,command"],
                     ["git", "-C", "repo", "log", "--since=2026-10-16T11:00", "--format=%h%x09%s", "main"],
                     ["git", "-C", "repo", "--no-optional-locks", "status", "--porcelain"],
                     ["git", "-C", "repo", "worktree", "list", "--porcelain"],
                     ["git", "-C", "repo", "rev-parse", "--show-toplevel"],
                     ["git", "log", "-n", "5", "-3", "main"],
                     ["agentik-agents", "status", "--json", "--since", "30m"]):
            self.assertEqual(guard.check(argv), argv)

    def test_runs_ps_for_real(self):
        result = guard.run(["ps", "-axo", "pid,command"])
        self.assertEqual(result.code, 0, result.err)
        self.assertIn("PID", result.out.splitlines()[0])

    def test_runs_git_status_for_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = guard.run(["git", "-C", tmp, "--no-optional-locks", "status", "--porcelain"])
        self.assertIsInstance(result, guard.Result)
        self.assertIsInstance(result.code, int)

    def test_a_missing_program_is_127(self):
        with mock.patch.dict(os.environ, {"PATH": tempfile.gettempdir()}):
            result = guard.run(["agentik-agents", "status"])
        self.assertEqual(result.code, 127)


class TestWrite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = os.path.join(self.tmp.name, "state")
        self.outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(self.state)
        os.makedirs(self.outside)
        env = mock.patch.dict(os.environ, {"AGENTIK_OBSERVER_STATE": self.state})
        env.start()
        self.addCleanup(env.stop)

    def test_refuses_a_path_outside_the_root(self):
        for path in (os.path.join(self.outside, "x.json"),
                     os.path.join(self.state, "..", "outside", "x.json"),
                     self.state):
            with self.assertRaises(guard.GuardError, msg=path):
                guard.write(path, "x")
        self.assertEqual(os.listdir(self.outside), [])

    def test_refuses_a_symlink_escape(self):
        os.symlink(self.outside, os.path.join(self.state, "folder"))
        os.symlink(os.path.join(self.outside, "f.json"), os.path.join(self.state, "f.json"))
        with self.assertRaises(guard.GuardError):
            guard.write(os.path.join(self.state, "folder", "x.json"), "x")
        with self.assertRaises(guard.GuardError):
            guard.write(os.path.join(self.state, "f.json"), "x")
        with self.assertRaises(guard.GuardError):
            guard.make_dir(os.path.join(self.state, "folder", "deeper"))
        self.assertEqual(os.listdir(self.outside), [])

    def test_writes_inside_atomically(self):
        target = os.path.join(self.state, "reports", "2026-10-16.md")
        moves = []
        real_replace = os.replace

        def replace(src, dst):
            moves.append((src, dst))
            return real_replace(src, dst)

        with mock.patch.object(guard.os, "replace", side_effect=replace):
            guard.write(target, "first\n")
            guard.write(target, "second\n")
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "second\n")
        self.assertEqual(len(moves), 2)
        for src, dst in moves:
            self.assertEqual(os.path.dirname(src), os.path.dirname(dst))
            self.assertNotEqual(src, dst)
        self.assertEqual(os.listdir(os.path.dirname(target)), ["2026-10-16.md"])

    def test_a_failed_write_leaves_the_old_file_and_no_temp(self):
        target = os.path.join(self.state, "last-look.json")
        guard.write(target, "old")
        with mock.patch.object(guard.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                guard.write(target, "new")
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "old")
        self.assertEqual(os.listdir(self.state), ["last-look.json"])

    def test_state_root_creates_the_root(self):
        fresh = os.path.join(self.tmp.name, "fresh", "agentik-observer")
        with mock.patch.dict(os.environ, {"AGENTIK_OBSERVER_STATE": fresh}):
            self.assertEqual(guard.state_root(), fresh)
        self.assertTrue(os.path.isdir(fresh))


class TestReadTail(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _file(self, size):
        path = os.path.join(self.tmp.name, "transcript.jsonl")
        line, n, lines = 0, 0, []
        while n < size:
            text = '{"type": "assistant", "n": %07d}\n' % line
            lines.append(text.rstrip("\n"))
            n += len(text)
            line += 1
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        return path, lines

    def test_reads_at_most_64_kib_of_a_1_mib_file(self):
        path, lines = self._file(1024 * 1024)
        self.assertGreaterEqual(os.path.getsize(path), 1024 * 1024)
        counted = []
        real_open = guard._open

        class Counting:
            def __init__(self, fh):
                self._fh = fh

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self._fh.close()

            def read(self, n=-1):
                data = self._fh.read(n)
                counted.append(len(data))
                return data

            def seek(self, *args):
                return self._fh.seek(*args)

            def tell(self):
                return self._fh.tell()

            def __getattr__(self, name):
                raise AssertionError("read_tail used %s, which the counter does not see" % name)

        def opener(*args, **kwargs):
            return Counting(real_open(*args, **kwargs))

        with mock.patch.object(guard, "_open", side_effect=opener):
            tail = guard.read_tail(path)
        self.assertLessEqual(sum(counted), 65536)
        self.assertGreater(sum(counted), 0)
        self.assertEqual(tail[-1], lines[-1])
        self.assertIn(tail[0], lines)

    def test_a_small_file_keeps_its_first_line(self):
        path, lines = self._file(500)
        self.assertEqual(guard.read_tail(path), lines)


if __name__ == "__main__":
    unittest.main()
