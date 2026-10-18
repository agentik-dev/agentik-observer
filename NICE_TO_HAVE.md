# agentik-observer: nice to have

Findings that block nothing.

- S4, the takeover day (sitting 11, tick 24): a sitting that armed a wake, woke early on a background notice, ran a command and ended its turn on the earlier wake reads `busy`, then `waiting on you: no loop armed` once the quiet window passes, since the rules read only the newest tool; a wake still due past that window would make it a misverdict. Seen live once on 2026-10-18 (a 30 min wake armed at 08:39, the turn ended at 08:43), unharmed: the ledger ended it at 09:09, before 09:13. A fix reads back to the turn's last wake call and keeps `idle` while it is due; a fixture shows it.
