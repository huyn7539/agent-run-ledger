from __future__ import annotations


from dataclasses import dataclass
from typing import Any


from agent_run_ledger.core.health_attestation import (
    AttestationClaim,
    AttestationObservation,
    make_provenanced_observation,
)




@dataclass
class HeadroomArchive:
    run_id: str
    claims: list[dict[str, Any]]
    observations: list[dict[str, Any]]




def parse_headroom_archive(
    archive: HeadroomArchive,
) -> tuple[list[AttestationClaim], list[AttestationObservation]]:
    claims = [
        AttestationClaim(
            metric_name=c['metric_name'],
            claimed_value=c['claimed_value'],
            source_locus=c.get('source_locus', 'line:0'),
        )
        for c in archive.claims
    ]
    # provenanced=True: this reader COMPUTED these observations in-process from
    # the archive it read — the trust bit that lets the verdict grade them. A
    # plain dict import (no reader) leaves provenanced False and hard-abstains.
    #
    # INVARIANT (G4): ``provenanced`` must only EVER be set True by in-process
    # reader logic like this (via make_provenanced_observation).
    # NEVER add a from_dict/from_json/import path that reads provenanced from the
    # archive (external data) — doing so re-opens the hand-supplied-fact bypass
    # (cf. receipt.py framework-string CRITICAL).
    #
    # G3: emit EXACTLY ONE observation record per archive observation ENTRY,
    # regardless of its declared ``sample_count``. L2 eligibility (>=3 samples in
    # core) must come from multiple DISTINCT archive entries — independently
    # present repeated samples — never a declared scalar. The prior round-1
    # ``for _ in range(declared)`` fabricated N records from one entry's scalar,
    # letting an archive self-certify L2 from a single observation; that re-opened
    # F5 on the production reader path. The declared ``sample_count`` is no longer
    # read for fan-out (it is ignored here); the per-metric count the verdict
    # grades on is the number of real entries the archive actually carries.
    # Use the documented sole trusted constructor (G4) so ``provenanced=True`` is
    # stamped in exactly one place. The declared ``sample_count`` is intentionally
    # NOT read for fan-out (G3): one archive entry == one real sample record.
    observations = [
        make_provenanced_observation(
            metric_name=o['metric_name'],
            observed_value=o['observed_value'],
            evidence_locus=o.get('evidence_locus', 'line:0'),
        )
        for o in archive.observations
    ]
    return claims, observations
