# Span — cross-discipline research findings (foundation for the re-evaluation)

**Status:** research complete, durable, verified. PROPOSAL input only — nothing implemented.
**Produced:** 2026-06-09, adaptive two-layer fan-out across 22 disciplines (5 thin / 17 deepened),
each deepened discipline self-persisted to `~/.claude/audits/disc-research/deep-NN.json`; raw
synthesis at `~/.claude/audits/disc-research/cross-discipline-report.json`; recovered query
work-list at `~/.claude/audits/2026-06-09-lost-deep-queries.json`.
**Why this exists:** the original eval "measured the wrong thing" (line count). This pass borrows
the frameworks fields with life-or-death stakes already validated, to re-found the evaluation on
the real objective: **minimize TIME subject to not raising the probability of silent/unrecoverable
failure.**

---

## The 7 cross-field convergences (multiple independent disciplines → highest confidence)

1. **Receiver closed-loop read-back is the single load-bearing defense — and it's nearly free.**
   (healthcare I-PASS, aviation readback, military, HRO, knowledge-mgmt, control theory, +1)
   The receiver must *restate* inherited state in its own words and confirm each load-bearing fact
   against a fresh source — not against the sender's claim, not against silence. I-PASS's
   receiver-synthesis: **−23% errors, −30% adverse events, with ZERO added handoff time**, benefit
   sustained at only ~60% compliance. → span-receive's deliverable must be a true, durably-recorded
   read-back. *Exempt from all trimming.*

2. **Correctness can only be guaranteed at the receiver (end-to-end argument).**
   (software silent-corruption, information theory, control theory, distributed systems, +2)
   The writer's self-checks are *performance optimizations*, never guarantees; the receiver must
   **re-derive** world-state from primary sources and **diff** against the body. → This *dissolves*
   the safety-vs-bloat tension: make the writer-side path cheap *without guilt*, because the
   guarantee lives at the consuming endpoint.

3. **Match rigor to STAKES (reversibility), not task size.** (15 of 22 fields)
   The right axis is "could this silently, irreversibly corrupt later work?" — not "how big is the
   work." Run a tiered protocol; reserve the heavy machinery for irreversible/silent-corruption-
   possible cases. → **This is the near-unanimous, principled cure for "feels heavy for small
   work,"** and it lowers time *without* raising silent-failure risk (small/reversible work has
   little to corrupt).

4. **Uniform heaviness is itself a safety regression.** (15 fields)
   Bloat/over-alarming → desensitization, rubber-stamping, and outright abandonment — which
   re-opens the exact silent failure the process was for. More process is *not* monotonically safer.
   (WHO surgical checklist: 92–98% compliance with **zero** mortality benefit when it became
   ritual.) → Validates the existing T8 "ask, don't block" direction; keep hard stops rare and
   high-value.

5. **Provenance + evidence on every claim, or honest abstention.** (7+ fields independently
   re-derived span's *existing* rule — OAIS Fixity+Provenance, TRAC cite-don't-assert, end-to-end,
   orphan-detection.) → Harden span's evidence-or-abstention from a convention into a *structural
   lint*: a claim without provenance can't be written; an unverifiable claim is downgraded to
   UNVERIFIED, never promoted to fact.

6. **Independence is what makes a second check worth its cost.** (distributed systems, reliability/
   common-cause, LOPA, aviation, +2) Two checks that share a failure mode (same model, same prose)
   are *one layer at double cost*. → Protect the dual-seam audit, but engineer the seams apart:
   **Seam A checks the body against the WORLD** (runs commands), **Seam B checks the body against
   ITSELF** (contradictions, untagged claims). Never count writer self-review as a real second layer.

7. **Interruption is THE silent-omission vector — and span runs exactly when context is vanishing.**
   (aviation prospective-memory, checklist ledgers, write-ahead logging, ETTO graceful degradation,
   control theory) → Flush-and-confirm durable facts *before* signaling "safe to /clear"; persist a
   step-completion ledger so an interrupted run resumes instead of being treated as complete; on
   saturation drop to a marked minimal-core and **fail loud-and-partial, never silent-and-complete-
   looking**; make receive idempotent.

---

## The decision framework (how to choose safe-vs-light, grounded in VoI / ALARP / ETTO)

- **Tier each fact by consequence (Value of Information):** A = silent-and-unrecoverable-if-wrong;
  B = noticed-and-recoverable; C = no downstream consequence. When unsure A vs B → **classify A**
  (our own usage-prediction is uncertain; give severity the benefit of the doubt).
- **Triage by reversibility as span's FIRST action**, into three ALARP regions:
  - *broadly-acceptable* (read-only / trivially reversible / no Class-A facts) → one-line breadcrumb,
    **STOP** (doing more is "tampering," per SPC);
  - *tolerable* (normal work) → **light tier**: route facts + de-stale index + provenance stamps +
    a contingency line + receiver read-back — **skip the dual-seam audit**;
  - *intolerable-to-skip* (an objective trigger fires) → **full protocol + dual-seam**.
  Triggers are **objective world-state signals** (canonical doc touched, deploy/verify command
  changed, branch/main changed, secrets/auth, uncommitted/destructive state, near context limit,
  prior handoff unverified) — *never* the agent's felt sense of "small."
- **Per-defense keep/trim = ALARP gross-disproportion test in TIME units:** keep a defense while its
  time cost is within a severity-scaled factor of the silent-failure risk it removes — ~1–2× for
  routine/Class-C overhead (cut if over), ~10×→∞ for any Class-A silent-corruption guard
  (effectively un-cuttable). Record the factor in each trim decision; an unrecorded skip is itself
  the violation.
- **Two permanent exemptions from trimming:** the receiver read-back (free + sole silent-failure
  catch) and the *genuinely independent* dual-seam audit (where the risk reduction actually accrues).
- **Sequence the receive battery by value-per-second** (catastrophe-discriminating checks first),
  early-exit when state is confirmed consistent — but **semi-myopically** (1–3-check lookahead, not
  greedy), because silent corruptions are exactly where no single check screams but the combination
  does. A time-cap is then safe (it only drops low-value depth).
- **On any mismatch: CONTAIN before diagnose** — halt, don't build on the suspect fact, re-derive,
  abstain/escalate. Detection without halting is worthless.
- **Anti-drift instrumentation:** a lightweight, non-punitive skip/erosion counter + cross-handoff
  cumulative-drift signal, so normalization-of-deviance trips an alarm before it bites.

---

## Top golden nuggets (ranked by impact-per-effort)

1. **True closed-loop read-back, durably recorded** (low effort, highest impact) — restate goal +
   state + next action + the single riskiest item, each tied to *pasted actual values* (real SHA,
   branch, path), in the handoff artifact. Forbid bare "verified"/"looks correct."
2. **Reversibility/stakes triage as step 1** (medium effort) — the tiering above; the direct cure
   for "feels heavy."
3. **Anchor correctness at the receiver; reframe writer checks as optimizations** (low-med) — mostly
   a wording change ("recompute and compare," not "read and believe") that licenses aggressive
   writer-side trimming safely.
4. **Engineer the dual-seam for low coupling** (low-med) — world-vs-self charter; net-positive
   either way (if the seams turn out correlated, drop one and save time).
5. **Verification battery as a poka-yoke interlock** (low-med) — can't report "oriented" until the
   battery ran this session and its output is quoted; one check per fact so the failure *pattern*
   names the stale fact.
6. **Contingency + one-word fragility tag** (low) — "stable / watcher / unstable" predicted
   deterioration (OR 2.6) in medicine for one word of cost; carry the *why*, not just the what.
7. **VoI-sequenced early-exit battery** (medium) — saves time on the clean case, closes the
   silent-failure path via lookahead.
8. **Provenance lint + UNVERIFIED fail-safe as hard gates** (low) — harden the existing rule that
   7+ fields independently re-derived.

---

## Anti-patterns (what NOT to do — the bloat side, empirically)

Uniform heaviness regardless of stakes · **read-back/completion theater** (passable in <3s without
processing content) · silence-as-confirmation · self-verification counted as a real second layer ·
marker-substitution · letting a silently-wrong fact pass instead of marking it UNVERIFIED · greedy
early-exit · detection-without-halting · **symmetric trimming under asymmetric loss** (cutting a
Class-A guard to save the same time as a Class-C check) · bloat-by-accretion past ALARP ·
in-context-only progress tracking · brittle-at-saturation (truncating into a complete-looking
handoff) · normalization-of-deviance as all-clear · orphaned rationale (dropping the why) ·
stale-doc trust collapse.

---

## Disciplines we didn't know to ask for (surfaced by the meta-agent)

- **Archival science / OAIS & TRAC** — "Independently Understandable" as span-receive's headline
  pass/fail; a principled writer STOP condition; Fixity+Provenance validates span's evidence rule;
  cite-don't-assert as the dual-seam template.
- **Signal detection theory** — turns "be more sensitive to silent failure" into a tunable
  threshold, and formally says accept *more* false alarms on the silent-failure axis (capped by
  alarm fatigue).
- **Error-control coding (FEC vs ARQ, fountain codes)** — /clear is a one-way channel (no
  retransmit) → up-front writer redundancy, but *bounded* (small over-provisioning self-corrects;
  beyond that, redundancy buys nothing).
- **Git merge-conflict semantics** — a battle-tested model that *refuses to silently auto-resolve*
  divergent state and forces attention — directly applicable to receive-side reconciliation.
- Also: chain-of-custody (most broken chains are mundane documentation gaps at transfer points →
  make the durable-write hard to skip) and crypto hash-chaining (tamper-evident handoff ledger).

---

## Open questions that gate the next step (several need YOUR real experience / measurement)

1. **What is span's actual observed silent-failure / near-miss rate** in the local dev-feedback
   corpus? Every threshold above should be calibrated against real history, not intuition. *Biggest
   measurement gap.*
2. **Owner's real experience (the eval's hard constraint):** which specific steps do *you* find
   heavy on small work, and on which sessions do you skip span entirely? The whole tiering design
   rests on assumptions about your usage that may be wrong — validate before implementing.
3. **Does the current dual-seam audit actually have low coupling,** or do both seams read the same
   body? Determines whether the second seam is a real layer or theater at double cost.
4. **Felt-time breakdown per step** (value-stream map) — is heaviness concentrated (trim those) or
   uniform (don't shave safety with waste)?
5. **Non-actionable dismissal rate of span's prompts** — climbing toward the desensitization zone?
6. **Is the read-back already decaying into "looks correct" theater?** (Synthesis is the first
   element silently dropped in the fidelity literature.)
