# 05 — Governor recalibration + small items

## 5.1 Review-debt governor recalibration

Current constants (`tools/span-cost.py:163-167`, marked TUNABLE, no recorded
derivation): CAUTION ≥20 files or ≥14 days; EXHAUSTED ≥40 files or ≥30 days.

**The miscalibration (DECIDED 2026-07-10):** the 40-file EXHAUSTED threshold sits
below one review-cycle's normal accumulation → it cried wolf at 43 while the process
was healthy.

**Change (v2 — derivation corrected per Sol finding 16):** v1 derived from run-row
cadence (4.68 rows/day), which conflates rows with files — 173 rows are 86 starts +
87 receives, and feedback files are mode-gated, not one-per-row. The correct basis is
**per-review file accumulation**: at build time, compute from `reviews.jsonl`
intervals × the dated filenames in `dev-feedback/reviewed/` (153 files, 2026-06-04→
07-10) the distribution of files accumulated between actual reviews, and set CAUTION
≈ its median, EXHAUSTED ≈ its p90. `CAUTION=40 / EXHAUSTED=60` stand as
**provisional priors** pending that computation; both day axes UNCHANGED (14/30 —
the time axis is the real urgency signal). The build records the computed
distribution in the constants comment so the next recalibration has a trail. A
sudden SEV1/near-miss backlog escalates independently of both axes (the existing
near-miss-backlog line becomes a trigger input, not just display).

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

**Change B (two-phase acceptance — v2, Sol finding 14; prevention, not just
detection):** step 1's helper writes `ACCEPTANCE: receiving <ts> run=<id>`; only the
completion-signal step rewrites it to `ACCEPTANCE: received <ts> run=<id>
battery=<counts>` (same in-place single-line replace discipline). A crash, context
limit, or turn-end anywhere between the two leaves a body stamped `receiving` —
which no consumer treats as landed, and which every orphan detector greps for
alongside `pending`. The greppable state set becomes pending / receiving / received.

**Change C (parser backstop):** flag any transcript where an acceptance write exists
with no `SPAN RECEIVE COMPLETE — run=X` in the same session → `receive-orphan` in
scan output; on 0.6.0 bodies this should only ever catch pre-0.6.0 stragglers, since
Change B prevents the received-without-completion state outright.

## 5.3 Advisory concurrency lock / kill-switch (CEO's idea, 2026-07-10)

Closes the common case of scan-gate friction: today NO scan may run without a fresh
human no-live-spans word because live spans are invisible.

**Design (v2 — Sol finding 15: no shared mutable JSON, no fixed wall-clock
staleness):** per-run **lease files**, not a registry:
- span-start step 0 atomically creates
  `~/.claude/span-state/leases/<run-id>.lease` (content: project, pid, started_at);
  each step-mark touches its mtime (heartbeat); step 5's gate-release removes it.
  span-receive likewise (step 1 create / completion-signal remove). One file per
  run — concurrent spans never write the same file; no read-modify-write race.
- Stale = **heartbeat** (mtime) older than 2h — not wall-clock since start, so a
  legitimate long span stays live as long as it keeps marking steps. Stale leases
  display as `stale (crashed?)`, never silently dropped.
- Scan-side: `span-cost.py --scan` first atomically creates
  `leases/scan.lease` and re-lists — REFUSING if any non-stale span lease exists.
  Span-start step 0 symmetrically refuses to register while a fresh `scan.lease`
  exists (narrows the start-after-check race from both directions; a residual TOCTOU
  window of seconds remains — see advisory framing).
- Override remains the human word via `--i-confirm-no-live-spans "<quoted words>"`,
  logged into the scan's history row. **Stated plainly: the logged quote is an audit
  trail, not proof of human origin** — an agent can type it. The real enforcement of
  the human gate stays where it lives today: in the skill text's NEVER-scan rule and
  the maintainer's review of scan rows.
- **Explicitly ADVISORY:** pre-flip sessions and crashed-without-heartbeat sessions
  are invisible or stale-marked — the lock reduces human-gate frequency for the
  common case; it does not replace the rule that a scan during a live span poisons
  rows.

**Cost ledger:** shell-seconds per span (atomic create/touch/remove of one file);
risk removed: the S2 dedup-shadow scan-poisoning class in the common case; risks NOT
removed (stated): pre-flip sessions, seconds-scale TOCTOU, agent-typed overrides.

## 5.4 Battery-authoring rule (from this receive's queue-count-stale catch)

Sender-side battery rule addition (span-start step 1 battery-design list):
"An expectation must name an INVARIANT, never a count of a concurrently-growing set.
A RECEIVER-TIME parenthetical that embeds a queue count is stale the moment an
ambient run lands — name the governor state (the invariant) and let the count live in
the receiver's own census." (Observed: '1 unreviewed' was already 2 at seal, 3 at
receive, 4 by morning.)

## 5.5 Review records carry coverage (v2 addition — Sol finding 18)

`--record-review` today stores only `{ts, epoch, label}` — a marker that resets the
governor's time axis whether or not the queued files were actually reviewed
(marker-substitution inside span's own tooling). Change: `--record-review` gains a
required `--files` argument (explicit list or `--files-glob` resolved at record
time); the parser stores the reviewed file IDs in the row and **verifies each named
file left the queue** (moved to `reviewed/`) — a record naming files still present
in the queue is rejected. The governor's "last review" line cites the covered count
from the record, not just its timestamp.

## 5.6 Deferred polish (rolled in from the v0.5.3 release, triggers now consumed)

- **Effort-provenance template fix** (cycle-4 closeout §6 template gap) — build here.
- **Spec-candidates doc DECIDED stamps + S5 provenance fix** — the deliberately
  deferred inconsequential polish; land with this batch so the deferral doesn't roll
  a third time (a deferral without a trigger is an abandonment; this batch IS the
  trigger).
- **SPAN-META `tier=` surfacing in parser output** — prerequisite instrumentation for
  01-trim-spec's validation (see that spec §4).
