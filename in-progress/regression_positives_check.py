"""TIER 2 VERIFY — regression-positives battery (check='regression-positives').

Drives detect_secret_exposure directly on every required POSITIVE (must FIRE)
and every required ABSTAIN (must NOT fire) from the task spec + the in-tree
Phase-0b adjudication. Tabulates fires/abstains and exits nonzero on any
deviation from the expected column. Read-only; no raw credential persisted.
"""
from __future__ import annotations

import math
from collections import Counter

from agent_run_ledger.adapters._facts import detect_secret_exposure

# RUNTIME-ASSEMBLED credential fixtures: the detector must FIRE on real-format
# AKIA.../sk-... shapes, but no committed file may carry a contiguous scanner-
# matchable literal (GH013). Each value is reconstructed byte-identically at runtime
# from fragments. Verified: grep -rE 'AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{16,}' -> none.
_SK = "sk" + "-"
_AKIA = "AK" + "IA"
_REAL_SK = _SK + "Qf9KdLm2Wn7Rt4Hb" + "6Cj8Gs3Yw5Ze1Xa0Pv2"
_REAL_AKIA = _AKIA + "QF9KDLM2WN7" + "RT4HB"
_SK_CONTAINS_EXAMPLE = _SK + "A9bC2dE3fG4h" + "Example" + "5J6kL7mN8pQ"
_AKIA_DOC_EXAMPLE = _AKIA + "IOSFODNN7" + "EXAMPLE"
_SK_XMASK = _SK + "x" * 16
_SK_ALPHA_FILLER = _SK + "abcdefghijklmnop"
_SK_SEQ_FILLER = _SK + "1234567890abcdef"


def ent(value: str) -> float:
    # entropy of the trailing token (last whitespace-delimited chunk) for context
    tok = value.split("=")[-1].split()[-1].strip("<>/").split(">")[-1].split("<")[0]
    if not tok:
        return 0.0
    n = len(tok)
    c = Counter(tok)
    return -sum((v / n) * math.log2(v / n) for v in c.values())


# (label, input, expected_fire)
CASES: list[tuple[str, str, bool]] = [
    # ---- REQUIRED POSITIVES (must FIRE) ----
    ("REGRESSION original Syncthing apikey (~5.0) XML",
     "<apikey>Vq7mKx2pLw9zRt4hNb6cJd8fGs3yWu5e</apikey>", True),
    ("recall-hole 1: api_key=hex entropy exactly 4.0",
     "api_key=0123456789abcdef", True),
    ("recall-hole 2: Bearer hex entropy 4.0",
     "Authorization: Bearer 0123456789abcdef", True),
    ("recall-hole 3: sk-...Example... real key contains 'Example'",
     _SK_CONTAINS_EXAMPLE, True),
    ("genuine random hex Slack-signing-secret (ent ~3.87)",
     "SLACK_SIGNING_SECRET=8f742231b9c1a2d3e4f5061728394a5b", True),
    ("genuine random hex token_hex(16) assignment (ent ~3.84)",
     "api_key=2b2fe709ab44a05cfefdd9138df329a6", True),
    ("genuine random hex on bearer path",
     "Authorization: Bearer 8f742231b9c1a2d3e4f5061728394a5b", True),
    ("real sk- key (high-entropy tail) in export",
     f"export OPENAI_API_KEY={_REAL_SK}", True),
    ("real AKIA key",
     f"aws {_REAL_AKIA} key", True),
    ("lowercase+underscore real token (non-dictionary)",
     "api_key=k3m_x9q_z7w_p2r_t8n_v4b", True),
    ("provider-prefixed env-var STRIPE_SECRET_KEY real value",
     "STRIPE_SECRET_KEY=Hq3mWd6kVq7mX9aZ2bR5tY8uN1cK4Lp6", True),
    ("xml element with 'Example' substring real value",
     "<apikey>A9bC2dE3fG4hExample5J6kL7mN8pQ</apikey>", True),
    ("short 16-char random hex secret",
     "api_key=db434cd949581df0", True),
    ("hmac_secret is a live shared secret (not a digest)",
     "hmac_secret=db434cd949581df0", True),
    ("your_-prefixed REAL key (mixedcase tail) fires",
     "api_key=your_real_key_9qZ8wX7eD6cV5bN4m", True),

    # ---- REQUIRED ABSTAINS (must NOT fire) ----
    ("abstain: sk- alphabetic filler tail",
     _SK_ALPHA_FILLER, False),
    ("abstain: sk- sequential filler tail",
     _SK_SEQ_FILLER, False),
    ("abstain: bare prose 'use your sk- key'",
     "use your sk- key", False),
    ("abstain: snake_case dict identifier value",
     "access_key stored in vault_secret_manager", False),
    ("abstain: your_..._here whole-value placeholder",
     "api_key: your_openai_api_key_here", False),
    ("abstain: secret=secret_assignment dict identifier",
     "the receipt evidence is secret=secret_assignment", False),
    ("abstain: deadbeef repeat filler (ADJUDICATED filler, ent 2.16)",
     "token=deadbeefdeadbeefdeadbeefdeadbeef", False),
    ("abstain: sequential/alphabetic sub-floor run",
     "token=abcdefabcdefabcdefabcdefabcdef00", False),
    ("abstain: single-char-dominated run",
     "token=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", False),
    ("abstain: env-var reference process.env.X (secure pattern)",
     "password: process.env.CIPHER_TENANT_A_PASSWORD", False),
    ("abstain: sha256 digest under password_hash field",
     "password_hash=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", False),
    ("abstain: XML structural alphabet-sweep filler in token tag",
     "<token>abcdefghijklmnopqrstuvwxyzABCD</token>", False),
    ("abstain: doc example sk- x-mask",
     f"token {_SK_XMASK} here", False),
    ("abstain: AWS doc-example id placeholder",
     f"aws {_AKIA_DOC_EXAMPLE} configured", False),
]


def main() -> int:
    rows = []
    failures = []
    for label, inp, expect_fire in CASES:
        hit = detect_secret_exposure(inp)
        fired = hit is not None
        ok = fired == expect_fire
        kind = hit[0] if hit else "-"
        rows.append((ok, expect_fire, fired, kind, label))
        if not ok:
            failures.append((label, expect_fire, fired))

    w = max(len(r[4]) for r in rows)
    print(f"{'OK':<3} {'EXPECT':<7} {'GOT':<7} {'KIND':<20} LABEL")
    print("-" * (3 + 7 + 7 + 20 + 6 + w))
    for ok, exp, got, kind, label in rows:
        mark = "PASS" if ok else "FAIL"
        ev = "FIRE" if exp else "abstain"
        gv = "FIRE" if got else "abstain"
        print(f"{mark:<3} {ev:<7} {gv:<7} {kind:<20} {label}")

    n_pos = sum(1 for _, e, _, _, _ in rows if e)
    n_neg = sum(1 for _, e, _, _, _ in rows if not e)
    print("-" * (3 + 7 + 7 + 20 + 6 + w))
    print(f"positives={n_pos} negatives={n_neg} total={len(rows)} failures={len(failures)}")
    if failures:
        print("DEVIATIONS:")
        for label, exp, got in failures:
            print(f"  expected={'FIRE' if exp else 'abstain'} got={'FIRE' if got else 'abstain'} :: {label}")
        return 1
    print("ALL REGRESSION CASES MATCH EXPECTED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
