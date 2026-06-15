# Codex Rule-8 review — P0b.2b xml-bearer-buckets (secret_exposure, security surface)

Task: 2026-06-14 ARL Phase 0b precision/recall correction, TIER 1 item `xml-bearer-buckets`.
Surface: `secret_exposure` detector (Rule 8 — secret-detection security surface).
Reviewer: Codex (codex exec, read-only sandbox), 3 adversarial rounds, 2026-06-14.
Executor: project-CC (this session). Verdict authority: vault-CC / operator (Rule 10) — NOT issued here.

## What was reviewed
The structural-filler gate added to the `xml_secret_element` and `bearer_token`
entropy-gated buckets in `src/agent_run_ledger/adapters/_facts.py`:
`_is_structural_filler` (exact periodic repeat OR pure alphabet sweep of len > 16),
applied unconditionally to bearer and TAG-AWARE to xml
(`_xml_tag_is_machine_token`), plus the full-tag-capture regex change to
`_XML_SECRET_RE`.

## Findings across rounds (each closed before the next)
- ROUND 1 — VERDICT "fix, narrowly". The xml/bearer buckets false-fired on pure
  alphabet-sweep / exact-repeat fillers that the known_key_prefix bucket already
  suppresses. Prescribed the narrow rule (period repeat + >16 alphabet sweep) that
  does NOT silence the mandated boundary positive `0123456789abcdef` (16-char,
  seqcov 0.933, no repeat) — applying `_is_low_information_tail` wholesale WOULD
  silence it (a false negative). Implemented + RED-tested first (Rule 11).
- ROUND 2 — found a residual FALSE NEGATIVE: applying the filler skip to ALL xml
  secret tags would silence a weak human-chosen `<password>` / generic `<secret>`
  (a real, if poor, credential). Made the skip TAG-AWARE (machine-token tags only).
- ROUND 2 (cont.) — found `\b` let `<token-password>` capture only `token` and take
  the machine-token skip (re-opening the false negative for compound tags). Fixed by
  capturing the FULL tag name (`[\w.\-:]*`) and classifying on the EXACT whole name;
  the match stays permissive for recall, only the filler-skip classification is strict.
- ROUND 3 — FINAL VERDICT: **SOUND**. Full-tag capture closes the compound-tag miss;
  no compound tag masquerades as a machine token; real keys in all matched tags fire;
  no ReDoS (60k compound-prefix flood 0.16s, 1 MiB continuation 0.21s, 4 MiB tail
  0.02s); value read by named `secret` group so other patterns are unaffected.

## Residual (disclosed, NOT introduced by this change)
Dotted/colon XML aliases `<api.key>` / `<api:key>` are not matched by `_XML_SECRET_RE`
at all (pre-existing recall limit). This is the safe direction for the filler skip
(the skip only fires on MATCHED machine tags). Out of scope for this item.

## Evidence on disk
- RED-then-GREEN regression tests: `tests/test_secret_precision.py`
  (`test_defect2b_structural_filler_alphabet_sweep_abstains`,
  `..._periodic_repeat_abstains`, `..._boundary_positive_survives_the_filler_gate`,
  `..._filler_gate_is_tag_aware_human_password_still_fires`,
  `..._filler_gate_compound_tag_cannot_masquerade_as_machine_token`).
- Full suite GREEN (775 passed, 3 skipped — merged with concurrent LAST-RECALL-HOLE
  work, which coexists: the filler gate runs BEFORE the sub-floor recovery).
- `arl selftest` exit 0. `detect_secret_exposure` pure (Rule 5, 3-call identical).
- `scripts/measure_false_fires.py --cap 64`: xml/bearer GENUINE bucket fires = 0;
  raw self-ref fires (ARL's own fixtures) still fire (detector not deaf).
