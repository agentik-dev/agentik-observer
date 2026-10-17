"""The verdicts (observer-r1 sections 3.3 and 7; criterion 2): one fixture and one test each."""
import os
import unittest

from observer import record, verdict
from tests import kit

NOW = kit.NOW


def without(ps_text, pid):
    return "\n".join(line for line in ps_text.splitlines() if line.split()[:1] != [str(pid)])


class TestVerdicts(kit.FixtureCase):
    def assertVerdict(self, label, name, why_start=None, **kwargs):
        v = self.decide(label, **kwargs)
        self.assertEqual(v.name, name, (label, v))
        if why_start is not None:
            self.assertTrue(v.why.startswith(why_start), (label, v.why))
        self.assertTrue(v.evidence, label)
        for ev in v.evidence:
            self.assertEqual(set(ev), {"path", "line"})
        return v

    def test_busy(self):
        v = self.assertVerdict("busy", "busy")
        self.assertIn("activity.json", v.evidence[0]["path"])
        self.assertEqual(v.level, "")

    def test_resumed_older_ledger_row_keeps_it_live(self):
        self.assertVerdict("resumed", "busy")

    def test_idle(self):
        self.assertVerdict("idle", "idle", "asleep since")

    def test_waiting_on_a_helper(self):
        self.assertVerdict("waiting-helper", "waiting on a helper", "1 open call")

    def test_waiting_on_you_waiting3(self):
        v = self.assertVerdict("waiting-you-waiting3", "waiting on you", "WAITING 3")
        self.assertEqual(v.level, "S2")

    def test_waiting_on_you_no_loop_armed(self):
        self.assertVerdict("waiting-you-noloop", "waiting on you", "no loop armed")

    def test_waiting_on_you_respawn_under_stop(self):
        v = self.assertVerdict("waiting-you-respawn-stop", "waiting on you", "RESPAWN under a STOP file")
        self.assertTrue(any(e["path"].endswith(os.path.join("respawn", "beacon", "STOP")) for e in v.evidence))

    def test_limited(self):
        v = self.assertVerdict("limited", "limited", "rate_limit")
        self.assertEqual(verdict.label(v), "limited: rate_limit")
        self.assertTrue(any("band.json" in e["path"] for e in v.evidence))

    def test_stuck_a_respawn_stall(self):
        self.assertVerdict("stuck-respawn-stall", "stuck", "(a)")

    def test_stuck_b_open_call(self):
        self.assertVerdict("stuck-open-call", "stuck", "(b) a Bash call open")

    def test_an_agent_call_open_past_the_quiet_window_with_a_fresh_helper_waits(self):
        # The slice-2 builder's filing: 15 min on, the Agent call is 40 min open and the helper
        # signed 18 min ago; rule (b) yields to the fresh helper.
        sessions, _meta = self.gather()
        v = verdict.decide(sessions[kit.sid("waiting-helper")], NOW + 15 * 60)
        self.assertEqual(v.name, "waiting on a helper", v)
        self.assertIn("open call", v.why)

    def test_an_agent_call_with_a_stale_helper_is_stuck_b(self):
        sessions, _meta = self.gather()
        stamp = dict(sessions[kit.sid("waiting-helper")]["helper_activity"])
        stamp["at"] = NOW - 40 * 60

        def stale(s):
            s["activity"]["tool"] = "Agent"
            s["helper_activity"] = stamp
            s["calls"] = []
        v = self.assertVerdict("stuck-open-call", "stuck", "(b) an Agent call", mutate=stale)
        self.assertEqual(v.level, verdict.S2)

    def test_stuck_c_wind_down(self):
        self.assertVerdict("stuck-winddown", "stuck", "(c) wind-down")

    def test_stuck_d_no_wake(self):
        self.assertVerdict("stuck-nowake", "stuck", "(d)")

    def test_stuck_f_running_night_dead_pid(self):
        self.assertVerdict("busy", "stuck", "(f) night 2026-10-16-1", ps_text=without(self.ps_text, 6001))

    def test_gone_by_ledger_row(self):
        v = self.assertVerdict("gone", "gone", "the ledger ended it")
        self.assertTrue(os.path.isdir(self.session_dir("gone")))
        self.assertIn("ledger.jsonl", v.evidence[0]["path"])

    def test_gone_without_stamps_or_process(self):
        self.assertVerdict("nostamps", "gone", "no process")

    def test_gone_unjoined_past_the_quiet_window(self):
        # The live proof of 16:21: no process carries the sid, its newest stamp 43 min old.
        v = self.assertVerdict("waiting-you-noloop", "gone", "no process carries the sid",
                               ps_text=without(self.ps_text, 5890))
        self.assertTrue(v.evidence[0]["path"].endswith("turn-ended.json"), v.evidence)
        self.assertEqual(v.evidence[0]["line"], "no process carries the sid; last stamp at 11:16 (43 min)")

    def test_unjoined_within_the_quiet_window_reads_by_the_rules(self):
        # It may be one of the claudes without a sid: a stamp 10 min old, no process, busy.
        with open(os.path.join(self.session_dir("waiting-you-noloop"), "activity.json"), "w",
                  encoding="utf-8") as fh:
            fh.write('{"event": "PostToolUse", "tool": "Bash", "at": %.5f}' % (NOW - 600))
        self.assertVerdict("waiting-you-noloop", "busy", "activity 10 min", ps_text=without(self.ps_text, 5890))

    def test_gone_with_a_process_and_no_stamp_within_the_horizon(self):
        def stale(s):
            s["activity"]["at"] = NOW - 7 * 3600
            s["turn_ended"]["at"] = NOW - 7 * 3600
        self.assertVerdict("busy", "gone", "no stamp within 6 h", mutate=stale)

    def test_unknown_misshapen_stamp(self):
        # The misshapen stamp reads as absent; with its night gone too no rule fires,
        # and unknown names the file.
        folder = self.session_dir("busy")
        with open(os.path.join(folder, "activity.json"), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        os.remove(os.path.join(folder, "turn-ended.json"))
        self.assertEqual(self.decide("busy").name, "busy")
        v = self.assertVerdict("busy", "unknown", "activity.json misshapen",
                               mutate=lambda s: s.update(night=None))
        self.assertIn("activity.json", v.evidence[0]["path"])

    def test_a_misshapen_file_no_rule_reads_keeps_the_verdict(self):
        # Review F1: a corrupt request.json leaves stuck (b), its level and its move,
        # and the record still gets its tool line.
        with open(os.path.join(self.session_dir("stuck-open-call"), "request.json"), "w", encoding="utf-8") as fh:
            fh.write("{\n")
        sessions, _meta = self.gather()
        session = sessions[kit.sid("stuck-open-call")]
        self.assertEqual([os.path.basename(e["path"]) for e in session["errors"]], ["request.json"])
        v = verdict.decide(session, NOW)
        self.assertEqual((v.name, v.level), ("stuck", verdict.S2), v)
        self.assertTrue(v.why.startswith("(b) a Bash call open"), v.why)
        self.assertEqual(len(verdict.moves(session, v)), 1)
        code, _out, err = self.cli("report", "--peek", *self.hooks())
        self.assertEqual(code, 0, err)
        rows = record.read()
        line = [r for r in rows if r["kind"] == "session" and r["session"]["sid"] == kit.sid("stuck-open-call")]
        self.assertEqual([(r["verdict"], r["level"]) for r in line], [("stuck", verdict.S2)])
        self.assertTrue(any(r["kind"] == "tool" and r["what"] == "request.json misshapen: not JSON" for r in rows), rows)

    def test_open_question_is_a_move_not_a_verdict(self):
        sessions, _meta = self.gather()
        session = sessions[kit.sid("waiting-you-question")]
        self.assertEqual(session["open_questions"], ["2. Where the served plan lives"])
        v = verdict.decide(session, NOW)
        self.assertEqual(v.name, "busy")
        self.assertEqual(verdict.moves(session, v), [])
        moves = verdict.question_moves([session])
        self.assertEqual(len(moves), 1)
        self.assertIn(verdict.ASK, moves[0]["text"])
        self.assertIn("open question 2. Where the served plan lives", moves[0]["text"])


class TestStuckE(kit.FixtureCase):
    RELAY = "relay-stopped"

    def test_stuck_e_night_stopped_after_the_sitting_started(self):
        v = self.decide("busy")
        self.assertEqual(v.name, "stuck")
        self.assertTrue(v.why.startswith("(e) night 2026-10-15-9 stopped:lock-moved"), v.why)

    def test_a_night_stopped_before_the_sitting_started_does_not_fire_e(self):
        self.assertEqual(self.decide("waiting-helper").name, "waiting on a helper")

    def test_the_stuck_keep_their_earlier_letter(self):
        for label, letter in (("stuck-respawn-stall", "(a)"), ("stuck-open-call", "(b)"),
                              ("stuck-winddown", "(c)"), ("stuck-nowake", "(d)")):
            v = self.decide(label)
            self.assertTrue(v.why.startswith(letter), (label, v.why))

    def test_owner_kill_is_not_stuck(self):
        status = os.path.join(self.relay_root, "nights", "2026-10-15-9", "status.json")
        with open(status, encoding="utf-8") as fh:
            text = fh.read()
        with open(status, "w", encoding="utf-8") as fh:
            fh.write(text.replace("stopped:lock-moved", "stopped:owner-kill").replace('"lock-moved"', '"owner-kill"'))
        at = kit.sources.parse_iso("2026-10-16T10:20:00+00:00")
        os.utime(status, (at, at))
        self.assertEqual(self.decide("busy").name, "busy")

    def test_usage_limit_night_is_limited_not_stuck(self):
        status = os.path.join(self.relay_root, "nights", "2026-10-15-9", "status.json")
        with open(status, encoding="utf-8") as fh:
            text = fh.read()
        with open(status, "w", encoding="utf-8") as fh:
            fh.write(text.replace("stopped:lock-moved", "stopped:usage-limit").replace('"lock-moved"', '"usage-limit"'))
        at = kit.sources.parse_iso("2026-10-16T10:20:00+00:00")
        os.utime(status, (at, at))
        v = self.decide("busy")
        self.assertEqual(verdict.label(v), "limited: usage-limit")


class TestTail(kit.FixtureCase):
    TAIL = True

    def test_nostamps_busy_by_the_transcript_tail(self):
        v = self.decide("nostamps")
        self.assertEqual(v.name, "busy")
        self.assertIn(".jsonl", v.evidence[0]["path"])
        self.assertIn("(5 min)", v.evidence[0]["line"])


class TestProofs(kit.FixtureCase):
    """observer-r1 section 7: each invariant one named test."""

    def test_order_the_earlier_rule_wins(self):
        sessions, _meta = self.gather()
        session = sessions[kit.sid("stuck-winddown")]
        cfg = verdict.config()
        self.assertIsNotNone(verdict.rule_waiting_on_you(session, NOW, cfg))
        self.assertIsNotNone(verdict.rule_stuck_c(session, NOW, cfg))
        self.assertEqual(verdict.decide(session, NOW).name, "stuck")

    def test_quiet_window_edge_29_and_31_minutes(self):
        def at(minutes):
            def mutate(s):
                s["activity"] = {"event": "PostToolUse", "tool": "Bash", "at": NOW - minutes * 60}
                s["turn_ended"] = None
                s["meter"]["ts_at"] = NOW - minutes * 60
                s["night"] = None
            return mutate
        self.assertEqual(self.decide("busy", mutate=at(29)).name, "busy")
        self.assertNotEqual(self.decide("busy", mutate=at(31)).name, "busy")

    def test_stop_file_older_than_the_sitting_holds_nothing(self):
        stop = os.path.join(self.session_root, "respawn", "beacon", "STOP")
        at = kit.sources.parse_iso("2026-10-16T11:00:00+00:00")
        os.utime(stop, (at, at))
        self.assertNotEqual(self.decide("waiting-you-respawn-stop").name, "waiting on you")

    def test_pretooluse_one_second_past_meter_does_not_fire_b(self):
        def one_second(s):
            s["activity"]["at"] = s["meter"]["ts_at"] + 1
        v = self.decide("stuck-open-call", mutate=one_second)
        self.assertFalse(v.name == "stuck" and v.why.startswith("(b)"), v)

        def turn_ended(s):
            s["turn_ended"] = {"at": s["activity"]["at"] + 5}
        v = self.decide("stuck-open-call", mutate=turn_ended)
        self.assertFalse(v.name == "stuck" and v.why.startswith("(b)"), v)

    def test_limited_older_than_the_next_turn_end_is_spent(self):
        def turn(s):
            s["turn_ended"] = {"at": s["limited"]["at"] + 30}
        self.assertNotEqual(self.decide("limited", mutate=turn).name, "limited")

    def test_ledger_row_newer_than_stamps_ends_a_live_state_dir(self):
        sessions, _meta = self.gather()
        session = sessions[kit.sid("gone")]
        self.assertTrue(session["exists"])
        self.assertEqual(verdict.decide(session, NOW).name, "gone")

    def test_respawn_thresholds_from_resolved(self):
        with open(os.path.join(self.session_dir("stuck-respawn-stall"), "resolved.json"), "w",
                  encoding="utf-8") as fh:
            fh.write('{"session": {"respawn": {"cap": 12, "floor": 3000, "settle": 60}}}\n')
        v = self.decide("stuck-respawn-stall")
        self.assertFalse(v.name == "stuck" and v.why.startswith("(a)"), v)

    def test_past_80_is_an_attribute(self):
        def fresh(s):
            s["activity"]["at"] = NOW - 60
            s["meter"]["ts_at"] = NOW - 60
        v = self.decide("stuck-winddown", mutate=fresh)
        self.assertEqual(v.name, "busy")
        self.assertIn("past 80%", v.attributes)


if __name__ == "__main__":
    unittest.main()
