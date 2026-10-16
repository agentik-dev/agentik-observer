# agentik-observer: nice to have

Findings that block nothing.

- S4, r2: a band above every session's prompt, one line ("3 sessions; 1 waits on you"), as a Mod in the observer plugin; the design of record (observer-r1 §3.7) leaves it out of r1 so that installing the observer changes nothing in a session.
- S4, slice-1 review F3: a hand run (no transcript tail placed) reads 13 live, not 14, and the RESPAWN-under-STOP fixture reads busy, its charter under the unmapped fixture prefix; the kit's mapped run is right, so map the prefix or say so in the fixtures README.
- S4, slice-1 review F4: fold into §3.3 the readings the design does not name: `rule_gone` skips a ledger row older than the live process's start, `rule_busy` counts only a `running` row, the pacing's waiting count is unread, and an unreadable state dir reads unknown before `gone`.
- S4, slice-1 review F5: `record.append` rewrites the whole file, so two writers (`watch` and a hand-run `report`) can lose lines and the cost grows with the file; an O_APPEND write through the guard makes it append-only. A gone session gets no session line, so the record never shows a session end.
- S4, slice-1 review F6: the report can be misread: times are local with no zone mark; waiting-on-you sessions can fold into `You: and N more` and a `+N more in status` hung off an unrelated line; the Tools line names the chain and RESPAWN twice; `status` evidence prints full sids where the column cuts to 8; helper evidence names the call file `toolu_...`.
- S4, slice-1 review F7: the guard admits any argument after `agentik-agents status` and after `ps`, where ruling 4 names one form.
