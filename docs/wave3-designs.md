# Wave 3 — designs (design-first; each becomes its own implementation PR)

**Status:** designs only. CEO chose **design-first** for Wave 3 (2026-06-09): write the
design + a small feasibility spike, don't full-build — so Waves 1–2 ship fast. Each section
below becomes its own implementation PR later. Nothing here changes runtime behavior yet.

Cross-references: `docs/PLAN.md` (doctrine), `skills/span/handoff-failure-modes.md` (taxonomy),
`docs/wave1-t8-governance-lock.md` (the Wave-1 guardrail pattern these extend).

---

## 1. Transcript-archaeology — receiver looks up answers in the sender's saved conversation

### Problem
The corpus's recurring receiver failure is **confabulation-to-fill-a-hole**: the user
references a decision/grant that no durable store captured ("like we agreed on the auth
flow"), and the receiver, having no record, invents a plausible-but-wrong account rather than
saying "I don't have that." Span's instruction-side answer (Wave 2 T13: "name the hole, treat
user-references-to-unrecorded-events as the hole-detector") tells the receiver to *stop*. This
capability gives it somewhere to *look* instead.

**Decoupled from issue #9.** #9 is the hard problem of *finding the handoff at all* across
worktrees. This is not that: the handoff is already in hand, so it can simply *carry the exact
path to its own source transcript*. No worktree logic.

### Feasibility (spike — already validated)
- Transcripts persist as JSONL at `~/.claude/projects/<slug>/<session-id>.jsonl`, one line per
  event, timestamped. Verified this cycle (5c6e559d….jsonl, 597 lines mid-session).
- The session's own id is in `$CLAUDE_CODE_SESSION_ID` → the breadcrumb is deterministic
  (shipped in Wave 1, step 1.9).
- User-typed turns extract ~50× smaller than the whole file (`jq 'select(.type=="user")'`),
  so a targeted grep returns a few relevant lines, not the transcript.

### Design — three parts, increasing cost
1. **Foundation (SHIPPED in Wave 1):** `span-start` records `SENDER TRANSCRIPT: <abs path>` in
   the body via `$CLAUDE_CODE_SESSION_ID`; writes `unavailable` rather than a guess.
2. **Sender tail-sweep (Wave 3a):** at finalize, before sealing, `span-start` sweeps the last
   N (≈15) minutes of its *own* transcript for late grants/decisions the "the body is already
   done in my head" blind spot drops — the failure where a consent or decision arrives in the
   final messages and never reaches the body. Output: a short "late-arrivals" check folded into
   the READ FIRST / DECIDED sections. Mechanism: `jq` filter on timestamp ≥ (seal_time − N min)
   AND `.type=="user"`, presented to the writer as "did any of these change a routed fact?"
3. **Receiver capability (Wave 3b):** when the user references something not in the records
   (the hole-detector fires), `span-receive` dispatches a **sub-agent** with the breadcrumbed
   transcript path + the specific query, which greps and returns ONLY the relevant lines. The
   receiver then answers from retrieved evidence instead of confabulating.
   - **On-demand, hole-triggered ONLY.** Never routine — routine transcript-reading pulls the
     history back into the very context `/clear` just freed (violates the core principle).
   - Sub-agent gets a *verified* path (the breadcrumb resolved to an existing file) or the
     receiver tells the user "no transcript breadcrumb in this handoff" — never a guessed path
     (the confabulating-sub-agent failure mode).

### Open questions
- Tail-sweep N: fixed 15 min, or since-last-step-completion timestamp (more precise — the state
  file has `last_progress`)? *Lean: since the last sealed step — it's already recorded.*
- Receiver lookup: how to keep retrieved lines from re-polluting context? *Lean: sub-agent
  returns a ≤10-line quoted extract + offsets, never the raw turns.*
- Privacy: transcripts contain everything. The breadcrumb is a local path (never pushed); the
  sub-agent read is local. Document that the breadcrumb must never be copied into a pushed
  artifact.

---

## 2. Typed consent ledger (T6) — consent crosses as a typed record, not a sentence

### Problem
The worst failure in the corpus: a **mechanical block was recorded as the consent *state*** —
an agent treated "the hook didn't stop me" as "the user approved." Consent is the highest-stakes
fact span carries (it gates destructive/remote/global actions), and today it crosses as free
prose, which flattens three things that must stay distinct:
- **who authored the grant** (the user typed it / a machine suggested a sentence the user
  accepted / the user picked an option),
- **whether it's a world-fact or an instance-fact** (a hook's exit code is an instance-fact
  about one run; "the user consented" is a world-fact),
- **whether it's been consumed** and its **scope**.

A naive word-only ledger *amplifies* the bug: it makes a machine-suggested sentence
load-bearing as if it were the human's intent.

### Design — a typed entry, not a paragraph
Each consent crosses the handoff as a structured record:

```yaml
consent:
  grant: "delete the v1-research-corpus remote branch"   # the artifact, named
  authorship: user-typed | machine-suggested-accepted | option-selected
  fact_class: world-fact | instance-fact   # is this about the world, or about one run?
  scope: "origin/archive/v1-research-corpus only"        # what it does and does NOT cover
  consumed: false                                        # set true once acted on
  source_ref: "transcript@<offset>"                      # where the grant actually appears
  expires: <date | on-consume | session>
```

- **`authorship` is load-bearing.** Only `user-typed` (or `option-selected` where the user
  picked) can authorize a destructive/remote/global action. `machine-suggested-accepted` is a
  weaker grade and must be re-confirmed for high-stakes actions — it's exactly the "a machine
  wrote the sentence" trap.
- **`fact_class` blocks the worst failure:** an `instance-fact` (a hook result, a passing
  classifier) can NEVER populate a consent entry. Consent is always a `world-fact` authored by
  the human.
- **`source_ref`** ties the grant to the transcript (capability #1) — the ledger entry is
  auditable, not asserted.
- Integrates with the harness's existing **name-the-artifact** standard: `grant` must name the
  artifact, mirroring the destructive-action classifier and T8's ask-permission rule for global
  config (a grant is named per-edit, not standing).

### Open questions
- Where does it live — a section of the handoff body, or its own `consent-ledger.md`? *Lean:
  body section for the active/unconsumed entries; consumed ones drop off.*
- Interaction with the receiver's categorial probe: a consent entry is a claim too — it gets a
  defended/inherited/unverified classification. An `inherited` unconsumed consent at ×2 must be
  re-confirmed with the user, never acted on.

---

## 3. Posture-aware span (T12) — flex weight to the session's shape

### Problem
The most common user complaint: **span feels heavy for small work.** The full five-step sweep
is right for a 350k-token writing arc; it's overkill for a one-line fix on a quiet solo repo.
One weight for all postures both over-serves small work and (by training "span = heavy") risks
people skipping it when it matters.

### Design — a posture tag that flexes emphasis, not correctness
`span-start` step 0 detects/asks a **posture** (extends the existing writing-vs-maintenance arc
span already names):

| Posture | Signal | What flexes (lighter) | What never flexes |
|---|---|---|---|
| **writing-arc** | long session, many new facts | full sweep (today's default) | — |
| **maintenance** | edits to existing work | skip empty categories fast; focus de-stale | evidence-or-abstention; the seal |
| **dormant-resume** | prior handoff > N days old | **add** a dormancy probe of inherited claims | — |
| **cross-project** | handoff about a different repo than cwd | surface the project mismatch loudly | — |
| **quick-fix** | solo repo, small diff, short session | a **lite path**: body + battery + breadcrumb; skip the dual-seam audit | the seal + a one-line "lite handoff" marker so the receiver knows depth was reduced |

- **The floor is invariant.** Lite mode still seals, still carries evidence, still writes the
  breadcrumb. It drops the *dual-seam audit* (the most expensive step) and fast-skips empty
  inventory categories — never the safety properties.
- **No silent reduction.** A lite handoff says so in its READ FIRST ("lite posture — dual-seam
  audit skipped; depth reduced deliberately"), so the receiver calibrates trust. This is the
  no-silent-caps principle applied to span's own weight.
- **dormant-resume** is the inverse — it *adds* work (probe inherited claims that rot over
  weeks; the corpus had a 21-day-dormant inherited claim that had silently gone stale).

### Open questions
- Detect vs. ask the posture? *Lean: detect a default from signals (session length, diff size,
  dormancy clock from the prior handoff's date), show it, let the user override in one word —
  never a blocking prompt (consistent with the Wave-1 finalize principle).*
- Does lite mode keep Seam B (fresh-context) and drop only Seam A (codex), or drop both? *Lean:
  keep a single fresh-context pass even in lite — it's the irreplaceable half — and drop codex.
  Revisit with data.*

---

## 4. Thesis elevation into `docs/PLAN.md`

Elevate the cycle-2 organizing insight into PLAN.md's guiding philosophy so future cycles
inherit the lens:

> **Instructions have saturated.** Span answered every prior failure with a stronger
> instruction; the evidence (both senders' first drafts committing the exact failure the
> mandate warns against; only the mechanical seam catching it) is that more instruction yields
> diminishing returns. The next gain is **structural enforcement — guardrails, not judgment**:
> prefer a **mechanical** check (hook/redirect) → a **structural** one (a template that can't
> be filled wrong) → an **instruction** (last resort). Every future addition is triaged against
> this ladder, and weighed against net weight (span must not feel heavier for small work).

This is a small PLAN.md edit (one principle + a triage line), bundled with whichever Wave 3
PR lands first, or its own docs PR.

---

## Sequencing
Independent PRs, any order after Waves 1–2:
1. Tail-sweep (3a) — extends the shipped breadcrumb; smallest.
2. Receiver lookup (3b) — depends on 3a's breadcrumb being reliable (it is, Wave 1).
3. Typed consent ledger — larger; integrates with `source_ref` → transcript (3a).
4. Posture-aware span — touches step 0 + the audit step; weigh net-weight carefully.
5. Thesis elevation — trivial; ride along with the first to land.

Each ships with its own codex adversarial review before merge (global workflow).
