# 06 — GH #9 (worktree-aware handoffs): in/out decision memo

**DECIDED: OUT of 1.0 (CEO, 2026-07-12)** — ship as a documented known limitation
per this memo's recommendation; the six-point limitation text below becomes 0.6.0
build content; GH #9 stays open, milestone post-1.0.
*(Original framing: decision owner CEO; recommendation OUT. One page; evidence from
the 2026-07-11 GH-9 digest.)*

## What it is

No explicit handoff↔worktree association model. The stop-gate is keyed
deterministically (git toplevel); handoff **memory** is keyed by agent-judgment slug.
The two can disagree; from a non-main worktree, the harness *reads* memory keyed to
the main worktree while span-start *writes* keyed to slugified-cwd → a handoff can
land where no receiver ever looks. Confirmed live once (an `secondary-project`
worktree received the wrong repo's handoff). The 2026-06 pilot concluded: span dev
moved back to the main worktree, where the bug cannot occur (cwd-slug ==
projected-slug == canonical store).

## Why OUT (recommendation)

1. **It is structural** — fixing it changes handoff placement/discovery behavior, so
   folding it into 0.6.0 grows the exact release the freeze discipline wants minimal,
   and doing it later resets the bake clock (+2–4 weeks flat).
2. **The safe path is total and free:** single-worktree operation has zero exposure;
   the pilot's explicit mitigation (pin writes to the canonical main-slug dir) covers
   the rare deliberate worktree case.
3. **The fix wants design data we don't have** — a real association model (per-worktree
   identity? canonical-pointer file?) deserves its own cycle, not a rider.

## What IN would cost

The issue's own 6-item acceptance list: association model decided + documented;
write-path pinned (resolve to where existing handoffs/MEMORY.md live, not
slugify-of-cwd); gate-vs-memory keying reconciled; multi-worktree filename
disambiguation; workflow docs; pilot outcome recorded. Realistic: a cycle-scale build
+ its own validation tail inside the frozen window. That is precisely the mid-bake
structural reset the road-to-1.0 plan names as its single biggest schedule risk.

## If OUT: the known-limitation text must say (digest-enumerated, all six points)

1. Cross-worktree handoff read/write keying is inconsistent — do not run span-start
   from a non-main worktree without the explicit-write workaround.
2. Single/main-worktree operation is unaffected (the common case is safe, not merely
   less risky).
3. Workaround if unavoidable: write the body explicitly to the canonical main-slug
   memory dir; receivers check the worktree slug dir first if a handoff goes missing.
4. The defect surface is asymmetric: cross-worktree *read* works (projection targets
   main); *write* is what fragments.
5. Post-merge, `git -C <main-repo> pull` — the skill-install symlink targets that
   tree; worktree merges don't auto-update it.
6. F1 (keying split) remains the open root cause — this documents a mitigated
   symptom, not a closed issue. GH #9 stays open, milestone post-1.0.

**Also (housekeeping, either way):** the pilot's outcome still isn't recorded on the
issue itself (its own unchecked box) — transcribe the memory-doc conclusion into a
GH #9 comment during the 0.6.0 batch. Cheap, closes a dangling audit trail.
