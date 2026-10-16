"""The report (observer-r1 sections 3.5 and 7; criterion 3)."""
import json
import os
import unittest

from observer import report, verdict
from tests import kit

NOW = kit.NOW


def fake(n, name, why="", repo=None):
    sid = "%08d-0000-4000-8000-000000000000" % n
    return ({"sid": sid, "repo_name": repo or "repo%02d" % n},
            verdict.Verdict(name, why, "", [{"path": "p", "line": "l"}], []))


class TestReportCLI(kit.FixtureCase):
    def report(self, *extra):
        code, out, err = self.cli("report", *(list(extra) + self.hooks()))
        self.assertEqual(code, 0, err)
        return out.splitlines()

    def cursor_path(self):
        return os.path.join(self.observer_state, "last-look.json")

    def test_at_most_twelve_lines_the_you_line_second(self):
        lines = self.report("--peek")
        self.assertLessEqual(len(lines), 12)
        self.assertTrue(lines[0].startswith("Observer 12:00: 13 sessions;"), lines[0])
        self.assertTrue(lines[1].startswith("You: "), lines[1])
        self.assertTrue(lines[-1].startswith("Tools: 1 sighting"), lines[-1])

    def test_report_moves_the_cursor(self):
        self.report()
        with open(self.cursor_path(), encoding="utf-8") as fh:
            cursor = json.load(fh)
        self.assertEqual(cursor["at"], NOW)
        self.assertEqual(len(cursor["sessions"]), 13)
        self.assertEqual(cursor["sessions"][kit.sid("busy")]["done"], 3)

    def test_peek_leaves_the_cursor(self):
        self.report("--peek")
        self.assertFalse(os.path.exists(self.cursor_path()))
        self.report()
        with open(self.cursor_path(), encoding="utf-8") as fh:
            before = fh.read()
        self.cli("report", "--peek", "--ps", self.ps_path, "--now", "2026-10-16T13:00:00Z")
        with open(self.cursor_path(), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)

    def test_json_gives_the_same_facts(self):
        code, out, err = self.cli("report", "--peek", "--json", *self.hooks())
        self.assertEqual(code, 0, err)
        facts = json.loads(out)
        self.assertEqual(facts["lines"], self.report("--peek"))
        self.assertEqual(len(facts["sessions"]), 13)
        self.assertEqual(facts["you"][0]["rank"], 0)
        self.assertTrue(any(verdict.ASK in move["text"] for move in facts["you"]))


class TestFolding(unittest.TestCase):
    def build(self, pairs, moves=()):
        sessions = [s for s, _v in pairs]
        verdicts = {s["sid"]: v for s, v in pairs}
        return report.lines(sessions, verdicts, list(moves), None, NOW)

    def test_twelve_busy_sessions_fold_into_one_line(self):
        pairs = [fake(n, "busy") for n in range(12)]
        lines = self.build(pairs)
        self.assertLessEqual(len(lines), 12)
        folded = [line for line in lines if line.startswith("busy: ")]
        self.assertEqual(len(folded), 1)
        self.assertEqual(folded[0].count("repo"), 12)
        self.assertEqual(lines[1], "You: nothing")

    def test_the_busy_fold_before_the_idle(self):
        pairs = [fake(n, "busy") for n in range(6)] + [fake(n, "idle") for n in range(6, 10)]
        lines = self.build(pairs)
        self.assertIn("busy: ", "\n".join(lines))
        self.assertFalse(any(line.startswith("idle: ") for line in lines), lines)
        self.assertLessEqual(len(lines), 12)

    def test_the_fifth_move_folds(self):
        moves = [{"rank": 2, "sid": None, "repo": None, "text": "move %d" % n} for n in range(6)]
        lines = self.build([fake(0, "busy")], moves)
        you = [line for line in lines if line.startswith("You: ")]
        self.assertEqual(len(you), 5)
        self.assertEqual(you[-1], "You: and 2 more; status --json has them")

    def test_the_urgent_alone_past_the_cap_end_with_more(self):
        pairs = [fake(n, "stuck", "(b) a call") for n in range(14)]
        lines = self.build(pairs)
        self.assertEqual(len(lines), 12)
        self.assertTrue(lines[-2].endswith("+5 more in status"), lines[-2])

    def test_a_loop_line_is_cut_at_120(self):
        session, v = fake(0, "waiting on you", "no loop armed since 11:00")
        session["process"] = {"loop": "/loop " + "x" * 300}
        session["turn_ended"] = {"at": NOW - 3600}
        moves = verdict.moves(session, v)
        loop = moves[0]["text"].split("terminal: ", 1)[1]
        self.assertEqual(len(loop), 120)
        self.assertTrue(loop.endswith("…"))

    def test_the_moves_order_stuck_limited_waiting_question(self):
        moves = [{"rank": r, "sid": None, "repo": None, "text": "rank %d" % r} for r in (3, 2, 1, 0)]
        you = report.you_lines(moves)
        self.assertEqual(you, ["You: rank 0", "You: rank 1", "You: rank 2", "You: rank 3"])


if __name__ == "__main__":
    unittest.main()
