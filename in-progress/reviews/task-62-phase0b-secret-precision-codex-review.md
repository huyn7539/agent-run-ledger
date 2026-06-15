# Task 62 Phase 0b — Codex Rule-8 adversarial review (secret_exposure detector)

- Surface: `src/agent_run_ledger/adapters/_facts.py` — secret-exposure detector (security-critical, Rule 8 mandatory).
- Reviewer: Codex CLI 0.139.0 (`codex exec --sandbox read-only`), three rounds, 2026-06-14.
- Final verdict: **SOUND** (round 3).
- Prompts on disk: `_codex_prompt.md`, `_codex_prompt2.md`, `_codex_prompt3.md`.
- Raw transcripts on disk: `_codex_raw_output.txt`, `_codex_raw_output2.txt`, `_codex_raw_output3.txt`.

## Round 1 — verdict NOT-SOUND
Findings:
- HIGH-1 (Rule 6 / ReDoS): `_XML_SECRET_RE`'s unbounded `[^>]*>` scanned to end-of-string at each
  `<apikey ` start — quadratic on hostile output stuffed with unterminated `<apikey ` tokens
  (repeated x20000 took ~2.3s, measured). A hostile clean output could hang the detector.
- HIGH-2 (recall): `_ASSIGN_SECRET_RE` required the context word at a `\b` boundary, so
  provider-prefixed env vars (`STRIPE_SECRET_KEY=`, `MY_API_KEY=`, `OPENAI_API_KEY=`) missed —
  `_SECRET_` has underscores (word chars), so `\bsecret\b` did not match inside the name.
- MEDIUM: `_ENV_TEMPLATE_RE = your[_\-.].*` suppressed ANY value starting `your_`, silencing a real
  key `your_real_key_9qZ8wX...`.
- MEDIUM: dictionary all-word over-suppression (`anthropic_openai_github_..._storage`) — accepted edge.
- MEDIUM: entropy flip fires `0123456789abcdef` (a doc constant) — but measured 0 FP cost on the
  genuine clean corpus, and the spec explicitly required the 4.0 boundary to fire.
- LOW: closed grammar intact; purity intact.

## Round 1 fixes applied
- HIGH-1: bounded the XML attribute span to `[^>]{0,256}>` AND added a 1 MiB scan cap in
  `_scan_secret_text` (`_MAX_SECRET_SCAN_BYTES`). Re-measured: x60000 → 0.084s, 4 MiB → 0.030s.
- HIGH-2: widened `_ASSIGN_SECRET_RE` with optional leading/trailing underscore segments.
- MEDIUM (your_): narrowed `_ENV_TEMPLATE_RE` to `[Yy][Oo][Uu][Rr](?:[_\-.][a-z]+)+` (lowercase WORDS
  only; mixed-case/digit real-key tails no longer match).

## Round 2 — verdict NOT-SOUND (one remaining HIGH)
- HIGH-1 ReDoS: RESOLVED (confirmed bounded).
- HIGH-2 FP surface: clean — `monkey=` / `sessiontoken=` abstain; segmented names fire.
- MEDIUM your_: RESOLVED.
- REMAINING HIGH (recall): the round-1 widening allowed only ONE leading + ONE trailing segment, so
  MULTI-segment env-var names still missed: `AWS_SECRET_ACCESS_KEY=`, `MY_STRIPE_SECRET_KEY=`,
  `PROD_OPENAI_API_KEY=`.

## Round 2 fix applied
- Generalized the segments to BOUNDED-REPEATED `(?:[A-Za-z0-9]{1,32}_){0,8}` /
  `(?:_[A-Za-z0-9]{1,32}){0,8}` so up to 8 segments on each side match. Bounded (max 8) to stay
  ReDoS-safe. Re-measured: 200k leading segments → 0.015s (linear-bounded). Genuine-corpus FP cost:
  still 0/43 across all four secret buckets.

## Round 3 — verdict SOUND
Codex confirmed (with its own repo-venv probes):
1. `AWS_SECRET_ACCESS_KEY=` / `MY_STRIPE_SECRET_KEY=` / `PROD_OPENAI_API_KEY=` now fire as
   `('secret_assignment', 'len32_63', 1)` on a high-entropy value.
2. The `{0,8}` widening is ReDoS-safe (linear timing on long underscore-segment prefixes).
3. No new bare-fragment false positive (`monkey=`, `mysecret=`, `secreted=` all abstain).
4. Prior fixes intact: XML attribute bound, `your_` template narrowing.
5. Non-negotiable invariants hold: closed grammar (returns only `(kind, bucket, line)` | None, no
   value material out), fail-closed on None/non-str/empty/huge, purity (no shared mutable state).

Codex did not modify any files (read-only sandbox). Verdict authority remains with the operator
(Rule 10); this file is the Rule-8 review artifact required before that verdict.
