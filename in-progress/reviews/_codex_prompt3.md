This is the FINAL Rule-8 re-review of the secret-exposure detector in
src/agent_run_ledger/adapters/_facts.py (agent-run-ledger). Your previous re-review
returned NOT-SOUND with ONE remaining HIGH blocker:

REMAINING HIGH (recall): _ASSIGN_SECRET_RE allowed only ONE leading + ONE trailing
underscore segment around the context word, so MULTI-segment env-var names missed:
AWS_SECRET_ACCESS_KEY=, MY_STRIPE_SECRET_KEY=, PROD_OPENAI_API_KEY=.

FIX APPLIED: the optional leading/trailing segments are now BOUNDED-REPEATED
``(?:[A-Za-z0-9]{1,32}_){0,8}`` and ``(?:_[A-Za-z0-9]{1,32}){0,8}`` so up to 8
segments on each side match. The repetition is bounded (max 8) to stay ReDoS-safe.

Read _facts.py (the _ASSIGN_SECRET_RE definition and the secret-detector functions).
Adversarially confirm:
1. Do AWS_SECRET_ACCESS_KEY=, MY_STRIPE_SECRET_KEY=, PROD_OPENAI_API_KEY= with a
   high-entropy value now FIRE?
2. Is the bounded {0,8} repetition ReDoS-safe (no catastrophic backtracking on a
   long underscore-segment prefix)?
3. Did the widening introduce a new FALSE-POSITIVE surface (a bare word that merely
   CONTAINS a context word as a fragment, e.g. monkey=, must still abstain)?
4. Re-confirm the prior-resolved findings stayed resolved (ReDoS XML bound, your_
   template narrowing) and the NON-NEGOTIABLE invariants: closed grammar (returns
   only (kind,bucket,line)|None, no value material out), fail-closed on
   None/non-str/empty/huge, purity (no shared mutable state).

Give a FINAL verdict: SOUND or NOT-SOUND. If NOT-SOUND, name the specific blocker.
Do NOT modify any files.
