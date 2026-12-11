# Sitting 2026-12-11-1: agentik-observer, rm-busy-hours-observer (the `demand` reader goes)

| item | value |
|---|---|
| goal | band.json's `demand` no longer read, per `design/packets/rm-busy-hours-observer.md`; `make check` green |
| budget | about 40 tool calls; the page current at each commit |
| pin | 66e0cad, branch `rm-busy-hours-observer` |
| window | 200k |
| agents | 0 |

## Done-ness
- [x] page written at open: this file; the packet committed first
- [x] R3 the demand cases out of `tests/test_verdict.py`: the fixture's `demand`, two band tests, the band name path; 93 OK at main's code
- [x] R1 `sources._demand` out; `session_band` holds no `demand` or `at` (only `band_part` read `at`); `TestSessionBandDemand` red at main's code, green after
- [ ] R2 `verdict.band_part` out
- [ ] R4 docs, the NICE_TO_HAVE row, version 0.10.3
- [ ] gate: `make check` queued last

## Handover
- R3 lands before R1: once `session_band` drops `demand` the old band assertions would read red

## Next act
R2: `band_part` out; its test was red at main's code.

## Choices
- none yet
