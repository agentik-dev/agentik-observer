# agentik-observer: nice to have

Findings that block nothing.

- S4 `(week resets HH:MM)` names no day though the reset can be six days off, where the session line says `Fri 13:00`: the ask's form is kept; a day would read better, and agentik-hq owns that wording. Repro: a limited session on a `none` login.
- S4 On a Max login a `server_error` still reads `it waits on the reset`, which is not what holds it: left as it is, since the Max reading stays byte for byte. Repro: `limited.json` with `error` `server_error` on a band with no `window`.

