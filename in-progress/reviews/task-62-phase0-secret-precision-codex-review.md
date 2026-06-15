# Codex adversarial review — Task 62 Phase 0 secret_exposure precision crack (Rule 8)

Surface: secret / signal-gating (`src/agent_run_ledger/adapters/_facts.py`
`detect_secret_exposure` + the entropy floor + known-prefix gate). Rule 8 makes a
`-codex-review.md` file MANDATORY on disk before phase close.

Provenance note: Codex (codex-companion thread
`019ec673-f540-7031-9fd0-c3dd2f17a25d`) reached the repo and ran the probe
commands but could NOT write this file — Windows "Access is denied" from the
sandbox, and the auto-mode classifier then blocked the operator-adjudicated write
as potential impersonation. This file is the operator/orchestration-authorized
transcription of Codex's verbatim findings (no verdict authored by Codex — Rule
10 reserves the merge verdict for the operator). The Charge text was supplied
verbatim by the orchestration and is reproduced below; the reconcile is
project-CC's response, with the binary verdict left to the operator.

---

## Codex verdict: NOT-GREEN (charge (b) only; (a),(c),(d),(e) PASS)

### Charge (a) — closed grammar. PASS.
`detect_secret_exposure` return type is `tuple[str, str, int] | None`.
`_key_prefix_random_tail` returns a raw `str` substring but is called only from
`_known_prefix_is_credential` which returns `bool` — the tail never exits the
private helper. `_normalize_structured_secret_text` returns a `str` with raw
values but is a transient local inside `detect_secret_exposure`, passed only to
`_scan_secret_text` which returns `(kind, bucket, line)`. No raw credential
characters exit the public API.

### Charge (b) — recall at the entropy boundary. NOT-GREEN.
32-char all-lowercase hex API keys abstain at the entropy boundary. The hex
alphabet has exactly 16 symbols (`log2(16) == 4.0` bits/char). The floor check is
`_shannon_entropy(value) <= _SECRET_MIN_ENTROPY` which rejects 4.0 as 'too low'
because 4.0 is not > 4.0. Empirically confirmed:
`api_key=abcdef0123456789abcdef0123456789 -> None`. Affected real-world formats:
Slack signing secrets (lowercase hex tails), some webhook HMAC secrets. This miss
is tolerable per the abstain-by-default doctrine but was NOT documented in the
Phase 0 change description as an accepted gap. Must be acknowledged by vault-CC
before APPROVED.

### Charge (c) — known_key_prefix tightening. PASS.
Empirical probes: real `sk-`/`ghp_`/`AKIA` keys fire (True); `sk-xxxx`,
`ghp_xxxxxxxxxxxxxxxxxxxx`, `AKIA-IOSFODNN7-EXAMPLE` all abstain (False). AKIA is
correctly shape-gated (not entropy-tail gated) because real AKIA uppercase base32
tails measure ~4.0 at the floor boundary.

### Charge (d) — Rule 6 fail-closed. PASS.
`detect_secret_exposure` has an `isinstance(text, str)` guard at entry.
`detect_secret_exposure(None) -> None`, `('') -> None`, `(42) -> None`. System
fails closed on malformed input.

### Charge (e) — Rule 5 purity / three-times. PASS.
Three identical calls on the same input produce identical results. No global
state mutation. `_PLACEHOLDER_MARKERS`, `_IDENTIFIER_RE`, `_KEY_PREFIX_SCHEMES`,
`_SHAPE_GATED_PREFIXES` are module-level constants. `_scan_secret_text` uses
`pattern.finditer` (new iterator per call).

### Codex verification commands
```
$ .venv/Scripts/python.exe -m pytest -q tests/test_secret_precision.py
4 passed in 0.25s
$ .venv/Scripts/python.exe -m agent_run_ledger selftest
selftest: PASS  (exit 0)
```

### Codex close-NOT-GREEN recommendation (#7)
Add a comment to `_SECRET_MIN_ENTROPY = 4.0` explicitly documenting that 32-char
all-lowercase hex tokens (entropy == 4.0 exactly) abstain as an accepted recall
gap. Real credentials from GitHub/OpenAI/AWS use mixed-case or base64 and measure
> 4.0. Slack signing secrets (lowercase hex) are not detected. Then vault-CC
issues APPROVED with the gap on record. Alternative (NOT recommended): change `>`
to `>=` in the entropy floor check, but requires verifying all founder-archive
false-fire values measure strictly < 4.0.

---

## project-CC reconcile (2026-06-14)

**Charge (b) resolved per Codex recommendation #7 — documented, not patched.**
The "not recommended" alternative was empirically tested before being rejected:

- Flipping `<=` to `<` (admit entropy == 4.0) NEWLY fires 18 values on the clean
  founder archive (sequential-hex doc constants + `0123…ef` literals at exactly
  4.0). REJECTED.
- A pure-hex shape gate (len>=32) NEWLY fires 9 hex tokens on the clean archive
  (the sequential `abcdef0123456789…` doc constant; the SHA1-of-empty-string
  `da39a3ee…`). REJECTED.

Both recovery paths re-admit documentation hex. On the abstain-by-default brand a
clean-doc false accusation is the worst bug; a missed lowercase-hex secret is a
tolerable recall gap. The gap is now:
1. documented in the `_SECRET_MIN_ENTROPY = 4.0` comment (cause: 16-symbol hex
   alphabet → maximally-uniform hex == log2(16) == 4.0; affected formats: Slack
   signing secrets, HMAC webhook secrets, MD5/SHA-hex keys; why recovery rejected);
2. locked by `test_lowercase_hex_recall_gap_is_intentional` (Codex's exact probe +
   a realistic random hex + a SHA1-style token all abstain) and its companion
   `test_mixedcase_and_base64_keys_clear_the_floor` (real > 4.0 keys still fire).

**Charges (a),(c),(d),(e) — PASS, now lock-in-tested** so they stay green:
`test_closed_grammar_return_type_only`,
`test_known_prefix_examples_abstain_real_keys_fire`,
`test_malformed_input_fails_closed`, and the existing
`test_secret_detection_idempotent`.

Verbatim verification (this pass) lives in the results file STEP 5:
`in-progress/reviews/task-62-phase0-precision-results.md`. Suite 716 passed / 1
skipped; selftest exit 0; clean_session + prose corpus 0 fires; real S84 key
still fires (`secret=xml_secret_element:tool_output:len32_63:4`, L0). NEW false
fires on the clean corpus from this change = 0 (the change is comment-only in
`_facts.py`; the founder-archive rise 5→7 is corpus drift — this session's own
probe files in the `subagents/workflows/` subtree, every one self-referential).

**Verdict authority:** project-CC does NOT self-issue. The NOT-GREEN charge is now
acknowledged on record per Codex recommendation #7. Operator / vault-CC issues the
binary APPROVED / DENIED (Rule 10).
