# Cycle-4 prep brief

**Written:** 2026-07-02, immediately after v0.5.1 shipped (same-day: two dogfoods → PR #21
→ tag `v0.5.1` live). **Purpose:** per the cycle-3 forward plan (`docs/cycle3-review.md`,
memory `span-cycle3-review-record`), assemble the calibration snapshot, per-seam yield
questions, light-path trigger candidates, and open design questions **now**, so the
cycle-4 review window spends on judgment, not preparation. This brief prepares cycle-4;
it decides nothing. Cycle-4 itself fires on the `--check-triggers` governor
(CAUTION ≥20 files or ≥14 days; EXHAUSTED ≥40 or ≥30 days).

Evidence convention: every number below is from a named instrument run on 2026-07-02;
nothing is self-estimated. Re-derive rather than trust: sources are named inline —
recompute from `tools/span-cost.py` + the history file rather than quoting this snapshot.

---

## 1. Calibration snapshot (history.jsonl @ 122 rows, 2026-07-02)

Source: `~/.claude/span-measurements/history.jsonl` after
`tools/span-cost.py --scan ~/.claude/projects --append-history …` (122 runs in 71 of
450 readable transcripts; medians via python statistics over the rows).

| metric | span-start (n=61) | span-receive (n=61) |
|---|---|---|
| wall-clock median | 17m51s | 5m06s |
| unattended median | 15m25s | 4m39s |
| output-tokens median | 37,920 | 10,089 |

Per model (unattended median; **small n on non-Opus tiers — read as hypothesis, not fact**):

| model | span-start | span-receive |
|---|---|---|
| opus-4-8 | 14m57s (n=47) | 4m57s (n=49) |
| fable-5 | 18m04s (n=9) | 3m45s (n=12) |
| opus-4-7 | 17m11s (n=5) | — |

Usage spread (by project slug, all-era): project-B 40, project-C 28, project-D 21, span 18,
other 15 — the non-span majority that the objective memo requires for weighting holds.
Run rate since v0.4.0 (2026-06-09 → 2026-07-02, 23 days): 89 runs ≈ **3.9/day** when
the machine is active. Prior-era headline for continuity: dual-seam audit ≈ 43% of
span-start unattended time (cycle-3 figure, v1 rows; re-derive per-seam in cycle-4 —
see §3).

## 2. Instrument-integrity findings (day-one v2 data — fix BEFORE trusting yield numbers)

The v0.5.0 marker schema (parser v2) has exactly **4 instrumented rows** — all
2026-07-02, all span-project (the two dogfoods). Day one already exposed two defects
in the instrument itself:

1. **Run-id correlation loss, 3 of 4 rows.** Three rows carry the literal string
   `$_RUN` as `run_id` — the writers emitted `[SPAN-META]`/`[SPAN-CATCH]` markers
   single-quoted without pasting the minted id (the exact failure the skill text warns
   about), and **the parser accepted `$_RUN` silently** instead of warning. Effect:
   `links=` sender↔receiver correlation is unusable for those rows (damage bounded:
   rows still carry `session_id` + window, so identity is recoverable, but not by the
   field built for it). Candidate fixes for cycle-4 (or an 0.5.x patch): (a) parser
   warns on `run=$_RUN` / `run=` empty / non-matching run-id shape; (b) skill-text
   emphasis is evidently insufficient alone — consider having step 0/3 emit the META
   marker in the SAME shell call that mints `_RUN` (already the template) AND making
   every later marker echo start from a `grep SPAN-META` recall of the pasted id.
2. **Post-window markers are silently dropped.** A `[SPAN-CATCH seam=measurement …]`
   emitted this session AFTER the receive window closed (the measurement pass ran
   post-orientation, after a human prompt) is absent from that run's row
   (`catch_count=0` despite an emitted, well-formed catch in the same session).
   The parser's window rule (run ends at the next genuine human prompt) is correct
   for COST; it silently under-counts CATCHES. Cycle-4 question: should catch/near-miss
   attribution use a wider window (same-session, same run-id) than cost attribution?
   The run-id in the marker makes this trivially joinable — **if** finding 1 is fixed.

Neither defect blocks accumulation (cost fields are unaffected); both corrupt the
**safety-instrument** fields (`catches`, `near_misses`, `link_run_id`) that C13 trim
decisions will lean on. Hardening these is prep-priority 1.

> **§2 ADDENDUM (2026-07-02, post-third-dogfood maintainer review — root cause
> RESHAPED; fixes shipped to the dev branch as parser v2.1, see CHANGELOG
> "Unreleased (0.5.2-dev)"):**
> 1. Finding 1's diagnosis above is WRONG in its mechanism. The writers did NOT
>    fail to paste — the day-3 sender pasted correctly and still produced a
>    `$_RUN` row. Actual mechanism: mint + echo in ONE Bash call (the skill
>    template's own form) stores the *command string* unexpanded in the
>    transcript; the v2.0 parser scanned command strings first,
>    first-well-formed-wins, so the unexpanded template beat the expanded echo
>    output. **Candidate fix (b) above — same-call emission — is the CAUSE and
>    must not ship.** The v2.1 fix is parser-side: prefer expanded echo output,
>    reject template-form values, warn when identity is unrecoverable. The lone
>    clean row existed only because that writer echoed the META in a second call.
> 2. Finding 2 confirmed live a second time (day-3 receive: `catch_count=0` over
>    an emitted well-formed catch). v2.1 joins catches/near-misses session-wide
>    by run-id; cost windows unchanged.
> 3. NEW third defect, same review: ghost runs — a typed `/span-*` re-invocation
>    after an abandoned start (observed: `/span-start` → `/model` → `/span-start`,
>    12s apart) counted as two runs. v2.1 coalesces with a warning. Arithmetic
>    check: the pre-rebuild 122-row history contained NO ghost rows (the ghost
>    postdated the last append), so §1's calibration numbers were not
>    ghost-polluted; history was nonetheless rebuilt (124 rows, backup kept) so
>    all v2 rows now carry real run ids and joined catches.
> §3's "n=4 runs, 8 catches, 2 near-misses" figures are superseded by the rebuilt
> history: 6 marker-bearing rows, 17 catches, 2 near-misses (derived from the
> rebuilt history file 2026-07-02; a first-typed "15" was a hand miscount —
> re-derive live via `python3 tools/span-cost.py --scan ~/.claude/projects`
> rather than trusting either snapshot).

## 3. Per-seam yield questions (C13 — what cycle-4 must answer before ANY trim)

Current per-seam evidence (v2 rows only; n=4 runs, 8 catches, 2 near-misses — far
below decision floor, listed for shape not significance):

- seam=A (codex): 5 catches (stale-second-copy, battery-receiver-time-ambiguity,
  stale-index, stale-frontmatter, overclaim)
- seam=B (fresh sub-agent): 1 catch (loose-wording)
- seam=battery: 1 catch (queue-count-drift) · seam=destale: 1 catch (stale-body)
- near-misses: battery-count-rounding (caught_by=self-review),
  destale-coverage-gap (caught_by=audit)

Questions cycle-4 answers from the accumulated corpus (not from feel):

1. **Per-seam unique yield:** of Seam-A catches, how many would Seam-B (or the battery,
   or de-stale) have caught anyway? Today's data has one clean example of *shared*
   credit (sender candidate 1 was caught by de-stale rule AND codex independently) and
   one of *unique* Seam-A yield (the receiver's mis-pointed-finding catch — no other
   layer was positioned to see it).
2. **Zero-yield firing count per seam** (C13 trim precondition: ≥20 zero-yield firings
   AND no attributable under-triage reverts).
3. **Cost per seam** from the `steps` phase timings — replace the aggregate 43% with
   per-seam cost × per-seam unique yield.
4. **Catch severity weighting:** a catch that prevents silent info-loss (SEV1-class)
   vs a wording nit — count separately; the objective constraint is silent-failure
   risk, not catch volume.

## 4. Light-path trigger candidates (0.6.0 design, gated)

Corpus-informed candidates for objective escalation triggers (light path by default,
escalate on trigger). From cycle-3 review + the two 2026-07-02 dogfoods:

- **Same-day handoff + battery 100% + fixity 100%** → candidate for lighter
  *orientation* (steps 1–3), NOT for skipping the measurement pass: today's clean-battery
  receive's Seam-A measurement pass still surfaced 2 real defects (recorded in the
  receiver feedback addendum — NOT visible in the v2 row: one was marker-logged but
  dropped per §2.2, the other was never marker-logged; the doc trail, not the row, is
  ground truth here) — evidence the value concentrates in measurement, not
  re-verification, exactly when topology is fresh.
- **VoI-ordered battery early-exit** (cycle-3 C-item): run rows in
  value-of-information order; stop at diminishing returns on green runs.
- **Age/dormancy escalation** (already shipped as wording in 0.5.0): handoff older than
  a few days → full path mandatory (dormancy probe). The inverse (fresh = light) is the
  candidate, with the measurement-pass carve-out above.
- **Model-tier axis:** Fable receive median 3m45s vs Opus 4m57s (small n) — if a tier
  is systematically faster at equal catch yield, tier choice is a cheaper lever than
  step trimming. Needs per-tier catch data (blocked on §2 fixes).

Gate (unchanged from cycle-3, C13/C14): instrumentation accumulating + sampling-floor
design + **~60 clean instrumented runs** before validation claims. **Arithmetic:**
4 v2 runs on 2026-07-02 (day one of v0.5.x). All future runs machine-wide are v2 —
at the observed ~3.9 runs/day active-rate, ~60 runs ≈ **2–4 weeks of normal usage**;
at the span-project-only rate it would be months — the machine-wide install is what
makes the gate reachable. Re-run the §1 scan command for the live count; do not trust
this snapshot's date arithmetic.

## 5. Open design questions for the cycle-4 window

1. **Effort attribution across a mid-session `/model` switch** (deferred from 0.5.1
   with this exact trigger). Today is itself the test case: receive ran on Opus 4.8,
   the 0.5.1 review/build phase on Fable 5, one session — which model's ledger gets
   the catches? Parser currently stamps one `model` per run window (correct for cost);
   feedback `writer_model` is per-file. Decide the attribution rule before per-tier
   yield comparisons (§4) are meaningful.
2. **De-stale structural redesign** — trigger ("stale-index-state-claim class recurs")
   has NOT fired: today's recurrence was the *frontmatter-description* class (now a
   0.5.1 walk item), not index-line state claims. Status: armed, not fired.
3. **Marker-emission hardening** (§2.1) — wording vs parser-guard vs both; and whether
   catch attribution joins on run-id across the whole session (§2.2).
4. **Issue #9** (worktree-aware handoffs) — vNext, cycle-3 deferral trigger unchanged.
5. **Issue #6** (pre-public checklist; LICENSE) — CEO business decision, pre-public
   gate; not a cycle-4 engineering item but blocks any public sharing of shipped docs.
6. **Sampling-floor design (C14)** — precondition to any trim experiment; design the
   floor + revert rule during cycle-4 so 0.6.0 can carry them.

## 6. What cycle-4 should NOT do (carried forward, still binding)

- No seam/battery trim on the aggregate 43% number — per-seam yield first (C13);
  marker-substitution on the safety constraint is the named anti-goal.
- No trusting v2 yield fields until §2's two defects are fixed — the instrument
  currently under-counts catches and mis-correlates runs.
- No self-report durations anywhere — parser only (C-rejected in cycle-3, unchanged).
- No shipping light-path defaults without C14's floor + labeled-inherited thresholds.
