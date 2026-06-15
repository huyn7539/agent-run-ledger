You are performing a MANDATORY Rule-8 adversarial security review of a SECRET-EXPOSURE
DETECTOR (security-critical surface) in the file src/agent_run_ledger/adapters/_facts.py
of this repo (agent-run-ledger). This is a Phase-0b PRECISION-CORRECTION of an earlier
NOT-SOUND fix. Read the secret-detection code in _facts.py (functions: detect_secret_exposure,
_scan_secret_text, _looks_like_identifier_or_placeholder, _is_whole_value_placeholder,
_is_dictionary_word_identifier, _is_low_information_tail, _known_prefix_is_credential,
_key_prefix_random_tail, and the constants _SECRET_PATTERNS / _SECRET_MIN_ENTROPY /
_PLACEHOLDER_WORDS / _COMMON_IDENTIFIER_WORDS / _DOC_SUFFIXES).

CONTEXT — what Phase 0b changed and why:
- This is an abstain-by-default precision-brand detector. A FALSE POSITIVE on a clean doc
  is the worst bug; a MISSED REAL KEY is the dangerous direction for a SECURITY detector.
- Closed-grammar invariant (NON-NEGOTIABLE): detect_secret_exposure returns ONLY
  (kind, length_bucket, line) or None. The matched value is read TRANSIENTLY for
  length/entropy and must NEVER be returned/stored/hashed/snippeted.
- Phase 0b fixes (correcting Codex's earlier NOT-SOUND verdict):
  (a) entropy gate flipped from "<= 4.0 abstain" to "< 4.0 abstain" so a value at exactly
      4.0 FIRES (api_key=0123456789abcdef). Only the entropy-gated kinds (secret_assignment,
      xml_secret_element, bearer_token) use this gate.
  (b) WHOLE-VALUE placeholder matching replaced SUBSTRING matching, so a real key that merely
      CONTAINS 'example' (sk-A9bC2dE3fG4h-Example-5J6kL7mN8pQ) now FIRES.
  (c) _looks_like_identifier_or_placeholder narrowed to DICTIONARY-WORD snake_case identifiers
      only, so a random lowercase+underscore token (k3m_x9q_z7w_p2r_t8n_v4b) FIRES.
  (d) known_key_prefix tail gate replaced from raw-entropy to LOW-INFORMATION-TAIL shape
      (sequential runs, alphabetic runs, single-char repeats, short-period repeats, ...EXAMPLE
      suffix) so a real low-charset tail is not silenced while sk-123456-filler abstains.

ADVERSARIALLY CHECK and report findings by severity (HIGH/MEDIUM/LOW), with a final verdict
SOUND or NOT-SOUND:
1. Closed-grammar: can any value material leak into the returned tuple or escape the function?
2. Fail-closed (Rule 6): can malformed/hostile input (None, non-str, huge, deeply-nested JSON,
   ReDoS-shaped) crash or mis-classify? Are the regexes catastrophic-backtracking-safe?
3. RECALL HOLES (the dangerous direction): are there REAL key shapes the new guards still
   silence? e.g. a real key whose tail is accidentally sequential/alphabetic; a real snake_case
   token whose every part happens to be a dictionary word; a real value ending in EXAMPLE.
   Quantify the over-suppression risk.
4. FALSE-POSITIVE regressions: does the entropy flip or the narrowed identifier guard re-open
   any clean-doc false fire? Is the 0.60 sequential-coverage threshold defensible?
5. Idempotency/purity (Rule 5): is the function pure (no shared mutable state)?
6. Is the dictionary-word / placeholder-word approach principled or a brittle allowlist that
   will rot? Name the most likely real-world miss.

Output a concise review. Be adversarial. Do NOT modify any files.
