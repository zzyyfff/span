# Cycle-4 review — intake, judge-panel decisions, and the 0.5.3 build

**Date:** 2026-07-07 · **Reviewing:** v0.5.2 (`49985c0`) usage 2026-07-03 → 2026-07-07, plus
the unreleased S7 model-attribution decision and S10 spec candidate already sitting on
main at `e84bdd7` when this cycle opened.
**Method:** 28-file dev-feedback corpus, every file extracted and adversarially verified
by an independent agent (28 extraction + 28 verify + 6 analysis agents; the fan-out's own
journal shows 62 started / 62 results / 0 failures); a 144-row cost-parser history
(23 v2-instrumented rows) independently queried by three history analysts and
cross-checked; a completeness critique (14 ranked gaps) run against the resulting
synthesis and decision memo; a 3-judge decision panel (independent verdicts, each
re-verified against source at main `e84bdd7`) that turned the memo into five build PRs.
**Provenance note:** corpus counts are as recorded read-only during the scan-clearance
window on 2026-07-07 and are explicitly PROVISIONAL — roughly a third of the corpus's
own runs postdate the last parser scan, and the completeness critique found the raw
history catch counts were themselves contaminated (see §1). The gated remainder —
rescanning history and running `--record-review` — is deliberately **not** done by this
doc; it happens post-merge, before the v0.5.3 release act. Raw corpus files never ship;
this doc is the sanitized record.

> **Post-merge update (2026-07-10).** The gated remainder that §§1–7 describe as pending — the
> history rescan (`--append-history` → `--rebuild-history`) and `--record-review` — was completed
> on a fresh no-live-spans word ahead of this release. The rescan validated S2 live (the armed
> 2026-07-03 row refreshed `catch_count` 0→1) and the P0 dedup (the 14-catch row collapsed to 7
> distinct classes, genuine same-class repeats preserved); history is now 173 rows / 139 catches /
> 12 near-misses, the review is recorded, and the queue archived (governor NOMINAL). The
> provisional cycle-time counts below (≈57-of-66 catches, 23-of-~60 floor) are the snapshot at
> cycle close and are superseded by these — re-derive from the live instruments, never quote either.

---

## 1. Trigger status and intake

The mechanical review-debt governor shipped in cycle-3 (C7) did its job this time: it
walked NOMINAL → CAUTION as the corpus grew (27 unreviewed files / ~4.8 days / a 3-run
near-miss backlog by the last recorded banner), during a CEO-directed final-Fable-window
mining pass that was itself generating spec candidates (S1–S10) faster than they could be
built. The CEO deferred the cycle-4 build behind that mining window on purpose, then fired
it under ultracode once the window closed — the trigger state was visible throughout
instead of living only in a memory file nobody re-read, which is exactly the failure C7
was built to close.

**Corpus:** 28 feedback files, all on v0.5.2 stamps (build compliance 28/28). 15 senders /
13 receivers, spread across span itself and several non-span dogfood projects, split
roughly evenly between an Opus 4.8 half (07-03/07-04) and a Fable 5 half (07-06/07-07,
the tail of the final Fable window). **Extraction attestation:** 28/28 files extracted and
adversarially verified (0 failures); 0 passed clean, 28 passed with verifier corrections
(27 faithful-with-corrections, 1 unfaithful-and-corrected — a case where quotations had
been fabricated into the extraction from a spec doc and caught at the verify layer).
Every downstream count in this review inherits the corrected extractions, never the raw
ones.

## 2. What the corpus found (defended findings)

**Severity, end-state:** 2 SEV1, 16 SEV2, 10 SEV3 (four files self-escalated in-file;
front-matter alone undercounts because addenda are routinely never re-stamped — read by
end-state, not front-matter).

**Both SEV1s were caught only by the optional or fresh-context layers — the corpus's
central finding for the trim question.**
1. **False-certification (seam=B).** A backfill plan certified date-range coverage from
   an index's month min/max, which structurally hides mid-range holes — feeding a pending
   data-delete consent decision. Caught by a same-model, fresh-context Seam B substituted
   under the codex-quota carve-out (S3 from cycle-3); at Opus tier.
2. **Time-fabrication (seam=probe).** A receiver typed a fabricated acceptance timestamp
   into a durable feedback file — the acceptance helper printed only "acceptance flipped"
   and never echoed the line it had written, inviting the fabrication. Caught only by the
   optional codex measurement pass, roughly 40 minutes after landing; "without it,
   silent." Committed at Fable tier on a clean, same-day, 100%-passing battery.

Both were committed at capable tiers, invisible to the writer at write time, and caught
only by mechanism layers a naive trim would cut first (the fresh-context seam, the
optional measurement pass). This is the corpus's answer to the standing trim question
(C13, cycle-3): **no trim is supportable this cycle — the data says the opposite.**

**Catch taxonomy (82 marker-logged catches across the corpus):** staleness dominates by a
wide margin (36/82, ~44% — stale copies, counts, statuses, and pointers; the corpus's
dominant class in every review to date), followed by evidence-overstatement/false-claim
(14), count/arithmetic-basis (7), reference-integrity/positional rot (6),
scope/completeness omission (5), and instrument/sealed-command defects (5).
Evidence-not-embedded is marker-logged only 3 times but recurs un-markered in at least
nine files as a *measurement-pass finding class* — one file states it is "the fourth
audited run where claimed-evidence-not-embedded is the top finding class," recurring
minutes after the writer re-read the rule that names it. Both statements are true at
their own scope: staleness dominates the corpus; evidence-not-embedded dominates only the
measurement-pass lane.

**The P0 parser defect.** The completeness critique found that the "zero numeric
disagreements" cross-check three independent history analysts had signed off on was
itself wrong: one history row carried 14 catches that were exactly 7 (seam, class) pairs
each double-counted, and two more rows each doubled one catch. History's headline
"66 catches" was actually **≈57 unique** — every seam-A-attributed count in the corpus's
first pass was inflated. Root cause: the same command-string-vs-expanded-echo double-parse
class the parser's v2.1 release had already fixed for `SPAN-META` identity fields, left
unfixed for `SPAN-CATCH`/`SPAN-NEARMISS` markers. Per the judge panel's requirement, the
mechanism was attributed from the actual transcript before any fix was designed — no
building blind once the scan-clearance window that had justified deferring attribution
was open. Fixed in parser v2.2 (§4).

## 3. Judge-panel decisions (load-bearing)

A three-judge panel reviewed the build-decision memo independently against the corpus,
the completeness critique, and the governing objective before any PR was cut; all three
returned approve-with-changes. The changes that reshaped the build:

- **Scan-before-rebuild ordering.** The memo's planned post-merge sequence
  (backup → rebuild-history → append-history) would have destroyed the cycle's one live
  acceptance-test row before the refresh-aware append path (S2) ever exercised it —
  `--rebuild-history` requires `--scan` and drops old rows for every transcript the scan
  revisits, so it would silently vacuate S2's own live validation. Corrected order:
  backup → `--append-history` (S2 refresh fires live) → `--rebuild-history` (authoritative
  cleanup) → restated censuses → `--record-review`. This ordering is part of the gated
  post-merge remainder, not something this doc executes.
- **P0 attribution before build.** The dedup mechanism had to be attributed from the real
  transcript before the fix was designed (§2) — the scan-gate that had justified building
  blind had lifted, so building blind was no longer defensible.
- **N1 standalone cut.** N1 (a write-time evidence-embedding semantic check) was drafted
  as a sender-only, seal-time item, but its evidence is overwhelmingly receiver-side (10
  of 11 datapoints are receives). Cut to its deterministic subset — unfilled-placeholder
  grep + dangling "embedded/shown above" reference check — folded into N7's seal/close
  walk on **both** roles. The semantic half is deferred (§5); a duplicate mechanism should
  not exist across two PRs, and the corpus shows the class is already reliably caught by
  the paid-for measurement pass.
- **N5 split and cheapened.** N5 (de-stale hardening) targets the dominant staleness
  family, but the original draft was the single largest wall-clock add in the whole build
  — a separate value-grep pass, a separate superseded-paragraph re-read, and an
  unconditional copy census, estimated at 2–5 model-minutes against a 15m25s span-start
  median (+13–32%). Required form: fold (a) and (b) into the **existing** step-2 pass
  rather than run new ones, scope the copy census to fire only when a fix changes a
  value, and keep pointer-not-copy to one authoring line. Shipped as its own stacked PR
  (superseding an earlier draft killed by a deleted base branch) so its measured cost
  delta can be isolated at the post-merge rescan rather than buried inside a larger PR.
- **S3 = timing-regulation-only, not a mandate.** Measured measurement-pass costs run
  31.8k–90k tokens against a 37.9k-token sender output median — a mandated sender-side
  pass would roughly double sender token cost on every dev-machine run. S3 ships an
  explicit non-mandate sentence: a sender-side pass is **not** required by the skill;
  when one runs (by field practice), it launches after seal or carries a pre-seal
  expectation block. Mandating one is a separate CEO decision with its own cost line.
- **Cost-ledger-mandatory ratchet directive.** The original memo proposed roughly fifteen
  new mechanisms with zero recorded per-run costs, in direct violation of the standing
  CEO complexity-ratchet directive ("make the time-cost-vs-risk-removed factor a recorded
  field in every future keep/trim decision"). Every PR body and this doc's §6 now carry a
  cost class, payer, and yield class per mechanism.

Other load-bearing calls: **N9 was silently absent from the original memo despite
founding evidence in one of the corpus's two SEV1s** — flagged as an abandonment, not a
deferral, and built at S-size on both roles. A **singleton-promotion rule** was made
explicit and applied consistently: silent-failure-shaped singletons build (N6, n=1 — a
`5/5` headline over a 6-row battery is marker-substitution-shaped), ergonomic singletons
hold on a watch list (N8, n=1, zero observed harm — cut, see §5). The §5.2 de-stale
structural-redesign trigger fired this corpus and was adjudicated explicitly rather than
left implicit (§5).

## 4. What shipped (v0.5.3 build — five PRs, per `CHANGELOG.md`'s Unreleased section)

**Parser v2.2 (PR-A, `fix/parser-refresh-append`, #28):**
- P0 catch/near-miss census dedup — session-wide content dedup with echo-preference,
  fixing the ≈57-vs-66 unique-catch gap; deliberately not keyed on (seam, class) alone so
  genuine same-class repeats with different `would=` text survive.
- S2 refresh-aware `--append-history` — same-key rows now compare material fields
  (truncation, catch/near-miss counts, wall/unattended time, token totals, plus identity
  fields) and refresh in place in both directions; never-downgrade scoped strictly to
  truncation.
- Most-complete-META-wins fix (a `links=` placeholder no longer beats a later, real id).
- S8 untimed-timestamp warning triage — an allowlist for non-temporal harness metadata
  collapses a warning that fired on 142/142 rows into one scan-level summary line;
  unknown types still fail loud per run.
- Test suite: 71 → 110 assertions.

**span-receive (PR-B, `feat/receive-completion-signal`, #29):**
- S1+N6 — a mandated, unnumbered completion-signal close block
  (`SPAN RECEIVE COMPLETE — run=<id>, battery=<matched>/<run>-of-<total>, next action:
  <one line>`) before any downstream work, a three-part battery headline that makes a
  blocked/skipped row a visible third state instead of a silent pass, and a non-optional
  end-of-turn repeat for trailing background artifacts.
- N3 — the acceptance-flip helper now prints the exact `ACCEPTANCE:` line it wrote
  (the SEV1-closer), plus a durable-duration rule (deltas computed from two
  instrument-quoted timestamps, never estimated from feel).
- N10 — the `SPAN-META` mint is ordered after the handoff body is located and its
  `SPAN-RUN:` line read, so `links=` never carries a placeholder.
- N4 — a fresh-mtime liveness probe before appending to another session's feedback file.
- N2 (receive half) — every dispositioned finding gets a marker or an explicit
  no-marker rationale.
- N9 (receive half) — compound load-bearing claims are decomposed into atomic parts
  before dispositioning defended/inherited.

**span-start authoring + seal (PR-C, `feat/sender-authoring-hardening`, #30):**
- S3 — the measurement-pass timing rule and its explicit non-mandate sentence (§3).
- S4 — reference-by-content: name the thing plus a grep-anchor, never a position,
  ordinal, or line-number pin.
- S5 — five battery/body authoring patterns (functional battery rows; state-dependent
  expected values; PENDING as a fixed sequence; checkout-named rows with post-merge
  re-measurement; the expectation-phrasing family).
- S10 — a fail-closed fixity self-test at seal (new sub-step a4b): the FIXITY-COMMAND
  block is extracted from the body as written, run non-interactively, and diffed against
  FIXITY-EXPECTED; `awk` replaces the rot-prone `tr -d ' '` in the template itself.
- N7 — seal completeness reconciliation (new a4c): placeholder grep, unbacked
  "embedded/shown above" reference check, and a bounded PENDING-artifact-set walk scoped
  to this session's own events; hosts N1's deterministic subset (§3).
- N9 (sender half) — a destructive-action precheck block for any body carrying a pending
  delete/purge/rollback/overwrite.

**span-start step 3 + docs (PR-D, `feat/seam-read-manifest`, #31):**
- S6 — a seam-read manifest (hash/size over the artifact set both seams read) written at
  Seam A launch, re-hashed and diffed immediately before the COMMITTED stamp; any change
  in the seam-read-to-stamp window is dispositioned before sealing.
- S3-reshape-1 — the pre-seal expectation line now lands in both seam prompts, not just
  the measurement-pass prompt.
- N2 (sender twin) — word-identical to the receive-side rule.
- Failure-modes rows 29–32 (mid-span governor/hook collision; content-scanning guard
  false positive; instrument-silent-write; concurrent-writer-assumed-dead).

**span-start step 2 (N5, `tune/destale-hardening`, #33 — stacked, supersedes #32):**
- De-stale hardening folded into the existing step-2 pass, not new passes: a value-grep
  for old VALUES (not just state words), a same-file superseded-paragraph sweep, a copy
  census scoped to value-changing fixes only, and one authoring line — mutable
  counts/states in secondary stores are pointers to the canonical store, not copies.

**Already on main pre-cycle, refined this cycle:** S7 (model-attribution across a
mid-session `/model` switch) was CEO-decided 2026-07-07 on the corpus's own pre-registered
mixed-across-roles datapoint (0 multi-model API windows of 144) — the per-window parser
stamp stays unchanged; a `model_switch` feedback front-matter line was added, refined this
cycle to cover addenda inheriting their writing model and harness variant suffixes (e.g.
`[1m]`) in the same line.

## 5. Deferred, with explicit triggers

- **§5.2 de-stale structural redesign.** The armed trigger ("stale-index-state-claim class
  recurs") **fired** this corpus — 7/7 catches in one run sat in the index/pointer layer,
  plus index acceptance-state drift and a MEMORY.md index-line hit in two other runs.
  Adjudicated to ship the incremental hardening now (N5, §4) and defer the full
  structural redesign to 0.6.0, with the trigger **corrected**: the stale-index class
  recurs *after N5 ships*. The panel explicitly rejected the previously drafted "~60-run
  gate" as the trigger here — a sample-size gate cannot answer a did-the-fix-hold
  question, and substituting one is trigger-substitution dressed as deferral.
- **N1's semantic half** (write-time, defended-claim-adjacency prose check). Deferred;
  trigger = the evidence-not-embedded class still recurring after N2+N3+N7 ship.
- **C14 sampling-floor + revert-rule design**, drafted this cycle as the 0.6.0 gate for
  any light-path or trim decision. Floor: a run counts toward the ~60-run validation
  denominator only if its row postdates the parser-2.2 dedup fix, carries a real
  (non-placeholder) run id, has no truncation warning, and — on feedback-collecting
  machines — has a feedback file (this cycle showed no-file runs are defect-correlated,
  so counting them imports selection bias). Revert rule: one SEV1-class recurrence in a
  trimmed layer reverts it immediately; two or more SEV2 recurrences via other layers or
  a user report within one review cycle also reverts; every standing trim must be
  re-affirmed each review cycle or reverts by default. Provisional count at this cycle's
  scan-clearance: 23 of ~60.
- **Light-path / graded-triage trims.** Gated on the same ~60-clean-instrumented-run
  floor above — described here as a **suggested heuristic pacing the design decision**,
  not a hard gate in itself; the projection at the observed rate (~4.63 instrumented
  runs/day) put the floor around 2026-07-15/16, to be restated after the post-merge
  rescan. The evidence assembled this cycle argues strongly for one carve-out regardless
  of when a light path ships: the corpus's second SEV1 was produced by a same-day,
  100%-passing-battery receive whose closeout protocol compressed after the "all clear" —
  fresh-and-green is precisely when discipline lapses, so any lighter path must keep the
  measurement pass and the completion-signal close mandatory. No light-path default ships
  this cycle.
- **Effort-provenance template fix.** Verdict: **partial**. The written `unknown` values
  are confirmed to be a template/harness-surface gap, not a parser failure, and a
  receive-side fix (read the harness's persisted default effort with a provenance stamp)
  is buildable now; no in-session mechanism exists to recover a session-only effort
  override (e.g. ultracode) with certainty, and this cannot backfill the 15 existing
  `unknown` rows in the pre-cutoff Fable sample. Trigger to revisit: the harness exposing
  an authoritative in-session effort field.
- **S9 (zsh `$pipestatus` bug in the codex launcher).** Out-of-repo; routed to the
  gstack/codex skill owner via the CEO. Span's record keeps the founding datapoint and
  the continued-exposure note (a later session used codex under zsh successfully with a
  workaround). Trigger to re-check: the next gstack upgrade on this machine.
- **Issue #9 (worktree-aware handoffs).** Stays vNext; trigger unchanged (recurrence of
  the handoff-orphaning class in a multi-worktree flow). This cycle's only
  worktree-adjacent datapoint was an S6-manifest detection case, not a #9 instance — no
  new evidence moves the trigger.
- **Issue #6 (LICENSE / pre-public checklist).** CEO-gated business decision, not a
  cycle-4 engineering item; blocks any public sharing of shipped docs and the
  assets/sharing side-project. Trigger: CEO word at a release conversation; re-surface at
  the v0.5.3 release act.
- **N8** (sender-suggested receiver feedback-filename token) — cut to the watch list at
  n=1 with zero observed harm; building it on a singleton would have broken the corpus's
  own precedent of holding ergonomic singletons.

## 6. Adversarial-review trail

Every branch was cross-model reviewed (codex, GPT‑5.5 at xhigh) to a MERGE verdict before
landing, each round independently re-verifying the prior round's fixes against the diff:

| branch | rounds | outcome |
|---|---|---|
| PR-A parser v2.2 (#28) | 2 | Round 1: 3 P2 + 1 P3, all applied. Round 2: one residual (backup-uniqueness hardened from collision-resistant to collision-proof) applied. Suite 71→110→120 assertions across the fix rounds. |
| PR-B span-receive (#29) | 2 | Round 1: 1 P1 + 3 P2 applied, 1 P3 refuted with evidence (already routed to PR-D) and accepted as refuted. Round 2: MERGE, no new defects. |
| PR-C span-start authoring (#30) | 3 | Round 1: 1 P1 + 1 P2. Round 2: P1 resolved with a hardening suggestion, one P2 leftover. Round 3: MERGE. |
| PR-D seam-read manifest (#31) | 2 | Round 1: 2 P1 + 1 P2. Round 2: P1s resolved (scenario-walked including a disposition that dirties a *different* manifested file), P2 residual applied. |
| N5 de-stale hardening (#33, stacked) | 2 | Round 1: 4 P2, all applied. Round 2: MERGE, no new defects. |

**Notable pattern:** in at least three of these five branches, a round-1 finding was that
the branch was itself committing the exact defect class it existed to police — not a
random bug, but a self-referential one. PR-C's S10 fail-closed self-test did not actually
fail closed (guard counts weren't gating; an empty extraction would have passed); the same
branch's S4 reference-by-content rule text itself contained a positional line reference.
PR-D's S6 re-hash mechanism — built to close the seam-read-to-stamp mutation gap — had a
gap of its own where a disposition edit could escape both the launch-time and stamp-time
hashes. N5's copy-census trigger, meant to fire precisely on value-changing fixes, was
specified imprecisely enough that a reviewer could not tell whether it would fire on one.
All four were fixed before merge. The pattern argues for keeping cross-model review
mandatory on every mechanism that claims to defend against a failure class — same-model
review is structurally the weakest check on exactly this kind of self-referential miss.

## 7. Cost ledger

Denominators frozen as the pre-0.5.3 baseline (span-start `n=61`, span-receive `n=61`,
instrumented rows, computed 2026-07-02): span-start median **17m51s wall / 15m25s
unattended / 37,920 output tokens**; span-receive median **5m06s wall / 4m39s unattended /
10,089 output tokens**. Recorded measurement-pass token costs from the corpus range
31.8k–90k tokens. Cost classes: **zero** = no runtime cost (parser/docs/wording only);
**shell-seconds** = deterministic commands, well under 1% of the paying role's median;
**model-minutes** = model attention inside a run, roughly 1–5% of the paying role's
median; **token-heavy** = ≥30% of the paying role's token median.

| mechanism | cost class | who pays | yield class |
|---|---|---|---|
| PR-A: P0 dedup, S2 refresh-append, S8 warning triage | zero (scan-time only, maintainer machine) | no live run | instrument integrity — un-poisons the catch census every trim decision reads |
| PR-B: S1+N6 completion signal | shell-seconds (one echoed line + conditional repeat) | every receive | report-layer illegibility (2 live user reports); marker-substitution-shaped headlines |
| PR-B: N3 acceptance echo + duration rule | zero (replaces a manual transcription step) | every receive | SEV1-closing — time-fabrication into durable files |
| PR-B: N10 mint ordering | zero (reorder only) | every receive | identity-loss / `links=PENDING` rows |
| PR-B: N4 liveness probe | shell-seconds, rare-path | cross-session appends only | clobbered-file prevention |
| PR-B: N2 (receive) marker completeness | model-minutes | receives with dispositioned findings | census integrity — precondition for any future per-seam yield trim |
| PR-B: N9 (receive) compound-claim decomposition | model-minutes, rare-path | receives with compound claims | SEV1-sibling — false-certification class |
| PR-C: S3 timing-regulation only | zero (regulates an optional pass; the pass itself is token-heavy, 31.8k–90k tokens, and stays opt-in) | senders who opt in | false-finding prevention across three layers |
| PR-C: S4 reference-by-content | zero (authoring substitution) | every sender, negligible | reference-integrity family |
| PR-C: S5 five battery patterns | zero–model-minutes | senders authoring batteries | battery-trust / receiver-verification quality |
| PR-C: S10 fixity self-test | shell-seconds, one guarded rerun | every sender at seal | instrument integrity, fail-closed |
| PR-C: N7 seal completeness | shell-seconds + small model-minutes | every sender at seal | completeness / self-report integrity |
| PR-C: N9 (sender) destructive precheck | model-minutes, rare-path | senders with pending destructive actions | SEV1-class — false-certification feeding delete consent |
| PR-D: S6 seam-read manifest + re-hash | shell-seconds | every sender at step 3 | audit integrity — closes 3 mutation-source classes |
| PR-D: S3-reshape-1 pre-seal expectation line | zero (prompt line) | every sender | preserves seam finding slots |
| PR-D: N2 (sender twin) | model-minutes | senders with findings | census integrity, twin of the receive half |
| PR-D: failure-modes rows 29–32 | zero (reference doc) | none | doctrine durability |
| N5 de-stale hardening | model-minutes, marginal by design | every sender at step 2 | dominant staleness family (36/82) — measured at the post-merge rescan |

Net text delta measured on-branch: span-receive **364 → 440 lines (+76), 3,675 → 4,506
words (+831)** (baseline `e84bdd7`, final `128946f`). span-start's net delta across PR-C/PR-D/N5 is not yet totaled — it is
part of the gated post-merge rescan, which also restates every catch/near-miss census
against the corrected parser and freezes the true pre-0.5.3-vs-post-0.5.3 per-step
comparison. **No mechanism in this cycle shipped without a recorded cost line** — the
standing complexity-ratchet directive that the original build memo violated (§3) is
satisfied for every item above.

---

**Merging ≠ shipping.** All five PRs are merged to `main`; the live install stays pinned
at `v0.5.2` until the release act (`git checkout v0.5.3` in the release worktree), which
is itself gated on the post-merge history rescan and `--record-review` above. The
dev-feedback queue archives to `reviewed/` at that version bump, per standing policy —
re-counted via `ls` at recording time, never trusted from a written number.
