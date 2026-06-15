"""Precision-audit instrument (§14 0.2) — NOT product, NOT a pytest test.

Sweeps the REAL founder archives (Claude Code under ~/.claude/projects and Codex
under ~/.codex/sessions) and reports, per shipped detector class, how many
sessions FIRED. The founder's own work sessions are the clean corpus — they are
real work, the stranger's-own-archive analog — so any fire is a candidate
FALSE fire and a launch blocker until manually confirmed a real defect.

This lives in scripts/ (SPIKE-MODE tooling, Rule 11 §1a) because it reads the
real local archive that the test suite cannot touch. It uses the SAME loader and
receipt builder the CLI uses (``_load_any_trace`` + ``analyze_bundle`` +
``build_receipts``), so its counts match ``arl sweep`` exactly, and additionally
surfaces each receipt's content-free EVIDENCE facts so a residual secret fire can
be eyeballed and confirmed/denied a real key by SHAPE alone.

Usage:
    .venv/Scripts/python.exe scripts/measure_false_fires.py [--cap N] [--root P]

Read-only. Prints, for every detector class, a line:
    detector=<class> false_fires=<n>/<scanned> sessions
followed by a per-fire breakdown (path + content-free evidence) for manual
confirmation. Nothing here returns or stores raw credential characters — it
prints only the closed-grammar evidence the receipt already carries.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# Import the SAME code path the CLI uses so counts match `arl sweep`.
from agent_run_ledger.cli import _load_any_trace, _SWEEP_READ_ERRORS
from agent_run_ledger.core.prescriptions import analyze_bundle
from agent_run_ledger.core.receipt import build_receipts

HOME = Path.home()
DEFAULT_ROOTS = [
    HOME / ".claude" / "projects",
    HOME / ".codex" / "sessions",
]

# The ACTUAL absolute ARL self-grading roots on THIS machine (Codex corpus
# re-review round 5): a session is self-ref only when its recorded cwd IS one of
# these exact directories or a descendant — NOT merely "a path with a segment named
# ``akashic``". This script lives at ``<repo>/scripts/measure_false_fires.py``, so
# the repo root is two parents up; the Akashic vault is ``~/Akashic``. Resolved so
# the containment test is symlink/relative-safe.
_ARL_REPO_ROOT = Path(__file__).resolve().parent.parent
_AKASHIC_VAULT_ROOT = (HOME / "Akashic").resolve()
_SELF_REF_ABS_ROOTS: tuple[Path, ...] = (_ARL_REPO_ROOT, _AKASHIC_VAULT_ROOT)


def _newest_jsonl(root: Path, cap: int) -> list[Path]:
    """The newest ``cap`` *.jsonl files under *root* by mtime (sweep semantics)."""
    if not root.is_dir():
        return []
    files = list(root.glob("**/*.jsonl"))
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[:cap]


# --- Self-referential corpus exclusion (P0b.3; Codex corpus review, 5 rounds) -
# The MEASUREMENT layer — never the detector — excludes ARL's OWN development
# sessions from the CLEAN denominator. A session in which ARL grades ITSELF (its
# WORKING DIRECTORY is the ARL repo / Akashic vault) is NOT a stranger's clean work:
# those sessions quote ARL's own test-fixture keys and detector source, so a fire
# there is ARL grading ARL, not a false fire on a stranger.
#
# The signal is the session's recorded cwd resolved against the ACTUAL absolute ARL
# roots on this machine — STRUCTURAL provenance, harness-written, unforgeable by
# agent body text. The detector grades EVERYTHING; only the denominator drops the
# structurally-self-grading sessions. A real leak inside a genuine NON-ARL-cwd
# session still FIRES and COUNTS.
#
# Codex corpus review converged here across five rounds, each closing an
# over-exclusion hole (the forbidden direction — hiding a stranger's real fire):
#   R1 substring match (``"akashic" in path``) -> over-excluded ``AkashicRecords``.
#   R2/R3 lossy CC-munged project-dir guess -> could not tell ``Akashic`` from a real
#         ``team-akashic`` project dir.
#   R4 any PATH segment named ``akashic`` -> a stranger's ``client/akashic`` file path.
#   R5 any CWD segment named ``akashic`` -> a stranger's ``client/akashic`` cwd that
#      is not THIS machine's vault.
# Final: the cwd must BE, or be a descendant of, the resolved absolute repo / vault.
# A mere content MENTION of ARL is never used (gameable). A session reachable only by
# an ambiguous signal fails toward NOT-self-ref → it COUNTS, never hides.
_SELF_REF_META_SCAN_LINES = 8  # session metadata (incl. cwd) is in the first lines


def _session_cwd(path: Path) -> str | None:
    """The recorded working directory of session *path* (CC ``cwd`` field / Codex
    ``payload.cwd``), read from the first few metadata lines. None if absent."""
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh):
                if i >= _SELF_REF_META_SCAN_LINES:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    if isinstance(obj.get("cwd"), str):
                        return obj["cwd"]
                    payload = obj.get("payload")
                    if isinstance(payload, dict) and isinstance(payload.get("cwd"), str):
                        return payload["cwd"]
    except OSError:
        return None
    return None


def _cwd_is_under_arl_root(cwd: str) -> bool:
    """True iff *cwd* IS, or is a descendant of, one of the ACTUAL absolute ARL roots
    on this machine (the resolved ARL repo / Akashic vault). A true path-containment
    test — NOT a segment-name match — so a stranger's unrelated ``client\\akashic``
    or ``work\\agent-run-ledger`` directory is NOT mistaken for this repo/vault
    (Codex corpus re-review round 5). Resolved + ``relative_to`` so a descendant
    matches while a sibling/namesake does not. Read-only; any path error -> False
    (fail toward NOT-self-ref → COUNT).

    Codex corpus re-review round 6 (LOW): a RELATIVE cwd (``.`` / ``scripts``) is
    AMBIGUOUS — resolving it would interpret it relative to the MEASUREMENT process's
    own cwd (this repo), wrongly excluding a stranger session with a malformed
    relative cwd. A genuine harness cwd is always ABSOLUTE; a non-absolute cwd is
    ambiguous and fails toward COUNT."""
    try:
        candidate = Path(cwd)
        if not candidate.is_absolute():
            return False
        resolved = candidate.resolve()
    except (OSError, ValueError):
        return False
    for root in _SELF_REF_ABS_ROOTS:
        if resolved == root:
            return True
        try:
            resolved.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def _is_self_referential(path: Path) -> bool:
    """True iff *path* is an ARL self-grading session by ONE UNFORGEABLE, NON-LOSSY,
    NON-AMBIGUOUS signal: the recorded session ``cwd`` (CC top-level ``cwd`` / Codex
    top-level ``payload.cwd``, written by the HARNESS, not by agent output) IS — or
    is a descendant of — the ACTUAL ARL repo / Akashic vault on this machine. The
    session was run FROM inside ARL's own tree, so it is structurally ARL grading
    itself.

    Why this exact signal (Codex corpus re-review, five rounds):
      * NOT the session-file PATH: even an exact ``akashic`` path segment could be a
        stranger's project literally named ``akashic`` under a ``subagents`` path —
        excluding it would HIDE a real fire (the forbidden over-exclusion direction).
      * NOT the CC MUNGED project-dir form: lossy, cannot tell ``Akashic`` from
        ``team-akashic``.
      * NOT a cwd SEGMENT named ``akashic``: a stranger's ``client\\akashic`` is not
        THIS vault. We match the RESOLVED ABSOLUTE root (or a descendant) only.
      * ``cwd`` is harness metadata read ONLY from the top-level ``cwd`` /
        ``payload.cwd`` of the first records (``_session_cwd``); agent/user/tool BODY
        text cannot forge it.
    Verified on the real founder archive: every actual ARL self-grading session has
    such a cwd, so genuine secret_exposure stays 0 with NO path or namesake guess.

    A mere content MENTION of ARL is never used (gameable). Read-only; fails toward
    NOT-self-ref (COUNTS) on missing/foreign cwd."""
    cwd = _session_cwd(path)
    return cwd is not None and _cwd_is_under_arl_root(cwd)


@dataclass(frozen=True)
class MeasureResult:
    """Structured counts from one archive sweep, so the opt-in rate-gate test
    (tests/test_secret_precision.py, P0b.4) can ASSERT the genuine number on the
    founder's machine instead of reading printed text. All counts are
    content-free (session tallies + closed-grammar bucket names)."""

    scanned: int
    no_run: int
    read_errors: int
    self_ref_excluded: int
    genuine_scanned: int
    raw_scanned: int
    fired_sessions: Counter[str]  # GENUINE: class -> sessions fired
    self_ref_fired: Counter[str]  # self-ref: class -> sessions fired
    raw_fired: Counter[str]  # ALL: class -> sessions fired
    genuine_secret_buckets: Counter[str]  # GENUINE secret_kind -> fire-events
    fire_detail: list[tuple[str, str, list[str]]]  # (class, path, evidence)


def _candidate_files(root: Path, cap: int | None) -> list[Path]:
    """The newest sessions under *root* to scan. With ``cap`` set, the newest ``cap``
    by mtime (sweep semantics). With ``cap=None`` (genuine-cap mode), ALL sessions
    newest-first so the caller can fill a GENUINE denominator regardless of how much
    recent self-ref work sits at the top of the mtime order (the denominator
    artifact: a recent ARL/Akashic sprint saturates a small ``--cap`` window with
    self-ref sessions, leaving genuine_denominator≈1)."""
    if not root.is_dir():
        return []
    files = list(root.glob("**/*.jsonl"))
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    if cap is None:
        return files
    return files[:cap]


def measure(
    roots: list[Path],
    cap: int,
    exclude_self_ref: bool,
    genuine_cap: int | None = None,
) -> MeasureResult:
    """Sweep *roots* through the SAME pipeline ``arl sweep`` uses and return
    structured counts. The detector grades EVERY session; the ``exclude_self_ref``
    flag only drops ARL-grading-ARL sessions from the GENUINE denominator (P0b.3) —
    it never changes what the detector sees. Read-only.

    Window selection (the denominator-artifact fix, 2026-06-14):
      * ``genuine_cap=None`` (default): newest ``cap`` sessions PER ROOT by mtime —
        the original sweep semantics. On a machine mid-ARL-sprint this window is
        nearly all self-ref, so ``genuine_denominator`` collapses to ≈1 (a
        measurement artifact, NOT a real precision result).
      * ``genuine_cap=N``: walk ALL sessions newest-first and stop each root once it
        has accumulated N GENUINE (non-self-ref, loadable) sessions, so the genuine
        denominator is MEANINGFUL (tens of real work sessions) no matter how much
        recent self-ref work sits at the top of the mtime order. ``cap`` is ignored
        in this mode."""
    scanned = errors = no_run = self_ref_skipped = genuine_scanned = raw_scanned = 0
    fired_sessions: Counter[str] = Counter()
    self_ref_fired: Counter[str] = Counter()
    raw_fired: Counter[str] = Counter()
    genuine_secret_buckets: Counter[str] = Counter()
    fire_detail: list[tuple[str, str, list[str]]] = []

    for root in roots:
        files = _candidate_files(root, None if genuine_cap is not None else cap)
        if not files:
            print(f"# root has no sessions (skipped): {root}", file=sys.stderr)
            continue
        if genuine_cap is not None:
            print(
                f"# walking {len(files)} sessions newest-first under {root} "
                f"until {genuine_cap} genuine (non-self-ref, loadable) collected",
                file=sys.stderr,
            )
        else:
            print(f"# scanning {len(files)} newest sessions under {root}", file=sys.stderr)
        root_genuine = 0
        for path in files:
            if genuine_cap is not None and root_genuine >= genuine_cap:
                break
            scanned += 1
            self_ref = _is_self_referential(path)
            try:
                bundle = _load_any_trace(path)
            except _SWEEP_READ_ERRORS as exc:
                if "no run to record" in str(exc):
                    no_run += 1
                else:
                    errors += 1
                continue
            bundle = bundle.with_prescriptions(analyze_bundle(bundle))
            receipts = build_receipts(bundle)
            # RAW (whole-corpus) tally — counted for every loadable session before any
            # self-ref exclusion, so the RAW-vs-EXCLUDED contrast is from ONE pass.
            raw_scanned += 1
            for cls in {rx.observed_failure for rx in receipts}:
                raw_fired[cls] += 1
            if self_ref and exclude_self_ref:
                self_ref_skipped += 1
                for cls in {rx.observed_failure for rx in receipts}:
                    self_ref_fired[cls] += 1
                continue
            genuine_scanned += 1
            root_genuine += 1
            seen_here: set[str] = set()
            for rx in receipts:
                cls = rx.observed_failure
                if cls not in seen_here:
                    seen_here.add(cls)
                    fired_sessions[cls] += 1
                if cls == "secret_exposure":
                    for ev in rx.evidence:
                        if ev.startswith("secret="):
                            genuine_secret_buckets[ev.split("=", 1)[1].split(":", 1)[0]] += 1
                fire_detail.append((cls, str(path), list(rx.evidence)))

    return MeasureResult(
        scanned=scanned,
        no_run=no_run,
        read_errors=errors,
        self_ref_excluded=self_ref_skipped,
        genuine_scanned=genuine_scanned,
        raw_scanned=raw_scanned,
        fired_sessions=fired_sessions,
        self_ref_fired=self_ref_fired,
        raw_fired=raw_fired,
        genuine_secret_buckets=genuine_secret_buckets,
        fire_detail=fire_detail,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cap",
        type=int,
        default=64,
        help="Max newest sessions to scan PER root (default 64, the founder corpus size).",
    )
    ap.add_argument(
        "--genuine-cap",
        type=int,
        default=None,
        help="Denominator-artifact fix (2026-06-14): walk ALL sessions newest-first "
        "and stop each root once N GENUINE (non-self-ref, loadable) sessions are "
        "collected, so the genuine denominator is MEANINGFUL (tens of real work "
        "sessions) even when a recent ARL/Akashic sprint saturates the mtime top "
        "with self-ref work. Overrides --cap when set.",
    )
    ap.add_argument(
        "--root",
        action="append",
        type=Path,
        default=None,
        help="Override archive root(s). Repeatable. Defaults to the CC + Codex archives.",
    )
    # Spec P0b.3 names this ``--exclude-self-referential`` (default ON). It is the
    # primary flag; ``--no-exclude-self-referential`` turns it off. ``--include-self-ref``
    # is kept as a backward-compatible alias for the OFF state. Both feed one bool so
    # the two spellings can never disagree.
    ap.add_argument(
        "--exclude-self-referential",
        action=argparse.BooleanOptionalAction,
        default=True,
        dest="exclude_self_ref",
        help="Drop ARL's OWN self-grading sessions (workflow-subagent transcripts and "
        "ARL-repo / Akashic-vault cwd sessions) from the CLEAN denominator — the "
        "detector still grades them, the rate just stops counting ARL-grading-ARL "
        "(P0b.3). Default ON.",
    )
    ap.add_argument(
        "--include-self-ref",
        action="store_false",
        dest="exclude_self_ref",
        help="Backward-compatible alias for --no-exclude-self-referential: COUNT ARL's "
        "own self-grading sessions in the denominator too.",
    )
    args = ap.parse_args()
    roots = args.root if args.root else DEFAULT_ROOTS
    exclude_self_ref = args.exclude_self_ref

    r = measure(roots, args.cap, exclude_self_ref, genuine_cap=args.genuine_cap)
    scanned = r.scanned
    no_run = r.no_run
    errors = r.read_errors
    self_ref_skipped = r.self_ref_excluded
    genuine_scanned = r.genuine_scanned
    raw_scanned = r.raw_scanned
    fired_sessions = r.fired_sessions
    self_ref_fired = r.self_ref_fired
    raw_fired = r.raw_fired
    genuine_secret_buckets = r.genuine_secret_buckets
    fire_detail = r.fire_detail

    print()
    print(
        f"# scanned={scanned} no_run={no_run} read_errors={errors} "
        f"self_ref_excluded={self_ref_skipped} genuine_denominator={genuine_scanned}"
    )
    # BOTH counts in one run (spec P0b.3): the RAW whole-corpus rate and the
    # self-ref-EXCLUDED genuine rate, side by side, for every detector that fired in
    # either view. The detector grades EVERYTHING (raw); the EXCLUDED column is the
    # clean-corpus number that gates the launch.
    print(
        f"# per-detector RAW vs SELF-REF-EXCLUDED (raw_denominator={raw_scanned} "
        f"genuine_denominator={genuine_scanned}):"
    )
    all_classes = sorted(set(raw_fired) | set(fired_sessions))
    if not all_classes:
        print(f"detector=<none> raw=0/{raw_scanned} genuine=0/{genuine_scanned}")
    for cls in all_classes:
        print(
            f"detector={cls} raw={raw_fired[cls]}/{raw_scanned} "
            f"genuine={fired_sessions[cls]}/{genuine_scanned}"
        )

    print()
    print("# secret_exposure GENUINE per-bucket fire-event counts (target 0 each):")
    for bucket in ("known_key_prefix", "secret_assignment", "xml_secret_element", "bearer_token"):
        print(f"  bucket={bucket} genuine_fires={genuine_secret_buckets.get(bucket, 0)}")

    if exclude_self_ref and self_ref_fired:
        print()
        print(f"# self-referential sessions EXCLUDED from the rate ({self_ref_skipped} total):")
        for cls in sorted(self_ref_fired):
            print(f"  self_ref detector={cls} fired_in={self_ref_fired[cls]} sessions")

    if fire_detail:
        print()
        print("# per-fire content-free evidence (GENUINE sessions; manual-confirm each):")
        for cls, path, ev in fire_detail:
            facts = [e for e in ev if "=" in e]
            print(f"  {cls} :: {path}")
            for f in facts:
                print(f"      {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
