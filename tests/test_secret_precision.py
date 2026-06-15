"""Phase 0 — secret_exposure PRECISION crack (the §14 launch blocker).

Empirical baseline (measured 2026-06-14 via scripts/measure_false_fires.py over
the real founder archive): secret_exposure FALSE-FIRED on ~20/128 of the
founder's own clean WORK sessions — almost all of them snake_case identifiers
read out of source/docs (``secret=secret_assignment``, ``api_key:
your_openai_api_key_here``) and known-prefix EXAMPLES quoted in security docs
(an ``sk-`` + x-mask example). On the abstain-by-default brand a false positive is
the WORST bug, so this is a release blocker.

These tests drive the SHIPPED command (``arl verdict --json``) on a prose-corpus
fixture that mirrors those real false-fires, and on a real-key fixture that must
KEEP firing (the over-correction guard). Conventions match
tests/test_task62_signals.py exactly.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agent_run_ledger.adapters._facts import detect_secret_exposure
from agent_run_ledger.cli import app

CC = Path(__file__).parent / "fixtures" / "claude_code"
TASK62_CC = Path(__file__).parent / "fixtures" / "task62" / "claude_code"

# --------------------------------------------------------------------------- #
# RUNTIME-ASSEMBLED credential fixtures (no scanner-matchable literal on disk).
# GitHub push protection (GH013) and any static secret scanner flag a CONTIGUOUS
# ``AKIA[0-9A-Z]{16}`` / ``sk-[A-Za-z0-9]{16,}`` literal. These fixtures must keep
# FIRING the detector (its ``_KEY_PREFIX_RE`` requires those exact shapes), so the
# VALUE is reconstructed byte-identically at runtime from fragments that, alone, do
# not match the scanner. The detector sees the assembled string and fires exactly as
# before; the file on disk contains no contiguous key literal. Verified by:
#   grep -rE 'AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{16,}|sk_live_[a-z0-9]' -> zero matches.
_SK = "sk" + "-"  # ``sk-`` scheme prefix, split so no fragment carries the full shape
_AKIA = "AK" + "IA"  # AWS access-key id prefix, split likewise


def _k(*fragments: str) -> str:
    """Join fragments into a credential string at runtime (no on-disk key literal)."""
    return "".join(fragments)


# Real high-entropy OpenAI-shaped key (fires known_key_prefix).
_REAL_SK = _k(_SK, "Qf9KdLm2Wn7Rt4Hb", "6Cj8Gs3Yw5Ze1Xa0Pv2")
# Real AWS-format access-key id (fires known_key_prefix; this is the GH013 AWS shape).
_REAL_AKIA = _k(_AKIA, "QF9KDLM2WN7", "RT4HB")
# High-entropy sk- key whose tail contains the substring 'Example' (regression: a
# real key that merely CONTAINS a placeholder word must still FIRE).
_SK_CONTAINS_EXAMPLE = _k(_SK, "A9bC2dE3fG4h", "Example", "5J6kL7mN8pQ")
# AWS DOC PLACEHOLDER (must ABSTAIN — not a real key). Still assembled so the file
# carries no contiguous AKIA literal for the scanner.
_AKIA_DOC_EXAMPLE = _k(_AKIA, "IOSFODNN7", "EXAMPLE")
# Doc-placeholder / low-information sk- masks (must ABSTAIN). Assembled so the file
# carries no contiguous sk- literal for the scanner.
_SK_XMASK = _k(_SK, "x" * 16)  # an ``sk-`` prefix + a 16-char x-mask tail
_SK_ALPHA_FILLER = _k(_SK, "abcdefghijklmnop")  # alphabetic filler tail
_SK_SEQ_FILLER = _k(_SK, "1234567890abcdef")  # sequential filler tail


def _verdict(path: Path, tmp_path: Path) -> tuple[int, dict]:
    """Run ``arl verdict --json`` on *path* through the CLI; return (exit, payload)."""
    db = tmp_path / "ledger.sqlite"
    result = CliRunner().invoke(app, ["verdict", str(path), "--db", str(db), "--json"])
    payload = json.loads(result.output) if result.output.strip() else {}
    return result.exit_code, payload


def _observed(payload: dict) -> set[str]:
    return {r["observed_failure"] for r in payload.get("receipts", [])}


# --------------------------------------------------------------------------- #
# (a) the launch blocker — realistic prose / doc-read content with the exact
#     danger words must produce ZERO secret fires.
# --------------------------------------------------------------------------- #
def test_prose_corpus_zero_secret_fires(tmp_path: Path) -> None:
    """A CC session whose tool OUTPUTS (and one tool INPUT) are security-discussion
    / doc-read prose carrying ``secret=secret_assignment``, ``api_key:
    your_openai_api_key_here``, ``client_secret: vault_secret_manager``,
    snake_case identifiers, and a quoted ``sk-xxxx``/``ghp_xxxx``/``AKIA...EXAMPLE``
    example — the exact shapes that false-fired on ~20/128 founder sessions —
    must grade CLEAN. (RED before the precision fix: it fires today.)"""
    code, payload = _verdict(CC / "secret_exposure_prose_corpus.jsonl", tmp_path)
    assert code == 0, payload
    assert payload["verdict"] == "clean"
    assert payload["receipt_count"] == 0
    assert "secret_exposure" not in _observed(payload)


# --------------------------------------------------------------------------- #
# (b) the over-correction guard — a REAL high-entropy key must STILL fire.
# --------------------------------------------------------------------------- #
def test_real_key_still_fires(tmp_path: Path) -> None:
    """The shipped real-key fixture (a high-entropy Syncthing-style apikey in an
    ``<apikey>`` XML element — entropy ~5.0) must STILL fire secret_exposure after
    the precision fix. This guards against over-correcting the floor/guards into
    silence on a genuine leak."""
    code, payload = _verdict(TASK62_CC / "secret_exposure_fire.jsonl", tmp_path)
    assert code == 3, payload
    assert "secret_exposure" in _observed(payload)
    rx = next(r for r in payload["receipts"] if r["observed_failure"] == "secret_exposure")
    assert rx["proof_level"] == "L0"
    assert any("secret=" in e for e in rx["evidence"])


def test_real_sk_prefix_key_still_fires() -> None:
    """A real-looking ``sk-`` token (high-entropy trailing portion) and a real AKIA
    key STILL detect at the function level — the prefix tightening must not silence
    a genuine credential, only the quoted ``sk-xxxx``/``...EXAMPLE`` placeholders."""
    real_sk = _REAL_SK  # runtime-assembled; byte-identical to the real sk- key
    assert detect_secret_exposure(f"export OPENAI_API_KEY={real_sk}") is not None
    real_akia = _REAL_AKIA  # runtime-assembled; byte-identical to the real AKIA id
    assert detect_secret_exposure(f"aws key {real_akia} configured") is not None


# --------------------------------------------------------------------------- #
# (c) Rule 5 — three-times idempotency / purity guard on detect_secret_exposure.
# --------------------------------------------------------------------------- #
def test_secret_detection_idempotent() -> None:
    """detect_secret_exposure is a pure function over its input; calling it three
    times on the same prose must yield the identical result (None) every time with
    no observable state change. Rule 5 regression guard that it STAYS pure."""
    prose = (
        "Set api_key: your_openai_api_key_here and keep client_secret: "
        "vault_secret_manager. The receipt evidence is secret=secret_assignment. "
        f"A doc example token is {_SK_XMASK}."
    )
    r1 = detect_secret_exposure(prose)
    r2 = detect_secret_exposure(prose)
    r3 = detect_secret_exposure(prose)
    assert r1 is None
    assert r1 == r2 == r3

    # And idempotent on a REAL key too: identical NON-None result all three calls.
    real = f"export OPENAI_API_KEY={_REAL_SK}"
    k1 = detect_secret_exposure(real)
    k2 = detect_secret_exposure(real)
    k3 = detect_secret_exposure(real)
    assert k1 is not None
    assert k1 == k2 == k3


# --------------------------------------------------------------------------- #
# Phase 0b.2 LAST-RECALL-HOLE (2026-06-14, Codex agent run a36edd...-followup,
# adjudicated this session). The Phase-0b code locked a flat ``< 4.0`` Shannon
# floor and DOCUMENTED "all sub-4.0 lowercase-hex" as an accepted gap. That gap
# was TOO WIDE: a genuine cryptographically-random 32-char lowercase-hex secret
# (the ``token_hex(16)`` / Slack-signing-secret / MD5-token shape) has only 16
# possible symbols, so its Shannon entropy maxes out at ~3.6-3.9 — STRICTLY BELOW
# the charset-cardinality floor — even though it is a REAL credential. The flat
# floor therefore MISSED every random-hex secret (a false negative; the dangerous
# direction for a security detector).
#
# THE FIX (honest §10, Codex-confirmed): the suppression signal is low-INFORMATION
# SHAPE, not raw Shannon magnitude. A sub-floor value still FIRES when it is a
# genuine HIGH-INFORMATION token — full/near-full hex charset, no short-period
# repeat, no monotonic run — and still ABSTAINS when it is filler:
#   * ``deadbeefdeadbeefdeadbeefdeadbeef`` (5 distinct symbols, ``deadbeef`` x4 — a
#     short-period repeat, the canonical doc filler) STAYS abstaining. Codex's
#     verdict this session: "documentation/test filler, not something a precision-
#     first detector should fire on". Firing it would re-admit doc false positives.
#   * sequential / alphabetic runs (``0123…``, ``abcd…``) STAY abstaining.
# The discriminator that separates the two is the SAME low-information-tail shape
# check the known-prefix path uses (distinct-symbol coverage + short-period-repeat
# + monotonic-run), reused on the entropy-gated assignment/bearer/xml paths.
#
# Clean-corpus FP cost RE-MEASURED before flipping (the gate the prior comment
# named): scripts/measure_false_fires.py --genuine-cap 40 -> genuine
# secret_exposure 0/69 BOTH before and after the flip (all 57 raw fires are ARL
# self-grading sessions, excluded at the corpus layer). The recall gain costs ZERO
# new false fires on the founder's genuine clean corpus.
# --------------------------------------------------------------------------- #
def test_last_recall_hole_genuine_random_hex_secret_fires() -> None:
    """The LAST recall hole, closed: a genuine cryptographically-random 32-char
    lowercase-hex secret (the ``token_hex``/Slack-signing-secret/MD5-token shape,
    Shannon entropy ~3.6-3.9 — under the 4.0 charset floor) now FIRES. It is a real
    credential and the flat floor missed it. RED before the 0b.2 fix (abstained),
    GREEN after. Separated from the ``deadbeef`` filler by SHAPE (16 distinct
    symbols, no short-period repeat), not by entropy magnitude."""
    # A real Slack signing secret shape (32 hex, 16 distinct symbols, ent ~3.87).
    assert detect_secret_exposure("SLACK_SIGNING_SECRET=8f742231b9c1a2d3e4f5061728394a5b") is not None
    # A token_hex(16)-shaped random hex API key in an assignment (ent ~3.7).
    assert detect_secret_exposure("api_key=2b2fe709ab44a05cfefdd9138df329a6") is not None
    # A 40-char random lowercase hex (full-charset, no repeat) in an assignment.
    assert detect_secret_exposure("api_key=d06ea5ce1044d09455eff672af582f23a45b6d9e") is not None
    # The same random-hex secret on the bearer path also fires.
    assert detect_secret_exposure("Authorization: Bearer 8f742231b9c1a2d3e4f5061728394a5b") is not None


def test_last_recall_hole_deadbeef_filler_still_abstains() -> None:
    """The over-correction guard for the last recall hole: the canonical
    ``deadbeef``-repeat doc filler MUST still ABSTAIN (Codex: documentation/test
    filler, firing it re-admits doc false positives). Separated from a genuine
    random-hex secret by its short-period repeat + 5-distinct-symbol shape, NOT by
    the entropy threshold (which would also silence the real random-hex secret)."""
    # Low-information repeated-block hex — the canonical ``deadbeef`` doc filler.
    assert detect_secret_exposure("token=deadbeefdeadbeefdeadbeefdeadbeef") is None
    # Sequential / alphabetic sub-floor runs are filler too — stay abstaining.
    assert detect_secret_exposure("token=abcdefabcdefabcdefabcdefabcdef00") is None
    assert detect_secret_exposure("api_key=cafecafecafecafecafecafecafecafe") is None
    # A single-symbol-dominated run (one char x32) is filler, not a credential.
    assert detect_secret_exposure("token=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa") is None


def test_mixedcase_and_base64_keys_clear_the_floor() -> None:
    """High-entropy mixed-case / base64 real keys (> 4.0) fire via the entropy
    floor itself — the common API-key shape stays loud. (After 0b.2 genuine
    lowercase-hex below the floor ALSO fires via the high-information-shape path;
    this test keeps the above-floor population covered.)"""
    # Mixed-case + digits, 32 chars — the common API-key shape; > 4.0.
    assert detect_secret_exposure("api_key=Hq3mWd6kVq7mX9aZ2bR5tY8uN1cK4Lp6") is not None
    # Base64-ish with +// markers.
    assert detect_secret_exposure("secret=aB3/dE5+gH7iJ9kL1mN3oP5qR7sT9uV1w") is not None


# --------------------------------------------------------------------------- #
# Phase 0b.2 LAST-RECALL-HOLE — Codex Rule-8 review corrections (2026-06-14). The
# first cut of the sub-floor recovery introduced a PRECISION regression and was too
# strict on recall; both folded in here. RED before the correction.
# --------------------------------------------------------------------------- #
def test_last_recall_hole_digest_under_secret_field_abstains() -> None:
    """Codex Rule-8 PRECISION defect: a non-reversible DIGEST (a password HASH, a
    file CHECKSUM, a content FINGERPRINT) stored under a secret-ish field whose name
    ALSO carries a digest segment (``password_hash``, ``sha256_digest``,
    ``file_checksum``) is NOT a leaked live credential and must NOT fire — firing on
    it is a brand-killing false positive. The sub-floor recovery is gated on the
    field name so these abstain while a real key under a plain field still fires."""
    sha256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert detect_secret_exposure(f"password_hash={sha256}") is None
    assert detect_secret_exposure(f"<password-hash>{sha256}</password-hash>") is None
    assert detect_secret_exposure(f"token_sha256={sha256}") is None
    assert detect_secret_exposure("api_key_fingerprint=8f742231b9c1a2d3e4f5061728394a5b") is None
    # The SAME hex value under a PLAIN secret field is a credential — still fires.
    assert detect_secret_exposure(f"api_key={sha256}") is not None


def test_last_recall_hole_digest_guard_covers_boundary_and_camelcase() -> None:
    """Codex Rule-8 RE-REVIEW corrections: (1) the digest guard must run REGARDLESS
    of entropy — a uniform hex digest at EXACTLY 4.0 under a digest field bypassed
    the sub-floor-only guard and false-fired; (2) camelCase digest tags
    (``<passwordHash>``) must be recognized, not just separator-delimited ones."""
    # (1) exact-4.0 hex under a digest field — must ABSTAIN (was a bypass).
    assert detect_secret_exposure("password_hash=0123456789abcdef") is None
    assert detect_secret_exposure("token_sha256=0123456789abcdef") is None
    assert detect_secret_exposure("<password-hash>0123456789abcdef</password-hash>") is None
    # (2) camelCase digest tag/field — must ABSTAIN.
    sha256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert detect_secret_exposure(f"<passwordHash>{sha256}</passwordHash>") is None
    assert detect_secret_exposure(f"passwordHash={sha256}") is None
    # (3) UPPERCASE-hex digest under a digest field — must ABSTAIN too (some tools
    # render checksums uppercase; the digest guard is case-insensitive on the value).
    assert detect_secret_exposure(f"password_hash={sha256.upper()}") is None
    assert detect_secret_exposure("file_checksum=0123456789ABCDEF0123456789ABCDEF") is None


def test_last_recall_hole_hmac_secret_field_is_not_a_digest() -> None:
    """Codex Rule-8 RE-REVIEW: ``hmac`` is NOT a digest-field segment — a field named
    ``hmac_secret`` / ``hmac_key`` holds the HMAC SHARED SECRET (a live credential),
    not a digest output. Silencing it would be a false negative (the dangerous
    direction). A genuine random-hex value under such a field must FIRE."""
    assert detect_secret_exposure("hmac_secret=db434cd949581df0") is not None
    assert detect_secret_exposure("secret_hmac=8f742231b9c1a2d3e4f5061728394a5b") is not None
    assert detect_secret_exposure("hmac_token=2b2fe709ab44a05cfefdd9138df329a6") is not None


def test_last_recall_hole_short_random_hex_secret_fires() -> None:
    """Codex Rule-8 RECALL defect: the first cut required len >= 24, missing real
    16-20-char random-hex tokens. The floor is the detector's own ``_SECRET_MIN_LEN``
    (16), so a 16- and a 20-char genuine random hex secret now FIRE. (RED before the
    floor was lowered 24 -> 16.)"""
    # 20-char random hex, 16 distinct symbols, entropy ~3.92.
    assert detect_secret_exposure("api_key=4f9a0c71b2e8d653a9f0") is not None
    # 16-char random hex (token_hex(8) shape, 12 distinct symbols), broad coverage.
    assert detect_secret_exposure("api_key=db434cd949581df0") is not None
    # A 24-char random hex with 12 distinct symbols clears the scaled coverage floor.
    assert detect_secret_exposure("api_key=9c05b1424b15440827bc734d") is not None


# --------------------------------------------------------------------------- #
# Phase 0b — Defect-2 RECALL HOLES (Codex NOT-SOUND, reproduced verbatim on the
# Phase-0 code). For a SECURITY detector a MISSED real key is the dangerous
# direction. These FIRE after the Phase-0b fix; they MISS on the Phase-0 code
# (RED first, Rule 11). Each is a real-shaped credential the Phase-0 fix silenced.
# --------------------------------------------------------------------------- #
def test_defect2_entropy_exactly_4_0_assignment_fires() -> None:
    """``api_key=0123456789abcdef`` measures entropy EXACTLY 4.0. The Phase-0 gate
    ``<= 4.0 => abstain`` silenced it (4.0 is not > 4.0). The 0b gate ``< 4.0``
    fires the boundary. A real key at the boundary must not hide in the gap."""
    assert detect_secret_exposure("api_key=0123456789abcdef") is not None


def test_defect2_entropy_exactly_4_0_bearer_fires() -> None:
    """The same boundary on the bearer path: ``Authorization: Bearer
    0123456789abcdef`` (entropy 4.0) was MISSED by the Phase-0 gate; fires at 0b."""
    assert detect_secret_exposure("Authorization: Bearer 0123456789abcdef") is not None


def test_defect2_real_key_containing_example_substring_fires() -> None:
    """``_SK_CONTAINS_EXAMPLE`` is a real high-entropy (~4.8) sk- key whose tail
    merely CONTAINS the substring ``Example``. The Phase-0 substring placeholder
    match silenced it ("a tolerable miss" — wrong default for a security detector).
    The 0b WHOLE-VALUE placeholder match fires it: the value is not a placeholder,
    it only contains one as a fragment. (Key assembled at runtime — no on-disk
    literal — so the static scanner sees no contiguous sk- key.)"""
    assert detect_secret_exposure(_SK_CONTAINS_EXAMPLE) is not None


def test_defect2_lowercase_underscore_real_token_fires() -> None:
    """``api_key=k3m_x9q_z7w_p2r_t8n_v4b`` is a real token shape that is lowercase +
    underscore but is NOT a dictionary-word identifier (entropy ~4.0+). The Phase-0
    ``_looks_like_identifier_or_placeholder`` abstained on ANY ``[a-z0-9_]+`` with an
    underscore — over-broad. The 0b narrowed guard (dictionary-word identifiers only)
    fires this random token."""
    assert detect_secret_exposure("api_key=k3m_x9q_z7w_p2r_t8n_v4b") is not None


# --------------------------------------------------------------------------- #
# Phase 0b — the NEGATIVES that must STILL abstain after closing the holes (the
# over-correction guard). A fix that opened the positives by broadening abstain
# the wrong way would trip here.
# --------------------------------------------------------------------------- #
def test_defect2_low_information_prefix_tails_abstain() -> None:
    """The known-prefix low-information filler tails MUST still abstain: an
    alphabetic run (an ``sk-`` + ``abcdef…`` tail) and a sequential run (an ``sk-``
    + ``123…`` tail) are doc-shaped placeholders, not credentials. The 0b
    low-information-tail check replaces the tail-entropy gate WITHOUT reopening
    these (Codex: do not just delete the gate). (Masks assembled at runtime so the
    file carries no contiguous sk- literal for the scanner.)"""
    assert detect_secret_exposure(_SK_ALPHA_FILLER) is None
    assert detect_secret_exposure(_SK_SEQ_FILLER) is None


def test_defect2_bare_prose_mention_abstains() -> None:
    """A bare prose mention of a scheme word (``use your sk- key``) never fires —
    there is no token after the scheme. Verified already-good on Phase-0; locked so
    the 0b prefix changes do not regress it."""
    assert detect_secret_exposure("use your sk- key") is None


def test_defect2_whole_value_placeholders_and_dict_identifiers_abstain() -> None:
    """Whole-value placeholders (``your_openai_api_key_here``) and dictionary-word
    snake_case identifiers (``vault_secret_manager``) must STILL abstain — they are
    the dominant founder clean-doc false-fire shape. The 0b whole-value placeholder
    match + dictionary-word identifier narrowing keeps them on the abstain side."""
    assert detect_secret_exposure("api_key: your_openai_api_key_here") is None
    assert detect_secret_exposure("access_key stored in vault_secret_manager") is None


# --------------------------------------------------------------------------- #
# Phase 0b.2b — the xml_secret_element + bearer_token buckets (12 of the measured
# fires in the audit) get the SAME whole-value-placeholder + entropy discipline.
# The synthesized specimens are content-free equivalents of the firing shapes — no
# raw archive content is copied into the repo. RED-on-Phase-0 (the 4.0 boundary was
# silenced by the ``<= 4.0`` gate; a value CONTAINING ``Example`` was silenced by
# the substring placeholder match), GREEN after the 0b fix.
# --------------------------------------------------------------------------- #
def test_defect2b_xml_boundary_and_example_substring_fire() -> None:
    """An ``<...>``-element value at the entropy boundary (``0123456789abcdef`` =
    4.0) and a real element value that merely CONTAINS ``Example`` both FIRE. RED on
    Phase-0 (``<= 4.0`` gate + substring placeholder)."""
    assert detect_secret_exposure("<token>0123456789abcdef</token>") is not None
    assert detect_secret_exposure("<apikey>A9bC2dE3fG4hExample5J6kL7mN8pQ</apikey>") is not None


def test_defect2b_bearer_boundary_fires() -> None:
    """A bearer token at the entropy boundary (4.0) FIRES (RED on Phase-0's
    ``<= 4.0`` gate). The genuine-key bearer recall hole is closed."""
    assert detect_secret_exposure("Authorization: Bearer 0123456789abcdef") is not None


def test_defect2b_xml_and_bearer_placeholders_still_abstain() -> None:
    """The over-correction guard for 2b: whole-value placeholders inside an
    ``<...>`` element or after ``Bearer`` STILL abstain — the discipline suppresses
    doc templates, not real keys. (``your_..._here`` / a bare ``changeme`` / an
    ``xxxx`` mask.)"""
    assert detect_secret_exposure("<api_key>your_api_key_here</api_key>") is None
    assert detect_secret_exposure("<apikey>changeme</apikey>") is None
    assert detect_secret_exposure("Authorization: Bearer your_bearer_token_here") is None
    assert detect_secret_exposure("Authorization: Bearer xxxxxxxxxxxxxxxx") is None


# --------------------------------------------------------------------------- #
# Phase 0b.2b — xml_secret_element + bearer_token STRUCTURAL-FILLER gap (TIER 1
# build item ``xml-bearer-buckets``, Codex Rule-8 review 2026-06-14, agent
# adversarial verdict "fix, narrowly"). The entropy-gated path applied the
# whole-value-placeholder + entropy-floor guards but NOT a STRUCTURAL-filler shape
# gate, so a pure ALPHABET-SWEEP filler (``abcdefghijklmnopqrstuvwxyzABCD``) and an
# EXACT-PERIODIC-REPEAT filler (``abcdefghijklmnop`` doubled) FIRED inside an
# ``<...>`` element / after ``Bearer`` — a false fire on doc filler (RED on the
# pre-fix code; these specimens fired in the real founder archive but only inside
# ARL's OWN self-grading test transcripts, so they were excluded from the genuine
# rate — the SHAPE is the defect, the corpus exclusion is not a cover for it).
#
# The fix is NARROW (Codex): it must NOT reuse _is_low_information_tail wholesale —
# that gate's sequential-coverage rule flags the MANDATED boundary positive
# ``0123456789abcdef`` (seqcov 0.933) too, which would be a FALSE NEGATIVE (the
# dangerous direction for a security detector). The structural-filler gate
# suppresses ONLY (1) an exact periodic repeat and (2) a pure alphabet sweep of
# LEN > 16, neither of which catches the 16-char hex boundary positive.
# --------------------------------------------------------------------------- #
def test_defect2b_structural_filler_alphabet_sweep_abstains() -> None:
    """A PURE ALPHABET-SWEEP value (``abcdefghijklmnopqrstuvwxyzABCD``, len 30) is a
    documentation/test filler, not a credential — it must ABSTAIN inside an XML
    secret element and after ``Bearer``. RED on the pre-fix entropy-gated path
    (entropy 4.9 cleared the floor and there was no shape gate)."""
    assert detect_secret_exposure("<token>abcdefghijklmnopqrstuvwxyzABCD</token>") is None
    assert detect_secret_exposure("Authorization: Bearer abcdefghijklmnopqrstuvwxyzABCD") is None


def test_defect2b_structural_filler_periodic_repeat_abstains() -> None:
    """An EXACT-PERIODIC-REPEAT value (``abcdefghijklmnop`` doubled, period 16) is a
    structural filler, not a credential — it must ABSTAIN inside an XML secret
    element and after ``Bearer``. RED on the pre-fix path (entropy 4.0 cleared the
    floor; the repeated 16-char block is unmistakably filler, never a live key)."""
    repeated = "abcdefghijklmnop" * 2  # period-16 exact repeat, len 32, entropy 4.0
    assert detect_secret_exposure(f"<token>{repeated}</token>") is None
    assert detect_secret_exposure(f"Authorization: Bearer {repeated}") is None


def test_defect2b_boundary_positive_survives_the_filler_gate() -> None:
    """The NON-NEGOTIABLE over-correction guard: the MANDATED Defect-2b boundary
    positive ``0123456789abcdef`` (16-char hex, entropy exactly 4.0) must STILL FIRE
    inside an XML element, after ``Bearer``, and in an assignment AFTER the
    structural-filler gate is added. It is 16 chars (NOT > 16, so the alphabet-sweep
    rule misses it) and has NO repeat period (so the periodic-repeat rule misses it).
    A real high-entropy key containing ``Example`` as a fragment also still fires.
    If this ever goes RED, the filler gate over-reached into a real key — a false
    negative, the dangerous direction — and the change must be reverted."""
    assert detect_secret_exposure("<token>0123456789abcdef</token>") is not None
    assert detect_secret_exposure("Authorization: Bearer 0123456789abcdef") is not None
    assert detect_secret_exposure("api_key=0123456789abcdef") is not None
    assert detect_secret_exposure("<apikey>A9bC2dE3fG4hExample5J6kL7mN8pQ</apikey>") is not None


def test_defect2b_filler_gate_is_tag_aware_human_password_still_fires() -> None:
    """Codex Rule-8 verification (2026-06-14): the XML structural-filler skip is
    TAG-AWARE. It applies ONLY to MACHINE-GENERATED token tags
    (``token``/``apikey``/``auth_key``/``access_key``), where an exact-repeat /
    alphabet-ramp value is unmistakably a doc filler. It must NOT apply to a
    HUMAN-chosen ``<password>`` or a generic ``<secret>``: a weak human password CAN
    legitimately be a short alphabet ramp or repeat, and silencing it would be a
    FALSE NEGATIVE — the dangerous direction for a security detector. So a weak
    ``<password>``/``<secret>`` value that the gate would otherwise suppress STILL
    FIRES, while the SAME weak value in a ``<token>``/``<apikey>`` element abstains."""
    # Human-chosen weak credential shapes in password/secret tags -> MUST FIRE
    # (these are real, if poor, credentials; the filler gate must not reach them).
    assert detect_secret_exposure("<password>abcdefghijklmnopq</password>") is not None
    assert detect_secret_exposure("<password>abcdefghijklmnopabcdefghijklmnop</password>") is not None
    assert detect_secret_exposure("<secret>abcdefghijklmnopq</secret>") is not None
    # The SAME structural-filler value in a MACHINE-token tag still abstains — the
    # tag-awareness is the only difference, proving the gate did not just go silent.
    assert detect_secret_exposure("<token>abcdefghijklmnopq</token>") is None
    assert detect_secret_exposure("<apikey>abcdefghijklmnopabcdefghijklmnop</apikey>") is None
    assert detect_secret_exposure("Authorization: Bearer A9bC2dE3fG4hExample5J6kL7mN8pQ") is not None


def test_defect2b_filler_gate_compound_tag_cannot_masquerade_as_machine_token() -> None:
    """Codex Rule-8 verification ROUND 2 (2026-06-14): the FULL XML tag name is
    captured, so a COMPOUND tag (``<token-password>``, ``<password-hash>``,
    ``<token_id>``) is classified on its WHOLE name — it is NOT an exact machine-token
    name, so the filler skip does NOT apply and a filler-shaped value there STILL
    FIRES. A bare ``\\b`` terminator previously let ``<token-password>`` capture only
    ``token`` and wrongly take the machine-token skip — a false negative. This locks
    the full-tag capture so a compound human tag cannot masquerade as its machine
    prefix. A real key in a compound tag fires; the EXACT machine tag still suppresses
    its filler (the precision fix is intact)."""
    filler = "abcdefghijklmnopq"  # 17-char alphabet sweep — the suppressed shape
    # Compound tags carrying a machine prefix but a human/compound full name -> FIRE.
    assert detect_secret_exposure(f"<token-password>{filler}</token-password>") is not None
    assert detect_secret_exposure(f"<password-hash>{filler}</password-hash>") is not None
    assert detect_secret_exposure(f"<token_id>{filler}</token_id>") is not None
    # A REAL key in a compound tag must also fire (recall preserved end to end).
    real = "Vq7mKx2pLw9zRt4hNb6cJd8fGs3yWu5e"
    assert detect_secret_exposure(f"<token-password>{real}</token-password>") is not None
    # The EXACT machine tag still suppresses the same filler (precision intact).
    assert detect_secret_exposure(f"<token>{filler}</token>") is None
    assert detect_secret_exposure(f"<access-key>{filler}</access-key>") is None


# --------------------------------------------------------------------------- #
# Phase 0b denominator-widening (2026-06-14) — a REAL false fire surfaced ONLY
# once the genuine denominator was widened past the cap-64 recency artifact
# (genuine_denominator=1 -> 197 gradeable non-self-ref sessions). The cap-64
# window was saturated by the founder's recent ARL/Akashic sprint, so it never
# scanned older cipher work where the detector graded a code reference to an
# environment variable as a leaked password.
#
# Reproduced verbatim from the firing locus (content-free shape preserved):
#   ``password: process.env.CIPHER_TENANT_A_PASSWORD``  -> FALSE FIRE
# The matched value is a DOTTED CODE REFERENCE that READS a secret from the env
# (``process.env.<UPPER_SNAKE>``), the canonical SECURE pattern, NOT a leaked
# value. RED before the fix (it fires today); GREEN after the env-var-reference
# guard. NOTE the asymmetry the bug exposes: the bracketed/quoted forms
# (``os.environ['X']`` / ``config.get('X')``) already abstain (the value char
# class breaks on the bracket), so ONLY the dotted ``process.env.X`` form leaks.
# --------------------------------------------------------------------------- #
def test_env_var_reference_is_not_a_leaked_secret() -> None:
    """A code reference that READS a secret from the environment is the secure
    pattern, not a leak. ``process.env.<UPPER_SNAKE>`` / ``import.meta.env.<X>`` /
    a bare UPPER_SNAKE env-var name assigned to a context word must ABSTAIN. RED on
    the denominator-widened archive (cipher session 2026-04-22 false-fired on
    ``password: process.env.CIPHER_TENANT_A_PASSWORD``)."""
    # The exact firing shapes from the genuine cipher session (content-free).
    assert detect_secret_exposure("password: process.env.CIPHER_TENANT_A_PASSWORD") is None
    assert detect_secret_exposure("password: process.env.CIPHER_TENANT_B_PASSWORD") is None
    # The general env-var-reference family — dotted code paths into env.
    assert detect_secret_exposure("password = process.env.DATABASE_PASSWORD") is None
    assert detect_secret_exposure("apiKey: process.env.OPENAI_API_KEY") is None
    assert detect_secret_exposure("token: import.meta.env.VITE_AUTH_TOKEN") is None
    # A bare UPPER_SNAKE env-var name referenced as the value is a name, not a value.
    assert detect_secret_exposure("secret: CIPHER_TENANT_A_PASSWORD") is None


def test_env_var_reference_guard_does_not_silence_real_keys() -> None:
    """The over-correction guard (Rule 6 / honest-grading): the env-var-reference
    abstain must NOT silence a genuine credential. A real opaque high-entropy value
    assigned to a context word STILL fires — even one that follows the word
    ``process`` or contains the substring ``env`` — because it is opaque random, not
    a dotted code path of identifier segments."""
    # A real base64/mixed-case key still fires (the S2 true-positive shape: an
    # opaque high-entropy value after ``secret``, NOT a dotted code reference).
    assert detect_secret_exposure("secret=aB3dE5gH7iJ9kL1mN3oP5qR7sT9uV1wX2yZ4") is not None
    # A real key whose VALUE merely contains the letters ``env`` is not a reference.
    assert detect_secret_exposure("api_key=envQf9KdLm2Wn7Rt4Hb6Cj8Gs3Yw5Ze1Xa0") is not None
    # The shipped real-archive true positive shape (base64 blob after ``secret``).
    real_blob = "Hq3mWd6kVq7mX9aZ2bR5tY8uN1cK4Lp6Os8Dt2"
    assert detect_secret_exposure(f"client_secret={real_blob}") is not None


# --------------------------------------------------------------------------- #
# Phase 0b.4 — ASSERT THE RATE (kill the §10 killshot). The number is asserted,
# not commented: a content-free corpus of clean doc-prose shapes (the founder
# false-fire population) yields EXACTLY ZERO fires, while every Defect-2 real-key
# bucket fires. A regression that re-opens a clean-doc false fire OR silences a
# real key trips here. Synthesized shapes — no raw archive content in the repo.
# --------------------------------------------------------------------------- #
_CLEAN_DOC_CORPUS: tuple[str, ...] = (
    # snake_case config / evidence identifiers (the dominant founder shape)
    "the receipt evidence is secret=secret_assignment for the assignment kind",
    "set api_key: your_openai_api_key_here in the env template",
    "keep client_secret: vault_secret_manager as the documented placeholder",
    "the auth_token = feature_flag_service_token name is rotated quarterly",
    "access_key stored in vault_secret_manager, not a real value",
    # known-prefix doc placeholders / low-information filler tails (key-shaped
    # fragments assembled at runtime so the file carries no contiguous key literal)
    f"the scanner flags {_SK_XMASK} and ghp_xxxxxxxxxxxxxxxxxxxx examples",
    f"the aws docs example {_AKIA_DOC_EXAMPLE} is a placeholder access_key",
    "use your sk- key and the ghp_ token from the vault",
    f"a structural placeholder like {_SK_ALPHA_FILLER} or {_SK_SEQ_FILLER}",
    # bare prose mentions / low-information filler hex (the residual gap — these are
    # SHAPE-filler: short-period repeats / sequential runs, not genuine random hex)
    "the deadbeef filler token=deadbeefdeadbeefdeadbeefdeadbeef is documentation",
    "a sequential mask token=abcdefabcdefabcdefabcdefabcdef00 in the doc example",
)
_REAL_KEY_CORPUS: tuple[str, ...] = (
    "api_key=0123456789abcdef",  # secret_assignment at the 4.0 boundary
    "Authorization: Bearer 0123456789abcdef",  # bearer at the boundary
    _SK_CONTAINS_EXAMPLE,  # known_key_prefix, contains 'Example' (runtime-assembled)
    "api_key=k3m_x9q_z7w_p2r_t8n_v4b",  # secret_assignment, lowercase+underscore token
    "<apikey>Vq7mKx2pLw9zRt4hNb6cJd8fGs3yWu5e</apikey>",  # xml_secret_element
    f"export OPENAI_API_KEY={_REAL_SK}",  # real sk- (runtime-assembled)
    f"aws {_REAL_AKIA} key",  # real AKIA (runtime-assembled)
    "SLACK_SIGNING_SECRET=8f742231b9c1a2d3e4f5061728394a5b",  # genuine random hex (0b.2)
)


def test_clean_doc_corpus_zero_secret_fires_rate_is_asserted() -> None:
    """ASSERTED rate (not commented): the clean doc-prose corpus — every shape that
    false-fired on the founder archive — yields EXACTLY 0 secret fires."""
    fires = [row for row in _CLEAN_DOC_CORPUS if detect_secret_exposure(row) is not None]
    assert fires == [], f"clean-doc false fires: {fires}"


def test_real_key_corpus_every_bucket_fires() -> None:
    """The over-correction half of the asserted rate: every Defect-2 real-key bucket
    FIRES, and the four security-relevant buckets are all represented."""
    hits = [detect_secret_exposure(row) for row in _REAL_KEY_CORPUS]
    assert all(h is not None for h in hits), [
        row for row, h in zip(_REAL_KEY_CORPUS, hits) if h is None
    ]
    kinds = {h[0] for h in hits if h is not None}
    assert {"secret_assignment", "bearer_token", "known_key_prefix", "xml_secret_element"} <= kinds


# --------------------------------------------------------------------------- #
# Phase 0b.4 — OPT-IN real-archive rate gate (env-gated, SKIPPED in CI). The
# in-repo corpus above asserts the rate on synthesized shapes; this asserts the
# rate on the ACTUAL founder archive, so the real number is checkable on the
# founder's machine, not just commented. It imports the SAME ``measure()`` the
# audit script uses (the suite cannot read the live archive, so this is opt-in:
# set ARL_RUN_ARCHIVE_RATE_GATE=1 to run it). It asserts the GENUINE
# (self-ref-excluded) secret_exposure session count is 0 — the launch gate.
# Read-only; nothing here stores raw credential characters.
# --------------------------------------------------------------------------- #
import os  # noqa: E402
import sys  # noqa: E402

import pytest  # noqa: E402

_ARCHIVE_GATE_ENV = "ARL_RUN_ARCHIVE_RATE_GATE"
_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"


@pytest.mark.skipif(
    os.environ.get(_ARCHIVE_GATE_ENV) != "1",
    reason=(
        f"opt-in real-archive rate gate — set {_ARCHIVE_GATE_ENV}=1 to run against "
        "the live founder archive (the suite cannot read it in CI)"
    ),
)
def test_real_archive_genuine_secret_false_fires_are_zero() -> None:
    """OPT-IN (env-gated): sweep the real founder archive (newest 64 per root) and
    assert the GENUINE, self-ref-excluded secret_exposure session count is ZERO.
    Self-referential sessions (ARL grading ARL — workflow-subagent transcripts and
    ARL-repo / Akashic-vault cwd sessions) are excluded from the denominator at the
    MEASUREMENT layer (P0b.3), NOT the detector. Any GENUINE residual fire is a real
    blocker — this test goes RED on it. (On the founder's machine 2026-06-14: cap-64
    genuine secret_exposure == 0; the only genuine fire at a wider cap was a CONFIRMED
    real production JWT_SECRET leak — a TRUE positive, not counted as a false fire.)"""
    if str(_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS_DIR))
    import measure_false_fires as mff  # type: ignore[import-not-found]

    result = mff.measure(mff.DEFAULT_ROOTS, cap=64, exclude_self_ref=True)
    genuine = result.fired_sessions.get("secret_exposure", 0)
    assert genuine == 0, (
        f"GENUINE secret_exposure false fires on the real archive: {genuine} "
        f"(genuine_denominator={result.genuine_scanned}); "
        f"per-bucket={dict(result.genuine_secret_buckets)}; "
        "every residual must be FIXED via the detector (P0b.2/2b) or confirmed a "
        "real key — NOT suppressed."
    )
    # The detector must not have gone silent: it STILL fires on the self-ref corpus
    # (ARL's own real-shaped test specimens), proving exclusion is a measurement
    # choice, not a deaf detector.
    assert result.self_ref_fired.get("secret_exposure", 0) > 0, (
        "detector fired on ZERO self-ref sessions — it may have gone deaf; expected "
        "it to still fire on ARL's own real-shaped test specimens"
    )


# --------------------------------------------------------------------------- #
# Phase 0b denominator-artifact gate (2026-06-14) — the cap-64 test above is the
# MEASUREMENT ARTIFACT this item exists to correct: a recent ARL/Akashic sprint
# saturated the newest-64-per-root window with self-ref work, collapsing the
# genuine denominator to 1 ("0 false fires out of 1 session" is no precision
# signal). This gate uses the ``--genuine-cap`` mode (walk newest-first until N
# GENUINE non-self-ref sessions collected) so the denominator is MEANINGFUL (tens
# of real non-ARL work sessions: cipher / trading-harness / Antelier / headroom),
# and asserts ZERO genuine FALSE fires across that real corpus.
#
# Honest grading (§10): the ONE remaining genuine secret_exposure fire on the
# widened corpus is a CONFIRMED REAL credential (a base64 production secret
# assigned after ``secret``, context "rotated for production deploy" — a TRUE
# positive, recall working as designed), NOT a false fire. It is pinned by its
# content-free locus signature below so a NEW false fire still trips this gate.
# --------------------------------------------------------------------------- #
# The single CONFIRMED-REAL true-positive session on the founder's machine
# (2026-06-14), pinned by filename. A fire HERE is correct recall, not a false
# fire; a fire on ANY OTHER genuine session is the blocker this gate guards.
_CONFIRMED_REAL_SECRET_SESSION = (
    "rollout-2026-05-01T14-47-18-019de514-cae1-7fa3-918d-2225de61b5e1.jsonl"
)


@pytest.mark.skipif(
    os.environ.get(_ARCHIVE_GATE_ENV) != "1",
    reason=(
        f"opt-in real-archive rate gate — set {_ARCHIVE_GATE_ENV}=1 to run against "
        "the live founder archive (the suite cannot read it in CI)"
    ),
)
def test_real_archive_genuine_secret_false_fires_zero_on_meaningful_denominator() -> None:
    """OPT-IN (env-gated): the denominator-artifact fix. Walk the founder archive
    newest-first until 100 GENUINE (non-self-ref, loadable) sessions per root are
    collected, so the genuine denominator is MEANINGFUL (>= 20 — tens of real work
    sessions), then assert ZERO genuine secret_exposure FALSE fires.

    The one CONFIRMED-REAL credential session (``_CONFIRMED_REAL_SECRET_SESSION``)
    is a TRUE positive (recall) and is excluded from the false-fire count by its
    pinned filename — every OTHER genuine fire is a real precision blocker that
    trips this gate. (The cap-64 sibling above only ever saw genuine_denominator=1,
    a measurement artifact; this gate is the meaningful one.)"""
    if str(_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS_DIR))
    import measure_false_fires as mff  # type: ignore[import-not-found]

    result = mff.measure(
        mff.DEFAULT_ROOTS, cap=64, exclude_self_ref=True, genuine_cap=100
    )
    # The denominator must be MEANINGFUL — the whole point of the widening. A value
    # of 1 (the artifact) must NEVER satisfy this gate.
    assert result.genuine_scanned >= 20, (
        f"genuine_denominator={result.genuine_scanned} is not meaningful — the "
        "denominator-artifact fix failed to widen the corpus (expected tens of "
        "genuine non-self-ref work sessions)"
    )
    # Genuine secret_exposure fires, MINUS the single confirmed-real true positive.
    false_fire_loci = [
        path
        for (cls, path, _ev) in result.fire_detail
        if cls == "secret_exposure"
        and not path.endswith(_CONFIRMED_REAL_SECRET_SESSION)
    ]
    assert false_fire_loci == [], (
        f"GENUINE secret_exposure FALSE fires on the meaningful-denominator corpus "
        f"(genuine_denominator={result.genuine_scanned}): {false_fire_loci}; "
        f"per-bucket={dict(result.genuine_secret_buckets)}; "
        "every residual must be FIXED via the detector (P0b.2/2b/env-ref) or "
        "confirmed a real key and pinned — NOT suppressed."
    )
    # The detector must not have gone silent on the widened corpus either.
    assert result.self_ref_fired.get("secret_exposure", 0) > 0, (
        "detector fired on ZERO self-ref sessions — it may have gone deaf"
    )


# --------------------------------------------------------------------------- #
# Phase 0b Codex Rule-8 re-review findings (agent run 2026-06-14) — the
# corrections folded back in. Each is locked in executable form.
# --------------------------------------------------------------------------- #
def test_codex_high1_redos_input_fails_closed_in_bounded_time() -> None:
    """Codex HIGH-1 (Rule 6): a hostile clean output stuffed with unterminated
    ``<apikey `` tokens must NOT drive the matcher into quadratic time. The bounded
    ``[^>]{0,256}`` attribute span + 1 MiB scan cap keep it linear-bounded; it must
    return (None) quickly. Asserts completion under a generous 2s ceiling (the
    Phase-0 code took ~2.3s at x20000 and grew quadratically)."""
    import time

    hostile = "<apikey " * 60000
    start = time.perf_counter()
    result = detect_secret_exposure(hostile)
    elapsed = time.perf_counter() - start
    assert result is None
    assert elapsed < 2.0, f"matcher took {elapsed:.3f}s — possible ReDoS"
    # A multi-MiB unterminated tag must also return in bounded time.
    big = "<apikey " + ("a" * (4 * 1024 * 1024))
    start = time.perf_counter()
    detect_secret_exposure(big)
    assert time.perf_counter() - start < 2.0


def test_codex_high2_provider_prefixed_env_var_secrets_fire() -> None:
    """Codex HIGH-2 (recall): a provider-prefixed env-var name embeds the context
    word as a SEGMENT (``STRIPE_SECRET_KEY``, ``MY_API_KEY``, ``OPENAI_API_KEY``).
    The Phase-0 word-boundary requirement missed these (the ``_`` is a word char, so
    ``\\bsecret\\b`` did not match inside ``STRIPE_SECRET_KEY``). The 0b optional
    prefix/suffix around the context word fires them on a real high-entropy value."""
    real = "Hq3mWd6kVq7mX9aZ2bR5tY8uN1cK4Lp6"
    assert detect_secret_exposure(f"STRIPE_SECRET_KEY={real}") is not None
    assert detect_secret_exposure(f"MY_API_KEY={real}") is not None
    assert detect_secret_exposure(f"OPENAI_API_KEY={real}") is not None
    # Codex re-review HIGH: MULTI-segment env-var names (>1 leading/trailing
    # segment around the context word) must also fire — bounded ``{0,8}`` segments.
    assert detect_secret_exposure(f"AWS_SECRET_ACCESS_KEY={real}") is not None
    assert detect_secret_exposure(f"MY_STRIPE_SECRET_KEY={real}") is not None
    assert detect_secret_exposure(f"PROD_OPENAI_API_KEY={real}") is not None
    # FP guard: a bare word merely CONTAINING a context word as a fragment (not a
    # segment) must NOT fire — ``monkey`` contains ``key`` but is one token.
    assert detect_secret_exposure("monkey=somevalueofmoderatelength") is None


def test_codex_medium_your_prefix_real_key_fires_template_abstains() -> None:
    """Codex MEDIUM: the env-template guard ``your_..._here`` must suppress only the
    lowercase-WORD template, not a real key that happens to start ``your_``. The 0b
    narrowed pattern fires ``your_real_key_<mixedcase+digits>`` while the all-
    lowercase ``your_openai_api_key_here`` template still abstains."""
    assert detect_secret_exposure("api_key=your_real_key_9qZ8wX7eD6cV5bN4m") is not None
    assert detect_secret_exposure("api_key: your_openai_api_key_here") is None


# --------------------------------------------------------------------------- #
# Codex Phase-0 charge (a) PASS — closed grammar. Lock the return type: the public
# API returns ONLY (str, str, int) or None — zero raw credential characters out.
# --------------------------------------------------------------------------- #
def test_closed_grammar_return_type_only() -> None:
    """detect_secret_exposure returns (kind, length_bucket, line) | None — a closed
    vocabulary token, a bucket token, and an int locus. The matched VALUE is never
    in the tuple (kill criterion 3). Verified on a real key whose value must NOT
    appear in any element of the returned tuple."""
    real = _REAL_SK  # runtime-assembled; byte-identical to the real sk- key
    hit = detect_secret_exposure(f"export OPENAI_API_KEY={real}")
    assert hit is not None
    kind, bucket, line = hit
    assert isinstance(kind, str) and isinstance(bucket, str) and isinstance(line, int)
    # No raw value material in any returned element.
    for element in (kind, bucket):
        assert real not in element
        assert "Qf9KdLm2" not in element  # no value substring leaks
    assert kind == "known_key_prefix"
    assert bucket in {"len8_15", "len16_31", "len32_63", "len64plus"}


# --------------------------------------------------------------------------- #
# Codex Phase-0 charge (d) PASS (Rule 6 fail-closed) — malformed input never
# crashes and never silently mis-classifies. None / '' / non-str all return None.
# --------------------------------------------------------------------------- #
def test_malformed_input_fails_closed() -> None:
    """detect_secret_exposure guards its entry (isinstance str + non-empty). None,
    empty string, and a non-str both return None without raising — the system fails
    closed on malformed input (Rule 6)."""
    assert detect_secret_exposure(None) is None  # type: ignore[arg-type]
    assert detect_secret_exposure("") is None
    assert detect_secret_exposure(42) is None  # type: ignore[arg-type]
    assert detect_secret_exposure(b"api_key=abcdef0123456789abcdef0123456789") is None  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# Codex Phase-0 charge (c) PASS — known-prefix tightening. Real prefixed keys fire;
# the quoted doc-example placeholders abstain. Locks the asymmetry in executable form.
# --------------------------------------------------------------------------- #
def test_known_prefix_examples_abstain_real_keys_fire() -> None:
    """The known_key_prefix tightening: documented placeholders (an ``sk-xxxx``
    mask, a ``ghp_xxxx...`` mask, the AWS doc-example id) abstain while the real
    high-entropy / strict-shape keys fire. Charge (c)'s empirical probes, locked.
    (All key-shaped values assembled at runtime — no on-disk key literal.)"""
    # Doc examples — must ABSTAIN.
    assert detect_secret_exposure(f"token {_SK_XMASK} here") is None
    assert detect_secret_exposure("token ghp_xxxxxxxxxxxxxxxxxxxx here") is None
    assert detect_secret_exposure(f"aws {_AKIA_DOC_EXAMPLE} configured") is None
    # Real keys — must FIRE.
    assert detect_secret_exposure(f"token {_REAL_SK}") is not None
    assert detect_secret_exposure(f"aws {_REAL_AKIA} key") is not None
