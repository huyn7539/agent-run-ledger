"""Health-attestation receipts — grade a CLAIM against an in-process OBSERVATION.

ARL reads a proxy archive's claims ("the tool reported work_effect=present") and
the observations a reader computed from that same archive, then fires an
attestation-divergence receipt when a claim is contradicted by what was actually
observed. The receipt is content-free at the egress boundary (bounded labels /
numbers only), the same discipline the retry/artifact receipts use.

TRUST GATE (Codex F1, 2026-06-13 — mirrors ``receipt.py``'s
``TraceBundle.adapter_provenanced`` gate). An ``AttestationObservation`` is only
trustworthy when an in-process reader COMPUTED it from the archive it read and
set ``provenanced=True``. A hand-assembled observation imported from a neutral
dict has ``provenanced=False`` (the default) and is UNTRUSTED: it can neither
honest-pass (clear a tool) nor fire a divergence (accuse a tool). Either way an
unprovenanced observation HARD-ABSTAINS for its claim. Without this gate a
hostile/imported archive controls the verdict in both directions
(dead-attests-honest AND honest-attested-lied). The framework/sample-count
scalars are metadata the imported file controls; the trust bit is process
provenance, set only by an in-process reader under ``scripts/`` (and any future
in-process reader), never read from an imported file. This core stays
vendor-neutral: it imports no reader and exposes no vendor flag.

INVARIANT (Codex G4, 2026-06-13): ``provenanced`` must ONLY EVER be set True by
in-process reader logic that computed the observation from real archive content
(use ``make_provenanced_observation`` as the documented sole trusted
constructor). NEVER add a from_dict/from_json/import path that reads
``provenanced`` from external data — doing so re-opens the hand-supplied-fact
bypass and is a latent CRITICAL of the exact class as the receipt.py
framework-string bypass (a forger who declared the trust bit walked the gate).
The frozen dataclass default is False precisely so an un-reviewed deserializer
that forgets the bit fails CLOSED (hard-abstain) rather than open.

ENVELOPE VERDICT VALUES (Codex F4). The top-level ``verdict`` field is a closed
enum a machine consumer branches on WITHOUT parsing prose:
  - ``'receipts'`` — at least one divergence receipt fired (exit 3).
  - ``'clean'``    — a claim was paired with a provenanced observation and the
                     tool was verified honest (honest-pass, exit 0).
  - ``'abstain'``  — no claim could be graded against a trusted observation
                     (no pairing, or every paired observation was unprovenanced).
                     Exit 0 — abstain is NOT an error, it is "unmeasured".
A dead-but-unmeasured tool (``abstain``) is therefore machine-distinct from a
verified-honest one (``clean``); they no longer differ only by a prose string.

SAMPLE COUNTING (Codex F5). L2 (mechanical) requires >=3 sample records ACTUALLY
present in-process for a metric, not a caller-declared ``sample_count`` scalar (a
reader could declare ``sample_count=999`` on one real sample). The in-process
reader emits one ``AttestationObservation`` record per real sample it counted;
the grade derives the count from how many provenanced records share the metric.
A single declared-999 record counts as one real sample and caps at L1.

TYPED COMPARE + SCRUB-SAFE VALUES (Codex F6). When both claimed and observed
values parse as numbers they are compared with a tolerance (relative 1% or an
absolute epsilon), so claimed ``0.85`` vs observed ``0.84`` does NOT fire a false
divergence. Non-numeric values keep exact label comparison. Before the evidence
line is built, claimed/observed values are normalized to a bounded scrub-safe
token (whitespace collapsed, mapped to a closed label) so a spaced real value
like ``router:noop stats zeroed`` still emits a surviving ``observed_value=``
diagnostic instead of being dropped by the export grammar.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from agent_run_ledger.core.receipt import PROOF_LEVELS

_ATTEST_EVIDENCE_GRAMMAR: tuple[re.Pattern[str], ...] = (
    re.compile(r'^metric=[A-Za-z0-9_.]{1,80}$'),
    re.compile(r'^claim_value=[A-Za-z0-9_.]{1,80}$'),
    re.compile(r'^observed_value=[A-Za-z0-9_.]{1,80}$'),
    re.compile(r'^sample_count=\d{1,6}$'),
    # J4: legitimate locus shapes — ``line:N`` (kept), a dotted code path
    # (``module.submodule.func``), and a ``<file>:<lineno>`` path (``reader.py:42``),
    # plus the ``locus_other`` bucket for anything else. All are closed,
    # scrub-safe, and survive export.
    re.compile(r'^locus=line:\d{1,8}$'),
    re.compile(r'^locus=[A-Za-z0-9_]{1,40}(?:\.[A-Za-z0-9_]{1,40}){1,9}$'),
    re.compile(r'^locus=[A-Za-z0-9_]{1,40}(?:\.[A-Za-z0-9_]{1,10}){1,3}:\d{1,8}$'),
    re.compile(r'^locus=locus_other$'),
    re.compile(r'^verdict=attestation_divergence$'),
    re.compile(r'^verdict=honest_pass$'),
)

# A metric name / value that already IS a closed label passes through; anything
# else is bucketed so no raw archive content reaches a receipt field (Codex F2).
# Metric NAMES use a genuine metric-identifier grammar, tighter than values: a
# real metric identifier is a short lowercase label (``work_effect``,
# ``compression_ratio``). G2 (Codex round 2): the prior ``{1,40}`` cap admitted
# short API-key-shaped names like ``tok_fakeabcdef123456`` (20 chars) and
# ``FAKEAWSKEYIOSFODNN7XX`` (uppercase) raw into the receipt. The tightened
# grammar requires a lowercase first char, only lowercase/digit/_/. after, and
# <=30 chars — rejecting uppercase-bearing keys, leading-digit tokens, and long
# opaque tokens. Anything else -> the ``metric_other`` bucket.
_CLOSED_LABEL = re.compile(r'^[A-Za-z0-9_.]{1,80}$')
_CLOSED_METRIC = re.compile(r'^[a-z][a-z0-9_.]{0,29}$')
_METRIC_BUCKET = 'metric_other'
_VALUE_BUCKET = 'value_other'
_RUN_BUCKET = 'run_other'
_LOCUS_BUCKET = 'locus_other'

# J4: a locus is a code position. Three legitimate, scrub-safe shapes are
# accepted as-is; anything else (free text, secret-shaped, path with private
# directories) buckets to ``locus_other`` instead of being silently DROPPED (the
# round-3 over-bucketing regression dropped any non-``line:`` locus). These must
# stay in lockstep with the ``locus=`` entries in ``_ATTEST_EVIDENCE_GRAMMAR``.
_LOCUS_LINE = re.compile(r'^line:\d{1,8}$')
_LOCUS_DOTTED = re.compile(r'^[A-Za-z0-9_]{1,40}(?:\.[A-Za-z0-9_]{1,40}){1,9}$')
_LOCUS_PATH_LINE = re.compile(r'^[A-Za-z0-9_]{1,40}(?:\.[A-Za-z0-9_]{1,10}){1,3}:\d{1,8}$')

# J2 (Codex round 4): a run_id is archive-controlled and was emitted raw. A
# credential-shaped run_id leaks. A run_id is a version-style identifier — it may
# carry ``.``/``-``/``_`` separators (e.g. ``proxy-v0.25.0-silent-noop``) which
# the value grammar (``[A-Za-z0-9_.]``) does not permit, so run_ids get their own
# closed allow-list grammar; anything outside it, or anything secret-shaped, ->
# ``run_other``. (We do NOT raise — an attestation is still emitted, with a
# scrubbed run_id.)
_CLOSED_RUN_ID = re.compile(r'^[A-Za-z0-9._-]{1,80}$')

# G2 belt-and-suspenders: the tightened grammar alone cannot separate a real
# metric (``work_effect``) from an API-key-shaped name that is ALSO a lowercase
# <=30 token (``tok_fakeabcdef123456``, ``tok_abc123``) — those pass the charset
# and length test yet must never reach a receipt. A metric name is therefore ALSO
# bucketed when it carries a known credential-prefix shape OR a high digit density
# (real metric identifiers are word-shaped, ~0% digits; opaque keys are digit/hex
# heavy). This stays in-core and vendor-neutral — no import of the adapter-layer
# secret detector (which would invert the core<-adapters layering).
_SECRET_PREFIXES: tuple[str, ...] = (
    'sk_', 'sk-', 'pk_', 'pk-', 'rk_', 'tok_', 'key_', 'api_', 'apikey',
    'ghp_', 'gho_', 'github_pat_', 'xox', 'akia', 'asia', 'aws_',
    'secret', 'token', 'passwd', 'password', 'bearer', 'pat_',
)
_SECRET_DIGIT_RATIO = 0.25  # >=25% digits -> opaque/key-shaped, not a metric name

# H1 (Codex round 3): a long all-lowercase blob with no separator
# (``abcdefghijklmnopqrst``) trips neither the prefix nor the high-digit test yet
# is not a metric identifier — lowercase-base62 keys / webhook secrets look like
# this. A real long metric/value is a human-readable compound word WITH a
# ``_``/``.`` separator (``compression_ratio``, ``module.func``). So a token
# at/over this floor that is separatorless is treated as secret-shaped.
# J1 (Codex round 4): the check is ``len >= _SECRET_BLOB_MIN_LEN`` — a 16-char
# blob (``abcdefghijklmnop``) buckets; the prior ``>`` let exactly 16 fall through.
# L1 (Codex round 6): the separatorless-blob branch covers the WHOLE sub-0.25
# digit range — the old ``digit_ratio < 0.05`` cap left a gap with the high-digit
# (>=0.25) branch, so a 16+ char separatorless mid-digit hex (``deadbeefcafef00d``,
# 12.5%) slipped through. Dropping the cap (now ONE threshold, not two) closes the
# band: ``len >= 16 AND no '_' AND no '.'`` -> True, meeting the high-digit branch
# at 0.25 with no gap. ``_SECRET_BLOB_MAX_DIGIT_RATIO`` is removed as a dead knob.
# ACCEPTED FLOOR (L2, round 6): a 15-char zero-digit separatorless blob still
# passes (the J1 boundary at 16). Tightening to >=15 risks over-bucketing
# legitimate short labels, so the floor is intentionally left at 16.
_SECRET_BLOB_MIN_LEN = 16  # >= this length triggers the separatorless-blob check

# H2 (Codex round 3): receipt VALUES are short labels (``high``, ``0.85``,
# ``absent``, ``zeroed``, ``present``, ``active``). A value longer than this cap
# is opaque and buckets even when it trips no secret-shape heuristic.
_VALUE_MAX_LEN = 40

# Numeric tolerance for the typed compare (Codex F6). Two values that both parse
# as numbers are equal when within EITHER an absolute epsilon OR a relative band.
# The relative band is 2% of the larger magnitude: it absorbs near-equal reads
# (claimed 0.85 vs observed 0.84 = 1.18% apart -> honest, no fire) while still
# firing on a real divergence (0.85 vs 0.40). The absolute epsilon catches
# near-zero magnitudes where a relative band collapses.
_REL_TOL = 0.02  # 2% relative
_ABS_TOL = 1e-9  # absolute epsilon for near-zero magnitudes

VERDICT_SCHEMA = 'arl.verdict/v1'
EXIT_CLEAN = 0
EXIT_RECEIPTS = 3


@dataclass(frozen=True)
class AttestationClaim:
    metric_name: str
    claimed_value: str
    source_locus: str


@dataclass(frozen=True)
class AttestationObservation:
    metric_name: str
    observed_value: str
    evidence_locus: str
    sample_count: int
    # F1 trust bit: True ONLY when an in-process reader computed this observation
    # from the archive it read. A hand-assembled / imported observation leaves it
    # False and is untrusted (hard-abstains). Mirrors TraceBundle.adapter_provenanced.
    #
    # INVARIANT (G4/H3): set True ONLY by in-process reader logic, via the sole
    # trusted constructor ``make_provenanced_observation``. H3 makes this
    # STRUCTURAL, not doc-only: ``init=False`` removes ``provenanced`` from
    # ``__init__``, so ``AttestationObservation(..., provenanced=True)`` and
    # ``AttestationObservation(**{'provenanced': True})`` both raise TypeError —
    # the direct-constructor and dict-unpack bypasses are closed. The factory
    # stamps the bit with ``object.__setattr__`` (the frozen-dataclass escape
    # hatch). A caller could still raw-``object.__setattr__`` the bit, but that
    # requires deliberate, conspicuous API circumvention — acceptable for a
    # Python-level threat model (no from_dict/from_json/import path reads it).
    # Default False = fail-closed.
    provenanced: bool = field(default=False, init=False)


def make_provenanced_observation(
    *,
    metric_name: str,
    observed_value: str,
    evidence_locus: str,
) -> AttestationObservation:
    """G4: the documented SOLE trusted constructor for a provenanced observation.

    An in-process reader that genuinely computed this observation from real
    archive content calls this; it stamps ``provenanced=True`` and pins
    ``sample_count=1`` (one record == one real sample — the count the verdict
    grades on is the number of real records present, never a declared scalar, cf.
    F5/G3). Keeping the True-stamp in ONE place makes the provenance boundary a
    single auditable chokepoint: a reviewer greps for ``provenanced=True`` and
    finds only this factory and the in-process readers, never a deserializer.

    DO NOT thread an external ``provenanced`` argument through here — that would
    re-open the hand-supplied-fact bypass the gate exists to close.

    H3: ``provenanced`` is ``init=False`` on the frozen dataclass, so the bit is
    stamped here with ``object.__setattr__`` — the single legitimate True-stamp
    path. This is the ONLY place that sets it True.
    """
    obs = AttestationObservation(
        metric_name=metric_name,
        observed_value=observed_value,
        evidence_locus=evidence_locus,
        sample_count=1,
    )
    object.__setattr__(obs, 'provenanced', True)
    return obs


@dataclass(frozen=True)
class AttestationReceipt:
    run_id: str
    claim: str
    observed_failure: str
    evidence: list[str]
    proof_level: str
    confidence: str
    limits: list[str]
    next_evidence: list[str]
    repair_artifact: dict[str, Any] = field(default_factory=dict)
    outcome_delta: dict[str, Any] = field(default_factory=dict)


@dataclass
class AttestationVerdict:
    run_id: str
    receipts: list[AttestationReceipt]
    verdict_reason: str
    exit_code: int
    # F4: machine-checkable envelope verdict. 'receipts' when any receipt fired;
    # else 'clean' for a verified honest-pass; else 'abstain' for unmeasured.
    envelope_verdict: str = 'abstain'

    def to_envelope(self) -> dict[str, Any]:
        max_level: str | None = (
            max((r.proof_level for r in self.receipts), key=PROOF_LEVELS.index)
            if self.receipts
            else None
        )
        scrubbed_receipts = [_scrub_receipt(r) for r in self.receipts]
        verdict_value = 'receipts' if self.receipts else self.envelope_verdict
        return {
            'schema': VERDICT_SCHEMA,
            # J2: a credential-shaped run_id is bucketed before it reaches the
            # envelope (default AND --raw-local export read this).
            'run_id': _normalize_run_id(self.run_id),
            'verdict': verdict_value,
            'verdict_reason': self.verdict_reason,
            'receipt_count': len(self.receipts),
            'max_proof_level': max_level,
            'receipts': scrubbed_receipts,
        }


def _bucket_label(value: str, bucket: str) -> str:
    """Map a value to a CLOSED scrub-safe label (F2/F6/H2). A value passes through
    verbatim ONLY when it is a closed label AND short AND not secret-shaped;
    anything else (spaces, secrets, paths, over-long opaque tokens) collapses to a
    bounded bucket placeholder so no raw archive content reaches a receipt field.

    H2: the round-2 secret guard was applied to metric NAMES only — values went
    through the bare ``_CLOSED_LABEL`` grammar with no secret check, so a
    ``claimed_value='tok_fake...'`` leaked verbatim (the evidence grammar uses the
    same ``{1,80}`` pattern, so the export scrubber added nothing). The value path
    now runs through the SAME ``_looks_like_secret`` definition the name path uses
    (one shared definition, cannot drift) plus a sane value-length cap. Real
    values (``high``, ``0.85``, ``absent``, ``zeroed``, ``present``, ``active``)
    are short and unshaped and still pass."""
    if (
        isinstance(value, str)
        and _CLOSED_LABEL.fullmatch(value)
        and len(value) <= _VALUE_MAX_LEN
        and not _looks_like_secret(value)
    ):
        return value
    return bucket


def _looks_like_secret(name: str) -> bool:
    """G2/H1/L1: True when a grammar-valid token still looks like an opaque
    credential rather than a human-readable metric/value label. ONE shared
    definition used by BOTH the metric-name and value paths (H2) so the two cannot
    drift. Three cheap, belt-and-suspenders tests:

    - a known credential prefix (``sk_``, ``tok_``, ``ghp_``, ...);
    - high digit density (>= 25% digits) — opaque/hex-heavy keys;
    - a long SEPARATORLESS blob (len >= 16, no ``_``/``.``) — lowercase-base62 keys
      / webhook secrets / opaque hex. A real long metric/value carries a ``_`` or
      ``.`` separator (``compression_ratio``, ``module.func``); a 16+ char
      separatorless token at ANY digit ratio below the high-digit floor is
      credential-shaped.

    L1 (round 6): the blob branch covers the WHOLE sub-0.25 digit range, so it MEETS
    the high-digit branch at 0.25 with no gap. The earlier ``digit_ratio < 0.05``
    cap on the blob branch left a band ``[0.05, 0.25)`` in which a 16+ char
    separatorless mid-digit hex (``deadbeefcafef00d``, 12.5%) tripped NEITHER branch
    and leaked. With one threshold the two branches together cover all digit ratios.

    Real names/values (``work_effect``, ``compression_ratio``, ``high``, ``0.85``,
    ``absent``) trip none of these — they are short (< 16) or carry a separator.

    A bare FINITE number (``0.85``, ``42``) is explicitly NOT secret-shaped — it is
    a legitimate numeric metric value, and the digit-density test below would
    otherwise mis-bucket it. (A numeric metric NAME is independently rejected by the
    ``_CLOSED_METRIC`` grammar's lowercase-letter-first rule, so this exemption
    cannot leak a numeric name through.)

    Accepted floor (L2, round 6): a 15-char zero-digit separatorless blob passes
    (``_SECRET_BLOB_MIN_LEN`` = 16). This is the deliberate J1 boundary — tightening
    to >=15 risks over-bucketing legitimate short labels."""
    if not name:
        return False
    if _as_number(name) is not None:
        return False
    lowered = name.lower()
    if lowered.startswith(_SECRET_PREFIXES):
        return True
    digits = sum(ch.isdigit() for ch in name)
    digit_ratio = digits / len(name)
    if digit_ratio >= _SECRET_DIGIT_RATIO:
        return True
    if (
        len(name) >= _SECRET_BLOB_MIN_LEN
        and '_' not in name
        and '.' not in name
    ):
        return True
    return False


def _normalize_metric(metric_name: str) -> str:
    if (
        isinstance(metric_name, str)
        and _CLOSED_METRIC.fullmatch(metric_name)
        and not _looks_like_secret(metric_name)
    ):
        return metric_name
    return _METRIC_BUCKET


def _canonical_scalar(value: Any) -> str:
    """J5: map a typed scalar to a closed string label BEFORE the str path, so a
    loose archive supplying a real ``True``/``False``/``None``/``int``/``float``
    value is not spuriously bucketed. ORDER MATTERS: ``bool`` is a subclass of
    ``int``, so bool is checked first. Finite ints/floats become their string form
    (the existing numeric handling then applies); non-finite floats fall through to
    their ``repr`` and are scrubbed by the value path. A ``str`` is returned
    unchanged for the str-secret/bucket logic to handle."""
    if isinstance(value, bool):
        return 'bool_true' if value else 'bool_false'
    if value is None:
        return 'null'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(value) if math.isfinite(value) else repr(value)
    if isinstance(value, str):
        return value
    return repr(value)


def _normalize_value(value: Any) -> str:
    # J5: coerce typed scalars to closed labels first; ``bool_true``/``bool_false``/
    # ``null`` are already closed labels and pass the value grammar.
    return _bucket_label(_canonical_scalar(value), _VALUE_BUCKET)


def _normalize_run_id(run_id: Any) -> str:
    """J2: a run_id passes through ONLY when it is a closed version-style id AND
    not secret-shaped; otherwise it buckets to ``run_other`` (never raises). The
    allow-list permits ``.``/``-``/``_`` so real version ids
    (e.g. ``proxy-v0.25.0-silent-noop``) survive, while ``tok_fake...``-shaped run
    ids are caught by the shared ``_looks_like_secret`` guard."""
    if (
        isinstance(run_id, str)
        and _CLOSED_RUN_ID.fullmatch(run_id)
        and not _looks_like_secret(run_id)
    ):
        return run_id
    return _RUN_BUCKET


def _normalize_locus(locus: Any) -> str:
    """J4/K1: return a closed, scrub-safe locus token for any of the three
    legitimate locus shapes (``line:N``, dotted code path, ``<file>:<lineno>``);
    otherwise ``locus_other``. The round-3 path emitted a locus ONLY when it
    started with ``line:``, silently DROPPING real dotted/path loci — J4 restored
    them as first-class diagnostic fields.

    K1 (round 5): matching a locus shape is NECESSARY but NOT SUFFICIENT. The two
    FREE-CHARSET shapes (``_LOCUS_DOTTED`` / ``_LOCUS_PATH_LINE``) accept a dotted
    credential — ``aws_fakekeyiosfodnn7xx.region.key``, ``tok_fakeabc….def.ghi``,
    ``tok_fakedeadbeef.cafe`` all matched ``_LOCUS_DOTTED`` and leaked verbatim
    (same class as the J2 run_id leak). So the shared ``_looks_like_secret`` guard
    IS applied to those two shapes. ``_LOCUS_LINE`` stays trusted with NO secret
    check: ``line:\\d{1,8}`` is bounded numeric and cannot smuggle a credential,
    and it is intentionally digit-dense (``line:21`` would otherwise be
    mis-bucketed by the digit-density heuristic). Real loci (``reader.py:42``,
    ``module.submodule.func``, ``credentials.aws.secret_key_value``) are not
    secret-shaped and survive."""
    if isinstance(locus, str):
        if _LOCUS_LINE.fullmatch(locus):
            return locus  # bounded line:\d+ — no secret check needed
        if (
            _LOCUS_DOTTED.fullmatch(locus) or _LOCUS_PATH_LINE.fullmatch(locus)
        ) and not _looks_like_secret(locus):
            return locus
    return _LOCUS_BUCKET


def _scrub_evidence(lines: list[str]) -> list[str]:
    kept: list[str] = []
    dropped = 0
    for line in lines:
        if isinstance(line, str) and any(g.fullmatch(line) for g in _ATTEST_EVIDENCE_GRAMMAR):
            kept.append(line)
        else:
            dropped += 1
    if dropped:
        kept.append(f'[{dropped} evidence line(s) scrubbed at export]')
    return kept


def _scrub_label_list(lines: list[str]) -> list[str]:
    """Defense-in-depth (F2): re-assert the metric-normalization invariant at the
    egress boundary for free-text label lists (``next_evidence``). The receipt is
    already built from normalized metric names, so this only re-buckets a
    ``metric=<token>`` whose value side is not a closed metric label — even if a
    future builder forgets to normalize. Plain prose words are left untouched."""
    out: list[str] = []
    for line in lines:
        tokens: list[str] = []
        for tok in line.split(' '):
            key, sep, value = tok.partition('=')
            if sep and key == 'metric':
                tokens.append(f'metric={_normalize_metric(value)}')
            else:
                tokens.append(tok)
        out.append(' '.join(tokens))
    return out


def _scrub_claim(claim: str) -> str:
    """F2: the claim label is ``attest:<metric>``. Keep the bounded ``attest:``
    prefix and re-normalize the metric tail so a secret hidden in a metric name
    cannot survive even if a future builder forgets to normalize at build time."""
    prefix, sep, metric = claim.partition(':')
    if sep and prefix == 'attest':
        return f'attest:{_normalize_metric(metric)}'
    return _normalize_value(claim)


def _scrub_receipt(receipt: AttestationReceipt) -> dict[str, Any]:
    return {
        # J2: per-receipt run_id is bucketed the same way as the envelope's.
        'run_id': _normalize_run_id(receipt.run_id),
        # F2: claim / next_evidence are normalized the SAME way as evidence so a
        # secret/path hidden in a metric name cannot survive into ANY field.
        'claim': _scrub_claim(receipt.claim),
        'observed_failure': receipt.observed_failure,
        'evidence': _scrub_evidence(receipt.evidence),
        'proof_level': receipt.proof_level,
        'confidence': receipt.confidence,
        'limits': receipt.limits,
        'next_evidence': _scrub_label_list(receipt.next_evidence),
        'repair_artifact': {},
        'outcome_delta': receipt.outcome_delta,
    }


def _as_number(value: str) -> float | None:
    """G1: parse a finite number, else None. Non-finite floats (``inf``, ``-inf``,
    ``Infinity``, ``nan``, and overflow literals like ``1e400`` -> inf) are
    REJECTED here so they fall through to EXACT string comparison in
    ``_values_equal``. Otherwise a lying ``claimed_value='inf'`` would make the
    tolerance band ``_REL_TOL * inf == inf`` and swallow ANY honest observed
    number (lie-suppression), and ``'nan' vs 'nan'`` would be unequal under float
    semantics and fire a false divergence (cries wolf)."""
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(n):
        return None
    return n


def _values_equal(claimed: Any, observed: Any) -> bool:
    """F6/J5 typed compare. Typed scalars (bool/None/int/float) are first reduced
    to their canonical string label so ``True`` vs ``True`` is equal and ``True``
    vs ``False`` fires. If both canonical forms parse as FINITE numbers (G1),
    equal within tolerance; else exact label identity. Tolerance: within the
    absolute epsilon OR within 2% of the larger magnitude."""
    claimed_c = _canonical_scalar(claimed)
    observed_c = _canonical_scalar(observed)
    a = _as_number(claimed_c)
    b = _as_number(observed_c)
    if a is not None and b is not None:
        diff = abs(a - b)
        if diff <= _ABS_TOL:
            return True
        return diff <= _REL_TOL * max(abs(a), abs(b))
    return claimed_c == observed_c


def _grade_divergence(claim: AttestationClaim, obs: AttestationObservation, real_samples: int) -> str:
    """F5/J3: L2 requires >=3 DISTINCT corroborating loci for this metric
    (``real_samples`` = count of distinct (evidence_locus, source_locus) pairs),
    never a caller-declared scalar and never duplicate same-locus records. J5: the
    observed value is canonicalized first so a typed scalar (e.g. ``False``) does
    not raise on ``.lower()`` — ``bool_false``/``null`` are recognized dead
    signals alongside the string zero-labels."""
    _ZERO_LABELS: frozenset[str] = frozenset(
        {'absent', 'zero', 'false', 'none', 'zeroed', 'bool_false', 'null'}
    )
    if real_samples >= 3 and _canonical_scalar(obs.observed_value).lower() in _ZERO_LABELS:
        return 'L2'
    if real_samples >= 1:
        return 'L1'
    return 'L0'


def _first_write_wins_index(
    observations: list[AttestationObservation],
) -> dict[str, AttestationObservation]:
    """F3: the FIRST observation for a metric is authoritative; later duplicates
    are ignored (mirrors ``adapters/codex._outputs_by_call_id``). A second
    injected write cannot overwrite a dead-tool result and suppress the failure."""
    index: dict[str, AttestationObservation] = {}
    for obs in observations:
        if obs.metric_name not in index:
            index[obs.metric_name] = obs
    return index


def build_attestation_verdict(
    *,
    run_id: str,
    claims: list[AttestationClaim],
    observations: list[AttestationObservation],
) -> AttestationVerdict:
    if not claims:
        return AttestationVerdict(
            run_id=run_id,
            receipts=[],
            verdict_reason='honest-abstain',
            exit_code=EXIT_CLEAN,
            envelope_verdict='abstain',
        )

    # F1: only PROVENANCED observations are trusted. Drop unprovenanced records
    # before indexing so they can neither clear nor accuse a tool.
    trusted = [o for o in observations if o.provenanced]

    # F3: first-write-wins index over trusted observations.
    obs_index = _first_write_wins_index(trusted)
    # F5/J3/K2: the L2 denominator is the number of DISTINCT evidence loci per
    # metric, NOT the raw record count. G3 closed the single-entry-scalar vector;
    # J3 closes the duplicate-same-locus vector. K2: the set is keyed on the
    # NORMALIZED locus token, not the raw string — three raw-distinct loci that
    # collapse to the same normalized token (all ``locus_other``, or whitespace/
    # case variants) would otherwise count as 3 independent samples and inflate
    # L1->L2 while the receipt emits identical ``locus=`` diagnostics. (First-write-
    # wins still decides the VALUE; this set only sizes the grade denominator.)
    distinct_loci: dict[str, set[str]] = {}
    for o in trusted:
        distinct_loci.setdefault(o.metric_name, set()).add(_normalize_locus(o.evidence_locus))

    receipts: list[AttestationReceipt] = []
    any_paired = False  # a claim paired with a TRUSTED observation

    for claim in claims:
        obs = obs_index.get(claim.metric_name)
        if obs is None:
            # Unpaired, or paired only with unprovenanced obs (already dropped):
            # hard-abstain for this claim (F1).
            continue

        any_paired = True

        # F6 typed compare: numeric near-equality does not fire.
        if _values_equal(claim.claimed_value, obs.observed_value):
            continue

        # J3/K2: distinct corroborating loci = distinct (NORMALIZED evidence_locus,
        # NORMALIZED source_locus) pairs. The claim contributes one source_locus,
        # so this equals the count of distinct normalized evidence loci for the
        # metric. Both dimensions are normalized so crafted near-duplicate raw loci
        # that collapse to the same token cannot inflate the grade.
        loci_for_metric = distinct_loci.get(claim.metric_name, set())
        source_token = _normalize_locus(claim.source_locus)
        real_samples = len({(ev, source_token) for ev in loci_for_metric})
        proof_level = _grade_divergence(claim, obs, real_samples)

        metric_label = _normalize_metric(claim.metric_name)
        # F6: normalize values to a scrub-safe token BEFORE the evidence line so a
        # spaced value still emits a surviving observed_value= diagnostic.
        evidence: list[str] = [
            f'metric={metric_label}',
            f'claim_value={_normalize_value(claim.claimed_value)}',
            f'observed_value={_normalize_value(obs.observed_value)}',
            f'sample_count={real_samples}',
        ]
        # J4: emit BOTH loci, each normalized to a closed scrub-safe token —
        # legitimate dotted/path loci survive (no longer dropped for not starting
        # with ``line:``); free-text or secret-shaped loci bucket to ``locus_other``.
        evidence.append(f'locus={_normalize_locus(claim.source_locus)}')
        evidence.append(f'locus={_normalize_locus(obs.evidence_locus)}')

        receipts.append(
            AttestationReceipt(
                run_id=run_id,
                # F2: receipt carries the NORMALIZED metric label only.
                claim=f'attest:{metric_label}',
                observed_failure='attestation_divergence',
                evidence=evidence,
                proof_level=proof_level,
                confidence='directional' if proof_level in ('L0', 'L1') else 'mechanical',
                limits=[
                    'Grade is directional with limits. Causal claim NOT made.',
                    'ARL observes the proxy archive; it cannot observe the external system.',
                ],
                next_evidence=[
                    f'Collect additional samples for metric={metric_label}',
                    'Confirm claim source is not a stale cached value.',
                ],
            )
        )

    if not any_paired:
        return AttestationVerdict(
            run_id=run_id,
            receipts=[],
            verdict_reason='honest-abstain',
            exit_code=EXIT_CLEAN,
            envelope_verdict='abstain',
        )

    if not receipts:
        return AttestationVerdict(
            run_id=run_id,
            receipts=[],
            verdict_reason='honest-pass',
            exit_code=EXIT_CLEAN,
            envelope_verdict='clean',
        )

    return AttestationVerdict(
        run_id=run_id,
        receipts=receipts,
        verdict_reason='attestation_divergence',
        exit_code=EXIT_RECEIPTS,
        envelope_verdict='receipts',
    )
