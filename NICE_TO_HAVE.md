# agentik-observer: nice to have

Findings that block nothing.

- S4 `(week resets HH:MM)` names no day though the reset can be six days off, where the session line says `Fri 13:00`: the ask's form is kept; a day would read better, and agentik-hq owns that wording. Repro: a limited session on a `none` login.
- S4 A You line cuts at 120 characters, so a long session name can lose the band's end. Repro: a limited `none` session whose name passes about 25 characters, under `report`.
- S4 `parse_iso` reads a zoneless time as UTC where the session line refuses it, so a zoneless `demand.until` shows a band there and none on the session line. Repro: `demand.until` `2026-10-16T20:00:00` still ahead.
- S4 A relay night `paused:usage-limit` never reads `limited`, on any login: only a stopped night does. Repro: a night status of `paused:usage-limit` beside a quiet sitting.
- S4 On a Max login a `server_error` still reads `it waits on the reset`, which is not what holds it: left as it is, since the Max reading stays byte for byte. Repro: `limited.json` with `error` `server_error` on a band with no `window`.

