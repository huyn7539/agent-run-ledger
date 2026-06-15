# Codex Rule-8 re-review (round 5) — Phase 0b corpus / self-ref exclusion

Read-only. Do NOT modify files. Re-review after your round-4 NOT-SOUND.

## Your round-4 finding (the persistent gate-blocking LOW)
A PATH-only exact-segment exclusion could still hide a stranger fire:
`C:\Users\Foo\client\akashic\subagents\wf\s.jsonl` (a stranger project literally
named `akashic`) with no cwd metadata would be excluded by the literal-segment
branch. You confirmed: cwd is unforgeable by body text; detector not bypassed; no
value leak.

## The fix applied (review ONLY this — final design)
`_is_self_referential` now uses ONE signal ONLY (`scripts/measure_false_fires.py`):
the harness-written session `cwd` (top-level `cwd` / `payload.cwd`, read by
`_session_cwd` from the first 8 records) has a path SEGMENT exactly `akashic` /
`agent-run-ledger`. There is NO path-based branch and NO munged-form branch at all.
A session with no ARL cwd — regardless of its file PATH — is NOT excluded (it
COUNTS). Verified on the real founder archive: cwd alone excludes all 105 self-ref
sessions and keeps genuine secret_exposure == 0; no firing session relied on a
path signal.

## Questions
1. Is the round-4 counterexample (`client\akashic\subagents\...` stranger, no ARL
   cwd) now NOT excluded? Is there ANY remaining way a PATH could cause exclusion?
2. Can a stranger session still be excluded by any signal other than its
   harness-recorded cwd being literally the ARL repo/vault? Construct a
   counterexample if so.
3. Descendant correctness: a session with cwd `.../agent-run-ledger/scripts` IS
   excluded (descendant of the repo) — is that correct and intended (it is genuinely
   ARL-grading-ARL)?
4. Re-confirm: detector not bypassed; cwd not forgeable by body; no value leak.

## Deliverable
SOUND or NOT-SOUND, per-finding HIGH/MEDIUM/LOW + line cite. Priority: NEVER hide a
genuine stranger fire.
