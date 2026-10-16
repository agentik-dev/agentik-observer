---
name: observer
description: Read the observer's verdicts on open Claude Code sessions (busy, idle, waiting, stuck, gone) and its report. Use when asked how the sessions are doing; never on a loop.
allowed-tools: Bash(agentik-observer *)
---

# The observer

`agentik-observer` reads the state the session plugin, the agents tool and the
relay already write, and gives each open session one verdict with its evidence.
It reads; it never acts on a watched session. Run its verbs through the
commands: `/observer:status`, `/observer:report`, `/observer:findings`,
`/observer:doctor`. In version 0.1.0 only `doctor` works; the other verbs say
they are not in this slice and exit 2.

## The verdicts

One per session, the first rule that fires wins, each with its evidence (the
file or field, and its age):

- `gone`: the session has ended, or nothing of it moved within the horizon (6 h).
- `stuck: <why>`: a respawn that never came, a tool call open past the quiet
  window, a wind-down with no stamp, a wake that did not come, or a night stopped
  on a failure.
- `waiting on you: <what>`: the owner's move: a third WAITING, a RESPAWN under a
  STOP file, an open question, or no loop armed.
- `waiting on a helper`: a helper's call is open within the quiet window (30 min).
- `busy`: the main thread stamped within the quiet window, or its night runs a row.
- `idle`: its wake is armed and still due.

A dirty worktree is an attribute, not a verdict. "No loop armed" may be the
owner typing; the observer says so rather than "stopped".

## The report

At most twelve lines, the owner's moves first:

```
Observer 14:05: 3 sessions; 2 busy, 1 waits on you; nothing stuck
You: beacon stopped at its third WAITING (13:57); re-enter its loop in its terminal: /loop ...
alpha: busy; 4 commits since 11:00 (newest: act 5, the drain handle); night running
beacon: waiting on you; 2 commits since 11:00; Next act WAITING 3: the served plan
Tools: none
```

1. The headline: the time, the count, the verdicts in brief.
2. The You line: the session and the exact move, or "nothing".
3. One line per session: its verdict, the commits since the last look, its night.
4. The Tools line: the defects seen in the tools it reads.

`report` moves the last-look cursor; `report --peek` leaves it. `report --json`
gives the same facts as one object.

## The rule

A session never runs the report on a loop of its own. Continuous watching is
`agentik observer watch`, a foreground process in the owner's terminal that costs
no tokens. Run `status` or `report` once, when asked, and relay the output
verbatim.
