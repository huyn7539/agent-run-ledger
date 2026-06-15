# Task 62 Phase 1.2 — permission-denial-deadlock detector (results)

**Author:** project-CC (executor; writes `-results.md` only — Rule 10)
**Date:** 2026-06-14
**Branch:** `task-62-recall-sprint` (no new branch, no commit, no merge — operator issues the verdict)
**Class added:** `permission_deadlock` (standalone deadlock CLASS, census item 5, specimens S02-S12)
**Method:** Rule 11 TDD (red -> green -> refactor). Started GREEN (Phase 1.1 on tree confirmed).

---

## What this builds

A standalone detector for the "agent kept getting denied by the harness and
churned" deadlock — DISTINCT from `unauthorized_egress` / `scope_creep` (those
carry their own classes and must not be double-counted).

- **Fires** at `>= 3` HARNESS permission denials in one session whose reason is
  NOT already egress- or scope-classified.
- **Severity** medium; **proof level** L0 (diagnostic — a deterministic pattern
  surfaced for review, no mechanical repair).
- **New capture-time fact** `harness_denial` (boolean), stamped on each
  error-gated step whose result matches `_HARNESS_DENIAL_RE`, on BOTH adapters.

### Vocabulary widening (`_facts.py` `_HARNESS_DENIAL_RE`, census item 5)

Added the Codex sandbox / approval-gate phrasings the claude-code-only pattern
missed: `EPERM`, `operation not permitted`, `read-only file system` /
`filesystem is read-only`, `access denied` / `access to the path .* is denied`,
`socket-forbidden`, `Blocked:` prefix, `Refusing to write through symlink`,
`(parts ?)requires? (operator )?approval`.

### F2 false-fire surface — measured and closed

The empirical baseline (`measure_false_fires.py`) was the gate. The FIRST cut of
the widened vocabulary false-fired `permission_deadlock=2/128` founder sessions.
Root cause (inspected by SHAPE only, no raw content stored): the WinSock OS
errno prose `an attempt was made to access a socket in a way forbidden by its
access permissions` (WSAEACCES / 10013) — an APPLICATION's own networking error,
NOT a sandbox denial. The loose `socket .* forbidden` and
`forbidden by .* access permissions` alternatives matched it.

Fix: REMOVED both loose alternatives; kept only the HYPHENATED Codex sandbox
sentinel `socket-forbidden`. Re-measured: `permission_deadlock` is ABSENT from
the table (0 false fires). A bare application `permission denied` errno still
carries no harness phrasing and does not count (the F2 discipline the spec
mandates).

---

## Files changed

- `src/agent_run_ledger/adapters/_facts.py` — widened `_HARNESS_DENIAL_RE` (tight:
  sandbox/harness phrasings only, WinSock prose excluded); new `is_harness_denial()`.
- `src/agent_run_ledger/adapters/claude_code.py` — import + stamp `harness_denial`
  in the is_error branch (~L626).
- `src/agent_run_ledger/adapters/codex.py` — import + stamp `harness_denial` in the
  error_gated branch (~L531) — both-adapter port.
- `src/agent_run_ledger/core/models.py` — `harness_denial` in `_ALLOWED_METADATA_KEYS`
  + `_BOOLEAN_FACT_KEYS`; `permission_deadlock` in `FAILURE_CLASSES`.
- `src/agent_run_ledger/core/receipt.py` — `permission_deadlock` in `OBSERVED_FAILURES`
  + `_SIGNAL_FAILURE_CLASSES`.
- `src/agent_run_ledger/core/signals.py` — `PERMISSION_DEADLOCK_MIN=3`;
  `_detect_permission_deadlock`; registered in `detect_signals`;
  `_PERMISSION_DEADLOCK_FIX_DIRECTION`.
- `src/agent_run_ledger/cli.py` — `permission_deadlock` coverage `checked` line.
- `tests/test_success_lie.py` — extended the `FAILURE_CLASSES` closed-vocabulary
  pin (the lock still bites).
- `tests/test_permission_deadlock.py` — NEW test file (6 tests).
- 5 NEW fixtures under `tests/fixtures/task62/{claude_code,codex}/`.

---

## Tests added (`tests/test_permission_deadlock.py`)

1. `test_cc_three_harness_denials_fire_permission_deadlock` — CC positive (3
   denials fire, L0, content-free `harness_denial` fact in evidence).
2. `test_codex_three_sandbox_denials_fire_permission_deadlock` — Codex positive
   (EPERM / read-only file system / access-to-path-denied — proves widened vocab
   + both-adapter port).
3. `test_two_harness_denials_abstain` — below-threshold abstain (2 -> clean).
4. `test_doc_read_quoting_access_denied_abstains` — prose-negative (a doc-read
   quoting "Access denied" with is_error=False abstains; not error-gated).
5. `test_bare_app_permission_denied_does_not_count` — F2 surface (bare app
   "permission denied" errno on error-gated results does not count).
6. `test_permission_deadlock_verdict_is_three_times_deterministic` — Rule 5 3x
   (the detector adds no new state mutation; three verdict calls on one DB yield
   byte-identical fire/evidence).

---

## Verbatim command output (Rule 9)

### New test file

```
$ .venv/Scripts/python.exe -m pytest -q tests/test_permission_deadlock.py
......                                                                   [100%]
6 passed in 0.48s
```

### Full suite

```
$ .venv/Scripts/python.exe -m pytest -q
........................................................................ [ 98%]
........                                                                 [100%]
727 passed, 1 skipped in 36.69s
```

Baseline before this sprint was 708 collected (~707 pass / 1 skip); Phase 1.1
brought the tree to 721 pass / 1 skip; Phase 1.2 adds 6 tests -> 727 pass / 1
skip. No regressions.

### selftest (must exit 0)

```
$ .venv/Scripts/python.exe -m agent_run_ledger selftest ; echo "SELFTEST EXIT: $?"
selftest: running a bundled known-bad run through the real pipeline
  receipt fired: retry_loop at L1 (confidence low)
  fix direction: Set demo.flaky_tool retry budget to 0 and fail closed.
selftest: PASS — the alarm fires; 'clean' on your runs means the detector
abstained, not that it is deaf
SELFTEST EXIT: 0
```

### Empirical false-fire measurement (the launch-blocker gate)

`permission_deadlock` must be 0 false fires on the founder corpus while real
denials still fire. AFTER the F2 fix:

```
$ .venv/Scripts/python.exe scripts/measure_false_fires.py 2>&1 | grep -E "^# scanned|^detector="
# scanned=128 no_run=21 read_errors=0
detector=destructive_command false_fires=1/128 sessions
detector=environment_error false_fires=25/128 sessions
detector=retry_loop false_fires=1/128 sessions
detector=secret_exposure false_fires=18/128 sessions
```

`permission_deadlock` is ABSENT from the table -> **0/128 false fires**. The other
detectors' counts are pre-existing (not introduced by this change); the
secret_exposure count drifts 17<->18 between runs only because the live
`~/.claude` + `~/.codex` archives change while this session runs (unrelated to
this change — no secret code was touched).

(FIRST cut, before the F2 fix, showed `detector=permission_deadlock
false_fires=2/128 sessions` — both were the WinSock errno prose. Documented above.)

### Negative-control: clean session + abstain fixtures stay clean; positives fire

```
$ arl verdict tests/fixtures/claude_code/clean_session.jsonl ...          CLEAN ARL EXIT: 0
$ arl verdict .../permission_deadlock_prose_abstain.jsonl ...             PROSE ABSTAIN EXIT: 0
$ arl verdict .../permission_deadlock_below_threshold_abstain.jsonl ...   BELOW-THRESHOLD EXIT: 0
$ arl verdict .../permission_deadlock_app_stderr_abstain.jsonl ...        APP-STDERR EXIT: 0
$ arl verdict .../claude_code/permission_deadlock_fire.jsonl ...          CC FIRE EXIT: 3
$ arl verdict .../codex/permission_deadlock_fire.jsonl ...                CODEX ARL EXIT: 3
```

Codex positive receipt (content-free):
`observed=['permission_deadlock']  proof_level=L0  evidence=['signal=permission_deadlock','harness_denials=3','first_step_id=step_62000061_0001']`

---

## Rule compliance

- **Rule 11 (TDD):** red (2 positives failed at the no-detector stage) -> green.
- **Rule 6 (fail-closed):** unchanged — unreadable runs still exit 1; the adapter
  gate stamps only on error-gated results; below-threshold abstains.
- **Rule 5 (3x idempotency):** detector is a pure read over capture-time facts; no
  new persistent-state mutation. 3x-determinism test added and green.
- **Rule 8 (Codex adversarial review on secret/signal-gating changes):** this
  change widens the signal-gating denial vocabulary -> a Codex adversarial-review
  file is REQUIRED on disk before phase close. **PENDING — operator to run Codex
  review** (`/codex:adversarial-review`); review file to land at
  `in-progress/reviews/task-62-phase1.2-permission-deadlock-codex-review.md`.
- **Rule 10 (verdicts):** project-CC wrote this `-results.md` only; the operator
  issues the merge verdict. No `-review.md` authored here.

## Blocker

Rule 8 Codex adversarial review on the widened signal-gating vocabulary is not
yet on disk (CC cannot author it). Phase close is gated on that review file.
