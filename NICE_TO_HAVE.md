# agentik-observer: nice to have

Findings that block nothing.

- S4, r2: a band above every session's prompt, one line ("3 sessions; 1 waits on you"), as a Mod in the observer plugin; the design of record (observer-r1 §3.7) leaves it out of r1 so that installing the observer changes nothing in a session.
- S4, slice-1 review F3: a hand run (no transcript tail placed) reads 13 live, not 14, and the RESPAWN-under-STOP fixture reads busy, its charter under the unmapped fixture prefix; the kit's mapped run is right, so map the prefix or say so in the fixtures README.
- S4, slice-1 review F4: fold into §3.3 the readings the design does not name: `rule_gone` skips a ledger row older than the live process's start, `rule_busy` counts only a `running` row, the pacing's waiting count is unread, and an unreadable state dir reads unknown before `gone`.
- S4, slice-1 review F6: the report can be misread: times are local with no zone mark; waiting-on-you sessions can fold into `You: and N more` and a `+N more in status` hung off an unrelated line; the Tools line names the chain and RESPAWN twice; `status` evidence prints full sids where the column cuts to 8; helper evidence names the call file `toolu_...`.
- S4, slice-1 review F7: the guard admits any argument after `agentik-agents status` and after `ps`, where ruling 4 names one form.
- S4, slice-2 review F3: `watch` masks any `<n> min` or `<n> h` when it compares a verdict's reason, so a real change in a charter's free text (`WAITING 2: rerun after 5 min` to `50 min`) records nothing; mask only the shapes `verdict.age` writes, or carry the age outside the reason.
- S4, sitting 6 F1: the helper evidence line prints `helper None at 20:09` when `helper-activity.json` carries `"tool": null` (a `PostToolBatch` event); `observer/verdict.py:366` reads the tool with a `?` default that a null value skips. Print the event name when the tool is null.
- S4, sitting 6 F2: a session whose newest stamp is `PreToolUse AskUserQuestion` reads `busy` until the quiet window passes (seen live at 20:40), though the open call is the owner's to answer; neither observer-r1 §3.3 nor `observer/verdict.py` names the call. Read it `waiting on you: a question in the selector` at once, with the call's age, and give it a You line.
- S4, sitting 6 F3: `status` prints a `waiting on you` session's whole Next act in the evidence column (a 400-character line, seen live at 21:13) where the verdict column cuts it with `…`; cut the evidence line to the same width and keep the whole text in `status --json`.
