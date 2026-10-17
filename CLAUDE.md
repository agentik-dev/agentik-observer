# agentik-observer: the agent contract

agentik-observer watches open Claude Code sessions and reports their progress. It reads; it never acts on a watched session.

- Authority: `DECISIONS.md` holds this repo's decisions, and its `Every session` block is below. The suite's shared conventions are agentik-commons' `GUIDE.md`.
- Open work is in `HANDOFF.md`, findings that block nothing in `NICE_TO_HAVE.md`, and the owner's open questions in `OPEN-QUESTIONS.md`.
- A sitting's charter is `history/sittings/<date>-<n>-observer.md`; session briefs are in `history/sessions/`.
- **This repo may go public.** Nothing private is committed: no hostnames, IP addresses, email addresses, people's names, account details, or the names and paths of the owner's private projects. Examples use made-up names. Private context lives outside this repo, in the suite's management repo, agentik-hq. The hygiene scan runs before every push.
- Commit by explicit path (`git add <paths>`), never `-A` or `-u`.

<!-- BEGIN GENERATED: decisions -->
Generated from `DECISIONS.md` by `decisions render`; edit the ledger and rerun it, never this block.

1. **A lightweight watcher over open sessions.** agentik-observer keeps track of the owner's open Claude Code sessions and makes sure they are making progress: what each did, what it waits on, and whether it is stuck. It is lightweight. Once it works, it is the owner's observer over their long-running sessions. (2026-10-16, the owner's word)
2. **Clean enough to go public.** The repo starts private and may go public, so nothing private is ever committed. (2026-10-16, the owner's word)
3. **A Fable designer with Opus helpers.** The first sitting runs on Fable 5.1 and designs the tool; Opus helpers build what the design names. (2026-10-16, the owner's word)

The other entries in force, one line each; `decisions show N` reads one.

- 4 What the observer is at rest (The shape)
- 5 The watch window is a live screen (The shape)
- 6 A band above every session's prompt (The shape)
<!-- END GENERATED: decisions -->
