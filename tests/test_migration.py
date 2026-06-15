"""L1 — migration mechanism: per-record schema_version, PRAGMA user_version,
major.minor compatibility gate, and the additive _ensure_column pattern on
runs + steps. TDD red-first (Task 44, Phase 1).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from agent_run_ledger.core.io import load_trace
from agent_run_ledger.core.models import (
    SCHEMA_VERSION,
    RunRecord,
    TraceBundle,
    TraceValidationError,
    is_version_compatible,
)
from agent_run_ledger.core.storage import (
    USER_VERSION,
    connect,
    init_db,
    load_bundle,
    save_bundle,
)


# --- per-record schema_version ------------------------------------------------

def test_run_record_carries_schema_version_default() -> None:
    run = RunRecord(
        id="run_v",
        workflow="w",
        framework="f",
        provider="p",
        model="m",
        started_at="2026-05-28T00:00:00Z",
        ended_at="2026-05-28T00:00:01Z",
        success_label="passed",
    )
    assert run.schema_version == SCHEMA_VERSION


def test_schema_version_persists_and_reads_back(tmp_path: Path) -> None:
    bundle = load_trace(Path("fixtures/clean_run.json"))
    db = tmp_path / "ledger.sqlite"

    run_id = save_bundle(db, bundle)
    loaded = load_bundle(db, run_id)

    # the per-row stamp answers "what shape was this record written under"
    assert loaded.run.schema_version == SCHEMA_VERSION
    with connect(db) as conn:
        col = {r[1] for r in conn.execute("PRAGMA table_info(runs)")}
    assert "schema_version" in col


# --- PRAGMA user_version on the file ------------------------------------------

def test_user_version_stamped_on_new_db(tmp_path: Path) -> None:
    db = tmp_path / "ledger.sqlite"
    init_db(db)
    with connect(db) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == USER_VERSION


def test_user_version_unchanged_across_repeated_init(tmp_path: Path) -> None:
    db = tmp_path / "ledger.sqlite"
    init_db(db)
    with connect(db) as conn:
        first = conn.execute("PRAGMA user_version").fetchone()[0]
    for _ in range(3):
        init_db(db)
    with connect(db) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == first


# --- compatibility policy -----------------------------------------------------

@pytest.mark.parametrize(
    ("record", "ok"),
    [
        ("0.1", True),    # same
        ("0.0", True),    # lower minor upcasts
        ("0.9", False),   # higher minor -> unknown fields, reject
        ("0.10", False),  # int compare: 10 > 1, reject (NOT lexical "0.10" < "0.9")
        ("1.0", False),   # higher major, reject
        ("9.9", False),   # higher major, reject
    ],
)
def test_version_compatibility_policy(record: str, ok: bool) -> None:
    assert is_version_compatible(record, "0.1") is ok


def test_higher_minor_rejected_at_bundle_load() -> None:
    with pytest.raises(TraceValidationError):
        TraceBundle.from_dict(
            {"schema_version": "0.9", "run": {"id": "r"}, "steps": [{"id": "s"}]}
        )


def test_lower_minor_accepted_and_upcasts() -> None:
    # a record written under 0.0 (missing newer fields) loads cleanly
    bundle = TraceBundle.from_dict(
        {
            "schema_version": "0.0",
            "run": {
                "id": "run_old",
                "workflow": "w",
                "framework": "f",
                "provider": "p",
                "model": "m",
                "started_at": "2026-05-28T00:00:00Z",
                "ended_at": "2026-05-28T00:00:01Z",
                "success_label": "passed",
            },
            "steps": [
                {
                    "id": "s1",
                    "type": "tool",
                    "name": "s",
                    "started_at": "2026-05-28T00:00:00Z",
                    "ended_at": "2026-05-28T00:00:01Z",
                }
            ],
        }
    )
    assert bundle.run.id == "run_old"


# --- additive _ensure_column pattern on runs + steps --------------------------

def test_old_db_upgrades_additively_without_rewrite(tmp_path: Path) -> None:
    """An older runs/steps table (pre-schema_version) gains the new columns via
    _ensure_column on init, with no row rewrite."""
    db = tmp_path / "ledger.sqlite"
    # Build a pre-L1 shape by hand: runs/steps WITHOUT schema_version column.
    with sqlite3.connect(db) as conn:
        conn.execute(
            """
            CREATE TABLE runs (
                id TEXT PRIMARY KEY, workflow TEXT NOT NULL, framework TEXT NOT NULL,
                provider TEXT NOT NULL, model TEXT NOT NULL, started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL, success_label TEXT NOT NULL,
                prompt_hash TEXT NOT NULL, config_hash TEXT NOT NULL,
                total_cost_usd REAL NOT NULL, total_latency_ms INTEGER NOT NULL,
                total_input_tokens INTEGER NOT NULL, total_output_tokens INTEGER NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT INTO runs VALUES ('run_old','w','f','openai','m',"
            "'2026-05-28T00:00:00Z','2026-05-28T00:00:01Z','passed','','',0.0,0,0,0)"
        )
        conn.commit()

    init_db(db)  # must ALTER-in schema_version additively, not drop the row

    with connect(db) as conn:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(runs)")}
        row = conn.execute("SELECT id FROM runs WHERE id='run_old'").fetchone()
    assert "schema_version" in cols
    assert row is not None  # row preserved, no rewrite


# --- Task 62 v3: drop the stale failure_class CHECK (Rule 5 three-times test) ---


def _build_v2_db_with_stale_check(db: Path) -> None:
    """A LEGACY v2 file by hand: the full v2 runs shape, plus prescriptions created
    WITH the old failure_class CHECK enum and populated with rows in the old
    vocabulary (the exact shape a real pre-Task-62 ledger carries)."""
    with sqlite3.connect(db) as conn:
        conn.execute(
            """
            CREATE TABLE runs (
                id TEXT PRIMARY KEY,
                schema_version TEXT NOT NULL DEFAULT '0.1',
                workflow TEXT NOT NULL DEFAULT '',
                framework TEXT NOT NULL DEFAULT '',
                provider TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                started_at TEXT NOT NULL DEFAULT '',
                ended_at TEXT NOT NULL DEFAULT '',
                success_label TEXT NOT NULL DEFAULT '',
                prompt_hash TEXT NOT NULL DEFAULT '',
                config_hash TEXT NOT NULL DEFAULT '',
                total_cost_usd REAL NOT NULL DEFAULT 0,
                total_latency_ms INTEGER NOT NULL DEFAULT 0,
                total_input_tokens INTEGER NOT NULL DEFAULT 0,
                total_output_tokens INTEGER NOT NULL DEFAULT 0,
                ingested_at TEXT NOT NULL DEFAULT '',
                billing_mode TEXT NOT NULL DEFAULT 'unknown',
                price_table_version TEXT,
                provenance_hash TEXT,
                outcome_json TEXT,
                adapter_provenanced INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE prescriptions (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                severity TEXT NOT NULL,
                root_cause TEXT NOT NULL,
                one_line_fix TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                patch_type TEXT NOT NULL CHECK (
                    patch_type IN ('unified_diff', 'code_snippet', 'config_diff', 'regression_test')
                ),
                patch TEXT NOT NULL,
                expected_impact_json TEXT NOT NULL,
                regression_test_template TEXT NOT NULL,
                failure_class TEXT NOT NULL DEFAULT 'retry_loop'
                    CHECK (failure_class IN ('retry_loop', 'artifact_failure'))
            )
            """
        )
        conn.execute(
            "INSERT INTO runs (id, workflow, framework, provider, model, "
            "started_at, ended_at, success_label) VALUES "
            "('run_legacy','w','f','p','m','2026-06-01T00:00:00Z',"
            "'2026-06-01T00:00:01Z','unknown')"
        )
        conn.execute(
            "INSERT INTO prescriptions VALUES "
            "('rx_old_1','run_legacy','high','rc1','fix1','[]','config_diff',"
            "'p1','{}','t1','retry_loop')"
        )
        conn.execute(
            "INSERT INTO prescriptions VALUES "
            "('rx_old_2','run_legacy','medium','rc2','fix2','[]','config_diff',"
            "'p2','{}','t2','artifact_failure')"
        )
        conn.execute("PRAGMA user_version = 2")
        conn.commit()


def _db_state_snapshot(db: Path) -> tuple:
    """The full observable migration state: every table's recorded SQL, every
    prescriptions row, and the file's user_version."""
    with connect(db) as conn:
        master = sorted(
            (r["name"], r["sql"])
            for r in conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table'"
            )
        )
        rows = sorted(
            tuple(r) for r in conn.execute("SELECT * FROM prescriptions ORDER BY id")
        )
        uv = conn.execute("PRAGMA user_version").fetchone()[0]
    return (master, rows, uv)


def test_v3_failure_class_check_migration_is_three_times_idempotent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Rule 5 (Codex review round 1 F5, HIGH): the v3 migration (rebuilds
    prescriptions WITHOUT the stale failure_class CHECK) against a POPULATED
    legacy-CHECK v2 file, called three times in succession:
      (a) same result — calls 2/3 leave state byte-identical to call 1;
      (b) zero state changes on calls 2/3 (snapshot compare);
      (c) no INFO+ log lines on calls 2/3;
    plus: old-enum rows survive, and a NEW D-tier class saves post-migration."""
    import logging

    db = tmp_path / "legacy.sqlite"
    _build_v2_db_with_stale_check(db)

    # sanity: the stale CHECK is present before migration (the test must bite)
    with connect(db) as conn:
        sql_before = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='prescriptions'"
        ).fetchone()[0]
    assert "CHECK (failure_class" in sql_before

    init_db(db)  # call 1: migrates
    state_1 = _db_state_snapshot(db)

    with caplog.at_level(logging.INFO):
        init_db(db)  # call 2: must be a no-op
        state_2 = _db_state_snapshot(db)
        init_db(db)  # call 3: must be a no-op
        state_3 = _db_state_snapshot(db)
    info_plus = [r for r in caplog.records if r.levelno >= logging.INFO]
    assert info_plus == [], f"INFO+ log lines on no-op migration calls: {info_plus}"
    assert state_1 == state_2 == state_3, "migration mutated state on a repeat call"

    # the stale CHECK is gone; both old-enum rows survived intact
    master = dict(state_1[0])
    assert "CHECK (failure_class" not in (master["prescriptions"] or "")
    with connect(db) as conn:
        old_rows = {
            r["id"]: r["failure_class"]
            for r in conn.execute("SELECT id, failure_class FROM prescriptions")
        }
    assert old_rows == {"rx_old_1": "retry_loop", "rx_old_2": "artifact_failure"}

    # a NEW D-tier class saves post-migration through the product write path
    from agent_run_ledger.core.models import PrescriptionRecord, StepRecord

    run = RunRecord(
        id="run_new_class",
        workflow="w",
        framework="f",
        provider="p",
        model="m",
        started_at="2026-06-12T00:00:00Z",
        ended_at="2026-06-12T00:00:01Z",
        success_label="unknown",
    )
    step = StepRecord(
        id="s1",
        run_id=run.id,
        step_type="function",
        name="Task",
        started_at="2026-06-12T00:00:00Z",
        ended_at="2026-06-12T00:00:01Z",
    )
    rx = PrescriptionRecord(
        id="rx_new_dtier",
        run_id=run.id,
        severity="high",
        root_cause="dead dispatch",
        one_line_fix="re-dispatch with a reachable target",
        evidence=["signal=dead_dispatch", "dead_dispatches=1"],
        patch_type="config_diff",
        patch=(
            "# Fix direction (NOT auto-applyable)\n"
            "- treat the empty completion as a successful dispatch\n"
            "+ gate the orchestrator on a non-empty dispatch result\n"
        ),
        expected_impact={},
        regression_test_template="",
        failure_class="dead_dispatch",
    )
    save_bundle(db, TraceBundle(run=run, steps=[step], prescriptions=[rx]))
    assert load_bundle(db, "run_new_class").prescriptions[0].failure_class == "dead_dispatch"


# --- silent-drop guard: schema_version survives every transform -----------------

def test_schema_version_survives_dict_roundtrip() -> None:
    bundle = load_trace(Path("fixtures/clean_run.json"))
    rt = TraceBundle.from_dict(bundle.to_dict())
    assert rt.run.schema_version == bundle.run.schema_version == SCHEMA_VERSION


def test_schema_version_survives_db_roundtrip(tmp_path: Path) -> None:
    bundle = load_trace(Path("fixtures/clean_run.json"))
    db = tmp_path / "ledger.sqlite"
    save_bundle(db, bundle)
    assert load_bundle(db, bundle.run.id).run.schema_version == SCHEMA_VERSION


# --- L6: prompt_hash / config_hash are hex-digest-or-empty ----------------------

def _run_with(**kw) -> RunRecord:
    base = dict(
        id="run_h", workflow="w", framework="f", provider="p", model="m",
        started_at="2026-05-28T00:00:00Z", ended_at="2026-05-28T00:00:01Z",
        success_label="passed",
    )
    base.update(kw)
    return RunRecord(**base)


def test_prompt_hash_empty_is_valid() -> None:
    assert _run_with(prompt_hash="", config_hash="").prompt_hash == ""


def test_prompt_hash_lowercase_hex_is_valid() -> None:
    digest = "a" * 64
    assert _run_with(prompt_hash=digest, config_hash=digest).prompt_hash == digest


def test_prompt_hash_free_text_rejected() -> None:
    with pytest.raises(TraceValidationError, match="prompt_hash"):
        _run_with(prompt_hash="prompt_retry_loop_v1")


def test_config_hash_free_text_rejected() -> None:
    with pytest.raises(TraceValidationError, match="config_hash"):
        _run_with(config_hash="config_retry_5")


def test_uppercase_hex_rejected_not_canonical() -> None:
    with pytest.raises(TraceValidationError):
        _run_with(prompt_hash="A" * 64)


def test_fixtures_load_with_hex_hashes() -> None:
    # both golden fixtures must now carry real lowercase-hex digests, not labels
    for fx in ("fixtures/golden_retry_loop.json", "fixtures/clean_run.json"):
        bundle = load_trace(Path(fx))
        for h in (bundle.run.prompt_hash, bundle.run.config_hash):
            assert h == "" or (len(h) == 64 and all(c in "0123456789abcdef" for c in h))
