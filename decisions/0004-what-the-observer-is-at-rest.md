---
adr: 4
title: What the observer is at rest
status: imported
area: The shape
date: 2026-10-16
source: the owner's answer to decision 4, the owner's word, given in the observer session on 2026-10-16 at 20:04 through the selector and recorded in history/sittings/2026-10-16-3-observer.md; amended 2026-10-17, the owner's word, by entry 5: the screen replaces the `status` table; amended 2026-10-17, the owner's word, by entry 6: the band above the prompt
---
# ADR 4: What the observer is at rest

## Context
(2026-10-16; the owner's answer to decision 4, the owner's word, given in the observer session on 2026-10-16 at 20:04 through the selector and recorded in history/sittings/2026-10-16-3-observer.md; amended 2026-10-17, the owner's word, by entry 5: the screen replaces the `status` table; amended 2026-10-17, the owner's word, by entry 6: the band above the prompt)

## Decision
- 4.0 Between the owner's looks the observer runs as `agentik observer watch`, a foreground process in a terminal or tmux window of the owner's: it redraws `status` every N seconds and appends to the record when a verdict changes, and a report is on demand through `/observer:report`. No model turn, no daemon, nothing installed in a session. A band above every session's prompt and a scheduled job stay r2 candidates in NICE_TO_HAVE.md; a Claude loop session is ruled out.

## Consequences
