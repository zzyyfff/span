# Cycle-4 spec candidates — Fable-window findings (2026-07-06/07)

Status: CANDIDATES, not commitments. Written during the final-Fable-window mining pass
(CEO-directed 2026-07-06); every item here waits for cycle-4's CEO+governor gate — nothing
in this doc authorizes a build. Exception: a section carrying a per-item **DECIDED**
stamp records an explicit dated CEO decision for that item alone. Evidence is referenced by **run id + date/role** (the raw
dev-feedback files and history rows are local-only and never ship; maintainers resolve
run ids locally via `history.jsonl` and the dev-feedback front-matter's `run_id` field).

Companion to `docs/cycle4-prep-brief.md` (§7 carries the round-4 watch-list; this doc
carries the Fable-window additions). Ordering below is by proposed priority.

S1–S9 landed with the 2026-07-06 mining pass (PR #25); S10 added 2026-07-07 from the
next morning's receive (placed before S9, which is out-of-repo routing, per the
priority ordering).

---

## S1 — Receiver completion signal (skill text; SEV2, user-reported)

**Problem.** `/span-receive` has no human-visible closing act. The sender has a seal
moment; the receiver's acceptance flip closes the loop for the *next agent*, not for the
user watching. In the 2026-07-06 Fable round trip the user reported being unable to tell
whether the receive had finished, and called that a failure. Root causes (all
report-layer, from the receiver's own record): orientation delivered in the same turn as
downstream work; a background measurement pass trailing span artifacts across later
turns; no mandated terminal line.

**Spec.** span-receive step 3 (or a new step-5 close) mandates a fixed terminal line,
emitted BEFORE any downstream work starts:

```
SPAN RECEIVE COMPLETE — run=<id>, battery=<n>/<n>, next action: <one line>
```

If background span tasks (measurement pass) are still in flight, repeat once at
end-of-turn with "span artifacts may trail in; the receive itself is closed."

**Evidence.** Receiver run 20260706T225121-61558-45e4a6 (2026-07-06, catch
`seam=report class=no-completion-signal`, severity escalated SEV3→SEV2 in its file's
correction of record). **Size: S** (skill text only).

## S2 — Parser: same-key history rows go stale; append never refreshes them (tools/span-cost.py)

**Problem.** `--append-history` dedups on (session_id, skill, started_at) with a blind
key filter (`new = [r for r in runs if run_key(r) not in seen]`). Two observed
consequences, same root cause — **a history row is a snapshot, but its transcript keeps
growing**:

1. **Truncated-capture shadowing.** A scan during a live span appended a
   mid-flight capture of the first instrumented Fable span-start as 2.4 min / 0 catches
   (true values after completion: 30.2 min / 6 catches). Every later append-scan would
   have silently skipped the completed row. Cured by hand this time (backup + surgical
   row removal + re-scan); the poisoned/true pair is preserved in
   `history.jsonl.bak-20260706T222329` row for run 20260706T221850-26197-4b1df4 vs the
   live file's completed row.
2. **Post-append marker growth (no truncation flag involved).** The 2026-07-03 receive
   row (run 20260703T082453-38787-5f2bfb) was appended with `catch_count: 0`; the same
   session later emitted a `[SPAN-CATCH …]` (this very defect's marker). A fresh parse
   of the transcript recovers `catch_count: 1`, but blind same-key skip preserves the
   stale row indefinitely. Truncation-aware replacement alone would NOT fix this case.

**Spec.** Append becomes refresh-aware: when an incoming run's key matches an existing
row and the incoming row DIFFERS on material fields (truncation status, catch/near-miss
counts, wall/unattended time, token totals), REPLACE the stored row, taking a backup
first (same mechanism --rebuild-history uses) and printing what was refreshed. Identical
rows are skipped as today. Docstring additions: "do not scan while a span run is live"
and "rows for still-open sessions are provisional until the session ends." Tests:
truncated→complete replacement; count-growth refresh; complete→truncated never
downgrades; identical rows untouched; unrelated keys untouched.

**Known live instance at write time:** the 07-03 receive row above is stale in
`history.jsonl` (catch_count 0 vs true 1) until refreshed after its session ends —
left in place deliberately as the fix's first test case.

**Evidence.** Catch `seam=measurement class=truncated-row-dedup-shadow` (run
20260703T082453-38787-5f2bfb, 2026-07-06); append-path source; adversarial review
finding #2 (2026-07-06 codex pass over this doc) which identified case 2. **Size: M**
(code + tests).

## S3 — Measurement-pass timing: the pre-seal false-finding class

**Problem.** A measurement pass (codex over the sender feedback file + body) launched
before the seal reads a pre-append snapshot and reports true-at-launch-time false
findings ("fixity manifest missing" — it landed at seal, minutes later). Same class the
battery's `# RECEIVER-TIME expectation:` tag fixed for receivers, now biting the
measurement layer.

**Spec.** Either (a) span-start orders the measurement-pass launch AFTER the seal, or
(b) the measurement prompt carries an explicit pre-seal expectation block ("fixity/seal
artifacts land at seal — absence before that is by-design"). Prefer (a) where wall-clock
allows; (b) is the RECEIVER-TIME analog when the pass runs early deliberately.

**Evidence.** Sender run 20260706T221850-26197-4b1df4 (2026-07-06), addendum item 1
(timing artifact disproven with post-seal evidence). **Size: S** (skill text).

## S4 — Reference-by-content authoring rule ("row numbers rot")

**Problem.** Handoff bodies that cross-reference battery rows by NUMBER break when rows
are added/reordered; the 2026-07-06 seam-B audit caught a READ FIRST item pointing at
"battery rows 5–6" which were by then the wrong rows (`class=wrong-cross-reference`).

**Spec.** span-start body-writing guidance: internal cross-references name the thing
("the stamp row", "the prod curl row"), never the position. Add to the negative-
knowledge list: positional references are a staleness class you create at write time.

**Evidence.** Sender run 20260706T221850-26197-4b1df4, seam-B catches
`dangling-internal-ref` + `wrong-cross-reference`. **Size: S** (skill text).

## S5 — Promote four battery/body authoring patterns (skill text)

Observed working in the field, worth promoting from incidental to taught:

1. **Functional battery row.** A committed, runnable test instrument (project test suite
   or behavioral harness) as a battery row upgrades the receive from topology-check to
   behavior-check. First observed battery with one: 12 rows including a full test run +
   behavioral harness, all green on receive (2026-07-06 round trip).
2. **State-dependent expected values.** Battery rows whose expectation names its own
   recalibration branch ("if MERGED: recalibrate, don't alarm") survive state changes
   across longer span gaps without false alarms — generalizes the RECEIVER-TIME tag.
3. **PENDING as a fixed sequence, not a menu.** The 2026-07-06 receiver reported zero
   what-do-I-do-first deliberation because the body ordered pending work explicitly.
4. **Battery rows name their checkout.** A 2026-07-03 receiver ran a test row on `main`
   when the promised count belonged to the feature branch (287 vs 292 — five "missing"
   tests nearly read as a regression; `class=battery-wrong-checkout-count`). Rows whose
   expected value is checkout-dependent state the checkout in the row.

**Evidence.** Receiver run 20260706T225121-61558-45e4a6 ("what worked" observations);
sender run 20260703T090140-89252-6bad60 (the checkout catch). **Size: S.**

## S6 — Seam-read-to-seal mutation gap (mechanism, not just docs)

**Problem.** A harness hook (memory-index size compaction) fired BETWEEN span steps and
mutated MEMORY.md AFTER both audit seams had read it but BEFORE the COMMITTED stamp.
The seal's subsequent-events sweep is keyed to the stamp, so it structurally CANNOT see
pre-stamp mutations — in the observed case it did NOT flag the change (the sender's
addendum corrects its own earlier assumption that it would); disclosure happened only
because the sender noticed manually. A second environment class from the same run: a
content-scanning PreToolUse guard blocked a heredoc because the file CONTENT contained
the hook's trigger token (payload vs intent indistinguishable to a content scanner).

**Spec.** Two parts:
1. **Mechanism:** at seam-launch time, record a small manifest (path + hash) of the
   files the seams read; at seal, re-hash and surface any file that changed in the
   seam-read→stamp gap ("seams audited a superseded copy of X — re-check or disclose").
   Closes the structural blind spot the observed case slipped through.
2. **Docs:** document both environment classes (mid-span governor collisions;
   content-scanning-hook false positives + the exclude-the-line workaround) in the
   failure corpus / gotchas.

**Evidence.** Sender run 20260706T221850-26197-4b1df4 ("Surprises" + addendum
correction 4). **Size: M** (small tooling + docs; was docs-only until the addendum
showed the sweep cannot catch this case).

## S7 — §5.1 model attribution: proposed resolution

**Problem (open since cycle-4 prep).** How should runs be model-stamped across a
mid-session `/model` switch?

**Finding.** 142 history rows, **zero** run windows with API requests served by more
than one model (`models` dict is single-key on every row). Precisely: no observed run
window has multi-model API usage — the census cannot see a `/model` command issued
inside a window after its last API call, but any such switch by definition served no
in-window request. The per-window majority-model stamp is therefore already correct for
every observed run; the session-level switch narrative belongs to feedback front-matter
(observed done by hand in a 2026-07-04 sender file: writer_model plus a "session
started on another tier, switched mid-session" note).

**Spec.** DECIDE: keep the parser's per-window stamp unchanged (no code); add one
feedback-template line for session-level switch notes. Closes §5.1 on CEO nod
(granted — see DECIDED below).

**DECIDED (CEO nod, 2026-07-07) — implemented same day.** The awaited mixed-session
datapoint landed and matched its pre-registered expectations (see the PR #25 comment
thread, 2026-07-07: start window pure opus-4-8, receive window pure fable-5; census
now 144 rows, 0 multi-model windows). Per-window stamp kept, no parser change; a
`model_switch` line added to both feedback front-matter templates. **CEO refinement:**
if a switch is ever *materially* mid-run — a run window actually served by more than
one model (models dict >1 key; zero observed to date) — handle it as a noted rare
exception and give it a deeper look when it first occurs; no mechanism is built for it
now. §5.1 is closed.

**Evidence.** history.jsonl models-dict census (0 of 142 multi-key, computed
2026-07-06; re-run 2026-07-07 post-scan: 0 of 144); sender run
20260704T111207-63201-e8c451 front-matter. **Size: S.**

## S8 — Timestamp-warning noise summarization (tools/span-cost.py)

**Problem.** "N event(s) in window had no usable timestamp" appears on ~every run (142
normalized occurrences over the 142-row history as of 2026-07-06); the 2026-07-02
release investigation (recorded in `docs/cycle4-prep-brief.md` §7's addendum area)
established these are 100% non-temporal harness metadata types with zero effect on
unattended-time numbers. At current volume the warning trains readers to skip warnings —
which is how a real one gets missed.

**Spec.** Keep the count in the JSON row; in human-readable output, demote to a single
summary line per scan (not per run) unless the non-temporal-type allowlist doesn't
cover the events (then warn loudly per run — that's the real signal). Carries forward
the 07-02 "cycle-4 nit"; formalized here.

**Evidence.** warning census (basis: digit-normalized warning strings over all history
rows, 2026-07-06); prep-brief investigation record. **Size: S–M** (code + allowlist +
tests).

## S10 — Fixity-command rerunnability self-test at seal (added 2026-07-07, post-receive)

**Problem.** The FIXITY-COMMAND block's output (FIXITY-EXPECTED) is shell-generated,
but the command copy **embedded in the body text** can rot in transcription. Observed
2026-07-07: the sealed body's command carried `tr -d  ` with the quoted space argument
(`' '`) missing, while the shipped a4 template at the same commit is intact — so the
receiver's verbatim rerun emitted a `tr` usage error per file and an empty `size=`
field. (The FIXITY-EXPECTED sizes were populated, so *some* correct invocation ran at
authoring; the exact point in the generate/copy path where the quotes were lost is not
evidenced — the defect that matters is the embedded text itself.) sha256 still matched,
but half the manifest's discriminating power silently degraded, and the receiver had to
reconstruct a corrected command instead of rerunning verbatim. The seal step's own
guarantee is "the receiver reruns it verbatim" (span-start step a4); nothing at seal
verifies that the *embedded text* still executes and reproduces FIXITY-EXPECTED.

**Spec.** span-start seal step, between a4 and a5 (before the subsequent-events sweep,
which must stay the last body-facing check): extract the FIXITY-COMMAND fenced block
from the body file as written, execute the extracted text, and diff its stdout against
the body's FIXITY-EXPECTED block. Guards (fail closed): require exactly ONE
FIXITY-COMMAND and ONE FIXITY-EXPECTED block in the body — zero or multiple is itself a
seal-blocking finding; run the extracted text non-interactively with stdin closed and a
short timeout; the manifest command shape is read-only by construction (shasum/wc over
absolute paths) and the self-test must not be generalized to executing arbitrary body
blocks. Any diff or non-empty stderr BLOCKS the seal and is triaged — transcription rot
is the observed class, but a referenced file changing/disappearing or a stale expected
block produce the same signal; fix the body (or the manifest) and re-test before
sealing. Body fixes from this test land before a5, preserving "manifest first, sweep
last." One extraction + diff, seconds of wall-clock. The property under test is
**"rerunnable from the body text," not "ran once in my shell"** — the same family as S5
pattern 1 (instrument the artifact, not the memory of it) and S4 (what you wrote is
what rots).

**Evidence.** Receive run 20260707T084235-96298-159d0f (2026-07-07, catch
`seam=fixity class=fixity-command-quoting-defect`); the shipped a4 template verified
correct at the same commit (`tr -d ' '` intact in span-start SKILL.md), isolating the
rot to the transcription layer, not the template. **Size: S** (skill text; optionally a
few lines of extraction shell given inline).

## S9 — Out-of-repo: zsh `$pipestatus` bug in the codex launcher skill (route upstream)

The codex skill's `${PIPESTATUS[0]}` is bash-only; under zsh the capture reads empty and
the non-zero-exit branch fires spuriously on successful runs (zsh spells it
`$pipestatus[1]`). Not span's code — recorded here so it reaches the CEO for routing to
the gstack/codex skill owner.

**Evidence.** Receiver run 20260706T225121-61558-45e4a6 (environment note). **Size: n/a
here.**

---

## Appendix — tier findings backing these specs (existence-proof grade, n=1)

First instrumented Fable round trip (2026-07-06) vs the instrumented Opus 4.8 baseline
(runs of 2026-07-02..04; basis: `statistics.median` over the instrumented rows,
computed 2026-07-06 — span-start n=11, span-receive n=8). Fable spent ~1.6× (start) to
~3.8× (receive) the unattended time, and ~1.6× (start: 81,264 vs 50,993 median) to
~4.1× (receive: 66,174 vs 16,099 median) the output tokens. Per-minute catch yield was
~flat (~0.20/min on span-start both tiers). Catch classes shifted toward
receiver-simulation (anticipating misreads) vs fact-checking — though receiver-simulation
catches are NOT Fable-exclusive: a 2026-07-04 Opus SEV1 (`class=false-certification`, a
coverage-certification method that could have fed a data-delete consent decision) is
receiver-simulation at the highest observed stakes. Core result: **the top tier still
committed span's signature failure class twice** (a hand-written count contradicting its
own cited compute command; an acceptance stamped n-1/n-1 over an n-row battery) — both
caught by mechanism/measurement, neither by intelligence. Mechanism-over-capability is
the design thesis; this is its strongest field validation to date. Single-round-trip
caveats apply throughout (project-confounded, no calibration claims).
