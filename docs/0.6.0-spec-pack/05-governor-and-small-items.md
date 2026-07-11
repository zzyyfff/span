# 05 — Governor recalibration + small items

## 5.1 Review-debt governor recalibration

Current constants (`tools/span-cost.py:163-167`, marked TUNABLE, no recorded
derivation): CAUTION ≥20 files or ≥14 days; EXHAUSTED ≥40 files or ≥30 days.

**The miscalibration (DECIDED 2026-07-10):** measured cadence is 4.68 runs/day
calendar (173 rows / 37 days) with most dev-mode runs dropping a feedback file, while
the CEO-corrected review cadence is *suggested*-~60-runs, not a hard gate. The 40-file
EXHAUSTED threshold sits below one review-cycle's normal accumulation → it cried wolf
at 43 while the process was healthy.

**Change:** `CAUTION_UNREVIEWED_FILES = 40`, `EXHAUSTED_UNREVIEWED_FILES = 60`; both
day axes UNCHANGED (14/30) — the time axis is the real urgency signal (a 30-day-stale
review is bad at any file count; 45 files two days after a review is not). One-line
constants change + CHANGELOG + a comment recording THIS derivation (cadence basis:
2026-07-11 digest §6) so the next recalibration has a trail.

## 5.2 Turn-end-mid-receive rule + orphan check (from the 2026-07-11 near-miss)

Incident: a receive ran steps 1–3, ended its turn at the step-3 report, and sat idle
overnight with `ACCEPTANCE:` already flipped but no debrief/completion signal — a
crash would have left a received-stamped handoff with no closed receive
(`class=turn-end-mid-receive`, caught_by=user).

**Change A (skill text, span-receive):** an explicit rule after the step-3 template:
"Steps 1–5 execute in ONE continuous turn. The step-3 report is not a stopping point;
the only legitimate turn boundary is after the completion signal. If the receive
cannot continue (genuine external block), say so explicitly and state what remains —
never end silently mid-protocol."

**Change B (parser):** flag any transcript window where an `ACCEPTANCE: received …
run=X` write exists but no `SPAN RECEIVE COMPLETE — run=X` line follows in the same
session — report as `receive-orphan` in scan output. (The sender-side analog — Stop
gate — already exists; this is the receiver-side orphan detector.)

## 5.3 Advisory concurrency lock / kill-switch (CEO's idea, 2026-07-10)

Closes the common case of scan-gate friction: today NO scan may run without a fresh
human no-live-spans word because live spans are invisible.

**Design:** a registry `~/.claude/span-state/live-spans.json`:
- span-start step 0 appends `{run, project, pid, started_at}`; step 5's
  gate-release removes it; span-receive registers/deregisters likewise
  (step 1 / completion signal).
- Stale-entry rule: entries older than 6h are displayed as `stale (crashed?)`, never
  silently dropped.
- `span-cost.py --scan` REFUSES to run while any non-stale entry exists, printing the
  live entries. Override remains the human word, recorded via a
  `--i-confirm-no-live-spans "<quoted human words>"` flag that logs the quote into the
  scan's history row.
- **Explicitly ADVISORY:** a session that loaded the skill before this ships (or
  crashed without deregistering) is invisible/stale — the lock reduces the human-gate
  frequency for the common case; it does not replace the rule that a scan during a
  live span poisons rows. Skill text says exactly that.

**Cost ledger:** shell-seconds per span (one JSON append/remove); risk removed: the
S2 dedup-shadow scan-poisoning class in the common case; risk NOT removed (stated):
pre-flip/crashed sessions.

## 5.4 Battery-authoring rule (from this receive's queue-count-stale catch)

Sender-side battery rule addition (span-start step 1 battery-design list):
"An expectation must name an INVARIANT, never a count of a concurrently-growing set.
A RECEIVER-TIME parenthetical that embeds a queue count is stale the moment an
ambient run lands — name the governor state (the invariant) and let the count live in
the receiver's own census." (Observed: '1 unreviewed' was already 2 at seal, 3 at
receive, 4 by morning.)

## 5.5 Deferred polish (rolled in from the v0.5.3 release, triggers now consumed)

- **Effort-provenance template fix** (cycle-4 closeout §6 template gap) — build here.
- **Spec-candidates doc DECIDED stamps + S5 provenance fix** — the deliberately
  deferred inconsequential polish; land with this batch so the deferral doesn't roll
  a third time (a deferral without a trigger is an abandonment; this batch IS the
  trigger).
- **SPAN-META `tier=` surfacing in parser output** — prerequisite instrumentation for
  01-trim-spec's validation (see that spec §4).
