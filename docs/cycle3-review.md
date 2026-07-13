# Cycle-3 review — intake, research, decisions, and the 0.5.0 plan

**Date:** 2026-07-02 · **Reviewing:** v0.4.0 (`24b9cdd`) usage 2026-06-09 → 2026-07-01
**Method:** 68-file feedback intake (all files read via structured extraction, fan-out of 68 agents + synthesis), 118-run cost baseline from `tools/span-cost.py`, 12-vein targeted research wave building on the cycle-2 22-discipline corpus.
**Provenance note:** counts below are deterministic (grep/parser) unless marked otherwise; theme content is synthesized from the full corpus. Raw corpus and per-file citations live in the local-only intake report (dev-feedback is never committed).

---

## 1. Trigger status — and the review's own failure

The revised cycle-3 trigger (≥5 v0.4.0 round trips incl. ≥3 non-span, OR pending build change, OR 2026-06-16 backstop) was exceeded on **every leg**: 24 complete v0.4.0 round trips (23 non-span) — ~5× the count threshold — and the backstop passed **16 days** before this review ran.

That drift is itself a finding: the trigger lived in memory files with nothing executing it. Fix adopted this cycle and implemented in Wave B (§5, C7 — not yet live until the 0.5.0 release act): a mechanical review-debt check computed from ground truth (unreviewed-file count + days past backstop) inside span itself, so the state is surfaced every run — a memory entry can be missed; a banner in every span run cannot.

## 2. What the baseline says (defended numbers)

**Corpus:** 68 feedback files; 63 on v0.4.0 stamps; writer-stamp compliance 63/63 on v0.4.0 (the 5 unstamped are all old-build — the 0.4.0 gate works). Project mix (other-project names anonymized): project-C 26, project-B 25, project-D 8, span itself 6, project-E 2, project-F 1 → **91% non-span**, exactly the calibration data the measurement plan asked for. Corpus totals: **312 catches, 123 near-misses** (extraction counts; deduplicated classes in the local intake report).

**Cost (118 runs, parser):** span-start median **15m26s** unattended (p90 33m); span-receive median **4m33s** (p90 19m). The dual-seam audit alone is **median 43% of span-start time (~7m)** — stable across eras, and the single biggest time lever in the system. Era split shows v0.4.0 is not slower than the pre-release build (start median actually −1m).

**Measurement questions (asked at cycle open):**
- *Does feedback record how long span takes?* No — only 10/68 files mention duration, 4/68 effort, never systematically. Self-reports cannot be the cost dataset. The transcript parser is the instrument, and it already recovers per-run and per-step wall-clock.
- *Model?* Yes — writer-model stamps are 100% on v0.4.0 and cross-checkable against the parser's transcript-derived model field. Mid-session `/model` switches strain single-model attribution (2 files); parser fields cover this.
- *Effort?* Recorded nowhere structural. Added in 0.5.0 (front-matter field, "unknown" allowed; parser schema v2 field) — as a comparison covariate, not a time source.
- *Other gaps:* span version per run, start↔receive linkage, per-seam audit yield, catch/near-miss counts — all absent from schema v1; all added in v2 (§5, C4).
- *Deliberately NOT added:* self-reported duration/clock fields. Three independent research veins converge: a model-typed duration is manual time transcription and inherits the fabricated-time pathology (§3, T4). Numbers come from the parser via a join key; the form never carries a clock.

## 3. Top themes from 68 files (frequency × severity)

- **T1 — Action-induced staleness / the stale second copy** (~20 files, most frequent). The session's own actions stale its already-written docs: fresh headers over stale lower halves, "(CURRENT)" index echoes, fixed-the-body-not-the-pointer, audit-fix commits staling the just-written battery. The dual seam catches these; nothing yet detects silent *omission*.
- **T2 — Concurrency collisions in shared scratch paths** (highest severity, unfixed). Concurrent same-machine sessions: a codex audit resolved cwd to the wrong project and returned another project's findings; a stamp token derived from live `git rev-parse` cross-resolved and an audit file in flat `~/.claude/audits/` was clobbered; a fixed `/tmp` stamp path was clobbered mid-audit; 0-byte audit files from double-backgrounding presented a convincing false "exit 0" success. No durable data lost, but audit evidence was destroyed and recovery was luck-dependent. **The corpus's clearest build defect.**
- **T3 — Evidence under-embedding** (~12 files; the dominant finding of the codex measurement pass, and the biggest redundant-work generator: write → audit objects → re-embed as addendum). Root cause identical across files: evidence real in-session but living only in chat; the template under-specifies required evidence.
- **T4 — Fabricated clock times** (2 critical files). Times written from narrative feel; an invented time survived correction in two other stores; the receiver documenting the catch invented two more times. Corpus rule: nothing short of quoting an instrument prevents it.
- **T5 — Green battery ≠ content verification** (~10 files, now well-defended by "does NOT verify" annotations + forced canonical reads — keep).
- **T6 — Consent/authority boundary integrity** (~6 files; graded consent ledger + user-typed quotes are the working defense — keep; "trigger met" must never read as "go").
- **T7 — Seam-A (codex) operational fragility** (~10 files: 0-byte runs, stdin hangs, EPERM false-fails, truncated captures, adjudication overhead).
- **T8 — Seam-A cost/quota conflict** (3 files, severe): the skill mandates a seam that bills a resource one project's owner directed be conserved; agents had to deviate from the skill to honor the user. One user-directed substitution of a Claude fresh-context agent for Seam A ran at comparable quality — the only existing datum for the codex-unavailable path.

**Wins the corpus proves, protected as a do-not-break list:** the dual-seam audit as two differently-fallible mandatory lanes (both never-skip directions observed); route-as-you-go (~15× confirmed: "the cheapest span is the one the session prepared for"); battery discipline (copy-pasteable commands, "does NOT verify" annotations, computed-not-asserted counts, failure-semantics lines); seal checks (the non-empty-file check saved the dual seam twice); parallel seams at zero added wall-clock; the three-layer consultation split + categorial probe; graded consent + ×N relay counters + "oriented-and-awaiting" as a legitimate landing; deferral-with-trigger; blocking-ordered READ FIRST; the codex measurement pass (the only mechanism that reliably catches T3).

## 4. Research wave (12 veins, building on the 22-discipline corpus)

New veins mined: near-miss reporting systems (ASRS/patient safety), signal detection theory, archival science/OAIS, chain-of-custody + audit-trail doctrine, error-control coding (FEC vs ARQ), concurrency control, timestamp integrity (ALCOA+), qualitative analysis at scale, SRE/postmortem ops, graded-safety-tier calibration, measurement-system analysis, and a second unknown-unknowns probe. ~80 mechanisms deduplicated to 20 candidates, scored against the objective function (unattended-time Δ, silent-failure-risk Δ, implementation cost). Full scoring and the 7 cross-discipline conflicts with positions taken: `docs/cycle3-research-digest.md` (sanitized copy).

The wave's sharpest contradictions with current design, all adopted as changes:
1. All span audits are **vouching-directional** (claim→evidence) and structurally cannot detect silent omission — span's most frequent failure class. Fix: a tracing pass at seal (footprint→handoff).
2. **Dual-seam independence is partly illusory** — two LLM seams share blind spots; agreement must never upgrade evidence class.
3. The honest timestamp path (run `date`, retype the output) **retains the fabrication seam** — the shell must write time values into files directly.
4. Procedural guards ("verify non-empty", "vanishingly rare collision") sit where **structural** guards belong — make the bad state unrepresentable instead.
5. Review triggers in memory with no executor = the observed 16-day drift.
6. Embedded copies of world-state facts are themselves the staleness generator — embed only what dies at `/clear`; point-and-re-derive what doesn't.

## 5. Decisions (complexity-ratchet format: every adopt names its cost; every reject names why)

### Adopted into 0.5.0

| # | Change | Time Δ/run | Risk Δ | Cost |
|---|---|---|---|---|
| C1+C2 | **Audit-artifact structural integrity:** per-project run dirs `~/.claude/audits/<slug>/<run-id>/`, run-id from process entropy (never model-chosen, never live `git rev-parse`), stamp passed inside prompts (never a fixed /tmp path), write-tmp→validate→atomic-rename, COMMITTED marker, AUDIT-FOR header/AUDIT-COMPLETE trailer, success = committed artifact (never exit 0), one backgrounding mechanism only | ~0 | removes the entire observed T2 class | S–M |
| C3 | **Seal package:** pre-seal tracing pass (session footprint → handoff: completeness direction, bounded), fixity manifest (shasum+size of referenced files — FIXITY-COMMAND the receiver re-runs + FIXITY-EXPECTED to diff), subsequent-events sweep (`find -newer` the audit stamp) ordered last | +~1m send, −rework | converts T1 staleness + truncation from silent → noticed | S |
| C4 | **Measurement layer (the held 0.5.0 core):** moment-of-event `[SPAN-CATCH]`/`[SPAN-NEARMISS]` transcript markers harvested by the parser; one history row per run incl. clean runs (denominator); fields: caught_by, seam, would, tier, span_version, effort, run_id/link_run_id (start↔receive correlation; a per-seam overlap field was sketched but not shipped); `--check-triggers` mechanical trigger predicates; **immunity rule** (self-disclosed near-misses are diligence, never audit findings); schema v2, additive-only, parser_version field | ~0 | the instrument that unlocks the ~7m/run audit lever safely | S–M |
| C5 | **Instrument-sourced timestamps:** shell appends every time value; ISO+epoch dual format; append-only CORRECTION lines; self-report clock fields removed from templates | ~0 | kills T4 structurally | S |
| C6 | **Feedback front-matter (YAML):** project/role/build/writer/effort/severity/theme-code(+`new:` escape)/near-miss flag/handoff join key — **no clock fields**; narrative body preserved | ~0/run; −hours/cycle | census = grep; SEV1 visible | S |
| C7 | **Mechanical review-debt governor:** NOMINAL/CAUTION/EXHAUSTED banner via `tools/span-cost.py --check-triggers`, invoked by both skills (explicit "unavailable" line on copied installs; thresholds live in the parser); SEV1 feedback streams into the handoff READ FIRST same session, never waits for batch | +sec | fixes the drift class that delayed this review | S–M |
| C8 | **Evidence re-derivability partitioning:** session-only facts → verbatim fenced `[E#]` embeds; world-state facts → check + expected digest (receiver re-derives); `[E#]` tickmarks on defended claims (the "Seam B asks: could you re-perform each check from this file alone?" rubric component was deferred — not in 0.5.0) | **−1–3m send** | shifts, doesn't raise | M |
| C9 | **Response-criterion table + graded findings:** every check/finding class → LOG/SURFACE/ASK/BLOCK; CONFIRMED/SUSPECT/INFO grades; ban bare pass-count headlines; each battery row names its on-fail action; one-resample debounce; documented stop bounds for fix→re-audit loops | −min | ↓ | S |
| C10 | **Pointer-not-copy rule:** one canonical store per fact; other stores hold pointers + last-verified stamps; cross-store verbatim agreement = copy-descent, not corroboration (duplicate-detector script deferred) | −min send | ↓↓ T1 | S |
| C11-lite | **Acceptance line:** handoff carries `ACCEPTANCE: pending`; the receiver rewrites it IN PLACE to `received <shell-dated> …` (never appends a second line — that would leave `pending` greppable); span-start warns (not blocks) on turnover mid-evolution | +sec | issue-#9 orphan class | S |
| C13 | **Tier-budget policy text** (governs any future trim): under/over-triage budgets marked "inherited, not locally validated"; trim rule = ≥20 zero-yield firings AND any attributable under-triage reverts; ~60 clean instrumented runs before claiming validation | 0 now | governs future | S |
| C15 | **Retention header** at creation on handoff bodies (feedback files rely on the reviewed/-archive cycle instead — front-matter has no retention field) | ~0 | ↓ | S |
| C16 | **Seam de-correlation:** deliberately heterogeneous Seam A/B prompts + rubrics; agreement never upgrades evidence class | ~0 | ↓ | S |
| S3 | **Seam-A cost carve-out (T8):** if the cross-model reviewer bills a resource the user directed conserved → substitute a fresh-context Claude adversarial agent for Seam A, document the deviation, offer on-demand codex | ~0 | user-relations severe; keeps a two-lane audit | S |
| S4/S7/S12 | Battery hints pack (stable anchors, baseline+rate, gotchas-in-commands, inline ×N counters); same-day handoff/feedback collision handling; `</content>` wrapper-leak seal grep; correction-propagation rule (grep the old value across every store touched) | ~0 | ↓ | S |

Estimated net per-run time: **≈ 0 or better** (C3 +1m vs C8 −1–3m and C9's triage savings); review-cycle time drops by hours (C6+C7+C12). Silent-failure risk strictly down (three observed classes removed structurally).

### Rejected this cycle (named costs)

- **Self-reported duration/effort-time fields** — manual time transcription; worsens T4. Parser is the sole time instrument.
- **Trimming a seam / lightening the battery now** off the 43% number — no per-seam yield data; that's marker-substitution on the safety constraint. Instrument first (C4), trim under C13 rules at a later cycle with C14's sampling floor as precondition.
- **Seeded canary defects** — M cost + contamination risk; defer until 0.5.0 data shows rubber-stamping.
- **Blind back-translation digest** — +1–2m every run for a failure class the corpus has never exhibited.
- **Cryptographic timestamping/Merkle chains** — wrong threat model (span's adversary is model memory, not an adversarial insider).
- **flock/fcntl locking** — advisory locks die with each Bash process; C1's existence/atomicity patterns suffice.
- **Cron-based history refresh** — a second system that fails silently; C7's piggyback-scan + read-time gate instead.
- **Full OAIS SIP/AIP/DIP artifact split** — M-cost restructure; C8+C10 buy ~80% at S. Revisit if T3 persists.
- **Worktree-aware handoffs (issue #9)** — real, but orthogonal to this cycle's data; deferred with trigger: next multi-worktree work on any span-using project, or cycle-4, whichever first. C11-lite reduces the orphan blast radius meanwhile.

### Deferred to 0.6.0, gated on 0.5.0 data

**Graded triage / light path** (the corpus's biggest potential time win, ~7m+/run): light path by default with objective escalation triggers, VoI-ordered early-exit battery, per-seam sampling. Gated on: C3's manifest shipped + C4 instrumentation accumulating + C14 sampling-floor design + C13's validation floor (~60 instrumented runs). This sequencing is the review's core efficacy-vs-efficiency balance: **the expensive mechanisms stay until the instrument that can safely retire them exists.**

## 6. Review-cycle methodology change (C12 — process, not SKILL text)

From cycle 4 on: front-matter census first (grep, 100% coverage), deep-read only deviants (`new:` theme codes, near-miss flags, SEV1/2, p90 cost outliers) plus a stratified sample to saturation (~12 base + runs of 5 until <5% new themes); computational confirmation of any trend before it's written; forced disposition per suggestion (ship / defer-with-trigger / wont-fix). This cycle's 73-agent full-read fan-out was the right call for an unstructured corpus; the front-matter makes it unnecessary.

## 7. Implementation plan (waves = PRs)

| Wave | Content | Files |
|---|---|---|
| A — safety-structural | C1+C2, C5, S-items (collisions, `</content>` grep, carve-out S3, C16) | `span-start/SKILL.md` step 3 + templates; `span-receive/SKILL.md` step 5 |
| B — measurement | C4 markers + parser schema v2 + `--check-triggers`, C7 governor, C13 policy | both SKILL.md (marker emission, governor line); `tools/span-cost.py`; `docs/` policy |
| C — evidence + seal + form | C3, C8, C9, C6, C10, C11-lite, C15, S4 | `span-start/SKILL.md` steps 1/4/5; `span-receive/SKILL.md` steps 1/3/5; feedback template |
| D — docs + hygiene | this doc, sanitized research digest, CHANGELOG, README, close #8 (shipped in PR #10), defer #9 with trigger | `docs/`, issues |

Each wave: feature branch → codex adversarial review → findings addressed → PR → squash-merge. **Merging ≠ shipping**: the live install stays v0.4.0 until the CEO-gated release act (`git checkout v0.5.0` in the release worktree). The 68-file queue archives to `reviewed/` at the version bump per policy.
