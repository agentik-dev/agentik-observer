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

## Proposed

4. **What the observer is at rest.** A watch window (proposed 2026-10-16; OPEN-QUESTIONS.md)

## Superseded
