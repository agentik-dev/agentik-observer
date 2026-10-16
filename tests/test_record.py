"""The record for agentik-hq (observer-r1 section 3.6; criterion 3)."""
import json
import os
import unittest

from observer import record, verdict
from tests import kit

SESSION_KEYS = {"ts", "kind", "session", "verdict", "why", "level", "evidence"}
TOOL_KEYS = {"ts", "kind", "tool", "what", "evidence"}


class TestRecord(kit.FixtureCase):
    def lines(self):
        with open(os.path.join(self.observer_state, "record.jsonl"), encoding="utf-8") as fh:
            return [json.loads(line) for line in fh]

    def test_a_session_lines_keys(self):
        code, _out, err = self.cli("report", "--peek", *self.hooks())
        self.assertEqual(code, 0, err)
        sessions = [line for line in self.lines() if line["kind"] == "session"]
        self.assertEqual(len(sessions), 13)
        for line in sessions:
            self.assertEqual(set(line), SESSION_KEYS)
            self.assertEqual(set(line["session"]), {"sid", "chain", "repo"})
            self.assertIn(line["session"]["repo"], ("alpha", "beacon"))
            self.assertEqual(line["ts"], kit.NOW_ISO)
            for ev in line["evidence"]:
                self.assertEqual(set(ev), {"path", "line"})
        busy = next(line for line in sessions if line["session"]["sid"] == kit.sid("busy"))
        self.assertEqual((busy["verdict"], busy["session"]["chain"]), ("busy", "alpha-orchestrator"))

    def test_a_tool_lines_keys(self):
        self.cli("report", "--peek", *self.hooks())
        tools = [line for line in self.lines() if line["kind"] == "tool"]
        self.assertEqual(len(tools), 1)
        self.assertEqual(set(tools[0]), TOOL_KEYS)
        self.assertEqual(tools[0]["tool"], "agentik-session")
        self.assertIn("stalled at RESPAWN", tools[0]["what"])
        self.assertNotIn("level", tools[0])

    def test_status_writes_nothing(self):
        self.cli("status", *self.hooks())
        self.cli("status", "--json", *self.hooks())
        self.assertFalse(os.path.exists(os.path.join(self.observer_state, "record.jsonl")))

    def test_each_report_appends_no_deduplication(self):
        self.cli("report", "--peek", *self.hooks())
        self.cli("report", *self.hooks())
        lines = self.lines()
        self.assertEqual(sum(1 for line in lines if line["kind"] == "session"), 26)
        self.assertEqual(sum(1 for line in lines if line["kind"] == "tool"), 2)

    def test_findings_prints_the_tool_lines(self):
        self.cli("report", "--peek", *self.hooks())
        code, out, err = self.cli("findings")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(out.splitlines()), 1)
        self.assertIn("agentik-session: chain alpha-orchestrator stalled at RESPAWN", out)
        code, out, _err = self.cli("findings", "--json")
        self.assertEqual([row["kind"] for row in json.loads(out)], ["tool"])
        code, out, _err = self.cli("findings", "--since", "2099-01-01T00:00:00Z")
        self.assertIn("none", out)

    def test_the_sightings_the_sources_show(self):
        with open(os.path.join(self.session_dir("busy"), "turn-ended.json"), "w", encoding="utf-8") as fh:
            fh.write("[]")
        os.rename(self.session_dir("resumed"), self.session_dir("resumed") + ".moved")
        sessions, _meta = self.gather()
        verdicts = {sid: verdict.decide(s, kit.NOW) for sid, s in sessions.items()}
        whats = [line["what"] for line in record.sightings(list(sessions.values()), verdicts, kit.NOW)]
        self.assertTrue(any("turn-ended.json misshapen" in w for w in whats), whats)
        self.assertTrue(any("with no state directory" in w for w in whats), whats)


if __name__ == "__main__":
    unittest.main()
