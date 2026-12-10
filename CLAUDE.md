# agentik-observer: the agent contract

agentik-observer watches open Claude Code sessions and reports their progress. It reads; it never acts on a watched session.

- Authority: `DECISIONS.md` holds this repo's decisions, and its `Every session` block is below. The suite's shared conventions are agentik-commons' `GUIDE.md`.
- Open work is in `HANDOFF.md`, findings that block nothing in `NICE_TO_HAVE.md`, and the owner's open questions in `OPEN-QUESTIONS.md`.
- A sitting's charter is `history/sittings/<date>-<n>-observer.md`; session briefs are in `history/sessions/`.
- This repo is open source, so no private metadata is stored in it; private context lives in the suite's management repo, agentik-hq.

<!-- BEGIN GENERATED: decisions -->
Generated from `decisions/` by `agentik decisions render`; change a rule with `agentik decisions propose`, never by editing this block or `DECISIONS.md`.

- 1.1 `agentik-observer status` MUST print one row per live session with its verdict and evidence.
- 1.2 The `guard` module's `write`, `append` and `make_dir` MUST refuse a path outside the observer's own state root.
- 1.3 `guard.run` MUST refuse to start any program outside `guard.PROGRAMS`.

The other ADRs in force, one line each; `agentik decisions show N` reads one.

- 4 What the observer is at rest (The shape)
- 5 The watch window is a live screen (The shape)
- 6 A band above every session's prompt (The shape)
<!-- END GENERATED: decisions -->
