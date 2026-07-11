# 02 — CONTINGENT: §5.2 de-stale structural redesign (deterministic index lint)

**Build trigger (armed, corrected in cycle-4 decision 7):** the stale-index class
recurs AFTER N5 (in v0.5.3) — a did-the-fix-hold recurrence check, NOT a run-count
floor (the ~60-run gate was rejected as trigger-substitution,
cycle4-review.md:233-235). If N5 holds through the v0.5.3 window, this spec shelves
un-built. It exists now because Fable-grade design is cheap insurance while Fable is
available (plan §4).

## Constraints any build must honor (from the 2026-07-11 de-stale digest §4)

1. **No new model passes** — fold into the existing step-2 pass or be a deterministic
   tool (Judge 2's required form, cycle4-review.md:124-132; the killed PR #32 draft
   would have cost +13–32% wall-clock).
2. **Cost ledger mandatory** per the ratchet directive (:139-143).
3. **Bounded scope** — no unconditional world-walks (N1/N7 scoping precedent).
4. **Pointer-not-copy stays the architecture** (SKILL.md:412-414) — enforcement, not
   more detection-on-top-of-copies.
5. **24,000-byte MEMORY.md gate stays hard** (SKILL.md:423-433).
6. **Mandatory cross-model adversarial review** of the built mechanism
   (cycle4-review.md:294-305 — 3 of 5 cycle-4 branches had self-referential defects).

## Design: `tools/span-lint-index.py` — a deterministic lint that FEEDS step 2

The failure class is: MEMORY.md index lines carrying **mutable state claims** (counts,
versions, dates, status words) that drift from the canonical body they point to.
Grep-based detection keeps missing it because stale *state claims* match no known-stale
token (the near-miss that motivated SKILL.md:410-412). Model-attention re-reads catch
it but cost model-minutes. The middle path is deterministic:

**L1 — index/body consistency lint (shell-seconds, zero model time):**
For each MEMORY.md index line, resolve its `[title](file.md)` target and compare the
line's mutable tokens against the target's YAML `description:` frontmatter:
- extract from both: version strings (`v\d+\.\d+\.\d+`), ISO dates, status words from
  a fixed vocabulary (`pending|received|SUPERSEDED|HISTORICAL|LIVE|SHIPPED|DONE|OPEN|
  CLOSED|CANONICAL|ACTIVE`), and bare counts adjacent to a claim-noun.
- any token of these classes present in the index line but **absent from or
  contradicted by** the target's description → one flagged row:
  `LINT: <index-line №> <token> vs <target-file> description`.
- output is a WORKLIST, not an auto-fix: step 2's existing model pass re-reads exactly
  the flagged pairs. False positives cost one targeted re-read; false negatives are no
  worse than today.

**L2 — copy-suspect heuristic (same run):** an index line containing ≥3 mutable
tokens is flagged `copy-suspect` regardless of match — the pointer-not-copy rule says
index lines should carry pointers and hooks, not state; ≥3 mutable tokens is prose
masquerading as a pointer. (N5's frontmatter-reconciliation sub-step is the manual
version of L1; the lint mechanizes the comparison and leaves judgment to the pass.)

**Wiring:** span-start step 2 runs the lint first and treats its worklist as the
re-read list (replacing nothing — the existing sub-steps stay; the lint prioritizes).
Exit code 0 = no flags; flags are informational to the pass, fatal to nothing.

**Cost ledger:** shell-seconds per run (single file parse + N stat/frontmatter reads);
risk removed: the dominant staleness sub-class (46/139 catches are stale-family; the
index/pointer layer produced 7/7-stale-rows in one run, cycle4-review.md:228-230).
Payer: none at runtime (deterministic); build cost: cheap tier, small tool + tests.

**Acceptance criteria for the build:** suite tests covering (a) a drifted version
token caught, (b) a status-word contradiction caught, (c) a pointer-only line passing,
(d) a ≥3-token line flagged copy-suspect, (e) UTF-8/emoji index lines don't crash the
parse; plus the cross-model adversarial review (constraint 6).
