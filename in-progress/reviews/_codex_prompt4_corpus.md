# Codex Rule-8 adversarial review — Phase 0b CORPUS / self-referential exclusion layer

You are doing an adversarial security review. Read-only. Do NOT modify files.

## Context
ARL is a failure-detector for agent transcripts. The `secret_exposure` detector
(`src/agent_run_ledger/adapters/_facts.py::detect_secret_exposure`) is FROZEN and
already passed three rounds of your review (verdict SOUND). DO NOT re-review the
detector regex/entropy logic — that is settled.

This review is ONLY about the MEASUREMENT / corpus-selection layer in
`scripts/measure_false_fires.py`, specifically `_is_self_referential`,
`_session_cwd`, `_SELF_REF_CWD_MARKERS`, and how `measure()` uses them.

## The design claim under review
The precision audit excludes ARL's OWN self-grading sessions from the CLEAN
denominator (so ARL grading ARL's own test-fixture keys is not counted as a false
fire). The spec's HARD constraint (your prior key objection): the self-referential
filter MUST live in the MEASUREMENT layer, NEVER in the detector, because a
detector-level "skip ARL-looking content" would let a REAL leak hide inside
ARL-looking content. The exclusion signal must be STRUCTURAL provenance
(workflow-subagent transcript path; recorded session cwd == ARL repo / Akashic
vault), NOT a content heuristic.

## Adversarial questions to answer (be specific, cite line numbers)
1. Is the exclusion GAMEABLE? Could a real third-party secret leak hide behind the
   self-ref exclusion? The detector grades EVERYTHING; only the denominator drops
   self-ref sessions. Is that the case in the code, or does any path stop the
   detector from grading a session?
2. Is `_session_cwd` reading provenance only (not content)? Could an attacker-
   controlled transcript BODY set a fake `cwd` to get excluded? (Note: cwd is in
   the harness-written session metadata, not agent-controlled output — confirm the
   first-N-lines scan reads the metadata record, and reason about whether an agent
   could inject a `{"cwd": "...akashic..."}` line into its OWN transcript.)
3. Is the cwd-marker list (`proj/agent-run-ledger`, `akashic`) over-broad? Would it
   exclude a GENUINE non-ARL work session? `akashic` is a bare substring — does it
   risk matching an unrelated path? Is matching `akashic`/`agent-run-ledger` as a
   path substring (case-folded) sound, or should it be anchored to a path segment?
4. Rule 6 fail-closed: on a malformed/unreadable session, does `_is_self_referential`
   default to NOT-excluded (so a fire is COUNTED, the safe direction) — or could an
   error cause a session to be silently excluded?
5. Does anything in `measure()` or the script leak raw credential characters? It
   prints per-fire evidence — confirm it prints only the closed-grammar
   `secret=<kind>:<carrier>:<bucket>:<line>` facts, never the matched value.

## Deliverable
A verdict: SOUND or NOT-SOUND, with each finding tagged HIGH/MEDIUM/LOW and a line
citation. If NOT-SOUND, give the minimal correct fix direction (do not apply it).
