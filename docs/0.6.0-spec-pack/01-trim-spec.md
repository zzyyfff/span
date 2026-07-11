# 01 — Light-path trim spec

**Objective served:** minimize total unattended wall-clock time subject to not raising
silent-failure risk ([[span-objective-and-measurement]]). Per the ratchet directive
(cycle4-review.md:139-143), every trim below carries a recorded cost/risk ledger row
and a mechanical revert trigger.

## 1. The data this rests on (2026-07-11 corpus digest, 173 rows)

| fact | value | basis |
|---|---|---|
| span-start median unattended | 1000.2s (~16.7 min) | `unattended_s`, n=86 |
| span-receive median unattended | 319.6s | n=87 |
| step-3 (dual-seam audit) share | median 42.1% of unattended_s (49.1% of step time) | n=75 complete rows |
| step-1 (route facts/body) share | median 24.8% of step time | n=66 |
| step-4 (debrief) / step-2 (de-stale) / step-5 (seal) / step-0 | 10.5% / 9.0% / 6.2% / 1.9% | per-step medians |
| catch yield by seam | A=67, B=37, probe=11, measurement=10, destale=8, fixity=3, battery=2, report=1 (Σ139) | per-catch `seam` field |
| near-miss caught_by | mechanism 9/12 (75%) | per-record field |

Two structural conclusions:

- **Step 3 is both the cost center (42%) and the yield engine (104/139 = 75% of
  catches).** It cannot be cut; it can be *tiered* — the question is marginal yield of
  the second seam on low-stakes runs, which is exactly what the validation plan below
  measures.
- **span-receive is not a trim target this cycle.** 320s median, and its probe +
  measurement seams carried 21 catches. Leave it alone entirely.

**Never-trim list** (taxonomy sole-defense inversion, failure-map digest §2): span-start
steps 0, 2, 3(existence), 5; span-receive steps 1, 3, 4, 5. The taxonomy marks receive
step 4 (probe) "redundant" by citation — the corpus contradicts it (probe = 10 receive
catches); corpus wins. Also never trimmed: **marker emission anywhere** — trimming
markers removes telemetry, not protection, and blinds the very measurement this spec's
validation depends on (step-inventory digest, cross-cutting note 4).

## 2. Eligibility gate (mechanical, fail-open to FULL)

A span-start run may take the LIGHT path only if **ALL** hold, evaluated at step 0/1
boundary and recorded in the body header as `TIER: light (gate: 6/6)`:

| # | condition | how checked |
|---|---|---|
| G1 | prior handoff for this project exists with `ACCEPTANCE: received` | grep the prior body |
| G2 | same project + same worktree as that prior handoff | pwd/toplevel vs prior body path |
| G3 | session performed no destructive/irreversible acts, no release/tag/merge-to-main acts | the step-1 destructive-action precheck, already authored |
| G4 | ≤5 new-or-changed durable facts routed at step 1's inventory walk | count during the walk |
| G5 | no SEV1 emitted or inherited-unresolved this session | session markers + prior READ FIRST |
| G6 | no concurrency anomaly observed (queue jumps, foreign mtimes mid-session) | session observations |

Any FALSE or any *doubt* → FULL. The gate is opt-down: FULL is always correct.
`[SPAN-META …]` gains `tier=light|full` — **already representable** (the marker
template carries `tier=full` today); parser change is only to surface it in
`--check-triggers`/history output (see validation).

## 3. The trims

### T1 — single-seam audit on light runs (keep Seam B, drop Seam A)

**Change:** light runs execute Seam B only (fresh-context sub-agent), with a **merged
rubric**: B's existing semantics+live-world+battery charter PLUS Seam A's
cross-doc-consistency checklist (stale prose vs mtimes, wrong counts, cross-doc
contradiction — the A charter at span-start/SKILL.md:464-468) folded into its prompt.
Seam A (codex) remains mandatory on FULL runs.

**Why B stays and A goes** (not the reverse, despite A's higher raw yield 67 vs 37):
1. B executes the verification battery — the receiver's first line of defense; keeping
   the battery-exercising seam preserves the receive-side guarantee end-to-end.
2. A bills the user's external quota and is the prompt-injection ingress
   (04-security SEC-5); light runs shrinking that surface is a security win, not
   just a cost win.
3. A's distinct yield is concentrated in staleness/cross-doc classes — the classes
   G4 (≤5 changed facts) shrinks most, and which step 2's de-stale pass (destale
   seam: 8 catches) plus the merged rubric partially re-cover.
4. Auth for A has been flapping (4× 401 on 2026-07-10); the carve-out fallback for A
   is *already* a fresh-context sub-agent — T1 makes the light path deterministic
   instead of flap-dependent.

**Cost ledger:** saves codex quota + A's finding-application rounds + the max(A,B)
long-pole wait on eligible runs; honest expected wall-clock saving is **unknown until
measured** (seams run in parallel; the saving depends on which seam is the long pole
per run — do not claim a number pre-bake). Risk added: A-only catch classes uncaught
on light runs. Instruments that stay: all of them (markers, battery, fixity, manifest,
de-stale, governor).

**Revert trigger (mechanical):** any post-trim receive or measurement pass catches a
defect on a light-run handoff whose class matches Seam A's catch taxonomy (the 67
A-catches' class list, extractable from history.jsonl) → light path SUSPENDED for the
project pending review; the suspension is a `[SPAN-CATCH … class=light-path-miss]` +
a README-visible governor line, not a memory note.

### T2 — short-form body on light runs

**Change:** the 15-category inventory walk is NEVER skipped, but on light runs its
*prose output* compresses: untouched categories disposition in one grouped line
("categories 4,6–9,11–15: no facts this session"); the body carries only deltas
(READ FIRST, battery, DECIDED/UNDECIDED changes) and POINTS to the prior body for
unchanged context — pointer-not-copy (N5's authoring rule) applied at body scale.
Battery-authoring rules unchanged. Reference-doc reads (failure-modes +
fact-inventory) stay mandatory.

**Cost ledger:** step 1 is 24.8% of step time; compression targets the authoring
half. Risk: silent-skip routing — mitigated because the *walk* is intact, only the
prose compresses; G4 caps how much could hide. Revert trigger: a receive names a
fact-category hole on a light-run handoff (failure-mode 28 class) → same suspension
mechanism as T1.

### T3 — re-audit rounds capped at 1 on light runs (FULL keeps 2)

**Cost ledger:** saves one application/re-audit round when round 1 findings exist.
Risk: findings-caused-by-fix (failure mode 12) surviving; bounded because round-1
findings are still applied and marker-logged. Revert trigger: a caused-by-fix defect
found post-receive on a light run → cap reverts to 2.

## 4. Validation plan (the bake window)

- Baseline: v0.5.3 field runs (UNTRIMMED — the decided ship-first logic). Comparator:
  0.6.0 light runs. **Trims are validated against the untrimmed baseline, never
  against a release that already contains them** (DECIDED 2026-07-10).
- Parser: surface `tier=` from SPAN-META in history rows; report per-tier medians of
  `unattended_s` and per-seam catch yield in `--check-triggers` or a new `--tier-report`.
- Success criteria: light-run span-start unattended median **≥20% below** the v0.5.3
  full baseline; **zero** attributable light-path misses (T1/T3 triggers unfired);
  light-eligibility rate ≥30% of runs (else the gate is too strict to matter).
- Any success claim carries "verified @ <commit> on <date>" + the arithmetic basis.

## 5. Explicitly not in this spec

Receive-side trims (data says no); trimming step 2/5 (sole-defense, cheap: 9%/6.2%);
any marker/telemetry trim; unconditional (ungated) trims of any kind.
