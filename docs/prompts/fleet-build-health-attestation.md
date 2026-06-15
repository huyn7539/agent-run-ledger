# Fleet Build Prompt — Health-Attestation Receipt (Gap D3/D1), ship tonight

> Operating model: Fable 5 ORCHESTRATES (plans, specs, reviews, merges — does not
> implement project code). Codex IMPLEMENTS from Fable's exact spec. Opus/Sonnet are
> spawned ONLY to review and to co-implement the rare slice Codex genuinely can't do.
> Two gates before merge: Fable review + Codex adversarial. Operator keeps merge/ship.
> This is the ratified model in
> `~/Akashic/02-decisions/business/2026-06-12-ramp-up-and-orchestration-directive.md`.
> Build-focused: the research is DONE (gaps are in the matrix); do not open discovery.

---

## MODEL LOCK — READ FIRST, NON-NEGOTIABLE

This session is the **orchestrator**. It plans and reviews on its current model and
MUST NOT silently switch models mid-run. Rules:

- The orchestrator stays on its current model for the whole run. If the harness ever
  offers/forces a model change, DECLINE and continue. (This is the Fable-5 model-
  switch bug that stuck two prior sessions — guard against it explicitly.)
- Every spawned agent gets an **explicit model** in its dispatch, never "inherit":
  - **Codex** (via `codex:codex-rescue`) = ALL implementation. You have ample Codex
    usage; Claude usage is scarce — Codex is the default coder.
  - **Sonnet** (`claude-sonnet-4-6`) = the cheaper review lenses and any light glue
    code, to conserve Opus.
  - **Opus** (`claude-opus-4-8`) = ONE review lens (the correctness/adversarial one)
    and ONLY the implementation slices Codex demonstrably cannot do well (subtle
    determinism, proof-ladder semantics). Default to NOT using Opus for code.
- State the model in every spawn's first line, e.g. "MODEL: claude-sonnet-4-6".
- Confirm the lock in one line before starting, then proceed without re-asking.

## STEP 0 — Freeze the world (before anything)

```
git rev-parse HEAD
git status --short
uv run pytest -q 2>&1 | tail -2
uv run ruff check . 2>&1 | tail -1
```

Record `FROZEN_SHA` + counts. State back: `FROZEN_SHA=<sha> | tests=<n/m> | ruff=<>`.
If the tree is dirty, STOP and ask. Read `docs/prompts/.verify-checkpoint.md` and SKIP
any slice already green at an ancestor of HEAD (Task 62 Phase 2b is green at b4ac878 —
do NOT re-investigate it; if it's still pending a Codex re-grade, that is a 1-shot
"grade against b4ac878" dispatch, not a re-build).

## STEP 1 — The deliverable (ONE slice, scoped, ships tonight)

**Build: a health-attestation receipt** — Gap D3 (+ D1) from
`~/Akashic/06-learning/agent-run-ledger/2026-06-12-competitor-gap-matrix.md` §5
Quadrant D. This is ARL's lane, it rides the token-cost wave the right way (the trust
exit, NOT headroom's compression exit), and headroom's own users demand it verbatim.

**The pain it answers** (quote these in the spec — they're the acceptance reality):
- #881/#810/#425 — a token-tool "reports healthy while dead," "silently no-ops, stats
  zeroed," "pure overhead and nothing tells the user why."
- #84 — "show me 'instead of sending X we sent Y'" (the receipt demand).
- #645 — claims vs reality diverged ~10x (4.8% actual vs 95% claimed); an outsider
  built an ad-hoc audit because nobody ships verification.

**What it IS:** ARL reads a local session archive and emits a deterministic, graded
receipt attesting whether an external agent-middleware (headroom is the worked
example) actually did what it claims — externally, because the product's own health
check lies. Mechanical grade + quoted evidence, in ARL's existing receipt/verdict
format. Honest-abstain when the evidence isn't there (proof ladder stands).

**Constellation constraint (`ramp-up-directive §5` — binding):** ARL CORE stays the
small neutral instrument. If this needs an adapter that knows headroom's log shape,
that adapter is an **adjacent package / example**, NOT new ARL-core surface, and NO
`--headroom` flag lands in agent-run-ledger. The core change is at most a generic
attestation receipt class; the headroom-specific reader lives outside core. The
kill-gate instrument pin (§4) is untouched: the detector premise and 2026-06-30 gate
do not move.

**Scope discipline (ship-tonight gate):** ONE attestation class, ONE worked example
(headroom v0.25.0 silent-noop / claim-vs-reality), deterministic grade, honest-abstain
path, tests, a 60-second demo on a real or synthetic headroom failure. NOT: a general
multi-vendor framework, not a dashboard, not D1's full export pipeline. If a piece
won't land clean tonight, cut it and log the cut — partial-but-shippable beats
broad-but-broken.

## STEP 2 — Orchestration loop (Fable plans → Codex builds → 3-lens review)

1. **Fable writes the exact spec.** Acceptance criteria, the receipt schema (reuse
   ARL's existing format — read it first, don't invent), the abstain rule, the test
   list, and the file boundaries (core vs adjacent). Codex codes only what this spec
   says — an under-specified spec is what makes Codex wander, so make it exact.
2. **Codex implements** (`codex:codex-rescue`, MODEL: codex). Dispatch brief's FIRST
   line: `Grade/work against HEAD <candidate_sha>; confirm git rev-parse HEAD equals
   it before starting; report the test count you observe.` TDD per Rule 11; atomic
   commits naming what each closes; results file on disk per Rule 9.
3. **Three-lens review** (run the lenses in parallel; assign models explicitly):
   - Lens A — **correctness + adversarial** (MODEL: claude-opus-4-8): does the grade
     actually hold? Try to make it attest "healthy" on a dead tool, or "lied" on an
     honest one. This lens is the product's whole value — spend Opus here.
   - Lens B — **scope/constellation** (MODEL: claude-sonnet-4-6): did anything leak
     into ARL core that should be in the adjacent package? Any `--headroom` flag? Gate
     instrument touched? Reject if so.
   - Lens C — **Codex adversarial** (`codex:codex-rescue`, MODEL: codex): Rule 8 file
     on Rule 8 surfaces; review file on disk before verdict; grade against the EXACT
     candidate SHA and report the count.
4. **Reconcile.** Any review RED → Fable specs the fix → Codex implements → re-freeze →
   re-review the changed surface only. A Codex/Fable SHA-or-count mismatch is an
   automatic RED (the bug that stuck both prior runs): re-sync and re-dispatch, never
   average two trees.

## STEP 3 — Green = a checkable predicate (no open-ended spinning)

GREEN only when ALL are literally true — quote each with evidence:
- [ ] Suite passes at the final SHA; ruff clean; new tests cover the attestation class
      AND the abstain path AND at least one adversarial "honest tool" non-fire case.
- [ ] All three lenses pass, each graded against the **same final SHA** (Codex's
      reported SHA + count MATCH Fable's — else it's stale, re-grade).
- [ ] Constellation check passes: no new core flag, gate instrument untouched, the
      headroom-specific reader is in the adjacent package.
- [ ] The 60-second demo runs and produces a receipt on a (real or synthetic)
      headroom failure — the shippable artifact.
- [ ] Every spawned agent ran on its assigned model (no silent switch).

When all checked → STOP. Do not start another round "to be safe." If a lens is
genuinely deadlocked, that's a terminal state — report the fork, don't spin.

## STEP 4 — Checkpoint + handoff (so nothing is redone if the session dies)

The MOMENT the slice is green, before anything else:
- Append a `## Health-attestation receipt` row to `docs/prompts/.verify-checkpoint.md`
  (green_at_sha, tests, ruff, codex_verdict_sha == green_at_sha, verdict, date, notes).
  Commit it with the slice.
- Write a one-screen handoff to
  `~/Akashic/01-handoffs/agent-run-ledger/2026-06-12-fleet-health-attestation.md`:
  what shipped, the demo command, what was cut and why, Codex-vs-Claude token split,
  and the next queued slice (D6 secret-scan, or D1 full export) so a fresh session
  resumes without re-deriving anything.

## STEP 5 — Report to operator (once, at the green/deadlock terminal state)

- `FROZEN_SHA` → final SHA; final test/ruff counts (shown matching across Fable+Codex).
- What shipped; the demo command; what was cut.
- Three-lens verdicts; fix SHAs.
- Token split: ~how much Codex vs Claude (confirm Claude was conserved per the model
  policy), and confirmation no already-green slice was rebuilt.
- Any open fork, both positions.
- Merge/ship is the operator's call (Rule 10) — present, don't merge.

Constraints: surface assumptions before acting; push back if the slice is mis-scoped
(better partial-and-real than broad-and-fake); no sycophancy; cite or don't claim; a
review green on the wrong SHA is not a green; keep ARL core small and neutral; do not
touch the kill gate.
