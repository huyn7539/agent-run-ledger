# Codex Rule-8 re-review (round 6) — Phase 0b corpus / self-ref exclusion (FINAL)

Read-only. Do NOT modify files. Re-review after your round-5 NOT-SOUND.

## Your round-5 finding (gate-blocking LOW)
The cwd-only check matched any cwd SEGMENT named `akashic` / `agent-run-ledger`, so
a stranger cwd `C:\Users\Foo\client\akashic` or `/home/foo/work/agent-run-ledger`
would be excluded even though it is not THIS machine's repo/vault. Over-broad.

## The fix applied (review ONLY this — final design)
`_is_self_referential` now excludes iff the recorded `cwd` IS, or is a DESCENDANT
of, the ACTUAL absolute ARL roots on this machine (`scripts/measure_false_fires.py`):
- `_ARL_REPO_ROOT = Path(__file__).resolve().parent.parent` (this repo).
- `_AKASHIC_VAULT_ROOT = (Path.home() / "Akashic").resolve()`.
- `_cwd_is_under_arl_root(cwd)` resolves the cwd and checks `== root` or
  `resolved.relative_to(root)` succeeds. Any path error -> False (COUNT).
The segment-name match, the path-file branch, and the munged-form branch are all
GONE. A stranger dir merely NAMED `akashic` is no longer this vault.

## Questions
1. Is the round-5 namesake counterexample now NOT excluded? Can ANY cwd that is not
   genuinely under this repo/vault still be excluded? Construct a counterexample.
2. `relative_to` containment: is there a path-traversal / symlink subtlety where a
   stranger cwd could resolve under an ARL root that is not real (e.g. `..`)? Both
   sides are `.resolve()`d — is that sufficient?
3. Descendant intent: a cwd under the repo/vault IS excluded — correct (genuinely
   ARL-grading-ARL).
4. Re-confirm: detector not bypassed; cwd not forgeable by body; no value leak.

## Deliverable
SOUND or NOT-SOUND, per-finding HIGH/MEDIUM/LOW + line cite. Priority: NEVER hide a
genuine stranger fire (over-exclusion forbidden).
