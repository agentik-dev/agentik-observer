---
adr: 5
title: The watch window is a live screen
status: imported
area: The shape
date: 2026-10-17
source: the owner's word, given in the observer session on 2026-10-17 at 04:12, "can we make the output more live so it doesn't just look like a log. It should carry information I should be aware of like stalled sessions, lines to feed in, ways to restart", and at 04:15 through the selector, the dashboard chosen over the report redrawn and the status table with a moves block; recorded in history/sittings/2026-10-16-6-observer.md and design/packets/slice-3.md
---
# ADR 5: The watch window is a live screen

## Context
(2026-10-17; the owner's word, given in the observer session on 2026-10-17 at 04:12, "can we make the output more live so it doesn't just look like a log. It should carry information I should be aware of like stalled sessions, lines to feed in, ways to restart", and at 04:15 through the selector, the dashboard chosen over the report redrawn and the status table with a moves block; recorded in history/sittings/2026-10-16-6-observer.md and design/packets/slice-3.md)

## Decision
- 5.0 `agentik observer watch` draws a screen and redraws it every 60 seconds: a headline, then YOU, each move with the exact line to paste printed whole on its own line (the restart line for a chain stalled at RESPAWN, the `/loop` line for a stopped loop, a STOP file's path, the relay's resume line for a stopped night, `/decisions:ask` for an open question), SESSIONS with the stuck first, CHANGES with this run's verdict changes, and TOOLS. It stays read-only with no model turn; the record stays the log and `report` the twelve-line read, which gains the paste line under each You line. This amends entry 4's "redraws `status`": the screen replaces the table.

## Consequences
