# Span — review-cycle-2 final efficiency evaluation

> **⚠️ SUPERSEDED / ADVISORY (2026-06-09).** This eval "measured the wrong thing" (prompt
> line-count) per a codex adversarial pass and the CEO. It was re-founded on cross-discipline
> research + a corrected objective (minimize total unattended TIME subject to not raising
> silent-failure risk). Read this as historical input only. Current authority:
> `docs/cycle2-research-findings.md` + memory `span-objective-and-measurement`.

**Status:** PROPOSAL for CEO pressure-testing. Nothing here is implemented.
Per the CEO hard constraint (2026-06-09): *evaluate + plan only; implement nothing until
he validates against real use and says go.* This document is the deliverable; the next
step is his read, not a PR.

**Author:** fresh-context eval session, Opus 4.8 1M, 2026-06-09. Cold-read every component
this session (span-start, span-receive, the 3 reference files, the Wave-3 designs, PLAN.md
structure). Line counts and term counts below are command-defended, not asserted; line-saving
*estimates* are marked as estimates.

---

## 0. The reframe that changes every call: three weight layers, not one

The standing complaint is **"span feels heavy for small work."** The eval's first finding is
that "weight" is three different things, and the complaint targets only one of them:

| Layer | What it is | Read when? | Size today | Felt weight? |
|---|---|---|---|---|
| **Per-run (hot path)** | `span-start` + `span-receive` SKILL bodies | EVERY span run | 456 + 233 = **689 lines** | **YES — this is the whole complaint** |
| **Mandatory-read refs** | `handoff-fact-inventory` + `handoff-failure-modes`, which span-start step 1 says to read *every run* | every `span-start` | 127 + 55 = **182 lines** | YES — these ride the hot path too |
| **On-demand ref** | `handoff-action-ledger-template` | only when writing the ledger | 59 lines | minor |
| **Maintainer-only** | `PLAN.md`, `wave3-designs.md`, `wave1-t8` | NEVER at runtime | 467 + 181 + 45 = 693 lines | **none — invisible to runs** |

**Consequence:** trimming PLAN.md (the biggest single file) does *nothing* for felt weight.
The lever is the **~871 lines on the hot path** (689 per-run + 182 mandatory-refs). Every
recommendation below is ranked by hot-path impact. This is also the honest test of the cycle
thesis ("prefer mechanism > structure > instruction; net weight must not rise"): the eval
should *cut* the hot path, not just reshuffle it.

---

## 1. The biggest lever — move mechanism OFF the prose path into shipped scripts

This is the purest application of "prefer mechanism over instruction," and it cuts the hot
path with zero safety loss. Today the SKILL bodies inline **executable mechanism as prose the
agent re-reads every run:**

- **State-file update python** (span-start step 0): ~14 lines of `python3` heredoc, presented
  once to define and implicitly re-run after each of 5 steps.
- **Codex audit invocation** (span-start step 3): ~25 lines of `bash`/`codex exec` template
  with inline caveats.
- **Transcript-breadcrumb resolver** (step 1.9): ~6 lines of `find`/`jq`.
- **MEMORY.md size check** (step 2): ~3 lines.

**Recommendation (KEEP the mechanism, TRIM the prose):** ship these as small executables in
`skills/span/bin/` — e.g. `span-state mark <N>`, `span-codex-audit <scope> <paths…>`,
`span-breadcrumb`. The SKILL body becomes a one-line call + one-line "what it does / what to
check." The logic is *more* reliable in a tested script than in re-typed heredocs (heredoc
drift was itself a dogfood finding), and the agent reads a call instead of a program.

**Estimated hot-path cut:** span-start ~456 → ~340 lines (~25%). *Estimate, not a promise —
the real number depends on how much rationale rides with each block.*

**Caveat to pressure-test:** a script is opaque where inline code is auditable in-context.
Mitigation: keep a one-line "what/why" comment at each call site and the full rationale in an
on-demand ref. Your call on whether the opacity trade is worth the weight cut.

---

## 2. De-duplicate the dev-mode feedback block (appears in BOTH skills, ~verbatim)

The **dev-mode feedback-file requirements** — build stamp, embed-the-evidence, the
cross-worktree heredoc fallback, the end-of-experience addendum — appear nearly word-for-word
in **span-start step 4** (~40 lines) AND **span-receive step 5** (~30 lines). That's the same
content maintained twice and read twice.

**Recommendation (MERGE):** extract to one shipped ref `handoff-feedback-requirements.md`;
both skills point to it with a 2-line "dev mode: see ref, requirements are X, Y, Z." Removes
~25–30 duplicated lines from the receive hot path and eliminates a drift risk (the two copies
can already disagree). Clear win, low risk.

---

## 3. Move the battery-design rulebook off the hot path

span-start step 1 (item 7) carries **~13 inline sub-rules** on how to design the
verification-command battery (empty-input exit codes, guard-before-absence, attribute-vs-detect,
pin line numbers, one-probe-per-claim, …) — roughly 40 lines, read every run. Each rule earned
its place empirically, but a 13-bullet rulebook is reference material, not in-the-moment
instruction.

**Recommendation (TRIM via relayer):** move the rulebook to `handoff-battery-rules.md`
(on-demand), leave step 1 with the 2–3 highest-yield rules inline + a pointer. The agent
writing a battery reads the rules then; the agent doing a one-line maintenance handoff doesn't
pay for them. **Estimated cut:** ~30 hot-path lines.

---

## 4. Reconsider the "read the full failure taxonomy every run" mandate

span-start step 1.1 mandates reading `handoff-failure-modes.md` (26 modes) **every run** "to
inform routing." Honest question: does reading 26 modes change routing in the moment, or is it
educational weight that's already internalized in the step instructions themselves?

**Recommendation (TRIM the mandate, KEEP the file):** make it a deliberate-read reference
pointed to for the specific fall-through-prone categories (the routing-guidance section already
names which modes prey on which fact-types). Drop the blanket every-run read. Saves 55 lines
off the mandatory-ref layer per `span-start`. *This one most needs your real-use validation —
if you find the taxonomy re-read actually sharpens your routing, keep the mandate.*

---

## 5. Terminology — gloss twice, don't purge (per your clarity/ease/growth rubric)

Command-defended counts across the two per-run files:

| Term | Uses (hot path) | Glossed? | Call |
|---|---|---|---|
| **battery** | **17** | **never** (you had to ask) | **gloss once** at first use — "battery = a grouped set of verification commands" |
| **Seam A / Seam B** | 10 / 9 (**19**) | only by context | **gloss once** — "Seam A = the cross-model codex pass; Seam B = the fresh-context sub-agent" |
| topology | 5 | implied | keep — broadly transferable; gloss the *contrast* "topology vs content" once |
| dual-seam | 2 | by context | keep |
| posture | 2 | n/a | keep — transferable |
| cwd-trap | 1 | by context | keep — low frequency |
| **cmd-1 / cmd-3** | **0 on hot path** | — | **no action** — they live only in the failure-modes ref, not the run path (the canonical memory over-flagged these) |

**Net:** two glosses (`battery`, `Seam A/B`) clear the actual density problem. Not a purge —
consistent with "a balance of clarity, ease, and growth." `provenance`, `gloss`, `posture` all
teach something transferable; keep them.

---

## 6. Wave-3 designs — judged as designs (not built this cycle)

| Design | Value | Weight to build | Recommendation |
|---|---|---|---|
| **Posture-aware / lite mode** (§3) | **Highest** — directly targets "feels heavy" | Medium — adds branching to step 0 + audit step | **Sequence AFTER §§1–4.** The hot-path trims above reduce felt weight for *all* postures with pure reduction (no branching). Do them first, then measure whether a separate lite path is still needed. Lite mode adds a "did depth get reduced?" trust-calibration burden that trims don't. |
| **Transcript-archaeology** (§1: tail-sweep 3a + receiver lookup 3b) | Medium | Small (3a) / medium (3b) | **Defer, low urgency.** The breadcrumb (the foundation) already ships; the hole-detector *instruction* already ships. 3a/3b add capability but the failure they close is already instruction-defended. Build when a confabulation actually recurs. |
| **Typed consent ledger** (§2) | High — closes the worst corpus failure (instance-fact recorded as consent) | **Largest** | **Defer until a consent-carrying handoff recurs.** High value but heaviest build, and consent doesn't cross every handoff. Keep the design; trigger the build on the next real destructive/remote grant. |
| **Thesis elevation into PLAN.md** (§4) | Low cost, doctrine continuity | Trivial | **Keep — ride it along** with whatever lands first. |

---

## 7. Maintainer-layer cleanup (no felt-weight impact, but real)

- **PLAN.md duplicates the failure taxonomy** that lives in shipped `handoff-failure-modes.md`
  (PLAN.md ~lines 108–134 vs the shipped 26-mode table). **MERGE:** PLAN.md should point to the
  shipped file as the canonical taxonomy, not re-table it — one source, no drift. Lower priority
  (maintainer-only), but it's a live drift risk.

---

## Keep / Merge / Trim / Cut — summary

| Component | Call | Why |
|---|---|---|
| span-start step 0 (gate + state) | **KEEP, extract python → script** | mechanism belongs in a script, not prose |
| span-start step 1 (inventory/route/body) | **KEEP, TRIM** (battery rulebook → ref) | core work; rulebook is reference |
| span-start step 2 (de-stale) | **KEEP** | tight, high-value, mechanism (24KB check) |
| span-start step 3 (dual-seam) | **KEEP, extract codex template → script** | signature feature; template is mechanism |
| span-start step 4 (debrief/ledger) | **KEEP, MERGE feedback block → shared ref** | dups span-receive |
| span-start step 5 (seal-then-ask) | **KEEP** | load-bearing ordering, well-justified |
| span-receive steps 1–4 | **KEEP** | the orientation gate; high value |
| span-receive step 5 (feedback) | **MERGE feedback block → shared ref** | dups span-start step 4 |
| handoff-fact-inventory | **KEEP** | the 15-category core |
| handoff-failure-modes | **KEEP file, TRIM every-run mandate** | reference, not in-the-moment |
| handoff-action-ledger-template | **KEEP** | template, pulled on demand |
| PLAN.md taxonomy | **MERGE** → point to shipped file | drift risk |
| Wave-3 lite mode | **KEEP design, sequence after trims** | trims may absorb the need |
| Wave-3 transcript / consent ledger | **KEEP designs, defer build** | trigger on real recurrence |

**Net direction:** the hot path can shrink materially (est. span-start ~456 → ~340; receive
trimmed by the merged feedback block) through *extraction and de-duplication alone* — before any
behavior change, before lite mode. That's the cycle thesis honored: weight comes down via
mechanism + structure, not by cutting safety.

---

## What I did NOT do (honest boundaries)

- **Did not implement anything** — per the hard constraint.
- **Line-saving numbers are estimates** (marked), not measured diffs.
- **Did not run a codex adversarial pass** on this eval yet — offered as a strengthening step
  (the dual-seam ethos applied to the eval itself); your call whether to run it before or after
  your read.
- **Did not re-verify the OpenAI-key-revocation claim** (inherited ×2, not load-bearing here).
