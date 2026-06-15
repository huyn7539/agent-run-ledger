# Codex Rule-8 re-review (round 7) — Phase 0b corpus / self-ref exclusion (FINAL)

Read-only. Do NOT modify files. Re-review after your round-6 NOT-SOUND.

## Your round-6 finding (the last LOW)
`_cwd_is_under_arl_root` resolved cwd without requiring it ABSOLUTE, so a malformed
relative cwd (`{"cwd": "."}` / `{"cwd": "scripts"}`) would resolve relative to the
measurement process (this repo) and be wrongly excluded. Ambiguous should COUNT.

## The fix applied (review ONLY this)
`_cwd_is_under_arl_root` now returns False immediately when the cwd is NOT absolute
(`candidate.is_absolute()`), before any resolve/containment. So a relative or empty
cwd fails toward COUNT. Absolute cwd handling is unchanged (resolve both sides,
`== root` or `relative_to`). A regression test runs with the process chdir'd INTO
the ARL repo and asserts `.` / `scripts` / `""` are NOT self-ref.

## Questions
1. Is the relative-cwd LOW resolved? Any remaining input (relative, UNC, drive-
   relative `C:foo`, null bytes) that could resolve under an ARL root and be wrongly
   excluded?
2. Re-confirm the full chain is now SOUND: detector never bypassed; cwd read only
   from top-level harness metadata (not forgeable by body); resolved-absolute-root
   containment is the ONLY exclusion signal; over-exclusion of a genuine stranger is
   not reachable; no value leak.

## Deliverable
SOUND or NOT-SOUND, per-finding HIGH/MEDIUM/LOW + line cite. If you have driven this
to no remaining gate-blocking finding, say SOUND explicitly.
