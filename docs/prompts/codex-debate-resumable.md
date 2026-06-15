# Resumable CC↔Codex Verification Prompt — no redone work, Codex gets checked, green is machine-defined

> Why this exists: twice, two Fable sessions burned ~190k + ~25k tokens and got
> stuck at the SAME spot on Task 62 Phase 2b. Root causes (all structural, not the
> model alone):
>   1. **Codex graded a STALE SHA and called it green.** Codex reported "green, HEAD
>      be9285e, 636 passed." Real HEAD was b4ac878 — five fix commits later — and the
>      real suite was 645 passed. The two engines graded different trees; neither
>      noticed; the loop can never converge when each side is green on its own world.
>   2. **No checkpoint, so a fresh session re-derived already-merged fixes** from zero.
>   3. **No machine-checkable terminal condition**, so the adversarial round spun
>      ("verdict when it lands") with no defined stop.
> This prompt fixes all three. Use it for any CC↔Codex verify/debate loop, not just
> Task 62.

---

**MODEL LOCK — READ FIRST.** Run the whole task on Opus 4.8 (`claude-opus-4-8[1m]`).
Do NOT switch or downgrade to Fable/Sonnet/Haiku for any sub-step, and spawn every
subagent on the same model. If prompted to switch, decline and continue. Confirm the
lock in one line, then proceed.

---

## STEP 0 — Freeze the world (do this BEFORE any research or fixing)

Run these and record the output verbatim; everything downstream is pinned to it:

```
git rev-parse HEAD
git status --short
uv run pytest -q 2>&1 | tail -2
uv run ruff check . 2>&1 | tail -1
```

Call the resulting commit **`FROZEN_SHA`** and the counts **`FROZEN_TESTS`** /
**`FROZEN_RUFF`**. State them back to me in one line:
`FROZEN_SHA=<sha> | tests=<n passed/m skipped> | ruff=<clean|n issues>`.

If the working tree is dirty, STOP and ask — do not grade an uncommitted tree.

## STEP 1 — Read the checkpoint; do NOT redo finished work

Read `docs/prompts/.verify-checkpoint.md` (create it from the template at the bottom
if absent). It lists, per slice: the SHA it went green at, the test/ruff counts, and
the Codex verdict SHA. **Any slice whose checkpoint SHA is an ancestor of
`FROZEN_SHA` AND whose recorded counts match `FROZEN_TESTS`/`FROZEN_RUFF` is DONE —
do not re-investigate, re-fix, or re-grade it.** Verify ancestry mechanically:

```
git merge-base --is-ancestor <checkpoint_sha> FROZEN_SHA && echo "DONE — skip" || echo "STALE — re-verify"
```

List which slices you are skipping and why, before touching anything. Redoing a
green slice is the failure this prompt exists to prevent — if in doubt, skip and say
so rather than burn tokens re-deriving merged commits.

## STEP 2 — Define green as a checkable predicate (no open-ended loops)

The loop is GREEN only when ALL of these are literally true — quote each back with
evidence, no prose hand-waving:

- [ ] CC ran the suite at `FROZEN_SHA` → `FROZEN_TESTS`, `FROZEN_RUFF` clean.
- [ ] **Codex graded `FROZEN_SHA` — the exact same SHA CC froze** — and Codex's
      reported test count MATCHES `FROZEN_TESTS`. If Codex reports a different SHA or
      a different count, it is NOT green; it graded a stale tree — send it
      `FROZEN_SHA` and the counts and make it re-grade. This is the exact bug that
      stuck both prior runs: **never accept a Codex "green" on a SHA ≠ FROZEN_SHA.**
- [ ] Every open finding for the slice is either fixed-and-committed (cite the fix
      SHA) or has an explicit, justified abstain — no finding left "in flight."
- [ ] CC and Codex agree on the surviving verdict, OR the disagreement is written
      into an "open forks" list with both positions. Deadlock is a valid terminal
      state — report it, do not spin.

When the box list is all checked (or a fork is genuinely deadlocked), the loop is
DONE. STOP. Do not start a new adversarial round "to be safe."

## STEP 3 — The actual work (only on slices STEP 1 marked STALE)

For each stale/unfinished slice:
1. **CC investigates and fixes independently.** Commit each fix atomically with a
   message naming the finding it closes. After fixing, re-run the STEP 0 commands;
   the new HEAD becomes the slice's candidate SHA.
2. **Hand Codex the candidate SHA explicitly.** When dispatching codex-rescue / the
   Codex review, the FIRST line of the brief must be:
   `Grade against HEAD <candidate_sha>. Confirm git rev-parse HEAD equals this before
   reviewing. Report the test count you observed.` — so Codex cannot silently grade
   an older tree.
3. **Reconcile.** If Codex's SHA/counts don't match, re-sync and re-dispatch — do not
   average two different worlds. If Codex finds new issues, fix → re-freeze →
   re-dispatch until STEP 2 is green for that slice.
4. **Write the checkpoint** (STEP 4) the moment a slice goes green, before moving on —
   so even if this session dies, the next one skips it.

## STEP 4 — Checkpoint ledger (the anti-redo memory)

After each slice goes green, append/update its row in
`docs/prompts/.verify-checkpoint.md`:

```
## <slice name, e.g. Task 62 Phase 2b>
- green_at_sha: <FROZEN_SHA after the slice's last fix>
- tests: <n passed / m skipped>
- ruff: <clean | issues>
- codex_verdict_sha: <the SHA Codex actually graded — MUST equal green_at_sha>
- codex_verdict: <green | green-with-forks | red>
- date: <YYYY-MM-DD>
- notes: <one line: what was fixed / any open fork>
```

This file is the contract that makes the loop resumable: a future session reads it in
STEP 1 and skips everything already proven. Commit it with the slice.

## STEP 5 — Report back (only at the STEP 2 terminal state)

Report to me ONCE, when STEP 2 is green or deadlocked:
- `FROZEN_SHA` + final test/ruff counts (CC's and Codex's, shown to match).
- Slices skipped (already green) vs slices worked this session.
- Surviving verdict per slice; fix SHAs.
- Open forks (CC vs Codex), if any — both positions.
- Token-budget note: roughly how much was spent, and confirmation that no
  already-green slice was re-derived.

Constraints: surface assumptions before acting; push back if the framing is wrong;
no sycophancy; **a Codex green on the wrong SHA is not a green.** Stay on Opus 4.8.

---

### Template — paste into `docs/prompts/.verify-checkpoint.md` if it doesn't exist

```
# Verify checkpoint ledger
# One section per slice. A session SKIPS a slice when green_at_sha is an ancestor of
# current HEAD AND recorded counts match. codex_verdict_sha MUST equal green_at_sha.

## Task 62 Phase 2b
- green_at_sha: b4ac878052d16168dd04071171c1fd37c5a0e696
- tests: 645 passed / 1 skipped
- ruff: clean
- codex_verdict_sha: <PENDING — last Codex run graded be9285e (STALE, 636 tests); must re-grade b4ac878>
- codex_verdict: red-stale
- date: 2026-06-12
- notes: Five fix commits (be9285e..b4ac878) discharged 2b-R1 findings; Codex never graded the final SHA — that is why both prior sessions stuck. Re-grade against b4ac878 first.
```
