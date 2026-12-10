# Sitting 2026-12-09-1: agentik-observer, au1b-auggie-sight (Auggie sessions in the observer)

| item | value |
|---|---|
| goal | Auggie sessions found, shown and metered per `design/packets/au1b-auggie-sight.md`; `make check` green |
| budget | about 60 tool calls; the page current at each commit |
| pin | 1360221, branch `au1b-auggie-sight` |
| window | 200k |
| agents | 0 |

## Done-ness
- [x] page written at open: this file; the packet committed first
- [ ] R1 the Node launcher form found; `tests/test_auggie.py` sources tests red at the pin, green after
- [ ] R2 the surfaces pinned by tests
- [ ] R3 version 0.10.2
- [ ] gate: `make check` queued last

## Handover
- most of the row landed in 0.9.2; the gap measured at the pin is the Node launcher form

## Next act
R1: commit `observer/sources.py` and the sources half of `tests/test_auggie.py`.

## Choices
- a `node` process counts as Auggie when its first non-flag word is a path named `auggie` or one under `@augmentcode/auggie/`; a node flag that takes a value (`--require x`) ends the search, so that form is not found
