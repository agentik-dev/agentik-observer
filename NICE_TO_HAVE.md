# agentik-observer: nice to have

Findings that block nothing.

- S4, slice-5: the packet's §6 Report asks for A1 to A12 while its acceptance row lists A1 to A11 (band-r1 §6 line 12, `make validate` and `make modtest`, sits in its verify row); name A12 in the row, or read A1 to A11 in §6.
- S4, the takeover day (sitting 7, tick 6): a session whose state directory is under a minute old and has no stamp yet reads `unknown: no stamp` for one tick, then busy; the live watch recorded two on 2026-10-17. A `starting` verdict for a stampless directory younger than the watch period would read truer than `unknown`.
