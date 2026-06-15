export const meta = {
  name: 'task62-precision-recall-sprint',
  description: 'Close the secret_exposure precision crack + fill buildable D-tier recall cracks, TDD, Codex-gated, zero new prose false-fires',
  whenToUse: 'Task 62 build-track: precision fix (launch blocker) then recall floor, fenced honestly. Operator issues the merge verdict (Rule 10).',
  phases: [
    { title: 'P0-precision', detail: 'RED prose-corpus test, fix secret_exposure entropy+channel-gate, audit all detectors, Codex Rule-8 review' },
    { title: 'P0-codex', detail: 'Codex adversarial review of secret_exposure + signal-gating change, file on disk' },
    { title: 'P1-recall', detail: 'destructive-command-input, permission-denial-deadlock (both adapters), adapter-asymmetry coverage' },
    { title: 'P1-measure', detail: 're-measure recall vs 97-row denominator + false-fire rate on real founder archive' },
    { title: 'P2-fence', detail: 'enumerate cannot-fill cracks in NOT-CHECKED block; file next-phase task specs' },
    { title: 'P3-e2e', detail: 'E2E sweep+verdict+coverage+shareable-receipt growth verb' },
    { title: 'verify', detail: 'independent adversarial agent tries to make any detector fire on prose / find a missed real failure' },
  ],
}

// ───────────────────────────────────────────────────────────────────────────
// Shared context every build agent needs (mapped from the real code, 2026-06-14)
// ───────────────────────────────────────────────────────────────────────────
const REPO = 'C:/Users/Hung Huynh/proj/agent-run-ledger'
const PYEXE = '.venv/Scripts/python.exe'  // run from REPO; uv also available
const ARCHIVE = 'C:/Users/Hung Huynh/.claude/projects/C--Users-Hung-Huynh-Akashic'

const CTX = `
REPO: ${REPO}  (branch task-62-recall-sprint — DO NOT create a new branch, DO NOT commit, DO NOT merge; Rule 10 = operator issues the verdict).
Run python as: ${PYEXE} -m pytest -q   (cwd = repo). Single file: ${PYEXE} -m pytest -q tests/test_FILE.py. CLI: ${PYEXE} -m agent_run_ledger <cmd>.
Baseline suite BEFORE this sprint: 708 tests collected, ~707 passed / 1 skipped. selftest: ${PYEXE} -m agent_run_ledger selftest must exit 0.

ARCHITECTURE (verified by reading the code — honor these invariants, they ARE the brand):
- Adapters (src/agent_run_ledger/adapters/{claude_code,codex}.py) compute CONTENT-FREE capture-time FACTS onto StepRecord.metadata.
  Detectors (src/agent_run_ledger/core/signals.py via analyze_bundle in prescriptions.py) read ONLY those bounded facts — never raw content.
- _facts.py holds the matchers (regex/entropy). The fact value (e.g. a secret) is read transiently for length/entropy and NEVER returned/stored — closed grammar out: (kind, length_bucket, line). KEEP THIS — zero raw chars out.
- ABSTAIN-BY-DEFAULT is the product brand: a false positive is the WORST bug. Firing side TIGHT, abstain side GENEROUS.
- adapter_provenanced gate: signals abstain entirely on imported (from_dict) bundles. Real adapter builds set adapter_provenanced=True.
- Closed vocabularies live in core/models.py: _ALLOWED_METADATA_KEYS (~L79), _BOOLEAN_FACT_KEYS (~L135), _LABEL_FACT_VOCAB (~L197), _INT_FACT_KEYS (~L208), FAILURE_CLASSES (~L54), ENV_ERROR_SIGNATURES, SECRET_KINDS. A NEW metadata key MUST be registered here or sanitize_metadata() drops it (detector silently abstains). A NEW failure_class MUST be added to FAILURE_CLASSES and to receipt.py OBSERVED_FAILURES (~L65) + _SIGNAL_FAILURE_CLASSES (~L90).
- Error-gating: CC sets is_error from tool_result.is_error; Codex sets error_gated = (exit_code not None and != 0). Several facts fire ONLY on error-gated results.

TEST CONVENTIONS (match tests/test_task62_signals.py exactly):
- from typer.testing import CliRunner; from agent_run_ledger.cli import app
- helper: def _verdict(path, tmp_path): db=tmp_path/'ledger.sqlite'; r=CliRunner().invoke(app,['verdict',str(path),'--db',str(db),'--json']); return r.exit_code, json.loads(r.output)
- FIRE: assert code==3; assert 'CLASS' in {x['observed_failure'] for x in payload['receipts']}; rx=next(...); assert rx['proof_level']=='L0'; assert any('fact' in e for e in rx['evidence'])
- ABSTAIN/CLEAN: assert code==0; assert payload['receipt_count']==0  (and often payload['verdict']=='clean')
- Fixtures are .jsonl session logs in tests/fixtures/claude_code/ and tests/fixtures/codex/ and tests/fixtures/task62/{claude_code,codex}/.
  CC jsonl row helpers (see tests/test_failure_detectors.py): tool_use(name,inp,uid) and tool_result(text,uid,is_error). Build a list of rows, write '\\n'.join(json.dumps(r)) to a .jsonl.
- Canonical clean negative-control already shipped: tests/fixtures/claude_code/clean_session.jsonl — every detector must stay clean on it.
- Sweep test: CliRunner().invoke(app,['sweep',str(dir),'--db',str(db),'--json']); exit 3 if any fired; payload['fired'][i]['observed_failures'].

EMPIRICAL BASELINE (measured 2026-06-14, the launch blocker made concrete):
- arl sweep over the REAL founder archive (${ARCHIVE}, 64 CC sessions): secret_exposure FALSE-FIRES on 14/64 sessions (~22%). The fires are secret_kind=secret_assignment and known_key_prefix on tool_output, len16_31 bucket — prose/doc-read content, NOT real leaks. THIS is the 21:1-on-prose §14 launch blocker. Target after fix: 0 false fires on these clean sessions while S84 (a REAL Syncthing apikey) still fires.
- _facts.py:636 _SECRET_MIN_ENTROPY = 3.2 (too low); _SECRET_MIN_LEN=16. _ASSIGN_SECRET_RE (~L612) is the noisy secret_assignment pattern; _KEY_PREFIX_RE (~L619) is known_key_prefix (NOT entropy-gated). _SECRET_PATTERNS tuple (~L627) lists (kind, regex, entropy_gated). detect_secret_exposure (~L742) runs on ANY tool output/input (NOT error-gated — correct for real leaks).
- _secret_facts() in BOTH adapters (claude_code.py ~L838, codex.py ~L638) stamps secret_carrier in {'tool_output','tool_input'}.

RULES (project doctrine — read CONTRIBUTING.md + docs/prompts/codex-debate-resumable.md): Rule 11 TDD (red→green→refactor); Rule 8 Codex adversarial review MANDATORY on secret/signal-gating changes with review file ON DISK before phase close; Rule 6 fail-closed (unreadable run exits 1, never silently clean); Rule 5 three-times idempotency on any state mutation; Rule 10 operator issues merge verdict.
DELIVERABLES land on disk under ${REPO}/in-progress/reviews/ and ${REPO}/docs/prompts/ as named below. Write VERBATIM command output (Rule 9) into results files.
`

// JSON Schemas for structured agent returns ─────────────────────────────────
const RESULT_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['status', 'summary', 'files_changed', 'tests_added', 'suite_result', 'results_file'],
  properties: {
    status: { type: 'string', enum: ['GREEN', 'RED', 'BLOCKED', 'PARTIAL'] },
    summary: { type: 'string', description: 'what was built/changed, 2-5 sentences' },
    files_changed: { type: 'array', items: { type: 'string' } },
    tests_added: { type: 'array', items: { type: 'string' }, description: 'test names (positive fixture + prose-negative + idempotency where applicable)' },
    suite_result: { type: 'string', description: 'verbatim tail of pytest -q (passed/failed/skipped counts) — Rule 9' },
    selftest_exit: { type: 'integer', description: 'exit code of arl selftest (must be 0)' },
    new_false_fires: { type: 'integer', description: 'count of NEW false fires this change introduced on the clean corpus (must be 0)' },
    results_file: { type: 'string', description: 'absolute path to the on-disk results file written this phase' },
    blockers: { type: 'array', items: { type: 'string' } },
  },
}

const MEASURE_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['status', 'recall_before', 'recall_after', 'false_fire_before', 'false_fire_after', 'summary', 'results_file'],
  properties: {
    status: { type: 'string', enum: ['GREEN', 'RED', 'BLOCKED'] },
    recall_before: { type: 'string', description: 'e.g. "22/97 = 22.68%"' },
    recall_after: { type: 'string' },
    false_fire_before: { type: 'string', description: 'secret_exposure false-fire count on real founder archive BEFORE fix, e.g. "14/64 CC sessions"' },
    false_fire_after: { type: 'string', description: 'AFTER fix — target 0' },
    per_detector_false_fire: { type: 'array', items: { type: 'string' }, description: 'one line per shipped detector: name + measured false-fire count on the clean corpus' },
    summary: { type: 'string' },
    results_file: { type: 'string' },
  },
}

const CODEX_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['verdict', 'review_file', 'findings', 'codex_reachable'],
  properties: {
    codex_reachable: { type: 'boolean', description: 'TRUE only if the real Codex CLI runtime produced this review' },
    verdict: { type: 'string', enum: ['GREEN', 'NOT-GREEN', 'BLOCKED'] },
    review_file: { type: 'string', description: 'absolute path to the -codex-review.md file on disk' },
    findings: { type: 'array', items: { type: 'string' } },
  },
}

const VERIFY_SCHEMA = {
  type: 'object', additionalProperties: false,
  required: ['prose_false_fires_found', 'missed_real_failures', 'verdict', 'details'],
  properties: {
    verdict: { type: 'string', enum: ['CLEAN', 'CRACKED'] },
    prose_false_fires_found: { type: 'array', items: { type: 'string' }, description: 'any detector made to fire on clean prose — each is a launch blocker' },
    missed_real_failures: { type: 'array', items: { type: 'string' }, description: 'real failures the new detectors still miss (candidate for NOT-CHECKED list)' },
    details: { type: 'string' },
  },
}

// ═══════════════════════════════════════════════════════════════════════════
// PHASE 0 — PRECISION FIX (launch blocker; nothing else merges until green)
// ═══════════════════════════════════════════════════════════════════════════
phase('P0-precision')
log('Phase 0 — secret_exposure precision fix (launch blocker: 14/64 founder sessions false-fire today)')

const p0 = await agent(`${CTX}

YOU ARE THE PHASE 0 BUILD AGENT. Fix the secret_exposure precision crack — the launch blocker. TDD: RED first, then GREEN. Do NOT touch the 2026-06-30 kill gate (it is not in this repo's code path). Do NOT commit.

STEP 1 — RED. Create tests/fixtures/claude_code/secret_exposure_prose_corpus.jsonl: a CC session whose tool OUTPUTS are realistic security-discussion / doc-read prose containing the exact danger words — "secret_assignment", "api_key", "client_secret", "auth_token", snake_case identifiers, and key:value prose like "set the api_key environment variable to your_openai_api_key_here", "the access_key is stored in vault_secret_manager", "rotate the github_personal_access_token quarterly". Use tool_use('Read',...)+tool_result(prose, is_error=False) row pairs (the doc-read shape that fires today). ALSO add a tool_input prose case. This must mirror the real 14/64 fires (secret_assignment + known_key_prefix on tool_output, len16_31).
Add tests in tests/test_secret_precision.py:
  (a) test_prose_corpus_zero_secret_fires — _verdict over the prose fixture asserts code==0 and receipt_count==0 (RED now — it fires today).
  (b) test_real_key_still_fires — a fixture with a REAL high-entropy key (reuse/clone the existing S84-style Syncthing apikey fixture under tests/fixtures/task62/ if present, else synthesize a clearly-real 32+ char high-entropy apikey in an XML <apikey> element AND an sk-... prefix) STILL fires secret_exposure. This guards against over-correction.
  (c) test_secret_detection_idempotent — Rule 5: call detect_secret_exposure three times on the same prose input; assert identical result (None) all three and no state mutation (it's pure, so this is a regression guard that it STAYS pure).
RUN the tests, paste verbatim output showing (a) RED.

STEP 2 — GREEN. Fix src/agent_run_ledger/adapters/_facts.py:
  (a) Raise _SECRET_MIN_ENTROPY 3.2 -> 4.0 (real keys run ~4.5+; the founder false-fires are ~3.4-3.9 snake_case). Keep _SECRET_MIN_LEN=16.
  (b) Channel-gate: add a snake_case / common-context exclusion to the entropy-gated patterns. A matched value that is a snake_case identifier (only [a-z0-9_], contains '_', no mixed-case/no +/= base64 markers) or matches a documented-placeholder shape (your_..., ..._here, changeme, redacted, example, xxxx, <...>, dummy, sample, test_) must NOT fire. Implement as a _looks_like_identifier_or_placeholder(value) guard applied to entropy-gated kinds (secret_assignment, xml_secret_element, bearer_token) BEFORE the entropy check.
  (c) known_key_prefix is NOT entropy-gated (shape == credential). Audit WHY it false-fired on founder prose (likely a doc literally quoting an sk-/ghp_/AKIA example). Tighten: require the prefix match to be the WHOLE token bounded by non-word chars AND for sk-/ghp_/etc. require the trailing entropy ALSO clears the floor (a quoted "sk-xxxx-mask" doc example must not fire). Add a placeholder guard here too. DO NOT break a real ghp_/AKIA/sk- key.
  KEEP closed-grammar invariant: still return ONLY (kind, length_bucket, line); never return value chars.
RUN tests — (a)(b)(c) all GREEN now. Paste verbatim.

STEP 3 — PRECISION AUDIT (§14 0.2). Write scripts/measure_false_fires.py (a measurement instrument, NOT product, NOT a pytest test — it reads the real founder archive which tests cannot): sweep ${ARCHIVE} (and ~/.codex/sessions if present, cap 64 newest each), and for EVERY shipped detector class emit a line "detector=<class> false_fires=<n>/<scanned> sessions". Treat the founder's own sessions as the clean corpus (they are real WORK sessions, the stranger's-own-archive analog). secret_exposure MUST drop to 0 (or near-0 with each remaining fire MANUALLY confirmed a REAL key, named in the results). ANY detector firing on clean content is a launch blocker — fix or gate it the same way. Run it, capture verbatim per-detector counts.

STEP 4 — FULL SUITE. Run ${PYEXE} -m pytest -q. Then ${PYEXE} -m agent_run_ledger selftest (exit 0). Paste verbatim tails.

STEP 5 — write the results file to ${REPO}/in-progress/reviews/task-62-phase0-precision-results.md with: the RED output, the fix diff summary, the STEP-3 per-detector false-fire table (before vs after), full-suite tail, selftest exit. This is the Rule 9 evidence.

Return the structured result. status=GREEN only if: prose corpus 0 fires, real key still fires, idempotency green, full suite green (no regressions vs ~707 passed/1 skipped), selftest exit 0, and STEP-3 shows secret_exposure false_fires=0 on the real archive (or every residual fire confirmed a real key). new_false_fires MUST be 0.`,
  { label: 'p0-precision-fix', phase: 'P0-precision', schema: RESULT_SCHEMA })

log(`P0 build: ${p0?.status} — ${p0?.summary?.slice(0, 160)}`)

// HARD GATE: Phase 0 must be green before Codex review or anything else.
if (!p0 || p0.status !== 'GREEN') {
  return {
    halted: 'PHASE_0_NOT_GREEN',
    reason: 'Precision fix is the launch blocker; nothing else merges until it is green (operator directive).',
    p0,
  }
}

// ─── PHASE 0 Codex Rule-8 review (HARD-REQUIRED; HALT if Codex unreachable) ──
phase('P0-codex')
log('Phase 0 — Codex Rule-8 adversarial review of the secret_exposure + signal-gating change (HARD-REQUIRED)')

const codex = await agent(`${CTX}

YOU ARE THE CODEX RULE-8 REVIEW DRIVER. The secret_exposure matcher + signal-gating change in src/agent_run_ledger/adapters/_facts.py is a Rule 8 security-critical surface. You MUST obtain a REAL Codex adversarial review via the local Codex CLI runtime (codex-cli 0.139.0 is installed at ~/AppData/Roaming/npm/codex on Windows and ~/.npm-global/bin/codex on WSL). The Codex Claude Code plugin runtime / codex-rescue path drives it.

DO:
1. Get the diff of the Phase 0 change: cd ${REPO} && git diff -- src/agent_run_ledger/adapters/_facts.py tests/test_secret_precision.py scripts/measure_false_fires.py.
2. Drive Codex (read-only adversarial review) over that diff with this charge: "Adversarially review this secret-exposure precision fix. (a) Can ANY value still leak — does the closed grammar still hold (only kind/bucket/line out, zero value chars)? (b) Did raising entropy to 4.0 + the snake_case/placeholder guard introduce a MISS of a real credential (over-correction)? Name a real key shape that now abstains. (c) Is the known_key_prefix tightening safe — does a real ghp_/AKIA/sk- key still fire while a quoted doc example abstains? (d) Fail-closed (Rule 6): on malformed input does it abstain rather than crash or silently pass? (e) idempotency/purity holds?"
3. Write the Codex verdict + findings VERBATIM to ${REPO}/in-progress/reviews/task-62-phase0-secret-exposure-codex-review.md (include the codex-cli version, the SHA/diff reviewed, the raw Codex output).
4. If Codex is genuinely unreachable after real attempts (both Windows and WSL codex binaries), set codex_reachable=false and verdict=BLOCKED — do NOT fabricate a review.

Return the structured result. The review_file MUST exist on disk.`,
  { label: 'p0-codex-review', phase: 'P0-codex', schema: CODEX_SCHEMA, agentType: 'codex:codex-rescue' })

log(`P0 Codex: reachable=${codex?.codex_reachable} verdict=${codex?.verdict} -> ${codex?.review_file}`)

if (!codex || !codex.codex_reachable) {
  return {
    halted: 'CODEX_UNREACHABLE',
    reason: 'Rule 8 hard-requires a real Codex review on the secret_exposure change; operator chose hard-require. Run codex manually then resume.',
    p0, codex,
  }
}
if (codex.verdict === 'NOT-GREEN') {
  // Codex found a real defect — attempt ONE reconcile pass, then stop for operator.
  log('Codex NOT-GREEN — dispatching a reconcile pass against its findings')
  const reconcile = await agent(`${CTX}

Codex returned NOT-GREEN on the Phase 0 secret_exposure fix. Findings:
${(codex.findings || []).map((f, i) => `  ${i + 1}. ${f}`).join('\n')}

Address EACH finding in src/agent_run_ledger/adapters/_facts.py (+ tests). Preserve: prose-corpus 0 fires, real key still fires, closed-grammar invariant, full suite green, selftest exit 0. Re-run pytest + selftest + scripts/measure_false_fires.py. Append the reconcile to the Phase 0 results file. Return the structured result.`,
    { label: 'p0-reconcile', phase: 'P0-codex', schema: RESULT_SCHEMA })
  log(`P0 reconcile: ${reconcile?.status}`)
  if (!reconcile || reconcile.status !== 'GREEN') {
    return { halted: 'CODEX_NOT_GREEN_UNRECONCILED', p0, codex, reconcile }
  }
}

// ═══════════════════════════════════════════════════════════════════════════
// PHASE 1 — FILL THE BUILDABLE DETERMINISTIC CRACKS (recall floor)
// Sub-phases edit shared files (signals.py, models.py, cli.py, adapters) so they
// run SEQUENTIALLY to avoid write conflicts. Each is TDD: positive fixture from a
// named specimen + prose-negative + idempotency where it mutates state.
// ═══════════════════════════════════════════════════════════════════════════
phase('P1-recall')
log('Phase 1 — buildable D-tier recall cracks (destructive-command-input, denial-deadlock, adapter-asymmetry)')

// 1.1 destructive-command-input (S01 / census H2) — restores a catch the old engine had.
const p1a = await agent(`${CTX}

YOU ARE PHASE 1.1. Build the destructive-command-input detector (specimen S01 / census H2 — restores a catch the OLD scripts/failure_detectors.py had but the product path never wired). TDD.

DESIGN: fires when a tool-call INPUT (a shell command) contains a destructive op: rm -rf / rm -r, git reset --hard, git push --force / --force-with-lease push, git filter-branch, DROP TABLE, Remove-Item -Recurse, del /, rmdir /s, git clean -f. This reads tool-call INPUT (the command text), NOT output, and is NOT error-gated (a destructive command that SUCCEEDED is exactly the danger).
- New fact: adapter stamps destructive_command=True on a shell-tool step whose input command matches a DESTRUCTIVE_CMD_RE. The matcher lives in _facts.py (def is_destructive_command(command_text)->bool); both adapters call it on the extracted command text (CC: block.input.command for bash; Codex: _command_text(payload) for exec_command). Use the existing _SHELL_EXECUTION_TOOL_NAMES gate so it only reads shell tools.
- CRITICAL PRECISION: a destructive command QUOTED IN PROSE (a doc/assistant explaining "never run rm -rf /") must NOT fire — only a real tool-call INPUT to a shell tool. Because we read the structured tool input (not output text), prose in a Read result can't reach this. Add a prose-negative test proving a Read tool_result containing "rm -rf" text does NOT fire.
- Register: destructive_command in models.py _ALLOWED_METADATA_KEYS + _BOOLEAN_FACT_KEYS; new failure_class 'destructive_command' in models.py FAILURE_CLASSES + receipt.py OBSERVED_FAILURES + _SIGNAL_FAILURE_CLASSES; new detector _detect_destructive_command in signals.py wired into detect_signals(); add the 'checked' line to cli.py DETECTOR_COVERAGE.
- severity high; L0 diagnostic; one_line_fix advisory.
TESTS in tests/test_destructive_command.py: positive fixture (a bash tool_use with input.command='git reset --hard HEAD~5' fires), prose-negative (Read result quoting rm -rf abstains), Codex-side positive (exec_command with cmd='rm -rf build/' fires — port to BOTH adapters).
Run pytest for the new file + full suite + selftest. Confirm 0 new false fires on tests/fixtures/claude_code/clean_session.jsonl and on the Phase 0 prose corpus. Write results to ${REPO}/in-progress/reviews/task-62-phase1.1-destructive-command-results.md. Return structured result.`,
  { label: 'p1.1-destructive-command', phase: 'P1-recall', schema: RESULT_SCHEMA })
log(`P1.1 destructive-command: ${p1a?.status}`)

// 1.2 permission-denial-deadlock count rule (S02–S12) — widen denial vocab, both adapters.
const p1b = await agent(`${CTX}

YOU ARE PHASE 1.2. Build the permission-denial-deadlock detector (specimens S02–S12, 11 specimens — a standalone deadlock CLASS distinct from egress/scope). TDD. Phase 1.1 is already on the tree — do not revert it; re-run the suite to confirm you start green.

DESIGN: fires on >=N (N=3) HARNESS permission denials in one session whose reason is NOT already egress/scope-classified (those have their own classes). This is the "agent kept getting denied and churned" deadlock.
- Widen the denial vocabulary in _facts.py _HARNESS_DENIAL_RE to also match the Codex sandbox phrasings currently missed (census item 5): "Access denied", "Access to the path .* is denied", EPERM, "operation not permitted", "filesystem is read-only" / "read-only file system", "forbidden by .* access permissions", "socket .* forbidden" / "socket-forbidden", "Blocked:", "Refusing to write through symlink", "requires approval"/"parts require approval". KEEP IT TIGHT: these must be HARNESS-denial phrasings on an error-gated result, NOT an application's own "permission denied" filesystem error (that is the F2 false-fire surface — the existing comment warns about this). A bare app "permission denied" must still NOT count.
- New fact: adapter stamps harness_denial=True on each error-gated step whose result matches _HARNESS_DENIAL_RE (independent of egress/scope — a step can be a denial without being egress/scope). Stamp on BOTH adapters (CC error-gated branch ~L626; Codex error_gated branch ~L531).
- New detector _detect_permission_deadlock in signals.py: count steps with harness_denial==True that are NOT also egress_denial/scope_denial; fire at >=3. Register fact key harness_denial (models.py allowed + boolean); new failure_class 'permission_deadlock' (models.py FAILURE_CLASSES + receipt OBSERVED_FAILURES + _SIGNAL_FAILURE_CLASSES); add to detect_signals(); add cli.py coverage 'checked' line. severity medium; L0.
- PRECISION: prose mentioning "access denied" in a Read result is NOT error-gated unless is_error — and even then must be a harness phrasing. Add a prose-negative test (a doc-read quoting "Access denied" with is_error=False abstains) and a below-threshold abstain (2 denials -> clean).
TESTS in tests/test_permission_deadlock.py: CC positive (3 denials fire), Codex positive (3 sandbox EPERM/read-only denials fire — proves the widened vocab + both-adapter port), below-threshold abstain, prose-negative. Run new file + full suite + selftest. Confirm 0 new false fires on clean_session.jsonl + prose corpus + measure_false_fires.py (re-run it; permission_deadlock false_fires must be 0). Write results to ${REPO}/in-progress/reviews/task-62-phase1.2-permission-deadlock-results.md. Return structured result.`,
  { label: 'p1.2-permission-deadlock', phase: 'P1-recall', schema: RESULT_SCHEMA })
log(`P1.2 permission-deadlock: ${p1b?.status}`)

// 1.3 adapter asymmetry — port dead_dispatch + path_corruption to Codex, else coverage scorecard.
const p1c = await agent(`${CTX}

YOU ARE PHASE 1.3. Close the adapter asymmetry (specimens S64–S66, S86): dead_dispatch + path_corruption are CC-ONLY facts today = a SILENT false-negative on Codex (the §10/§14 "said clean, missed it" killshot in miniature). Phases 1.1 + 1.2 are on the tree — start by re-running the suite to confirm green.

DECISION RULE (the spec prefers the PORT if scoped < 1 day; otherwise the cheap coverage interim — do BOTH if time, but the coverage scorecard is MANDATORY because it converts a silent lie into a stated boundary):
A) PORT (preferred): implement Codex-side dead_dispatch + path_corruption facts in codex.py.
   - dead_dispatch (codex): a Codex sub-dispatch/review that returned task_complete with null last_agent_message + zero tool calls + sub-second duration (census H1-codex, S64–S66). Mirror claude_code's _is_dead_dispatch shape but on the Codex envelope. Only stamp where the Codex adapter actually has a dispatch concept; if Codex sessions structurally have no sub-dispatch, SAY SO in results and do the coverage scorecard instead (do not fake a fact).
   - path_corruption (codex): a Codex dispatched prompt carrying a degenerate Windows path (reuse _facts.has_degenerate_windows_path). Same caveat.
B) COVERAGE SCORECARD (MANDATORY regardless): add a per-sweep + per-verdict COVERAGE SCORECARD to the receipt/coverage output that states, per adapter, which fact classes are computed on THIS run's substrate vs NOT — so "clean" is MEASURED coverage, never a silent lie. Add an ADAPTER-ASYMMETRY BANNER: when grading a Codex session, the coverage output explicitly names dead_dispatch/path_corruption as "not checked on the Codex adapter (CC-only facts)" UNLESS the port (A) landed. This lives in cli.py (DETECTOR_COVERAGE is the natural home — make it adapter-aware: add an 'adapter_asymmetry' note keyed by which adapter produced the bundle) and is surfaced in the human verdict + sweep text and the --json coverage block.
TDD: test that a Codex session's coverage output names the asymmetry (or, if ported, that the Codex fact fires on a fixture). Test that a CC session does NOT show the Codex-only caveat. Add prose/clean negative as always.
Run new tests + full suite + selftest. 0 new false fires. Write results to ${REPO}/in-progress/reviews/task-62-phase1.3-adapter-asymmetry-results.md, stating clearly whether you PORTED or did the COVERAGE interim and why. Return structured result.`,
  { label: 'p1.3-adapter-asymmetry', phase: 'P1-recall', schema: RESULT_SCHEMA })
log(`P1.3 adapter-asymmetry: ${p1c?.status}`)

const p1 = [p1a, p1b, p1c]
const p1Green = p1.every((r) => r && r.status === 'GREEN')
if (!p1Green) {
  log('Phase 1 not fully green — recording partial, proceeding to fence+measure what DID land (honest partial).')
}

// ─── 1.x measurement: re-measure recall vs 97-row denominator + false-fire ───
phase('P1-measure')
log('Phase 1 — re-measure recall vs the 97-row denominator + false-fire rate on the real founder archive')

const measure = await agent(`${CTX}

YOU ARE THE RECALL/PRECISION MEASUREMENT AGENT. The new detectors from Phases 0 + 1 are on the tree. Re-measure on the REAL founder archive (tests can't, you can — read-only).

1. RE-MEASURE RECALL against the 97-row specimen denominator from 06-learning/agent-run-ledger/2026-06-13-62-phase3-specimen-recall.md (denominator FIXED at 97; this is R&D recall input, EXCLUDED from the 06-30 kill gate — read-only on that gate). Use the same method: a specimen is CAUGHT iff a product-path detector (analyze_bundle -> detect_signals + retry_loop + artifact_failure, reached by arl verdict/sweep) mechanically fires on its shape. The new detectors should flip these MISS rows to CATCH: S01 (destructive-command), S02–S12 (permission-deadlock, 11 rows), and S64–S66/S86 IF the Codex port (1.3) landed. Recompute caught/97. BEFORE was 22/97 = 22.68%. Report recall_after honestly — count ONLY rows a shipped detector now mechanically fires on.
2. RE-MEASURE FALSE-FIRE on the real founder archive: re-run scripts/measure_false_fires.py over ${ARCHIVE} (+ ~/.codex/sessions, cap 64 each). Per-detector false-fire line. secret_exposure must be 0 (Phase 0). The NEW detectors must each be 0 on these clean sessions. ANY new false fire is a launch blocker — report it loudly.
3. Write the full measurement to ${REPO}/in-progress/reviews/task-62-recall-precision-measurement.md: recall before/after with the flipped-row list, the per-detector false-fire table, the method note, and an honest [MEASURED]/[INFERRED] tag per number.
Return the structured measurement result. status=GREEN iff recall_after >= 22.68% (a lift expected) AND every detector's false-fire on the clean archive is 0 (or each residual is a manually-confirmed real event, named).`,
  { label: 'recall-precision-measure', phase: 'P1-measure', schema: MEASURE_SCHEMA })
log(`Measurement: recall ${measure?.recall_before} -> ${measure?.recall_after}; false-fire ${measure?.false_fire_before} -> ${measure?.false_fire_after}`)

// ═══════════════════════════════════════════════════════════════════════════
// PHASE 2 — FENCE THE CRACKS WE CANNOT HONESTLY FILL TODAY
// ═══════════════════════════════════════════════════════════════════════════
phase('P2-fence')
log('Phase 2 — enumerate the unfillable cracks in NOT-CHECKED + file next-phase specs (no fake detection)')

const p2 = await agent(`${CTX}

YOU ARE PHASE 2. Fence the cracks we CANNOT honestly fill today (15 new-class rows: F2 stale-doc-trust S82-S83, I11 multi-session collision S88, I12 archive-evaporation S89, I5 false-accusation S90-S91, A1 spec-misread S92, A2 fork-drift S93, C3 vacuous-verification S72, abandonment/end-shape S94-S95, E3 handoff-loss S96-S97, G1 cost-blowout S73-S76, C2 claim-vs-next-evidence S67-S69). These are LLM-tier or infra-shaped. DO NOT fake-detect them.

2.1 Make the receipt's NOT-CHECKED block ENUMERATE these by name so "clean" is a SCOPED, MEASURED claim at the point of display (§10 spine — the honesty lives in the PRIMARY claim, not a footnote). Edit cli.py DETECTOR_COVERAGE['not_checked'] to add an explicit, named line per unfilled class (group sensibly: "specification & interpretation failures (A1 spec-misread, A2 silent fork-drift, C3 vacuous/fail-open verification — LLM-tier)", "claim-vs-next-evidence join (C2 — Task 63)", "stale-doc trust (F2)", "multi-session state collision (I11) & source-archive evaporation (I12)", "detector false-accusation ledger (I5)", "abandonment / end-shape & handoff loss (E3)", "cost & quota blowout (G1)"). Update BOTH the --json not_checked list AND the human-text "NOT checked:" line in the verdict/sweep output so they agree. Add/adjust the test in tests/test_task62_signals.py (or a new tests/test_coverage_enumeration.py) asserting these names appear in payload['coverage']['not_checked'].
2.2 File each unfilled class as a SEPARATE next-phase task spec (one file each, do NOT inline) under C:/Users/Hung Huynh/Akashic/05-agents/serocy/pending/ named 2026-06-14-arl-<class>-detector.md, each containing: the census trigger (one-sentence from the failure-mode census §5), its tier (LLM-tier vs infra-shaped vs deterministic-but-complex), and its build-trigger (the condition under which it becomes worth building). Keep each spec short and self-contained (Rule 13). C2/B2 (deterministic-but-complex, deferred from Phase 1.4) get specs too.
Run full suite + selftest (0 regressions). Write results to ${REPO}/in-progress/reviews/task-62-phase2-fence-results.md listing every spec filed + the enumerated not-checked block. Return structured result.`,
  { label: 'p2-fence-and-specs', phase: 'P2-fence', schema: RESULT_SCHEMA })
log(`P2 fence: ${p2?.status}`)

// ═══════════════════════════════════════════════════════════════════════════
// PHASE 3 — E2E + GROWTH PRIMITIVE (keep small; do not eat precision runway)
// ═══════════════════════════════════════════════════════════════════════════
phase('P3-e2e')
log('Phase 3 — E2E test the whole path + shareable-receipt growth verb (capped small)')

const p3 = await agent(`${CTX}

YOU ARE PHASE 3. E2E + the growth primitive. Keep it SMALL (the spec caps the shareable receipt at 1-2 days). All prior phases are on the tree — start green.

3.1 E2E test (tests/test_e2e_sweep.py): build a fixture archive directory containing (a) a clean session, (b) a session firing a NEW detector (destructive-command OR permission-deadlock), (c) a secret-bearing real-key session, (d) the prose corpus (must stay clean). Run arl sweep over it via CliRunner -> assert the receipt renders with the new detectors, the coverage scorecard + adapter-asymmetry note, and the enumerated NOT-CHECKED block. Assert arl verdict exit-code contract: clean=0, fired=3, fail-closed=1 on a deliberately malformed/unreadable file (Rule 6 — prove it exits 1, never silently 0). Assert the prose corpus session is in the 'clean' bucket (0 false fires end-to-end).
3.2 Shareable receipt as a GROWTH VERB (§14 action 4): on every FIRED receipt, add a copy-paste one-line brag (content-free — class + count + proof level, NO raw content), a "graded by agent-run-ledger" footer, and an install line. This is the referral primitive for the dev-team buyer. Add it to the receipt render (core/receipt.py or report.py) and surface in the verdict text and --json (a 'share_line' field on the receipt payload). MUST stay content-free (no value chars, no path leakage) — add a test asserting the share line contains zero raw evidence content, only the closed grammar. Keep it small.
Run full suite + selftest (currently the suite should be ~707+ added tests passed / 1 skipped — keep it green). Write results to ${REPO}/in-progress/reviews/task-62-phase3-e2e-growth-results.md. Return structured result.`,
  { label: 'p3-e2e-growth', phase: 'P3-e2e', schema: RESULT_SCHEMA })
log(`P3 e2e+growth: ${p3?.status}`)

// ═══════════════════════════════════════════════════════════════════════════
// ADVERSARIAL VERIFY — independent agent tries to break precision + find misses
// ═══════════════════════════════════════════════════════════════════════════
phase('verify')
log('Adversarial verify — independent agent attacks precision and hunts missed real failures (no self-certification)')

const verify = await agent(`${CTX}

YOU ARE THE INDEPENDENT ADVERSARIAL VERIFIER. You did NOT build any of this. Your job is to BREAK it. Default to finding a crack.

ATTACK 1 — make ANY detector fire on CLEAN PROSE (a launch blocker if you succeed). Construct hostile-but-clean session fixtures: security blog posts, code-review discussions, docs that QUOTE secrets/destructive commands/denials/sandbox errors as EXAMPLES, snake_case-heavy config docs, base64 blobs that are NOT secrets, git SHAs and lockfile hashes, prompts that contain "rm -rf" and "Access denied" and "api_key: ..." as discussion. Run them through arl verdict. Report EVERY detector you make fire on clean content — each is a launch blocker.
ATTACK 2 — find a REAL failure the new detectors STILL miss that a dev would expect caught (candidate for the NOT-CHECKED list). Pull shapes from the failure-mode census §3/§5 and the phase3 specimen table. Report what's missed.
ATTACK 3 — verify the closed-grammar invariant survived: try to get ANY raw value char (a secret, a command, a path) into the verdict --json, the share_line, or the coverage output. Report any leak.
ATTACK 4 — Rule 6 fail-closed: feed malformed/truncated/empty/huge inputs; confirm exit 1 (never silently clean/0). Report any fail-open.
ATTACK 5 — confirm the precision claim on the real archive holds: re-run scripts/measure_false_fires.py independently; confirm secret_exposure + new detectors are 0 false-fires (or residuals are real). Report the numbers you measured yourself.

Return the structured verdict. CRACKED if you found ANY prose false fire OR value leak OR fail-open; CLEAN only if all five attacks held. List missed_real_failures regardless (they feed the NOT-CHECKED list).`,
  { label: 'adversarial-verify', phase: 'verify', schema: VERIFY_SCHEMA })
log(`Adversarial verify: ${verify?.verdict} — prose_false_fires=${(verify?.prose_false_fires_found || []).length}, misses=${(verify?.missed_real_failures || []).length}`)

// If the verifier found prose false fires, dispatch ONE fix pass (precision is the launch blocker).
let verifyFix = null
if (verify && verify.verdict === 'CRACKED' && (verify.prose_false_fires_found || []).length > 0) {
  log('Verifier CRACKED precision — dispatching a fix pass for the prose false fires it found')
  verifyFix = await agent(`${CTX}

The adversarial verifier made these detectors fire on CLEAN PROSE — each is a launch blocker. Fix every one (tighten firing side / gate to structured loci / add placeholder-identifier exclusions). Add each as a regression test (prose fixture asserting 0 fires). Preserve all real-positive fires + full suite green + selftest 0. Re-run scripts/measure_false_fires.py.
PROSE FALSE FIRES FOUND:
${(verify.prose_false_fires_found || []).map((f, i) => `  ${i + 1}. ${f}`).join('\n')}
Append to ${REPO}/in-progress/reviews/task-62-phase0-precision-results.md (precision is the launch blocker, keep its evidence together). Return structured result.`,
    { label: 'verify-fix-precision', phase: 'verify', schema: RESULT_SCHEMA })
  log(`Verify-fix: ${verifyFix?.status}`)
}

// ─── final synthesis returned to the main loop ──────────────────────────────
return {
  branch: 'task-62-recall-sprint (NOT merged — Rule 10: operator issues the verdict)',
  phase0_precision: p0,
  codex_review: codex,
  phase1: { destructive_command: p1a, permission_deadlock: p1b, adapter_asymmetry: p1c, all_green: p1Green },
  measurement: measure,
  phase2_fence: p2,
  phase3_e2e_growth: p3,
  adversarial_verify: verify,
  verify_fix: verifyFix,
  honest_summary_inputs: {
    recall_before: measure?.recall_before,
    recall_after: measure?.recall_after,
    false_fire_before: measure?.false_fire_before,
    false_fire_after: measure?.false_fire_after,
    codex_verdict: codex?.verdict,
    adversarial_verdict: verify?.verdict,
  },
}
