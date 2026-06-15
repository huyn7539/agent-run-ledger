# Codex Rule-8 re-review (round 3) — Phase 0b corpus / self-ref exclusion fix

Read-only. Do NOT modify files. Re-review after your round-2 NOT-SOUND.

## Your round-2 findings (corpus layer)
- MEDIUM (under-exclusion): the munged helper checked last 1/2/3 hyphen components
  of ANY segment, so an ARL descendant like `C--Users-H-proj-agent-run-ledger-scripts`
  did not match when cwd metadata is absent.
- LOW (over-exclusion): the munged helper ran on ANY segment when `subagents`
  appeared, so `...\subagents\team-akashic\...` wrongly matched.
You confirmed (settled): detector never bypassed, no value leak.

## The fix applied (review ONLY this)
`_munged_segment_is_self_ref` was REPLACED by `_cc_project_dir_is_self_ref(path_segs)`:
- It locates the ONE segment right after `projects` (the CC munged project-dir),
  returns False if there is no `projects` segment. The munged check runs ONLY on
  that segment (fixes the LOW: `team-akashic` under `subagents` no longer matches).
- It matches ONLY the EXACT-root case: the munged project-dir's tail hyphen-
  components are exactly `akashic` or `agent-run-ledger`. The LOSSY munge cannot
  distinguish a descendant (`agent-run-ledger\scripts`) from a sibling
  (`agent-run-ledger-backup`) — both munge identically — so the ambiguous descendant
  case is DELIBERATELY left to the unambiguous cwd-metadata branch. When only an
  ambiguous munged dir is present (no cwd), it fails toward NOT-excluded, which is
  the safe launch-gate direction (a genuine fire is COUNTED, never hidden).

Reasoning to validate: for the MEDIUM `agent-run-ledger-scripts` case, accept that
the munged form is genuinely ambiguous with a sibling repo, so the SOUND behavior
is to defer to cwd (which for a real ARL session is present and unambiguous), and
otherwise NOT exclude (fail toward counting). Is that the correct resolution, or is
there a non-lossy signal I am missing?

## Questions
1. Is the LOW over-exclusion (`team-akashic`) resolved (munged check scoped to the
   project-dir segment only)?
2. Is the MEDIUM under-exclusion acceptably resolved by deferring the ambiguous
   descendant case to the cwd branch + failing toward NOT-excluded? Or does this
   reopen a real ARL-grading-ARL leak into the genuine denominator that you can
   construct WITHOUT relying on a lossy guess?
3. Re-confirm detector not bypassed + no value leak (unchanged).

## Deliverable
SOUND or NOT-SOUND, per-finding HIGH/MEDIUM/LOW + line cite. The launch gate's
priority is: NEVER hide a genuine stranger fire (over-exclusion is worse than
under-exclusion). Judge against that priority.
