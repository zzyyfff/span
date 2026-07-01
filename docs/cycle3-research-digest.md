# Cycle-3 research digest — decision-grade synthesis of the 12-vein research wave

Sanitized repo copy (2026-07-02, cycle-3). Derived from the 12-vein research wave; the
raw gem notes and the feedback corpus they cite are local-only and never committed.
Scores are reasoned judgments against the 118-run cost baseline and the 68-file corpus,
not measurements — provenance: synthesis, not instrument.

Objective function applied throughout: minimize total unattended wall-clock time
subject to NOT raising silent-failure risk (silent+unrecoverable ≫ noticed-recoverable
≫ routine overhead). Complexity-ratchet rule honored: every ADOPT names its cost;
every REJECT names why.

---

## 1. Deduplicated candidate list

The 12 notes contain ~80 mechanisms; they collapse into 20 distinct candidates.
Convergence count (how many independent veins derived the same mechanism) is noted —
it is the strongest quality signal in this corpus, since the veins were researched
independently.

Legend — TimeΔ: per-run unattended time (+ costs, − saves; /cycle = at review cycle
only). RiskΔ: silent-failure-risk change (↓ small, ↓↓ material, ↓↓↓ removes an
observed class). Cost: implementation S/M/L. Conv: number of veins converging.

| # | Candidate (merged from) | TimeΔ | RiskΔ | Cost | Themes | Conv | Verdict |
|---|---|---|---|---|---|---|---|
| C1 | Audit-artifact structural integrity: per-project run dirs + unforgeable stamp ($$+urandom or uuidgen) + write-tmp→validate→atomic-rename + COMMITTED marker + AUDIT-FOR header/AUDIT-COMPLETE trailer + success=committed-artifact-never-exit-0 + noclobber (concurrency M1–M4,M6; error-control M2; custody M4; graded-tiers M6) | ~0 | ↓↓↓ | S–M | T2,T5 | 4 | **ADOPT — top-5 #1** |
| C2 | Handoff correlation ID threaded through all artifacts + parser field (measurement M1; near-miss M5 id scheme) | ~0 | ↓↓ | S | T2,T5 | 2 | **ADOPT — fold into C1+C4** |
| C3 | Seal package: pre-seal TRACING pass (footprint → handoff, completeness direction) + subsequent-events sweep (`find -newer` audit stamp) + fixity manifest (shasum+size+mtime per referenced file, re-validated at receive) (custody M1,M2,M6; archival M2; error-control M3) | +~1m send, −rework | ↓↓↓ | S | T1,T2,T3 | 3 | **ADOPT — top-5 #3** |
| C4 | 0.5.0 measurement layer: moment-of-event `[SPAN-CATCH seam=A\|B ...]`/`[SPAN-NEARMISS ...]` transcript markers harvested by span-cost.py; one history line per run incl. empty (denominator); fields caught_by / would_have_been / seam / overlap (capture–recapture) / tier / audit_yield; `--check-triggers` mechanical trigger predicates; immunity rule (self-disclosed near-misses = diligence, never findings); schema v2 additive-only + parser_version + no-ts drift ratio (measurement M2,M3,M4,M6,M8; near-miss M1,M2,M3,M4,M5; unknown-unknowns #1; graded-tiers M1,M2; qualitative M2) | ~0 | measurement enabler; unlocks the ~7m/run audit lever | S–M | T5,T6 | 6 | **ADOPT — top-5 #2** |
| C5 | Instrument-sourced timestamps: shell appends every time value (no model retype), ISO+epoch dual format, witness-named times, deterministic plausibility lint (window/monotonic/mtime), append-only CORRECTION lines, DROP self-report duration/clock fields from templates (timestamp M1–M6; archival M3; custody M3; error-control M6; near-miss M7; unknown-unknowns #5; postmortem M5) | ~0 | ↓↓ | S | T4,T5 | 7 | **ADOPT — top-5 #4** |
| C6 | Hybrid feedback form: YAML front-matter (severity SEV1–3, theme code from versioned codebook + mandatory `new:` escape, near-miss flag, handoff_token join key; NO clock/duration fields) + SEV1 streaming triage (surfaces in READ FIRST same session, never waits for batch) (qualitative M1,M4,M7; postmortem M1,M2,M6; near-miss M4) | ~0/run; −hrs/cycle | ↓↓ | S | T5,T6 | 3 | **ADOPT — top-5 #5 (with C7)** |
| C7 | Mechanical review-debt governor: NOMINAL/CAUTION/EXHAUSTED banner computed from ground truth (`ls` unreviewed count + days past backstop) inside span-start/receive; EXHAUSTED forbids "everything nominal"; freshness = piggyback scan-at-write + read-time gate, never cron (postmortem M4; measurement M5; near-miss M5) | +sec | ↓↓ | S–M | T6 | 3 | **ADOPT — top-5 #5 (with C6)** |
| C8 | Evidence policy: re-derivability partitioning (session-only facts → verbatim `[E#]` fenced embeds; world-state facts → check+expected-digest, receiver re-derives) + `[E#]` tickmark pointers on defended claims (lintable) + Seam B gets the ISA-230 question ("from this file alone, could you re-perform each check?") + designated-community line (error-control M1,M5; custody M5,M7; archival M1) | −1–3m send | ~0 (shifts, doesn't raise) | M | T3,T1 | 3 | **ADOPT — first alternate (#6); the T3 position, see conflicts** |
| C9 | Response-criterion table (every check/finding class → LOG/SURFACE/ASK/BLOCK) + graded findings (CONFIRMED-DIVERGENCE/SUSPECT/INFO) + ban bare pass-count headlines ("9/9") + every battery check names its on-fail action + one-resample debounce on marginal anomalies + documented stop bounds for the fix→re-audit loop (signal-detection M1,M2,M3.2,M4,M5,M6) | −min (polish loop, triage) | ↓ | S | T2,T3,T6 | 1 (+T8 precedent) | **ADOPT — second alternate (#7); cheap prose** |
| C10 | Pointer-not-copy register rule: one canonical store per fact category, other stores hold pointers + last-verified stamps; near-verbatim duplicates across stores = copy-descent evidence, not corroboration; archival-bond header (aggregation/predecessor/successor) in each file (unknown-unknowns #4,#8; archival M6; error-control AP2) | −min send | ↓↓ | S rule / M detector | T1 | 3 | **ADOPT rule + bond header; DEFER the duplicate-detector script** |
| C11 | Acceptance record: handoff machine-readably UNRELIEVED until receive battery passes and appends acceptance line; span-start warns (not blocks) on turnover mid-evolution (uncommitted work, in-flight ledger items); receiver corrections pass approves debrief "as corrected" (unknown-unknowns #2,#3) | +sec | ↓↓ (issue-#9 class) | S–M | T1 | 2 | **ADOPT lite (acceptance line + warn); skip full DRAFT/APPROVED ceremony** |
| C12 | Review-cycle methodology: front-matter census first (grep, 100%), deep-read only deviants (`new:` codes, near-misses, p90 outliers) + stratified saturation stopping (~12 base, runs of 5, <5% new themes), computational confirm of trends before writing them; codex ICR spot-check ~15% per cycle; forced dispositions ship/defer-with-trigger/wont-fix (qualitative M3,M5,M6; postmortem M3; archival M7; near-miss M6) | −50–80% of cycle reading | ↓ (defensible counts) | S–M | T6 | 4 | **ADOPT — cycle-level doc, not SKILL text** |
| C13 | Graded-tier budgets + calibration: UT≤5%/OT≤35% budgets stated but marked "inherited, not locally validated"; trim rule = ≥20 zero-yield firings AND any attributable under-triage reverts; rule-of-three (~60 clean instrumented runs before claiming validation); every SKILL change forces threshold re-review (graded-tiers M3,M5,M7) | 0 now | governs future trims | S | T6 | 2 | **ADOPT as policy text; feeds ratchet governor** |
| C14 | Sampling floor: full dual-seam on random ~10% of light-path runs (deterministic hash), logged tier=light-sampled (graded-tiers M4) | +42s/run amortized when light path exists | ↓↓ (only unbiased UT estimator) | S | T6 | 1 | **ADOPT-CONDITIONAL — ships with/when a light path ships; design gap noted now** |
| C15 | Retention header at creation + scheduled disposition pass (tombstone superseded bodies) (archival M4; near-miss M6) | ~0/run; −cycle | ↓ | S header / M pass | T6,T1 | 2 | **ADOPT header; disposition folds into C12** |
| C16 | Seam de-correlation: deliberately heterogeneous Seam A/B prompts + rubrics; agreement never upgrades evidence class (unknown-unknowns #1 caveat,#7; measurement AP7) | ~0 | ↓ | S | T5 | 2 | **ADOPT — one design rule in audit prompts** |
| C17 | Seeded canary defects / known-reference trials (measurement M7; signal-detection M3.3) | +M per use, contamination risk | measures audit miss rate | M | T5 | 2 | **REJECT this cycle — defer until 0.5.0 data shows rubber-stamping** |
| C18 | Blind back-translation intent digest (sender digest vs receiver's blind reconstruction, diffed) (unknown-unknowns #6) | +1–2m EVERY run | ↓? (class not yet observed in corpus) | M | T3 | 1 | **REJECT this cycle — pay-every-run for an unobserved failure class** |
| C19 | Cryptographic TSA / tamper-evident logs / Merkle chains / blockchain anchoring (timestamp AP4; custody anti-pattern) | + | ~0 marginal | L | T4 | 2 (both as anti-pattern) | **REJECT — adversarial-insider tooling; span's adversary is model memory** |
| C20 | flock/fcntl or any lock-based serialization (concurrency M5) | + | 0 (broken by design here) | M | T2 | 1 | **REJECT — advisory locks die with each Bash process; existence-locks only, and YAGNI until same-worktree collision observed** |

Also explicitly rejected (no candidate number needed):
- **Self-reported duration/effort-time fields in feedback templates** — the "obvious T5 fix." Three veins independently reject it (qualitative M2, timestamp M6, measurement AP2): a model-typed duration is manual time transcription and inherits every T4 pathology. Parser is the sole time instrument; form carries the join key.
- **Dropping/trimming a dual-seam NOW off the 43% number** — no per-seam yield data exists; the 118-run baseline prices the audit but validates nothing about trims (graded-tiers M7: marker-substitution). Instrument first (C4), trim at a later cycle under C13's rules.
- **Cron-based history refresh** — a scheduler is a second system that fails silently on a sleeping machine (measurement AP6). C7's piggyback+gate supersedes.
- **Full OAIS SIP/AIP/DIP two-artifact split** (archival M5) — M-cost restructure; C8's `[E#]` blocks + C10's pointers buy ~80% of the benefit at S. Revisit if T3 persists post-C8.
- **Mega-taxonomy / form-field accretion** — every field needs a named consumer; closed small taxonomy + `new:` escape only (near-miss AP3, qualitative AP7).
- **Benford/digit-forensics screening as primary T4 defense** — invalid at small N (unknown-unknowns AP5); C5's structural fix supersedes; keep only the trivial round-number flag if free.

---

## 2. Conflicts between disciplines — and positions taken

**Conflict 1: Embed everything (audit/archival "stand-alone evidence") vs embedded copies rot (coding theory) vs sufficiency/sampling (ISA 500).**
Custody and archival veins push toward heavier evidence embedding (T3 fix); error-control proves embedded world-state copies ARE the T1 generator, and audit doctrine caps embedding at load-bearing sufficiency. POSITION: C8's partition resolves it — this is not a compromise but the correct synthesis: embedding is mandatory exactly where ground truth dies at /clear (session-only facts), and contraindicated where ground truth survives (world-state → check+digest). "Embed more" and "embed less" were both right about different fact classes.

**Conflict 2: More verification (fixity, manifests, batteries) vs alarm fatigue / maximal-verification anti-pattern (SDT, ISA-18.2, NDSA).**
Archival/custody add checks; SDT and NDSA warn that unread checks and hair-trigger alarms CREATE silent failures. POSITION: add checks only at transfer boundaries (seal, receive), make them deterministic shell checks (never additions to the 43% LLM audit block — timestamp AP5), and require every check to name its on-fail action (C9). Cheap mechanical verification at seams: yes. More always-on LLM auditing: no.

**Conflict 3: Mandatory dual-seam every run vs SPRT/fixed-sample critique vs graded-tier conservatism.**
SDT says fixed-sample is dominated; graded-tiers says never cut on cost alone and demands budgets + sampling floors; measurement says two always-agreeing appraisers = one appraisal at double cost. POSITION: all three agree on SEQUENCING — no trim this cycle; ship C4 instrumentation (per-seam yield, overlap, tier fields) now; adopt C13's asymmetric budgets and trim rules as the standing policy; C14's sampling floor is a precondition of any future light path. The 7m/run saving is real but only reachable through the instrument.

**Conflict 4: Structured fields vs narrative preservation.**
Postmortem-ops wants duration in front matter; qualitative/timestamp veins ban self-reported times; qualitative also warns pure structuralization destroys the corpus's highest-value signal. POSITION: hybrid form (C6) with identity/severity/join-key fields ONLY; numbers come from the parser via the join key; narrative body preserved; gap-prompts capped at ~6 with per-cycle retirement. Postmortem-ops' duration field is specifically rejected.

**Conflict 5: Near-miss log as separate JSONL file (near-miss vein) vs transcript markers harvested by parser (measurement vein).**
Two different capture mechanisms for the same 0.5.0 instrument. POSITION: transcript markers win as the capture channel — harness-timestamped (immune to T4 by construction), zero new files, moment-of-event (immune to recall bias). The parser writes counts + raw lines into history.jsonl rows; review-cycle dispositions append by nm-id. Near-miss vein's schema fields (caught_by, would_have_been, alert flag, immunity rule, denominator line) all survive — only its standalone-file mechanism is superseded. Keep parser evolution decoupled via schema v2 rules (C4).

**Conflict 6: Dual-seam-clean as strong evidence (current design) vs correlated-LLM blind spots (capture–recapture caveat, Krippendorff, stemmatics).**
Three veins independently: agreement ≠ validity; both seams are LLMs with shared blind spots; identical claims across stores are copy-descent, not corroboration. POSITION: adopt C16 (de-correlate seam prompts; agreement never upgrades evidence class) and treat capture–recapture residual estimates as lower bounds. This weakens a comfort the current design leans on — deliberately.

**Conflict 7: ID scheme — nm-ids / $$+urandom stamps / uuidgen handoff_id.**
Three notes propose three identifier schemes. POSITION: ONE correlation ID per handoff (uuidgen or stamp+$$+urandom — entropy from process identity, never model-chosen words), threaded through run dirs, debriefs, feedback front matter, and parser rows. nm-ids derive from it. Do not ship two ID schemes.

---

## 3. Top-5 by objective-function return

1. **C1 — Audit-artifact structural integrity** (T2; ~0 time; ↓↓↓ risk; S–M). Four veins converge on making the bad state unrepresentable: run-dir namespaces, atomic rename, COMMITTED marker, AUDIT-FOR/COMPLETE framing, artifact-not-exit-code. Kills every observed T2 incident class (wrong-project audit, 0-byte false success, stamp clobber) structurally; uncommitted dirs double as free near-miss records. Replaces load-bearing procedural guards ("verify NON-EMPTY") that the corpus shows get skipped under load.

2. **C4 — 0.5.0 measurement layer** (T5/T6; ~0 time; enabler; S–M). Six veins converge. Moment-of-event markers + denominator + caught_by/seam/overlap fields turn span's catches into the safety instrument the objective's constraint term requires — and are the only path to safely touching the ~7m/run dual-seam block (the single biggest time lever in the system). Includes the immunity rule, without which the instrument silently poisons itself.

3. **C3 — Seal package: tracing + subsequent-events sweep + fixity manifest** (T1/T2/T3; +~1m send; ↓↓↓ risk; S). Attacks the corpus's #1 theme (T1) AND the only mechanism in the entire wave that detects silent OMISSION (tracing direction — vouching-only audits structurally cannot see it). Converts action-induced staleness and truncation from silent to noticed-at-receive.

4. **C5 — Instrument-sourced timestamps** (T4/T5; ~0 time; ↓↓ risk; S). Seven veins converge — the most convergent finding of the wave. The shell writes every time value; the current honest path (run `date`, retype) still contains the fabrication seam and must be superseded, not reinforced. Append-only corrections preserve the near-miss signal the 0.5.0 log needs.

5. **C6+C7 — Feedback front-matter + SEV1 streaming + mechanical debt governor** (T6/T5; ~0/run, −hours/cycle; ↓↓ risk; S–M). Fixes the review cycle that generated this cycle's own pathology (68 files, 22 days, 16-day backstop drift): SEV1 catches never wait for batch; triggers computed from ground truth instead of memory; census becomes a grep. C12's saturation methodology rides on top at cycle level.

**Next in line (adopt if budget allows):** C8 (evidence partitioning — the only candidate that directly SAVES per-run sender time), C9 (criterion table — cheap prose, generalizes the T8 lesson), C10 rule + C11 lite + C13 policy text + C15 header + C16 (all S, all one-paragraph adds).

---

## 4. Consolidated contradiction-with-current-design findings

1. All span audits are vouching-directional (claim→evidence); this direction structurally cannot detect silent omission — span's top failure class (custody). C3's tracing pass is the fix.
2. Dual-seam independence is assumed but false — correlated LLM blind spots; "both seams clean" is weaker evidence than treated (unknown-unknowns, measurement). C16.
3. Both-seams-every-run is a fixed-sample test whose value is asserted, not measured (SDT, measurement, graded-tiers). C4 instruments it; C13 governs future trims.
4. The current honest timestamp path (model runs `date`, retypes output) retains the fabrication seam (timestamp). C5 supersedes it.
5. "Verify NON-EMPTY" / "do NOT read until codex exits" / "vanishingly rare" same-second collisions — procedural guards where structural ones exist; the collision is silent, so rarity is the wrong frame (concurrency). C1.
6. The flat 9-check battery every receive is the maximal-continuous-verification anti-pattern (archival); tiering is correct but GATED on C3's manifest + C4's instrumentation + C14's sampling floor — not this cycle.
7. "Embed the evidence" as unbounded duty conflicts with the time objective for re-derivable claims; embedded world-state copies are the T1 generator (error-control, custody). C8.
8. Adding duration/effort self-report fields (the obvious T5 fix) would make T4 worse (three veins). Rejected.
9. Review triggers living in memory files with nothing executing them = the observed 16-day drift (postmortem). C7.
10. Multi-store fact restating IS the deeds-recording failure that generates T1; cross-store agreement is copy-descent, not corroboration (unknown-unknowns). C10.
11. No immunity rule exists: an audit that dings self-reported near-misses trains non-disclosure and silently poisons every trim decision (near-miss). Folded into C4.
12. "Battery 9/9" pass-count headlines are unread markers under low prevalence; each row must quote the discriminating observation (SDT). C9.
13. The action ledger's end-of-session reconstruction is the lowest reliability class (ALCOA); label reconstructed rows, capture free contemporaneous data at event time (custody). Partially addressed by C4 markers + C5.
14. Binary "audit ran" accounting overstates safety — audit happened ≠ audit worked (graded-tiers M6). C1's COMMITTED/acceptance predicate + C4's effectiveness fields.
15. No sampling floor exists for any light path — under-triage would be detected exactly when a silent failure ships, the class the objective forbids (graded-tiers). C14, conditional.
