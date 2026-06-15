# Codex Rule-8 re-review (round 2) — Phase 0b corpus / self-ref exclusion fix

Read-only. Do NOT modify files. This is a re-review after your round-1 NOT-SOUND.

## Your round-1 finding (corpus layer, 2026-06-14)
NOT-SOUND, MEDIUM: `_is_self_referential` / `_SELF_REF_CWD_MARKERS` used bare
SUBSTRING matching (`"akashic" in path`), over-excluding genuine non-ARL sessions
like `AkashicRecords`, `agent-run-ledger-backup`, unrelated `subagents` paths. You
said: anchor to path segments / exact roots. (You confirmed SOUND on points 1, 2,
4, 5 — detector never bypassed, provenance-only reads, fail-closed correct, no
value leak. Those are settled; do not re-litigate.)

## The fix applied (review ONLY this)
In `scripts/measure_false_fires.py`:
- `_SELF_REF_ROOT_SEGMENTS = frozenset({"akashic", "agent-run-ledger"})`.
- `_path_segments(raw)` splits on BOTH `/` and `\`, case-folds, drops empties.
- `_is_self_referential` now matches WHOLE path SEGMENTS (a component IS a root)
  plus a `_munged_segment_is_self_ref` helper for CC's munged project-dir segment
  (`C--Users-Hung-Huynh-Akashic`) anchored on the TAIL hyphen-components (last 1/2/3),
  never a free substring. The cwd branch also uses `_path_segments`.

## Questions
1. Is the over-exclusion MEDIUM resolved? Do `AkashicRecords`,
   `agent-run-ledger-backup`, `my-agent-run-ledger-clone`, and the munged
   `C--Users-Foo-AkashicRecords` / `C--Users-Foo-proj-agent-run-ledger-backup` now
   correctly NOT match, while real `...\Akashic\...\subagents\...`,
   `...\proj\agent-run-ledger\...`, and munged `C--Users-Hung-Huynh-Akashic` /
   `C--Users-H-proj-agent-run-ledger` DO match?
2. Does the segment-anchoring introduce any UNDER-exclusion that would let an
   ARL-grading-ARL session sneak into the GENUINE denominator (a different wrong
   direction)? Consider a CC subagent transcript whose munged dir is the only ARL
   signal and that lacks cwd metadata.
3. Re-confirm the detector is still never bypassed and no value leaks (unchanged).

## Deliverable
SOUND or NOT-SOUND, per-finding HIGH/MEDIUM/LOW with line citations. If NOT-SOUND,
minimal fix direction (do not apply).
