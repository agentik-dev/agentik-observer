# Packet nice-1: the takeover day's nice-to-have lines

The owner's word, 2026-10-18 at 11:00: fix the `NICE_TO_HAVE.md` lines now. Five lines, all S4; the rulings below pick each line's option, and the sitting logged each choice under "Decided without asking" in `OPEN-QUESTIONS.md`.

## Rulings
1. **slice-5's report rows.** `design/packets/slice-5.md` §6 names A12 in its acceptance row (band-r1 §6 line 12, `make validate` and `make modtest`), so §6 and the row agree.
2. **A stampless new session.** A state directory with no stamp, younger than the quiet window, reads `busy: starting, no stamp yet (N s)`, not `unknown: no stamp`. No new verdict: the verdict set, the report's fold and the band stay as they are. Older than the quiet window with no stamp, the existing rules apply (unknown, or gone).
3. **A sleeping sitting with a helper at work.** `waiting on a helper` comes before `idle` in the verdict order (`watch.py`'s ORDER and the design's verdict table): a sitting that armed its wake while a helper stamped within the quiet window reads `waiting on a helper`, its why carrying the wake (`helper activity N min; wake due by HH:MM`). `stuck` (d), the wake that did not come, still comes before both. The report folds such a session under the helpers, not `idle:`.
4. **A main-thread call open past the quiet window, the meter within a second of it.** It reads `stuck` (b), as the same call does with the meter more than a second behind: a call open that long, a permission prompt or a hung command, is (b) whatever the meter's distance. A call that returned does not fire (b). The builder finds what tells the two apart inside the one-second band (the meter's ts resolution, `meter-state.json`, or the transcript tail through the existing bounded reader) and says which in its report. The invariant test (a `PreToolUse` one second past `meter.ts` with the turn ended does not fire (b)) stays green.
5. **A turn ended on an earlier wake.** When the turn ended and the newest tool is not the wake tool, the reader looks back (the existing `guard.read_back`, bounded as `wake_stopped` is) for the sitting's last wake call since its last turn start before that call; a wake armed (not `stop: true`), no stop after it, and still due (its time plus its delay plus the wake ceiling's slack not passed) reads `idle: asleep since HH:MM, wake due by HH:MM`, not `busy` then `waiting on you`. Past its due time with no main stamp, `stuck` (d) applies as for an armed wake.

## Acceptance
| line | proof |
|---|---|
| A1 | ruling 1: slice-5.md §6 and its acceptance row name the same A lines |
| A2 | ruling 2: a fixture state dir with no stamp, 40 s old, reads `busy` (starting); one 31 min old does not; named tests |
| A3 | ruling 3: a fixture with the wake armed and `helper-activity.json` 2 min old reads `waiting on a helper` with the wake in its why; helper stamps 31 min old read `idle`; a wake overdue past the ceiling still reads `stuck` (d) |
| A4 | ruling 4: a fixture with a `PreToolUse` 0.4 s after `meter.ts`, no turn end, 31 min old, reads `stuck` (b); the same with the call returned does not; the 1 s invariant test green |
| A5 | ruling 5: the live shape as a fixture (a 30 min wake armed, a turn after it ending on a command 4 min later) reads `idle` with the first wake's due time at 31 min after the turn end; with the wake overdue, `stuck` (d); with a `stop: true` after it, `waiting on you` |
| A6 | `design/observer-r1.md`'s verdict table and notes say rulings 2 to 5; `NICE_TO_HAVE.md` loses the five lines |
| A7 | `make check` green, the test count stated before and after; the hygiene scan `hits outside allowlist: 0` |

## Scope
This repo only, in a worktree; fixtures, never live state; commit per ruling by explicit path; never push. Report in at most six lines: commits, tests before and after, ruling 4's choice, anything parked.
