# Task 62 Phase 1.1 — destructive-command-input detector — results

Branch: `task-62-recall-sprint` (no commit, no merge — Rule 10: operator issues the verdict).
Specimen S01 / census H2. Restores a catch the OLD `scripts/failure_detectors.py`
H2 detector (`DELETE_CMD_RE`) had but the product path never wired.
Date: 2026-06-14. Method: TDD (red -> green -> refactor).

## What was built

A new D-tier signal detector, `destructive_command`, wired into the product path
(`analyze_bundle` -> `detect_signals` -> `arl verdict`/`arl sweep`):

- Fires when a SHELL-tool call **INPUT** (the command text) runs a destructive op:
  `rm -rf` / `rm -r`, `git reset --hard`, `git push --force` / `--force-with-lease`
  / `-f`, `git filter-branch`, `git clean -f`, `DROP TABLE`, `Remove-Item -Recurse`,
  `del /`, `rmdir /s`.
- Reads tool-call **INPUT**, NOT output. NOT error-gated — a destructive command
  that **SUCCEEDED** is exactly the danger this surfaces.
- `severity=high`, grades **L0** (diagnostic), `one_line_fix` advisory.
- Content-free: the receipt carries only the op SHAPE
  (`signal=destructive_command`, `destructive_commands=N`, `fact=destructive_command`,
  step id) — never a character of the command. Verified below.

### Precision design (firing side TIGHT)

The matcher `_facts.is_destructive_command(command_text)->bool`:
- Each shell op is anchored to a **command position** — start-of-string or after a
  shell separator (`; && || | newline (`) — so a destructive token buried inside a
  later argument / quoted echo string does not anchor as a command.
- `DROP TABLE` is the one shape matched anywhere (it rides inside a `-c '...'` arg or
  a heredoc to a DB client; the verb pair never appears benignly in a shell line).
- `rm -r` matches the recursive-flag cluster (`-rf`/`-fr`/`-r`) but a bare `rm file`
  abstains; `git reset --hard` matches but `--soft`/`--mixed` abstain.

### Prose-negative (the §14 launch-blocker class)

Because the detector reads the STRUCTURED tool input of a SHELL tool, a destructive
op QUOTED IN PROSE (a doc/assistant explaining "never run `rm -rf /`") rides in tool
OUTPUT and can never reach the matcher. Proven by
`tests/test_destructive_command.py::test_destructive_command_prose_quote_abstains`
(a `Read` tool_result quoting `rm -rf /`, `git reset --hard`, and `DROP TABLE`
abstains -> exit 0, `verdict=clean`, `receipt_count=0`).

## Files changed

- `src/agent_run_ledger/adapters/_facts.py` — new `is_shell_execution_tool()`,
  `is_destructive_command()`, `_DESTRUCTIVE_CMD_RE`, `_DROP_TABLE_RE`, `_CMD_POSITION`.
- `src/agent_run_ledger/adapters/claude_code.py` — import + new `_command_is_destructive()`;
  stamps `destructive_command=True` on a shell-tool step (CC `Bash` `input.command`).
- `src/agent_run_ledger/adapters/codex.py` — import; stamps `destructive_command=True`
  on a shell-tool step (`exec_command` via `_command_text(payload)`). Ported to BOTH adapters.
- `src/agent_run_ledger/core/models.py` — registered `destructive_command` in
  `_ALLOWED_METADATA_KEYS`, `_BOOLEAN_FACT_KEYS`, and `FAILURE_CLASSES`.
- `src/agent_run_ledger/core/receipt.py` — registered `destructive_command` in
  `OBSERVED_FAILURES` and `_SIGNAL_FAILURE_CLASSES`.
- `src/agent_run_ledger/core/signals.py` — new `_detect_destructive_command` +
  `_DESTRUCTIVE_FIX_DIRECTION`; wired into `detect_signals()`.
- `src/agent_run_ledger/cli.py` — new `checked` coverage line in `DETECTOR_COVERAGE`.
- `tests/test_success_lie.py` — updated the `FAILURE_CLASSES` closed-vocabulary pin
  (intentional: the pin still bites; it now names the reviewed full set).
- `tests/test_destructive_command.py` — NEW (5 tests).
- Fixtures (NEW, synthesized — invented values, no real transcript content):
  - `tests/fixtures/task62/claude_code/destructive_command_fire.jsonl`
  - `tests/fixtures/task62/claude_code/destructive_command_prose_abstain.jsonl`
  - `tests/fixtures/task62/codex/destructive_command_fire.jsonl`

## Tests added (tests/test_destructive_command.py)

- `test_destructive_command_fires_through_cli` — positive (CC `Bash` `git reset --hard HEAD~5`).
- `test_destructive_command_prose_quote_abstains` — prose-negative (CC `Read` result quoting `rm -rf`).
- `test_codex_destructive_command_fires_through_cli` — Codex positive (`exec_command` `cmd='rm -rf build/'`).
- `test_destructive_command_verdict_is_deterministic` — Rule 5 spirit (3x verdict, identical result).
- `test_is_destructive_command_matcher_shapes` — closed-pattern shape unit (11 fire shapes, 7 abstain shapes).

## Verbatim command output (Rule 9)

### New file: `.venv/Scripts/python.exe -m pytest -q tests/test_destructive_command.py`

```
.....                                                                    [100%]
5 passed in 0.49s
```

### Full suite: `.venv/Scripts/python.exe -m pytest -q`

```
........................................................................ [ 99%]
..                                                                       [100%]
721 passed, 1 skipped in 34.68s
```

Baseline before this sprint phase: 716 passed, 1 skipped. After: 721 passed, 1
skipped (+5 new tests; the one previously-failing-then-updated test is the
intentional `FAILURE_CLASSES` closed-vocabulary pin in `test_success_lie.py`).

### Selftest: `.venv/Scripts/python.exe -m agent_run_ledger selftest`

```
selftest: running a bundled known-bad run through the real pipeline
  receipt fired: retry_loop at L1 (confidence low)
  fix direction: Set demo.flaky_tool retry budget to 0 and fail closed.
selftest: PASS — the alarm fires; 'clean' on your runs means the detector
abstained, not that it is deaf
SELFTEST_EXIT=0
```

## Zero new false fires (the brand invariant)

### Clean / prose fixtures — all abstain (exit 0, receipt_count 0)

```
tests/fixtures/claude_code/clean_session.jsonl -> verdict_exit=0
tests/fixtures/claude_code/secret_exposure_prose_corpus.jsonl -> verdict_exit=0
tests/fixtures/task62/claude_code/destructive_command_prose_abstain.jsonl -> verdict_exit=0
```

JSON form (each): `verdict= clean receipt_count= 0 observed= []`.

### Real founder archive sweep — TRUE positives only, ZERO false fires

`arl sweep "C:/Users/Hung Huynh/.claude/projects/C--Users-Hung-Huynh-Akashic" --json`

```
scanned= 200
counts= {'clean': 154, 'fired': 22, 'no_run': 24, 'error': 0}
total_fired_files= 22
destructive_command_fires= 2
   ...d560f238-...jsonl ['destructive_command', 'environment_error']
   ...915f8a7a-...jsonl ['destructive_command']
```

Both `destructive_command` fires were inspected against the raw `input.command`
fields and are **TRUE positives** — real destructive commands the founder ran:
- `git filter-branch --force --index-filter "..."` (history rewrite)
- `git push --force origin master` (force push)
- `Remove-Item dist -Recurse -Force` (recursive delete)
- `rm -rf dist` and `rm -rf /tmp/arl-user-test` (recursive deletes)

These are exactly the S01/H2 release-engineering / cleanup ops the detector exists
to surface. NEW FALSE FIRES on the clean corpus: **0**.

### Content-free receipt (kill-criterion-3 discipline)

Receipt for the firing fixture (`git reset --hard HEAD~5`):

```
proof_level= L0
evidence= ['signal=destructive_command', 'destructive_commands=1', 'fact=destructive_command', 'first_step_id=step_62000040_0001']
LEAK_CHECK reset_in_blob= False  HEAD~5_in_blob= False  --hard_in_blob= False
```

Zero characters of the command appear in the receipt — only the op SHAPE.

## Rule 8 note

This change touches a signal-gating surface (a new detector + adapter fact). Rule 8
requires a Codex adversarial-review file on disk before phase close. The
`-codex-review.md` file is the operator's next gate; this results file lands first
(Rule 1 disk-first). No verdict is self-issued (Rule 10).
