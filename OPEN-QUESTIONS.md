---
status: current
updated: 2026-10-16
---
# Decisions for the owner (agentik-observer, at most 5)

No decision is open. `agentik decisions new` adds one, each with its recommended answer; `agentik decisions ask` puts them to the owner in one batch.

## 4. What the observer is at rest

**Where things stand.** The design of record (design/observer-r1.md) makes the observer a command: status and report read the state files the session plugin, the agents tool and the relay already write, with no model turn, and watch is a foreground process that redraws the table and logs a report when a verdict changes. The hand-run observer it replaces was a Claude session on a three-hour loop, about 15k tokens plus two Opus helpers per check-in, open around the clock.

**The choice.** How should the observer run between your looks?

**What each answer sets in motion.**

- **A watch window (Recommended).** agentik observer watch in a terminal or tmux window of yours, a report on demand with /observer:report; no model, no daemon, nothing installed in a session
- **A band in every session.** one line above the prompt, as a Mod in the observer plugin; puts the observer in every session's hooks; r2 work
- **A scheduled job.** launchd runs report on a schedule and writes a daily log; needs an install step on the Mac and a place you read
- **A Claude loop session.** like the hand-run observer, reading the report every few hours and judging it; spends tokens around the clock

**Recommendation.** A watch window

**Your answer:**

## Decided without asking

These were reversible, so the sitting that met each one decided it and logged it in one sentence. You may reverse any of them.

- 2026-10-16, sitting 1: the observer reads the siblings' state files rather than running their verbs, except `agentik agents status --json` as an optional provider, because the relay binary is never run and a file read costs nothing (observer-r1 §9.1).
- 2026-10-16, sitting 1: a tool defect the observer sees goes to a findings file in its own state directory, which agentik-hq reads; the observer writes in no repo (observer-r1 §3.6, §9.3).
- 2026-10-16, sitting 1: the quiet window is 30 minutes and the wake ceiling 65 minutes, both from measured practice and both configurable (observer-r1 §3.3, §9.4).
- 2026-10-16, sitting 1: the tool is stdlib Python like session, decisions and respeak, since it reads JSON and text files and Go would buy nothing (observer-r1 §9.6).
- 2026-10-16, sitting 1: when one stopped night marks several sessions of a repo stuck, their identical You moves fold into one line, since the owner's move is one (the slice-1 builder's fork, decided on its recommendation).
- 2026-10-16, sitting 3: `watch` records a session when its verdict changes, not when an age in its reason moves: for busy, idle and waiting on a helper it compares the verdict name alone, and for stuck, limited, waiting on you and unknown the name and the reason with the ages masked (the slice-2 builder's fork and the refuter's F2, observer-r1 §3.7 "when any verdict changes").
- 2026-10-16, sitting 3: `watch` keys a tool sighting on the tool, the what and its evidence paths, so two sessions' identical sightings are both recorded, §3.6's one line per sighting (the slice-2 refuter's F4).

## Answered
