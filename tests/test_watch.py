"""watch: status on a loop, the record its log (observer-r1 sections 3.6 and 3.7; slice 2 ruling 8).

Each test runs the verb in process with `--ticks` and `watch.sleep` patched; a
mutation between two reads happens in the patched sleep, on the fixture copy.
"""
import contextlib
import io
import json
import os
import unittest
from unittest import mock

from observer import cli, verdict, watch
from tests import kit


class Terminal(io.StringIO):
    def isatty(self):
        return True


class TestWatch(kit.FixtureCase):
    def watch(self, *argv, between=None, ticks=2):
        """Run `watch --ticks N` with the fixture hooks; `between`, one step or a list, runs at the sleeps."""
        calls = []

        steps = between if isinstance(between, (list, tuple)) else [between] if between else []

        def fake_sleep(seconds):
            calls.append(seconds)
            if len(calls) <= len(steps):
                steps[len(calls) - 1]()

        with mock.patch.object(watch, "sleep", side_effect=fake_sleep):
            code, out, err = self.cli("watch", "--ticks", str(ticks), *(list(argv) + self.hooks()))
        return code, out, err, calls

    def lines(self):
        path = os.path.join(self.observer_state, "record.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh]

    def baseline(self):
        sessions = [line for line in self.lines() if line["kind"] == "session"]
        tools = [line for line in self.lines() if line["kind"] == "tool"]
        return sessions, tools

    def test_the_ticks_stop_and_the_clock_advances(self):
        code, out, err, calls = self.watch("--every", "60", ticks=3)
        self.assertEqual(code, 0, err)
        self.assertEqual(calls, [60, 60])
        for n in range(3):
            self.assertIn("watch: every 60 s; read %d at %s;" % (n + 1, verdict.hhmm(kit.NOW + 60 * n)), out)
        self.assertEqual(out.count("status: 13 live of 15 known"), 3)

    def test_the_first_read_is_the_baseline(self):
        code, out, err, calls = self.watch(ticks=1)
        self.assertEqual(code, 0, err)
        self.assertEqual(calls, [])
        sessions, tools = self.baseline()
        self.assertEqual((len(sessions), len(tools)), (13, 1))
        self.assertIn("read 1 at 12:00; 14 changes recorded; Ctrl-C stops", out)
        self.assertFalse(os.path.exists(os.path.join(self.observer_state, "last-look.json")))

    def test_a_second_read_with_nothing_changed_appends_nothing(self):
        code, out, err, _calls = self.watch()
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.lines()), 14)
        self.assertIn("watch: every 300 s; read 2 at 12:05; 0 changes recorded", out)

    def test_a_verdict_change_appends_that_sessions_line_only(self):
        def limit():
            with open(os.path.join(self.session_dir("busy"), "limited.json"), "w", encoding="utf-8") as fh:
                json.dump({"at": kit.NOW + 60, "error": "rate_limit"}, fh)

        code, out, err, _calls = self.watch(between=limit)
        self.assertEqual(code, 0, err)
        added = self.lines()[14:]
        self.assertEqual([(a["session"]["sid"], a["verdict"]) for a in added], [(kit.sid("busy"), "limited")])
        self.assertIn("read 2 at 12:05; 1 change recorded", out)

    def test_a_busy_session_whose_newest_stamp_moves_appends_nothing(self):
        def stamp(name, value):
            def step():
                with open(os.path.join(self.session_dir("busy"), name), "w", encoding="utf-8") as fh:
                    json.dump(value, fh)
            return step

        code, out, err, _calls = self.watch("--every", "120",
                                            between=[stamp("turn-ended.json", {"at": kit.NOW + 100}),
                                                     stamp("activity.json", {"event": "PreToolUse", "tool": "Bash",
                                                                             "at": kit.NOW + 200})], ticks=3)
        self.assertEqual(code, 0, err)
        rows = [line.split()[4] for line in out.splitlines() if line.startswith(kit.sid("busy")[:8])]
        self.assertEqual(rows, ["busy", "busy", "busy"])
        self.assertIn("turn-ended.json: turn-ended at 12:01", out)
        self.assertEqual([(a["session"]["sid"][:8], a["why"]) for a in self.lines()[14:]], [])
        self.assertIn("read 3 at 12:04; 0 changes recorded", out)

    def test_a_session_that_leaves_gets_a_gone_line(self):
        def drop():
            with open(self.ps_path, "w", encoding="utf-8") as fh:
                fh.write("".join(line for line in self.ps_text.splitlines(True) if " 5892 " not in line))

        code, out, err, _calls = self.watch(between=drop)
        self.assertEqual(code, 0, err)
        added = self.lines()[14:]
        self.assertEqual([(a["kind"], a["session"]["sid"], a["verdict"]) for a in added],
                         [("session", kit.sid("stuck-nowake"), "gone")])
        self.assertIn("status: 12 live of 15 known at 12:05", out)

    def test_a_tool_sighting_is_appended_only_when_new(self):
        def misshape():
            with open(os.path.join(self.session_dir("busy"), "turn-ended.json"), "w", encoding="utf-8") as fh:
                fh.write("[]")

        code, _out, err, _calls = self.watch(between=misshape)
        self.assertEqual(code, 0, err)
        added = self.lines()[14:]
        self.assertEqual([a["kind"] for a in added], ["tool"])
        self.assertTrue(added[0]["what"].startswith("turn-ended.json misshapen"), added[0]["what"])
        tools = [line["what"] for line in self.lines() if line["kind"] == "tool"]
        self.assertEqual(sum(1 for what in tools if "stalled at RESPAWN" in what), 1)

    def test_a_second_sessions_identical_sighting_is_its_own_line(self):
        def misshape(label):
            with open(os.path.join(self.session_dir(label), "turn-ended.json"), "w", encoding="utf-8") as fh:
                fh.write("[]")

        misshape("busy")
        code, _out, err, _calls = self.watch(between=lambda: misshape("idle"))
        self.assertEqual(code, 0, err)
        tools = [line for line in self.lines() if line["kind"] == "tool"]
        self.assertEqual(len(tools), 3)
        self.assertEqual(sorted(os.path.basename(os.path.dirname(t["evidence"][0]["path"]))[:8]
                                for t in tools if t["what"].startswith("turn-ended.json misshapen")),
                         [kit.sid("idle")[:8], kit.sid("busy")[:8]])

    def test_ctrl_c_exits_0_with_the_stopped_line(self):
        with mock.patch.object(watch, "sleep", side_effect=KeyboardInterrupt):
            code, out, err = self.cli("watch", "--ticks", "5", *self.hooks())
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines()[-1], "watch: stopped at 12:00 after 1 read")
        self.assertEqual(err, "")

    def test_a_tty_clears_and_a_pipe_does_not(self):
        screen = Terminal()
        with mock.patch.object(watch, "sleep"), contextlib.redirect_stdout(screen):
            code = cli.main(["watch", "--ticks", "2"] + self.hooks())
        self.assertEqual(code, 0)
        self.assertEqual(screen.getvalue().count(watch.CLEAR), 2)
        self.assertTrue(screen.getvalue().startswith(watch.CLEAR))
        code, out, err, _calls = self.watch()
        self.assertEqual(code, 0, err)
        self.assertNotIn("\x1b", out)
        first, second = out.split("\n\n")
        self.assertIn("read 1 at", first)
        self.assertIn("read 2 at", second)

    def test_a_failed_read_mid_run_continues(self):
        away = self.session_root + ".away"
        moves = [(self.session_root, away), (away, self.session_root)]

        def fake_sleep(_seconds):
            os.rename(*moves.pop(0))

        with mock.patch.object(watch, "sleep", side_effect=fake_sleep):
            code, out, err = self.cli("watch", "--every", "60", "--ticks", "3", *self.hooks())
        self.assertEqual(code, 0, err)
        self.assertEqual(err.splitlines(), ["watch: read 2 failed: the session state root is not readable: %s; "
                                            "next in 60 s" % self.session_root])
        self.assertNotIn("read 2 at", out)
        self.assertIn("read 3 at 12:02; 0 changes recorded", out)
        self.assertEqual(len(self.lines()), 14)

    def test_an_out_of_range_stamp_mid_run_is_a_sighting_not_a_crash(self):
        activity = os.path.join(self.session_dir("busy"), "activity.json")

        def millis():
            with open(activity, "w", encoding="utf-8") as fh:
                json.dump({"event": "PreToolUse", "tool": "Bash", "at": kit.NOW * 1000 + 60000}, fh)

        code, out, err, calls = self.watch(between=millis, ticks=3)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(calls), 2)
        self.assertIn("read 3 at 12:10", out)
        self.assertNotIn("Traceback", out + err)
        tools = [line for line in self.lines()[14:] if line["kind"] == "tool"]
        self.assertEqual([(t["what"], t["evidence"][0]["path"]) for t in tools],
                         [("activity.json misshapen: no epoch at", activity)])

    def test_a_later_read_that_raises_anything_continues(self):
        real = watch.record.sightings
        raised = []

        def once(*args):
            if len(raised) == 0 and watch.sleep.call_count == 1:
                raised.append(1)
                raise ValueError("year must be in 1..9999")
            return real(*args)

        with mock.patch.object(watch, "sleep") as _sleep, \
                mock.patch.object(watch.record, "sightings", side_effect=once):
            code, out, err = self.cli("watch", "--every", "60", "--ticks", "3", *self.hooks())
        self.assertEqual(code, 0, err)
        self.assertEqual(err.splitlines(), ["watch: read 2 failed: ValueError: year must be in 1..9999; next in 60 s"])
        self.assertIn("read 3 at 12:02", out)

    def test_a_first_read_that_fails_exits_2(self):
        os.rename(self.session_root, self.session_root + ".away")
        code, out, err, calls = self.watch()
        self.assertEqual((code, out, calls), (2, "", []))
        self.assertIn("observer: the session state root is not readable", err)
        self.assertEqual(self.lines(), [])


class TestChanges(unittest.TestCase):
    def test_a_count_a_rule_letter_and_a_chain_are_recorded_and_busy_by_its_name(self):
        pairs = {"w": ("waiting on you", "WAITING 2: the served plan", "WAITING 3: the served plan"),
                 "r": ("stuck", "(a) RESPAWN written 11:20 (40 min), no restart of chain alpha",
                       "(b) a Bash call open since 11:10 (49 min)"),
                 "c": ("stuck", "(a) RESPAWN written 11:20 (40 min), no restart of chain alpha",
                       "(a) RESPAWN written 11:20 (45 min), no restart of chain beacon"),
                 "a": ("stuck", "(a) RESPAWN written 11:20 (40 min), no restart of chain alpha",
                       "(a) RESPAWN written 11:20 (45 min), no restart of chain alpha"),
                 "b": ("busy", "turn-ended 1 min", "night 7 running row 4"),
                 "h": ("waiting on a helper", "2 open calls", "3 open calls"),
                 "i": ("idle", "asleep since 11:20, wake due by 12:00", "asleep since 11:50, wake due by 12:30")}
        before = {sid: self.line(sid, name, old) for sid, (name, old, _new) in pairs.items()}
        after = {sid: self.line(sid, name, new) for sid, (name, _old, new) in pairs.items()}
        out = watch.changes((before, []), (after, []), [{"sid": sid} for sid in sorted(pairs)], kit.NOW)
        self.assertEqual([o["session"]["sid"] for o in out], ["c", "r", "w"])

    def line(self, sid, name, why):
        return {"ts": "t0", "kind": "session", "session": {"sid": sid, "chain": "c", "repo": "r"},
                "verdict": name, "why": why, "level": "", "evidence": []}

    def test_changes_masks_the_ages_and_ends_a_vanished_session(self):
        before = {"a": self.line("a", "busy", "activity 2 min"), "b": self.line("b", "idle", "asleep since 11:20")}
        after = {"a": self.line("a", "busy", "activity 7 min")}
        out = watch.changes((before, []), (after, []), [{"sid": "a"}], kit.NOW)
        self.assertEqual([(o["session"]["sid"], o["verdict"], o["why"]) for o in out],
                         [("b", "gone", watch.VANISHED)])
        self.assertEqual(out[0]["session"], {"sid": "b", "chain": "c", "repo": "r"})


if __name__ == "__main__":
    unittest.main()
