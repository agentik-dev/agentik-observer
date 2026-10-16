# Packet slice-1: the first slice of agentik-observer, one session watched end to end

## 1. Scope
The verbs `status`, `report` and `findings` of observer-r1 (§3.1 to §3.6, §3.8), over the fixture state root in `tests/fixtures/`, and the live proof by hand. Not in this packet: `watch`, the plugin skill's prose beyond the verdict names, the README's re-render (the sidecar is updated by hand as GUIDE §6 allows).

## 2. Design of record
`design/observer-r1.md`, read by section: §3.2 (sources), §3.3 (verdicts), §3.4 (the cursor), §3.5 (the report and how lines fold), §3.6 (findings), §3.8 (the guard), §6 (acceptance), §7 (proofs owed), §9 and §10 (the choices and the refuter's amendments). The builder decides inside it and records each choice in the charter's Handover with its consumer; at most one open fork for the owner.

## 3. May touch
`observer/sources.py`, `observer/verdict.py`, `observer/report.py`, `observer/cursor.py`, `observer/record.py`, `observer/cli.py` (the `status`, `report` and `findings` verbs replace their stubs; `watch` stays a stub), `observer/guard.py` (only to admit `git -C <repo> worktree list --porcelain` if the scaffold's allowlist lacks it), `tests/test_sources.py`, `tests/test_verdict.py`, `tests/test_report.py`, `tests/test_cursor.py`, `tests/test_record.py`, `tests/test_guard.py` (the AST walk of §3.8 if the scaffold's grep test is weaker), `tests/fixtures/README.md` (additions only), `plugin/skills/observer/SKILL.md` (the verdict list only), `design/readme/source.md`, `README.md`, `design/readme/rendered.sha256`, `history/sittings/*.md`, `history/sessions/NEXT`.

## 4. The shape
- `sources.py`: pure readers, each taking paths and returning dicts, no verdicts: `processes(ps_text)` (sid from `--session-id` or `--resume`, model, the first prompt, the parent's launcher form and `--chain`, every pid), `session_dir(root, sid)` (every stamp as an epoch float or None; `limited`, `respawn`, `charter`, `meter`, `request`, `resolved`'s `session.respawn`), `ledger(root)` (session rows by sid with `ended`; chain lines), `stop_files(root)` (path and mtime per chain), `nights(relay_root)` (one per root: the newest by name, its state, reason, pid, mtime, rows), `charter(path)` (Next act first line, Done-ness count, agents row), `open_questions(repo)` (the `## N.` blocks with an empty answer), `transcript_tail(path)` (through `guard.read_tail`, the last timestamped assistant or user line, the untimed types ignored), `agents_status()` (through `guard.run`, None when the tool is absent), `git_*` (through `guard.run`: log since, dirty, worktrees).
- `verdict.py`: `decide(session, now, config) -> Verdict(name, why, level, evidence, attributes)`, the table of §3.3 in its order, each rule one function with the rule's letter in its name; `attributes` holds `past 80%` and `dirty`; an open question goes to `moves`, not the verdict.
- `cursor.py`: `read()`, `write(now, per_session)` through `guard.write`; `since(session)`.
- `record.py`: `append(lines)` adds session and tool lines to `<state>/record.jsonl` through `guard.write` (read the file, add, rewrite atomically; §3.6's two shapes); `read(since=None)`.
- `report.py`: `lines(sessions, verdicts, moves, since, now) -> list[str]`, at most twelve, the You lines and the folding of §3.5; `render_json`.
- `cli.py`: `status` prints the table (sid cut to 8, repo name, model short, zone, verdict, evidence) or `--json`; `report` prints the lines, moves the cursor unless `--peek`, appends one session line per session and a tool line per sighting to the record; `findings` prints the record's tool lines. Exit 0 whatever the verdicts; 2 when the session root is unreadable.
- Every time comparison takes `now` as a parameter; the CLI passes `time.time()`; tests pass the fixtures' NOW, `2026-10-16T12:00:00Z`.

## 5. Acceptance
| id | line | baseline on main | want |
|---|---|---|---|
| A1 | `python3 tests/run.py tests.test_status 2>&1 \| grep -cE '^OK'` | 0 | 1 |
| A2 | `python3 -m unittest tests.test_verdict -v 2>&1 \| grep -c ' \.\.\. ok$'` | 0 | at least 16 |
| A3 | `python3 -m unittest tests.test_report -v 2>&1 \| grep -c ' \.\.\. ok$'` | 0 | at least 3 |
| A4 | `python3 -m unittest tests.test_guard -v 2>&1 \| grep -c ' \.\.\. ok$'` | measured | at least 4 |
| A5 | `python3 -m unittest tests.test_sources -v 2>&1 \| grep -c ' \.\.\. ok$'` | 0 | at least 8 |
| A6 | `AGENTIK_SESSION_STATE=tests/fixtures/state/session AGENTIK_RELAY_STATE=tests/fixtures/state/relay AGENTIK_OBSERVER_STATE=$(mktemp -d) python3 -m observer status --json --ps tests/fixtures/ps.txt --now 2026-10-16T12:00:00Z \| python3 -c 'import sys,json; d=json.load(sys.stdin); print(len(d["sessions"]))'` | error | the fixture's live count |
| A7 | `... python3 -m observer report --peek --ps tests/fixtures/ps.txt --now 2026-10-16T12:00:00Z \| wc -l` (the A6 environment) | error | at most 12 |
| A8 | `grep -c 'subprocess' observer/sources.py observer/verdict.py observer/report.py observer/cursor.py observer/record.py observer/cli.py \| grep -vc ':0$'` | 0 | 0 |
| A9 | `python3 -m unittest tests.test_record -v 2>&1 \| grep -c ' \.\.\. ok$'` | 0 | at least 3 (a session line's keys, a tool line's keys, `status` writes nothing) |
| verify | `make check` | green on main | green |

`--ps <file>` and `--now <iso>` are test hooks on `status` and `report`, documented in `--help` as such; without them the CLI runs `ps` and reads the clock.

## 6. Never
Never write outside the worktree, never push, never merge. Never run `claude` except `claude plugin validate plugin/` and `make check`'s own validate. Never run `agentik relay` or `relay` with `run`, `plan`, `gate`, `stop`, `kill`, `clean` or `resume`; never build or run a relay binary. Never write under `~/.local/state` except the observer's own root, and in tests only under a temporary `AGENTIK_OBSERVER_STATE`. Never signal a process. Never read a transcript whole: `tail -c 65536`. No person's name, email, hostname, owner path or private repo name in any file; the fixtures are synthesized. One `make check` on this Mac at a time: look with `pgrep -fl 'make (check|test)'` first.
