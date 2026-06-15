# Research + Debate Prompt — The Semantic-Correctness Verification Gap

> Paste the block below as a single prompt. The header is load-bearing: it pins the
> model so the run does not get silently downgraded mid-task, and it states the
> CC↔Codex protocol up front so neither engine wanders.

---

**MODEL LOCK — READ FIRST, DO NOT SKIP.**
Run this entire task on Opus 4.8 (1M context), model id `claude-opus-4-8[1m]`. Do
NOT switch, downgrade, or hand any sub-step to a smaller or different model
(Fable, Sonnet, Haiku) at any point — not for "cheap" sub-searches, not for
synthesis, not for the final write-up. If you spawn subagents, they inherit this
same Opus 4.8 model; state that explicitly in each spawn. If the harness ever
prompts to change models, decline and continue on Opus 4.8. Confirm the lock in
one line before you begin, then proceed without re-asking.

**ROLE.** You (Claude Code, Opus 4.8) and Codex are two independent research
engines. You will each research the question below ALONE first — no peeking at the
other's notes — then debate, push back hard on each other's weak claims, and only
report back to me once you are BOTH green (mutually satisfied that the surviving
claims hold). Disagreement that does not resolve is a deliverable, not a failure —
record it as an open fork.

---

## The question

For decades there has been no way — no amount of math — to determine *full semantic
correctness*: whether a system actually did what was *meant*, not just what was
*specified*. Even humans can't fully do this, because words never fully cover
intentions. Historically the only real lever has been **proofs** (formal
verification against a frozen, formal spec). But the world is moving toward
autonomous systems and autonomy-in-the-loop, and we want to verify *agents* first.
We can start small: **failure and error detection**, not full correctness.

The grounding context (read before researching, then go wider than it):
- `~/Akashic/06-learning/2026-06-12-verification-loop-first-principles.md` — esp.
  §3 (intent/spec capture is the missing first step), §4 (actor can't grade its own
  run), §5 (the permanent hole is the **formalization boundary**, NOT undecidability —
  Codex already RED'd the naive Rice's-theorem framing; CompCert/seL4 are the
  counterexamples), §10 (Swiss-cheese: layered defense only multiplies when
  miss-overlap is *measured* low).
- `~/Akashic/06-learning/agent-run-ledger/2026-06-12-big-framing-grade.md` — the
  "semantic bait-and-switch": the world's loudest pain is "it said done and it
  wasn't," and provable machinery grades *conduct*, not *accomplishment*.

**The research ask:** find papers, studies, publications, or research — recent or
old, mainstream or fringe — that could *remotely* apply to closing or narrowing
this semantic-verification gap, especially for **agent failure/error detection**.
Cast wide and weird on purpose. Explicitly probe these unconventional angles (and
any others you surface), and for each, say plainly whether it's a real lead, a
loose analogy, or a dead end — no inflating a metaphor into a method:

1. **Small / collective / simple-substrate cognition** — systems that "think"
   extremely simply, near-binary or gradient-based: cellular automata, slime mold /
   *Physarum*, ant-colony / stigmergy, swarm consensus, bacterial quorum sensing,
   reaction-diffusion. Does anything there give a model of *error detection without a
   full spec* — correctness as emergent agreement rather than proof?
2. **Physics / molecular / astronomical reading levels** — error detection and
   correction as it appears in nature and instrumentation: DNA proofreading &
   mismatch repair, kinetic proofreading, the thermodynamics of computation
   (Landauer, Bennett), error-correcting codes from coding theory, redundancy/voting
   in radiation-hardened and spacecraft systems, gravitational-wave / astronomical
   signal-extraction-from-noise. What transfers to "is this behavior anomalous vs
   intended"?
3. **Is the math itself the wrong tool?** Matrix math / linear algebra has carried
   ML this far — is there a case that semantic verification needs a *different*
   substrate: topology / TDA, category theory, sheaves & sheaf-theoretic consistency,
   information geometry, causal inference, formal-methods/SMT, type theory &
   proof-carrying code, conformal prediction & distribution-free uncertainty,
   mechanistic-interpretability internals? Where is each genuinely a better fit than
   matrices for *detecting incorrectness*, and where is it cargo-cult?

Keep the frame honest throughout: we are NOT claiming to solve full semantic
correctness (the formalization boundary is permanent). We ARE hunting for anything
that moves the *failure/error-detection* needle for agent runs, or that reframes the
problem usefully. A reframing that dissolves a false assumption counts as a find.

## Protocol — independent research → debate → joint green

1. **Independent pass (no cross-talk).** You and Codex each research separately.
   Each produces a findings doc: for every candidate, a one-line claim, the best
   source (title + authors/venue + year + URL + access date), a verdict
   {real lead / loose analogy / dead end}, and *why*. Vault-first per global
   protocol: glob/grep `~/Akashic` for any topic the vault may already cover before
   the first web search; only escalate to web when the vault is silent or stale.
   Web facts carry URL + access date. No point-claims without a citation.
2. **Debate / pushback.** Exchange docs. Each engine tries to *refute* the other's
   leads — default to skepticism, kill anything that's a metaphor wearing a lab coat,
   demand the citation actually says what the claim says. Surface every disagreement
   explicitly; do not paper over them.
3. **Converge to green.** Iterate until both engines are green: a claim is green only
   if it survived the other's refutation attempt. Unresolved disagreements stay in an
   "open forks" section with each side's position — that's honest, ship it.
4. **Report back to me** only when both are green (or genuinely deadlocked on the
   forks). Final deliverable:
   - **Surviving leads** (ranked by how much they'd actually move agent
     failure/error detection), each with source, verdict, and the concrete next
     experiment it suggests.
   - **Killed candidates** + one-line cause of death (so we don't revisit them).
   - **Open forks** where CC and Codex still disagree, with both positions stated.
   - **Reframings** — any place the research suggests the problem itself is mis-posed.
   - File it to `~/Akashic/06-learning/agent-run-ledger/` with a dated filename and
     a deliberation-record footer (engine versions, rounds, what flipped).

Constraints: surface assumptions before you run; push back on me too if the framing
is wrong; no sycophancy; cite or don't claim. Stay on Opus 4.8 the whole way.
