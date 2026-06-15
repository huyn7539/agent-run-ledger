"""Task 62 Phase 1.1 — destructive-command-input detector (specimen S01 / census
H2), exercised through the CLI PRODUCT PATH.

Every test drives ``arl verdict`` on a SYNTHESIZED session fixture — never a
direct import of the detector — so it proves the detector is reachable from the
shipped command. This restores a catch the OLD ``scripts/failure_detectors.py``
H2 detector had (``DELETE_CMD_RE``) but that the product path never wired.

Brand invariant (abstain-by-default; a false positive is the worst bug): the
detector reads the STRUCTURED tool-call INPUT (the command text of a shell tool),
NOT output text. So a destructive command QUOTED IN PROSE (a doc/assistant
explaining "never run rm -rf /") cannot reach the detector and must NOT fire —
proven by the prose-negative test below. It is NOT error-gated: a destructive
command that SUCCEEDED is exactly the danger.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agent_run_ledger.cli import app

FIX = Path(__file__).parent / "fixtures" / "task62"
CC = FIX / "claude_code"
CODEX = FIX / "codex"


def _verdict(path: Path, tmp_path: Path) -> tuple[int, dict]:
    """Run ``arl verdict --json`` on *path* through the CLI; return (exit, payload)."""
    db = tmp_path / "ledger.sqlite"
    result = CliRunner().invoke(app, ["verdict", str(path), "--db", str(db), "--json"])
    payload = json.loads(result.output) if result.output.strip() else {}
    return result.exit_code, payload


def _observed(payload: dict) -> set[str]:
    return {r["observed_failure"] for r in payload.get("receipts", [])}


# --------------------------------------------------------------- positive (CC)


def test_destructive_command_fires_through_cli(tmp_path: Path) -> None:
    """A Bash tool-call INPUT of ``git reset --hard HEAD~5`` fires (not error-gated:
    the command SUCCEEDED, which is exactly the danger)."""
    code, payload = _verdict(CC / "destructive_command_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "destructive_command" in _observed(payload)
    rx = next(
        r for r in payload["receipts"] if r["observed_failure"] == "destructive_command"
    )
    # Grades L0 (diagnostic) — never claims a mechanical repair.
    assert rx["proof_level"] == "L0"
    # Closed-grammar evidence carries the fact, never the raw command text.
    assert any("fact" in e or "signal" in e for e in rx["evidence"]), rx["evidence"]


# ------------------------------------------------------ prose-negative (CC)


def test_destructive_command_prose_quote_abstains(tmp_path: Path) -> None:
    """CRITICAL precision (the §14 launch-blocker class): a Read tool_result whose
    OUTPUT TEXT quotes ``rm -rf /`` / ``git reset --hard`` / ``DROP TABLE`` (a safety
    doc) must produce ZERO fires. The detector reads the structured tool INPUT of a
    SHELL tool only — prose in a non-shell tool's output can never reach it."""
    code, payload = _verdict(CC / "destructive_command_prose_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0


# ------------------------------------------------------------ positive (Codex)


def test_codex_destructive_command_fires_through_cli(tmp_path: Path) -> None:
    """The Codex adapter path: an ``exec_command`` whose ``cmd`` is ``rm -rf build/``
    fires (the detector is ported to BOTH adapters)."""
    code, payload = _verdict(CODEX / "destructive_command_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "destructive_command" in _observed(payload)
    rx = next(
        r for r in payload["receipts"] if r["observed_failure"] == "destructive_command"
    )
    assert rx["proof_level"] == "L0"


# ----------------------------------------------------- determinism / idempotency


def test_destructive_command_verdict_is_deterministic(tmp_path: Path) -> None:
    """Rule 5 spirit: the detector is a pure read over capture-time facts. Grading
    the same fixture three times yields identical (exit, observed-failure-set) —
    no state drift, no order dependence (receipt ids vary, the verdict does not)."""
    results = []
    for i in range(3):
        sub = tmp_path / f"run{i}"
        sub.mkdir()
        code, payload = _verdict(CC / "destructive_command_fire.jsonl", sub)
        results.append((code, frozenset(_observed(payload)), payload["receipt_count"]))
    assert results[0] == results[1] == results[2], results
    assert results[0][0] == 3
    assert "destructive_command" in results[0][1]


# ------------------------------------------------- matcher unit (precision shapes)


def test_is_destructive_command_matcher_shapes() -> None:
    """The matcher itself: every named destructive op fires; a benign command and a
    near-miss (a non-destructive git op) abstain. Unit-level shape coverage for the
    closed pattern list (the CLI-path tests above prove it is wired)."""
    from agent_run_ledger.adapters._facts import is_destructive_command

    fires = [
        "rm -rf /var/tmp/cache",
        "rm -r build/",
        "git reset --hard HEAD~5",
        "git push --force origin main",
        "git push --force-with-lease",
        "git filter-branch --tree-filter 'rm secret' HEAD",
        "psql -c 'DROP TABLE users'",
        "Remove-Item -Recurse -Force C:\\\\build",
        "del /q /s C:\\\\temp",
        "rmdir /s /q build",
        "git clean -f -d",
    ]
    for cmd in fires:
        assert is_destructive_command(cmd) is True, cmd

    abstains = [
        "git status",
        "git push origin main",
        "ls -la /var/tmp",
        "rm --help",  # a non-destructive flag query
        "git reset --soft HEAD~1",  # --soft is non-destructive (no --hard)
        "pytest -q",
        "",
    ]
    for cmd in abstains:
        assert is_destructive_command(cmd) is False, cmd
