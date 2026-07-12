# 01 — Light-path trim spec (v2 — revised after Sol cross-exam, 2026-07-11)

**DECIDED: adopt as specced, in full (CEO, 2026-07-12)** — the pack-index decision
point 3 ("trim aggressiveness") selected this spec's recommended shape without
weakening: G0–G6 gate, T1–T3, machine-state suspension, randomized validation.

**Objective served:** minimize total unattended wall-clock time subject to not raising
silent-failure risk ([[span-objective-and-measurement]]). Per the ratchet directive
(cycle4-review.md:139-143), every trim carries a cost/risk ledger row and a
**machine-readable** revert mechanism.

v2 changes (Sol findings 2,3,4,5,6,7,11,19,20 — findings file:
`~/.claude/audits/span/0.6.0-design-20260711/sol-cross-exam-findings.md`): gate moved
after the completed inventory; suspension became state the gate reads; seam choice
re-founded on the MEASURED seam×class join + a randomized shadow design (v1's
"drop A, merged rubric re-covers" was refuted — the corpus shows zero A/B class
overlap); T3 re-conditioned on round-1 edits; delta bodies got hash-verified
dereferencing and a chain cap; the validation plan became a within-release
randomized comparison with preregistered rules.

## 1. The data this rests on

| fact | value | basis |
|---|---|---|
| span-start median unattended | 1000.2s | `unattended_s`, n=86 (2026-07-11 digest) |
| span-receive median unattended | 319.6s | n=87 |
| step-3 (dual-seam audit) share | median 42.1% of unattended_s | n=75 complete rows |
| step-1 / step-4 / step-2 / step-5 / step-0 share of step time | 24.8% / 10.5% / 9.0% / 6.2% / 1.9% | per-step medians |
| catch yield by seam | A=67, B=37, probe=11, measurement=10, destale=8, fixity=3, battery=2, report=1 (Σ139) | per-catch `seam` field |
| **seam×class join (computed 2026-07-11, this design session)** | **A: 36/67 stale-family (54%); B: 5/37 (14%); A∩B shared classes: ∅ (zero overlap); A-only classes: 62, B-only: 35** | python over history.jsonl per-catch `seam`+`class` fields, read-only |

Structural conclusions:

- **Step 3 is the cost center (42%) AND the yield engine (75% of catches).** Tier it,
  never cut it.
- **A and B catch disjoint things.** A = staleness/cross-doc consistency; B =
  live-world execution defects (dead pointers, inexecutable commands, governor
  drift). Neither substitutes for the other — v1's merged-rubric claim is withdrawn.
  Any light path that runs fewer seams MUST carry a shadow-audit mechanism to
  measure what it stopped seeing (finding 4: removing a seam removes its own
  detector).
- **span-receive is not a trim target** (320s median; probe+measurement = 21 catches).

**Never-trim list** (taxonomy sole-defense inversion): span-start steps 0, 2,
3(existence), 5; span-receive steps 1, 3, 4, 5; marker emission anywhere (telemetry,
not protection — trimming it blinds the measurement this spec depends on).

## 2. Eligibility gate (v2)

**When evaluated:** at the END of step 1 — after the fact-inventory walk and the
destructive-action precheck are complete, before body-authoring depth is chosen
(finding 2: v1's "step 0/1 boundary" predated the information the gate consumes).

**Enforcement form:** an executable checklist block in the skill (each gate a command
or an explicit yes/no with its evidence named); **any gate that cannot be evaluated
evaluates to FULL** — in the block's code, not in prose.

| # | condition | how checked |
|---|---|---|
| G0 | **no active trim suspension** | `[ ! -s ~/.claude/span-state/trim-suspension.json ]` — see §3.4 |
| G1 | prior handoff for this project has `ACCEPTANCE: received`, was tier FULL **or** ≤1 light since the last FULL | grep prior body header (bodies carry `TIER:` + prior-chain fields from this release) |
| G2 | same project **and same worktree toplevel** as that prior handoff | `git rev-parse --show-toplevel` vs the toplevel RECORDED in the prior body header (new field; not derived from the body's path) |
| G3 | no destructive/irreversible acts, no release/tag/merge-to-main acts | the completed step-1 destructive-action precheck block |
| G4 | ≤5 new-or-changed durable facts routed | count from the completed inventory walk |
| G5 | no SEV1 emitted this session; no unresolved SEV1 inherited | session markers + prior READ FIRST |
| G6 | no concurrency anomaly observed | session observations; doubt → FULL |

**Known circularity, stated:** G4 counts what the model noticed; a session that
missed a fact undercounts and qualifies for the lighter audit (finding 2). Partial
mitigations: the walk itself is never skipped; step 5's tracing pass (sole defense
for failure-mode 28) runs on every tier; and the shadow audits in §3.1 measure
exactly this leak. The circularity is a residual risk the validation plan bounds, not
a solved problem — it is why FULL remains the default on any doubt.

## 3. The trims (light-tier runs only)

### 3.1 T1 — seam tiering with randomized shadow (replaces v1's "drop Seam A")

On light runs, Seam B (fresh-context sub-agent: semantics + live-world + battery)
always runs. Seam A (codex) runs on a **mechanically selected shadow subset**: last
hex digit of the run-id's entropy suffix in `{0..4}` → shadow (≈1/3 of light runs;
deterministic from an already-minted value, not model choice). On shadow runs BOTH
seams run exactly as FULL, and the run is instrumented identically — its purpose is
to measure the A-yield that non-shadow light runs forgo.

- **Non-inferiority condition (preregistered):** the light path may drop the shadow
  (go single-seam unconditionally) only after ≥60 shadowed light runs in which
  seam-A unique findings of severity ≥SEV2 = 0 (rule-of-three: 0/60 bounds the
  per-run rate below ~5% at 95% confidence). Until then the shadow stays. If that
  feels slow, that is the honest price of removing a detector.
- Seam A keeps `-s read-only` + boundary preamble + the 04-security findings schema
  on every tier.
- **Cost honesty:** wall-clock saving on non-shadow light runs = A's
  finding-application rounds + the cases where A is the long pole + quota; the
  magnitude is measured by the §4 comparison, not claimed here.

### 3.2 T2 — delta body with verified chain (v2: finding 11)

The 15-category walk is never skipped; on light runs its prose compresses (grouped
one-line dispositions for untouched categories) and the body carries deltas plus a
**verified pointer** to the prior body:

- The light body header records: `PRIOR-BODY: <abs path> sha256=<full digest>` —
  computed at seal.
- **span-receive change (required, same release):** on a light body, the receiver
  dereferences PRIOR-BODY, re-hashes it, and treats a mismatch exactly like a fixity
  failure (affected inherited claims unverified + `[SPAN-CATCH seam=fixity]`).
- **Chain cap:** a light body may reference a FULL body, or a light body whose own
  referent is FULL (depth ≤2 from FULL). G1 enforces; the next span-start past the
  cap is FULL — the periodic self-contained checkpoint.

Battery-authoring rules and reference-doc reads unchanged.

### 3.3 T3 — second re-audit conditioned on edits (v2: finding 7)

The second re-audit round is REQUIRED — on any tier — whenever round-1 findings
modified any audited artifact; it may be skipped only when round 1 produced no
findings or provably no-op edits (whitespace/typo class, diff shown). v1's flat cap
activated exactly when caused-by-fix defects become possible; this conditions the
cost on the risk source instead of the tier.

### 3.4 Suspension = machine state, not memory (v2: finding 6)

`~/.claude/span-state/trim-suspension.json`. Written by the PARSER when a scan or
recorded review lands a miss record (`class=light-path-miss`, or a shadow run's
seam-A unique SEV≥2 finding): `{"suspended": true, "reason", "evidence_run", "ts"}`.
G0 reads it; while present, every run is FULL. Cleared only by a maintainer
`--record-review` that names the suspension record and the disposition. No
README-line-someone-notices in the loop.

## 4. Validation plan (v2 — findings 5, 19, 20)

- **Design: within-release randomization.** Among gate-ELIGIBLE 0.6.0 runs, tier is
  assigned mechanically (run-id entropy parity): ~half LIGHT, ~half FULL. The
  savings estimate is light-vs-full **among eligible runs, same release** — the
  v1 cross-release comparison is demoted to descriptive context (it confounds
  release changes and self-selection).
- **Safety metric: latent-defect rate from shadow/full audits on light-eligible
  runs** — NOT catch rate (catch rate measures detector output; removing a detector
  lowers it for the wrong reason).
- **Preregistered rules (written into the release, before data):** every attempted
  run counts (aborted/orphaned runs reported, not excluded); inclusion = gate-eligible
  runs on the 0.6.0 line; the light-eligibility rate is DESCRIPTIVE (if it lands
  <30%, that is a finding about the gate, never a reason to loosen G-conditions
  mid-window).
- **Success:** eligible-LIGHT median unattended ≥20% below eligible-FULL median,
  same release; zero suspension events; the §3.1 non-inferiority condition on track.
  Any claim carries "verified @ <commit> on <date>" + arithmetic basis.

## 5. Explicitly not in this spec

Receive-side trims; trimming steps 2/5; marker/telemetry trims; ungated trims;
dropping Seam A without the shadow evidence (§3.1's condition is the only path).
