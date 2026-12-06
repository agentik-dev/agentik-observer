# agentik-observer: nice to have

Findings that block nothing.

- S4 `(week resets HH:MM)` names no day though the reset can be six days off, where the session line says `Fri 13:00`: the ask's form is kept; a day would read better, and agentik-hq owns that wording. Repro: a limited session on a `none` login.
- S4 A You line cuts at 120 characters, so a long session name can lose the band's end. Repro: a limited `none` session whose name passes about 25 characters, under `report`.
- S4 `parse_iso` reads a zoneless time as UTC where the session line refuses it, so a zoneless `demand.until` shows a band there and none on the session line. Repro: `demand.until` `2026-10-16T20:00:00` still ahead.
- S4 A relay night `paused:usage-limit` never reads `limited`, on any login: only a stopped night does. Repro: a night status of `paused:usage-limit` beside a quiet sitting.
- S4 On a Max login a `server_error` still reads `it waits on the reset`, which is not what holds it: left as it is, since the Max reading stays byte for byte. Repro: `limited.json` with `error` `server_error` on a band with no `window`.

- S4 `make check` runs neither `scripts/plugin-version-check` nor `scripts/plugin-description-bytes`, which the guide's section 5 names for a repo with a `plugin/`; the sync of 2026-11-12 vendored both. The first reads red until the next version, since the band's test changed under `plugin/` at 0.5.1 and a test's edit moved no version. Repro: `scripts/plugin-version-check`.
- S4 `scripts/recordlint`, vendored by the same sync, skips `HANDOFF.md` and `NICE_TO_HAVE.md`, neither holding its canonical header row, and `make doclint` does not run it. Repro: `scripts/recordlint`.
- S4 The vendored `scripts/bounded` passes `Popen(process_group=0)`, which needs Python 3.11, so `make check` (which runs under it) and `make check-unlocked` stop on the macOS system Python 3.9.6 at `validate`; the 3.9 floor is covered only by `/usr/bin/python3 tests/run.py`. Repro: `PY=/usr/bin/python3 make check-unlocked`. The script is agentik-commons' canonical copy, so the fix is there.
- S4 `tests/test_verdict.py::test_none_a_null_p_is_never_zero` asserts `5h` is absent from output that includes the random temporary directory name, so it fails on a draw like `observer-test-p44d5h9x`. Repro: run the test until the `mkdtemp` suffix holds `5h`, or patch the suffix.
