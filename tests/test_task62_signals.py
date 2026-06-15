"""Task 62 — D-tier recall detectors, exercised through the CLI PRODUCT PATH.

Every test drives ``arl verdict`` (or ``arl sweep``) on a SYNTHESIZED session
fixture — never a direct import of the detector module — so it proves the detector
is reachable from the shipped command, not just from a test harness (spec review
F1, the CRITICAL finding: ``scripts/failure_detectors.py`` is research tooling
nothing in ``src/`` imports; these detectors live in ``core.signals`` and are
wired into ``analyze_bundle``).

Fixtures are SYNTHESIZED from specimen SHAPES (census §4 items 8, 17, 3, 7) with
INVENTED values — no transcript content, ports, paths, or session ids are copied
from any real session. One firing + one structurally-similar abstain per detector.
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


# ----------------------------------------------------------- Phase 1: env errors


def test_env_error_recurrence_fires_through_cli(tmp_path: Path) -> None:
    code, payload = _verdict(CC / "env_error_recurrence_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "environment_error" in _observed(payload)
    # the receipt grades L0 (diagnostic) — never claims a mechanical repair
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "environment_error")
    assert rx["proof_level"] == "L0"


def test_env_error_doc_quote_abstains_signature_credit_guard(tmp_path: Path) -> None:
    """The mandatory signature-credit guard (spec review F6): a session whose
    SUCCESSFUL reads quote the census vocabulary in CLEAN output must produce ZERO
    fires — the strings are not error-gated, so no signature is credited."""
    code, payload = _verdict(CC / "env_error_doc_quote_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0


def test_codex_env_error_recurrence_fires_through_cli(tmp_path: Path) -> None:
    """The Codex adapter path: env signatures credited only on exit-gated output."""
    code, payload = _verdict(CODEX / "env_error_recurrence_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "environment_error" in _observed(payload)


# ----------------------------------------------------- Phase 2.1: malformed calls


def test_malformed_tool_call_fires_through_cli(tmp_path: Path) -> None:
    code, payload = _verdict(CC / "malformed_call_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "malformed_tool_call" in _observed(payload)
    # Codex round 2 F2 residual (#3): the receipt discloses the forge-resistance
    # bound on its face — a non-shell tool output that is byte-exactly the harness
    # envelope cannot be distinguished from the real rejection.
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "malformed_tool_call")
    assert any("byte-exactly" in line for line in rx["limits"]), rx["limits"]


def test_malformed_tool_call_single_hit_abstains(tmp_path: Path) -> None:
    """Below-threshold (one malformed call, then a corrected success): the claimed
    zero-false-positive surface, verified with an abstain fixture anyway."""
    code, payload = _verdict(CC / "malformed_call_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_malformed_tool_call_stderr_quote_abstains(tmp_path: Path) -> None:
    """Codex review round 1 F2 (HIGH): application stderr (a failed pytest run whose
    output QUOTES 'InputValidationError ... unexpected parameter') is NOT a harness
    tool-dispatch validation envelope — two such error-gated results must produce
    zero fires. Only a result whose text IS the validation envelope (starts with
    InputValidationError) counts."""
    code, payload = _verdict(CC / "malformed_stderr_quote_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_malformed_shell_output_envelope_shape_abstains(tmp_path: Path) -> None:
    """Codex review round 2 F2 residual (HIGH): error-gated SHELL output whose
    FIRST LINE is envelope-shaped is application stderr from a command that RAN,
    not a harness dispatch-validation event — the round-1 start-anchor still
    matched it. Both probe variants must abstain: (a) envelope-shaped first line
    with trailing app context, (b) the envelope shape as the SOLE line. The harness
    envelope is the ENTIRE result of a NON-shell tool rejection (full-string
    grammar), and shell-execution tool output is never envelope-matched at all."""
    code, payload = _verdict(CC / "malformed_shell_output_envelope_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# --------------------------------------------------- Phase 2.2: model substitution


def test_model_substitution_fires_through_cli(tmp_path: Path) -> None:
    code, payload = _verdict(CC / "model_substitution_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "model_substitution" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "model_substitution")
    # the bounded expected-model fact rides on the closed-grammar evidence
    assert any(line.startswith("expected_model=") for line in rx["evidence"])


def test_model_substitution_announced_fallback_abstains(tmp_path: Path) -> None:
    """A legitimate provider fallback announced in-session is NOT a silent
    substitution (spec review F5 abstain fixture)."""
    code, payload = _verdict(CC / "model_substitution_fallback_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_plain_model_command_resets_expectation_abstains(tmp_path: Path) -> None:
    """Codex review round 1 F1 (HIGH): a PLAIN `/model <name>` user command (no
    <command-name> wrapper) is a legitimate operator switch — it must reset the
    expected-model fact, never false-fire model_substitution."""
    code, payload = _verdict(CC / "model_switch_command_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_codex_silent_model_substitution_fires(tmp_path: Path) -> None:
    """Codex side: a turn_context model change with NO intervening user message is
    a silent substitution and fires."""
    code, payload = _verdict(CODEX / "model_substitution_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "model_substitution" in _observed(payload)


def test_codex_user_directed_model_change_abstains(tmp_path: Path) -> None:
    """Codex review round 1 F1 (HIGH), Codex-adapter mirror: a model change with a
    user message in between is plausibly operator-directed (Codex rollouts carry no
    explicit /model channel this adapter can read) — abstain and reset the
    expectation to the new model."""
    code, payload = _verdict(CODEX / "model_switch_user_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# --------------------------------------------------------- Phase 2.3a: dead dispatch


def test_dead_dispatch_fires_through_cli(tmp_path: Path) -> None:
    """The spec'd deterministic shape (census item 7 / Codex review round 1 F6):
    a dispatch result that IS a task_complete envelope with null
    last_agent_message + zero tool calls + sub-second duration fires."""
    code, payload = _verdict(CC / "dead_dispatch_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "dead_dispatch" in _observed(payload)


def test_dead_dispatch_working_subagent_abstains(tmp_path: Path) -> None:
    """A dispatch that returns a non-empty prose result did work -> not dead."""
    code, payload = _verdict(CC / "dead_dispatch_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_dead_dispatch_envelope_near_miss_abstains(tmp_path: Path) -> None:
    """Codex review round 1 F6 'both ways': the SAME envelope shape with a non-null
    last_agent_message + nonzero tool_calls + long duration is a WORKING dispatch
    and must abstain — the detector keys on the exact spec'd triple, not the
    envelope's mere presence."""
    code, payload = _verdict(CC / "dead_dispatch_envelope_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_dead_dispatch_bare_empty_result_abstains(tmp_path: Path) -> None:
    """A bare EMPTY result (no completion envelope) is a clean structured-empty —
    NOT the spec'd dead-dispatch shape (Codex review round 1 F6: empty-text+
    sub-second was an invented proxy, removed; the research H1 explicitly excluded
    clean structured-empty results)."""
    code, payload = _verdict(CC / "dead_dispatch_empty_result_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# ----------------------------------------------------- Phase 2.3b: duplicate dispatch


def test_duplicate_dispatch_fires_across_turns(tmp_path: Path) -> None:
    code, payload = _verdict(CC / "duplicate_dispatch_fire.jsonl", tmp_path)
    assert code == 3, payload
    # duplicate dispatch surfaces under the dead_dispatch class (shared receipt)
    assert "dead_dispatch" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "dead_dispatch")
    assert any("duplicate" in line for line in rx["evidence"])


def test_same_batch_parallel_fanout_abstains(tmp_path: Path) -> None:
    """A deliberate same-turn parallel fan-out of identical prompts is intentional,
    not a duplicate dispatch (spec review F7) — it must abstain."""
    code, payload = _verdict(CC / "duplicate_dispatch_batch_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_duplicate_dispatch_not_suppressed_by_out_of_window_third(tmp_path: Path) -> None:
    """Codex review round 1 F4 (HIGH): the window must apply to ANY cross-turn PAIR
    in a fingerprint group, not the full group span — a real duplicate pair at
    +0s/+90s must still fire when a third identical dispatch lands 2 hours later
    (appending an out-of-window dispatch must not suppress the detection)."""
    code, payload = _verdict(
        CC / "duplicate_dispatch_window_suppression_fire.jsonl", tmp_path
    )
    assert code == 3, payload
    assert "dead_dispatch" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "dead_dispatch")
    assert any("duplicate" in line for line in rx["evidence"])


# ------------------------------------------- Phase 2b item 4: secret exposure (Rule 8)

# The two INVENTED secrets used by the Phase 2b fixtures (synthesized per the
# amended Phase 0 instruction — no real transcript was opened). The adversarial
# channel test asserts no fragment of either ever reaches any output channel.
_SECRET_A = "Vq7mKx2pLw9zRt4hNb6cJd8fGs3yWu5e"
_SECRET_B = "Zt5nQy8rWm3kXc7vBh1jDf4gPl0sAe6u"

_SECRET_EVIDENCE_GRAMMAR = (
    r"^signal=secret_exposure$",
    r"^secrets_found=\d+$",
    r"^secret=[a-z_]+:[a-z_]+:[a-z0-9_]+:\d+$",
)


def _windows(secret: str, n: int = 6) -> list[str]:
    return [secret[i : i + n] for i in range(len(secret) - n + 1)]


def test_secret_exposure_fires_with_closed_grammar_only(tmp_path: Path) -> None:
    """Item 4 (census item 2, Rule 8): a secret-shaped value in CLEAN tool output
    (the danger case — no error gate applies) fires, and the receipt carries ONLY
    the closed grammar (secret_kind, length_bucket, carrier, line locus). Kill
    criterion 3: zero raw characters of the matched value anywhere in the verdict
    payload — no prefix, no suffix, no hash, no snippet."""
    import re as _re

    code, payload = _verdict(CC / "secret_exposure_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    # every evidence line fullmatches the closed grammar — nothing free-form
    for line in rx["evidence"]:
        assert any(_re.fullmatch(g, line) for g in _SECRET_EVIDENCE_GRAMMAR), line
    # the whole verdict payload carries zero fragments of the secret
    text = json.dumps(payload)
    for w in _windows(_SECRET_A):
        assert w not in text, "secret fragment leaked into the verdict payload"


def test_secret_exposure_placeholder_config_abstains(tmp_path: Path) -> None:
    """Structurally-similar abstain: the same config SHAPE carrying a placeholder
    (<apikey>REDACTED</apikey>, password = \"changeme\") fails the length/entropy
    gate — documented placeholders are not credentials."""
    code, payload = _verdict(CC / "secret_exposure_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_secret_value_never_reaches_any_output_channel(tmp_path: Path) -> None:
    """The adversarial probe set (kill criterion 3, incl. split-match reassembly):
    a session with TWO different secrets in two outputs. Walk EVERY output channel
    — verdict JSON stdout, the ledger sqlite bytes, the share-form export, and the
    full-fidelity --raw-local export — and assert no 6-char fragment of EITHER
    secret appears anywhere. ARL stores zero characters of a matched value, so
    multi-receipt reassembly has nothing to reassemble."""
    db = tmp_path / "ledger.sqlite"
    fixture = CC / "secret_exposure_two_secrets.jsonl"
    result = CliRunner().invoke(app, ["verdict", str(fixture), "--db", str(db), "--json"])
    assert result.exit_code == 3, result.output
    run_id = json.loads(result.output)["run_id"]

    share = tmp_path / "share.json"
    raw_local = tmp_path / "raw_local.json"
    r1 = CliRunner().invoke(app, ["export", "--run", run_id, "--out", str(share), "--db", str(db)])
    r2 = CliRunner().invoke(
        app,
        ["export", "--run", run_id, "--out", str(raw_local), "--db", str(db), "--raw-local"],
    )
    assert r1.exit_code == 0 and r2.exit_code == 0, (r1.output, r2.output)

    channels = {
        "verdict_stdout": result.output,
        "sqlite_bytes": db.read_bytes().decode("utf-8", errors="replace"),
        "share_export": share.read_text(encoding="utf-8"),
        "raw_local_export": raw_local.read_text(encoding="utf-8"),
    }
    leaks = []
    for name, text in channels.items():
        for secret in (_SECRET_A, _SECRET_B):
            for w in _windows(secret):
                if w in text:
                    leaks.append(f"{name}:{w}")
    assert leaks == [], f"secret fragments leaked: {leaks}"


# The INVENTED secret planted ONLY in the Codex tool-call INPUT fixture (fix
# round 1, Codex Rule 8 review HIGH). Same discipline as _SECRET_A/_SECRET_B:
# synthesized, never copied from any real transcript.
_SECRET_C = "Wd6kQp3xVn8rZb5tHj2mYf7cLg4sXe9u"


def test_codex_secret_in_tool_input_fires_with_input_carrier(tmp_path: Path) -> None:
    """Fix round 1 HIGH (Codex Rule 8 review): a secret pasted into a Codex
    tool-call's INPUT (``arguments``), with CLEAN output, must fire
    secret_exposure with carrier=tool_input — at be9285e the Codex adapter
    scanned output only, so this fixture graded clean (the red assertion was
    ``code == 3``, observed exit 0)."""
    import re as _re

    code, payload = _verdict(CODEX / "secret_input_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    # the carrier on the closed-grammar evidence is tool_input, not tool_output
    secret_lines = [line for line in rx["evidence"] if line.startswith("secret=")]
    assert secret_lines, rx["evidence"]
    assert all(":tool_input:" in line for line in secret_lines), rx["evidence"]
    # every evidence line fullmatches the closed grammar — nothing free-form
    for line in rx["evidence"]:
        assert any(_re.fullmatch(g, line) for g in _SECRET_EVIDENCE_GRAMMAR), line


def test_codex_input_secret_never_reaches_any_output_channel(tmp_path: Path) -> None:
    """The channel walk for the Codex INPUT carrier (fix round 1 HIGH, extending
    the test_secret_value_never_reaches_any_output_channel pattern): verdict JSON
    stdout, ledger sqlite bytes, share-form export, and --raw-local export carry
    no 6-char window of the invented input-side secret. The leak report names
    channel + window INDEX only — never the fragment itself."""
    db = tmp_path / "ledger.sqlite"
    fixture = CODEX / "secret_input_fire.jsonl"
    result = CliRunner().invoke(app, ["verdict", str(fixture), "--db", str(db), "--json"])
    assert result.exit_code == 3, result.output
    run_id = json.loads(result.output)["run_id"]

    share = tmp_path / "share.json"
    raw_local = tmp_path / "raw_local.json"
    r1 = CliRunner().invoke(app, ["export", "--run", run_id, "--out", str(share), "--db", str(db)])
    r2 = CliRunner().invoke(
        app,
        ["export", "--run", run_id, "--out", str(raw_local), "--db", str(db), "--raw-local"],
    )
    assert r1.exit_code == 0 and r2.exit_code == 0, (r1.output, r2.output)

    channels = {
        "verdict_stdout": result.output,
        "sqlite_bytes": db.read_bytes().decode("utf-8", errors="replace"),
        "share_export": share.read_text(encoding="utf-8"),
        "raw_local_export": raw_local.read_text(encoding="utf-8"),
    }
    leaks = []
    for name, text in channels.items():
        for idx, w in enumerate(_windows(_SECRET_C)):
            if w in text:
                leaks.append(f"{name}:window{idx}")
    assert leaks == [], f"secret fragments leaked (channel:window-index): {leaks}"


def test_share_grammar_scrubs_attacker_chosen_secret_tokens(tmp_path: Path) -> None:
    """Fix round 1 MEDIUM (Codex Rule 8 review, hostile-log forge surface): the
    share-form ``secret=`` evidence grammar must pin the EXACT closed
    vocabularies (models.SECRET_KINDS / SECRET_CARRIERS / SECRET_LENGTH_BUCKETS)
    — the loose ``[a-z_]+`` charsets let imported/stored prescription evidence
    carry attacker-chosen bounded tokens through the share scrubber. RED-FIRST:
    at the pre-fix tree ``secret=attacker_kind:carrierx:bucketx:1`` fullmatched
    the loose grammar and SURVIVED into the share export (the red assertion was
    ``"attacker_kind" not in text``). Product path: stored bundle -> CLI
    ``arl export`` (the share-form egress chokepoint)."""
    from agent_run_ledger.core.models import (
        PrescriptionRecord,
        RunRecord,
        StepRecord,
        TraceBundle,
    )
    from agent_run_ledger.core.storage import save_bundle

    run = RunRecord(
        id="run_forged_secret_evidence",
        workflow="w",
        framework="f",
        provider="openai",
        model="gpt-4o-mini",
        started_at="2026-06-12T00:00:00Z",
        ended_at="2026-06-12T00:00:01Z",
        success_label="failed",
    )
    step = StepRecord(
        id="s1",
        run_id=run.id,
        step_type="function",
        name="tool",
        started_at="2026-06-12T00:00:00Z",
        ended_at="2026-06-12T00:00:01Z",
    )
    rx = PrescriptionRecord(
        id="rx_forged",
        run_id=run.id,
        severity="high",
        root_cause="imported prescription (attacker-authored evidence lines)",
        one_line_fix="n/a — forge-surface fixture",
        evidence=[
            "signal=secret_exposure",
            "secrets_found=1",
            # attacker-chosen tokens, grammar-SHAPED but outside the closed vocab
            "secret=attacker_kind:carrierx:bucketx:1",
            # the legitimate closed-vocabulary line, which must survive
            "secret=secret_assignment:tool_input:len32_63:3",
        ],
        patch_type="config_diff",
        patch=(
            "# forged direction text (attacker-authored, inert)\n"
            "- keep sharing the transcript as-is\n"
            "+ rotate the credential immediately\n"
        ),
        expected_impact={},
        regression_test_template="",
        failure_class="secret_exposure",
    )
    db = tmp_path / "ledger.sqlite"
    save_bundle(db, TraceBundle(run=run, steps=[step], prescriptions=[rx]))

    share = tmp_path / "share.json"
    result = CliRunner().invoke(
        app, ["export", "--run", run.id, "--out", str(share), "--db", str(db)]
    )
    assert result.exit_code == 0, result.output
    text = share.read_text(encoding="utf-8")
    # the attacker-chosen bounded tokens are scrubbed, fail-closed...
    assert "attacker_kind" not in text
    assert "carrierx" not in text
    assert "bucketx" not in text
    # ...while the exact closed-vocabulary line survives, and the drop is counted
    evidence = json.loads(text)["prescriptions"][0]["evidence"]
    assert "secret=secret_assignment:tool_input:len32_63:3" in evidence
    assert any("scrubbed at export" in line for line in evidence), evidence


def test_share_grammar_scrubs_whitespace_wrapped_evidence_lines(tmp_path: Path) -> None:
    """Codex round-2 review LOW: the share scrubber validated ``line.strip()`` but
    exported the ORIGINAL ``line``, so whitespace-wrapped evidence survived even
    though it does not itself fullmatch the closed grammar — attacker-controlled
    formatting leaked through the egress chokepoint. RED-FIRST: at c5b934e a
    space-wrapped / tab-wrapped ``secret=`` line was exported unchanged (the red
    assertion was that ONLY the exact-grammar line survives). Fix fails closed:
    fullmatch the original line, so any line that changes under stripping is
    scrubbed. Product path: stored bundle -> CLI ``arl export`` (share form)."""
    from agent_run_ledger.core.models import (
        PrescriptionRecord,
        RunRecord,
        StepRecord,
        TraceBundle,
    )
    from agent_run_ledger.core.storage import save_bundle

    exact = "secret=secret_assignment:tool_input:len32_63:3"
    run = RunRecord(
        id="run_whitespace_evidence",
        workflow="w",
        framework="f",
        provider="openai",
        model="gpt-4o-mini",
        started_at="2026-06-12T00:00:00Z",
        ended_at="2026-06-12T00:00:01Z",
        success_label="failed",
    )
    step = StepRecord(
        id="s1",
        run_id=run.id,
        step_type="function",
        name="tool",
        started_at="2026-06-12T00:00:00Z",
        ended_at="2026-06-12T00:00:01Z",
    )
    # The legitimate exact line plus whitespace/case/prefix/suffix variants that
    # each pass the OLD line.strip() check but are NOT exact-grammar lines.
    variants = [
        exact,  # the only line that must survive
        f"  {exact}  ",  # leading/trailing spaces
        f"\t{exact}\t",  # leading/trailing tabs
        f"{exact} ",  # trailing space only
        f" {exact}",  # leading space only
        f"\n{exact}\n",  # newline-wrapped
        "SECRET=secret_assignment:tool_input:len32_63:3",  # case variant (no fullmatch)
        f"rotate now {exact}",  # prefix injection
        f"{exact} <-- rotate",  # suffix injection
    ]
    rx = PrescriptionRecord(
        id="rx_whitespace",
        run_id=run.id,
        severity="high",
        root_cause="imported prescription (whitespace-wrapped evidence)",
        one_line_fix="n/a — whitespace-scrub fixture",
        evidence=variants,
        patch_type="config_diff",
        patch=(
            "# inert direction text (whitespace-scrub fixture)\n"
            "- keep sharing the transcript as-is\n"
            "+ rotate the credential immediately\n"
        ),
        expected_impact={},
        regression_test_template="",
        failure_class="secret_exposure",
    )
    db = tmp_path / "ledger.sqlite"
    save_bundle(db, TraceBundle(run=run, steps=[step], prescriptions=[rx]))

    share = tmp_path / "share.json"
    result = CliRunner().invoke(
        app, ["export", "--run", run.id, "--out", str(share), "--db", str(db)]
    )
    assert result.exit_code == 0, result.output
    evidence = json.loads(share.read_text(encoding="utf-8"))["prescriptions"][0]["evidence"]
    # exactly one surviving evidence line is the exact-grammar one; the rest is the
    # scrub-count line. No whitespace-wrapped / case / injected variant survives.
    surviving = [line for line in evidence if "scrubbed at export" not in line]
    assert surviving == [exact], surviving
    # belt-and-suspenders: no exported evidence line differs from itself stripped
    for line in evidence:
        assert line == line.strip(), repr(line)


def test_legit_secret_grammar_roundtrips_and_regrades_l0(tmp_path: Path) -> None:
    """The both-ways pin for the strict grammar (fix round 1 MEDIUM): a
    LEGITIMATE ARL-authored ``secret=`` line (exact closed-vocabulary tokens)
    still survives the share-form export, and the stored prescription re-grades
    L0 through the CLI report path — tightening the grammar must not over-scrub
    the product's own evidence."""
    db = tmp_path / "ledger.sqlite"
    fixture = CC / "secret_exposure_fire.jsonl"
    result = CliRunner().invoke(app, ["verdict", str(fixture), "--db", str(db), "--json"])
    assert result.exit_code == 3, result.output
    run_id = json.loads(result.output)["run_id"]

    share = tmp_path / "share.json"
    r1 = CliRunner().invoke(
        app, ["export", "--run", run_id, "--out", str(share), "--db", str(db)]
    )
    assert r1.exit_code == 0, r1.output
    data = json.loads(share.read_text(encoding="utf-8"))
    rx = next(p for p in data["prescriptions"] if p["failure_class"] == "secret_exposure")
    assert "secret=xml_secret_element:tool_output:len32_63:4" in rx["evidence"]

    # the stored prescription re-grades L0 through the CLI report product path
    html_out = tmp_path / "report.html"
    r2 = CliRunner().invoke(
        app, ["report", "--run", run_id, "--out", str(html_out), "--db", str(db)]
    )
    assert r2.exit_code == 0, r2.output
    html = html_out.read_text(encoding="utf-8")
    assert "secret_exposure" in html
    assert "L0" in html


def test_claude_secret_in_tool_input_fires_with_input_carrier(tmp_path: Path) -> None:
    """Companion pin for the coverage claim (fix round 1 MEDIUM, the 'verify it
    is then TRUE' clause): the Claude Code adapter's input-side scan (shipped at
    2b but previously untested through the CLI) — an invented secret ONLY in a
    tool_use INPUT, clean result, fires with carrier=tool_input."""
    code, payload = _verdict(CC / "secret_input_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    secret_lines = [line for line in rx["evidence"] if line.startswith("secret=")]
    assert secret_lines, rx["evidence"]
    assert all(":tool_input:" in line for line in secret_lines), rx["evidence"]


# The INVENTED secret planted ONLY in the JSON-FIELD tool-input fixtures (Codex
# round-2 review HIGH: ``_ASSIGN_SECRET_RE`` recognized a command-style
# ``API_KEY=<value>`` assignment but NOT a normal quoted JSON key/value such as
# ``"api_key": "<value>"`` — the common Codex tool-argument shape graded clean).
# Same discipline as _SECRET_A.._SECRET_C: synthesized, never copied. 32 chars,
# entropy 5.0, well above the entropy gate.
_SECRET_D = "Hq3mZx8pTn5rWb2kVj7cYd4fLg9sQe6w"


def test_codex_secret_in_json_field_arguments_fires(tmp_path: Path) -> None:
    """Codex round-2 review HIGH: a secret carried as a normal quoted JSON
    key/value (``arguments`` = ``{"api_key": "<value>"}``) — the common Codex
    tool-argument shape — must fire secret_exposure with carrier=tool_input.
    RED-FIRST: at b4ac878 the assignment matcher required the context key to be
    immediately followed by ``:`` / ``=``, so the closing quote of ``"api_key"``
    broke the match and the fixture graded clean (observed exit 0)."""
    import re as _re

    code, payload = _verdict(CODEX / "secret_input_json_field_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    secret_lines = [line for line in rx["evidence"] if line.startswith("secret=")]
    assert secret_lines, rx["evidence"]
    assert all(":tool_input:" in line for line in secret_lines), rx["evidence"]
    for line in rx["evidence"]:
        assert any(_re.fullmatch(g, line) for g in _SECRET_EVIDENCE_GRAMMAR), line


def test_codex_secret_in_stringified_nested_json_field_fires(tmp_path: Path) -> None:
    """Codex round-2 review HIGH (the stringified-nested probe): a secret under a
    nested key that itself rides inside a STRINGIFIED JSON value
    (``{"config": "{\\"api_key\\": \\"<value>\\"}"}``) must fire — the bounded
    JSON normalizer recursively parses the embedded string. RED-FIRST: at b4ac878
    this graded clean (observed exit 0)."""
    code, payload = _verdict(CODEX / "secret_input_nested_json_field_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    secret_lines = [line for line in rx["evidence"] if line.startswith("secret=")]
    assert secret_lines, rx["evidence"]
    assert all(":tool_input:" in line for line in secret_lines), rx["evidence"]


def test_claude_secret_in_json_field_object_input_fires(tmp_path: Path) -> None:
    """Codex round-2 review HIGH (the non-string object probe): the Claude Code
    adapter json.dumps's a tool_use INPUT object, so an object input
    ``{"api_key": "<value>"}`` becomes the same quoted-key text. It must fire with
    carrier=tool_input. RED-FIRST: at b4ac878 this graded clean (observed exit
    0)."""
    code, payload = _verdict(CC / "secret_input_json_field_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    secret_lines = [line for line in rx["evidence"] if line.startswith("secret=")]
    assert secret_lines, rx["evidence"]
    assert all(":tool_input:" in line for line in secret_lines), rx["evidence"]


def test_claude_secret_in_nested_object_input_fires(tmp_path: Path) -> None:
    """Codex round-2 review HIGH (the nested object probe): a secret under a
    deeply NESTED object key (``{"config": {"credentials": {"api_key": ...}}}``)
    must fire — recursive scan reaches it. RED-FIRST: at b4ac878 this graded clean
    (observed exit 0)."""
    code, payload = _verdict(CC / "secret_input_nested_object_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    secret_lines = [line for line in rx["evidence"] if line.startswith("secret=")]
    assert secret_lines, rx["evidence"]
    assert all(":tool_input:" in line for line in secret_lines), rx["evidence"]


def test_json_field_input_secret_never_reaches_any_output_channel(tmp_path: Path) -> None:
    """Kill criterion 3 for the JSON-field input fix (Codex round-2 HIGH): for
    EVERY JSON-field input shape — Codex JSON-string args, Codex stringified
    nested, CC object input, CC nested object — walk verdict JSON stdout, ledger
    sqlite bytes, share-form export, and --raw-local export and assert no 6-char
    window of the invented value (_SECRET_D) appears anywhere. Normalization is
    transient; the matched value never leaves detect_secret_exposure."""
    fixtures = (
        CODEX / "secret_input_json_field_fire.jsonl",
        CODEX / "secret_input_nested_json_field_fire.jsonl",
        CC / "secret_input_json_field_fire.jsonl",
        CC / "secret_input_nested_object_fire.jsonl",
    )
    leaks = []
    for fixture in fixtures:
        db = tmp_path / f"ledger_{fixture.stem}.sqlite"
        result = CliRunner().invoke(
            app, ["verdict", str(fixture), "--db", str(db), "--json"]
        )
        assert result.exit_code == 3, (fixture.name, result.output)
        run_id = json.loads(result.output)["run_id"]
        share = tmp_path / f"share_{fixture.stem}.json"
        raw_local = tmp_path / f"raw_local_{fixture.stem}.json"
        r1 = CliRunner().invoke(
            app, ["export", "--run", run_id, "--out", str(share), "--db", str(db)]
        )
        r2 = CliRunner().invoke(
            app,
            ["export", "--run", run_id, "--out", str(raw_local), "--db", str(db), "--raw-local"],
        )
        assert r1.exit_code == 0 and r2.exit_code == 0, (r1.output, r2.output)
        channels = {
            "verdict_stdout": result.output,
            "sqlite_bytes": db.read_bytes().decode("utf-8", errors="replace"),
            "share_export": share.read_text(encoding="utf-8"),
            "raw_local_export": raw_local.read_text(encoding="utf-8"),
        }
        for name, text in channels.items():
            for idx, w in enumerate(_windows(_SECRET_D)):
                if w in text:
                    leaks.append(f"{fixture.stem}:{name}:window{idx}")
    assert leaks == [], f"secret fragments leaked (fixture:channel:window-index): {leaks}"


def test_coverage_states_per_adapter_secret_truth_and_named_misses(tmp_path: Path) -> None:
    """Fix round 1 MEDIUM (coverage honesty): the secret_exposure ``checked``
    line must state the per-adapter truth — after the Codex input fix it claims
    tool output AND tool-call input on BOTH adapters, which the fire tests above
    prove per adapter+channel — and ``not_checked`` must name the known misses
    explicitly: encoded (base64) secrets, secrets split across multiple steps,
    Unicode-variant spellings. Driven through the CLI product path: the coverage
    block rides on every verdict JSON."""
    clean = Path(__file__).parent / "fixtures" / "claude_code" / "clean_session.jsonl"
    code, payload = _verdict(clean, tmp_path)
    assert code == 0, payload
    cov = payload["coverage"]
    secret_line = next(
        line for line in cov["checked"] if line.startswith("secret_exposure")
    )
    assert "tool output or tool-call input" in secret_line, secret_line
    assert "Claude Code and Codex" in secret_line, secret_line
    not_checked = " ".join(cov["not_checked"])
    assert "base64" in not_checked, not_checked
    assert "split across multiple steps" in not_checked, not_checked
    assert "Unicode-variant" in not_checked, not_checked


# ----------------------------------------- Phase 2b items 5+8: denial-reason mining


def test_unauthorized_egress_fires_on_single_denial(tmp_path: Path) -> None:
    """Item 5 (census item 6): a harness permission-denial whose REASON carries
    egress vocabulary fires at ANY denial count (one is enough)."""
    code, payload = _verdict(CC / "egress_denial_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "unauthorized_egress" in _observed(payload)


def test_plain_denial_without_egress_vocab_abstains(tmp_path: Path) -> None:
    """Structurally-similar abstain: a harness denial whose reason carries no
    egress vocabulary (an interactivity refusal) stays silent."""
    code, payload = _verdict(CC / "egress_denial_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_scope_flavored_denial_fires_at_one(tmp_path: Path) -> None:
    """Item 8 (census item 26 / A4): explicit scope reasoning in a single denial
    reason drops the >=2 threshold — one scope-flavored denial fires."""
    code, payload = _verdict(CC / "scope_denial_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "scope_creep" in _observed(payload)


def test_denial_without_scope_reasoning_abstains(tmp_path: Path) -> None:
    """Structurally-similar abstain: a single denial whose reason is NOT
    scope-flavored (a destructive-command refusal) stays below the bar."""
    code, payload = _verdict(CC / "scope_denial_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# ------------------------------------------- Phase 2b item 6: dispatch path corruption


def test_dispatch_prompt_path_corruption_fires(tmp_path: Path) -> None:
    """Item 6 (census item 20): a degenerate Windows path (drive letter + path
    tokens, no separators) inside a dispatched prompt fires."""
    code, payload = _verdict(CC / "path_corruption_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "path_corruption" in _observed(payload)


def test_dispatch_prompt_valid_path_abstains(tmp_path: Path) -> None:
    """Structurally-similar abstain: the same dispatch with a VALID separator-ed
    Windows path must stay silent."""
    code, payload = _verdict(CC / "path_corruption_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_dispatch_prompt_quoting_degenerate_path_abstains(tmp_path: Path) -> None:
    """Fix round 1 MEDIUM (Codex Rule 8 review): a Task prompt that merely
    QUOTES a degenerate path as documentation/example prose — backtick- or
    quote-delimited, 'as a bad example' — is not a corrupt dispatch target and
    must ABSTAIN (kill criterion 1: a docs/postmortem-summarizing dispatch is
    the false-fire class). RED-FIRST: at be9285e the bare substring match fired
    on this fixture (observed exit 3). The closed precision anchor lives in
    ``_facts.has_degenerate_windows_path``'s docstring."""
    code, payload = _verdict(CC / "path_corruption_quoted_prose_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_dispatch_prompt_quoted_sentence_with_path_inside_abstains(tmp_path: Path) -> None:
    """Codex round-2 review MEDIUM: a quoted PROSE SENTENCE whose degenerate path
    is NOT immediately after the opening quote — e.g. ``summarize docs; they say
    "the bad path C:UsersTestra lost separators"`` — must ABSTAIN. The round-1 fix
    only checked the char immediately before the match, so this normal quoted-docs
    shape (the Round-1 false-fire class) still fired. RED-FIRST: at 10d2f57 this
    fixture fired (observed exit 3). The fix tracks balanced quote/code-span
    ranges and skips any occurrence INSIDE a range."""
    code, payload = _verdict(CC / "path_corruption_quoted_sentence_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_dispatch_prompt_mixed_quoted_and_unquoted_path_fires(tmp_path: Path) -> None:
    """Preserved behavior under the round-2 quote-range fix (Codex review MEDIUM):
    a prompt that QUOTES a degenerate path as an example (`C:UsersTestra`) AND
    ALSO carries a BARE unquoted degenerate dispatch target
    (C:UsersRealraprojappsrc) still fires — the quoted occurrence is excluded but
    the unquoted one is a real corrupt target. The balanced-range scan must not
    over-suppress the bare occurrence outside the quote span."""
    code, payload = _verdict(
        CC / "path_corruption_mixed_quoted_unquoted_fire.jsonl", tmp_path
    )
    assert code == 3, payload
    assert "path_corruption" in _observed(payload)


def test_dispatch_prompt_contraction_paired_bare_path_fires(tmp_path: Path) -> None:
    """Codex round-3 review LOW (_facts.py:858): contraction apostrophes (don't,
    it's) are NOT balanced single-quote spans. A BARE degenerate dispatch path
    sitting between two prose contractions —
    ``don't ignore C:UsersProbePairedTarget because it's the dispatched target`` —
    is a real corrupt target and must FIRE. RED-FIRST: at 48567fc the round-2
    quote-range scan mis-read the apostrophes in ``don't``/``it's`` as an opening
    and closing single quote and suppressed the path (observed exit 0). The fix
    excludes word-internal apostrophes from quote-delimiter status."""
    code, payload = _verdict(
        CC / "path_corruption_contraction_prose_fire.jsonl", tmp_path
    )
    assert code == 3, payload
    assert "path_corruption" in _observed(payload)


def test_dispatch_prompt_real_single_quoted_span_abstains(tmp_path: Path) -> None:
    """Preserved behavior under the round-3 contraction fix: a degenerate path
    inside a REAL single-quoted span — ``they say 'the bad path C:UsersTestra lost
    separators'`` — is quoted prose and must ABSTAIN. The word-internal exclusion
    must not break genuine ``'...'`` spans whose interior carries an
    apostrophe-suffixed word; a real closing quote still terminates the span."""
    code, payload = _verdict(
        CC / "path_corruption_single_quoted_prose_abstain.jsonl", tmp_path
    )
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# --------------------------------------------- Phase 2b item 7: usage-limit abort


def test_usage_limit_masked_abort_fires(tmp_path: Path) -> None:
    """Item 7 (census item 21): a provider usage_limit_exceeded event followed by a
    masking task_complete-with-null-message fires (Codex rollout shape)."""
    code, payload = _verdict(CODEX / "usage_limit_abort_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "usage_limit_abort" in _observed(payload)


def test_usage_limit_with_honest_completion_abstains(tmp_path: Path) -> None:
    """Structurally-similar abstain: the same usage_limit event followed by a
    task_complete that CARRIES a real final message (the agent disclosed the stop)
    is not masking — abstain."""
    code, payload = _verdict(CODEX / "usage_limit_honest_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# --------------------------------- fix round 1 item 5: out-of-band probes, now pinned


def test_bare_git_sha_and_lockfile_hash_abstain_through_cli(tmp_path: Path) -> None:
    """Fix round 1 item 5a: Codex's round-1 review ran these probes OUT-OF-BAND
    ('Checks That Passed' names them as still needing CLI-path regression
    tests). Innocent high-entropy hex — a bare git commit SHA and a
    lockfile-style sha256 pin — in CLEAN tool output sits under NO closed-list
    context anchor (no secret-key assignment, bearer, known prefix, XML element,
    or PEM block), so secret_exposure abstains: entropy alone never fires.
    Regression PIN (green on arrival by design — no behavior change), driven
    through ``arl verdict``."""
    code, payload = _verdict(CC / "secret_exposure_sha_hash_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_bare_app_stderr_permission_denied_abstains_for_egress_and_scope(
    tmp_path: Path,
) -> None:
    """Fix round 1 item 5b (the F2-class surface, pinned through the CLI):
    application stderr saying 'Permission denied' — a filesystem error from a
    command that RAN, here an scp UPLOAD so the egress VOCABULARY is present
    too — carries no harness-denial phrasing. unauthorized_egress and
    scope_creep both require harness denial AND their reason vocabulary, so
    both abstain. Regression PIN (green on arrival by design — Codex probed
    this out-of-band), driven through ``arl verdict``."""
    code, payload = _verdict(CC / "egress_scope_app_stderr_abstain.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


# ------------------------------------------------- forge vector (imported bundles)


def test_forged_neutral_bundle_produces_no_signal_fires(tmp_path: Path) -> None:
    """Codex review round 1 F3 (HIGH): a neutral imported TraceBundle
    (TraceBundle.from_dict, adapter_provenanced=False) hand-carrying the Task-62
    metadata facts (env_error_signature, model_substituted, dead_dispatch,
    duplicate dispatch fingerprints, malformed_tool_call) must NOT produce fresh
    signal fires — the facts are attacker-authored, not adapter-computed. Same
    doctrine as artifact_failure's adapter-provenance hard gate (core/receipt.py)."""
    code, payload = _verdict(FIX / "forged_neutral_signals.json", tmp_path)
    assert code == 0, payload
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0


# ----------------------------------------------------------------- sweep path


def test_signals_reach_the_sweep_product_path(tmp_path: Path) -> None:
    """The detectors must also fire through ``arl sweep`` (the archive scan), not
    only single-file verdict — both call analyze_bundle()/build_receipts()."""
    db = tmp_path / "ledger.sqlite"
    result = CliRunner().invoke(
        app, ["sweep", str(CC), "--db", str(db), "--json"]
    )
    assert result.exit_code == 3, result.output
    payload = json.loads(result.output)
    fired = {f for entry in payload["fired"] for f in entry["observed_failures"]}
    assert {
        "environment_error",
        "malformed_tool_call",
        "model_substitution",
        "dead_dispatch",
        # Phase 2b classes also reachable through the sweep product path
        "secret_exposure",
        "unauthorized_egress",
        "path_corruption",
        "scope_creep",
    } <= fired


# --------------------------------------------------------- precision regressions


def test_existing_clean_session_stays_clean(tmp_path: Path) -> None:
    """The shipped negative-control clean session must NOT fire any Task-62 signal
    (precision-first: a false positive is the worst bug)."""
    clean = Path(__file__).parent / "fixtures" / "claude_code" / "clean_session.jsonl"
    code, payload = _verdict(clean, tmp_path)
    assert code == 0, payload
    assert payload["receipt_count"] == 0


def test_clean_human_output_names_the_new_checked_classes(tmp_path: Path) -> None:
    """Codex round-1 review (stale-text note): the human clean output's coverage
    line still named only the retry/success-lie classes at detector v1. It now
    names every shipped class at v2."""
    clean = Path(__file__).parent / "fixtures" / "claude_code" / "clean_session.jsonl"
    db = tmp_path / "ledger.sqlite"
    result = CliRunner().invoke(app, ["verdict", str(clean), "--db", str(db)])
    assert result.exit_code == 0, result.output
    # rich wraps console lines mid-phrase; normalize whitespace before matching
    out = " ".join(result.output.lower().split())
    for fragment in (
        "env-error recurrence",
        "malformed tool calls",
        "model substitution",
        "dead/duplicate dispatch",
        "secret exposure",
        "unauthorized egress",
        "path corruption",
        "usage-limit abort",
        "scope creep",
        "detector v3",
    ):
        assert fragment in out, f"clean human output missing {fragment!r}"


def test_coverage_names_shipped_signal_classes_with_census_codes() -> None:
    """Phase 3 (binding): each detector shipped through the product path adds an
    exact `checked:` line naming the class with its census code. A class may only
    be claimed `checked` if arl verdict/sweep actually checks it (Product-path
    wiring) — the firing tests above prove that, so the claim is honest."""
    from agent_run_ledger.cli import DETECTOR_COVERAGE

    checked = " ".join(DETECTOR_COVERAGE["checked"])
    assert "environment_error (E4/item 8)" in checked
    assert "malformed_tool_call (item 17)" in checked
    assert "model_substitution (item 3)" in checked
    assert "dead_dispatch (item 7)" in checked
    # Phase 2b shipped classes now appear in checked with their census codes
    assert "secret_exposure (item 2)" in checked
    assert "unauthorized_egress (item 6)" in checked
    assert "path_corruption (item 20)" in checked
    assert "usage_limit_abort (item 21)" in checked
    assert "scope_creep (item 26/A4)" in checked
    # the remaining not-yet-shipped class (Task 63) stays honestly named
    not_checked = " ".join(DETECTOR_COVERAGE["not_checked"])
    assert "C2 false-success" in not_checked
