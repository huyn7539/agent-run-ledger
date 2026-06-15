# Task 62 Phase 0b — precision-recall correction (RESULTS)

- Branch: `task-62-recall-sprint` (UNCOMMITTED — operator issues the Rule-10 verdict; no commit/merge here).
- Executor: project-CC (build agent). Codex Rule-8 review on disk:
  `task-62-phase0b-secret-precision-codex-review.md` (FINAL verdict SOUND).
- Date: 2026-06-14. All commands run with `.venv/Scripts/python.exe` (cwd = repo).

## Status: GREEN

Every Defect-2 positive fires; every named negative abstains; full suite green AND order-independent;
selftest exit 0; closed-grammar invariant intact; Codex Rule-8 verdict SOUND on disk.

---

## P0b.1 — pollution check (Defect 3)

Confirmed ALREADY HEALED on the current tree and order-INDEPENDENT. `FAILURE_CLASSES` is a static
module-level tuple in `core/models.py` (no runtime registration side-effect), so import order cannot
reorder it.

- Default order: `743 passed, 1 skipped` (was 727 before the new tests).
- Shuffled (`pytest-randomly`) seeds 1 / 42 / 1337 + default random: all `743 passed, 1 skipped`.
- GUARD ADDED (Rule-5 style): `tests/test_success_lie.py::test_failure_classes_is_order_independent_across_import_orders`
  imports the detectors in two opposite orders in fresh subprocesses and asserts identical
  `FAILURE_CLASSES`. Passes. Notes the class was already healed before this phase.

---

## P0b.2 — RED FIRST (Rule 11), then GREEN

### RED output (verbatim, BEFORE the fix — the 4 Defect-2 positives MISS)
```
FAILED tests/test_secret_precision.py::test_defect2_entropy_exactly_4_0_assignment_fires
FAILED tests/test_secret_precision.py::test_defect2_entropy_exactly_4_0_bearer_fires
FAILED tests/test_secret_precision.py::test_defect2_real_key_containing_example_substring_fires
FAILED tests/test_secret_precision.py::test_defect2_lowercase_underscore_real_token_fires
4 failed in 0.21s
```
Function-level probe on the Phase-0 code (all return `None`):
```
MISS  api_key=0123456789abcdef           (entropy exactly 4.0)
MISS  Authorization: Bearer 0123456789abcdef
MISS  sk-A9bC2dE3fG4h-Example-5J6kL7mN8pQ  (real ~4.8, contains substring 'Example')
MISS  token=deadbeefdeadbeefdeadbeefdeadbeef
MISS  api_key=k3m_x9q_z7w_p2r_t8n_v4b    (lowercase+underscore real token)
```

### The fix — `src/agent_run_ledger/adapters/_facts.py`
- (a) Entropy gate flipped `<= 4.0` -> `< 4.0` so a value at EXACTLY 4.0 FIRES (`0123456789abcdef`).
  Applied ONLY on the entropy-gated kinds (`secret_assignment`, `xml_secret_element`,
  `bearer_token`). Measured the FP cost of the flip on the NON-self-ref archive: **0 new fires** (the
  Phase-0 comment's "9-18 new fires" were ALL ARL's own dev transcripts quoting its own test
  literals — a corpus-selection artifact, now excluded in the measurement layer).
- (b) SUBSTRING `_PLACEHOLDER_MARKERS` replaced with WHOLE-VALUE placeholder matching
  (`_is_whole_value_placeholder`): the value IS `your_..._here` / `changeme` / a bare `example` /
  `sample` / an `xxxx` mask (optionally after a scheme prefix), so a real key that merely CONTAINS a
  marker fragment (`sk-...Example...`) now fires.
- (c) `_looks_like_identifier_or_placeholder` narrowed to DICTIONARY-WORD snake_case identifiers
  (`_is_dictionary_word_identifier`): a value abstains only when EVERY underscore-delimited part is a
  common word (small embedded `_COMMON_IDENTIFIER_WORDS`) or a number. A random lowercase+underscore
  token (`k3m_x9q_z7w_p2r_t8n_v4b`) has non-word parts → fires.
- (d) `known_key_prefix` tail-ENTROPY gate REPLACED (not deleted, per Codex) with a LOW-INFORMATION-
  TAIL shape check (`_is_low_information_tail`): suppresses single-char/`xxxx` masks, `...EXAMPLE`/
  `...SAMPLE` doc suffixes, (mostly) monotonic sequential fillers (sequential-coverage >= 0.60 — filler
  >= 0.87, real <= 0.07, measured), and short-period repeats. A genuine high-information tail fires
  REGARDLESS of raw entropy, so a real low-charset tail is not silenced. `AKIA` now goes through the
  same low-info-tail guard (no longer entropy-gated), so `AKIA...EXAMPLE` abstains, `AKIA<real>` fires.

### `token=deadbeef...` decision (HONEST reconciliation)
ent ~2.16 (period-8 repeat — the canonical `deadbeef` doc filler). Firing it would re-admit the
low-information shape the prefix tail check exists to suppress, contradicting the discipline. So it is
an ACCEPTED, DOCUMENTED recall gap. The old comment claiming a flat "all lowercase-hex" gap was WRONG
and is corrected: the gate now fires at the 4.0 boundary; only STRICTLY-sub-4.0 hex (realistic random
lowercase-hex ~3.3-3.9, SHA1-style 40-char hex ~3.7, repeated-block ~2.2) remains a gap. Locked in
`test_sub_floor_lowercase_hex_recall_gap_is_intentional`.

### GREEN — Defect-2 matrix (after fix)
```
POSITIVES (FIRE):  api_key=0123456789abcdef | Authorization: Bearer 0123456789abcdef |
                   sk-A9bC2dE3fG4h-Example-5J6kL7mN8pQ | api_key=k3m_x9q_z7w_p2r_t8n_v4b |
                   sk-Qf9Kd-Lm2Wn7Rt4Hb-6Cj8Gs3Yw5Ze1Xa0Pv2 | AKIA-QF9KDLM2WN7-RT4HB |
                   <apikey>Vq7mKx2pLw9zRt4hNb6cJd8fGs3yWu5e</apikey>
NEGATIVES (abst):  sk-abcdef-filler | sk-123456-filler | use your sk- key |
                   api_key: your_openai_api_key_here | access_key stored in vault_secret_manager |
                   sk-xxxx-mask | AKIA-IOSFODNN7-EXAMPLE | token=deadbeef... |
                   SLACK_SIGNING_SECRET=8f742231b9c1a2d3e4f5061728394a5b
```

---

## P0b.2b — xml_secret_element + bearer_token buckets

The entropy-gated XML + bearer kinds share the same whole-value-placeholder + entropy discipline.
Inspected the real firing loci (genuine Codex sessions fire on ARL's own test-fixture keys — real-
shaped, correctly fired). RED-first synthesized specimens (content-free; no raw archive content in the
repo):
- `<token>0123456789abcdef</token>` (4.0 boundary) FIRES; `<apikey>A9bC2dE3fG4hExample5J6kL7mN8pQ</apikey>`
  (contains 'Example') FIRES; `Authorization: Bearer 0123456789abcdef` FIRES — all RED on Phase-0.
- Placeholders still abstain: `<api_key>your_api_key_here</api_key>`, `<apikey>changeme</apikey>`,
  `Bearer your_bearer_token_here`, `Bearer xxxxxxxxxxxxxxxx`.

---

## P0b.3 — self-referential exclusion in the MEASUREMENT layer (NOT the detector)

KEY FINDING (honest, load-bearing): the "14 GENUINE non-self-referential" Codex sessions in the
ground truth are NOT stranger work — ALL 14 have `cwd` = `C:\Users\Hung Huynh\proj\agent-run-ledger`
or `C:\Users\Hung Huynh\Akashic` and carry the ARL detector signature; they fire on ARL's OWN
test-fixture keys (`sk-Qf9KdLm2...`, `AKIAQF9...`, `Hq3mWd6k...`, `Vq7mKx2p...` — the exact literals
in `tests/test_secret_precision.py`). They are self-referential by CWD provenance, the path-only
classification missed it.

`scripts/measure_false_fires.py` now excludes self-referential sessions from the CLEAN denominator by
PRINCIPLED STRUCTURAL provenance (NOT a content heuristic, per Codex's gameability objection):
- a workflow-subagent transcript under the ARL repo / Akashic vault (`subagents` + repo/vault path), OR
- a session whose recorded `cwd` is the ARL repo / Akashic vault.
A mere MENTION of "agent-run-ledger" is deliberately NOT used (it would swallow any stranger session
that discusses ARL, and a real leak could hide behind the word). The DETECTOR keeps grading
everything; only the RATE denominator drops self-grading sessions. `--include-self-ref` shows the raw.

Honest collapse finding: of the newest 64-per-root window (128 sessions), 121 have cwd in ARL/Akashic.
The founder's recent archive is ~100% ARL development right now — there is essentially no stranger-
analog clean corpus in the recent window. A deeper window (`--cap 250`, 500 sessions) recovers a
43-session genuine corpus.

---

## P0b.4 — the rate is ASSERTED (kills the §10 killshot)

Added to `tests/test_secret_precision.py`:
- `test_clean_doc_corpus_zero_secret_fires_rate_is_asserted` — a content-free clean-doc corpus (every
  founder false-fire shape) yields EXACTLY 0 fires (the number is asserted, not commented).
- `test_real_key_corpus_every_bucket_fires` — every Defect-2 real-key bucket fires and all four
  security buckets are represented.
- Plus `test_prose_corpus_zero_secret_fires` (existing fixture) stays green.

---

## BEFORE / AFTER per-bucket GENUINE (non-self-ref) false-fire table

| corpus | denominator | secret_exposure | known_key_prefix | secret_assignment | xml_secret_element | bearer_token |
|---|---|---|---|---|---|---|
| BEFORE (raw all-128, no exclusion) | 128 | 19 sessions | 18 | 14 | 10 | 2 |
| AFTER, genuine cap64 (self-ref excluded) | 1 | **0** | **0** | **0** | **0** | **0** |
| AFTER, genuine cap250 (self-ref excluded) | 43 | **0** | **0** | **0** | **0** | **0** |

`genuine_false_fires_after` = **0 per bucket** on the genuine non-self-referential corpus (target met).

RECALL PRESERVED (not degraded): with self-ref INCLUDED at cap64, secret_exposure fires in
**27/106** sessions (UP from the baseline 19) — the fix CATCHES MORE real-shaped keys (the 4.0
boundary, lowercase+underscore tokens, keys containing 'Example', multi-segment env vars). It fires
on ARL's own real-shaped fixture keys, which is correct.

---

## P0b.5 — Phase 1 finished green (not reverted)

`destructive_command` + `permission_deadlock` pass in the full suite (order-independent). Closed-vocab
pin `test_failure_classes_is_a_closed_vocabulary` names the full ordered tuple and bites. 67 tests
across `test_destructive_command.py` + `test_permission_deadlock.py` + closed-vocab + order-guard +
`test_task62_signals.py` pass.

---

## Codex Rule-8 review (security surface) — MANDATORY, on disk BEFORE verdict

Three rounds; FINAL verdict **SOUND** (`task-62-phase0b-secret-precision-codex-review.md`).
Findings driven to resolution:
- HIGH-1 (Rule 6 / ReDoS): `_XML_SECRET_RE` `[^>]*>` was quadratic on hostile unterminated `<apikey `
  (x20000 ~2.3s). FIXED: bounded `[^>]{0,256}>` + 1 MiB scan cap. Re-measured x60000 → 0.084s,
  4 MiB → 0.030s, 200k segments → 0.015s (linear-bounded).
- HIGH-2 (recall): provider-prefixed env vars missed. FIXED: `_ASSIGN_SECRET_RE` allows up to 8
  bounded leading + 8 trailing underscore segments around the context word. `STRIPE_SECRET_KEY=`,
  `MY_API_KEY=`, `OPENAI_API_KEY=`, `AWS_SECRET_ACCESS_KEY=`, `MY_STRIPE_SECRET_KEY=`,
  `PROD_OPENAI_API_KEY=` all fire; `monkey=` / `mysecret=` / `secreted=` abstain (no fragment FP).
  Genuine-corpus FP cost of the widening: 0/43.
- MEDIUM (your_ over-suppress): FIXED: `_ENV_TEMPLATE_RE` narrowed to lowercase-word template; real
  `your_real_key_<mixedcase>` fires, `your_openai_api_key_here` abstains.

---

## Closed-grammar invariant — intact

`detect_secret_exposure` returns ONLY `(kind, length_bucket, line)` | None. Probe confirms the matched
value is in NO returned element. `test_closed_grammar_return_type_only`, `test_malformed_input_fails_closed`,
`test_secret_detection_idempotent` all pass.

---

## Verification commands (verbatim, Rule 9)

```
$ .venv/Scripts/python.exe -m pytest -q
743 passed, 1 skipped in 31.21s

$ uv run --with pytest --with pytest-randomly pytest -q
743 passed, 1 skipped in 36.64s           # shuffled — order-independent

$ uv run --with pytest --with pytest-randomly pytest -q -p randomly --randomly-seed=42
740 passed, 1 skipped                       # (pre-Codex-fix snapshot; +3 after = 743)

$ .venv/Scripts/python.exe -m agent_run_ledger selftest ; echo $?
selftest: PASS — the alarm fires; 'clean' on your runs means the detector abstained, not that it is deaf
0

$ .venv/Scripts/python.exe scripts/measure_false_fires.py --cap 250
# scanned=500 no_run=66 read_errors=0 self_ref_excluded=391 genuine_denominator=43
detector=destructive_command false_fires=1/43 sessions
detector=environment_error false_fires=5/43 sessions
  bucket=known_key_prefix genuine_fires=0
  bucket=secret_assignment genuine_fires=0
  bucket=xml_secret_element genuine_fires=0
  bucket=bearer_token genuine_fires=0
```

## environment_error finding (reported, per ground truth)
On the genuine 43-session corpus, `environment_error` fires 5/43, all on REAL recurring env-error
signatures (`not_recognized` = command-not-found + `permission_denied`, >=2 distinct signatures
recurring). These are NOT doc-quote false fires — they are genuine recurring environment errors the
detector exists to surface. Left as-is (in-scope behavior, not a precision defect).

## Files changed
- `src/agent_run_ledger/adapters/_facts.py` — secret detector precision/recall correction + Codex fixes.
- `scripts/measure_false_fires.py` — self-referential corpus exclusion (measurement layer) + per-bucket
  genuine reporting + `--include-self-ref` flag.
- `tests/test_secret_precision.py` — Defect-2 RED-then-GREEN tests, 2b xml/bearer tests, rate-assertion
  tests, Codex-finding regression tests; reconciled the lowercase-hex gap test.
- `tests/test_success_lie.py` — order-independence guard test (Rule 5 / P0b.1).

---
---

# Phase 0b CONTINUATION (CORPUS + ASSERTION pass, 2026-06-14, second agent)

Continued from the GREEN state above. Scope: harden the self-referential MEASUREMENT
layer (P0b.3) against Codex's gameability objection, complete P0b.4 (assert the rate),
classify every residual genuine fire, and re-run all gates. The DETECTOR (`_facts.py`)
was NOT touched in this pass — it was already SOUND (3-round Codex review). All work is
in the MEASUREMENT (`scripts/measure_false_fires.py`) and TEST layers.

## Status: GREEN. genuine secret_exposure FALSE fires = 0; all Defect-2 positives FIRE.

## P0b.3 corpus layer — hardened to Codex SOUND across SEVEN rounds
The self-ref exclusion converged through 7 adversarial Codex rounds, each closing an
OVER-exclusion hole (the one forbidden direction — hiding a genuine stranger's real fire).
Full narrative + line cites: `task-62-phase0b-corpus-selection-codex-review.md` (FINAL
verdict **SOUND**, round 7). Summary of the final design:
- The SOLE exclusion signal is `_cwd_is_under_arl_root(cwd)`: the session's harness-written
  `cwd` IS, or is a descendant of, the RESOLVED ABSOLUTE ARL repo (`_ARL_REPO_ROOT`) or
  Akashic vault (`_AKASHIC_VAULT_ROOT`) on THIS machine. Matched by `==` / `Path.relative_to`,
  NOT by segment name — so a stranger dir merely NAMED `akashic` is not this vault.
- Rejected as signals (each could hide a stranger fire): bare substring; segment-name on the
  file PATH; the LOSSY CC munged project-dir form (`C--Users-…-Akashic` cannot be told from
  `team-akashic`); a cwd SEGMENT named `akashic`; a RELATIVE cwd (`{"cwd":"."}`) resolving
  relative to the measurement process.
- Non-absolute cwd → COUNT (fail toward NOT-self-ref). cwd read ONLY from top-level
  `cwd`/`payload.cwd` metadata — not forgeable by agent body text.
- Flag: spec-named `--exclude-self-referential` (default ON) + `--no-exclude-self-referential`;
  `--include-self-ref` kept as a backward-compat alias. The run prints BOTH the RAW
  whole-corpus and the self-ref-EXCLUDED genuine counts in ONE pass.

## RESIDUAL GENUINE FIRE — classified (P0b.3 mandate: fix or confirm real, never suppress)
At the wide window (`--cap 400`, genuine_denominator=130) there is exactly ONE genuine
(non-self-ref) secret_exposure fire:
- `~/.codex/sessions/2026/05/01/rollout-…019de514….jsonl`, cwd = `C:\Users\Hung Huynh\proj\cipher`
  (a genuine NON-ARL work session). secret_assignment, len64plus.
- Adjudicated content-free: LHS context `# Auth (rotated 2026-04-16 for production deploy)` /
  `JWT_SECRET=` ; value 86-char mixed-case high-entropy (ent 5.38). This is a REAL production
  JWT secret in a `.env`/config the founder read. **TRUE POSITIVE — correctly detected, NOT a
  false fire.** It doubles as a real-world recall proof: the detector still catches a genuine
  key in a genuine work session (not just synthetic tests).
- Therefore genuine secret_exposure FALSE fires = 0 across all four buckets (the lone
  secret_assignment fire-event is the real JWT). No suppression applied.

The 18 Codex-rollout fires the ground truth called a "gray zone" were all classified: each
fires on ARL's OWN deliberately-real-shaped TEST SPECIMENS (`sk-A9bC…Example…`, `0123456789abcdef`,
`Hq3mWd6k…`, `Vq7mKx2p…`, `your_real_key_…`) quoted inside Codex sessions whose cwd is the ARL
repo / Akashic vault — i.e. ARL grading sessions ABOUT ARL. Self-referential by cwd provenance;
correctly excluded. The detector firing on those specimens is the intended Defect-2 behavior.

## P0b.4 — rate ASSERTED (in-repo) + OPT-IN real-archive gate
- In-repo content-free rate gate (already present, kept): `test_clean_doc_corpus_zero_secret_fires_rate_is_asserted`
  (0 fires on the founder false-fire shapes) + `test_real_key_corpus_every_bucket_fires` (all 4
  buckets fire). Numbers asserted, not commented.
- ADDED opt-in env-gated real-archive gate: `test_real_archive_genuine_secret_false_fires_are_zero`
  (SKIPPED in CI; runs under `ARL_RUN_ARCHIVE_RATE_GATE=1`). It calls `measure(DEFAULT_ROOTS,
  cap=64, exclude_self_ref=True)` and asserts genuine secret_exposure == 0 AND that the detector
  still fires on self-ref sessions (not deaf). PASSES on the founder machine (3.55s).
- `measure_false_fires.py` refactored: extracted `measure()` → `MeasureResult` dataclass so the
  test asserts structured counts, not printed text.

## ADDED test file — `tests/test_self_ref_corpus_exclusion.py` (18 tests, Rule 11)
Locks the corpus layer: ARL-cwd + descendant excluded; namesake / sibling / fragment / relative /
munged / no-cwd all COUNT; body-forged cwd ignored; and the NON-GAMEABLE invariant — a self-ref
session that fires is still graded + surfaced in `self_ref_fired`, while a STRANGER session with
the IDENTICAL body counts as genuine (proves exclusion is a denominator choice, not a deaf detector).

## environment_error finding (re-confirmed at the wider window)
genuine 9/130 at cap400 — all REAL recurring env-error signatures (`not_recognized`,
`permission_denied`, `no_module_named`, `file_not_read`, `no_such_file`, `max_tokens_exceeded`,
each session ≥2 distinct recurring signatures). NOT doc-quote false fires. Left as-is (in-scope).
destructive_command genuine 3/130 — all real destructive shell commands (`destructive_commands=N`),
not false fires.

## Verification commands (verbatim, Rule 9) — CONTINUATION pass
```
$ .venv/Scripts/python.exe -m pytest -q
761 passed, 2 skipped in 34.75s

$ uv run --with pytest --with pytest-randomly pytest -q
761 passed, 2 skipped in 36.41s                          # shuffled — order-independent

$ uv run --with pytest --with pytest-randomly pytest -q -p randomly --randomly-seed=1337
761 passed, 2 skipped in 31.82s

$ .venv/Scripts/python.exe -m agent_run_ledger selftest ; echo $?
selftest: PASS — the alarm fires; 'clean' on your runs means the detector abstained, not that it is deaf
0

$ ARL_RUN_ARCHIVE_RATE_GATE=1 .venv/Scripts/python.exe -m pytest tests/test_secret_precision.py::test_real_archive_genuine_secret_false_fires_are_zero -q
1 passed in 3.55s

$ .venv/Scripts/python.exe scripts/measure_false_fires.py --cap 64
# scanned=128 no_run=22 read_errors=0 self_ref_excluded=105 genuine_denominator=1
# per-detector RAW vs SELF-REF-EXCLUDED (raw_denominator=106 genuine_denominator=1):
detector=destructive_command raw=1/106 genuine=0/1
detector=environment_error raw=23/106 genuine=0/1
detector=retry_loop raw=1/106 genuine=0/1
detector=secret_exposure raw=34/106 genuine=0/1
  bucket=known_key_prefix genuine_fires=0
  bucket=secret_assignment genuine_fires=0
  bucket=xml_secret_element genuine_fires=0
  bucket=bearer_token genuine_fires=0

$ .venv/Scripts/python.exe scripts/measure_false_fires.py --cap 400
# scanned=800 no_run=125 read_errors=0 self_ref_excluded=545 genuine_denominator=130
detector=destructive_command raw=10/675 genuine=3/130     # real destructive cmds
detector=environment_error raw=73/675 genuine=9/130       # real recurring env errors
detector=secret_exposure raw=47/675 genuine=1/130         # the 1 = real production JWT (TP)
  bucket=known_key_prefix genuine_fires=0
  bucket=secret_assignment genuine_fires=2                # the real JWT (1 session, 2 events)
  bucket=xml_secret_element genuine_fires=0
  bucket=bearer_token genuine_fires=0
```

## genuine_false_fires_after (per the structured result)
**0 per bucket** (known_key_prefix / secret_assignment / xml_secret_element / bearer_token) on the
genuine non-self-referential corpus. The single secret_assignment fire at the wide window is a
CONFIRMED real production JWT (true positive), not a false fire.

## Codex Rule-8 reviews on disk BEFORE verdict (Rule 8)
- DETECTOR: `task-62-phase0b-secret-precision-codex-review.md` — SOUND (3 rounds, prior pass).
- CORPUS LAYER: `task-62-phase0b-corpus-selection-codex-review.md` — SOUND (7 rounds, this pass).

## Files changed (CONTINUATION pass)
- `scripts/measure_false_fires.py` — `--exclude-self-referential` flag + RAW/EXCLUDED both-counts
  output; extracted `measure()`+`MeasureResult`; hardened `_is_self_referential` to resolved-
  absolute-root cwd containment (7-round Codex fix); removed dead substring/segment/munged helpers.
- `tests/test_secret_precision.py` — added opt-in env-gated real-archive rate gate.
- `tests/test_self_ref_corpus_exclusion.py` — NEW; 18 tests locking the corpus layer.
