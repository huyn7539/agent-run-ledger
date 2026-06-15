# Workflow budget guard — stop fan-out fleets from burning 30% in one launch

> Why this exists: on 2026-06-12 a fan-out workflow (`arl-space-gap-census`,
> wf_2ab8779d-067) and siblings were launched ~6 times. Each launch fires 11+ heavy
> subagents (7 census + 4 intel) in two unconditional `parallel()` barriers, every one
> reading 300–540 KB JSONL archives. None of the ~20 workflow scripts on disk has ANY
> budget check. Six launches ≈ 30% of usage gone, with no ceiling that could stop it.
>
> This is the same class as the 215k-token stick: an un-capped multi-agent fan-out with
> no token ceiling that bites. The fix is a budget guard pasted at the TOP of every
> workflow script, plus a scaling rule on every fan-out.

## The contract every workflow gets

Paste this immediately after `export const meta = {...}` in EVERY workflow script.
It has TWO layers, and the first is the one that matters:

```js
// ---- budget guard (paste at top of every workflow) --------------------------
// LAYER 1 — UNCONDITIONAL self-cap. Works WITHOUT any operator +Nk target, because
// budget.spent() is always a real number regardless of budget.total. This is the
// layer that protects untagged launches — the exact case that burned 30% on 2026-06-12.
const LOCAL_CAP = 250_000   // hard ceiling THIS workflow may spend, no matter what. Tune per workflow.
function assertBudget() {
  if (budget.spent() >= LOCAL_CAP) {
    log(`LOCAL BUDGET STOP: spent ${Math.round(budget.spent()/1000)}k >= cap ${Math.round(LOCAL_CAP/1000)}k`)
    throw new Error('local budget cap reached')   // halts the workflow; partial results already returned are kept
  }
}
// LAYER 2 — optional finer scaling when the operator DID set a +Nk target.
const HEAVY = 60_000      // p50 output tokens for one heavy archive-reading agent (UNDERESTIMATE = over-spawn; keep conservative)
const FLOOR = 80_000      // never START a new fan-out with less than this left
function canSpawn(n = 1) {
  if (budget.spent() >= LOCAL_CAP) return false           // layer-1 cap always applies
  if (!budget.total) return true                          // no target: layer-1 is the only ceiling
  return budget.remaining() > FLOOR + n * HEAVY
}
function maxAgents(cap) {                    // shrink a fan-out to fit the remaining budget
  const localRoom = Math.floor((LOCAL_CAP - budget.spent()) / HEAVY)   // layer-1, always active
  if (!budget.total) return Math.max(0, Math.min(cap, localRoom))
  const affordable = Math.floor((budget.remaining() - FLOOR) / HEAVY)
  return Math.max(0, Math.min(cap, affordable, localRoom))
}
// -----------------------------------------------------------------------------
```

**Call `assertBudget()` at the top of every phase and before every fan-out** — that is
the line that stops a runaway even when you launched with no target. `LOCAL_CAP` is the
number to actually think about per workflow (250k is a reasonable default for a census
fleet; set it lower for light ones). Note `HEAVY` is a **p50 estimate** — if real cost
runs higher, `maxAgents` may admit a few too many and the hard ceiling can THROW
mid-fan-out, abandoning that batch's partial work. That's an accepted, documented risk;
`LOCAL_CAP` is what bounds the damage. Keep `HEAVY` conservative (err high).

## How to use it on a fan-out

Before EVERY `parallel()` / `pipeline()` fan-out, gate and scale:

```js
// BEFORE (the runaway shape — fires all 11 no matter what):
const census = await parallel([...ccSlices, ...codexSlices].map(s => () => agent(...)))

// AFTER (capped + scaled):
const slices = [...ccSlices, ...codexSlices]
const n = maxAgents(slices.length)
if (n === 0) {
  log(`BUDGET STOP: ${Math.round(budget.remaining()/1000)}k left < floor — skipping census fan-out`)
  return { aborted: 'budget', remaining: budget.remaining() }
}
if (n < slices.length) log(`BUDGET: running ${n}/${slices.length} slices to stay under cap (dropped ${slices.length-n} — NOT silent)`)
const census = (await parallel(slices.slice(0, n).map(s => () => agent(...)))).filter(Boolean)
```

Key properties:
- **Fails closed, loudly.** When budget is low it STOPS and `log()`s what it dropped —
  never a silent truncation that reads as "covered everything."
- **No target set = no cap.** If the operator launched without a `+Nk` target,
  `budget.total` is null and the guard is a no-op — it never blocks normal use.
- **Loops get a while-guard, not just a pre-check.** Any `while`/round loop becomes
  `while (canSpawn() && round < MAX_ROUNDS)` so a "loop to all-green" can't run forever.
- **HEAVY/FLOOR are tunable.** 60k/80k are conservative defaults for archive-reading
  fleets; lower them for light agents.

## The launch-side habit (defense in depth, not the only defense)

With Layer 1 in place you are protected even on an untargeted launch — `LOCAL_CAP`
bounds every run. You do NOT have to remember a target every time (Codex flagged this:
requiring the operator to remember is the design that already failed once).

Still worth doing when you want a tighter, turn-wide cap: **launch with an explicit
`+Nk` token target** in the turn that calls Workflow. That activates Layer 2's finer
per-fan-out scaling and a shared ceiling across the whole turn (main loop + all
workflows). Belt (LOCAL_CAP) and suspenders (+Nk target). Yesterday's "6 runs" had
neither — six launches, no cap of any kind.

## Do NOT auto-resume stopped workflows

The 2026-06-12 entity-framing debate (wf_f2a98157) was left "stopped, resumable." A
resume is a fresh fan-out — never wire it into session-start. Resume only on an explicit
operator action, and only after setting a token target.
