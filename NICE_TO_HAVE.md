# agentik-observer: nice to have

Findings that block nothing.

- S4, slice-5: the packet's §6 Report asks for A1 to A12 while its acceptance row lists A1 to A11 (band-r1 §6 line 12, `make validate` and `make modtest`, sits in its verify row); name A12 in the row, or read A1 to A11 in §6.
- S4, the takeover day (sitting 7, tick 6): a session whose state directory is under a minute old and has no stamp yet reads `unknown: no stamp` for one tick, then busy; the live watch recorded two on 2026-10-17. A `starting` verdict for a stampless directory younger than the watch period would read truer than `unknown`.
- S4, the takeover day (sitting 8, tick 8): a sitting that armed `ScheduleWakeup` and has a helper busy reads `idle`, since the verdict table puts `idle` before `waiting on a helper` (design/observer-r1.md, the verdict table: the sitting put itself to sleep); the helper line under its row carries the fact, and the report folds the session under `idle:`. Two live sessions read so at 18:05. The owner may prefer `waits on a helper` to win for a sleeping sitting: one order change in `watch.py`'s ORDER and the table, one fixture.
