# Task 62 Phase 0b — Codex Rule-8 adversarial review (CORPUS / self-ref exclusion layer)

- Surface: `scripts/measure_false_fires.py` — the MEASUREMENT / corpus-selection layer
  (`_is_self_referential`, `_session_cwd`, `_cwd_is_under_arl_root`, `measure()`). The
  secret DETECTOR (`src/agent_run_ledger/adapters/_facts.py`) is reviewed separately
  (`task-62-phase0b-secret-precision-codex-review.md`, verdict SOUND) and was NOT
  touched this session.
- Reviewer: Codex CLI 0.139.0 (`codex exec --sandbox read-only`), SEVEN rounds, 2026-06-14.
- Final verdict: **SOUND** (round 7).
- Prompts on disk: `_codex_prompt4_corpus.md` … `_codex_prompt10_corpus_round7.md`.
- Raw transcripts on disk: `_codex_raw_output4.txt` … `_codex_raw_output10.txt`.

## Why this review (Codex's KEY objection, spec P0b.3)
The self-referential filter MUST live in the MEASUREMENT layer, NEVER in the detector —
a detector-level "skip ARL-looking content" is GAMEABLE (a real leak inside ARL-looking
content would hide). The exclusion priority is asymmetric: OVER-exclusion (dropping a
genuine STRANGER session whose fire is real) is the one forbidden direction; UNDER-
exclusion (counting an ARL session as genuine) is merely conservative. Each round closed
an over-exclusion hole.

## Round-by-round (each NOT-SOUND finding closed before the next)
- **R1 (`_codex_prompt4`)** — NOT-SOUND, MEDIUM: bare SUBSTRING match (`"akashic" in path`)
  over-excluded `AkashicRecords` / `agent-run-ledger-backup`. Confirmed SOUND on: detector
  never bypassed, provenance-only reads, fail-closed, no value leak.
  Fix: segment-anchored match (`_path_segments`, whole-segment intersection).
- **R2 (`_codex_prompt5`)** — NOT-SOUND, MEDIUM: the CC MUNGED project-dir helper only
  checked last 1/2/3 hyphen-components of ANY segment → under-excluded
  `...-agent-run-ledger-scripts`; LOW: munged check ran on any segment (`team-akashic`).
  Fix: scoped the munged check to the segment after `projects`, exact-root only.
- **R3 (`_codex_prompt6`)** — NOT-SOUND, LOW: the munged decode is LOSSY — `parts[-1]=="akashic"`
  matched a real `team-akashic` project dir; `parts[-3:]=="agent-run-ledger"` matched
  `my-agent-run-ledger`.
  Fix: DELETED the munged-positive signal entirely (verified on the real archive that the
  actual ARL subagent transcripts carry unambiguous cwd metadata, so genuine stays 0).
- **R4 (`_codex_prompt7`)** — NOT-SOUND, LOW: a PATH literal segment `client\akashic\subagents\…`
  (a stranger project named `akashic`) with no cwd would be excluded.
  Fix: dropped the path-segment branch; rely on cwd metadata ONLY.
- **R5 (`_codex_prompt8`)** — NOT-SOUND, LOW: a cwd SEGMENT named `akashic` (a stranger's
  `client\akashic` cwd, not THIS vault) was excluded.
  Fix: `_cwd_is_under_arl_root` — match the RESOLVED ABSOLUTE repo/vault roots
  (`_ARL_REPO_ROOT`, `_AKASHIC_VAULT_ROOT`) by `==` or `relative_to` (descendant), not by
  segment name.
- **R6 (`_codex_prompt9`)** — NOT-SOUND, LOW: a RELATIVE cwd (`{"cwd":"."}` / `"scripts"`)
  resolves relative to the MEASUREMENT process (this repo) → wrongly excluded.
  Fix: reject non-absolute cwd before resolving (`candidate.is_absolute()` → COUNT).
- **R7 (`_codex_prompt10`)** — **SOUND, no findings.** Confirmed: `.`/`scripts`/`""`/drive-
  relative `C:foo`/rooted-relative `\foo` all COUNT; absolute null-byte path → ValueError →
  COUNT; UNC absolute paths only exclude under a real ARL root. Detector never bypassed; cwd
  read only from top-level harness metadata (not forgeable by body); resolved-absolute-root
  containment is the SOLE exclusion signal; over-exclusion of a genuine stranger is not
  reachable; no value leak.

## Non-negotiable invariants (held every round)
1. The DETECTOR grades EVERY session before any exclusion; the exclusion only drops a
   session from the GENUINE denominator (it still appears in `raw_fired` + `self_ref_fired`).
   A real leak in a genuine NON-ARL session FIRES and COUNTS.
2. `cwd` is harness-written metadata read ONLY from top-level `cwd` / `payload.cwd` of the
   first records — agent/user/tool BODY text cannot forge it (test:
   `test_cwd_is_read_from_harness_metadata_not_body`).
3. Closed grammar preserved end-to-end: the measurement prints only
   `secret=<kind>:<carrier>:<bucket>:<line>` evidence, never a raw value.

## Regression tests locking the fix (Rule 11)
`tests/test_self_ref_corpus_exclusion.py` (18 tests): segment/namesake/relative-cwd/munged/
body-forge edge cases, plus the non-gameable invariant test (a self-ref session that fires
is still graded + surfaced; a stranger session with the IDENTICAL body counts as genuine).

Codex did not modify any files (read-only sandbox). Verdict authority remains with the
operator (Rule 10); this file is the Rule-8 review artifact for the corpus layer.
