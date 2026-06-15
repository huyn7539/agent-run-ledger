# Codex Rule-8 re-review (round 4) — Phase 0b corpus / self-ref exclusion fix

Read-only. Do NOT modify files. Re-review after your round-3 NOT-SOUND.

## Your round-3 finding (the persistent LOW, gate-blocking)
The munged project-dir helper (`_cc_project_dir_is_self_ref`) was still a LOSSY
positive signal: `C--Users-Foo-team-akashic` matched via `parts[-1]=="akashic"`,
`C--Users-Foo-my-agent-run-ledger` via `parts[-3:]=="agent-run-ledger"`. That could
EXCLUDE a genuine stranger session and HIDE a real fire — the forbidden direction.
You confirmed: detector not bypassed, no value leak (settled, do not re-litigate).

## The fix applied (review ONLY this)
`_cc_project_dir_is_self_ref` was DELETED. `_is_self_referential` now uses ONLY two
NON-LOSSY signals (`scripts/measure_false_fires.py`):
1. a LITERAL path segment is exactly `akashic` / `agent-run-ledger` (real unmunged
   component), gated behind a `subagents` segment.
2. the recorded session `cwd` (harness-written metadata) has such a segment.
The lossy CC-munged project-dir form is NO LONGER a positive signal at all. A
session reachable only by the munged form (no cwd, no literal segment) fails toward
NOT-self-ref (it COUNTS). Verified on the real founder archive: the actual ARL
subagent transcripts carry unambiguous cwd metadata, so genuine secret_exposure
stays 0; no real fire is hidden.

## Questions
1. Is the lossy-positive-exclusion LOW now fully resolved (no path-only positive
   exclusion can hide a stranger fire)? Construct a counterexample if one remains.
2. Does relying on cwd metadata for CC project-dir provenance introduce any way for
   AGENT-CONTROLLED transcript BODY to forge a `cwd` and get excluded? (`_session_cwd`
   reads only top-level `cwd` / `payload.cwd` from the first 8 JSONL records — is that
   harness metadata, not agent output?)
3. Re-confirm detector not bypassed + no value leak (unchanged).

## Deliverable
SOUND or NOT-SOUND, per-finding HIGH/MEDIUM/LOW + line cite. Priority: NEVER hide a
genuine stranger fire (over-exclusion is the unacceptable direction).
