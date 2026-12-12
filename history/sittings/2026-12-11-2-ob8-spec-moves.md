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
- [x] R2 to R6, one commit: `sources.spec_reads` and its pins, `cli._checkouts`, `meta["spec"]` where `--ps` is absent, `verdict.spec_moves`, `cli._moves(spec=)` at its three readers, `doctor`'s `spec` row; the skill's paragraph; 17 of 17 green under 3.9 and 3.12.7, the suite 458 OK under 3.9
- [ ] the five review notes as wish-list rows
- [ ] R8 version 0.11.0, alone in the last commit
- [ ] gate: `make check` queued last

## Handover
- decide, owner: coordinator (consumer: R5): `report.band_line`'s `open question` phrase counts OPEN-QUESTIONS.md's blocks, not moves; a spec move counts in `headline.waits`, the glyph summary and `first:`, and the band's text names none alone
- decide, owner: coordinator (consumer: A14's file list): README.md is checked equal to `design/readme/source.md` by `design/readme/rendered.sha256`, so R1's README line also edits those two, outside may-touch

## Next act
The five review notes as NICE_TO_HAVE rows; A6's by-hand byte diff against the pin; A12; then R8.

## Choices
- `status --json` keeps no paste (slice 3 ruling 2): A2's paste is read in `report --json`'s `you`
- `doctor --json` keeps its keys (`tests/test_cli.py` pins them): the spec row is the table's
- the count move's repo and text: `requirements`, `requirements  N more moves`
- both forms run for a checkout even where the first timed out; the 4 s bound is checked before a checkout
