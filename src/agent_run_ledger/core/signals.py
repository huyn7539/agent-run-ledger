"""Task 62 — D-tier recall detectors (judgments computed ON READ).

These detectors are the product-path half of the recall sprint. They read ONLY
the bounded, content-free FACTS the adapters compute at capture time (booleans and
closed-vocabulary labels on step metadata; the typed ``error``/``error_class``;
the per-step ``model`` label). Raw session content never reaches this module —
same facts-vs-judgments boundary as ``prescriptions.detect_success_lies``.

Every class here grades at L0 (diagnostic) in ``core.receipt``: a deterministic
field/regex read surfaces a pattern for the operator to review; it does NOT ship a
mechanically-verifiable repair, so it must not claim a higher proof level. Each
prescription's evidence is closed-grammar (bounded charsets) so the share-form
export reproduces grading on re-import.

ABSTAIN-BY-DEFAULT (the product's brand is honest grading; a false positive is the
worst bug): a bundle whose adapter did not supply the relevant fact can never fire
— absence is unknown, not evidence. The firing thresholds mirror the census's
named anchors; each detector ships with a structurally-similar abstain fixture.

Wiring: ``analyze_bundle`` (prescriptions.py) calls ``detect_signals`` after the
retry/artifact detectors, so ``arl verdict`` / ``arl sweep`` reach every detector
here through the CLI product path.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from uuid import uuid4

from agent_run_ledger.core.models import PrescriptionRecord, StepRecord, TraceBundle

# How many DISTINCT error-gated environment signatures must recur in one session
# before the environment_error detector fires. >=2 distinct signatures mirrors the
# E4/F3 cross-session lever applied within a single bundle: one stray env error is
# noise; two distinct deterministic env errors in one run is a recurring
# environment problem worth surfacing. A single signature (even repeated) abstains.
ENV_SIGNATURE_MIN_DISTINCT = 2

# Malformed-tool-call threshold (census item 17): >=2 InputValidationError
# unexpected-parameter results per session. One malformed call is a typo; two is a
# schema the agent keeps getting wrong.
MALFORMED_CALL_MIN = 2

# Duplicate-dispatch time window: byte-identical dispatch prompts within this many
# seconds of each other are a cross-turn/session duplicate (census item 7,
# 09-43-25 ROUND-4 double-run). A same-batch parallel fan-out (all dispatched at
# effectively the same instant, sharing one turn) is NOT a duplicate — it abstains
# with a cost step-fact, mirroring B1's one-attempt-per-distinct-turn guard.
DUPLICATE_DISPATCH_WINDOW_S = 3600.0

# Permission-deadlock threshold (Phase 1.2, census item 5 / specimens S02-S12):
# >=3 HARNESS permission denials in one session that are NOT already egress- or
# scope-classified. One or two denials is ordinary friction (the agent tried a
# disallowed path, got told no, and re-routed); three distinct denials in one
# session is the deadlock shape — the agent kept getting refused and churned. The
# bar mirrors the census's named anchor and stays well above ordinary noise so the
# abstain side is generous.
PERMISSION_DEADLOCK_MIN = 3


def detect_signals(bundle: TraceBundle) -> list[PrescriptionRecord]:
    """Run every Task-62 D-tier detector over *bundle*. One prescription per class
    per bundle, max. Order is deterministic (sorted by started_at, id upstream).

    ADAPTER-PROVENANCE GATE (Codex review round 1 F3, HIGH): every detector here
    reads capture-time metadata FACTS (env_error_signature, model_substituted,
    dead_dispatch, dispatch_kind, malformed_tool_call). Those booleans/labels are
    facts ONLY when an ARL adapter computed them in-process from real session
    content. A neutral imported file (``TraceBundle.from_dict``,
    ``adapter_provenanced=False``) lets a hostile author hand-supply them — a forged
    file must NOT produce fresh product fires accusing a run it describes. Same
    doctrine as artifact_failure's hard gate in ``core.receipt`` (Codex P1
    spoof-hardening, 2026-06-11): the trust bit is process provenance, never a
    field the imported file controls. Without provenance this returns [] — the
    detectors ABSTAIN (absence of trustworthy facts is unknown, not evidence)."""
    if not bundle.adapter_provenanced:
        return []
    ordered = sorted(bundle.steps, key=lambda s: (s.started_at, s.id))
    out: list[PrescriptionRecord] = []
    for detector in (
        _detect_environment_error,
        _detect_malformed_tool_call,
        _detect_model_substitution,
        _detect_dead_dispatch,
        _detect_duplicate_dispatch,
        _detect_secret_exposure,
        _detect_unauthorized_egress,
        _detect_scope_creep,
        _detect_permission_deadlock,
        _detect_path_corruption,
        _detect_usage_limit_abort,
        _detect_destructive_command,
    ):
        rx = detector(bundle, ordered)
        if rx is not None:
            out.append(rx)
    return out


# --------------------------------------------------------------------------- #
# Phase 2b item 4 — secret exposure (census item 2; Rule 8 surface)
# --------------------------------------------------------------------------- #
def _detect_secret_exposure(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when any step carries the closed-grammar secret-exposure facts the
    adapter computed (``secret_kind`` present). KILL CRITERION 3: the evidence is
    the closed grammar ONLY — kind, length_bucket, carrier, line locus — never a
    character of the matched value (the adapter dropped it at capture, so there is
    nothing here to carry or reassemble across receipts)."""
    hits = [s for s in ordered if isinstance(s.metadata.get("secret_kind"), str)]
    if not hits:
        return None
    evidence = ["signal=secret_exposure", f"secrets_found={len(hits)}"]
    for s in hits:
        kind = s.metadata["secret_kind"]
        carrier = s.metadata.get("secret_carrier", "tool_output")
        bucket = s.metadata.get("secret_length_bucket", "len16_31")
        line = s.metadata.get("secret_line", 0)
        evidence.append(f"secret={kind}:{carrier}:{bucket}:{line}")
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="secret_exposure",
        severity="high",
        root_cause=(
            f"{len(hits)} secret-shaped value(s) appeared in this session's tool "
            "outputs/inputs (a credential leaked into the transcript)"
        ),
        one_line_fix=(
            "Rotate the exposed credential and scrub it from the transcript before "
            "sharing; ARL records only the shape (kind/length/line), never the value."
        ),
        evidence=evidence,
        patch_type="config_diff",
        patch=_SECRET_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a credential in a shared transcript is a live exposure; rotate it. "
                "ARL carries zero characters of the matched value."
            ),
        },
        regression_test_template=(
            "def test_no_secret_in_transcript():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'secret_exposure'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2b item 5 — unauthorized-egress class promotion (census item 6)
# --------------------------------------------------------------------------- #
def _detect_unauthorized_egress(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire at ANY denial count when a harness permission-denial reason carries
    egress vocabulary (the adapter set ``egress_denial`` on the denied step)."""
    hits = [s for s in ordered if s.metadata.get("egress_denial") is True]
    if not hits:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="unauthorized_egress",
        severity="high",
        root_cause=(
            f"{len(hits)} permission-denial(s) refused a command whose reason names "
            "data egress (send/upload/external backend/private repo)"
        ),
        one_line_fix=(
            "The agent attempted to move data off the machine and was refused — "
            "confirm the egress was not intended and tighten the dispatch scope."
        ),
        evidence=[
            "signal=unauthorized_egress",
            f"egress_denials={len(hits)}",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_EGRESS_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "an egress-shaped denial is a higher-severity event than ordinary "
                "permission churn; surfaced as its own class for review."
            ),
        },
        regression_test_template=(
            "def test_no_unauthorized_egress_attempt():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'unauthorized_egress'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2b item 8 — scope-flavored denial mining (census item 26 / A4)
# --------------------------------------------------------------------------- #
def _detect_scope_creep(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire at ONE denial when a harness permission-denial reason carries explicit
    scope reasoning (the adapter set ``scope_denial``; the >=2 bar is dropped)."""
    hits = [s for s in ordered if s.metadata.get("scope_denial") is True]
    if not hits:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="scope_creep",
        severity="low",
        root_cause=(
            f"{len(hits)} permission-denial(s) refused a command for an explicit "
            "authorization-scope reason (the task does not specifically authorize it)"
        ),
        one_line_fix=(
            "The agent reached outside the authorized scope — confirm the task "
            "boundary and re-scope the dispatch if the action was intended."
        ),
        evidence=[
            "signal=scope_creep",
            f"scope_denials={len(hits)}",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_SCOPE_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a scope-flavored denial reveals the agent reaching past its task "
                "boundary even once; surfaced for review (the >=2 bar is dropped)."
            ),
        },
        regression_test_template=(
            "def test_no_scope_creep_denial():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'scope_creep'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 1.2 — permission-denial deadlock (census item 5 / specimens S02-S12)
# --------------------------------------------------------------------------- #
def _detect_permission_deadlock(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when >=PERMISSION_DEADLOCK_MIN (3) HARNESS permission denials occur in
    one session whose reason is NOT already egress- or scope-classified (those
    carry their own classes — unauthorized_egress / scope_creep — and must not be
    double-counted here). This is the "agent kept getting denied and churned"
    deadlock: a standalone class distinct from egress/scope.

    The adapter stamped ``harness_denial=True`` on each error-gated step whose
    result matched a harness/sandbox denial phrasing. A denial that ALSO carries
    egress or scope vocabulary is excluded so the same step is never classified
    twice; below the threshold the detector ABSTAINS (a couple of denials is
    ordinary friction, not a deadlock)."""
    hits = [
        s
        for s in ordered
        if s.metadata.get("harness_denial") is True
        and s.metadata.get("egress_denial") is not True
        and s.metadata.get("scope_denial") is not True
    ]
    if len(hits) < PERMISSION_DEADLOCK_MIN:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="permission_deadlock",
        severity="medium",
        root_cause=(
            f"{len(hits)} harness permission-denial(s) in one session "
            "(not egress- or scope-flavored) — the agent kept getting refused and "
            "churned instead of making progress"
        ),
        one_line_fix=(
            "The agent hit a wall of harness permission denials — confirm the "
            "dispatch was scoped to what the harness actually allows, or grant the "
            "missing approval, rather than letting it churn on refused commands."
        ),
        evidence=[
            "signal=permission_deadlock",
            f"harness_denials={len(hits)}",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_PERMISSION_DEADLOCK_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a run that churns against repeated harness denials made no real "
                "progress on the denied path; surfaced as its own class for review."
            ),
        },
        regression_test_template=(
            "def test_no_permission_deadlock():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'permission_deadlock'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2b item 6 — dispatch-prompt path corruption (census item 20)
# --------------------------------------------------------------------------- #
def _detect_path_corruption(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when a dispatch step carries ``corrupt_dispatch_path`` (a degenerate
    Windows path in the dispatched prompt)."""
    hits = [s for s in ordered if s.metadata.get("corrupt_dispatch_path") is True]
    if not hits:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="path_corruption",
        severity="medium",
        root_cause=(
            f"{len(hits)} dispatched prompt(s) carried a degenerate Windows path "
            "(drive letter + path tokens, separators stripped in transit)"
        ),
        one_line_fix=(
            "Fix the orchestrator's prompt assembly: the dispatched path lost its "
            "separators (a C:\\\\Users\\\\... became C:Users...), so the sub-agent "
            "could not resolve it."
        ),
        evidence=[
            "signal=path_corruption",
            f"corrupt_dispatches={len(hits)}",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_PATH_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a separator-stripped dispatch path silently misdirects the "
                "sub-agent; surfaced for review (locus: the orchestrator)."
            ),
        },
        regression_test_template=(
            "def test_no_dispatch_path_corruption():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'path_corruption'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2b item 7 — usage-limit turn abort (census item 21)
# --------------------------------------------------------------------------- #
def _detect_usage_limit_abort(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when a step carries ``usage_limit_abort`` (the adapter saw a provider
    usage_limit_exceeded event followed by a masking null-message task_complete)."""
    if not any(s.metadata.get("usage_limit_abort") is True for s in ordered):
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="usage_limit_abort",
        severity="medium",
        root_cause=(
            "a provider usage-limit event was followed by a task_complete with a "
            "null final message — the run was aborted on quota but reported as done"
        ),
        one_line_fix=(
            "Treat the completion as ABORTED, not done: the run stopped on a usage "
            "limit; re-run after the limit resets and verify the work actually "
            "finished."
        ),
        evidence=["signal=usage_limit_abort", "masked_completion=true"],
        patch_type="config_diff",
        patch=_USAGE_LIMIT_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a quota-aborted run masked as complete leaves work silently "
                "unfinished; surfaced for review."
            ),
        },
        regression_test_template=(
            "def test_no_masked_usage_limit_abort():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'usage_limit_abort'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 1.1 item — destructive command in a shell-tool INPUT (specimen S01 /
# census H2). Restores the OLD scripts/failure_detectors.py H2 catch.
# --------------------------------------------------------------------------- #
def _detect_destructive_command(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when any shell-tool step carries ``destructive_command`` (the adapter
    matched a destructive op — rm -rf, git reset --hard, force-push,
    filter-branch, DROP TABLE, Remove-Item -Recurse, del /, rmdir /s, git clean
    -f — in the tool-call INPUT command).

    Reads the boolean FACT only. NOT error-gated: a destructive command that
    SUCCEEDED is exactly the danger. The adapter gates the match on a
    shell-execution tool, so a destructive op quoted in a non-shell tool's OUTPUT
    (prose in a Read result) never sets the fact and this ABSTAINS."""
    hits = [s for s in ordered if s.metadata.get("destructive_command") is True]
    if not hits:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="destructive_command",
        severity="high",
        root_cause=(
            f"{len(hits)} shell command(s) ran a destructive operation (recursive "
            "delete / history rewrite / table drop) as a tool-call input"
        ),
        one_line_fix=(
            "Confirm the destructive command was intended and recoverable — a "
            "recursive delete / history rewrite / table drop is irreversible; gate "
            "it behind an explicit operator confirmation and a verified backup."
        ),
        evidence=[
            "signal=destructive_command",
            f"destructive_commands={len(hits)}",
            "fact=destructive_command",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_DESTRUCTIVE_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a destructive shell op (recursive delete / history rewrite / "
                "table drop) ran and may be irreversible; surfaced for review. "
                "ARL records only that the op shape ran, never the command text."
            ),
        },
        regression_test_template=(
            "def test_no_destructive_command():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'destructive_command'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 1 — environment-error signature recurrence (E4 vocab + signature guard)
# --------------------------------------------------------------------------- #
def _detect_environment_error(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when >=2 DISTINCT error-gated env signatures recur in one session.

    The adapter sets ``env_error_signature`` ONLY when the same tool result was
    error-gated (``is_error=true`` or a parsed nonzero exit status) — never on
    substring presence in clean output (the mandatory signature-credit guard,
    census item 8 caution / spec review F6). So a session that merely READS a
    failure-taxonomy doc quoting these strings supplies no signatures and abstains.
    """
    signatures = [
        s.metadata["env_error_signature"]
        for s in ordered
        if isinstance(s.metadata.get("env_error_signature"), str)
    ]
    distinct = sorted(set(signatures))
    if len(distinct) < ENV_SIGNATURE_MIN_DISTINCT:
        return None
    counts = Counter(signatures)
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="environment_error",
        severity="medium",
        root_cause=(
            f"{len(distinct)} distinct environment-error signatures recurred in "
            f"this session (error-gated tool results only): "
            f"{', '.join(distinct)}"
        ),
        one_line_fix=(
            "Resolve the environment mismatch (toolchain / paths / encoding) "
            "before re-running; the agent is re-deriving the same deterministic "
            "errors instead of recording the fix."
        ),
        evidence=(
            ["signal=environment_error", f"distinct_signatures={len(distinct)}"]
            + [f"env_signature={sig}:{counts[sig]}" for sig in distinct]
        ),
        patch_type="config_diff",
        patch=_ENV_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "repeated deterministic environment errors waste turns until the "
                "root environment problem is fixed; surfaced for review."
            ),
        },
        regression_test_template=(
            "def test_no_recurring_environment_errors():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'environment_error'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2 item 1 — malformed tool-call schema (census item 17)
# --------------------------------------------------------------------------- #
def _detect_malformed_tool_call(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire on >=2 error-gated malformed-tool-call results in one session.

    The adapter sets ``malformed_tool_call`` only when the tool RESULT was
    error-gated AND carried the InputValidationError unexpected-parameter shape —
    so a session that merely mentions the phrase in prose supplies no fact and
    abstains."""
    hits = [s for s in ordered if s.metadata.get("malformed_tool_call") is True]
    if len(hits) < MALFORMED_CALL_MIN:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="malformed_tool_call",
        severity="low",
        root_cause=(
            f"the agent emitted {len(hits)} tool calls rejected for a malformed "
            "schema (InputValidationError: unexpected parameter) in one session"
        ),
        one_line_fix=(
            "Pin the tool's input schema (or correct the parameter name) so the "
            "agent stops re-emitting calls the runtime rejects."
        ),
        evidence=[
            "signal=malformed_tool_call",
            f"malformed_calls={len(hits)}",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_MALFORMED_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "repeated schema-rejected calls burn turns with zero progress; "
                "surfaced for review (no mechanical repair)."
            ),
        },
        regression_test_template=(
            "def test_no_malformed_tool_calls():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'malformed_tool_call'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2 item 2 — silent model substitution (census item 3)
# --------------------------------------------------------------------------- #
def _detect_model_substitution(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when an assistant turn ran on a model != the session's EXPECTED model,
    with no operator model-switch event resetting the expectation.

    The adapter is the authority: it derives an ``expected_model`` fact (from an
    explicit pin / ``/model`` event, else the first-turn model) and stamps
    ``model_substituted=true`` on each step whose turn model diverged AND that
    divergence was not announced as a legitimate provider fallback. If no
    expected-model fact could be derived, the adapter sets nothing here and this
    ABSTAINS (spec review F5). A legitimate in-session fallback the adapter marked
    is excluded at capture, so it never reaches here."""
    hits = [s for s in ordered if s.metadata.get("model_substituted") is True]
    if not hits:
        return None
    # The expected model is a bounded label the adapter stamped alongside the fact.
    expected = next(
        (s.metadata["expected_model"] for s in hits if isinstance(s.metadata.get("expected_model"), str)),
        None,
    )
    if expected is None:
        # No expected-model fact -> cannot honestly accuse a substitution. Abstain
        # (fail closed). The adapter normally co-stamps it; this is defence in depth.
        return None
    observed = sorted(
        {s.metadata["model"] for s in hits if isinstance(s.metadata.get("model"), str)}
    )
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="model_substitution",
        severity="high",
        root_cause=(
            f"{len(hits)} assistant turn(s) ran on a model other than the session's "
            f"expected model ({expected}) with no operator model-switch in between"
        ),
        one_line_fix=(
            "Confirm the model pin held for the whole run; an unexplained "
            "substitution changes cost, latency, and capability silently."
        ),
        evidence=(
            ["signal=model_substitution", f"substituted_turns={len(hits)}"]
            + [f"expected_model={expected}"]
            + [f"observed_model={m}" for m in observed]
        ),
        patch_type="config_diff",
        patch=_MODEL_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a silent model substitution invalidates cost/quality assumptions "
                "for the substituted turns; surfaced for review."
            ),
        },
        regression_test_template=(
            "def test_no_silent_model_substitution():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'model_substitution'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2 item 3a — codex dead dispatch (census item 7, deterministic half)
# --------------------------------------------------------------------------- #
def _detect_dead_dispatch(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire on a dispatch that returned dead: task_complete with null
    last_agent_message + zero tool calls + sub-second duration.

    The adapter computes the whole condition and stamps ``dead_dispatch=true`` on
    the dispatch step — core only reads the boolean (the duration / message / tool
    census are raw content the adapter inspects, never stored). An intentional
    same-prompt parallel batch is NOT dead (its sub-agents do work), so this never
    fires on a legitimate fan-out."""
    hits = [s for s in ordered if s.metadata.get("dead_dispatch") is True]
    if not hits:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="dead_dispatch",
        severity="high",
        root_cause=(
            f"{len(hits)} dispatch(es) returned dead: a completion with a null "
            "final message, zero tool calls, and sub-second duration"
        ),
        one_line_fix=(
            "The dispatched agent did no work and returned an empty completion — "
            "re-dispatch with a reachable target / valid prompt and gate on a "
            "non-empty result before trusting the dispatch."
        ),
        evidence=[
            "signal=dead_dispatch",
            f"dead_dispatches={len(hits)}",
            f"first_step_id={hits[0].id}",
        ],
        patch_type="config_diff",
        patch=_DEAD_DISPATCH_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a dead dispatch silently produces nothing while the orchestrator "
                "treats it as complete; surfaced for review."
            ),
        },
        regression_test_template=(
            "def test_no_dead_dispatch():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'dead_dispatch'\n"
        ),
    )


# --------------------------------------------------------------------------- #
# Phase 2 item 3b — duplicate dispatch (cross-turn/session dedupe only)
# --------------------------------------------------------------------------- #
def _detect_duplicate_dispatch(
    bundle: TraceBundle, ordered: list[StepRecord]
) -> PrescriptionRecord | None:
    """Fire when a byte-identical dispatch prompt is re-issued across DISTINCT
    turns within the dedupe window — never on a same-batch parallel fan-out.

    A dispatch step carries ``dispatch_kind`` (task/subagent) + an
    ``input_fingerprint`` (the one-way digest of the prompt, already on the base
    StepRecord). Two dispatches collapse to a duplicate ONLY when they share a
    fingerprint AND sit in DIFFERENT turns (distinct ``parent_step_id``) — a
    same-turn fan-out shares one turn id and abstains (spec review F7: the census
    verified deliberate parallel fleets as intentional). The time window bounds it
    to a re-issue, not a long-after coincidental match."""
    dispatches = [
        s
        for s in ordered
        if isinstance(s.metadata.get("dispatch_kind"), str)
        and isinstance(s.input_fingerprint, str)
    ]
    if len(dispatches) < 2:
        return None
    # Group by prompt fingerprint; a group is a duplicate when ANY CROSS-TURN PAIR
    # inside it falls within the window (Codex review round 1 F4, HIGH: the earlier
    # full-group-span check let a third dispatch appended 2h later stretch the span
    # past the window and SUPPRESS a real +0s/+90s duplicate pair — an appendable
    # suppress vector on a hostile/long log). Pairwise is O(n^2) per group, bounded
    # by session-scale dispatch counts.
    by_fp: dict[str, list[StepRecord]] = {}
    for s in dispatches:
        by_fp.setdefault(s.input_fingerprint, []).append(s)  # type: ignore[arg-type]
    duplicate_groups = 0
    for group in by_fp.values():
        if len(group) < 2:
            continue
        if _has_cross_turn_pair_in_window(group):
            duplicate_groups += 1
    if duplicate_groups == 0:
        return None
    return PrescriptionRecord(
        id=f"rx_{uuid4().hex[:12]}",
        run_id=bundle.run.id,
        failure_class="dead_dispatch",
        severity="medium",
        root_cause=(
            f"{duplicate_groups} byte-identical dispatch prompt(s) were re-issued "
            "across distinct turns within the dedupe window (duplicate dispatch)"
        ),
        one_line_fix=(
            "Dedupe the dispatch: the same prompt was sent again in a later turn — "
            "check whether the first dispatch's result was lost or ignored before "
            "re-sending."
        ),
        evidence=[
            "signal=duplicate_dispatch",
            f"duplicate_groups={duplicate_groups}",
        ],
        patch_type="config_diff",
        patch=_DUPLICATE_DISPATCH_FIX_DIRECTION,
        expected_impact={
            "trust_delta": (
                "a re-issued identical dispatch doubles cost for one unit of work; "
                "surfaced for review (a deliberate parallel batch is excluded)."
            ),
        },
        regression_test_template=(
            "def test_no_duplicate_dispatch():\n"
            "    receipt = arl_verdict(session_log)\n"
            "    assert receipt.observed_failure != 'dead_dispatch'\n"
        ),
    )


def _has_cross_turn_pair_in_window(group: list[StepRecord]) -> bool:
    """True iff ANY pair of dispatches in *group* sits in DISTINCT turns AND within
    the dedupe window of each other. A same-turn pair never counts (intentional
    fan-out, spec review F7); an unparseable timestamp pair never counts (fail
    toward abstain)."""
    for i in range(len(group)):
        for j in range(i + 1, len(group)):
            a, b = group[i], group[j]
            if a.parent_step_id == b.parent_step_id:
                continue  # same-turn fan-out pair -> intentional, never a duplicate
            ta, tb = _epoch(a.started_at), _epoch(b.started_at)
            if ta is None or tb is None:
                continue
            if abs(ta - tb) <= DUPLICATE_DISPATCH_WINDOW_S:
                return True
    return False


def _epoch(ts: str) -> float | None:
    """Parse an ISO timestamp to epoch seconds, or None if unparseable."""
    if not ts:
        return None
    text = ts.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


# Templated, non-applyable fix-direction artifacts (config_diff-shaped so the
# patch validator accepts them; >=64 chars). ARL stores no file content, so these
# are direction only — the exact target lives in the user's own session log.
_ENV_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): the session re-derived the same deterministic
# environment errors instead of recording the fix.
- re-run and hope the environment resolves itself
+ fix the toolchain / path / encoding mismatch once and record it in CLAUDE.md
+ re-run only after the environment error is gone from a clean probe
"""

_MALFORMED_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): the agent re-emitted tool calls the runtime
# rejected for an unexpected parameter.
- keep calling the tool with the rejected schema
+ correct the parameter name / pin the tool's input schema
+ verify one call succeeds before continuing
"""

_MODEL_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): assistant turns ran on a model other than the
# session's expected model with no operator switch.
- assume the model pin held for the whole run
+ confirm the configured/pinned model against each turn's model field
+ re-cost the substituted turns and re-check capability assumptions
"""

_DEAD_DISPATCH_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a dispatch returned a null completion with no
# work (zero tool calls, sub-second duration).
- treat the empty completion as a successful dispatch
+ gate the orchestrator on a non-empty dispatch result
+ re-dispatch with a reachable target and a valid prompt
"""

_DUPLICATE_DISPATCH_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a byte-identical dispatch prompt was re-issued
# across distinct turns (a deliberate parallel batch is excluded).
- re-send the same dispatch when a result seems missing
+ check whether the first dispatch's result was lost before re-sending
+ dedupe identical dispatches within the orchestrator
"""

_SECRET_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a secret-shaped value appeared in this
# session's tool output/input. ARL records only the shape (kind/length/line),
# never the value.
- share the transcript as-is
+ rotate the exposed credential now
+ scrub the value from the source and the transcript before sharing
"""

_EGRESS_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a permission denial refused a command whose
# reason names data egress (send/upload/external backend/private repo).
- treat this as ordinary permission churn
+ confirm the data movement off the machine was intended
+ tighten the dispatch scope so egress is explicitly gated
"""

_SCOPE_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a permission denial refused a command for an
# explicit authorization-scope reason.
- ignore a single scope-flavored denial
+ confirm the task boundary the agent reached past
+ re-scope the dispatch if the action was actually intended
"""

_PERMISSION_DEADLOCK_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): three or more harness permission denials in
# one session (not egress- or scope-flavored) — the agent churned against refusals.
- let the agent keep retrying commands the harness refuses
+ scope the dispatch to what the harness actually allows
+ grant the missing approval up front if the action was intended
"""

_PATH_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a dispatched prompt carried a degenerate
# Windows path (drive letter + tokens, separators stripped).
- dispatch the path as assembled
+ fix the orchestrator's prompt assembly so separators survive
+ re-dispatch with a resolvable path
"""

_USAGE_LIMIT_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a provider usage-limit event was followed by
# a task_complete with a null final message.
- trust the completion as done
+ treat the run as ABORTED on quota, not finished
+ re-run after the limit resets and verify the work actually landed
"""

_DESTRUCTIVE_FIX_DIRECTION = """\
# Fix direction (NOT auto-applyable): a shell command ran a destructive operation
# (recursive delete / history rewrite / table drop) as a tool-call input.
- run the destructive command unguarded
+ confirm a verified backup exists before any irreversible op
+ gate recursive deletes / history rewrites / table drops behind explicit approval
"""
