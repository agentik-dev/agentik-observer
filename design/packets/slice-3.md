# Packet slice-3: the live watch window (DRAFT; the successor sitting finishes it)

The owner's word, 2026-10-17 at 04:12, in the observer session: "I think that is fine to be read only but can we make the output more live so it doesn't just look like a log. It should carry information I should be aware of like stalled sessions, lines to feed in, ways to restart." At 04:15 the owner chose, in the selector, the dashboard among three shapes (the twelve-line report redrawn; the status table with a moves block). Entry 5 of `DECISIONS.md` records it; the successor writes it.

| item | value |
|---|---|
| branch | `slice-3`, a worktree under `.claude/worktrees/slice-3` |
| may touch | `observer/watch.py`, `observer/verdict.py`, `observer/report.py`, `observer/sources.py`, `observer/cli.py`, `observer/__init__.py`, `pyproject.toml`, `plugin/`, `tests/`, `design/readme/source.md`, `README.md`, `design/readme/rendered.sha256`, `design/observer-r1.md` (one dated note under §3.7) |
| wall | writes only in the worktree; the live state roots never read from a test; no network; no `claude`, no relay binary, no `tmux` |
| budget | 90 turns, 180k context |

## 1. What the source says (quoted)
- §3.7: "redrawing `status` every five minutes and appending to the record when any verdict changes". The owner's word above replaces "`status`" with the screen below; the record stays the log (§3.6).
- §3.5: "The You line names the session and the exact move: for a stopped loop, the loop line read from `ps`; for a `RESPAWN` under a STOP file, the file's path; for a stopped night, the relay's own resume line from `status.json`; for an open question, the repo and `/decisions:ask`". "A loop line longer than 120 characters is cut with `…`, and `status --json` holds it whole."
- §3.8: the guard is the only path to a subprocess and a write; nothing here adds either.

## 2. The screen (the owner's choice, made-up names)
```
Observer 04:11  4 sessions · 1 stuck · 1 waits on you · 2 busy       read 7 · every 60 s · Ctrl-C stops

YOU
 alpha    stalled at RESPAWN since 23:04 (5 h): its launcher reached its cap of 12 restarts in 24 h
          restart in its terminal:
          cd ~/code/alpha && agentik session run --chain nightly -- --model fable /loop Continue from the Next act of the newest history/sittings/*-nightly.md charter. …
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

## 3. Rulings (draft)
1. `watch` draws this screen, not the table: the header line (the report's headline, then `read N · every S s · Ctrl-C stops`), YOU, SESSIONS, CHANGES, TOOLS. On a TTY the screen is cleared and redrawn, the block names bold, `stuck` red and `waiting on you` yellow, none of it when `NO_COLOR` is set or stdout is a pipe (a blank line separates reads, as today). `--every` defaults to 60 (was 300). The record and `changes()` are unchanged.
2. A move gains `paste`: the exact line to feed in, or null. By move: stuck (a) the restart line of ruling 3; a stopped loop (WAITING 3, stuck (d), "no loop armed") the `/loop` line `loop_line` reads from `ps`; `RESPAWN under` a STOP file the file's path; a stopped night the relay's resume line; an open question `/decisions:ask` (its repo in the text); stuck (b) and (c), limited, STOPPED: null. `report` prints the You line as today (cut at 120) and `report --json`'s moves carry `paste` whole; `status --json` unchanged.
3. The restart line for stuck (a): `cd <repo> && agentik session run --chain <chain> -- <claude args>`. The claude args, first found wins: the launcher's `ps` line after its `--` when the launcher still runs (`session["process"]["launcher"]`); the session's own claude line's args; else `--model <start_model>` from the chain's last `restart` ledger row and the text `its start line is not on disk: add the /loop line`. The move's text names the cause when the ledger's last `restart` row for the chain has `restarts_24h >= cap`: "its launcher reached its cap of N restarts in 24 h"; else "no restart of chain X; look at its launcher's terminal" as today. The ledger row's shape: `{"kind": "restart", "chain", "seq", "at", "from_session", "to_session", "repo", "charter", "ended_by", "restarts_24h", "cap", "start_model"}`; `respawn.json`: `{"session", "charter", "written", "chain"}`.
4. CHANGES: the lines this run appended to the record, newest first, at most 8: `HH:MM  <repo>  <old verdict> → <new verdict>: <why>` (`old` from the previous read; the first read prints one line, `baseline at HH:MM: N sessions`); a session that left prints `→ gone`. Only this run's lines: `watch` never reads the record.
5. SESSIONS: one line per live session in `ORDER` (stuck, limited, waiting on you, idle, waiting on a helper, busy, unknown): the name padded to the longest, the verdict with its letter, `80%` when past the checkpoint, the why in short, `next:` the charter's next act cut to the width (`shutil.get_terminal_size((100, 24))`, 100 on a pipe); a helper folds in as `helper: <what>, N turns`. TOOLS: one line per sighting, `none` when empty.
6. The version is `0.3.0` in the three places; `SKILL.md` and `design/readme/source.md` describe the screen and `paste`; `README.md` the byte copy; the sidecar rewritten; §3.7 gains one dated note naming this packet. Entry 5 in `DECISIONS.md` under The shape (the successor writes it before the builder starts).
7. Tests in `tests/test_watch.py` and `tests/test_verdict.py`, each a named proof: the five blocks render from the fixtures on a pipe; a paste line is whole where the You line is cut; the restart line from each of its three sources (fixture additions: a launcher `ps` line with `--`, a ledger `restart` row with `restarts_24h` equal to `cap`); the cap cause in the text; CHANGES holds this run's appended lines only and the baseline line first; `NO_COLOR` strips the escapes; a narrow width cuts `next:` and never the paste line; `report --json` moves carry `paste`.
8. The CLI proof A9, on the fixtures as slice 2's A8: `watch --every 1 --ticks 2` prints the screen twice and exits 0; the record holds the same 14 lines as A8; no `last-look.json`.
9. The builder records each choice in its charter's Handover with its consumer, files what lies outside this packet, and names at most one open fork for the owner.

## 4. Interfaces (signatures, not prose)
`verdict.moves(session, verdict, name=None) -> [{rank, sid, repo, text, paste}]`; `verdict.restart_line(session) -> str | None`; `verdict.cap_reached(session) -> (int, int) | None`; `watch.screen(sessions, verdict_by_sid, moves, appended, previous, now, meta, width, color) -> list[str]` (pure); `watch.tick` prints `screen`; `report.render_json` moves carry `paste`; `cli` `--every` default 60.

## 5. Forbidden reads
As slice 2: a transcript beyond its last 64 KiB; any subagent transcript; the live state roots under `~/.local/state` from a test; other repos' files beyond agentik-commons' `GUIDE.md`; the owner's private context.

## 6. Report (capped)
At most six lines: the branch head sha, pass or fail per acceptance id, the test count, `make check`'s result, and the one open fork if any.

## 7. Left for the successor
The acceptance table (A1 to A9 with their commands); the fixture files to add; whether `report` itself prints the paste line under each You line (the designer leans yes, one extra line per move, inside the twelve-line cap counted as one); the refuter round after the builder's hand-back.
