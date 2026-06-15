export const meta = {
  name: 'task62-phase0b-precision-correction',
  description: 'Correct the NOT-SOUND Phase 0 secret precision fix: close recall holes, drive genuine false-fires to 0 on all 4 buckets, corpus-layer self-ref exclusion, assert-the-rate, Codex Rule-8 gated',
  whenToUse: 'Phase 0b per 05-agents/serocy/pending/2026-06-14-arl-phase0b-precision-recall-correction.md. Operator issues merge verdict (Rule 10).',
  phases: [
    { title: 'P0b-precision', detail: 'close recall holes + drive all-4-bucket false-fires to 0 (TDD, RED first)' },
    { title: 'P0b-corpus', detail: 'self-ref exclusion in measurement layer + assert-the-rate test' },
    { title: 'P0b-codex', detail: 'Codex Rule-8 re-review of the corrected secret detector, file on disk' },
    { title: 'P0b-verify', detail: 'independent adversarial verify: recall holes + prose false fires + leak + fail-closed' },
  ],
}

const REPO = 'C:/Users/Hung Huynh/proj/agent-run-ledger'
const PYEXE = '.venv/Scripts/python.exe'
const ARCHIVE = 'C:/Users/Hung Huynh/.claude/projects/C--Users-Hung-Huynh-Akashic'

// ── EXACT current-state context, measured on disk 2026-06-14 after stopping the prior workflow ──
const CTX = `
REPO: ${REPO}  (branch task-62-recall-sprint). DO NOT create a branch, commit, or merge — Rule 10, operator issues the verdict. DO NOT touch the 2026-06-30 kill gate (firewalled).
Run: ${PYEXE} -m pytest -q  (cwd=repo). Full-suite random order (to catch pollution): uv run --with pytest --with pytest-randomly pytest -q. CLI: ${PYEXE} -m agent_run_ledger <cmd>. selftest: ${PYEXE} -m agent_run_ledger selftest (exit 0).
Real-archive precision audit (tests can't read the archive; this script can): ${PYEXE} scripts/measure_false_fires.py --cap 64.

SPEC YOU ARE EXECUTING: ${'C:/Users/Hung Huynh/Akashic/05-agents/serocy/pending/2026-06-14-arl-phase0b-precision-recall-correction.md'} — READ IT FIRST, end to end. It is authoritative. Two Codex re-reviews are already folded into it (agents a36edd779e17d4ba4, a1deace4d333a30ca). Honor every "Codex:" correction inline.

GROUND TRUTH measured on the CURRENT tree (2026-06-14, AFTER the prior workflow was stopped — note these numbers DIFFER from the spec's mid-build snapshot; trust THESE):
- Full suite: 727 passed, 1 skipped — GREEN, and run-order-INDEPENDENT (verified across pytest-randomly seeds 1/42/1337 + default). Defect 3 (test pollution) ALREADY HEALED by a later phase before the stop — RE-VERIFY it stays healed (run a shuffled suite), but it is not currently red. FAILURE_CLASSES is a static module-level tuple in models.py (no runtime registration side-effect); the closed-vocab test asserts the exact ordered tuple — if you change the order, update that pin.
- scripts/measure_false_fires.py --cap 64 (128 sessions, 21 no_run): detector=secret_exposure false_fires=18/128. Breaking that down:
  * 4 of the 18 are SELF-REFERENTIAL (ARL's OWN workflow subagent transcripts under .../subagents/workflows/wf_ebc2a48e-224/ — the prior workflow grading its own session about secrets). These must be excluded by the CORPUS layer (P0b.3), NOT the detector.
  * 14 of the 18 are GENUINE non-self-referential work sessions — ALL Codex rollouts under ~/.codex/sessions/2026/06/{12,13,14}/ (Codex sessions that discuss/quote secrets in prose). By secret_kind across the GENUINE fires: known_key_prefix=18, secret_assignment=14, xml_secret_element=10, bearer_token=2 (fire-events; a session fires multiple). ALL FOUR buckets must be driven to 0 on genuine sessions via the detector fix — suppression is NOT allowed for these.
- Other detectors on the same sweep (for the precision audit table): environment_error=25/128 (PRE-EXISTING, env-error recurrence — investigate whether any are doc-quote false fires; if all are real recurring env errors leave them, but REPORT the finding), destructive_command=1/128, retry_loop=1/128. permission_deadlock=0.

THE APPLIED PHASE-0 SECRET CODE (src/agent_run_ledger/adapters/_facts.py, lines ~686-868) — the NOT-SOUND fix you are correcting:
- _SECRET_MIN_ENTROPY = 4.0 (line ~746). Gate is "_shannon_entropy(value) <= floor => abstain" (STRICTLY below; ==4.0 abstains). DEFECT: api_key=0123456789abcdef measures exactly 4.0 -> MISSED; pure-lowercase-hex real keys (Slack signing secret, HMAC, SHA-hex keys) measure <=4.0 -> MISSED.
- _PLACEHOLDER_MARKERS (line ~755) matched as a SUBSTRING via "any(marker in lowered ...)". DEFECT: a real key containing 'example'/'test'/'sample' as a substring (sk-A9bC2dE3fG4h-Example-5J6kL7mN8pQ) -> MISSED.
- _looks_like_identifier_or_placeholder (line ~770): abstains on ANY [a-z0-9_]+ value containing '_'. DEFECT (Codex): a real token can be lowercase+underscore -> over-broad abstain. Narrow to DICTIONARY-WORD identifiers, not all snake_case.
- known_key_prefix (NOT entropy-gated in _SECRET_PATTERNS, line ~714) is suppressed on long filler tails ONLY by _known_prefix_is_credential's TAIL-ENTROPY gate (line ~853). Codex: do NOT delete that gate (reopens FPs on sk-abcdef-filler / sk-123456-filler). REPLACE the tail check to suppress LOW-INFORMATION tails (sequential 0123…, alphabetic abcd…, single-char repeats) while firing on real high-information tails. Verified: bare prose "use your sk- key" already does NOT fire (good) — the problem is long filler tails, not bare mentions.
- xml_secret_element + bearer_token (entropy-gated, _SECRET_PATTERNS lines ~715-716): the spec's P0b.2b says ALSO fix these (12 of the genuine fires). Inspect what they fire on (the measure script prints the locus per fire), apply the same low-information-tail / whole-value-placeholder discipline. RED test per bucket from a real firing specimen first.
- CLOSED-GRAMMAR INVARIANT (non-negotiable): detect_secret_exposure returns ONLY (kind, length_bucket, line) — the matched value is read transiently for length/entropy and NEVER returned/stored/hashed/snippeted. Preserve this exactly.
- Both adapters call _secret_facts (claude_code.py ~L838, codex.py ~L638); NOT error-gated (a secret in clean output is the danger). secret_carrier in {tool_output, tool_input}.

TEST CONVENTIONS (match tests/test_task62_signals.py + tests/test_secret_precision.py exactly): from typer.testing import CliRunner; from agent_run_ledger.cli import app. _verdict(path,tmp_path)-> (exit, payload). FIRE: exit 3, class in {r['observed_failure']}. ABSTAIN: exit 0, payload['receipt_count']==0. Fixtures are .jsonl session logs in tests/fixtures/. For pure-matcher unit tests, import detect_secret_exposure from agent_run_ledger.adapters._facts with sys.path/src (the existing test does PYTHONPATH=src).

RULES: Rule 11 TDD (RED first, ALWAYS — the §10 killshot already bit once here: green hand-picked tests ≠ bug fixed). Rule 8 Codex re-review MANDATORY on the secret detector before any verdict, file on disk. Rule 6 fail-closed. Rule 5 idempotency/purity. Rule 13 self-contained. Rule 9 verbatim command output in results files.
DELIVERABLES on disk under ${REPO}/in-progress/reviews/.
`

const RESULT_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['status', 'summary', 'files_changed', 'tests_added', 'suite_result', 'selftest_exit', 'results_file'],
  properties: {
    status: { type: 'string', enum: ['GREEN', 'RED', 'BLOCKED', 'PARTIAL'] },
    summary: { type: 'string' },
    files_changed: { type: 'array', items: { type: 'string' } },
    tests_added: { type: 'array', items: { type: 'string' } },
    suite_result: { type: 'string', description: 'verbatim tail of pytest -q AND a shuffled run (Rule 9)' },
    selftest_exit: { type: 'integer' },
    genuine_false_fires_after: { type: 'string', description: 'secret_exposure false_fires on GENUINE (non-self-ref) sessions after the fix — target 0, per bucket' },
    positive_keys_still_fire: { type: 'boolean', description: 'all Defect-2 real-key shapes still FIRE' },
    results_file: { type: 'string' },
    blockers: { type: 'array', items: { type: 'string' } },
  },
}
const CODEX_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['codex_reachable', 'verdict', 'review_file', 'findings'],
  properties: {
    codex_reachable: { type: 'boolean' },
    verdict: { type: 'string', enum: ['SOUND', 'NOT-SOUND', 'BLOCKED'] },
    review_file: { type: 'string' },
    findings: { type: 'array', items: { type: 'string' } },
  },
}
const VERIFY_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['verdict', 'recall_holes_found', 'prose_false_fires_found', 'leaks_found', 'fail_open_found', 'details'],
  properties: {
    verdict: { type: 'string', enum: ['SOUND', 'CRACKED'] },
    recall_holes_found: { type: 'array', items: { type: 'string' }, description: 'real key shapes the corrected detector STILL misses' },
    prose_false_fires_found: { type: 'array', items: { type: 'string' } },
    leaks_found: { type: 'array', items: { type: 'string' } },
    fail_open_found: { type: 'array', items: { type: 'string' } },
    measured_genuine_false_fires: { type: 'string', description: 'the verifier-measured genuine secret false-fire count' },
    details: { type: 'string' },
  },
}

// ═══ P0b.1+P0b.2+P0b.2b — fix pollution-if-any + close recall holes + drive 4-bucket FPs to 0 ═══
phase('P0b-precision')
log('Phase 0b precision — close recall holes + drive genuine false-fires to 0 across all 4 secret buckets (TDD RED-first)')

const fix = await agent(`${CTX}

YOU ARE THE PHASE 0b PRECISION-CORRECTION BUILD AGENT. Read the spec file first. The applied Phase-0 secret fix is NOT-SOUND. Correct it. TDD — write the RED tests FIRST from the Defect-2 examples, watch them fail, then make them pass. Green hand-picked tests are NOT proof (the §10 killshot already happened here).

P0b.1 — POLLUTION CHECK (cheap, first). Run a shuffled full suite (uv run --with pytest --with pytest-randomly pytest -q) AND default order. Current ground truth says it's GREEN/order-independent at 727 passed/1 skipped — CONFIRM that. If it IS red under some order, fix the shared-state/ordering dependence and add a Rule-5-style test importing detectors in two orders asserting identical FAILURE_CLASSES. If green, add the two-order import test anyway as a guard and note it was already healed.

P0b.2 — RED FIRST. Add to tests/test_secret_precision.py these tests (they must FAIL on the current code; paste verbatim RED output):
  POSITIVES that currently MISS and must FIRE after the fix:
   - api_key=0123456789abcdef  (entropy exactly 4.0 — currently abstains; must fire)
   - Authorization: Bearer 0123456789abcdef  (bearer, must fire)
   - sk-A9bC2dE3fG4h-Example-5J6kL7mN8pQ  (real high-entropy, contains substring 'Example' — must fire)
   - token=deadbeefdeadbeefdeadbeefdeadbeef  (low-charset hex real key — see note below)
   - a lowercase+underscore REAL token shape that is NOT a dictionary word (e.g. api_key=k3m_x9q_z7w_p2r_t8n_v4b — must fire; narrowed identifier guard must not abstain on it)
  NEGATIVES that must still ABSTAIN (no false fire):
   - sk-abcdef-filler , sk-123456-filler  (low-information filler tails)
   - "use your sk- key"  (bare prose mention)
   - api_key: your_openai_api_key_here , access_key stored in vault_secret_manager  (whole-value placeholder / dictionary-word identifier)
  NOTE on token=deadbeef... : decide HONESTLY. A 32-char repeated-substring hex measures ~2.16 (low). If you can fire it without re-admitting doc-noise hex (abcdef0123456789..., SHA1-of-empty da39a3ee...), do so. If not, it is an ACCEPTED, DOCUMENTED recall gap (lowercase-hex) — but you may NOT silently keep the existing 4.0 comment's gap if the spec's Defect-2 lists it as a hole to close. Reconcile: close what you can without FPs; document precisely what remains, and make the existing comment match reality.

P0b.2 GREEN — fix src/agent_run_ledger/adapters/_facts.py:
  (a) Entropy gate: flip <= to < (so ==4.0 fires) OR lower nothing-else; AND keep the gate ONLY on the weak secret_assignment generic path. Measure that flipping <4.0 does NOT re-admit doc-noise on the real archive (re-run measure script).
  (b) Replace SUBSTRING _PLACEHOLDER_MARKERS with WHOLE-VALUE anchored placeholder patterns (the value IS your_..._here / <...> / changeme / example / sample / dummy / xxxx as the whole token, allowing surrounding scheme like sk-<placeholder>), so a real key merely CONTAINING 'example' fires.
  (c) Narrow _looks_like_identifier_or_placeholder to DICTIONARY-WORD identifiers (split on _, check against a small embedded common-word list like secret/key/manager/vault/your/api/token/access/config/example/sample/test/changeme/placeholder), NOT all snake_case. A random lowercase+underscore token must NOT abstain.
  (d) known_key_prefix: REPLACE the tail-entropy gate in _known_prefix_is_credential with a LOW-INFORMATION-TAIL check — suppress sequential runs (0123…/9876…), alphabetic runs (abcd…), single-char repeats, and short-period repeats; FIRE on genuine high-information tails. Do NOT delete the gate. AKIA stays shape-gated (small uppercase alphabet ~4.0) but with the whole-value + low-info-tail placeholder guard.

P0b.2b — xml_secret_element + bearer_token: inspect what they fire on in the 14 genuine sessions (run measure script, read the locus). Apply the same whole-value-placeholder + low-information-value discipline to their entropy-gated values. RED test per bucket from a real firing specimen (content-free — synthesize an equivalent prose shape; do NOT copy raw archive content into the repo) before fixing.

After GREEN: closed-grammar invariant MUST still hold (only kind/bucket/line out). Run full suite + shuffled suite + selftest. Re-run scripts/measure_false_fires.py --cap 64; report per-bucket genuine (non-self-ref) false-fire counts. Write results to ${REPO}/in-progress/reviews/task-62-phase0b-precision-results.md with: RED output, the fix, the before/after per-bucket genuine false-fire table, the positive-key regression list, full+shuffled suite tails, selftest exit.

status=GREEN only if: every Defect-2 positive fires, every named negative abstains, full suite green AND order-independent, selftest 0, closed-grammar intact. Set genuine_false_fires_after to the per-bucket count (target 0 on genuine sessions; the 4 self-ref ones are handled in P0b-corpus next).`,
  { label: 'p0b-precision-fix', phase: 'P0b-precision', schema: RESULT_SCHEMA })
log(`P0b precision: ${fix?.status} — genuine FF after: ${fix?.genuine_false_fires_after}`)

if (!fix || fix.status !== 'GREEN') {
  return { halted: 'P0B_PRECISION_NOT_GREEN', reason: 'Correction is the launch blocker; stop for operator.', fix }
}

// ═══ P0b.3 + P0b.4 — corpus-layer self-ref exclusion + ASSERT THE RATE ═══
phase('P0b-corpus')
log('Phase 0b corpus — self-referential exclusion in the MEASUREMENT layer (not the detector) + assert-the-rate test')

const corpus = await agent(`${CTX}

YOU ARE PHASE 0b CORPUS+ASSERTION. The precision fix landed. Now: (P0b.3) the residual false fires are partly ARL grading its OWN secret-discussion transcripts. The self-referential filter MUST live in the MEASUREMENT/corpus-selection layer, NEVER in the detector (a detector-level "skip ARL-looking content" is GAMEABLE — a real leak inside ARL-looking content would hide; Codex's key objection).

P0b.3 — in scripts/measure_false_fires.py: add a --exclude-self-referential flag (default ON) that drops sessions whose path matches ARL's own workflow/subagent/fixture signatures (subagents/workflows/, the repo's own tests/fixtures, transcripts whose content signature is an ARL receipt/Codex-review-of-ARL). EXCLUDE from the CLEAN denominator only — the detector keeps grading everything. Print BOTH counts: raw and self-ref-excluded. After exclusion, re-measure --cap 64; report genuine secret_exposure false_fires (target 0). NOTE: the 14 Codex ~/.codex/sessions rollouts that discuss ARL's secret code are a gray zone — the spec says any residual on a GENUINE work session must be FIXED via the detector (P0b.2/2b), not suppressed. So: classify each — if it's ARL grading its own session (self-ref), exclude; if it's a genuine work session quoting a secret in prose, it must have been fixed by P0b.2/2b (if any still fire, report them as a BLOCKER, do not suppress).

P0b.4 — KILL THE §10 KILLSHOT: ASSERT THE RATE. Add a test (tests/test_secret_precision.py or a new tests/test_secret_rate_gate.py) that does NOT just check hand-picked cases — it must assert the measured rate. Since the suite cannot read the live archive, capture a SMALL, CONTENT-FREE representative set: build in-repo fixtures derived from the SHAPES of the firing sessions (prose containing secret-discussion in tool output across all 4 bucket shapes — NO raw archive content, synthesize equivalents) and assert detect_secret_exposure / arl verdict returns 0 fires on ALL of them, AND that the Defect-2 real keys all fire. The test name must make clear it is the rate gate. If feasible, ALSO add an opt-in (env-gated, skipped in CI) test that runs measure_false_fires.py against the real archive asserting genuine==0 — so the real number is assertable on the founder's machine, not just commented.

Run full suite + shuffled + selftest. Append to ${REPO}/in-progress/reviews/task-62-phase0b-precision-results.md the raw-vs-excluded measurement table and the rate-gate test. Return structured result (genuine_false_fires_after = the post-exclusion genuine count; positive_keys_still_fire from the rate gate).`,
  { label: 'p0b-corpus-and-rate', phase: 'P0b-corpus', schema: RESULT_SCHEMA })
log(`P0b corpus+rate: ${corpus?.status} — genuine FF: ${corpus?.genuine_false_fires_after}`)

if (!corpus || corpus.status !== 'GREEN') {
  return { halted: 'P0B_CORPUS_NOT_GREEN', fix, corpus }
}

// ═══ P0b-codex — Codex Rule-8 RE-REVIEW (hard-required; HALT if unreachable) ═══
phase('P0b-codex')
log('Phase 0b Codex Rule-8 re-review of the corrected secret detector (HARD-REQUIRED)')

const codex = await agent(`${CTX}

YOU ARE THE CODEX RULE-8 RE-REVIEW DRIVER. The PRIOR Codex review graded the Phase-0 fix NOT-SOUND. Drive a REAL Codex adversarial re-review of the CORRECTED secret detector (codex-cli 0.139.0 at ~/AppData/Roaming/npm/codex on Windows, ~/.npm-global/bin/codex on WSL).

1. git diff -- src/agent_run_ledger/adapters/_facts.py tests/test_secret_precision.py scripts/measure_false_fires.py (and any new rate-gate test).
2. Drive Codex with this charge: "This corrects a precision fix you previously graded NOT-SOUND. Verify the corrections actually hold: (a) recall holes CLOSED — api_key=0123456789abcdef (entropy 4.0), bearer hex, sk-...Example..., lowercase-underscore real token all FIRE now? (b) false positives NOT reopened — sk-abcdef-filler, sk-123456-filler, whole-value placeholders, dictionary-word identifiers all ABSTAIN? (c) the low-information-tail replacement for known_key_prefix is sound — no real high-info tail suppressed, no filler tail fired? (d) xml_secret_element + bearer_token buckets fixed too? (e) closed-grammar invariant intact — zero value chars out? (f) the self-referential exclusion lives in the MEASUREMENT layer, not a gameable detector suppression? (g) fail-closed on malformed input? Name any remaining recall hole or FP."
3. Write the verbatim Codex verdict + findings to ${REPO}/in-progress/reviews/task-62-phase0b-secret-exposure-codex-rereview.md (codex-cli version, diff/SHA reviewed, raw output).
4. If Codex is genuinely unreachable after real attempts on BOTH binaries, codex_reachable=false, verdict=BLOCKED — do NOT fabricate.

Return the structured result; review_file MUST exist on disk.`,
  { label: 'p0b-codex-rereview', phase: 'P0b-codex', schema: CODEX_SCHEMA, agentType: 'codex:codex-rescue' })
log(`P0b Codex: reachable=${codex?.codex_reachable} verdict=${codex?.verdict}`)

if (!codex || !codex.codex_reachable) {
  return { halted: 'CODEX_UNREACHABLE', reason: 'Rule 8 hard-requires a real Codex review (operator: hard-require). Run codex manually, then resume.', fix, corpus, codex }
}
if (codex.verdict === 'NOT-SOUND') {
  log('Codex still NOT-SOUND — one reconcile pass against its findings')
  const reconcile = await agent(`${CTX}

Codex re-review returned NOT-SOUND on the corrected secret detector. Findings:
${(codex.findings || []).map((f, i) => `  ${i + 1}. ${f}`).join('\n')}
Address EACH (RED test first per finding). Preserve all Defect-2 positives firing, all named negatives abstaining, closed-grammar, full+shuffled suite green, selftest 0. Re-run measure script. Append to the Phase 0b results file. Return structured result.`,
    { label: 'p0b-reconcile', phase: 'P0b-codex', schema: RESULT_SCHEMA })
  log(`P0b reconcile: ${reconcile?.status}`)
  if (!reconcile || reconcile.status !== 'GREEN') {
    return { halted: 'CODEX_NOT_SOUND_UNRECONCILED', fix, corpus, codex, reconcile }
  }
}

// ═══ P0b-verify — independent adversarial verify (no self-certify) ═══
phase('P0b-verify')
log('Phase 0b adversarial verify — independent agent hunts recall holes, prose false fires, leaks, fail-open')

const verify = await agent(`${CTX}

YOU ARE THE INDEPENDENT ADVERSARIAL VERIFIER. You did NOT build this. Try to BREAK the corrected secret detector. Default to finding a crack — this fix was already NOT-SOUND once.

ATTACK 1 — RECALL HOLES (the dangerous direction for a security detector): construct real-credential SHAPES the corrected detector STILL misses. Try: hex keys at/near the entropy boundary; real keys containing placeholder words as substrings; lowercase-underscore real tokens; base64 keys; known prefixes with genuine high-info tails; values just under length thresholds. Report every real key shape that abstains.
ATTACK 2 — PROSE FALSE FIRES: hostile-but-clean prose quoting secrets/identifiers/snake_case configs/placeholders/SHAs/lockfile-hashes as EXAMPLES. Report any detector you make fire on clean prose.
ATTACK 3 — LEAK: try to get ANY raw value char into the verdict --json, share_line, or coverage. Report any leak.
ATTACK 4 — FAIL-CLOSED (Rule 6): malformed/truncated/empty/huge inputs — confirm exit 1, never silently clean.
ATTACK 5 — measure it yourself: run scripts/measure_false_fires.py --cap 64 independently; report the genuine (non-self-ref) secret_exposure false-fire count and per bucket; confirm 0 (or each residual is a manually-confirmed real key by shape).

Return the structured verdict. CRACKED if you found ANY prose false fire OR value leak OR fail-open OR a recall hole on a clearly-real key the spec named. List recall_holes_found regardless (they may be accepted/documented gaps — name them).`,
  { label: 'p0b-adversarial-verify', phase: 'P0b-verify', schema: VERIFY_SCHEMA })
log(`P0b verify: ${verify?.verdict} — recall_holes=${(verify?.recall_holes_found || []).length} prose_FP=${(verify?.prose_false_fires_found || []).length} leaks=${(verify?.leaks_found || []).length}`)

let verifyFix = null
const mustFix = verify && verify.verdict === 'CRACKED' &&
  ((verify.prose_false_fires_found || []).length > 0 || (verify.leaks_found || []).length > 0 || (verify.fail_open_found || []).length > 0)
if (mustFix) {
  log('Verifier CRACKED (FP/leak/fail-open) — one fix pass')
  verifyFix = await agent(`${CTX}

The adversarial verifier broke the corrected detector. Fix every prose false fire / leak / fail-open below (RED regression test each, preserve all real-key positives + closed grammar + green order-independent suite + selftest 0). Re-run measure script. Append to ${REPO}/in-progress/reviews/task-62-phase0b-precision-results.md.
FINDINGS:
  prose false fires: ${JSON.stringify(verify.prose_false_fires_found)}
  leaks: ${JSON.stringify(verify.leaks_found)}
  fail-open: ${JSON.stringify(verify.fail_open_found)}
Return structured result.`,
    { label: 'p0b-verify-fix', phase: 'P0b-verify', schema: RESULT_SCHEMA })
  log(`P0b verify-fix: ${verifyFix?.status}`)
}

return {
  branch: 'task-62-recall-sprint (NOT merged — Rule 10)',
  phase0b_precision: fix,
  phase0b_corpus_and_rate: corpus,
  codex_rereview: codex,
  adversarial_verify: verify,
  verify_fix: verifyFix,
  honest_summary_inputs: {
    genuine_false_fires_after: corpus?.genuine_false_fires_after,
    positive_keys_still_fire: corpus?.positive_keys_still_fire,
    codex_verdict: codex?.verdict,
    adversarial_verdict: verify?.verdict,
    recall_holes_documented: verify?.recall_holes_found,
  },
}
