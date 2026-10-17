# Packet slice-3: the live watch window

The owner's word, 2026-10-17 at 04:12, in the observer session: "I think that is fine to be read only but can we make the output more live so it doesn't just look like a log. It should carry information I should be aware of like stalled sessions, lines to feed in, ways to restart." At 04:15 the owner chose, in the selector, the dashboard among three shapes (the twelve-line report redrawn; the status table with a moves block). Entry 5 of `DECISIONS.md` records it, and entry 4's provenance notes the amendment.

| item | value |
|---|---|
| from | `DECISIONS.md` entry 5; `design/observer-r1.md` §3.5, §3.7, §3.8; `design/packets/slice-2.md` §2 rulings 1 to 5 (the loop, the record, the hooks); `tests/kit.py` |
| pin | this repo's `main` at 76bcd9a (entry 5 written, 155 tests); worktree `.claude/worktrees/slice-3`, branch `slice-3` |
| wall | this repo only, writes only in the worktree; no push, `--amend`, rebase or merge; never `claude` except `claude plugin validate plugin/`; never a relay verb that changes state, never a relay binary, never `tmux`, never a signal; never `watch` without `--ticks`; never a write under `~/.local/state` except a temporary `AGENTIK_OBSERVER_STATE`; the live state roots never read from a test; never a transcript whole; no network; no person, email, hostname, owner path or private repo name in any file; one `make check` on this Mac at a time (`pgrep -fl 'make (check\|check-unlocked\|test)'` first); `DECISIONS.md`, `OPEN-QUESTIONS.md` and `CLAUDE.md` untouched |
| may touch | `observer/watch.py`, `observer/verdict.py`, `observer/report.py`, `observer/sources.py`, `observer/cli.py`, `observer/__init__.py`, `pyproject.toml`, `plugin/.claude-plugin/plugin.json`, `plugin/skills/observer/SKILL.md`, `plugin/commands/report.md`, `tests/test_watch.py`, `tests/test_verdict.py`, `tests/test_report.py`, `tests/test_sources.py`, `tests/test_cli.py`, `tests/kit.py` (additions), `tests/fixtures/ps.txt`, `tests/fixtures/state/session/ledger.jsonl`, `tests/fixtures/sessions.json`, `tests/fixtures/README.md`, `design/readme/source.md`, `README.md`, `design/readme/rendered.sha256`, `design/observer-r1.md` (one dated note under §3.7 only), `history/sittings/*.md` |
| acceptance | §7 |
| budget | 90 turns, `claude-opus-5-5`, 180k context; one commit per item; the charter under 4 KB |
| verify | `make check` on the branch, once, when no other make runs; the coordinator runs it again on main before the merge |

## 1. What the source says (quoted)
- §3.7: "redrawing `status` every five minutes and appending to the record when any verdict changes". The owner's word above replaces "`status`" with the screen below; the record stays the log (§3.6).
- §3.5: "The You line names the session and the exact move: for a stopped loop, the loop line read from `ps`; for a `RESPAWN` under a STOP file, the file's path; for a stopped night, the relay's own resume line from `status.json`; for an open question, the repo and `/decisions:ask`". "A loop line longer than 120 characters is cut with `…`, and `status --json` holds it whole."
- §3.8: the guard is the only path to a subprocess and a write; nothing here adds either.
- Entry 5: "each move with the exact line to paste printed whole on its own line"; "`report` the twelve-line read, which gains the paste line under each You line".

## 2. The screen (the owner's choice, made-up names)
```
Observer 04:11  4 sessions · 1 stuck · 1 waits on you · 2 busy       read 7 · every 60 s · Ctrl-C stops

YOU
 alpha    stalled at RESPAWN since 23:04 (5 h): its launcher reached its cap of 12 restarts in 24 h
          restart in its terminal:
          cd <repo> && agentik session run --chain nightly -- --model fable /loop Continue from the Next act of the newest history/sittings/*-nightly.md charter. …
 alpha    open question 63 and 4 more
          /decisions:ask in alpha
 beacon   open question 4 and 1 more
          /decisions:ask in beacon

SESSIONS
 alpha    stuck (a)   RESPAWN 23:04, no restart of chain nightly       next: RESPAWN: cut the survey's remaining…
 beacon   idle        wake due 04:13; night stopped: count-reached, 2 green   next: RESPAWN (73%): chain-n54…
 gamma    busy        Bash 0 min · helper: Build packet g-12, 74 turns          next: g-13's hand-back…
 delta    busy  80%   AskUserQuestion 0 min                                    next: Stage 3…

CHANGES
 04:03  gamma    busy → idle
 03:58  alpha    busy → stuck (a): RESPAWN written 23:04, no restart of chain nightly

TOOLS
 chain nightly stalled at RESPAWN (23:04)
```
Every line under a YOU move is the line to paste, printed whole on its own line, never cut; the `…` above stands for the rest of a real loop line. The `next:` text is cut to the terminal's width; a paste line never is.

## 3. Rulings
1. `watch` draws this screen, not the table: the header line (the report's headline, then `read N · every S s · Ctrl-C stops`), YOU, SESSIONS, CHANGES, TOOLS. On a TTY the screen is cleared and redrawn, the block names bold, `stuck` red and `waiting on you` yellow, none of it when `NO_COLOR` is set or stdout is a pipe (a blank line separates reads, as today). `--every` defaults to 60 (was 300). The record and `changes()` are unchanged; the watch line of slice 2 goes, its facts now in the header.
2. A move gains `paste`: the exact line to feed in, or null. By move: stuck (a) the restart line of ruling 3; a stopped loop (WAITING 3, stuck (d), "no loop armed") the `/loop` line `loop_line` reads from `ps`; `RESPAWN under` a STOP file the file's path; a stopped night the relay's resume line; an open question `/decisions:ask` (its repo in the text); stuck (b) and (c), limited, STOPPED: null. `report` prints the You line as today (cut at 120) and, under each You line whose move has a paste, one line of two spaces and the paste whole, never cut; the twelve-line cap counts a You line and its paste line as one. `report --json`'s `you` moves carry `paste` whole; `status --json` unchanged.
3. The restart line for stuck (a): `cd <repo> && agentik session run --chain <chain> -- <claude args>`, `<repo>` the session's repo path. The claude args, first found wins: the launcher's `ps` line after its `--` when the launcher still runs (`session["process"]["launcher"]` gains `args`, the text after `--`); the session's own claude line's words after the program word with `--session-id <sid>` or `--resume <sid>` dropped, when any remain; else `--model <start_model>` from the chain's last `restart` ledger row and the text `its start line is not on disk: add the /loop line`. The move's text names the cause when the chain's last `restart` row has `restarts_24h >= cap`: "its launcher reached its cap of N restarts in 24 h"; else "no restart of chain X; look at its launcher's terminal" as today. `sources.ledger` keeps a chain line's `restarts_24h`, `cap`, `start_model` and `repo` too. The live row's keys, read once on 2026-10-17: `at, cap, chain, charter, charter_sha256, ended_by, from_session, kind, model, profile, repo, restarts_24h, seq, sitting_seconds, start_model, to_session`; `respawn.json`: `{"session", "charter", "charter_sha256", "written", "chain"}`.
4. CHANGES: the lines this run appended to the record, newest first, at most 8: `HH:MM  <repo>  <old verdict> → <new verdict>: <why>` (`old` from the previous read; the first read prints one line, `baseline at HH:MM: N sessions`); a session that left prints `→ gone`. Only this run's lines: `watch` never reads the record.
5. SESSIONS: one line per live session in `ORDER` (stuck, limited, waiting on you, idle, waiting on a helper, busy, unknown): the name padded to the longest, the verdict with its letter, `80%` when past the checkpoint, the why in short, `next:` the charter's next act cut to the width (`shutil.get_terminal_size((100, 24))`, 100 on a pipe); a helper folds in as `helper: <what>, N turns`. TOOLS: one line per sighting, `none` when empty.
6. The version is `0.3.0` in `observer/__init__.py`, `pyproject.toml` and `plugin/.claude-plugin/plugin.json`; `test_version` follows. `SKILL.md` and `design/readme/source.md` describe the screen and `paste`; `README.md` is the byte copy; the sidecar is rewritten (`shasum -a 256 design/readme/source.md README.md > design/readme/rendered.sha256`); §3.7 gains one dated note naming this packet. Entry 5 is in `DECISIONS.md` already (the pin); the builder does not touch the ledger.
7. Tests in `tests/test_watch.py`, `tests/test_verdict.py` and `tests/test_report.py`, each a named proof: the five blocks render from the fixtures on a pipe; a paste line is whole where the You line is cut; the restart line from each of its three sources (§8's fixtures; a test rewrites the `ps` text in its copy for sources 2 and 3); the cap cause in the text; CHANGES holds this run's appended lines only and the baseline line first; `NO_COLOR` strips the escapes; a narrow width cuts `next:` and never the paste line; `report` prints the paste line under its You line; `report --json` moves carry `paste`. The guard's AST walk and grep stay green: no `os.open`, no append-mode `open`, no subprocess outside `guard.py`.
8. The CLI proof A9, on the fixtures as slice 2's A8: `watch --every 1 --ticks 2` prints the screen twice and exits 0; the record holds the same 14 lines as A8; no `last-look.json`; `report --json --peek` holds a move with a `paste`.
9. The builder records each choice in its charter's Handover with its consumer, files what lies outside this packet in `NICE_TO_HAVE.md`, and names at most one open fork for the owner.

## 4. Interfaces (signatures, not prose)
`verdict.moves(session, verdict, name=None) -> [{rank, sid, repo, text, paste}]`; `verdict.question_moves(sessions)` likewise; `verdict.restart_line(session) -> str | None`; `verdict.cap_reached(session) -> (int, int) | None`; `watch.screen(sessions, verdict_by_sid, moves, appended, previous, now, meta, width, color) -> list[str]` (pure); `watch.tick` prints `screen`; `report.you_lines(moves, paste=False)`; `report.render_json` moves carry `paste`; `sources.processes` launcher dicts carry `args`; `cli` `--every` default 60.

## 5. Forbidden reads
As slice 2: a transcript beyond its last 64 KiB; any subagent transcript; the live state roots under `~/.local/state` from a test; other repos' files beyond agentik-commons' `GUIDE.md`; the owner's private context.

## 6. Report (capped)
At most six lines: the branch head sha, pass or fail per acceptance id, the test count, `make check`'s result, and the one open fork if any.

## 7. Acceptance
Each command runs at the worktree's root; the baseline is `main` at the pin.

| id | command | reads | baseline |
|---|---|---|---|
| A1 | `python3 -m unittest -v tests.test_watch -k test_ 2>&1 \| grep -c ' \.\.\. ok$'` | 22 or more | 16 |
| A2 | `python3 -m unittest -v tests.test_verdict -k test_ 2>&1 \| grep -c ' \.\.\. ok$'` | 42 or more | 37 |
| A3 | `python3 -m unittest -v tests.test_report -k test_ 2>&1 \| grep -c ' \.\.\. ok$'` | 12 or more | 10 |
| A4 | `grep -c '0\.3\.0' observer/__init__.py pyproject.toml plugin/.claude-plugin/plugin.json \| grep -c ':0$'` | 0 | 3 |
| A5 | `grep -c 'default=60' observer/cli.py` | 1 | 0 |
| A6 | `grep -c 'paste' plugin/skills/observer/SKILL.md design/readme/source.md README.md \| grep -c ':0$'` | 0 | 3 |
| A7 | `python3 -m unittest -v tests.test_guard tests.test_cli tests.test_sources -k test_ 2>&1 \| grep -c ' \.\.\. ok$'` | 65 or more | 65 |
| A8 | `shasum -c --status design/readme/rendered.sha256 && grep -c 'slice-3' design/observer-r1.md` | 1 or more | 0 (the sums pass) |
| A9 | by hand, ruling 8: `AGENTIK_SESSION_STATE=tests/fixtures/state/session AGENTIK_RELAY_STATE=tests/fixtures/state/relay AGENTIK_OBSERVER_STATE=$(mktemp -d)` with `--ps tests/fixtures/ps.txt --now 2026-10-16T12:00:00Z`, PATH without `agentik-agents`, `TZ=UTC`: `watch --every 1 --ticks 2` prints each block name twice, exits 0; `wc -l < $AGENTIK_OBSERVER_STATE/record.jsonl` reads 14; no `last-look.json`; `report --json --peek \| grep -c '"paste": "'` reads 1 or more | as stated | the table twice, 14, none, 0 |

## 8. Fixtures to add
- `tests/fixtures/ps.txt`: a launcher line, pid 5669 under 908, elapsed `02:40:10`, in the module form with `--chain alpha-orchestrator -- --model fable /loop …` and the same loop text as pid 5670; pid 5670's ppid becomes 5669. `stuck-respawn-stall` keeps its verdict and chain; its restart line now reads from its launcher (source 1). A test drops the 5669 line to read source 2, and rewrites 5670's line to a bare `claude --session-id <sid>` to read source 3.
- `tests/fixtures/state/session/ledger.jsonl`: one `restart` row for chain `alpha-orchestrator`, seq 4, at `2026-10-16T09:20:00+00:00` (the stall's sitting started 160 min before NOW), `from_session` a fresh UUID4, `to_session` the stall's sid, `profile` orchestrator, `repo` alpha, `charter` the alpha orient charter under `/opt/work`, a random `charter_sha256`, `sitting_seconds` 1200, `ended_by` launcher, `restarts_24h` 12, `cap` 12, `start_model` fable, `model` claude-fable-5-1. No existing fixture's verdict changes; `sessions.json`'s verdicts hold.
- `tests/fixtures/README.md`: the stall's row names launcher pid 5669; the ledger paragraph names the cap row; "the third launcher" becomes the count of four.

## 9. The refuter round
After the builder's hand-back the coordinator runs `make check` on the branch, then one read-only refuter (`relay:adversary`) over the branch against this packet and `DECISIONS.md`: numbered findings, each with a reproduction; a finding blocks only on an unmet acceptance line, a bug or failing test, or a conflict with the ledger; the rest goes to `NICE_TO_HAVE.md`. One fix round, then the merge, `make check` on main, `make install`, and the live proof `watch --every 1 --ticks 2` read-only on the live roots.
