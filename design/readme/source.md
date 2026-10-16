# agentik-observer

agentik-observer is a stdlib Python tool, `agentik-observer`, plus a Claude Code plugin, `observer@agentik`, that watches your open Claude Code sessions.
For each session it will say what it did since you last looked, what it waits on, and whether it is stuck, with your own moves first.
It reads; it never acts on a watched session.

## Why it exists

One owner runs several long Claude Code sessions at once: self-paced `/loop` sittings under agentik-session's respawn launcher, each with helpers, some driving agentik-relay nights.
Knowing whether each one makes progress took a model session open around the clock, waking every three hours and spending tens of thousands of tokens per check-in.
Most of what that session measured is now on disk: agentik-session stamps every session's activity, meter, charter and respawn mark; `agentik agents status` lists every live seat and helper; the relay publishes each night's status.
No tool joins those facts into one verdict per session.
agentik-observer does, deterministically, with no model and no tokens.

## What it does

The design gives five verbs.
In version `0.1.0` only `doctor` works; the other four exist with their options and say they are not in this slice.

| verb | what it does | writes |
|---|---|---|
| `status [--json] [--all]` | one read: a row per live session, its verdict and evidence | nothing |
| `report [--peek] [--since T] [--json]` | the twelve-line read, your moves first; moves the last-look cursor unless `--peek` | the cursor |
| `watch [--every N]` | redraws `status` every N seconds (default 300) and logs a report when a verdict changes | its log |
| `findings [--json] [--clear ID]` | the defects it saw in the tools it reads, for agentik-hq | the ledger, on `--clear` |
| `doctor [--json]` | the state roots it can read, the tools it finds, the config path | nothing |

Each session will get one of six verdicts, the first rule that fires winning: `gone`, `stuck: <why>`, `waiting on you: <what>`, `waiting on a helper`, `busy`, `idle`.
Each verdict carries its evidence: the file or field, and its age.

## Does it work?

The scaffold does: the command line, the state-root resolver, the safety guard and `doctor`, with 35 unittest cases.
The verdicts, the report, the cursor, the watch and the findings are the next slice.
`doctor` on a machine with the session plugin's state:

```
$ agentik observer doctor
agentik-observer 0.1.0
root      state                  path
session   readable, 12 sessions  ~/.local/state/agentik-session
relay     readable, 3 nights     ~/.local/state/agentik-relay
observer  absent, creatable      ~/.local/state/agentik-observer
agents    on PATH                ~/.local/bin/agentik-agents
config    absent: the defaults   ~/.config/agentik/observer/config.yaml
doctor: ok, the session state root is readable
```

It exits 0 when the session state root is readable and 2 when it is not.

## Install

The tool and the `agentik` front door, from a checkout, into `~/.local/bin`:

```
make install
```

The plugin's entry in agentik-commons' `agentik` marketplace is owed; once it lands:

```
claude plugin install observer@agentik
```

Until then, `claude --plugin-dir plugin` loads it from the checkout.
The tool needs Python 3.12 or later and nothing else.

## Commands and skills

| command | runs |
|---|---|
| `/observer:status` | `agentik-observer status $ARGUMENTS` |
| `/observer:report` | `agentik-observer report $ARGUMENTS` |
| `/observer:findings` | `agentik-observer findings $ARGUMENTS` |
| `/observer:doctor` | `agentik-observer doctor $ARGUMENTS` |

Each command relays the tool's output verbatim, with `allowed-tools: Bash(agentik-observer *)`.
The skill `observer` teaches a session what the verdicts mean, the report's shape, and that a session never runs the report on a loop of its own: continuous watching is `agentik observer watch` in your own terminal.
The plugin has no hooks and no agents, so installing it changes nothing in a session.

## The state it reads

| root | where | what |
|---|---|---|
| session | `$AGENTIK_SESSION_STATE`, else `${XDG_STATE_HOME:-~/.local/state}/agentik-session` | per session `sessions/<sid>/`: activity, meter, charter, respawn mark; the ledger of ended sessions |
| relay | `$AGENTIK_RELAY_STATE`, else `${XDG_STATE_HOME:-~/.local/state}/agentik-relay` | `nights/<night>/status.json` |
| observer | `$AGENTIK_OBSERVER_STATE`, else `${XDG_STATE_HOME:-~/.local/state}/agentik-observer` | its own: the cursor, the findings, the watch log |

The session and relay roots fall back to their folder's name before the agentik rename while only that folder exists.
The config is `${XDG_CONFIG_HOME:-~/.config}/agentik/observer/config.yaml`; this slice reports its path and does not read it.

## The guard

The safety contract is code in `observer/guard.py`, and a test greps the package to hold it there.
`guard.run` is the only path to a child process: `ps`, `git` (`log`, `status` with `--no-optional-locks` and `--porcelain`, `worktree list`, `rev-parse`; no `-c`) and `agentik-agents status`, anything else refused before it starts.
`guard.write` is the only path to a write: inside the observer's own state root, a symlink that leads out refused, written to a temporary file and moved into place with `os.replace`.
`guard.read_tail` reads at most the last 64 KiB of a transcript.
Never `claude`, never a relay binary, never `tmux`, never a signal, never a write in a repo, a worktree or another tool's state root.

## Design of record

[`design/observer-r1.md`](/design/observer-r1.md): the sources, the verdicts and their order, the report, the cursor, the findings, the guard, and the acceptance criteria.
The decisions in force are in [`DECISIONS.md`](/DECISIONS.md).

## Tests

Stdlib `unittest`, from `tests/`, with no network and no live state:

| file | what it pins |
|---|---|
| `tests/test_guard.py` | the source grep, the refusals with nothing started, `ps` and `git status` run for real, the write's root and symlink refusals and its atomic move, the 64 KiB tail by a counting opener |
| `tests/test_roots.py` | per root: the agentik name over the old one, the old name alone, the override over both, nothing created |
| `tests/test_cli.py` | `--version`, each verb's `--help` and options, the stubs' exit 2, `doctor`'s exits and JSON, and that `doctor` writes nothing |

```
python3 tests/run.py
python3 -m unittest tests.test_guard
make check
```

`make check` runs under `scripts/bounded`, in order: `test`, `lint`, `doclint`, `hygiene`, `validate`, `decisions`, then the README's freshness by its sidecar.

## Conventions shared with the sibling plugins

This plugin is one of five built to the same conventions, the agentik guide (`GUIDE.md` in agentik-commons).
`scripts/agentik` (the front door), `scripts/hygiene` (the name and path lint) and `scripts/bounded` are vendored from agentik-commons, their sha256 pinned in `scripts/vendored.sha256`, which `make check` verifies; `scripts/doclint` (charters, packets, links) is byte-identical across them, pinned by hash in the Makefile.
`scripts/hygiene` keeps only generic patterns. The private ones (a person, a private repo, a host, a domain) live outside it, in `$AGENTIK_HYGIENE_PRIVATE` or `~/.config/agentik/hygiene-private.tsv`, `group<TAB>regex` rows.
Without it the scan warns once and runs the generic groups; `--require-private` exits 2.
`scripts/bounded` holds `make check` to one run per tree and a 840 s wall, and holds its start under the load rule of GUIDE.md §5: while the 1-minute load is above 4 per core and the CPU's idle share is 25% or less, `bounded` holds the start, polling every 30 s, and after 600 s or at the wall, whichever comes first, exits 2 without running the command; an idle share above 25% at the first reading lets the command start at any load (two readings in a row once it waits), and an unreadable one leaves the load alone to decide.
Each README is rendered from its source, and the sidecar `design/readme/rendered.sha256` holds the two hashes `make check` reads.

| id | range | role |
|---|---|---|
| `agentik-session` | `>=2.0.0-alpha.1,<3.0.0` | the state root it reads: each session's stamps, meter, charter and respawn mark |
| `agentik-agents` | `^1.2` | the optional provider: `status --json` rows for each helper |
| `agentik-relay` | `^0.1` | the state root it reads: each night's `status.json`; the binary is never run |
| `respeak` | `^0.8` | the renderer this README's source is written for; this version's README is written by hand |

## What can go wrong

- `doctor` exits 2: the session state root is absent or unreadable. Set `AGENTIK_SESSION_STATE`, or install agentik-session.
- `status`, `report`, `watch` and `findings` exit 2 with `not in this slice`: they arrive with the verdicts.
- `make check` stops with `validate: unrun, no claude on PATH`: a machine without `claude` cannot validate the plugin, and the check reads unrun, not green.
- `make check` stops with `bounded: stop: lock`, `load` or `wall`: another check holds the tree, the machine is busy, or the wall passed; rerun later.
- `lint: pyflakes absent, compileall only`: the interpreter lacks pyflakes; the check still passes.
- A `guard.GuardError`: code asked for a child or a write the contract forbids; the message names it.

## Status

Status: version `0.1.0`, scaffold; the verdicts are the next slice.

| surface | state |
|---|---|
| The command line: five verbs, `--help`, `--version` | Working |
| `doctor` and the state-root resolver | Working |
| The guard: children, writes, the transcript tail | Working |
| The plugin: four commands and one skill | Working; the verbs behind three of them are stubs |
| `status`, `report`, `watch`, `findings`: the verdicts, the cursor, the report, the findings | Next slice |

## Layout

```
.hygiene-allow         the names scripts/hygiene permits, per path
CLAUDE.md              how a session in this repo works
DECISIONS.md           the decisions in force
Makefile               make check, make test, make doctor, make install, make readme
observer/              the package: cli, roots, guard
plugin/                the plugin, self-contained: what an install copies
plugin/commands/       status, report, findings, doctor
plugin/skills/observer the skill: the verdicts, the report, the rule
design/                the design of record and this README's source
docs/sibling.md        the shared conventions paragraph
scripts/               agentik, hygiene, bounded (vendored), doclint
tests/                 the unittest suite and its runner
history/               the sittings' charters and the session briefs
```

## License

[MIT](/LICENSE).
