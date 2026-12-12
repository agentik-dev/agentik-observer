# Sitting 2026-12-11-2: agentik-observer, ob8-spec-moves (the spec tool's answers as moves)

| item | value |
|---|---|
| goal | `agentik-spec`'s waiting revisions, held ids and open proposals shown as moves, per `design/packets/ob8-spec-moves.md`; `make check` green |
| budget | about 90 tool calls; the page current at each commit |
| pin | d087aba, branch `ob8-spec-moves` |
| window | 200k |
| agents | 0 |

## Done-ness
- [x] page written at open: this file; the packet committed first
- [x] R1 the guard: `agentik-spec` and its two forms, the `<dir>` placeholder (`guard.DIR`, `guard.valid_dir`, `guard.CONTROL`); `tests/test_ob8_spec_moves.py` whole, 13 of 17 red at the pin's code; `tests/test_guard.py`'s table pin gains the program; README's guard paragraph
- [ ] R2 to R5 the read and the moves
- [ ] R6 `doctor`'s row
- [ ] the five review notes as wish-list rows
- [ ] R8 version 0.11.0, alone in the last commit
- [ ] gate: `make check` queued last

## Handover
- decide, owner: coordinator (consumer: A14's file list): README.md is checked equal to `design/readme/source.md` by `design/readme/rendered.sha256`, so R1's README line also edits those two, outside may-touch

## Next act
R2 to R5: `sources.spec_reads`, `verdict.spec_moves`, `cli._moves`' `spec` and its three readers.

## Choices
- none yet
