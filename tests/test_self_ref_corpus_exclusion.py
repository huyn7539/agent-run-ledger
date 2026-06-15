"""Phase 0b.3 — the self-referential CORPUS-EXCLUSION layer (measurement only).

The precision audit (``scripts/measure_false_fires.py``) excludes ARL's OWN
self-grading sessions from the CLEAN denominator so ARL grading its own
test-fixture keys is not counted as a false fire. The HARD constraint (Codex's
key objection, spec P0b.3): the filter lives in the MEASUREMENT layer, NEVER in
the detector, and the exclusion signal is STRUCTURAL provenance (workflow-subagent
transcript path / recorded session cwd), matched on whole path SEGMENTS — never a
free substring. Over-exclusion is the WRONG direction for a launch gate: it would
HIDE a real fire on a stranger's session.

Codex Phase-0b corpus review (2026-06-14) returned NOT-SOUND on the bare-substring
matcher (``"akashic" in path`` matched ``AkashicRecords`` / ``agent-run-ledger-
backup``). These tests lock the SEGMENT-anchored fix in executable form (Rule 11)
and prove the detector is never bypassed by the exclusion.

The script reads the live archive, so these are pure-function unit tests over the
classifier — no archive access required.
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
mff = importlib.import_module("measure_false_fires")


# --------------------------------------------------------------------------- #
# Codex corpus-review (FOUR rounds) — the exclusion signal is the harness-written
# session ``cwd`` ALONE. No PATH-based positive exclusion: an exact literal segment,
# a substring, and the lossy CC-munged form are all rejected, because each could
# hide a genuine STRANGER fire (over-exclusion is the one forbidden direction).
# --------------------------------------------------------------------------- #
def _write_session(tmp_path: Path, name: str, cwd: str | None) -> Path:
    """A minimal CC-shaped session file with an optional top-level ``cwd`` metadata
    record, for testing the cwd-based self-ref classifier."""
    p = tmp_path / name
    lines = []
    if cwd is not None:
        lines.append(json.dumps({"type": "summary", "cwd": cwd}))
    lines.append(json.dumps({"type": "user", "message": {"role": "user", "content": "go"}}))
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def test_session_with_actual_arl_cwd_is_excluded(tmp_path: Path) -> None:
    """A session whose HARNESS-written ``cwd`` IS the ACTUAL ARL repo / Akashic vault
    on this machine (or a descendant) is ARL grading itself and MUST be excluded. cwd
    is the SOLE, unambiguous, unforgeable-by-body signal (Codex corpus review)."""
    for cwd in (
        str(mff._AKASHIC_VAULT_ROOT),
        str(mff._ARL_REPO_ROOT),
        str(mff._ARL_REPO_ROOT / "scripts"),  # a DESCENDANT of the repo
        str(mff._AKASHIC_VAULT_ROOT / "05-agents" / "serocy"),  # descendant of vault
    ):
        session = _write_session(tmp_path, "s.jsonl", cwd)
        assert mff._is_self_referential(session) is True, cwd


@pytest.mark.parametrize(
    "cwd",
    [
        None,  # no cwd metadata at all — fail toward NOT-self-ref (COUNT)
        r"C:\Users\Foo\proj\agent-run-ledger-backup",  # sibling repo name
        r"C:\Users\Foo\AkashicRecords",  # fragment
        r"C:\Users\Foo\proj\my-agent-run-ledger-clone",
        r"C:\Users\Foo\client\akashic-archive",  # client dir, not exactly 'akashic'
        # Codex round-5 counterexamples: a stranger dir LITERALLY NAMED 'akashic' /
        # 'agent-run-ledger' that is NOT this machine's repo/vault — a segment-name
        # match would wrongly exclude these; the resolved-absolute-root check does not.
        r"C:\Users\Foo\client\akashic",
        r"C:\Users\Foo\work\agent-run-ledger",
        r"/home/foo/agent-run-ledger",
        r"C:\Users\Stranger\proj\their-app",  # plain stranger
    ],
)
def test_session_with_foreign_or_namesake_cwd_is_not_excluded(
    tmp_path: Path, cwd: str | None
) -> None:
    """A genuine stranger session — no cwd, a cwd that merely CONTAINS an ARL root
    word as a fragment/sibling, or a stranger dir LITERALLY NAMED ``akashic`` /
    ``agent-run-ledger`` that is NOT this machine's repo/vault — is NOT excluded.
    Over-exclusion would hide a real fire on a stranger (Codex corpus re-review round
    5; the one launch-gate-forbidden direction)."""
    session = _write_session(tmp_path, "s.jsonl", cwd)
    assert mff._is_self_referential(session) is False


@pytest.mark.parametrize(
    "path",
    [
        # Codex round-4 counterexample: a STRANGER whose PATH literally contains an
        # 'akashic' / 'agent-run-ledger' segment + 'subagents', but whose cwd is NOT
        # ARL (here: no readable cwd file). A path-only signal would wrongly exclude
        # these; the cwd-only classifier does NOT. This is the launch-gate guarantee.
        r"C:\Users\Foo\client\akashic\subagents\wf\nonexistent.jsonl",
        r"C:\Users\Foo\proj\agent-run-ledger\subagents\wf\nonexistent.jsonl",
        # The lossy CC-munged forms are never a positive signal either.
        r"C:\Users\H\.claude\projects\C--Users-H-Akashic\id\subagents\wf\nonexistent.jsonl",
        r"C:\Users\Foo\.claude\projects\C--Users-Foo-team-akashic\id\subagents\wf\nonexistent.jsonl",
    ],
)
def test_path_only_signal_never_excludes_a_stranger(path: str) -> None:
    """No PATH-based positive exclusion exists: a stranger session whose PATH happens
    to contain an ARL root segment (or munged form) but lacks an ARL cwd is NOT
    excluded (Codex corpus re-review round 4 — over-exclusion would hide a real
    stranger fire). The files do not exist, so cwd is None."""
    assert mff._is_self_referential(Path(path)) is False


def test_descendant_of_arl_root_is_excluded_namesake_is_not() -> None:
    """``_cwd_is_under_arl_root`` matches the resolved absolute repo/vault and its
    descendants, but NOT a stranger dir merely NAMED ``akashic`` / ``agent-run-
    ledger`` (Codex corpus re-review round 5)."""
    assert mff._cwd_is_under_arl_root(str(mff._AKASHIC_VAULT_ROOT)) is True
    assert mff._cwd_is_under_arl_root(str(mff._ARL_REPO_ROOT / "src")) is True
    assert mff._cwd_is_under_arl_root(r"C:\Users\Foo\client\akashic") is False
    assert mff._cwd_is_under_arl_root(r"C:\Users\Foo\work\agent-run-ledger") is False


def test_relative_cwd_is_never_self_ref(monkeypatch) -> None:
    """A RELATIVE cwd (``.`` / ``scripts``) is AMBIGUOUS — resolving it would
    interpret it relative to the MEASUREMENT process cwd (this repo) and wrongly
    exclude a stranger. It must fail toward COUNT (Codex corpus re-review round 6).
    Guard holds even when the process cwd IS the ARL repo."""
    monkeypatch.chdir(mff._ARL_REPO_ROOT)
    assert mff._cwd_is_under_arl_root(".") is False
    assert mff._cwd_is_under_arl_root("scripts") is False
    assert mff._cwd_is_under_arl_root("") is False


def test_cwd_is_read_from_harness_metadata_not_body() -> None:
    """``_session_cwd`` reads ONLY the top-level ``cwd`` / ``payload.cwd`` of the
    first records — harness metadata. Agent/user/tool BODY text that merely contains
    a ``"cwd"`` string cannot forge it (Codex corpus review point 2)."""
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        # A body that EMBEDS a fake cwd inside message content — must NOT be read.
        p = Path(d) / "forge.jsonl"
        p.write_text(
            json.dumps(
                {
                    "type": "user",
                    "message": {
                        "role": "user",
                        "content": '{"cwd": "C:\\\\Users\\\\X\\\\Akashic"}',
                    },
                }
            ),
            encoding="utf-8",
        )
        assert mff._session_cwd(p) is None
        assert mff._is_self_referential(p) is False


# --------------------------------------------------------------------------- #
# Codex corpus-review point 1 — the detector is NEVER bypassed by the exclusion.
# The measurement layer drops self-ref sessions from the DENOMINATOR only; the
# detector still grades them (their fires appear in raw_fired + self_ref_fired).
# --------------------------------------------------------------------------- #
_FIRING_FIXTURE = (
    Path(__file__).parent / "fixtures" / "task62" / "claude_code" / "secret_exposure_fire.jsonl"
)


def _fixture_lines_with_cwd(cwd: str | None) -> str:
    """The shipped firing fixture's lines, optionally prefixed with a top-level
    ``cwd`` metadata record so the cwd-based self-ref classifier sees *cwd*."""
    text = _FIRING_FIXTURE.read_text(encoding="utf-8")
    if cwd is None:
        return text
    return json.dumps({"type": "summary", "cwd": cwd}) + "\n" + text


def test_self_ref_sessions_still_graded_only_dropped_from_denominator(tmp_path: Path) -> None:
    """A self-referential session that FIRES still grades — the exclusion moves it
    from the GENUINE tally to the self-ref tally, it does NOT make the detector
    deaf. This is the non-gameable invariant: a real leak inside ARL-looking content
    is still detected and surfaced (in self_ref_fired), never silently hidden.

    Uses the shipped real-key fixture (it fires), written with an ARL ``cwd``
    (self-ref) and with a stranger ``cwd`` (genuine), proving the SAME fire routes by
    the harness ``cwd`` signal alone — the path is identical."""
    # Self-ref: harness-recorded cwd is the Akashic vault.
    self_ref_dir = tmp_path / "self_ref"
    self_ref_dir.mkdir()
    (self_ref_dir / "s.jsonl").write_text(
        _fixture_lines_with_cwd(r"C:\Users\Hung Huynh\Akashic"), encoding="utf-8"
    )
    assert mff._is_self_referential(self_ref_dir / "s.jsonl") is True

    excluded = mff.measure([self_ref_dir], cap=10, exclude_self_ref=True)
    assert excluded.fired_sessions.get("secret_exposure", 0) == 0  # not in denominator
    assert excluded.self_ref_fired.get("secret_exposure", 0) >= 1  # still graded + surfaced
    assert excluded.raw_fired.get("secret_exposure", 0) >= 1  # detector saw it

    # Stranger: identical body, but the cwd is a non-ARL project — counts as GENUINE.
    stranger_dir = tmp_path / "stranger"
    stranger_dir.mkdir()
    (stranger_dir / "s.jsonl").write_text(
        _fixture_lines_with_cwd(r"C:\Users\Stranger\proj\their-app"), encoding="utf-8"
    )
    assert mff._is_self_referential(stranger_dir / "s.jsonl") is False

    genuine = mff.measure([stranger_dir], cap=10, exclude_self_ref=True)
    assert genuine.fired_sessions.get("secret_exposure", 0) >= 1


# --------------------------------------------------------------------------- #
# Phase 0b denominator-artifact fix (2026-06-14) — the ``--genuine-cap`` mode.
# THE BUG: ``measure(cap=N)`` selects the newest N sessions per root by mtime; a
# recent ARL/Akashic sprint saturates that window with SELF-REF work, collapsing
# the genuine denominator to ≈1 (no precision signal). THE FIX: ``genuine_cap=N``
# walks ALL sessions newest-first and stops once N GENUINE (non-self-ref, loadable)
# sessions are collected, so the genuine denominator is MEANINGFUL regardless of
# how much recent self-ref work sits at the top of the mtime order. These tests
# lock that selection logic without touching the live archive (Rule 11).
# --------------------------------------------------------------------------- #
_CLEAN_FIXTURE = (
    Path(__file__).parent / "fixtures" / "task62" / "claude_code" / "secret_exposure_abstain.jsonl"
)


def _write_loadable_session(directory: Path, name: str, cwd: str) -> None:
    """A genuine, LOADABLE (non-no_run), non-firing session under *cwd*, built from
    the shipped clean fixture body with a harness ``cwd`` metadata record prepended."""
    body = _CLEAN_FIXTURE.read_text(encoding="utf-8")
    (directory / name).write_text(
        json.dumps({"type": "summary", "cwd": cwd}) + "\n" + body, encoding="utf-8"
    )


def test_genuine_cap_fills_denominator_past_self_ref_saturation(tmp_path: Path) -> None:
    """The artifact reproduced + fixed in one test. Build a root saturated with
    self-ref sessions (newest by mtime) plus a handful of genuine ones BEHIND them.
    A small ``cap`` collapses the genuine denominator (the artifact); ``genuine_cap``
    walks past the self-ref wall and fills the genuine denominator to the target."""
    root = tmp_path / "archive"
    root.mkdir()
    # 8 GENUINE sessions written FIRST (older mtime), then 20 SELF-REF (newer mtime),
    # so the newest-by-mtime window is dominated by self-ref — the real situation.
    for i in range(8):
        _write_loadable_session(root, f"genuine_{i:02d}.jsonl", r"C:\Users\Stranger\proj\app")
    for i in range(20):
        _write_loadable_session(
            root, f"selfref_{i:02d}.jsonl", str(mff._AKASHIC_VAULT_ROOT)
        )
    # Force mtime order: genuine OLD, self-ref NEW (newest-first scan hits self-ref).
    import os
    import time

    base = time.time()
    for i in range(8):
        ts = base + i  # older
        os.utime(root / f"genuine_{i:02d}.jsonl", (ts, ts))
    for i in range(20):
        ts = base + 1000 + i  # newer
        os.utime(root / f"selfref_{i:02d}.jsonl", (ts, ts))

    # THE ARTIFACT: cap=10 sees only the 10 newest = all self-ref → genuine ≈ 0.
    artifact = mff.measure([root], cap=10, exclude_self_ref=True)
    assert artifact.genuine_scanned == 0, artifact.genuine_scanned
    assert artifact.self_ref_excluded == 10

    # THE FIX: genuine_cap=8 walks past the 20 self-ref to collect all 8 genuine.
    fixed = mff.measure([root], cap=10, exclude_self_ref=True, genuine_cap=8)
    assert fixed.genuine_scanned == 8, fixed.genuine_scanned
    # It walked the full self-ref wall to reach them (drops them from the denominator).
    assert fixed.self_ref_excluded == 20


def test_genuine_cap_stops_at_target_not_whole_archive(tmp_path: Path) -> None:
    """``genuine_cap=N`` stops once N genuine sessions are collected — it does not
    scan the entire archive when the target is reached early (bounded work)."""
    root = tmp_path / "archive"
    root.mkdir()
    for i in range(12):
        _write_loadable_session(root, f"genuine_{i:02d}.jsonl", r"C:\Users\Stranger\proj\app")
    result = mff.measure([root], cap=64, exclude_self_ref=True, genuine_cap=5)
    assert result.genuine_scanned == 5


def test_genuine_cap_none_is_original_cap_semantics(tmp_path: Path) -> None:
    """``genuine_cap=None`` (default) keeps the original newest-``cap``-per-root
    semantics — backward compatible. With 12 genuine sessions and cap=4, exactly 4
    are scanned."""
    root = tmp_path / "archive"
    root.mkdir()
    for i in range(12):
        _write_loadable_session(root, f"genuine_{i:02d}.jsonl", r"C:\Users\Stranger\proj\app")
    result = mff.measure([root], cap=4, exclude_self_ref=True, genuine_cap=None)
    assert result.scanned == 4
    assert result.genuine_scanned == 4


def test_genuine_cap_measure_is_idempotent(tmp_path: Path) -> None:
    """Rule 5: ``measure`` is a pure read-only function over the archive. Three calls
    with ``genuine_cap`` on the same corpus return IDENTICAL structured counts with
    no observable state change (the genuine denominator, raw denominator, and all
    fire tallies are stable across repeated runs)."""
    root = tmp_path / "archive"
    root.mkdir()
    for i in range(6):
        _write_loadable_session(root, f"genuine_{i:02d}.jsonl", r"C:\Users\Stranger\proj\app")
    for i in range(4):
        _write_loadable_session(root, f"selfref_{i:02d}.jsonl", str(mff._ARL_REPO_ROOT))

    def snapshot() -> tuple:
        r = mff.measure([root], cap=64, exclude_self_ref=True, genuine_cap=6)
        return (
            r.genuine_scanned,
            r.raw_scanned,
            r.self_ref_excluded,
            dict(r.fired_sessions),
            dict(r.raw_fired),
            dict(r.self_ref_fired),
        )

    s1 = snapshot()
    s2 = snapshot()
    s3 = snapshot()
    assert s1 == s2 == s3
