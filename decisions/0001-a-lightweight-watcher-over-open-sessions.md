---
adr: 1
title: A lightweight watcher over open sessions
status: accepted
area: Every session
date: 2026-10-16
source: the owner's acceptance of 2026-12-10, hq sitting 2026-12-10-4
---
# ADR 1: A lightweight watcher over open sessions

## Context
(2026-10-16, the owner's word)
The owner runs several long sessions at once and needs one read that says which progresses, which waits on the owner and which is stuck, cheap enough to leave running and unable to disturb what it watches. The entry's last sentence states the aim, not a behaviour. Evidence: `observer/cli.py` (the `status` verb), `observer/guard.py` (`run`, `PROGRAMS`, `write`, `append`, `make_dir`). Today the observer also reads Antigravity and Auggie sessions (`observer/verdict.py`, `is_agy`, `is_auggie`), which the entry does not name.

## Decision
- 1.1 `agentik-observer status` MUST print one row per live session with its verdict and evidence.
- 1.2 The `guard` module's `write`, `append` and `make_dir` MUST refuse a path outside the observer's own state root.
- 1.3 `guard.run` MUST refuse to start any program outside `guard.PROGRAMS`.

## Consequences
A new read goes through `guard.run` with its exact argv in `guard.ALLOWED_ARGV`, and a new file goes through the guard's write paths; a feature that would act on a watched session does not belong in this repo.

## Coverage
- 1.1 to 1.2: agentik-observer keeps track of the owner's open Claude Code sessions and makes sure they are making progress: what each did, what it waits on, and whether it is stuck.
- 1.3: It is lightweight.
- context: Once it works, it is the owner's observer over their long-running sessions.
