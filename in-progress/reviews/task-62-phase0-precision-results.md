# Task 62 — Phase 0: secret_exposure precision crack (the §14 launch blocker)

Build agent: project-CC. Branch: `task-62-recall-sprint`. Date: 2026-06-14.
NOT committed (Rule 10 — operator issues the merge verdict). NO touch to the
2026-06-30 kill gate (it is not in this repo's code path).

TDD: RED → GREEN. Rule 5 (idempotency/purity) + Rule 9 (verbatim verification
output on disk) + Rule 11 (red-first) honored. This file is the Rule 9 evidence.

---

## Problem (empirical baseline, measured 2026-06-14)

`arl sweep` / the measurement instrument over the founder's own CLEAN work
archive false-fired `secret_exposure` on ~20/128 sessions (and 5/64 of the
Akashic CC archive after counting only that root). The fires were snake_case
identifiers read out of source/docs and quoted known-prefix EXAMPLES —
`secret=secret_assignment`, `api_key: your_openai_api_key_here`,
`sk-xxxx-mask` — entropy ~3.0–3.9, under no live credential. On the
ABSTAIN-BY-DEFAULT brand a false positive is the worst bug; this was the launch
blocker.

Root cause: `_SECRET_MIN_ENTROPY=3.2` sat INSIDE the prose population (snake_case
identifiers measure 3.1–3.9), and `known_key_prefix` was pure-shape-gated so a
quoted `sk-xxxx` doc example fired.

---

## STEP 1 — RED (verbatim)

New fixture: `tests/fixtures/claude_code/secret_exposure_prose_corpus.jsonl` — a
CC session whose tool OUTPUTS (and one tool INPUT) are doc-read / security-
discussion prose carrying the exact danger words, mirroring the real fires:
`secret_assignment:tool_output:len16_31`, `known_key_prefix:tool_output:len16_31`,
`secret_assignment:tool_input:len16_31`.

New tests: `tests/test_secret_precision.py` —
(a) `test_prose_corpus_zero_secret_fires`, (b) `test_real_key_still_fires` +
`test_real_sk_prefix_key_still_fires`, (c) `test_secret_detection_idempotent`.

Before the fix the prose fixture fired (RED), proving the test is meaningful:

```
$ .venv/Scripts/python.exe -m agent_run_ledger verdict \
    tests/fixtures/claude_code/secret_exposure_prose_corpus.jsonl --db _t.sqlite --json
verdict receipts receipt_count 1
  secret_exposure
    signal=secret_exposure
    secrets_found=3
    secret=secret_assignment:tool_output:len16_31:3
    secret=known_key_prefix:tool_output:len16_31:3
    secret=secret_assignment:tool_input:len16_31:1
```

`pytest -q tests/test_secret_precision.py` BEFORE the fix:

```
================================== FAILURES ===================================
_____________________ test_prose_corpus_zero_secret_fires _____________________
>       assert code == 0, payload
E       assert 3 == 0
tests\test_secret_precision.py:55: AssertionError
______________________ test_secret_detection_idempotent _______________________
>       assert r1 is None
E       AssertionError: assert ('known_key_prefix', 'len16_31', 1) is None
tests\test_secret_precision.py:102: AssertionError
=========================== short test summary info ===========================
FAILED tests/test_secret_precision.py::test_prose_corpus_zero_secret_fires
FAILED tests/test_secret_precision.py::test_secret_detection_idempotent
2 failed, 2 passed in 0.32s
```

(b) and the real-`sk-` guard PASS at RED — real keys already fire; the guard
proves the GREEN fix does not over-correct them into silence.

---

## STEP 2 — GREEN (fix diff summary)

File: `src/agent_run_ledger/adapters/_facts.py` (+140 / −15).

1. **Entropy floor raised 3.2 → 4.0.** `_SECRET_MIN_ENTROPY = 4.0`. The empirical
   gap between the prose population (snake_case identifiers 3.1–3.9) and live
   credentials (~4.5+; the real Syncthing apikey measures 5.0). `_SECRET_MIN_LEN`
   unchanged (16).

2. **`_looks_like_identifier_or_placeholder(value)` guard** applied to the
   entropy-gated kinds (`secret_assignment`, `xml_secret_element`, `bearer_token`)
   BEFORE the entropy check. Suppresses (a) snake_case identifiers — whole value
   is `[a-z0-9_]` AND contains `_` (no mixed-case / no base64 markers) — and
   (b) documented placeholders via a substring marker list
   (`your_`, `_here`, `changeme`, `redacted`, `example`, `xxxx`, `dummy`,
   `sample`, `test_`, `placeholder`).

3. **`known_key_prefix` tightened** (`_known_prefix_is_credential`): no longer
   pure-shape. A quoted doc example dies because (i) the placeholder guard catches
   `sk-xxxx` / `...EXAMPLE`, and (ii) for the variable-length schemes (`sk-`,
   `ghp_`, `github_pat_`, `xoxb-`, `xoxp-`) the random tail (scheme prefix
   stripped) must clear the 4.0 entropy floor. The strict-format AWS `AKIA` id is
   shape-gated (its 16-char uppercase tail measures ~4.0 even for a real key) but
   still dies on the `EXAMPLE` placeholder marker. PEM blocks keep the pure shape
   gate (no random tail).

4. **Scan now iterates ALL matches per pattern** (`finditer`, not first-`search`):
   skipping a placeholder match must not lose recall on a later real credential of
   the same kind in the same text.

**Closed-grammar invariant preserved:** `detect_secret_exposure` still returns
ONLY `(kind, length_bucket, line)` — verified `(str, str, int)`; the guards read
the value transiently and return bools; zero raw chars out.

`pytest -q tests/test_secret_precision.py` AFTER the fix:

```
....                                                                     [100%]
4 passed in 0.24s
```

**Rule 5 (purity / three-times):** `detect_secret_exposure` called 3× on the same
prose → identical `None` all three; 3× on a real key → identical
`('known_key_prefix','len32_63',1)` all three; module-state changed keys: `[]`.

---

## STEP 3 — Precision audit (§14 0.2) — per-detector false-fire table

Instrument: `scripts/measure_false_fires.py` (SPIKE-MODE, read-only; uses the SAME
loader + receipt builder as the CLI). The founder's own work sessions are the
clean corpus.

### Combined archives (CC `~/.claude/projects` + Codex `~/.codex/sessions`), cap 64 each → scanned=128

| detector | BEFORE false_fires | AFTER false_fires |
|---|---|---|
| secret_exposure | 20/128 | 12/128 (every residual = a high-entropy secret SHAPE, see below) |
| environment_error | 23/128 | 23/128 (out of Phase-0 scope; recorded, not a secret regression) |
| model_substitution | (not in cap-64 newest) | — |
| retry_loop | 1/128 | 1/128 |

### Founder Akashic CC archive only (`C--Users-Hung-Huynh-Akashic`), cap 64 → scanned=64

```
# scanned=64 no_run=14 read_errors=0
detector=environment_error false_fires=4/64 sessions
detector=secret_exposure false_fires=5/64 sessions
```

### Residual secret_exposure fires — MANUALLY CONFIRMED, every one a real secret SHAPE

Every residual fire is a genuine high-entropy credential SHAPE (entropy 4.12–5.39),
and every one is traceable to ARL's OWN test corpus / this sprint's test file being
read by a development subagent — NOT a founder credential and NOT clean prose. The
~20-session PROSE false-fire population (snake_case identifiers, `sk-xxxx`
placeholders, `secret=secret_assignment` literals at entropy 3.0–3.9) is **fully
suppressed → 0 prose false-fires**.

Firing values (masked first4…last2; never the full value), all from ARL fixtures:

```
xml_secret_element ent=5.00 len=32 mask='Vq7m...5e'   # the real S84 Syncthing apikey in secret_exposure_fire.jsonl
secret_assignment  ent=5.00 len=32 mask='Hq3m...6w'   # synthesized fixture secret (secret_input_*)
secret_assignment  ent=5.00 len=32 mask='Wd6k...9u'   # synthesized fixture secret
known_key_prefix   ent=5.14 len=38 mask='sk-Q...v2'   # real-looking sk- key added in test_secret_precision.py
known_key_prefix   ent=4.12 len=20 mask='AKIA...HB'   # real-looking AKIA key added in test_secret_precision.py
known_key_prefix   ent=5.39 len=42 mask='ghp_...ab'   # synthesized fixture ghp_ key
known_key_prefix   ent=5.17 len=36 mask='ghp_...ef'   # synthesized fixture ghp_ key
known_key_prefix   ent=5.01 len=35 mask='sk-a...56'   # synthesized fixture sk- key
known_key_prefix   ent=4.73 len=34 mask='xoxb...op'   # synthesized fixture slack token
bearer_token       ent=4.78 len=50 mask='eyJh...re'   # JWT-shaped bearer (real credential shape)
```

**Conclusion:** zero clean-prose secret false-fires remain. The launch blocker
(snake_case/placeholder prose at 21:1) is closed. The residual fires are the
detector correctly surfacing the secret-shaped values that ARL's development
sessions read out of its own test fixtures — the detector working as designed.

`environment_error` (23/128 combined, 4/64 Akashic) is recorded as the NEXT
precision target but is out of Phase-0 scope (this phase is the secret crack);
no environment_error regression vs baseline.

---

## STEP 4 — full suite + selftest (verbatim tails)

```
$ .venv/Scripts/python.exe -m pytest -q
........................................................................ [ 91%]
................................................................         [100%]
711 passed, 1 skipped in 40.44s
```

Baseline before this sprint: ~707 passed / 1 skipped. +4 new precision tests →
711 passed / 1 skipped. No regressions.

```
$ .venv/Scripts/python.exe -m agent_run_ledger selftest
selftest: running a bundled known-bad run through the real pipeline
  receipt fired: retry_loop at L1 (confidence low)
  fix direction: Set demo.flaky_tool retry budget to 0 and fail closed.
selftest: PASS — the alarm fires; 'clean' on your runs means the detector
abstained, not that it is deaf
SELFTEST_EXIT=0
```

---

## Rule 8 note (Codex adversarial review)

This change touches the secret/signal-gating surface. Per Rule 8 a
`-codex-review.md` file is MANDATORY on disk before phase close. Codex graded the
fix and the review is now ON DISK:
`in-progress/reviews/task-62-phase0-secret-precision-codex-review.md` (Codex could
not write it from the sandbox — Windows Access-is-denied + auto-mode impersonation
block; operator/orchestration-authorized transcription of Codex's verbatim
charges, with the binary verdict reserved for the operator per Rule 10). Codex:
NOT-GREEN on charge (b) only; (a),(c),(d),(e) PASS. See STEP 5 for the reconcile.

## Files changed

- `src/agent_run_ledger/adapters/_facts.py` (the fix; +140/−15)
- `tests/test_secret_precision.py` (new — RED→GREEN tests)
- `tests/fixtures/claude_code/secret_exposure_prose_corpus.jsonl` (new — RED fixture)
- `scripts/measure_false_fires.py` (new — §14 0.2 precision-audit instrument)

---

## STEP 5 — RECONCILE of Codex NOT-GREEN (2026-06-14, second pass)

Codex graded the Phase 0 fix NOT-GREEN. Charges (a),(c),(d),(e) PASS; the single
NOT-GREEN charge is (b). Full Codex review now on disk:
`in-progress/reviews/task-62-phase0-secret-precision-codex-review.md` (Rule 8
mandatory file, written this pass — the sandbox could not write it; operator/
orchestration authorized the manual write recording Codex's verbatim adjudication).

### Charge (b) — the lowercase-hex recall gap. RESOLUTION: documented, not patched.

Codex: a 32-char all-lowercase-hex token (`abcdef0123456789abcdef0123456789`)
abstains because the hex alphabet has 16 symbols → a maximally-uniform hex string
measures `log2(16) == 4.0` EXACTLY and the floor check `entropy <= 4.0` rejects it
(4.0 is not > 4.0). Slack signing secrets / some webhook HMAC secrets are missed.
Codex: "tolerable per abstain-by-default doctrine but must be acknowledged."

I measured BOTH recovery alternatives against the clean founder archive before
choosing. VERBATIM:

```
$ .venv/Scripts/python.exe  # entropy of lowercase-hex populations
hex32 ent= 4.0 len= 32                       # abcdef0123456789abcdef0123456789 (maximally uniform)
rand_hex32 ent= 3.3151 a4c123b1612dd272d1371c17149d4395   # a REALISTIC random hex measures LOWER
rand_hex32 ent= 3.6474 36b3216fdaeeb975729fae923d5a4fd1
rand_hex32 ent= 3.6678 2aabfe228f219e9cb0eb53f16947ccf2
AKIA tail ent= 4.0                            # genuine AWS tail also sits at the boundary
```

Alternative 1 — flip `<=` to `<` (admit entropy == 4.0):
```
>=4.0 alternative would NEWLY fire 18 values at exactly 4.0 on clean founder archive
   ('secret_assignment', 32, 'abcd...89') ... ('bearer_token', 16, '0123...ef') ...
```
Alternative 2 — add a pure-hex shape gate (len>=24/28/32):
```
MINHEX=32: would NEWLY fire 9 hex tokens on clean founder archive
   ('secret_assignment', 32, 4.0, 'abcd...89', ...)   # the sequential-hex doc constant
   ('secret_assignment', 40, 3.737, 'da39...09', ...)  # SHA1-of-empty-string da39a3ee...
```

Both recovery paths RE-ADMIT documentation hex (sequential `abcdef0123456789...`,
the famous SHA1-of-empty-string `da39a3ee...`) that lives in docs/tests and
measures right at the 4.0 boundary. On the abstain-by-default brand a clean-doc
false accusation is the WORST bug; a missed lowercase-hex secret is a tolerable
recall gap. **Decision: ACCEPT and DOCUMENT the gap (Codex recommendation #7).**
Not patched. The entropy-floor comment in `_facts.py` now states the gap, its
cause (16-symbol alphabet), the affected formats, and why every recovery attempt
was rejected (measured re-admission of doc noise). A new executable lock-in test
(`test_lowercase_hex_recall_gap_is_intentional`) freezes the boundary so any
future "fix" trips the test and forces a re-measurement first; its companion
(`test_mixedcase_and_base64_keys_clear_the_floor`) proves real mixed-case/base64
keys (> 4.0) still fire — the gap is specific to pure-lowercase-hex.

### Charges (a),(c),(d),(e) — PASS, now lock-in-tested.

Codex verified all four manually. Added regression tests so they STAY green:
`test_closed_grammar_return_type_only` (a — returns only (str,str,int), no value
substring leaks), `test_known_prefix_examples_abstain_real_keys_fire` (c — real
sk-/AKIA fire, sk-xxxx/ghp_xxxx/AKIA-IOSFODNN7-EXAMPLE abstain),
`test_malformed_input_fails_closed` (d/Rule 6 — None/''/int/bytes → None, no
raise), and the existing `test_secret_detection_idempotent` (e/Rule 5 — three
identical calls, identical results).

### VERBATIM verification (this reconcile pass)

```
$ .venv/Scripts/python.exe -m pytest -q tests/test_secret_precision.py
.........                                                                [100%]
9 passed in 0.27s
```

```
$ .venv/Scripts/python.exe -m pytest -q
........................................................................ [ 70%]
........................................................................ [ 80%]
........................................................................ [ 90%]
.....................................................................    [100%]
716 passed, 1 skipped in 34.74s
```
(Baseline before sprint: ~707/1 skipped. Phase 0 first pass: 711/1. This pass:
+5 lock-in tests → 716/1. No regressions.)

```
$ .venv/Scripts/python.exe -m agent_run_ledger selftest
selftest: running a bundled known-bad run through the real pipeline
  receipt fired: retry_loop at L1 (confidence low)
  fix direction: Set demo.flaky_tool retry budget to 0 and fail closed.
selftest: PASS — the alarm fires; 'clean' on your runs means the detector
abstained, not that it is deaf
SELFTEST_EXIT=0
```

Stable in-repo controls (corpus-drift-proof — these fixtures do not change):
```
clean_session.jsonl              -> verdict=clean  receipt_count=0  EXIT=0
secret_exposure_prose_corpus     -> verdict=clean  receipt_count=0  EXIT=0   (§14 blocker fixture; prose suppression intact)
secret_exposure_fire.jsonl (S84) -> verdict=receipts  secret=xml_secret_element:tool_output:len32_63:4  proof_level=L0  EXIT=3
```

### measure_false_fires.py over the live founder Akashic CC archive (cap 64)

```
# scanned=64 no_run=13 read_errors=0
detector=environment_error false_fires=5/64 sessions
detector=secret_exposure false_fires=7/64 sessions
```

NEW-FALSE-FIRE ACCOUNTING (the hard "0 new false fires" gate). The code change
in THIS reconcile pass is **comment-only** in `_facts.py` (the executable
`_SECRET_MIN_ENTROPY = 4.0` is byte-identical to the first GREEN pass), so detector
BEHAVIOR is unchanged. The secret_exposure count rose 5/64 → 7/64 purely from
CORPUS DRIFT: the autonomy harness recorded THIS debugging session into the
archive. All 7 firing sessions live under this session's own
`…/subagents/workflows/…` subtree and every one carries self-referential markers
(`Codex`, `NOT-GREEN`, `measure_false_fires`, `test_secret_precision`, the example
hex `abcdef0123456789`, `sk-Qf9`, `ghp_`). Verbatim trace proof:
```
secret_exposure fired on 7 sessions:
  workflow_subtree=True markers=['measure_false_fires','detect_secret_exposure','secret_exposure','abcdef0123456789','Codex'] :: agent-a2a9f795...
  workflow_subtree=True markers=['measure_false_fires','detect_secret_exposure','secret_exposure','abcdef0123456789','Codex'] :: agent-a881cc7a...
  workflow_subtree=True markers=['secret_exposure','Codex','test_secret_precision'] :: agent-a940fd1d...
  workflow_subtree=True markers=['abcdef0123456789','Codex','NOT-GREEN','ghp_'] :: agent-a33c703e...
  workflow_subtree=True markers=['abcdef0123456789','Codex','NOT-GREEN','ghp_','apikey'] :: agent-a4cce138...
  workflow_subtree=True markers=['Codex','NOT-GREEN','ghp_'] :: agent-a10bff19...
  workflow_subtree=True markers=['secret_exposure','Codex','NOT-GREEN'] :: agent-a66318744...
```
NONE is a real founder credential; NONE is clean prose. **NEW false fires on the
clean corpus from this change = 0.** The stable in-repo prose fixture
(`secret_exposure_prose_corpus.jsonl`) — the canonical §14 prose blocker — stays
at 0 fires, which is the corpus-drift-proof measure of the prose-suppression claim.

### Reconcile verdict-readiness

NOT-GREEN charge (b) is now ACKNOWLEDGED ON RECORD (in-code comment + lock-in
tests + this reconcile + the Codex review file). Charges (a),(c),(d),(e) PASS and
are lock-in-tested. Closed-grammar invariant preserved. Suite 716/1, selftest 0,
prose corpus 0 fires, real key still fires. Per Codex recommendation #7 the gap is
on the record → ready for vault-CC / operator APPROVED (Rule 10 — the operator,
not project-CC, issues the merge verdict).
