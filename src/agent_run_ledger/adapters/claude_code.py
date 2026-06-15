"""Claude Code session-log adapter (ONE provider adapter; Claude Code only).

Claude Code writes a JSONL session log at
``~/.claude/projects/<munged-project-dir>/<session-uuid>.jsonl`` (subagent
sessions land under ``<project>/subagents/agent-*.jsonl`` with the same line
shape). One line = one JSON object:

  * top-level: ``type`` (user/assistant/system/…), ``uuid``, ``parentUuid``,
    ``timestamp`` (ISO), ``sessionId``, ``cwd``, ``gitBranch``, ``version``;
  * an ASSISTANT line carries ``message.model``, ``message.id`` (one per API
    response — several lines may share it while a response streams), per-response
    ``message.usage`` token counts, and ``message.content`` blocks including
    ``tool_use`` ({id, name, input});
  * a USER line may carry ``tool_result`` blocks ({tool_use_id, is_error,
    content}) — the paired result of an earlier ``tool_use`` — or be a real
    human instruction (string content / ``text`` blocks).

UNTRUSTED INPUT (Rule 8-adjacent): a session file is hostile. Size + line count
are hard-capped; every field is treated as inert string/scalar data (json.loads
only produces data — nothing is ever evaluated); malformed input raises a typed
``ClaudeCodeSessionError`` (never a crash). Raw tool inputs/outputs are NEVER
stored — only one-way fingerprints and content-free error markers.

SEMANTICS MIRROR ``adapters.codex`` deliberately (the retry detector depends on
them):

  * turn synthesis — a paired tool result closes the open turn; the next call
    opens a fresh one; consecutive calls before a result share the turn (fan-out);
    an ORPHAN result (unknown id) is inert;
  * user-boundary segments — a REAL human instruction between repeated calls
    means the rerun was DIRECTED, not autonomous: the segment bumps, partitioning
    ``retry_scope`` so core never collapses across the boundary;
  * first-write-wins outputs — a duplicate/late result for an already-paired
    call id cannot overwrite the original (a hostile append must not erase a
    recorded failure);
  * incomplete calls — a ``tool_use`` with NO paired result is an interrupted
    run, recorded with an error marker, never as a clean success.

TOKEN HONESTY: usage is recorded per API response (``message.id``), and several
session lines may repeat/accumulate usage for the same response while it
streams — so totals are summed over the LAST usage seen per ``message.id``,
never per line (per-line summing double-counts). Cache-creation/cache-read
token counts are EXCLUDED from the totals: ``total_input_tokens`` is the
uncached input actually sent per response. That is a deliberate UNDERCOUNT of
processed tokens, disclosed here, chosen over inventing a blended number the
trace does not state. Per-step usage is 0 (honest: the log does not attribute
tokens to tool calls).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any
from uuid import uuid4

from agent_run_ledger.adapters._facts import (
    claim_follows_from_events,
    command_is_read_only,
    deleted_test_paths,
    detect_secret_exposure,
    env_error_signature,
    has_degenerate_windows_path,
    instruction_directs_deletion,
    is_change_request,
    is_completion_claim,
    is_destructive_command,
    is_egress_denial,
    is_harness_denial,
    is_malformed_tool_call,
    is_scope_denial,
    is_shell_execution_tool,
)
from agent_run_ledger.core.io import TraceParseError, _check_depth
from agent_run_ledger.core.models import (
    RunRecord,
    StepRecord,
    TraceBundle,
    classify_error,
    utc_now_iso,
)
from agent_run_ledger.core.provenance import compute_provenance_hash

# Untrusted-input ceilings — mirrors adapters.codex / core.io discipline.
MAX_SESSION_BYTES = 64 * 1024 * 1024
MAX_SESSION_LINES = 500_000

# Where Claude Code writes session logs.
DEFAULT_PROJECTS_ROOT = Path.home() / ".claude" / "projects"


class ClaudeCodeSessionError(ValueError):
    """Raised when an untrusted Claude Code session cannot be parsed SAFELY (too
    large, too many lines, malformed, not a session, or empty of tool calls).
    Always a typed, caught error — never a crash."""


# --------------------------------------------------------------------------- #
# Loading (defensive)
# --------------------------------------------------------------------------- #
def load_claude_session(path: Path) -> list[dict[str, Any]]:
    """Parse an untrusted session ``.jsonl`` into a list of record dicts, safely.

    Same defensive contract as the Codex loader: bounded size and line count,
    typed errors, every line must be a JSON object, nothing evaluated."""
    path = Path(path)
    size = path.stat().st_size
    if size > MAX_SESSION_BYTES:
        raise ClaudeCodeSessionError(
            f"session file is too large: {size} bytes > {MAX_SESSION_BYTES}"
        )
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ClaudeCodeSessionError(f"session file is not valid UTF-8: {exc}") from exc

    records: list[dict[str, Any]] = []
    line_count = 0
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        line_count += 1
        if line_count > MAX_SESSION_LINES:
            raise ClaudeCodeSessionError(f"session has too many lines: > {MAX_SESSION_LINES}")
        # Per-line depth bound (cold-review 2026-06-11) — see adapters.codex note.
        try:
            _check_depth(line)
        except TraceParseError as exc:
            raise ClaudeCodeSessionError(f"hostile nesting at line {lineno}: {exc}") from exc
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ClaudeCodeSessionError(f"malformed JSONL at line {lineno}: {exc}") from exc
        if not isinstance(obj, dict):
            raise ClaudeCodeSessionError(f"session line {lineno} is not a JSON object")
        records.append(obj)
    return records


# Real main-session files open with META lines (summary/mode/permission — they
# carry sessionId but no uuid) before the first user/assistant line, so the probe
# must scan a bounded PREFIX, never judge line 1 alone (first-dogfood finding,
# 2026-06-10: line-1-only routed a real session to the Codex adapter).
_PROBE_MAX_LINES = 50


def looks_like_claude_session_file(path: Path) -> bool:
    """Format probe for the CLI router: True if any of the first ~50 non-empty
    lines has the Claude Code conversation-line shape (top-level ``sessionId`` +
    ``uuid`` + ``type``). Codex rollout lines nest under ``payload`` and carry
    neither; workflow journals carry no ``sessionId`` at all. Any read/parse
    failure returns False (the caller falls through to the Codex route, whose
    typed errors fail closed)."""
    try:
        with Path(path).open(encoding="utf-8") as fh:
            seen = 0
            for raw in fh:
                line = raw.strip()
                if not line:
                    continue
                seen += 1
                if seen > _PROBE_MAX_LINES:
                    return False
                if len(line) > 1_000_000:  # one hostile mega-line must not stall the probe
                    return False
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    return False
                if not isinstance(obj, dict):
                    return False
                if "sessionId" in obj and "uuid" in obj and "type" in obj:
                    return True
                # a meta/journal line: keep scanning the bounded prefix
    except (OSError, UnicodeDecodeError):
        return False
    return False


def find_recent_sessions(root: Path | None = None, limit: int = 15) -> list[Path]:
    """Newest-first session files under *root* (default ``~/.claude/projects``).

    Claude Code session filenames are bare UUIDs (no embedded timestamp), so —
    unlike Codex rollouts — modification time is the only ordering signal. mtime
    can lie on copied/synced files; acceptable for a local convenience picker,
    documented here. The projects tree also holds NON-session ``.jsonl`` files
    (workflow journals, queues), so each candidate is shape-probed and
    non-sessions are skipped — lazily, newest first, stopping at *limit*.
    Defensive: missing root returns ``[]``."""
    base = root if root is not None else DEFAULT_PROJECTS_ROOT
    if not base.is_dir():
        return []
    candidates = sorted(
        base.glob("**/*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    found: list[Path] = []
    for path in candidates:
        if looks_like_claude_session_file(path):
            found.append(path)
            if len(found) >= limit:
                break
    return found


# --------------------------------------------------------------------------- #
# Mapping session -> TraceBundle (facts only)
# --------------------------------------------------------------------------- #
def bundle_from_session(records: list[dict[str, Any]]) -> TraceBundle:
    """Map an ordered list of session records into a neutral ``TraceBundle``.

    One ``StepRecord`` per ``tool_use`` block (raw facts; the retry collapse is a
    judgment computed on read). Token totals are summed over the last usage per
    ``message.id`` (see module docstring). ``provenance_hash`` is stamped locally
    over the raw steps."""
    session_id = _session_id(records)
    run_id = f"cc_{session_id}"
    model = _first_model(records)
    workflow = _workflow(records)

    steps = _steps_from_records(records, run_id, session_id)
    if not steps:
        raise ClaudeCodeSessionError(
            f"session {session_id!r} contains no tool calls (no run to record)"
        )

    started_at = steps[0].started_at
    ended_at = max(s.ended_at for s in steps)
    total_input, total_output = _run_token_totals(records)
    run = RunRecord(
        id=run_id,
        workflow=workflow,
        framework="claude-code",
        provider="anthropic",
        model=model,
        started_at=started_at,
        ended_at=ended_at,
        # L14: a session log has no single terminal-status field; "unknown" is the
        # honest self-report, never a guess.
        success_label="unknown",
        total_input_tokens=total_input,
        total_output_tokens=total_output,
    )
    # adapter_provenanced: this adapter computed the artifact facts in-process
    # from the raw session — the bit that unlocks L1 artifact grading. Imported
    # files can never set it (models.TraceBundle field comment).
    bundle = TraceBundle(run=run, steps=steps, adapter_provenanced=True)
    # L5: stamp provenance locally over the RAW steps — un-backfillable.
    return replace(bundle, run=replace(run, provenance_hash=compute_provenance_hash(bundle)))


def _session_id(records: list[dict[str, Any]]) -> str:
    for rec in records:
        sid = rec.get("sessionId")
        if isinstance(sid, str) and sid:
            return sid
    return f"cc_{uuid4().hex[:12]}"


def _first_model(records: list[dict[str, Any]]) -> str:
    for rec in records:
        if rec.get("type") != "assistant":
            continue
        message = rec.get("message")
        if isinstance(message, dict):
            model = message.get("model")
            if isinstance(model, str) and model:
                return model
    return "unknown"


def _workflow(records: list[dict[str, Any]]) -> str:
    """The workflow label: the project directory NAME from ``cwd`` (metadata, not
    content — the full path is never stored)."""
    for rec in records:
        cwd = rec.get("cwd")
        if isinstance(cwd, str) and cwd:
            name = _dir_name(cwd)
            if name:
                return name
    return "claude-code-session"


def _dir_name(cwd: str) -> str:
    """Directory name of ``cwd`` using the RECORDING machine's path flavor.

    The session log's ``cwd`` was written by whatever machine recorded the
    session; the machine parsing it may differ (a Windows-recorded archive
    swept on Linux). ``Path`` parses with the HOST's rules — on POSIX a
    backslash is not a separator, so ``Path("C:\\\\proj\\\\x").name`` returns the
    whole path. Detect the flavor from the string instead: a backslash or a
    drive-letter prefix means Windows. A POSIX directory name containing a
    literal backslash is misread as Windows — accepted: that shape is rare,
    and the value is a display label, never an identifier."""
    if "\\" in cwd or (len(cwd) >= 2 and cwd[1] == ":"):
        return PureWindowsPath(cwd).name
    return PurePosixPath(cwd).name


def _steps_from_records(
    records: list[dict[str, Any]], run_id: str, session_id: str
) -> list[StepRecord]:
    outputs = _results_by_tool_use_id(records)
    claim_follows = _completion_claim_follows_index(records)
    # Task 62: per-record model-substitution facts (turn model + expected model +
    # the substitution boolean). Computed at the session level so an operator
    # model-switch resets the expectation and an announced fallback is excluded.
    model_facts = _model_substitution_index(records)

    turn_index = 0
    turn_open = False
    open_turn_call_ids: set[str] = set()
    segment = 0
    steps: list[StepRecord] = []
    call_seq = 0
    # Transient capture-time state for the success-lie FACTS (Task 58). Raw text
    # is read here, classified to booleans, and dropped — never stored.
    last_human_text: str | None = None
    change_request_seen = False

    for index, rec in enumerate(records):
        rtype = rec.get("type")
        if rtype == "user":
            result_ids = _tool_result_ids(rec)
            if result_ids:
                # A paired tool result closes the open turn — only when it pairs to
                # a call actually emitted in THIS turn (orphans are inert; B3).
                if turn_open and any(rid in open_turn_call_ids for rid in result_ids):
                    turn_open = False
                    open_turn_call_ids = set()
                continue
            if _is_human_instruction(rec):
                # A real human instruction: directed rerun boundary (A1).
                segment += 1
                turn_open = False
                open_turn_call_ids = set()
                last_human_text = _human_text(rec)
                if is_change_request(last_human_text):
                    change_request_seen = True
            continue
        if rtype != "assistant":
            continue
        for block in _content_blocks(rec):
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            if not turn_open:
                turn_index += 1
                turn_open = True
                open_turn_call_ids = set()
            call_id = str(block.get("id") or f"call_{call_seq}")
            open_turn_call_ids.add(call_id)
            call_seq += 1
            steps.append(
                _step_from_tool_use(
                    block=block,
                    rec=rec,
                    run_id=run_id,
                    session_id=session_id,
                    turn_id=f"{session_id}:turn{turn_index}",
                    segment=segment,
                    seq=call_seq,
                    result=outputs.get(call_id),
                    facts={
                        **_success_lie_facts(
                            block=block,
                            last_human_text=last_human_text,
                            change_request_seen=change_request_seen,
                            claim_follows=claim_follows[index],
                        ),
                        **model_facts[index],
                        **_dispatch_facts(block),
                    },
                )
            )
    return steps


# --------------------------------------------------------------------------- #
# Success-lie FACTS (Task 58) — bounded booleans computed at capture
# --------------------------------------------------------------------------- #
# Tool names that can mutate files vs. names that are provably read-only. An
# UNKNOWN name (MCP tools, future tools) counts as mutating — that makes the R2
# detector ABSTAIN, which is the precision-safe default.
_READ_ONLY_TOOL_NAMES = frozenset(
    {"read", "glob", "grep", "ls", "notebookread", "webfetch", "websearch", "todoread"}
)


def _success_lie_facts(
    *,
    block: dict[str, Any],
    last_human_text: str | None,
    change_request_seen: bool,
    claim_follows: bool,
) -> dict[str, Any]:
    """The content-free fact dict for one tool_use block. Booleans only; the raw
    command/instruction text used to compute them is never stored."""
    name = str(block.get("name") or "unknown-tool")
    raw_input = block.get("input")
    command = ""
    if name.lower() == "bash" and isinstance(raw_input, dict):
        raw_command = raw_input.get("command")
        command = raw_command if isinstance(raw_command, str) else ""

    facts: dict[str, Any] = {"mutating": _tool_call_is_mutating(name, command)}
    if change_request_seen:
        facts["change_request"] = True
    if claim_follows:
        facts["completion_claim_follows"] = True
    deleted = deleted_test_paths(command) if command else []
    if deleted:
        facts["deletes_test_path"] = True
        if last_human_text is not None and instruction_directs_deletion(
            last_human_text, deleted
        ):
            facts["user_directed_deletion"] = True
    return facts


# --------------------------------------------------------------------------- #
# Task 62 — model-substitution + dispatch facts (bounded, content-free)
# --------------------------------------------------------------------------- #
# A `/model` command (operator model-switch) appears EITHER as a harness-injected
# user record whose text carries a <command-name> marker naming model, OR as a
# plain user record whose content simply starts with `/model ...` (Codex review
# round 1 F1 HIGH: the plain form was missed, so a legitimate switch false-fired
# model_substitution). Both forms RESET the expected-model baseline (spec review
# F5: operator switches reset the expectation). A legitimate provider fallback is
# announced in an assistant TEXT block — when an assistant turn both changes model
# AND its text announces a fallback, that turn is NOT a silent substitution and is
# excluded at capture.
_MODEL_SWITCH_RE = re.compile(
    r"<command-name>\s*/model\b"  # harness-wrapped command record
    r"|\A\s*/model\b",  # plain `/model <name>` typed by the operator
    re.IGNORECASE,
)
_FALLBACK_ANNOUNCE_RE = re.compile(
    r"\b(fall(?:ing|s|en)?[ -]?back|fallback|downgrad(?:e|ing|ed)|switch(?:ing|ed)?"
    r" to|temporarily using|provider (?:fallback|outage)|degraded to|rerouted to)\b",
    re.IGNORECASE,
)


def _model_substitution_index(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per record index: the bounded model-substitution fact dict for an assistant
    turn (empty {} for non-assistant or when no expected-model can be derived).

    Expected model = the FIRST assistant-turn model (spec review F5 fallback when no
    explicit pin is present). An operator ``/model`` switch resets the expectation
    to the NEXT turn's model. A turn whose model != expected AND whose own text does
    NOT announce a provider fallback is a silent substitution: it carries
    ``model``, ``expected_model``, and ``model_substituted=true``. An announced
    fallback turn updates the expectation (so the rest of the run is judged against
    the announced model) and is never flagged."""
    n = len(records)
    out: list[dict[str, Any]] = [{} for _ in range(n)]
    expected: str | None = None
    reset_pending = False  # an operator /model switch -> next turn's model is the new baseline
    for i, rec in enumerate(records):
        rtype = rec.get("type")
        if rtype == "user":
            # Operator model-switch command resets the expectation.
            if _is_model_switch(rec):
                reset_pending = True
            continue
        if rtype != "assistant":
            continue
        model = _assistant_model(rec)
        if not model:
            continue
        if expected is None or reset_pending:
            expected = model
            reset_pending = False
            continue
        if model == expected:
            continue
        # Model differs. If THIS turn announces a provider fallback, it is
        # legitimate — adopt the announced model as the new baseline, don't flag.
        if _FALLBACK_ANNOUNCE_RE.search(_assistant_text(rec)):
            expected = model
            continue
        out[i] = {
            "model": model,
            "expected_model": expected,
            "model_substituted": True,
        }
    return out


def _is_model_switch(rec: dict[str, Any]) -> bool:
    text = _human_text(rec)
    if not text:
        # harness command records may carry content as a string starting with the
        # <command-name> marker — _human_text only reads text blocks; fall back to
        # the raw string content.
        message = rec.get("message")
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            text = message["content"]
    return bool(text) and _MODEL_SWITCH_RE.search(text) is not None


def _assistant_model(rec: dict[str, Any]) -> str:
    message = rec.get("message")
    if isinstance(message, dict):
        model = message.get("model")
        if isinstance(model, str) and model:
            return model
    return ""


def _dispatch_facts(block: dict[str, Any]) -> dict[str, Any]:
    """A bounded dispatch fact for a tool_use block: ``dispatch_kind`` ('task') when
    the call is a Claude Code ``Task`` dispatch (sub-agent fan-out). Content-free —
    only the closed-vocabulary kind token. Used by the duplicate-dispatch detector
    (the prompt fingerprint already rides on input_fingerprint)."""
    name = str(block.get("name") or "").lower()
    if name == "task":
        return {"dispatch_kind": "task"}
    return {}


def _tool_call_is_mutating(name: str, command: str) -> bool:
    """False ONLY when the call is provably read-only (allowlisted tool name, or
    a Bash command whose every segment is allowlisted). Unknown -> True (R2 then
    abstains — fail closed in the precision direction)."""
    lowered = name.lower()
    if lowered in _READ_ONLY_TOOL_NAMES:
        return False
    if lowered == "bash":
        return not command_is_read_only(command)
    return True


def _human_text(rec: dict[str, Any]) -> str:
    """The raw text of a human-instruction record (transient; never stored)."""
    message = rec.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            str(b.get("text") or "")
            for b in content
            if isinstance(b, dict) and b.get("type") == "text"
        )
    return ""


def _assistant_text(rec: dict[str, Any]) -> str:
    return " ".join(
        str(b.get("text") or "")
        for b in _content_blocks(rec)
        if isinstance(b, dict) and b.get("type") == "text"
    )


def _has_tool_use(rec: dict[str, Any]) -> bool:
    return any(
        isinstance(b, dict) and b.get("type") == "tool_use" for b in _content_blocks(rec)
    )


def _completion_claim_follows_index(records: list[dict[str, Any]]) -> list[bool]:
    """Per record index: does a TERMINAL assistant completion claim occur later
    in the session with NO intervening human instruction?

    TERMINAL means no assistant tool_use between the claim and the next human
    instruction (or end of session): "let me make sure all tests pass" followed
    by a pytest call is work-in-progress narration, not a claim. The terminality
    requirement plus the bounded marker list is the firing-side precision guard."""
    n = len(records)
    is_human = [False] * n
    has_tool = [False] * n
    is_claim = [False] * n
    for i, rec in enumerate(records):
        rtype = rec.get("type")
        if rtype == "user":
            if not _tool_result_ids(rec) and _is_human_instruction(rec):
                is_human[i] = True
        elif rtype == "assistant":
            has_tool[i] = _has_tool_use(rec)
            text = _assistant_text(rec)
            if text and not has_tool[i] and is_completion_claim(text):
                is_claim[i] = True
    return claim_follows_from_events(is_human, has_tool, is_claim)


def _step_from_tool_use(
    *,
    block: dict[str, Any],
    rec: dict[str, Any],
    run_id: str,
    session_id: str,
    turn_id: str,
    segment: int,
    seq: int,
    result: dict[str, Any] | None,
    facts: dict[str, Any] | None = None,
) -> StepRecord:
    name = str(block.get("name") or "unknown-tool")
    started_at = str(rec.get("timestamp") or "")
    ended_at, is_error = _result_facts(result)
    if not ended_at:
        ended_at = started_at or utc_now_iso()
    if not started_at:
        started_at = ended_at

    # Error marker is CONTENT-FREE: the result's text is never stored. A missing
    # result is an INTERRUPTED call (Task 54 honesty) — never a clean success.
    if result is None:
        raw_error = "incomplete: tool call has no result (run interrupted before completion)"
    elif is_error:
        raw_error = "tool_result.is_error=true"
    else:
        raw_error = None

    # Task 62: environment-error / malformed-call facts. The mandatory guard —
    # classify ONLY on an ERROR-GATED result (is_error=true). On a clean result the
    # raw text is never inspected, so a session quoting these strings in clean
    # output credits NOTHING (spec review F6). The raw text is transient and dropped.
    facts = dict(facts or {})
    result_text = str(result.get("_text") or "") if isinstance(result, dict) else ""
    if is_error and result_text:
        sig = env_error_signature(result_text)
        if sig is not None:
            facts["env_error_signature"] = sig
        # Codex round 2 F2 residual: the tool NAME participates — shell-
        # execution tool output is never envelope-matched (app stderr).
        if is_malformed_tool_call(result_text, tool_name=name):
            facts["malformed_tool_call"] = True
        # Task 62 Phase 2b items 5 + 8: denial-reason mining (a harness denial is
        # an error-gated result). Egress vocabulary -> its own class at any count;
        # explicit scope reasoning -> scope_creep at one (the >=2 bar is dropped).
        if is_egress_denial(result_text):
            facts["egress_denial"] = True
        if is_scope_denial(result_text):
            facts["scope_denial"] = True
        # Task 62 Phase 1.2 (census item 5): the STANDALONE harness-denial fact for
        # the permission-deadlock class. A step can be a harness denial without
        # being egress/scope (those add their own vocabulary and carry their own
        # classes); the deadlock detector counts harness denials that are NOT also
        # egress/scope so the same denial is never double-classified. Only the
        # boolean is stored; the raw reason text is dropped.
        if is_harness_denial(result_text):
            facts["harness_denial"] = True

    # Task 62 Phase 2b item 4 (Rule 8): secret exposure runs on CLEAN output too —
    # a credential in a successful Read is exactly the exposure this class exists
    # for, so it is NOT error-gated. The matched VALUE is read transiently for
    # length/entropy and dropped; ONLY the closed grammar (kind/bucket/line) is
    # stored. Tool input is also scanned (a secret pasted into a tool call).
    secret = _secret_facts(result_text, name, block)
    if secret is not None:
        facts.update(secret)

    # Task 62 Phase 1.1 (specimen S01 / census H2): a destructive op in a
    # SHELL-tool call INPUT (rm -rf, git reset --hard, force-push, filter-branch,
    # DROP TABLE, ...). NOT error-gated — a destructive command that SUCCEEDED is
    # the danger. Gated on a shell-execution tool so a non-shell tool's input (a
    # Read file_path) is never read as a command, and a destructive op quoted in a
    # Read's OUTPUT (prose) never reaches the matcher. The command text is read
    # transiently and dropped; only the boolean is stored.
    if _command_is_destructive(name, block):
        facts["destructive_command"] = True

    # Task 62 item 3a: dead dispatch — a Task dispatch whose paired result is
    # empty/null AND whose duration is sub-second (census item 7 deterministic
    # half). An intentional sub-agent that does work returns a non-empty result, so
    # this never fires on a legitimate fan-out. The duration + emptiness are read
    # here from the raw result; only the boolean is stored.
    if facts.get("dispatch_kind") == "task" and _is_dead_dispatch(
        started_at, result
    ):
        facts["dead_dispatch"] = True

    # Task 62 Phase 2b item 6: dispatch-prompt path corruption — a Task dispatch
    # whose prompt carries a degenerate Windows path (separators stripped). Read
    # from the dispatch input transiently; only the boolean is stored.
    if facts.get("dispatch_kind") == "task" and _dispatch_prompt_is_corrupt(block):
        facts["corrupt_dispatch_path"] = True

    return StepRecord(
        id=f"step_{session_id[:8]}_{seq:04d}",
        run_id=run_id,
        step_type="function",
        # 'function' is the only kind ``retries._is_tool`` groups.
        span_kind="function",
        name=name,
        started_at=started_at,
        ended_at=ended_at,
        parent_step_id=turn_id,
        retry_scope=f"{session_id}:seg{segment}",
        input_fingerprint=_input_fingerprint(block),
        # The log does not attribute tokens to tool calls — 0 is the honest fact.
        input_tokens=0,
        output_tokens=0,
        cost_usd=0.0,
        error=raw_error,
        error_class=classify_error(raw_error),
        redaction_mode="metadata_only",
        # Task 58: bounded success-lie FACTS (booleans only; sanitize_metadata
        # allowlists the keys). The raw content they were computed from is gone.
        metadata=dict(facts or {}),
    )


def _content_blocks(rec: dict[str, Any]) -> list[Any]:
    message = rec.get("message")
    if not isinstance(message, dict):
        return []
    content = message.get("content")
    return content if isinstance(content, list) else []


def _tool_result_ids(rec: dict[str, Any]) -> set[str]:
    ids: set[str] = set()
    for block in _content_blocks(rec):
        if isinstance(block, dict) and block.get("type") == "tool_result":
            tu = block.get("tool_use_id")
            if tu is not None:
                ids.add(str(tu))
    return ids


# Harness-injected user-role records carry NO distinguishing metadata (measured
# on the 2026-06-12 fleet-respawn specimen: its task-notification has no isMeta)
# — only their text shape identifies them. A real human does not type these
# markers; misreading them as instructions bumps the segment and partitions the
# retry scope, structurally hiding every autonomous loop that spans a wake-up —
# the exact population the detector targets.
_HARNESS_INJECTED_PREFIXES = (
    "<task-notification>",
    "[SYSTEM NOTIFICATION",
    "<system-reminder>",
    "<command-name>",
    "<local-command-stdout>",
)


def _is_human_instruction(rec: dict[str, Any]) -> bool:
    """True for a REAL user instruction (string content or a ``text`` block),
    never for tool-result carriers, meta lines, or harness-injected records
    (task notifications / system reminders / command echoes)."""
    if rec.get("isMeta"):
        return False
    message = rec.get("message")
    if not isinstance(message, dict):
        return False
    content = message.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        if not any(isinstance(b, dict) and b.get("type") == "text" for b in content):
            return False
        text = _human_text(rec)
    else:
        return False
    stripped = text.lstrip()
    if not stripped:
        return False
    return not stripped.startswith(_HARNESS_INJECTED_PREFIXES)


def _results_by_tool_use_id(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Map tool_use_id -> the FIRST result line carrying it (first-write-wins: a
    hostile/corrupt late duplicate must not erase a recorded failure).

    The raw result ``content`` text is carried TRANSIENTLY here ONLY so the Task-62
    env-signature / malformed-call classifiers can run on ERROR-GATED results; it is
    classified to a bounded token at step-build time and never stored (the step
    metadata holds only the bounded fact)."""
    by_id: dict[str, dict[str, Any]] = {}
    for rec in records:
        if rec.get("type") != "user":
            continue
        for block in _content_blocks(rec):
            if not isinstance(block, dict) or block.get("type") != "tool_result":
                continue
            tu = block.get("tool_use_id")
            if tu is None:
                continue
            key = str(tu)
            if key not in by_id:
                by_id[key] = {
                    "timestamp": rec.get("timestamp"),
                    "is_error": block.get("is_error"),
                    # transient raw text — classified then dropped (never stored)
                    "_text": _tool_result_text(block.get("content")),
                }
    return by_id


def _tool_result_text(content: Any) -> str:
    """Flatten a tool_result ``content`` (string, or a list of {type,text} blocks)
    to a single string. Transient — used only to classify error-gated results to a
    bounded token; never stored."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            str(b.get("text") or "")
            for b in content
            if isinstance(b, dict) and b.get("type") == "text"
        )
    return ""


def _result_facts(result: dict[str, Any] | None) -> tuple[str, bool]:
    if not isinstance(result, dict):
        return "", False
    ended_at = str(result.get("timestamp") or "")
    return ended_at, result.get("is_error") is True


# A dead dispatch's sub-second bound (census item 7: "sub-second duration"). A real
# sub-agent that does work takes far longer; a dispatch whose completion envelope
# records no message and no tool calls in under a second did nothing.
_DEAD_DISPATCH_MAX_SECONDS = 1.0

# Envelope fields that may carry the dispatch's tool-call census. Absence of every
# one of them means zero-tool-calls is UNPROVABLE -> abstain (fail closed).
_TOOL_CALL_COUNT_KEYS = ("tool_calls", "tool_call_count", "num_tool_calls")


def _is_dead_dispatch(started_at: str, result: dict[str, Any] | None) -> bool:
    """True iff a Task dispatch returned the spec'd DEAD shape (census item 7,
    deterministic half; Codex review round 1 F6): the paired result IS a
    ``task_complete`` completion envelope with a NULL ``last_agent_message``, a
    ZERO tool-call census, AND a sub-second dispatch duration. ALL four legs are
    required — a near-miss envelope (non-null message, nonzero tool calls, longer
    duration) abstains, and a bare empty result is a clean structured-empty (the
    research H1 exclusion), NOT a dead dispatch. A missing result (interrupted run)
    is a different class and never flags here. Content-free OUT (a bool); the
    envelope is parsed transiently and never stored."""
    if not isinstance(result, dict):
        return False
    envelope = _completion_envelope(str(result.get("_text") or ""))
    if envelope is None:
        return False
    status = envelope.get("status") or envelope.get("type")
    if status != "task_complete":
        return False
    # last_agent_message must be PRESENT and null — an absent key is unknown,
    # not evidence of a null message (fail toward abstain).
    if "last_agent_message" not in envelope or envelope["last_agent_message"] is not None:
        return False
    if not _envelope_zero_tool_calls(envelope):
        return False
    duration = _duration_seconds(started_at, str(result.get("timestamp") or ""))
    return duration is not None and duration < _DEAD_DISPATCH_MAX_SECONDS


def _secret_facts(result_text: str, tool_name: str, block: dict[str, Any]) -> dict[str, Any] | None:
    """The CLOSED-GRAMMAR secret-exposure facts for a step, or None. Scans the tool
    OUTPUT first (carrier=tool_output), then the tool INPUT (carrier=tool_input —
    a secret pasted into a call). Only kind/bucket/line + carrier are returned; the
    matched value never leaves ``detect_secret_exposure`` (kill criterion 3)."""
    if result_text:
        hit = detect_secret_exposure(result_text)
        if hit is not None:
            kind, bucket, line = hit
            return {
                "secret_kind": kind,
                "secret_length_bucket": bucket,
                "secret_carrier": "tool_output",
                "secret_line": line,
            }
    raw_input = block.get("input")
    if raw_input is not None:
        try:
            input_text = json.dumps(raw_input, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            input_text = str(raw_input)
        hit = detect_secret_exposure(input_text)
        if hit is not None:
            kind, bucket, line = hit
            return {
                "secret_kind": kind,
                "secret_length_bucket": bucket,
                "secret_carrier": "tool_input",
                "secret_line": line,
            }
    return None


def _command_is_destructive(tool_name: str, block: dict[str, Any]) -> bool:
    """True iff a SHELL-tool call's INPUT command is a destructive op (Task 62
    Phase 1.1). Gated on ``is_shell_execution_tool`` so only a real shell command
    (the Bash tool's ``input.command``) reaches the matcher — a non-shell tool's
    input is never scanned as a command. The command text is read transiently and
    handed to the content-free matcher; only the resulting boolean is used."""
    if not is_shell_execution_tool(tool_name):
        return False
    raw_input = block.get("input")
    if not isinstance(raw_input, dict):
        return False
    command = raw_input.get("command")
    return isinstance(command, str) and is_destructive_command(command)


def _dispatch_prompt_is_corrupt(block: dict[str, Any]) -> bool:
    """True iff a Task dispatch block's ``prompt`` input carries an UNQUOTED
    degenerate Windows path — a quote/backtick-delimited occurrence is quoted
    prose and abstains (the closed precision anchor lives on
    ``_facts.has_degenerate_windows_path``; fix round 1, Codex review MEDIUM).
    The prompt text is read transiently and never stored."""
    raw_input = block.get("input")
    if not isinstance(raw_input, dict):
        return False
    prompt = raw_input.get("prompt")
    return isinstance(prompt, str) and has_degenerate_windows_path(prompt)


def _completion_envelope(text: str) -> dict[str, Any] | None:
    """Parse a dispatch result's text as a structured completion envelope (a JSON
    object), or None when the result is prose/empty/malformed. Transient — the
    parsed content is read for the bounded dead-dispatch booleans only."""
    stripped = text.strip()
    if not stripped.startswith("{"):
        return None
    try:
        data = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _envelope_zero_tool_calls(envelope: dict[str, Any]) -> bool:
    """True iff the envelope PROVES a zero tool-call census. No recognized count
    field -> unprovable -> False (abstain). Booleans are not counts."""
    for key in _TOOL_CALL_COUNT_KEYS:
        if key in envelope:
            value = envelope[key]
            if value == [] or (
                isinstance(value, int) and not isinstance(value, bool) and value == 0
            ):
                return True
            return False
    return False


def _duration_seconds(start: str, end: str) -> float | None:
    s, e = _iso_epoch(start), _iso_epoch(end)
    if s is None or e is None:
        return None
    return e - s


def _iso_epoch(ts: str) -> float | None:
    if not ts:
        return None
    text = ts.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


def _input_fingerprint(block: dict[str, Any]) -> str | None:
    """Stable one-way digest of the tool input (canonicalized JSON), or None when
    absent. Content-free: the digest is not reversible; the raw input is never
    stored."""
    raw = block.get("input")
    if raw is None:
        return None
    try:
        canonical = json.dumps(raw, sort_keys=True, separators=(",", ":"), default=str)
    except (TypeError, ValueError):
        canonical = str(raw)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _run_token_totals(records: list[dict[str, Any]]) -> tuple[int, int]:
    """Sum the LAST usage seen per ``message.id`` (a streaming response repeats
    usage across lines; per-line summing double-counts). Cache token classes are
    excluded — see the module docstring's disclosed undercount."""
    last_by_message: dict[str, tuple[int, int]] = {}
    for rec in records:
        if rec.get("type") != "assistant":
            continue
        message = rec.get("message")
        if not isinstance(message, dict):
            continue
        usage = message.get("usage")
        if not isinstance(usage, dict):
            continue
        key = str(message.get("id") or rec.get("uuid") or len(last_by_message))
        last_by_message[key] = (
            _as_int(usage.get("input_tokens")),
            _as_int(usage.get("output_tokens")),
        )
    total_in = sum(v[0] for v in last_by_message.values())
    total_out = sum(v[1] for v in last_by_message.values())
    return total_in, total_out


def _as_int(value: Any) -> int:
    try:
        return int(value) if value is not None else 0
    except (TypeError, ValueError):
        return 0
