---
status: current
updated: 2026-10-16
---
# agentik-observer: what is settled

This file holds the decisions about agentik-observer. The suite's shared conventions are in agentik-commons' `GUIDE.md`. An entry is closed unless new information breaks it.

## In force

### Every session

1. **A lightweight watcher over open sessions.** agentik-observer keeps track of the owner's open Claude Code sessions and makes sure they are making progress: what each did, what it waits on, and whether it is stuck. It is lightweight. Once it works, it is the owner's observer over their long-running sessions. (2026-10-16, the owner's word)
2. **Clean enough to go public.** The repo starts private and may go public, so nothing private is ever committed. (2026-10-16, the owner's word)
3. **A Fable designer with Opus helpers.** The first sitting runs on Fable 5.1 and designs the tool; Opus helpers build what the design names. (2026-10-16, the owner's word)

### The shape

4. **What the observer is at rest.** Between the owner's looks the observer runs as `agentik observer watch`, a foreground process in a terminal or tmux window of the owner's: it redraws `status` every N seconds and appends to the record when a verdict changes, and a report is on demand through `/observer:report`. No model turn, no daemon, nothing installed in a session. A band above every session's prompt and a scheduled job stay r2 candidates in NICE_TO_HAVE.md; a Claude loop session is ruled out. (2026-10-16; the owner's answer to decision 4, the owner's word, given in the observer session on 2026-10-16 at 20:04 through the selector and recorded in history/sittings/2026-10-16-3-observer.md)

## Proposed

## Superseded
