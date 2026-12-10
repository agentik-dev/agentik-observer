---
adr: 4
title: What the observer is at rest
status: proposed
area: The shape
date: 2026-10-16
source: the owner's answer to decision 4, the owner's word, given in the observer session on 2026-10-16 at 20:04 through the selector and recorded in history/sittings/2026-10-16-3-observer.md; amended 2026-10-17, the owner's word, by entry 5: the screen replaces the `status` table; amended 2026-10-17, the owner's word, by entry 6: the band above the prompt
---
# ADR 4: What the observer is at rest

## Context
(2026-10-16; the owner's answer to decision 4, the owner's word, given in the observer session on 2026-10-16 at 20:04 through the selector and recorded in history/sittings/2026-10-16-3-observer.md; amended 2026-10-17, the owner's word, by entry 5: the screen replaces the `status` table; amended 2026-10-17, the owner's word, by entry 6: the band above the prompt)
Watching between looks costs no model tokens and leaves the watched sessions untouched: a foreground process the owner starts and stops. Evidence: `observer/watch.py` (module docstring, the read loop's `record.append`), `observer/cli.py` (the `watch` parser, `--every`), `plugin/commands/report.md` (plugin name `observer`), `observer/guard.py` (`PROGRAMS`), `plugin/skills/observer/SKILL.md`. The entry's `agentik observer` is the suite CLI's route to the `agentik-observer` binary (`pyproject.toml`, `[project.scripts]`). Entry 5 replaced the redrawn `status` table with the screen (ADR 5), and entry 6 put the band in a session (ADR 6, statement 6.4); the band and the scheduled job of the last sentence are a roadmap, and `NICE_TO_HAVE.md` names no scheduled job today.

## Decision
- 4.1 `agentik-observer watch` MUST run in the foreground, reading and redrawing every `--every` seconds until Ctrl-C ends it with exit 0.
- 4.2 `agentik-observer watch` MUST append a session line to the record for each live session whose verdict changed since its previous read.
- 4.3 The plugin command `/observer:report` MUST run `agentik-observer report` and relay its output verbatim.
- 4.4 `guard.run` MUST refuse to start `claude`.
- 4.5 `agentik-observer` MUST NOT start a process that outlives the command that started it, such as a launchd job or a cron entry.
- 4.6 `plugin/skills/observer/SKILL.md` MUST tell a session never to run the report on a loop of its own.

## Consequences
Work between the owner's looks goes into `watch`'s read loop or into the file the band reads, never into a model turn, a resident service or a hook that gates a session.

## Coverage
- 4.1 to 4.3: Between the owner's looks the observer runs as `agentik observer watch`, a foreground process in a terminal or tmux window of the owner's: it redraws `status` every N seconds and appends to the record when a verdict changes, and a report is on demand through `/observer:report`.
- 4.4 to 4.5: No model turn, no daemon, nothing installed in a session.
- 4.6: A band above every session's prompt and a scheduled job stay r2 candidates in NICE_TO_HAVE.md; a Claude loop session is ruled out.
