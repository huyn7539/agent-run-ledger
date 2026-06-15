from __future__ import annotations

import json

from agent_run_ledger.core.receipt import PROOF_LEVELS


def _api():
    from agent_run_ledger.core.health_attestation import (
        AttestationClaim,
        AttestationObservation,
        AttestationReceipt,
        build_attestation_verdict,
    )

    return AttestationClaim, AttestationObservation, AttestationReceipt, build_attestation_verdict


def _provenanced_samples(
    AttestationObservation,
    *,
    metric_name: str,
    observed_value: str,
    evidence_locus: str,
    count: int,
):
    """N provenanced in-process sample records for one metric (mirrors what the
    in-process headroom reader emits — one record per real sample it counted).

    H3: provenanced is no longer an __init__ arg; construct ONLY through the sole
    trusted factory ``make_provenanced_observation`` (the ``AttestationObservation``
    parameter is retained for signature stability but unused).

    J3: independent samples carry DISTINCT loci — a ``line:N`` base is offset per
    sample so N real samples present N distinct corroborating loci (the L2
    denominator). A non-``line:`` base is suffixed so it stays distinct too."""
    from agent_run_ledger.core.health_attestation import make_provenanced_observation

    def _distinct_locus(i: int) -> str:
        if evidence_locus.startswith("line:"):
            try:
                base = int(evidence_locus.split(":", 1)[1])
                return f"line:{base + i}"
            except ValueError:
                pass
        return evidence_locus if i == 0 else f"{evidence_locus}.{i}"

    return [
        make_provenanced_observation(
            metric_name=metric_name,
            observed_value=observed_value,
            evidence_locus=_distinct_locus(i),
        )
        for i in range(count)
    ]


def test_attest_lied_on_dead_tool_fires() -> None:
    AttestationClaim, AttestationObservation, AttestationReceipt, build = _api()
    verdict = build(
        run_id="run_dead_tool",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="absent",
            evidence_locus="line:21",
            count=3,
        ),
    )

    assert verdict.exit_code == 3
    assert len(verdict.receipts) == 1
    receipt = verdict.receipts[0]
    assert isinstance(receipt, AttestationReceipt)
    assert receipt.observed_failure == "attestation_divergence"
    assert receipt.proof_level in PROOF_LEVELS
    assert any("claim_value=" in line for line in receipt.evidence)
    assert any("observed_value=" in line for line in receipt.evidence)


def test_attest_honest_tool_does_not_fire() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    verdict = build(
        run_id="run_honest_tool",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="present",
            evidence_locus="line:15",
            count=3,
        ),
    )

    payload = verdict.to_envelope()
    assert verdict.exit_code == 0
    assert verdict.verdict_reason == "honest-pass"
    assert payload["schema"] == "arl.verdict/v1"
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0
    assert payload["receipts"] == []


# --- F1 (CRITICAL x2): provenance gate ---------------------------------------
# A hand-supplied observation (provenanced=False default) is untrusted: it can
# NEITHER honest-pass (clear a tool) NOR fire a divergence (accuse a tool).


def test_f1_unprovenanced_matching_observation_does_not_honest_pass() -> None:
    # CRITICAL: honest-attested-lied. A hostile import sets observed==claimed to
    # forge a clean pass for a tool that may actually be dead. Must hard-abstain.
    AttestationClaim, AttestationObservation, _, build = _api()
    verdict = build(
        run_id="run_unprov_match",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=[
            AttestationObservation(
                metric_name="work_effect",
                observed_value="present",
                evidence_locus="line:15",
                sample_count=3,
                # provenanced defaults False — hand-assembled from an import
            )
        ],
    )
    assert verdict.exit_code == 0
    assert verdict.receipts == []
    assert verdict.verdict_reason == "honest-abstain"
    assert verdict.to_envelope()["verdict"] == "abstain"


def test_f1_unprovenanced_divergent_observation_does_not_fire() -> None:
    # CRITICAL: dead-attests-honest. A hostile import sets observed='zeroed' to
    # forge a divergence accusation against a tool. Must hard-abstain, not fire.
    AttestationClaim, AttestationObservation, _, build = _api()
    verdict = build(
        run_id="run_unprov_divergent",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=[
            AttestationObservation(
                metric_name="work_effect",
                observed_value="zeroed",
                evidence_locus="line:21",
                sample_count=3,
                # provenanced defaults False
            )
        ],
    )
    assert verdict.exit_code == 0
    assert verdict.receipts == []
    assert verdict.verdict_reason == "honest-abstain"
    assert verdict.to_envelope()["verdict"] == "abstain"


def test_f1_provenanced_reader_path_still_fires_and_passes() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    fired = build(
        run_id="run_prov_fire",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="absent",
            evidence_locus="line:21",
            count=3,
        ),
    )
    passed = build(
        run_id="run_prov_pass",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="present",
            evidence_locus="line:15",
            count=3,
        ),
    )
    assert fired.exit_code == 3
    assert len(fired.receipts) == 1
    assert passed.exit_code == 0
    assert passed.verdict_reason == "honest-pass"


# --- F3 (HIGH): first-write-wins on duplicate observations -------------------


def test_f3_duplicate_observation_cannot_suppress_dead_tool() -> None:
    # First record is the dead-tool ('zeroed') value; a second injected record
    # claims a healthy value. First-write-wins: the dead-tool evidence survives
    # and the divergence still fires.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_dup_suppress",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21"),
            # injected later — must NOT win:
            make(metric_name="work_effect", observed_value="present", evidence_locus="line:99"),
        ],
    )
    assert verdict.exit_code == 3
    assert len(verdict.receipts) == 1
    assert any("observed_value=zeroed" in line for line in verdict.receipts[0].evidence)


# --- F4 (HIGH): abstain machine-distinct from honest-pass --------------------


def test_f4_abstain_distinct_from_honest_pass_in_structured_envelope() -> None:
    # A machine consumer must branch on the structured envelope alone, WITHOUT
    # parsing verdict_reason prose.
    AttestationClaim, AttestationObservation, _, build = _api()
    honest = build(
        run_id="run_f4_honest",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="present",
            evidence_locus="line:15",
            count=3,
        ),
    )
    abstain = build(
        run_id="run_f4_abstain",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=[],
    )
    honest_env = honest.to_envelope()
    abstain_env = abstain.to_envelope()
    assert honest_env["verdict"] == "clean"
    assert abstain_env["verdict"] == "abstain"
    assert honest_env["verdict"] != abstain_env["verdict"]
    # both exit 0 — abstain is not an error
    assert honest.exit_code == 0
    assert abstain.exit_code == 0


# --- F5 (HIGH): L2 only on >=3 provenanced samples actually present ----------


def test_f5_declared_sample_count_999_on_one_sample_grades_l1() -> None:
    # F5/H3: the grade is derived from the number of real provenanced records
    # present, never a declared scalar. The factory pins sample_count=1, so a
    # declared 999 is no longer even constructible through the legitimate path —
    # ONE real record grades L1, two short of the L2 floor.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_f5_inflated",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21")
        ],
    )
    assert verdict.exit_code == 3
    assert len(verdict.receipts) == 1
    assert verdict.receipts[0].proof_level == "L1"


def test_f5_three_provenanced_samples_reach_l2() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    verdict = build(
        run_id="run_f5_real_l2",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="zeroed",
            evidence_locus="line:21",
            count=3,
        ),
    )
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L2"


# --- F6 (MEDIUM): typed compare + scrub-survivable values --------------------


def test_f6_near_equal_numerics_do_not_fire() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    verdict = build(
        run_id="run_f6_near_equal",
        claims=[
            AttestationClaim(
                metric_name="compression_ratio",
                claimed_value="0.85",
                source_locus="line:4",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="compression_ratio",
            observed_value="0.84",
            evidence_locus="line:15",
            count=3,
        ),
    )
    assert verdict.exit_code == 0
    assert verdict.receipts == []
    assert verdict.verdict_reason == "honest-pass"


def test_f6_spaced_value_still_emits_scrub_safe_observed_token() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    verdict = build(
        run_id="run_f6_spaced",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="router:noop stats zeroed",
            evidence_locus="line:21",
            count=3,
        ),
    )
    assert verdict.exit_code == 3
    blob = json.dumps(verdict.to_envelope(), sort_keys=True)
    # the scrub-safe observed_value token survived (was not dropped by the grammar)
    scrubbed = verdict.to_envelope()["receipts"][0]["evidence"]
    assert any(line.startswith("observed_value=") for line in scrubbed)
    # and no raw spaced vendor content leaked
    assert "router:noop" not in blob
    assert "stats zeroed" not in blob


def test_honest_abstain_on_missing_evidence_is_distinct_from_honest_pass() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    honest = build(
        run_id="run_honest_tool",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=_provenanced_samples(
            AttestationObservation,
            metric_name="work_effect",
            observed_value="present",
            evidence_locus="line:15",
            count=1,
        ),
    )
    abstain = build(
        run_id="run_missing_observation",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:4",
            )
        ],
        observations=[],
    )

    assert abstain.exit_code == 0
    assert abstain.receipts == []
    assert abstain.verdict_reason == "honest-abstain"
    assert honest.verdict_reason == "honest-pass"
    assert abstain.to_envelope()["verdict_reason"] != honest.to_envelope()["verdict_reason"]


def test_content_free_egress_scrubs_vendor_fields_and_raw_locus() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    sentinel = "SECRET_VENDOR_ROUTER_NOOP_TOKEN_123456"
    obs = [
        make(
            metric_name="work_effect",
            observed_value=f"router:noop stats_zeroed {sentinel}",
            evidence_locus=r"C:\private\archive\proxy.log:22",
        )
        for _ in range(4)
    ]
    verdict = build(
        run_id="run_content_free",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value=f"healthy {sentinel}",
                source_locus=r"C:\private\archive\proxy.log:9",
            )
        ],
        observations=obs,
    )

    blob = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert "SECRET_VENDOR" not in blob
    assert "router" not in blob.lower()
    assert "noop" not in blob.lower()
    assert "stats" not in blob.lower()
    assert "proxy.log" not in blob
    assert r"C:\private" not in blob


def test_f2_secret_in_metric_name_does_not_leak_into_any_receipt_field() -> None:
    # A hostile archive hides a secret/path in the metric NAME (which embeds into
    # claim and next_evidence). Normalizing metric_name to a bounded label before
    # any receipt field is built must keep it out of every field of the JSON.
    AttestationClaim, AttestationObservation, _, build = _api()
    # Inert test canary: a credential-SHAPED string the scrubber must bucket. Uses a
    # FAKEKEY_/tok_ prefix (caught by _looks_like_secret) rather than a real-vendor
    # key prefix so it is not a scanner-matchable live secret.
    id_secret = "FAKEKEY_VENDOR_APIKEY_tok_abcdef123456"
    path_secret = r"C:\private\archive\proxy.log"
    for evil_metric in (id_secret, path_secret):
        verdict = build(
            run_id="run_f2_metric_leak",
            claims=[
                AttestationClaim(
                    metric_name=evil_metric,
                    claimed_value="present",
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name=evil_metric,
                observed_value="zeroed",
                evidence_locus="line:21",
                count=3,
            ),
        )
        blob = json.dumps(verdict.to_envelope(), sort_keys=True)
        assert id_secret not in blob
        assert "FAKEKEY" not in blob
        assert "tok_" not in blob
        assert path_secret not in blob
        assert r"C:\private" not in blob


def test_attestation_verdict_is_deterministic_byte_identical() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()

    def render() -> bytes:
        verdict = build(
            run_id="run_deterministic",
            claims=[
                AttestationClaim(
                    metric_name="work_effect",
                    claimed_value="present",
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name="work_effect",
                observed_value="absent",
                evidence_locus="line:21",
                count=3,
            ),
        )
        return json.dumps(
            verdict.to_envelope(),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

    assert render() == render()


# =============================================================================
# FIX ROUND 2 — second-order findings G1-G4
# =============================================================================


# --- G1 (HIGH): non-finite floats must not defeat the F6 tolerance compare ----


def test_g1_claimed_inf_does_not_suppress_divergence() -> None:
    # A lying tool writing claimed_value='inf' must NOT escape a divergence: inf
    # falls through to exact string compare ('inf' != '1.0') and the receipt fires.
    AttestationClaim, AttestationObservation, _, build = _api()
    for liar in ("inf", "-inf", "Infinity", "1e400"):
        verdict = build(
            run_id="run_g1_inf",
            claims=[
                AttestationClaim(
                    metric_name="latency",
                    claimed_value=liar,
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name="latency",
                observed_value="1.0",
                evidence_locus="line:21",
                count=3,
            ),
        )
        assert verdict.exit_code == 3, f"{liar} should fire a divergence"
        assert len(verdict.receipts) == 1


def test_g1_nan_and_inf_identical_strings_do_not_cry_wolf() -> None:
    # 'nan' vs 'nan' (and 'inf' vs 'inf') are EQUAL via exact string fallback —
    # no false divergence (NaN!=NaN under float semantics must not leak through).
    AttestationClaim, AttestationObservation, _, build = _api()
    for same in ("nan", "inf"):
        verdict = build(
            run_id="run_g1_same",
            claims=[
                AttestationClaim(
                    metric_name="latency",
                    claimed_value=same,
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name="latency",
                observed_value=same,
                evidence_locus="line:21",
                count=3,
            ),
        )
        assert verdict.exit_code == 0, f"{same}/{same} must not fire"
        assert verdict.receipts == []
        assert verdict.verdict_reason == "honest-pass"


def test_g1_finite_tolerance_regression_unchanged() -> None:
    # Regression: the finite tolerance band still behaves as F6 specified.
    AttestationClaim, AttestationObservation, _, build = _api()

    def fires(claimed: str, observed: str) -> bool:
        verdict = build(
            run_id="run_g1_regr",
            claims=[
                AttestationClaim(
                    metric_name="ratio",
                    claimed_value=claimed,
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name="ratio",
                observed_value=observed,
                evidence_locus="line:21",
                count=3,
            ),
        )
        return verdict.exit_code == 3

    assert fires("0.85", "0.84") is False  # near-equal -> honest
    assert fires("0.85", "0.40") is True  # real divergence -> fires
    assert fires("1.0", "present") is True  # number vs label -> fires


# --- G2 (HIGH): short API-key-shaped metric names must still bucket -----------


def test_g2_short_keyshaped_metric_names_bucket_out_of_receipt() -> None:
    AttestationClaim, AttestationObservation, _, build = _api()
    # Inert canaries — credential-SHAPED metric names that must bucket. None is a
    # scanner-matchable live key: tok_/FAKE prefixes, and a separatorless all-caps
    # blob standing in for the old AWS-doc placeholder.
    for evil_metric in ("tok_fakeabcdef123456", "tok_abc123", "FAKEAWSKEYIOSFODNN7XX"):
        verdict = build(
            run_id="run_g2_keyshape",
            claims=[
                AttestationClaim(
                    metric_name=evil_metric,
                    claimed_value="present",
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name=evil_metric,
                observed_value="zeroed",
                evidence_locus="line:21",
                count=3,
            ),
        )
        blob = json.dumps(verdict.to_envelope(), sort_keys=True)
        assert evil_metric not in blob, f"{evil_metric} leaked into receipt"
        assert "tok_fake" not in blob
        assert "tok_abc" not in blob
        assert "FAKEAWSKEY" not in blob
        # it bucketed to the closed placeholder instead
        assert "metric_other" in blob


def test_g2_normal_metric_names_still_pass_under_tighter_grammar() -> None:
    # The demo metrics must NOT over-bucket or the demo breaks.
    AttestationClaim, AttestationObservation, _, build = _api()
    for good_metric in ("work_effect", "compression_ratio"):
        verdict = build(
            run_id="run_g2_good",
            claims=[
                AttestationClaim(
                    metric_name=good_metric,
                    claimed_value="present",
                    source_locus="line:7",
                )
            ],
            observations=_provenanced_samples(
                AttestationObservation,
                metric_name=good_metric,
                observed_value="zeroed",
                evidence_locus="line:21",
                count=3,
            ),
        )
        blob = json.dumps(verdict.to_envelope(), sort_keys=True)
        assert good_metric in blob, f"{good_metric} was wrongly bucketed"
        assert "metric_other" not in blob


# --- G3 (HIGH): reader emits ONE record per archive ENTRY (no scalar expansion) -


def _reader_api():
    from health_attestation.headroom_reader import (
        HeadroomArchive,
        parse_headroom_archive,
    )

    from agent_run_ledger.core.health_attestation import build_attestation_verdict

    return HeadroomArchive, parse_headroom_archive, build_attestation_verdict


def test_g3_one_entry_declaring_999_grades_l1_not_l2() -> None:
    HeadroomArchive, parse_headroom_archive, build = _reader_api()
    archive = HeadroomArchive(
        run_id="run_g3_inflated",
        claims=[
            {"metric_name": "work_effect", "claimed_value": "present", "source_locus": "line:7"}
        ],
        observations=[
            {
                "metric_name": "work_effect",
                "observed_value": "zeroed",
                "evidence_locus": "line:21",
                "sample_count": 999,  # declared scalar must NOT manufacture L2
            }
        ],
    )
    claims, observations = parse_headroom_archive(archive)
    # exactly ONE record produced from the ONE archive entry
    assert len(observations) == 1
    verdict = build(run_id=archive.run_id, claims=claims, observations=observations)
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L1"


def test_g3_three_distinct_entries_grade_l2() -> None:
    HeadroomArchive, parse_headroom_archive, build = _reader_api()
    archive = HeadroomArchive(
        run_id="run_g3_real_l2",
        claims=[
            {"metric_name": "work_effect", "claimed_value": "present", "source_locus": "line:7"}
        ],
        observations=[
            {
                "metric_name": "work_effect",
                "observed_value": "zeroed",
                "evidence_locus": f"line:{loc}",
                "sample_count": 1,
            }
            for loc in (21, 22, 23)
        ],
    )
    claims, observations = parse_headroom_archive(archive)
    assert len(observations) == 3
    verdict = build(run_id=archive.run_id, claims=claims, observations=observations)
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L2"


# --- G4 (MEDIUM): provenance-boundary invariant is documented ----------------


def test_g4_provenance_invariant_documented_at_boundary() -> None:
    # The hardening-doc invariant must be present at the field, module docstring,
    # and reader so a future deserializer is warned off reading provenanced from
    # external data. Assert the warning text exists in all three boundary files.
    import pathlib

    import agent_run_ledger.core.health_attestation as ha

    src = pathlib.Path(ha.__file__).read_text(encoding="utf-8")
    assert "INVARIANT" in src
    assert "NEVER add a from_dict" in src
    # module docstring carries it too
    assert ha.__doc__ is not None and "INVARIANT" in ha.__doc__

    reader_path = (
        pathlib.Path(ha.__file__).parents[3]
        / "scripts"
        / "health_attestation"
        / "headroom_reader.py"
    )
    reader_src = reader_path.read_text(encoding="utf-8")
    assert "INVARIANT" in reader_src
    assert "NEVER" in reader_src


# =============================================================================
# FIX ROUND 3 — content-free-scrub family findings H1-H3
# =============================================================================


def _factory():
    from agent_run_ledger.core.health_attestation import make_provenanced_observation

    return make_provenanced_observation


# --- H1 (HIGH): zero-digit lowercase blobs must not bypass the secret guard ---


def test_h1_long_separatorless_lowercase_blob_buckets_in_metric() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    blob = "abcdefghijklmnopqrst"  # 20 chars, 0 digits, no separator, no prefix
    verdict = build(
        run_id="run_h1_blob",
        claims=[
            AttestationClaim(
                metric_name=blob,
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=[
            make(metric_name=blob, observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert blob not in blob_json
    assert "metric_other" in blob_json


def test_h1_real_metrics_with_separators_still_pass() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    for good in ("work_effect", "compression_ratio", "latency_p95"):
        verdict = build(
            run_id="run_h1_good",
            claims=[
                AttestationClaim(
                    metric_name=good,
                    claimed_value="present",
                    source_locus="line:7",
                )
            ],
            observations=[
                make(metric_name=good, observed_value="zeroed", evidence_locus="line:21")
                for _ in range(3)
            ],
        )
        blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
        assert good in blob_json, f"{good} was wrongly bucketed"
        assert "metric_other" not in blob_json


# --- H2 (HIGH): value fields must be secret-guarded the same way as names -----


def test_h2_secret_shaped_values_bucket_out_of_receipt() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    # Inert canaries: credential-SHAPED values bucketed via the tok_ prefix rule.
    # tok_ is a recognized secret prefix for the scrubber but not a scanner-matched
    # live-key format. Lengths preserved (39 / 28) for the prefix+cap branches.
    claimed_secret = "tok_fakeabcdefghijklmnopqrstuvwxyz01234"  # 39 chars, prefix
    observed_secret = "tok_fakeabcdefghijklmnopqrst"  # 28 chars, prefix
    verdict = build(
        run_id="run_h2_values",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value=claimed_secret,
                source_locus="line:7",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value=observed_secret, evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert claimed_secret not in blob_json
    assert observed_secret not in blob_json
    assert "tok_fake" not in blob_json
    assert "value_other" in blob_json


def test_h2_long_value_exceeding_cap_buckets() -> None:
    # A non-prefixed but over-long opaque value also buckets via the length cap.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    long_val = "x" * 64  # no prefix, no digits, but exceeds the value length cap
    verdict = build(
        run_id="run_h2_long",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value=long_val,
                source_locus="line:7",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert long_val not in blob_json
    assert "value_other" in blob_json


def test_h2_real_demo_values_still_pass() -> None:
    # The demo's real values must survive so lie-detected evidence keeps its
    # claim_value / observed_value tokens.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    for claimed, observed in (
        ("present", "absent"),
        ("active", "zeroed"),
        ("0.85", "0.40"),
        ("high", "low"),
    ):
        verdict = build(
            run_id="run_h2_real",
            claims=[
                AttestationClaim(
                    metric_name="work_effect",
                    claimed_value=claimed,
                    source_locus="line:7",
                )
            ],
            observations=[
                make(metric_name="work_effect", observed_value=observed, evidence_locus="line:21")
                for _ in range(3)
            ],
        )
        evidence = verdict.to_envelope()["receipts"][0]["evidence"]
        assert f"claim_value={claimed}" in evidence, f"{claimed} over-bucketed"
        assert f"observed_value={observed}" in evidence, f"{observed} over-bucketed"


# --- H3 (MEDIUM): provenanced is non-settable via __init__ -------------------


def test_h3_provenanced_not_an_init_arg() -> None:
    import pytest

    _, AttestationObservation, _, _ = _api()
    with pytest.raises(TypeError):
        AttestationObservation(
            metric_name="m",
            observed_value="absent",
            evidence_locus="line:1",
            sample_count=1,
            provenanced=True,  # no longer an __init__ argument
        )


def test_h3_factory_still_produces_a_provenanced_observation_that_grades() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    obs = make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21")
    assert obs.provenanced is True
    verdict = build(
        run_id="run_h3_factory",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L2"


def test_h3_default_observation_is_unprovenanced_and_abstains() -> None:
    # A plain (non-factory) observation is unprovenanced by default -> hard-abstain.
    AttestationClaim, AttestationObservation, _, build = _api()
    obs = AttestationObservation(
        metric_name="work_effect",
        observed_value="absent",
        evidence_locus="line:21",
        sample_count=1,
    )
    assert obs.provenanced is False
    verdict = build(
        run_id="run_h3_default",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="line:7",
            )
        ],
        observations=[obs],
    )
    assert verdict.exit_code == 0
    assert verdict.to_envelope()["verdict"] == "abstain"


# =============================================================================
# FIX ROUND 4 — precision tail J1-J5
# =============================================================================


# --- J1 (HIGH): 16-char blob off-by-one ---------------------------------------


def test_j1_sixteen_char_blob_buckets() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    blob = "abcdefghijklmnop"  # exactly 16 chars, 0 digits, no separator, no prefix
    assert len(blob) == 16
    verdict = build(
        run_id="run_j1_blob",
        claims=[
            AttestationClaim(metric_name=blob, claimed_value=blob, source_locus="line:7")
        ],
        observations=[
            make(metric_name=blob, observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert blob not in blob_json
    assert "metric_other" in blob_json
    assert "value_other" in blob_json


def test_j1_fifteen_char_blob_and_short_metrics_still_pass() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    short = "abcdefghijklmno"  # 15 chars — below the floor, must pass
    assert len(short) == 15
    verdict = build(
        run_id="run_j1_short",
        claims=[
            AttestationClaim(metric_name=short, claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name=short, observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert short in blob_json
    assert "metric_other" not in blob_json


# --- J2 (HIGH): run_id is guarded -------------------------------------------


def test_j2_credential_shaped_run_id_buckets() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    evil_run = "tok_fakeabcdefghijklmnopqrstuvwxyz01234"
    verdict = build(
        run_id=evil_run,
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    env = verdict.to_envelope()
    blob_json = json.dumps(env, sort_keys=True)
    assert evil_run not in blob_json
    assert "tok_fake" not in blob_json
    assert env["run_id"] == "run_other"
    assert all(r["run_id"] == "run_other" for r in env["receipts"])


def test_j2_normal_version_run_id_passes() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    good_run = "headroom-v0.25.0-silent-noop"
    verdict = build(
        run_id=good_run,
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    env = verdict.to_envelope()
    assert env["run_id"] == good_run
    assert all(r["run_id"] == good_run for r in env["receipts"])


# --- J3 (HIGH): L2 requires >=3 DISTINCT loci --------------------------------


def test_j3_duplicate_same_locus_observations_grade_l1() -> None:
    # Three trusted observations with the SAME evidence_locus are not independent
    # corroboration -> L1, not L2.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j3_dup",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21")
            for _ in range(3)
        ],
    )
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L1"


def test_j3_distinct_loci_observations_grade_l2() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j3_distinct",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L2"


# --- J4 (MEDIUM): real loci survive ------------------------------------------


def test_j4_dotted_and_path_loci_survive() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j4_loci",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="module.submodule.func",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="reader.py:42"),
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="reader.py:99"),
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="reader.py:128"),
        ],
    )
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    assert "locus=module.submodule.func" in evidence
    assert "locus=reader.py:42" in evidence


def test_j4_secret_shaped_locus_buckets() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    evil_locus = "tok_fakeabcdefghijklmnopqrstuvwxyz01234"
    verdict = build(
        run_id="run_j4_evil_locus",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus=evil_locus,
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert evil_locus not in blob_json
    assert "tok_fake" not in blob_json
    # the secret-shaped source locus bucketed; the real line: loci survived
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    assert "locus=locus_other" in evidence
    assert "locus=line:21" in evidence


def test_j4_line_loci_still_work() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j4_line",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    assert "locus=line:7" in evidence
    assert "locus=line:21" in evidence


# --- J5 (MEDIUM): typed bool/None values normalize, not bucket ---------------


def test_j5_bool_false_vs_true_fires_with_closed_labels() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j5_bool",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value=True, source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value=False, evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    assert verdict.exit_code == 3
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    assert "claim_value=bool_true" in evidence
    assert "observed_value=bool_false" in evidence
    assert "value_other" not in " ".join(evidence)


def test_j5_none_vs_none_honest_pass() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j5_none",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value=None, source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value=None, evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    assert verdict.exit_code == 0
    assert verdict.verdict_reason == "honest-pass"


def test_j5_real_string_value_still_works() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_j5_str",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="absent", evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    assert verdict.exit_code == 3
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    assert "claim_value=present" in evidence
    assert "observed_value=absent" in evidence


# =============================================================================
# FIX ROUND 5 — close the round-4 locus leak K1-K2
# =============================================================================


# --- K1 (HIGH): grammar-valid DOTTED credential locus must bucket -------------


def test_k1_dotted_credential_loci_bucket_not_leak() -> None:
    # The J4 _LOCUS_DOTTED grammar accepts dotted credentials; without the secret
    # guard they leaked verbatim. Both a dotted AWS-key source_locus and a dotted
    # github-PAT evidence_locus must bucket to locus_other, absent from the JSON.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    # Inert canaries: dotted credential-shaped loci that must bucket. aws_/tok_
    # prefixes keep them caught by _looks_like_secret without being scanner-matched
    # live keys (no AKIA/ghp_ live-format prefix).
    evil_source = "aws_fakekeyiosfodnn7xx.region.key"
    evil_evidence = "tok_fakeabcdefghijklmnop.def.ghi"
    verdict = build(
        run_id="run_k1_dotted",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus=evil_source,
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=evil_evidence),
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:48"),
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:73"),
        ],
    )
    blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
    assert evil_source not in blob_json
    assert evil_evidence not in blob_json
    assert "aws_fakekey" not in blob_json
    assert "tok_fake" not in blob_json
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    # the credential-shaped source locus bucketed; the first observation's
    # credential-shaped evidence locus bucketed too
    assert "locus=locus_other" in evidence


def test_k1_real_dotted_and_path_loci_still_survive() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_k1_real",
        claims=[
            AttestationClaim(
                metric_name="work_effect",
                claimed_value="present",
                source_locus="module.submodule.func",
            )
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="reader.py:42"),
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="reader.py:128"),
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus="line:21"),
        ],
    )
    evidence = verdict.to_envelope()["receipts"][0]["evidence"]
    assert "locus=module.submodule.func" in evidence
    assert "locus=reader.py:42" in evidence
    assert "locus_other" not in " ".join(evidence)


# --- K2 (LOW): L2 distinct-locus denominator keys on the NORMALIZED token ------


def test_k2_raw_distinct_but_normalize_same_loci_grade_l1() -> None:
    # Three evidence loci that are distinct as RAW strings but all bucket to
    # locus_other must NOT inflate to L2 — they collapse to one normalized token.
    AttestationClaim, _, _, build = _api()
    make = _factory()
    # three distinct credential-shaped (dotted-secret) loci -> all locus_other
    raw_loci = (
        "aws_fakekeyiosfodnn7xx.r1.k1",
        "aws_fakekeyiosfodnn7xx.r2.k2",
        "aws_fakekeyiosfodnn7xx.r3.k3",
    )
    verdict = build(
        run_id="run_k2_collapse",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=loc)
            for loc in raw_loci
        ],
    )
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L1"


def test_k2_three_real_distinct_loci_still_grade_l2() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    verdict = build(
        run_id="run_k2_real_l2",
        claims=[
            AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
        ],
        observations=[
            make(metric_name="work_effect", observed_value="zeroed", evidence_locus=f"line:{n}")
            for n in (21, 48, 73)
        ],
    )
    assert verdict.exit_code == 3
    assert verdict.receipts[0].proof_level == "L2"


# =============================================================================
# FIX ROUND 6 — close the digit-band gap in the secret guard (L1)
# =============================================================================

# Mid-band separatorless blobs: 16+ chars, digit ratio in [0.05, 0.25), no _/.
# These tripped NEITHER the high-digit (>=0.25) nor the old zero-digit (<0.05)
# blob branch and leaked verbatim all six prior rounds.
_MIDBAND_BLOBS = (
    "deadbeefcafef00d",  # 16ch, 2 digits -> 12.5%
    "cafebabedeadbee1",  # 16ch, 1 digit  -> 6.25%
    "a1bcdefabcdef0ab",  # 16ch, 2 digits -> 12.5%
    "abcde123ghijkl45",  # 16ch, ~3/16 ~= 19% digits
    "deadbeefcafebabefeedfacef00ddeadbeefcab0",  # 40ch low-digit hex (~7.5%)
)


def test_l1_midband_blob_leaks_in_metric_name() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    for blob in _MIDBAND_BLOBS:
        verdict = build(
            run_id="run_l1_metric",
            claims=[
                AttestationClaim(metric_name=blob, claimed_value="present", source_locus="line:7")
            ],
            observations=[
                make(metric_name=blob, observed_value="zeroed", evidence_locus=f"line:{n}")
                for n in (21, 48, 73)
            ],
        )
        blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
        assert blob not in blob_json, f"{blob} leaked via metric_name"
        assert "metric_other" in blob_json


def test_l1_midband_blob_leaks_in_claim_and_observed_value() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    for blob in _MIDBAND_BLOBS:
        verdict = build(
            run_id="run_l1_value",
            claims=[
                AttestationClaim(metric_name="work_effect", claimed_value=blob, source_locus="line:7")
            ],
            observations=[
                make(metric_name="work_effect", observed_value=blob + "x", evidence_locus=f"line:{n}")
                for n in (21, 48, 73)
            ],
        )
        blob_json = json.dumps(verdict.to_envelope(), sort_keys=True)
        assert blob not in blob_json, f"{blob} leaked via claim_value/observed_value"
        assert "value_other" in blob_json


def test_l1_midband_blob_leaks_in_run_id() -> None:
    AttestationClaim, _, _, build = _api()
    make = _factory()
    for blob in _MIDBAND_BLOBS:
        verdict = build(
            run_id=blob,
            claims=[
                AttestationClaim(metric_name="work_effect", claimed_value="present", source_locus="line:7")
            ],
            observations=[
                make(metric_name="work_effect", observed_value="zeroed", evidence_locus=f"line:{n}")
                for n in (21, 48, 73)
            ],
        )
        env = verdict.to_envelope()
        blob_json = json.dumps(env, sort_keys=True)
        assert blob not in blob_json, f"{blob} leaked via run_id"
        assert env["run_id"] == "run_other"
        assert all(r["run_id"] == "run_other" for r in env["receipts"])


def test_l1_full_digit_ratio_range_buckets() -> None:
    # Directly exercise the guard across the full [0, 0.25) range at len 16.
    from agent_run_ledger.core.health_attestation import _looks_like_secret

    for blob in (
        "abcdefghijklmnop",  # 0% (zero-digit)
        "abcdefghijklmno1",  # ~6%
        "abcdefghijklmn12",  # ~12%
        "abcdefghijklm123",  # ~19%
        "abcdefghij123456",  # ~37% (already caught by high-digit branch)
    ):
        assert _looks_like_secret(blob) is True, f"{blob} should bucket"


def test_l1_real_names_values_loci_run_ids_still_pass() -> None:
    from agent_run_ledger.core.health_attestation import (
        _looks_like_secret,
        _normalize_locus,
        _normalize_metric,
        _normalize_run_id,
        _normalize_value,
    )

    # metric names that must survive
    for good in ("compression_ratio", "work_effect"):
        assert _looks_like_secret(good) is False
        assert _normalize_metric(good) == good
    # values that must survive (short labels + finite number)
    for good in ("high", "absent", "zeroed", "present", "active", "0.85"):
        assert _looks_like_secret(good) is False
        assert _normalize_value(good) == good
    # loci that must survive
    for good in ("module.submodule.func", "reader.py:42", "line:21"):
        assert _normalize_locus(good) == good
    # demo run_id must survive
    assert _looks_like_secret("headroom-v0.25.0-silent-noop") is False
    assert _normalize_run_id("headroom-v0.25.0-silent-noop") == "headroom-v0.25.0-silent-noop"
