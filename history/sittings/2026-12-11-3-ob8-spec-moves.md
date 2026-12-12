# Sitting 2026-12-11-3: agentik-observer, ob8-spec-moves fix of review 1

| item | value |
|---|---|
| goal | review 1's block and the amended packet's R5a, R9, R10, A2, A13 to A16 on branch `ob8-spec-moves`; `make check` green |
| budget | about 45 tool calls; the page current at each commit |
| pin | 5274843 (the cut of this round), branch `ob8-spec-moves` |
| window | 200k |
| agents | 0 |

## Done-ness
- [x] page written at open: this file; the amended packet committed first
- [x] R5a the band's line and the glyph count each spec move as an open question (`report.spec_questions`, `verdict.SpecMove`); A15 red at 5274843 (2 tests), then green; A16's three tests and A9's new lines in the same commit, red until R9
- [x] R9 a key through `term.clean`, a key or path it would change never pasted; `look(spec=False)` from `inspect`; A16 red at 5274843 (3 tests), then 22 of 22 green under 3.9 and 3.12.7
- [x] A2's test reads the paste in `report --json` and pins `status --json` with no paste (landed in the R5a commit, with A9's lines)
- [ ] four wish-list rows for review 1's N2, N3, N6, N7; no code
- [ ] R10 version 0.11.1, alone in the last commit
- [ ] gate: `make check` queued last

## Handover
- none yet

## Next act
The four wish-list rows, then the version 0.11.1 alone, then the gates and `make check` queued.

## Choices
- a spec move is a `verdict.SpecMove`, a dict subclass: the JSON bytes of a move stay R3's, and a resource move (rank 3, no sid) stays out of the count, so R7 holds
- the glyph adds the spec moves to the open questions; where both are 0 its pin fallback stands
- the count move (`requirements  N more moves`) counts as one, as each move does
- a key shown is `term.clean`'s text stripped, so a trailing line break leaves no double space; a paste needs `term.clean(x) == x` of its key and path, so a direction or zero-width character also gives `status --check`

## Exit
- open
