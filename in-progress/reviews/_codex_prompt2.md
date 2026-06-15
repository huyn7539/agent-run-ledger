This is a Rule-8 RE-REVIEW of the secret-exposure detector in
src/agent_run_ledger/adapters/_facts.py (agent-run-ledger). Your prior review
returned NOT-SOUND with these findings — confirm each is now resolved or still open:

PRIOR HIGH-1 (Rule 6 / ReDoS): _XML_SECRET_RE unbounded [^>]*> was quadratic on
repeated unterminated "<apikey " tokens. FIX APPLIED: the attribute span is now
bounded ``[^>]{0,256}>``, AND _scan_secret_text caps the scanned text to the first
_MAX_SECRET_SCAN_BYTES (1 MiB). Re-check: is the matcher now linear-bounded on
hostile input? Are there OTHER unbounded regex spans (_ASSIGN_SECRET_RE,
_KEY_PREFIX_RE, _BEARER_RE) that still blow up?

PRIOR HIGH-2 (recall): _ASSIGN_SECRET_RE required the context word at a \b boundary,
missing provider-prefixed env vars (STRIPE_SECRET_KEY=, MY_API_KEY=, OPENAI_API_KEY=).
FIX APPLIED: an OPTIONAL leading "<alnum>{1,32}_" prefix and trailing "_<alnum>{1,32}"
suffix now wrap the context word. Re-check: do these env-var shapes now fire? Did the
widening introduce a new FALSE-POSITIVE surface (e.g. matching an arbitrary word
ending in 'key'/'token')?

PRIOR MEDIUM (over-suppression): _ENV_TEMPLATE_RE = "your[_\-.].*" suppressed any value
starting "your_". FIX APPLIED: narrowed to "[Yy][Oo][Uu][Rr](?:[_\-.][a-z]+)+" (lowercase
WORDS only, no IGNORECASE on the words), so a real key "your_real_key_9qZ8wX..." now fires
while the lowercase template "your_openai_api_key_here" still abstains. Re-check soundness.

ALSO re-confirm the NON-NEGOTIABLE invariants:
- Closed grammar: detect_secret_exposure returns ONLY (kind, length_bucket, line) or None;
  no value material returned/stored.
- Fail-closed (Rule 6) on None/non-str/empty/huge/nested input.
- Purity (Rule 5): no shared mutable state.

Read _facts.py. Be adversarial. Give a final verdict SOUND or NOT-SOUND. If still
NOT-SOUND, name the specific remaining blocker. Do NOT modify any files.
