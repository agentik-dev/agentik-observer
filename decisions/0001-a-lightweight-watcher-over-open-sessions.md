---
adr: 1
title: A lightweight watcher over open sessions
status: imported
area: Every session
date: 2026-10-16
source: the owner's word
---
# ADR 1: A lightweight watcher over open sessions

## Context
(2026-10-16, the owner's word)

## Decision
- 1.0 agentik-observer keeps track of the owner's open Claude Code sessions and makes sure they are making progress: what each did, what it waits on, and whether it is stuck. It is lightweight. Once it works, it is the owner's observer over their long-running sessions.

## Consequences
