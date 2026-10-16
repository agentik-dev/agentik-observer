---
status: draft
updated: 2026-10-16
---
# agentik-observer: a lightweight watcher over open sessions (observer r1)

r1, 2026-10-16, the first sitting's design of record. One refuter round before code (DECISIONS.md entry 3; the brief's rule 4). Examples use the made-up repos `alpha` (a repo whose unattended work runs as relay nights) and `beacon` (a repo driven by one self-paced loop with helpers).

## §1 The problem
The owner runs several long Claude Code sessions at once: self-paced `/loop` sittings under agentik-session's respawn launcher, each with Opus helpers, some driving agentik-relay nights. Knowing whether each one progresses took a hand-run observer: a model session open around the clock, waking every three hours, spending about 15k tokens of its own context plus two Opus helpers of 25k to 40k tokens each per check-in, and reporting in twelve lines. The owner wants the watching without that cost: for each open session, what it did since they last looked, what it waits on, and whether it is stuck, with their own moves first (entry 1).

Most of what the hand-run observer measured by reading transcripts is now written to disk by the tools the sessions run on. The session plugin stamps every session's activity, meter, charter and respawn mark; `agentik agents status` lists every live seat and helper; the relay publishes each night's status. What no tool does is join those facts to a verdict per session, say what changed since the owner last looked, and put the owner's move first.

## §2 What this is not
- Not a controller. It never stops, restarts, resumes, signals, prompts or writes into a watched session, its repo, its worktrees, or another tool's state directory (the brief's boundary). It reads.
- Not the fixer. A defect it sees in another agentik tool is a finding for agentik-hq (§3.6); the observer files it in its own state and nowhere else.
- Not a daemon and not a notifier. Nothing runs unless the owner runs it; `watch` is a foreground process (§3.7). Notifications are on hold.
- Not a second meter. It reads what agentik-session, agentik-agents and agentik-relay already measure and measures nothing twice. A transcript is read only as a fallback, and only its tail (§3.2).
- Not a model. The base reading is deterministic and costs no tokens. A model reads the report only when the owner asks a session to.

## §3 The design

### §3.1 The shape
A stdlib Python tool, `agentik-observer` on PATH (`agentik observer <verb>` through the front door), and a plugin `observer@agentik` whose commands wrap the verbs (GUIDE §1, §10). Verbs:

| verb | what it does | writes |
|---|---|---|
| `status [--json] [--all]` | one read: a table, one row per live session, its verdict and evidence; helpers under their seat | nothing |
| `report [--peek] [--since T] [--json]` | the twelve-line read, the owner's moves first (§3.5); moves the last-look cursor unless `--peek` | the cursor |
| `watch [--every N]` | redraws `status` every N seconds (default 300) and appends a report to its log whenever a verdict changes | its log |
| `findings [--json] [--clear ID]` | the tool-defect ledger (§3.6) | the ledger, on `--clear` |
| `doctor [--json]` | the state roots it can read, the tools it finds, the config it resolved | nothing |

Every verb takes `--help`; `--version` prints the version. Exit codes report the task (GUIDE §10): 0 done; 1 a check said no (`doctor` unwell, `report` with a stuck session when `--strict`); 2 usage or an unreadable state root; 3 not installed (the front door). No hooks, no agents, no Mod in r1: the observer is not in any watched session's hook chain, so installing it changes nothing in a session.

### §3.2 The sources, all read-only
The universe of sessions is the union of the live `claude` processes and the recent session state directories, less the sessions the ledger says have ended.

1. **Processes.** `ps -axo pid,ppid,etime,command`. A `claude` line with `--session-id <sid>` gives the sid, `--model`, and the first prompt, whose `/loop` line names the charter glob (`history/sittings/*-<chain>.md`). Its parent, when it is `agentik-session run --chain <chain>`, names the chain. The cwd comes from the state directory, not from `lsof`.
2. **The session plugin's state root**, `${XDG_STATE_HOME:-~/.local/state}/agentik-session`, else the old name's folder while only it exists. Per session `sessions/<sid>/`: `activity.json` (the main thread's last PreToolUse or prompt: event, tool, at), `helper-activity.json`, `turn-ended.json`, `calls/` (one file per helper call still open), `respawn.json` (the RESPAWN mark: charter, chain, written), `charter.json` (the live charter's path), `meter.json` (zone, `pct_context`, `pct_turns`, model, window, `builders`, `ts`, the transcript path), `request.json` (cwd, profile, model), `measure.json` (rate limits, cost). The account band: `admission/band.json`. The ledger `ledger.jsonl`: one row per ended session (the sid marks it ended) and the chains' `restart` and `stop` lines. Chains: `respawn/<chain>/STOP`, the owner's hold.
3. **The relay's state root**, `${XDG_STATE_HOME:-~/.local/state}/agentik-relay`, else the old name's folder: `nights/<night>/status.json` (night, state, reason, root, started, pid, rows: id, state, reason, turns, cost, acts, resume). The newest night whose `root` is a session's repo is that session's night. The relay ledger and logs are not read in r1; the relay binary is never run.
4. **The watched repo**, by file reads and three git reads: the charter `charter.json` names (else the newest file the loop line's glob matches, on main): its `## Next act` first line, its Done-ness count, its agents row; `git -C <repo> log --since=<cursor> --format=%h%x09%s main` for the commits since the last look; `git -C <repo> --no-optional-locks status --porcelain` for a dirty tree; `git worktree list --porcelain` for the worktrees. `OPEN-QUESTIONS.md`: the count of open questions, in the shape agentik-decisions' `new` writes.
5. **`agentik agents status --json --since <quiet>`**, an optional provider: when `agentik-agents` is on PATH, its rows give each helper's task, turns, cost and last tool; without it the observer shows helpers as the count in `meter.json`'s `builders` and the age of `helper-activity.json`. The observer never reads a subagent transcript itself.
6. **A transcript tail**, the fallback for a session with no stamps: the last 64 KiB of the transcript `meter.json` or `request.json` names, parsed for the last line of type `assistant` or `user` that carries a timestamp. The untimed line types (`api-request-blob`, `last-prompt`, `mode`, `permission-mode`, `atis-latch`, `file-history-snapshot`) are ignored, since an mtime alone lies. Never the whole file.

### §3.3 The verdicts
One per session, decided in this order; the first rule that fires wins, and every verdict carries its evidence (the file or field, and its age) so the owner can check it.

| verdict | rule | level |
|---|---|---|
| `gone` | the sid has a ledger row, or no process and no stamp within the horizon | |
| `stuck: <why>` | (a) `respawn.json` written more than `respawn.floor + respawn.settle + 600 s` ago, the session alive, no `restart` line for its chain since; (b) `activity.json` newer than `meter.json`'s `ts` by more than the quiet window and `turn-ended.json` older than both: a tool call open that long (a permission prompt, a hung command, a model stall); (c) the meter zone wind-down or beyond with no stamp within the quiet window; (d) the last tool `ScheduleWakeup`, the turn ended, and no stamp for longer than the wake ceiling: the wake did not come; (e) its night `stopped:<reason>` with a reason other than `queue-empty`, `count-reached` or `until-reached`, and no newer night for the repo | S2 |
| `waiting on you: <what>` | the Next act opens `WAITING 3` (or at the pacing's `waiting` count), `RESPAWN:` under a `STOP` file or with the chain stopped, or `STOPPED`; an open question in `OPEN-QUESTIONS.md`; or the turn ended, the last tool not `ScheduleWakeup`, and nothing for the quiet window: no loop is armed | S2 |
| `waiting on a helper` | a file in `calls/`, or `helper-activity.json` newer than `activity.json`, within the quiet window | |
| `busy` | a main stamp within the quiet window; or its night `running` with a row not idle | |
| `idle` | the last tool `ScheduleWakeup`, the turn ended, the wake still due | |

The quiet window is 30 minutes (`quiet_minutes`), the hand-run observer's measured threshold: a relay child can be silent about ten minutes during a check. The wake ceiling is 65 minutes (`wake_ceiling_minutes`), one hour of cache plus the slack the session plugin allows an idle wake (3300 s). The horizon for a stale state directory is six hours (`horizon_hours`). A `stuck` with a dirty worktree says so; a dirty tree alone is an attribute, not a verdict.

### §3.4 Since you last looked
The cursor is `<state>/last-look.json`: the time of the last `report`, and per session the charter's Done-ness count and the newest commit it saw. `report` prints per session the commits on the repo's main since the cursor (the count and the newest subject, cut at 80 characters), the Done-ness lines added, and the Next act when it changed. `--peek` reads without moving the cursor; `--since 3h` or `--since 14:00` overrides it once. A session the cursor has never seen shows its whole charter's Done-ness count and its last commit.

### §3.5 The report
The hand-run shape, kept because the owner already reads it: at most twelve lines, the owner's moves first, one line per session, and a tools line.

```
Observer 14:05: 3 sessions; 2 busy, 1 waits on you; nothing stuck
You: beacon stopped at its third WAITING (13:57); re-enter its loop in its terminal: /loop Continue from the Next act of the newest history/sittings/*-beacon.md charter.
alpha: busy; 4 commits since 11:00 (newest: act 5, the drain handle); night 2026-10-16-1 running, row wdrain green, wboot at turn 12; next: the gate
beacon: waiting on you; 2 commits since 11:00; Next act WAITING 3: the served plan; how to tell: make serve ran
Tools: none
```

The You line names the session and the exact move: for a stopped loop, the loop line read from `ps`; for a `RESPAWN` under a STOP file, the file's path; for a stopped night, the relay's own resume line from `status.json`; for an open question, the repo and `/decisions:ask`; for a stuck tool call, the tool and the time it opened. "nothing" when no move is the owner's. `report --json` gives the same facts as one object for a session that reads it.

### §3.6 Findings for agentik-hq
A defect the observer can see from its sources is appended to `<state>/findings.jsonl`, one line `{id, first_seen, last_seen, count, tool, level, what, evidence}`, deduplicated on `(tool, what)`: a chain stalled at RESPAWN (§3.3 a; agentik-session, S2); a night stopped on `lock-moved`, `measure-timeout` or a failure (agentik-relay, S2); a live session with no state directory while the plugin's root exists (agentik-session, S3); a stamp file unreadable or misshapen, or `meter.json` more than ten minutes behind `activity.json` while the session is busy (agentik-session, S4). `findings` prints them, `--clear <id>` removes one. agentik-hq's session reads the file; its design has the final word on the intake (its brief, Act 1), and the observer offers the file and the verb and writes in no repo.

### §3.7 The plugin and the watch
`plugin/.claude-plugin/plugin.json` names `observer`; `plugin/commands/{status,report,findings,doctor}.md`, each under 30 lines, run `agentik-observer <verb> $ARGUMENTS` and relay the output verbatim, with `allowed-tools: Bash(agentik-observer *)`; `plugin/skills/observer/SKILL.md` teaches a session what the verdicts mean and that it never runs the report on a loop of its own. No hooks, no agents.

Continuous watching is `agentik observer watch`: a foreground process in a terminal or a tmux window of the owner's, redrawing `status` every five minutes and appending a report to `<state>/reports/<date>.md` when any verdict changes (a session enters `stuck` or `waiting on you`, a night stops, a session is gone). No model and no tokens: this is what replaces the hand-run observer's three-hourly loop. A band above every session's prompt (one line: "3 sessions; 1 waits on you") is a candidate for r2 and goes to `NICE_TO_HAVE.md`.

### §3.8 What it never does
The safety contract, as code, not prose: one `guard.run(argv)` is the only path to a subprocess, and it refuses any program but `ps`, `git` (verbs `log`, `status --no-optional-locks --porcelain`, `worktree list`, `rev-parse`) and `agentik-agents status`; one `guard.write(path)` is the only path to a write, and it refuses any path outside `<state>` (`${XDG_STATE_HOME:-~/.local/state}/agentik-observer`, or `AGENTIK_OBSERVER_STATE`); the transcript reader opens with a 64 KiB cap. Never `claude`, never a relay binary, never `tmux`, never a signal, never a write in a repo, a worktree or another tool's state root. A test greps the source: `subprocess` appears in `guard.py` alone, and `open(..., "w")` and `os.replace` in `guard.py` alone.

### §3.9 What it cannot see
A session without the session plugin, beyond its transcript tail. What a helper is doing, beyond its task line. A usage-limit stop: the plugin's `limited.json` is owed (agentik-hq's queue, S34); when it ships, r2 reads it as a `waiting on the limit` verdict. The owner's intent: a session idle with no loop armed may be the owner typing, and the report says "no loop armed" rather than "stopped".

## §4 Configuration
`~/.config/agentik/observer/config.yaml`, flat `key: value` lines and `- item` lists, the subset the sibling plugins parse: `quiet_minutes: 30`, `wake_ceiling_minutes: 65`, `horizon_hours: 6`, `repos:` (an allowlist of repo paths; empty means every live session), `ignore_chains:`. Env: `XDG_STATE_HOME` honoured; `AGENTIK_OBSERVER_STATE` overrides the observer's own root; `AGENTIK_SESSION_STATE` and `AGENTIK_RELAY_STATE` override the roots it reads, for tests. No repo configuration: the observer watches repos and is not configured by them.

## §5 Where it lands (for the packet's drafter)
GUIDE §1: `observer/` (`__main__.py`, `cli.py`, `sources.py`, `verdict.py`, `report.py`, `cursor.py`, `findings.py`, `guard.py`), `plugin/`, `design/`, `tests/` with `fixtures/`: a state root with one session per verdict, a `ps` listing, a relay night, a repo with a charter and a git history; `Makefile` (check, test, lint, doclint, hygiene, validate, readme, install, doctor); `scripts/` vendored from agentik-commons by its `sync`; `make install` puts `agentik-observer` in `~/.local/bin`. Tests are stdlib `unittest` from `tests/`, effects faked, a fake `agentik-agents` on a temporary PATH, no network, no quota (GUIDE §4).

## §6 Acceptance criteria
The first slice (Act 2) watches one session end to end; its packet carries these lines.
1. `agentik observer status --json` over the fixture root lists the live session with sid, repo, model, zone, verdict and evidence; `tests/test_status.py::TestStatus::test_one_busy_session`.
2. Every verdict has one fixture and one named test: busy, idle, waiting on a helper, waiting on you (WAITING 3; an open question; no loop armed; RESPAWN under STOP), stuck (a, b, c, d, e), gone; `tests/test_verdict.py`, twelve tests.
3. `report` prints at most twelve lines with the You line second and moves the cursor; `report --peek` leaves the cursor; `tests/test_report.py`, three tests.
4. The guard: `subprocess` only in `guard.py`; `guard.run` refuses a program or a git verb outside the allowlist; `guard.write` refuses a path outside the state root; `tests/test_guard.py`, three tests.
5. The transcript fallback reads at most 64 KiB of a 1 MiB fixture, counted by a wrapping opener; `tests/test_sources.py::TestTranscriptTail`.
6. `doctor` exits 0 with a readable session state root, 2 without; two tests.
7. `make check` green; `scripts/hygiene --repo .` finds nothing outside the allowlist; each command file under 30 lines; the skill's description under 200 characters.
8. The live proof (Act 3, by hand, read-only): `agentik observer status` on the owner's machine lists every live `claude` the `ps` line names, and `report --peek` agrees with the hand-run observer's last check-in on the watched sessions' states.

## §7 Proofs owed
Each invariant is one named test (GUIDE §4): the verdict order (a fixture that fires two rules shows the earlier); the quiet window at its edge (a stamp 29 and 31 minutes old); the untimed transcript lines ignored; the ledger row ends a session with a live state dir; the join of a night to a repo by `root`; the cursor's first look; the twelve-line cap with twelve sessions (the report folds the busy ones into one line); the agents provider absent and present; the old state-root names read while only they exist.

## §8 Owed elsewhere
- agentik-hq: the intake of `findings.jsonl` (its design, Act 1). Until it is settled, the observer's report carries the Tools line and the owner reads it.
- agentik-session: the stamp files' shapes are read as the plugin writes them today and pinned by fixture here; a change is a finding. `limited.json` on a usage limit, when it ships, gives r2 a verdict.
- agentik-agents: `status --json`'s row shape (`id, session_id, agent_id, parent, lane, model, started, elapsed_s, turns, context, window, cost_usd, last_tool, last_tool_at, state, what`) is read as a contract and pinned by fixture.
- agentik-relay: `status.json`'s `root` and `rows[].resume` are read as the join and the owner's door; pinned by fixture.
- agentik-commons: the marketplace entry `observer@agentik` once the plugin ships.

## §9 Choices made inside the owner's word (for the refuter)
1. **Files, not verbs.** The observer reads the siblings' state files rather than running their verbs: the relay binary is never run (the boundary), `agentik session status` reads its own session only, and a file read costs nothing. The exception is `agentik agents status --json`, taken as an optional provider because it already derives helper rows from subagent transcripts the observer refuses to read.
2. **No daemon, no hooks, no Mod.** `watch` is a foreground process the owner starts. A band is r2.
3. **Findings in a file the observer owns**, never a write into a repo: agentik-hq's one-writer rule, and entry 2.
4. **The thresholds** come from measured practice: 30 minutes from the hand-run observer; 65 minutes from the session plugin's idle-wake ceiling.
5. **The report shape** is the hand-run observer's, since the owner reads it already.
6. **stdlib Python**, like session, decisions and respeak: a reader of JSON and text files, where Go buys nothing.
7. **Live before stale.** A session is live by a process or a fresh stamp and ended by a ledger row; a stale directory without either is not shown unless `--all`.
8. **The old state-root names** are read while only they exist, as the siblings do; the hygiene `renamed` group needs one allow row for that line of code, with its reason.
