---
adr: 6
title: A band above every session's prompt
status: proposed
area: The shape
date: 2026-10-17
source: the owner's word, given in the observer session on 2026-10-17 at 09:10, "Do the two nice to haves you called out", the band being one of the two; recorded in history/sittings/2026-10-17-5-observer.md
---
# ADR 6: A band above every session's prompt

## Context
(2026-10-17; the owner's word, given in the observer session on 2026-10-17 at 09:10, "Do the two nice to haves you called out", the band being one of the two; recorded in history/sittings/2026-10-17-5-observer.md)
The owner wanted to see from any session what waits on them without switching to the watch's terminal. Evidence: `plugin/hooks/band.tsx` (`bandOf`, `register`), `plugin/hooks/hooks.json`, `observer/headline.py`, `observer/report.py` (`band_line`, `PHRASE`). Since commit 3f706d8 the band draws only when `AGENTIK_LEGACY_ABOVE_PROMPT=1` (`plugin/hooks/band.tsx`, lines 90 and 91, and its test `retired by default`), so by default no session shows it. `headline.json` is written by `report` as well as `watch`. `NICE_TO_HAVE.md` names no scheduled job today.

## Decision
- 6.1 `band.tsx` MUST draw the `line` of `headline.json`, after `Observer`, above the prompt of an interactive session when `AGENTIK_LEGACY_ABOVE_PROMPT` is `1` and the file is no older than its `fresh_s`.
- 6.2 `report.band_line` MUST return the session count, then the counts of sessions stuck, limited or waiting on you and of open questions, or `N sessions; nothing waits on you` when none holds.
- 6.3 `band.tsx` MUST NOT run a program, write a file or hook a gating event.
- 6.4 `plugin/hooks/hooks.json` MUST load `band.tsx` as its only module.

## Consequences
The band reads only `headline.json`, so a change to what it shows is made in `report.band_line` or `headline.facts`; a second hook module needs an ADR that amends 6.4.

## Coverage
- 6.1 to 6.2: The observer plugin carries one line above each open session's prompt, the watch's headline in short ("3 sessions; 1 waits on you"), so the owner sees from any session what waits on them.
- 6.3: It takes no model turn and never acts on a session.
- 6.4: This amends entry 4's "nothing installed in a session" for the band alone and takes the band out of r2; a scheduled job stays an r2 candidate.
