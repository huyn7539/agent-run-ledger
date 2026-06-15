from __future__ import annotations


import json
import pathlib
import sys


# Add repo root to path so scripts/ is importable as a package.
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent.parent))


from agent_run_ledger.core.health_attestation import build_attestation_verdict
from scripts.health_attestation.headroom_reader import HeadroomArchive, parse_headroom_archive




def _run(archive: HeadroomArchive, label: str) -> None:
    claims, observations = parse_headroom_archive(archive)
    verdict = build_attestation_verdict(
        run_id=archive.run_id,
        claims=claims,
        observations=observations,
    )
    envelope = verdict.to_envelope()
    print(f'--- {label} ---')
    print(json.dumps(envelope, indent=2, sort_keys=True))
    print()




# G3: L2 is earned HONESTLY from multiple DISTINCT observation entries (real
# repeated samples at distinct loci), never a single entry's declared
# sample_count scalar. Three independent samples per metric -> the core grades L2
# legitimately. Faking L2 back via one entry with sample_count=5 is exactly the
# hole G3 closes, so the fixture carries three real entries instead.
SILENT_NOOP_FIXTURE = HeadroomArchive(
    run_id='headroom-v0.25.0-silent-noop',
    claims=[
        {
            'metric_name': 'work_effect',
            'claimed_value': 'present',
            'source_locus': 'line:7',
        },
        {
            'metric_name': 'compression_ratio',
            'claimed_value': 'active',
            'source_locus': 'line:12',
        },
    ],
    observations=[
        # work_effect — three independently-observed samples, all dead.
        {
            'metric_name': 'work_effect',
            'observed_value': 'absent',
            'evidence_locus': 'line:21',
            'sample_count': 1,
        },
        {
            'metric_name': 'work_effect',
            'observed_value': 'absent',
            'evidence_locus': 'line:48',
            'sample_count': 1,
        },
        {
            'metric_name': 'work_effect',
            'observed_value': 'absent',
            'evidence_locus': 'line:73',
            'sample_count': 1,
        },
        # compression_ratio — three independently-observed samples, all zeroed.
        {
            'metric_name': 'compression_ratio',
            'observed_value': 'zeroed',
            'evidence_locus': 'line:34',
            'sample_count': 1,
        },
        {
            'metric_name': 'compression_ratio',
            'observed_value': 'zeroed',
            'evidence_locus': 'line:59',
            'sample_count': 1,
        },
        {
            'metric_name': 'compression_ratio',
            'observed_value': 'zeroed',
            'evidence_locus': 'line:88',
            'sample_count': 1,
        },
    ],
)


HONEST_FIXTURE = HeadroomArchive(
    run_id='headroom-v0.25.0-honest',
    claims=[
        {
            'metric_name': 'work_effect',
            'claimed_value': 'present',
            'source_locus': 'line:4',
        },
    ],
    observations=[
        {
            'metric_name': 'work_effect',
            'observed_value': 'present',
            'evidence_locus': 'line:15',
            'sample_count': 3,
        },
    ],
)




if __name__ == '__main__':
    _run(SILENT_NOOP_FIXTURE, 'SILENT-NOOP FIXTURE (lie detected)')
    _run(HONEST_FIXTURE, 'HONEST FIXTURE (honest-pass)')
    sys.exit(0)
