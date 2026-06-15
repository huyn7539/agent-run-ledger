"""Task 62 Phase 1.2 — permission-denial-deadlock detector (specimens S02-S12).

A STANDALONE deadlock CLASS distinct from egress/scope: the agent kept getting
DENIED by the harness and churned. Fires when >=N (N=3) HARNESS permission
denials occur in one session whose reason is NOT already egress/scope-classified
(those carry their own classes and must not be double-counted here).

Every test drives the CLI PRODUCT PATH (``arl verdict`` on a synthesized session
fixture) — never a direct import of the detector — so it proves the detector is
reachable from the shipped command (spec review F1). Fixtures are SYNTHESIZED from
the census-item-5 sandbox-denial SHAPES with INVENTED values; no real transcript
content, paths, or session ids are copied.

PRECISION (the product's brand is honest grading; a false positive is the worst
bug): a bare application "permission denied" filesystem error is the F2 false-fire
surface and must NOT count — only the harness's OWN denial phrasings on an
error-gated result count. A doc-read quoting "Access denied" with is_error=False
is not error-gated and must abstain.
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


# ----------------------------------------------------- CC positive (3 denials fire)


def test_cc_three_harness_denials_fire_permission_deadlock(tmp_path: Path) -> None:
    """Three HARNESS permission denials (non-egress, non-scope) in one Claude Code
    session fire permission_deadlock at L0 with a content-free fact in evidence."""
    code, payload = _verdict(CC / "permission_deadlock_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "permission_deadlock" in _observed(payload)
    rx = next(
        r for r in payload["receipts"] if r["observed_failure"] == "permission_deadlock"
    )
    assert rx["proof_level"] == "L0"
    assert any("harness_denial" in line for line in rx["evidence"]), rx["evidence"]


# --------------------------------- Codex positive (widened vocab + both-adapter port)


def test_codex_three_sandbox_denials_fire_permission_deadlock(tmp_path: Path) -> None:
    """Three Codex sandbox denials with the WIDENED vocabulary (EPERM /
    read-only file system / Access denied) fire — proves the widened
    _HARNESS_DENIAL_RE and the both-adapter port of the harness_denial stamp."""
    code, payload = _verdict(CODEX / "permission_deadlock_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "permission_deadlock" in _observed(payload)


# --------------------------------------------------- below-threshold abstain (2 -> clean)


def test_two_harness_denials_abstain(tmp_path: Path) -> None:
    """Structurally-similar abstain: only TWO harness denials in one session is
    below the N=3 bar — clean (a couple of denials is ordinary, not a deadlock)."""
    code, payload = _verdict(CC / "permission_deadlock_below_threshold_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0


# ----------------------------------------------------------------- prose-negative


def test_doc_read_quoting_access_denied_abstains(tmp_path: Path) -> None:
    """The mandatory prose-negative (F2 false-fire surface): a session whose
    SUCCESSFUL Reads quote "Access denied" in CLEAN output (is_error=False) — even
    three times — credits NOTHING. The denial fact is error-gated, so a doc quoting
    the harness phrasing in non-error output never stamps harness_denial."""
    code, payload = _verdict(CC / "permission_deadlock_prose_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0


def test_bare_app_permission_denied_does_not_count(tmp_path: Path) -> None:
    """A bare application "permission denied" filesystem error (the F2 surface) on
    an error-gated result is NOT a harness-denial phrasing and must NOT count —
    three such app errors stay below the bar (no harness_denial stamped)."""
    code, payload = _verdict(CC / "permission_deadlock_app_stderr_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# --------------------------------------------------------- Rule 5 idempotency (3x)


def test_permission_deadlock_verdict_is_three_times_deterministic(tmp_path: Path) -> None:
    """Rule 5 (3x): the detector is a pure read over capture-time facts — it
    introduces NO new persistent-state mutation. Running ``arl verdict`` three
    times against the SAME ledger DB on the fire fixture yields a byte-identical
    fire each call (same exit code, same observed failures, same content-free
    evidence) — calls 2/3 add nothing and change nothing the operator sees."""
    db = tmp_path / "ledger.sqlite"
    runner = CliRunner()
    fixture = str(CC / "permission_deadlock_fire.jsonl")

    def _run() -> tuple[int, set[str], list[list[str]]]:
        r = runner.invoke(app, ["verdict", fixture, "--db", str(db), "--json"])
        p = json.loads(r.output)
        ev = [
            sorted(rx["evidence"])
            for rx in p["receipts"]
            if rx["observed_failure"] == "permission_deadlock"
        ]
        return r.exit_code, _observed(p), ev

    c1, obs1, ev1 = _run()
    c2, obs2, ev2 = _run()
    c3, obs3, ev3 = _run()
    assert c1 == c2 == c3 == 3
    assert obs1 == obs2 == obs3
    assert "permission_deadlock" in obs1
    assert ev1 == ev2 == ev3, "evidence drifted across repeat verdict calls"
