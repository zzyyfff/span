# Changelog

## 0.6.0 — 2026-07-13 — "A1": tested helper tools + staleness prevention + security hardening

The 0.6.0 batch turns span's hardest-won skill-text disciplines into **mechanized,
tested tools** — sound read-only helpers, upstream staleness *prevention*, and a
security-surface pass. Prose orchestration stays the build medium; the tools remove the
fabrication and drift seams that judgment alone kept missing, and feed the model
evidence rather than substituting a verdict for it. Three stdlib-only modules under
`tools/` join `span-cost.py`, each with a sibling test suite summed by
`tools/run_tests.sh`. Merged to `main` 2026-07-12 as a single clean commit (PR #39,
`64d1e12`); pre-release validation then caught GH #41 (fixed below, in this release);
**released 2026-07-13** via the release-worktree checkout of tag `v0.6.0` (merging is
not shipping — the checkout is the release act; rollback: `checkout v0.5.3`).

> **The enforcement layer (the "e" in the working "A1e" name) was PULLED.** A third
> adversarial review found the receipt/journal/hook enforcement layer unsound — three
> review rounds did not converge on a design that made the acceptance-flip block
> trustworthy (the receipts and journals it gated on were themselves agent-writable
> authority, so the "gate" could be satisfied without the work behind it). The two
> enforcement hooks (`span-accept-gate.sh`, `span-receive-stop-gate.sh`), their tests,
> and their `INSTALL.md` are **removed from this build**. 0.6.0 ships as **A1**: sound
> read-only helper tools + staleness prevention + the governor and post-hoc RV monitor,
> with **no in-line acceptance-enforcement guarantee**. The acceptance-flip tools are
> convenience/consistency writers, not a security boundary. Enforcement is **deferred to
> a dedicated hardening effort** (GH #38: threat model + capability separation so
> receipts and journals are not agent-writable authority + fault injection) — see
> `docs/known-limitations.md`. The pre-existing start-side Stop gate
> (`span-stop-gate.sh`, quiet-handoff abandonment) is unaffected and stays.

### Fixed — caught by pre-release validation (GH #41)
- **`tools/span-cost.py`: the feedback dir is resolved at call time with explicit
  precedence** — `--feedback-dir` flag > `SPAN_DEV_FEEDBACK_DIR` (the same env var
  the skill-text feedback writer resolves first) > repo-root fallback. Without
  this, on a split dev/release install (the README's recommended tag-pinned
  release worktree) the live install's governor counted its own checkout's empty
  `dev-feedback/` while feedback was written to the dev repo — the review-debt
  banner read NOMINAL regardless of the real queue. **Split installs must set
  `SPAN_DEV_FEEDBACK_DIR`** (absolute path; see README). The repo-root fallback
  keeps the GEN-1 public-checkout posture: no env var, no dir → NOMINAL
  not-a-maintainer.
- **A wrong explicit override fails LOUD, never open**: a set-but-mistyped
  `SPAN_DEV_FEEDBACK_DIR` (missing dir, relative path, literal `~`, control
  characters) makes `--check-triggers` print a first-line
  `SPAN-REVIEW-DEBT: CONFIG-ERROR — …` (still exit 0 — informational contract
  kept) instead of silently reporting the not-a-maintainer NOMINAL; and
  `--record-review` refuses to write a row it cannot validate against the queue
  (a bad override must not reset the governor's time axis). An
  existing-but-unreadable dir is likewise a CONFIG-ERROR, not a crash.
- **GEN-1 test de-brittled**: the assertion encoded the checkout *directory
  name* (`endswith("span/dev-feedback")`), going SUITE RED in any
  differently-named checkout — including the release worktree itself. It now
  asserts the derived path against THIS checkout's repo root, plus resolver
  tests for the precedence chain and every fail-loud rejection.

### Added
- **`tools/span-tool.py` — the raw-evidence helper CLI** (`fixity`, `checkslug`,
  `terminal-state`, `accept`, `mark`, `battery-run`, `worldstate`, `census`,
  `filter-findings`). Every subcommand emits **facts, never a verdict** across the
  tool→model boundary; the only computed conclusions are deterministic safety interlocks
  over independently-verified predicates (terminal-state's live-task count, fixity's
  row-count assertion), and those print their underlying facts beside the conclusion.
- **`tools/span-changes.py` — staleness-prevention tooling** (spec 07):
  `reconstruct` (PREV-1 deterministic session-change reconstruction with three-state
  fail-loud output — `CHANGES` / `NO-CHANGES` / `INSPECTION-FAILED`, so "could not look"
  is never rendered "nothing changed"), `verify-volatile` (PREV-3 seal-time
  re-derivation of quoted volatile tokens through the read-only allowlist), and `lint`
  (§4 item 8 + PREV-5 L3/L4/L5 de-stale detectors).
- **`tools/span_lib.py` — shared primitives** (F13 build contracts): the read-only
  allowlist + vector exec (no shell interpolation), atomic dedup-keyed marker append with
  `emitter=tool`, O_EXCL locks, heartbeat leases, the single declared durable-store
  inventory, and `chmod 600`/`700` secure-write helpers (SEC-3).
- **Two-phase transactional acceptance (PREV-2 + 05 §5.2 Change B).** The receiver flips
  `pending → receiving` when the receive starts and `receiving → received` only at the
  completion signal, via `span-tool accept` — a **convenience/consistency writer** that
  rewrites the body's `ACCEPTANCE:` line **and** the MEMORY.md index pointer's state
  field together atomically (one locked, verify-or-rollback edit), so the body and index
  never diverge. It needs the MEMORY.md pointer to link by basename and carry exactly one
  `state:` field — a unique target to flip; a missing/duplicate pointer makes it decline
  rather than guess. This narrows the turn-end-mid-receive class and closes the
  body-vs-index divergence window, but it is **NOT a security boundary**: it takes the
  adjudicated battery counts as a free string and cannot verify the adjudication
  happened. The honest count is the receiver's discipline, not the tool's guarantee.
- **Security surface (spec 04):** `SECURITY.md` at repo root (scope, private reporting,
  90-day coordinated disclosure, the allowlist/no-shell posture, state-dir permissions);
  `docs/known-limitations.md` (single-user trust model, GH #9 cross-worktree limitation
  per the 06 memo, Codex data egress, the pulled enforcement layer + the
  acceptance-flip-tools-are-not-a-security-boundary bound, advisory concurrency,
  staleness-floor honesty).
- **GEN-2 memory-projection fallback (spec 03):** span-receive now labels MEMORY.md
  content per the per-install `harness-caps.json` probe verdict (V2) and adds a
  CLAUDE.md marked-pointer fallback to the discovery chain when projection is `absent`
  (V3). The 24KB index gate degrades to advisory-with-reason rather than no-op'ing.

### Changed
- **Skill wiring (`span-start`, `span-receive`) — the frozen tool surface is now called
  from the exact steps it mechanizes.** span-start: `checkslug` at the audit-namespace
  boundary (SEC-1); `fixity generate`/`verify` replace the inline `for f in $_ARTIFACTS`
  seam-read manifest loops (SEC-2 / GH #37 — the empty-manifest-diffs-clean SEV1 becomes
  structurally impossible); `fixity verify-from-body` replaces the extract-and-execute
  fixity self-test (SEC-5 — parses body manifest rows as data, never executes them);
  `span-changes reconstruct`/`lint` run before the de-stale pass; `span-changes
  verify-volatile` at seal; `terminal-state` renders the one-state seal line; per-run
  leases + a background-task ledger; the SEC-4 egress disclosure before Codex.
  span-receive: `battery-run` + `worldstate` execute the battery (model still adjudicates
  every pair); `fixity verify-from-body`; two-phase `accept`; `terminal-state`;
  `filter-findings` + `-s read-only` + boundary preamble on the measurement pass (SEC-5).
  All judgment steps — orientation, adjudication, staleness disposition — remain prose.
- **Unambiguous terminal state (spec 05 §5.2b).** Both skills' seal/completion lines name
  ONE checkable state (`HANDOFF SEALED — safe to /clear — 0 tasks running` or `NOT safe …
  waiting on <task>`), asserted from `terminal-state`, never model recall. A clear/end
  authorization and an in-flight/trailing-work statement are mutually exclusive in one
  message; all severity findings surface before the terminal line.
- **Battery-authoring rules (spec 05 §5.4).** Rows must name an INVARIANT, not a count of
  a concurrently-growing set, and be written in executor-runnable shape (single
  allowlisted vector commands — no pipes, redirects, `$(…)`, `git -C`, or interpreter
  one-liners) so `battery-run` can execute them; rows that need shell features are marked
  model-adjudicated. `census`/`fixity generate` replace `| wc -l` and hand-rolled loops.
- **Writer conventions (spec 07 PREV-4):** as-of stamps on status words, one-home rule,
  stable keys — added as explicit skill-text conventions.
- **Review-debt governor recalibration (spec 05 §5.1):** CAUTION 40 / EXHAUSTED 60
  (from 20/40), day axes unchanged; provisional priors pending the build-time
  file-accumulation derivation recorded in the constants comment.
- **Concurrency-safe scan + RV monitor (spec 05 §5.3, GH #36; spec 03 V1; parser to
  v2.3):** lease-gated `--scan`, the `--rv-monitor` post-hoc safety-property pass, the
  `--probe-verdict` install capability probe, and `--record-review` coverage
  (`--files`/`--files-glob`, rejecting a record that names still-queued files).

## 0.5.3 — 2026-07-10 — review cycle 4 · instrument integrity (parser v2.2) · authoring + seal completeness

Cycle 4's full intake: a 28-file corpus review (plus the accumulated instrumented history)
distilled through a fresh-context fan-out, adjudicated by a three-judge design panel, built
across five PRs, and cross-model reviewed to merge on every branch. Two SEV1 classes surfaced
in the corpus — a false-certification feeding a delete consent, and a fabricated acceptance
timestamp — each caught ONLY by the optional/fresh-context layers, which settled the cycle's
central question: no seam or battery trim this cycle, since the trimmable layers are exactly the
ones that caught the SEV1s. A P0 parser defect (catch/near-miss double-count) was found in
critique and attributed from a real transcript before building. Skill mechanisms (S1–S10) and
instrument integrity (parser v2.2) ship together; the full test suite is **120 assertions**
(re-derived from the suite's own PASS counter). Review + decisions: `docs/cycle4-review.md`.
Merging did not ship this — the live install becomes v0.5.3 via the release-worktree checkout.

### Fixed
- **Catch/near-miss double-count (P0; parser v2.1 → v2.2 together with the parser
  entries below).** One marker emission surfaces up to 4× per session: the echo's
  command string (`run=` often unexpanded), its expanded tool_result, and re-injections
  when the feedback file that embeds the marker verbatim (by mandate) is written and
  read back. v2.1's (raw, target) dedup collapsed only byte-identical copies, so the
  unexpanded-command/expanded-result twin pair counted the same catch TWICE — the
  affected history rows carried every catch exactly ×2 (seam=probe pairs doubled the
  same way). Mechanism attributed from the run 20260704T100439 transcript BEFORE
  building (judge-panel requirement). v2.2 dedups session-wide on normalized content
  (attributed run + seam/class/caught_by + would), preferring the expanded,
  run-id-joined occurrence as authoritative (real `marker_run_id`, no spurious
  unexpanded-run warning). Deliberately NOT keyed on (seam,class) alone — that is
  lossy; two genuine same-class catches with different `would=` both survive
  (regression-pinned, alongside ×2 and ×4 collapse fixtures).

### Added
- **Seam-read manifest + pre-stamp re-hash (S6, cycle-4).** `/span-start` step 3's
  Seam A launch template now writes `seam-read-manifest.txt` (sha256/size/path, the
  a4 fixity format) over `$_ARTIFACTS` — the set both seams read; immediately before
  the `COMMITTED` stamp the same command re-runs and is diffed against the launch
  copy. Any changed line means the seams audited a superseded copy of that path —
  re-check or disclose, dispositioned BEFORE the stamp. Closes the seam-read→stamp
  window a harness hook was observed mutating (2026-07-06 sender run), which the
  seal's `-newer`-than-stamp sweep structurally cannot see; post-stamp mutations stay
  the a5 sweep's lane — provided its store set is filled with every session-touched
  store at seal, post-stamp fix targets included (now stated at the re-hash site);
  a re-hash disposition that edits a manifested file re-runs the re-hash until the
  diff is clean or disclosed. Companion F20 rule in the parallel-launch guidance: hold
  Seam A fix application until Seam B commits, or re-hand Seam B the post-fix state.
- **Pre-seal expectation line in both seam prompts (S3-reshape-1, cycle-4).** Seam A's
  and Seam B's prompts now carry: seal artifacts — fixity manifest, COMMITTED stamp,
  acceptance flip — land at seal; their absence before that is by-design, not a
  finding. Stops seam finding slots being burned on timing artifacts (observed twice).
- **Marker-emission completeness — sender half (N2, cycle-4).** Twin rule in
  `/span-start` step 3.4, word-identical to the receive side: every dispositioned
  audit or measurement finding gets its own `[SPAN-CATCH …]` marker at disposition
  time, or an explicit one-line no-marker rationale in the feedback file; the marker's
  `seam=` (catch) or `caught_by=` (near-miss) reflects what actually caught it per
  the account itself, never a default.
- **Refresh-aware `--append-history` (S2, parser).** A history row is a snapshot, but
  its transcript keeps growing — the blind key filter preserved a mid-flight
  2.4min/0-catch capture over the true 30.2min/6-catch row (truncated-capture
  shadowing, 2026-07-06) and kept the 2026-07-03 receive row at `catch_count: 0` after
  its session emitted the catch (post-append marker growth). Same-key rows now compare
  on MATERIAL fields — truncation status (new `is_truncated()` over the exact
  truncation warning, string unchanged and now single-sourced), catch/near-miss
  counts, wall/unattended seconds, token totals, plus the identity fields
  `run_id`/`link_run_id`/`effort`/`tier` — and refresh in place in BOTH directions
  (counts legitimately SHRINK under a corrected parser, not just grow; own test).
  The one never-downgrade rule is scoped strictly to truncation: a stored complete
  row is never replaced by a mid-flight capture, refusal printed. One backup per
  invocation + temp-file/atomic-rename rewrite (the `--rebuild-history` mechanism);
  warning REWORDING alone never refreshes (material fields only — S8-proof). The
  extracted module-level `append_history()` replaces main()'s inline block. Docstring
  (= `--help`) gains the two cautions: do not scan while a span run is live; rows for
  still-open sessions are provisional until the session ends.
- **Most-complete META wins (F7, parser).** A later SPAN-META carrying a real
  `links=` id now beats an earlier `links=PENDING` (a placeholder the template test
  cannot catch — no `$`, no `<`) instead of losing to first-arrival; ties keep the
  v2.1 channel-then-earliest order. The identity-field material compare above is what
  lets this fix reach already-stored rows via append rather than only via
  `--rebuild-history`.
- **Untimed-timestamp warning triage (S8, parser).** "N event(s) in window had no
  usable timestamp" fired on ~every run (142 normalized occurrences over the 142-row
  census) for events that are 100% non-temporal harness metadata — volume that trains
  readers to skip the one channel a real warning needs. New allowlist
  `NON_TEMPORAL_TYPES` = {custom-title, mode, last-prompt, file-history-snapshot}
  (provenance: the 07-02 release investigation, prep-brief §7); additive row fields
  `untimed_events` + `untimed_by_type` (schema_version stays 2); the per-run warning
  now fires ONLY when a non-allowlisted type appears (typeless events count as `?`
  and can never pass — unknown types fail loud; that loud-path test was the merge
  condition), with one scan-level summary line over the allowlisted counts in text
  output. Truncation and identity-loss warnings untouched.
- Tests: 110 assertions from this parser PR (was 71; both counts from the suite's own
  PASS counter); the full suite reaches **120** once the receive/authoring/manifest PRs
  below add theirs —
  ×2/×4 dedup-collapse and same-class-preservation fixtures, the S2 spec's five
  refresh cases plus count-shrink/identity/one-backup, F7 ranking, and the S8
  quiet/loud/summary paths.
- **`model_switch` feedback front-matter line (S7, CEO-decided 2026-07-07).** Both
  skill templates gain one optional line recording session-level model switches
  ("what switched, when relative to the steps"). Parser run-stamps are unchanged and
  keep meaning "whoever served the requests" — validated against the first known
  mid-session switch (144-row census, 0 multi-model run windows; PR #25 comment
  thread). A materially mid-run switch (models dict >1 key) is a noted rare exception
  that gets a deeper look when it first occurs. S7/§5.1 closed.
- **S3 — measurement-pass timing rule (span-start step 4).** A sender-side
  measurement pass is explicitly NOT required by the skill; when one runs, it
  launches after the step-5 seal, or carries a pre-seal expectation block (the
  RECEIVER-TIME analog), or is deferred into a queued review batch with the
  deferral recorded. The addendum stub is marked `pending measurement` while a pass
  is in flight or queued. Pre-seal passes were observed emitting true-at-launch
  false findings.
- **S4 — reference-by-content rule (span-start body-writing guidance + What-NOT-to-do).**
  Internal and cross-store references name the thing and carry a grep-anchor —
  never a position, ordinal, line-number pin, or bare unresolvable slug; a
  positional reference is a staleness class created at write time.
- **S5 — five battery/body authoring patterns (span-start battery design rules):** functional
  battery rows (first observed 2026-07-03 on Opus 4.8); state-dependent expected
  values with the drift-direction caveat; PENDING as a fixed sequence, not a menu;
  rows name their checkout + pre-merge numbers re-measured post-merge; the
  expectation-phrasing family (at-least artifact sets / OR-branches, written-out
  expected values — never "same", inline instrument caveats, counts carry their
  compute command).
- **S10 — fixity self-test at seal (span-start, new a4b; fail-closed).** The
  FIXITY-COMMAND block is extracted from the body AS WRITTEN, run non-interactively
  (stdin closed, short timeout), and its stdout diffed against FIXITY-EXPECTED; any
  diff or non-empty stderr blocks the seal; exactly one of each block required
  (zero or multiple is itself seal-blocking); never generalized to other body
  blocks. Template hardening in a4: `awk '{print $1}'` replaces `tr -d ' '` (the
  observed quoted-space transcription-rot point) and the body append prefers a
  quoted heredoc over echo. a5's order sentence: manifest first, self-test next,
  sweep last.
- **N7 — seal completeness reconciliation (span-start, new a4c; mechanical).**
  Placeholder grep ("To be appended", `pending measurement` past its window) +
  unbacked "embedded/shown above" reference check over the sealed artifacts, plus a
  session-scoped walk of PENDING items' artifact sets. Hosts N1's deterministic
  subset; N1's semantic half deferred (trigger: class recurs after N2+N3+N7 ship).
- **N3 (sender twin) — durable-duration rule (span-start preamble).** One sentence,
  word-for-word twin of the span-receive line: durations/deltas in durable files
  are computed from two instrument-quoted transcript timestamps, or omitted —
  never estimated from feel.
- **N9 (sender) — destructive-action precheck block (span-start body-writing guidance).** A body
  carrying a pending delete/purge/rollback/overwrite must state the gating
  caps/limits with numbers, deadline coupling vs decoupling, and the verification
  method at the granularity the decision needs (founding: a SEV1
  false-certification feeding a delete consent).
- **S7 refinements — model-attribution template comments (span-start).** Addenda
  appended in a later window state their own writing model (or explicitly inherit
  it); model_switch notes record the base model id with any harness variant suffix
  (e.g. `[1m]`) noted in the same line. Receive-side twin comment pending sync.
- **N5 — de-stale hardening, folded into the existing step-2 pass (span-start; no
  new passes).** The step-2 grep list gains the old VALUES being corrected (shas,
  counts, dates — not just state words); the same pass sweeps the same file being
  edited for superseded paragraphs left contradicting an appended update; a copy
  census fires only when a fix changes a value; one authoring line: mutable
  counts/states in secondary stores are POINTERS to the canonical store, not
  copies. Cost: model-attention added to every span-start step 2 — the post-merge
  rescan measures the delta. The de-stale structural-redesign question
  (cycle4-prep-brief, "De-stale structural redesign" item) stays armed with the
  corrected trigger: the **stale-index-state-claim class** recurs after this
  hardening ships.
- **Receiver completion signal (S1+N6, cycle-4).** `/span-receive` step 5 now closes
  with a mandated terminal line, emitted before any downstream work:
  `SPAN RECEIVE COMPLETE — run=<id>, battery=<matched>/<run>-of-<total>, next action: <one line>`.
  The three-part battery headline makes a blocked or skipped row a visible third
  state, never a pass (a `battery=5/5` over a 6-row battery read as a full pass in
  the field); `next action:` admits externally-gated landing states
  ("oriented-and-awaiting <trigger>"); and a NON-OPTIONAL end-of-turn repeat — "span
  artifacts may trail in; the receive itself is closed" — covers trailing background
  span tasks, the load-bearing half per the second live user report (a receiver that
  HAD emitted the line still left the thread illegible). Dev-mode feedback files
  quote the emitted line verbatim. The step-1.7 acceptance flip's battery argument
  uses the same headline — one format, one source of truth. The close block is
  deliberately unnumbered (the literal "sanctioned by /span-receive step 5" string
  embeds the step number).
- **Acceptance helper prints the exact `ACCEPTANCE:` line it wrote (N3, SEV1-closer,
  cycle-4).** The flip helper's old confirmation ("acceptance flipped") omitted the
  written line — the blank a receiver was observed filling with a fabricated
  timestamp in a durable file. The writer now pastes the echoed line, never retypes.
  Companion rule in the time-from-instruments preamble: a duration or delta written
  into a durable file is computed from two instrument-quoted timestamps that both
  appear in the transcript, or omitted — never estimated from feel. (The identical
  twin sentence lands in span-start with cycle-4's sender PR.)
- **SPAN-META mint ordering (N10, cycle-4).** The receive mint is explicitly ordered
  AFTER the handoff body is located and its `SPAN-RUN:` line read this session —
  `links=` never carries a placeholder (a mint batched ahead of the body read was
  observed to seal `links=PENDING` into the marker).
- **Concurrent-writer liveness probe (N4, cycle-4).** Before appending to a feedback
  file the session did not create: fresh mtime check immediately before the write;
  "process exited + artifact incomplete" does not imply the session is dead. The
  founding near-miss was contained by the Edit tool's modified-since-read check —
  this codifies the protocol for the heredoc-append path that check does not cover.
- **Marker-emission completeness (N2 receive half, cycle-4).** Every dispositioned
  audit or measurement finding gets its own `[SPAN-CATCH …]` marker at disposition
  time — or an explicit one-line no-marker rationale in the feedback file;
  the marker's `seam=` (catch) or `caught_by=` (near-miss) reflects the account
  itself, never a default. (The sender twin, same wording, lands with cycle-4's
  PR-D.)
- **Compound-claim decomposition in the step-4 probe (N9 receive half, cycle-4).**
  Compound load-bearing claims split into atomic parts before dispositioning
  defended/inherited — a battery row defends only what its command actually touched.
- **S7 refinements (cycle-4).** The `model_switch` template comment now states that
  addenda appended in a later window state (or explicitly inherit) their own writing
  model, and that a harness variant suffix (e.g. `[1m]`) is noted in the same line as
  the base model id. (The span-start twin comment gets the identical sentences in
  cycle-4's sender PR.)

### Docs
- **Failure-modes rows 29–32** (`skills/span/handoff-failure-modes.md`): mid-span
  governor/hook collision (defended — seam-read manifest + pre-stamp re-hash);
  content-scanning guard false positive (partial — exclude-the-line workaround +
  disclosure); instrument-silent-write and
  concurrent-writer-assumed-dead (both defended by mechanisms that ship in the
  cycle-4 receive-side completion-signal PR — the acceptance-flip helper printing
  the exact `ACCEPTANCE:` line it wrote, and the liveness probe before
  cross-session appends; merge that PR first).
- **S10 spec candidate merged** (PR #26, docs-only): seal-time self-test that the
  FIXITY-COMMAND embedded in a handoff body is rerunnable from the body text.
  Candidate only — cycle-4-gated like S1–S9.

## 0.5.2 — 2026-07-02 — instrument hardening (parser-only; skill text untouched)

Three instrument-integrity defects, all found by the third 2026-07-02 dogfood (the first
of released v0.5.1) and its maintainer review — each confirmed empirically by parsing the
day's real transcripts, each fixed in `tools/span-cost.py` (parser v2.0 → v2.1), each
provable against the same transcripts that exposed it. Released 2026-07-02 after the
fourth same-day dogfood — the first live round trip ON this build — returned zero
operationally significant findings: all three fixes confirmed against the round trip's
real sender + receiver transcripts (the CEO's quiet-round release gate; the four rounds
yielded 6 wording fixes → 2 wording fixes → 3 parser defects → 0). Skill behavior is
untouched — these are measurement-layer fixes.

### Fixed
- **Run-id correlation loss — root cause RESHAPED, then fixed.** 3 of 4 v2 history rows
  carried the literal `$_RUN` as `run_id`. The accepted diagnosis (writer forgot to paste
  the minted id) was WRONG: the sender of the day's third handoff pasted correctly and
  still got a corrupted row. Actual mechanism: when mint + echo share one Bash call — the
  skill template's own recommended form — the transcript stores the *command string*
  unexpanded (`run=$_RUN version=$(git …)`), and v2.0 scanned command strings first with
  first-well-formed-wins. v2.1 prefers the marker's *expanded tool output* (echo-result >
  command > other results) and skips template-form candidates (`$…`/`<placeholder>`
  identity values); a never-expanded META is a warned null, not a `$_RUN` row.
  Consequence recorded: cycle-4 prep-brief §2.1 candidate fix (b) ("emit the META in the
  same call that mints `_RUN`") was the CAUSE, not a cure — see the §2 addendum.
- **Post-window catches silently dropped.** Confirmed live twice (the devbuild receive's
  measurement catches; the third dogfood's own row: `catch_count=0` despite a well-formed
  emitted catch). v2.1 attributes catches/near-misses SESSION-WIDE by run-id join —
  a marker whose `run=` equals a run's recovered id joins that run wherever it was
  emitted; markers without a usable id keep v2.0 window attribution; foreign-id markers
  outside every window (embedded copies read from feedback files during reviews) are
  counted as orphans on stderr and attributed nowhere. COST windows are unchanged.
  Additive per-marker fields: `marker_run_id`, `in_window`.
- **Ghost runs from double/abandoned invocation.** Observed: `/span-start` typed, `/model`
  run 12s later, `/span-start` re-typed — v2.0 counted a 12-second zero-token "run" plus
  the real one. v2.1 coalesces (a) same-skill re-detection with no human prompt between
  (typed wrapper → its own Skill call) and (b) an abandoned same-skill start with zero
  assistant events, superseded by the re-invocation — noted on the surviving run's
  warnings, never silently. An abandoned start with no re-invocation stays visible.

### Added
- **`--rebuild-history FILE`** (requires `--scan`): replaces the history file with the
  fresh scan (backed up first, atomic rename), carrying forward every old row whose
  transcript this scan did not re-parse — deleted from disk OR outside the scan root —
  tagged `carried_forward: true` (the visited-set rule; a first draft carried only
  deleted-transcript rows, so a partial scan would have silently dropped live rows —
  codex adversarial-review finding 1, fixed before merge). Needed because a parser fix
  changes what rows look like and `--append-history`'s dedup key would duplicate
  re-derived runs rather than correct them. Refuses to run on a zero-run scan.
  Executed 2026-07-02: 124 rows (was 122), zero `$_RUN` rows remain, all three same-day
  sender→receiver `links=` chains resolve, backup kept.
- Tests: 71 assertions (was 32; both counts from the suite's own PASS counter —
  a first-draft "was 38" was a hand-typed miscount caught by re-deriving, same failure
  class the 0.5.1 entry records) — regression fixtures for all three defects are
  modeled on the real transcripts that exposed them, plus fixtures pinning each
  adversarial-review finding; `analyze_events()` is now the single pipeline shared by
  `main()` and the tests.

### Adversarial review (codex, cross-model) — 3 MAJOR findings, all real, all fixed pre-merge
1. `--rebuild-history` carried only deleted-transcript rows, so a PARTIAL `--scan`
   silently dropped live rows it didn't re-derive → visited-set rule (carry everything
   this scan did not re-parse).
2. The echo-result channel test (`'SPAN-' in command`) let `grep`/Read output rank as
   authoritative — a foreign META read from a file could become a run's identity, and
   read-in foreign catches could window-attach → emission channels are now
   `MARKER_RE`-matched commands and their outputs; plain 'result' text never supplies
   META and never window-attaches (id-join or orphan only).
3. Transcript-global raw dedup collapsed an identical fallback marker emitted in two
   different runs into one count → dedup is per (raw, attribution target); invalid/
   template/orphan counting stays once-per-raw.

### Measurement notes
- parser_version `2.1`; schema_version stays 2 (additive-only holds — new keys only).
- One inference from the maintainer review was corrected by its own arithmetic check
  before landing anywhere durable: the pre-rebuild 122-row history contained NO ghost
  rows (today's ghost postdated the last append) — the ghost class was real, the claimed
  existing pollution was not.

## 0.5.1 — 2026-07-02 — dogfood fixes (wording only, no new mechanisms)

Eight text defects from the first two dogfoods, both same-day: six from the v0.5.0
release dogfood (start→clear→receive on Opus 4.8), two more from a second dogfood of
the unreleased dev build `v0.5.0-2-ge31e7dd` (CEO-authorized tight-cycle checkout of
the release worktree at the dev commit — the second run existed to exercise the six
fixes and find more friction; it validated four of the six on first contact and
surfaced the two below). Feedback reviewed on Fable 5 per the cycle-3 forward plan.
Every fix closes a defect observed live; complexity-ratchet cost: +96/−25 lines
(net +71) across the two SKILL.md files — wording only, no new mechanisms, steps,
or tools (count from `git diff --numstat` vs main; an earlier "~20 lines" estimate
for the first six was a hand-typed undercount the adversarial review caught).

### Fixed — from the second (dev-build) dogfood
- **Frontmatter `description:` fields join the de-stale walk** — for every memory
  file the session touched, the YAML `description:` is reconciled against the body's
  end-state by name. A fixed body over an unfixed description recurred THREE times in
  two consecutive dogfoods (cycle-3 record at v0.5.0; release-model on the dev-build
  run; cycle-3 record again — re-staled by the very session that fixed release-model,
  caught by the dev-build receiver). Vigilance does not hold this line; only the
  mechanical walk does. (Dev-build sender candidate 1 + receiver confirmation.)
- **`# RECEIVER-TIME expectation:` is now the standard tag for battery rows whose
  expected value does not yet hold at the step-3 audit** — form: `the expect: value
  is the receiver's; a mid-run (pre-seal) audit sees <Y> — flag only if the pre-seal
  world contradicts <Y>`; two named audiences, the receiver's value living only in
  the row's `expect:` (the tag points at it instead of restating it — no second
  copy to diverge). The Seam-A prompt template teaches the auditor the convention;
  span-receive names the row's `expect:` as the receiver's value. Closes both
  observed failure halves: mid-run Seam-A false-positives on receiver-time rows
  (rows 4 & 6 flagged — row 4 despite an ad-hoc annotation, row 6 untagged) and a
  two-number free-form note reading as a self-contradiction at receiver-time.
  (Dev-build sender candidate 2 + receiver finding 1 — same root, sender-side and
  receiver-side; tag boundary and pointer form corrected by the second adversarial
  review round — the drafted "post-seal-only" trigger literally excluded the
  observed row-4 case, and the drafted `receiver sees <X>` restated the expect:
  value it was meant to disambiguate.)

### Fixed — from the first (v0.5.0) dogfood
- **Instrument-timestamp rule (C5) split by risk** — the absolutist "never retype"
  form made every Write-tool-authored handoff body technically non-compliant (the
  Write tool cannot expand `$(date)`), eroding the rule where it matters. Now:
  causal/ordering times + ALL durations stay shell-appended, no exceptions;
  provenance dates in a Write-tool artifact may be copied verbatim from a `date` run
  in the SAME turn — the seam is a time produced *without* the instrument (memory,
  earlier turn, "adjusted"), not a same-turn verbatim copy. (Sender finding 1.)
- **Battery expectations are authored for receiver-time, not authoring-time** — new
  battery design rule: fold the run's own future writes into expected values or
  annotate the row. The dogfood battery's `expect: 0 live` was falsified by the
  sender's own step-4 feedback file, and its audit-dir row reads as a false partial
  in-run (`subagent.md`/`COMMITTED` exist only after seal). One rule covers both.
  (Sender finding 3 + receiver finding 1 — same root class.)
- **Acceptance-flip battery argument must be derived, not summarized** — counts come
  from the per-row report, mismatches are named in a parenthetical, and each
  mismatched row must reconcile with its `[SPAN-CATCH seam=battery]` marker. The
  helper takes a free string it cannot check; a receiver typed `5/5` over a 6/7
  reality (caught on self-review — the receiver near-miss).
- **Measurement-pass codex launch: stdin handled + timeout** — an argv-only
  `codex exec` from a non-interactive shell hung silently at "reading additional
  input from stdin"; span-receive now carries the same invocation guardrails
  span-start's Seam-A template already had. (Receiver addendum.)
- **De-stale walk: token-grep is not the whole walk** — every MEMORY.md index line's
  *state claim* is reconciled against the session's end-state; four stale index lines
  survived a token-grep de-stale and were caught only by the audit. (Sender
  near-miss.)
- **Emitted `[SPAN-*]` markers must be embedded verbatim in feedback files** (both
  skills' embed-the-evidence rule) — a marker claimed-but-not-embedded is the
  majority finding class across three audited runs.

### Deferred (with triggers)
- Effort attribution across a mid-session `/model` switch (sender finding 2) → the
  cycle-4 prep brief (measurement-layer design, not a wording fix).
- De-stale structural redesign beyond the wording fix → cycle-4, if the
  stale-index-state-claim class recurs in the corpus.

## 0.5.0 — 2026-07-02 — review cycle 3 · concurrency fix · measurement layer part 2 · evidence & feedback-form redesign

Everything from review cycle 3 — the largest intake yet (68 feedback files, 24 complete
round trips, 91% non-span usage; 312 catches, 123 near-misses) plus a 12-vein research
wave building on the cycle-2 corpus. Review + decisions: `docs/cycle3-review.md` (PR #18);
build: PR #19 (Waves A–C, two codex adversarial passes — 7 + 10 findings, all
dispositioned). The review itself ran 16 days past its own backstop, which became a
shipped fix (the review-debt governor below).

### Fixed — concurrency (Wave A; the corpus's clearest build defect)
- **Audit artifacts are now structurally collision-proof:** per-project, per-run
  namespace (`~/.claude/audits/<proj>/<run-id>/`), run ids minted from process entropy
  (never model-chosen, never a live `git rev-parse` — both misresolved under concurrent
  sessions), stamps passed inside prompts (never a fixed `/tmp` path), cwd pinned before
  seam launch. Observed incidents this class kills: a codex audit returning another
  project's findings; a clobbered Seam-B audit file; a `/tmp` stamp overwritten mid-audit.
- **Committed artifact is the ONLY audit success signal:** write-tmp → validated gate
  (`AUDIT-FOR` header + `AUDIT-COMPLETE` trailer + size) → atomic rename, fail-closed on
  macOS `mv -n` semantics; run-level `COMMITTED` stamp; one backgrounding mechanism only.
  Exit codes and completion notifications are observed liars (two 0-byte "exit 0" audits).

### Added — measurement layer part 2 (the held 0.5.0 core)
- **Near-miss/catch instrument:** skills emit `[SPAN-META]` / `[SPAN-CATCH]` /
  `[SPAN-NEARMISS]` markers at the moment of each event; harness-timestamped, so times
  cannot be fabricated after the fact. Per-run correlation ids link a receive to its
  sender run. **Immunity rule:** self-disclosed near-misses are diligence, never findings.
- **`tools/span-cost.py` schema v2** (additive-only; dedup key unchanged — invariance
  proven against all 118 existing history rows; 32-assertion test file): marker
  harvesting, `catch_count`/`near_miss_count` on every row (clean runs are the
  denominator), `run_id`/`span_version`/`effort`/`tier`/`link_run_id`, `parser_version`.
- **Review-debt governor:** `--check-triggers` prints NOMINAL/CAUTION/EXHAUSTED from
  filesystem ground truth (unreviewed count + days since `--record-review`); both skills
  surface it; EXHAUSTED forbids "all clear" framing. Replaces memory-held trigger rules.

### Added — timestamps, evidence, seal (Waves A+C)
- **Instrument-sourced timestamps:** every time value in durable records is appended by
  the shell; no self-reported durations anywhere (a model-typed duration is the
  fabrication seam wearing a form field — two critical incidents); corrections are
  append-only + grep-the-old-value propagation.
- **Seal package:** bounded tracing pass (footprint → handoff — the omission direction no
  vouching audit can see), `FIXITY-COMMAND`/`FIXITY-EXPECTED` manifest (receiver re-runs
  and diffs), subsequent-events sweep ordered last; `</content>` writer-tic grep.
- **Evidence partitioning:** session-only facts → verbatim fenced `[E#]` embeds;
  re-derivable world-state → check + expected value, never an embedded copy (embedded
  copies are the staleness generator). Battery rows gain on-fail actions
  (LOG/SURFACE/ASK/BLOCK), baseline+rate form for time-varying rows, and a ban on bare
  pass-count headlines; audit findings graded CONFIRMED/SUSPECT/INFO with a one-resample
  debounce and a two-round stop bound.

### Changed — feedback files + policy (Waves A+C)
- **YAML front-matter on dev feedback files** (identity, severity SEV1–3, theme codes +
  `new:` escape, near-miss flag, run-id join keys — NO clock fields); **SEV1 streams**
  into the handoff READ FIRST + user chat the same session, never waiting for a batch.
- **Seam-A cost carve-out:** if codex would bill a user-protected quota, or is
  mechanically unavailable (evidenced), substitute a fresh-context Claude agent under the
  same commit protocol — never silently skip, never burn a protected resource. Seam
  de-correlation rule: agreement between seams never upgrades an evidence class.
- Handoff bodies gain `SPAN-RUN` / `RETENTION` / `ACCEPTANCE` header lines; receivers
  flip acceptance in place (orphan detection, issue #9 mitigation); same-day handoff
  filename collisions get an explicit supersede protocol.
- **Deliberately rejected this cycle** (recorded with reasons in `docs/cycle3-review.md`):
  self-reported duration fields; any seam/battery trim off the 43% cost number (instrument
  first — trims are 0.6.0, gated on ~60 instrumented runs + a sampling floor); cron-based
  refresh; cryptographic timestamping.

## 0.4.0 — 2026-06-09 — review cycle 2 · measurement layer part 1 · release-model change

Everything from review cycle 2 (Waves 1–2 + the Wave-3 designs + the T8 redesign), the
writer-model provenance stamp, the first piece of the measurement layer, and a change to
how span is released locally. Sections below are the cycle's individual change sets.

### Added — measurement layer part 1 (PR #15)
- **`tools/span-cost.py`** — read-only transcript→cost parser: per-run wall-clock split
  into unattended / user-idle / suspect-gap, per-step phase timing from span-start state
  marks (failed marks excluded via tool_result errors), token usage deduplicated by API
  requestId, tool histogram, per-model API-call split (the model-tier axis), `--scan` +
  deduplicated `--append-history`. Codex adversarial review: 12 findings, 9 fixed,
  3 documented as stated semantics. First dataset (41 runs · 8 projects · 3 models):
  span-start median 16.0 min unattended; span-receive median 3.8 min; the dual-seam audit
  is a median 41% of span-start unattended time.

### Changed — local release model (decided at this release)
- **Live install now points at a tag-pinned release worktree** (`span-release`, detached at
  the release tag), not the development working tree. The old symlink-to-working-tree
  install meant every checked-out dev branch was instantly live in every project (observed
  in dogfooding: a feedback file recorded the leak the day before it was caught —
  under-escalated, which itself argues for the near-miss log). Merging to main no longer
  ships anything; `git checkout v<X.Y.Z>` in the release worktree is the explicit,
  reversible release act. README install section rewritten accordingly.

### Added — docs
- `docs/cycle2-research-findings.md` — the 22-discipline cross-discipline research digest
  that re-founded the efficiency eval (7 convergences, decision framework, anti-patterns).
- `docs/cycle2-final-eval.md` — the original line-count eval, preserved under its
  SUPERSEDED/ADVISORY banner as the record of what was re-founded away.

### writer-model provenance stamp

### Added
- **Writer stamp (mandatory) on every handoff body and feedback file** (CEO, 2026-06-09):
  the writing agent names its exact model ID + harness — in the handoff body's **title line**
  (`sender: claude-fable-5 via Claude Code`) and as the line after every feedback file's
  build stamp (`Writer: claude-fable-5 via Claude Code`); receivers add a fixed
  `Sender model:` line echoing the body's stamp (or `unstamped (pre-0.4.0 body)`). WHAT
  wrote an artifact is provenance of the same rank as which build wrote it: model-tier is
  now a span design axis (weaker models may need heavier guardrails for the same safety),
  and the research corpus needs writer identity to calibrate against. Self-reported by
  design — the harness exposes no model env var; the explicit unknown form
  (`unknown — not exposed in context`) replaces guessing. Cross-check: for handoff bodies
  the `SENDER TRANSCRIPT` breadcrumb makes `tools/span-cost.py`'s recovered model a direct
  audit; for feedback files the transcript link is indirect (date + source token).

### T8 redesign: ask-permission, not always-block (review cycle 2)

### Changed
- **T8 governance reframed from an always-block hook to ask-permission per edit** (CEO,
  2026-06-09). The Wave-1 design — an always-on `PreToolUse` hook hard-blocking every agent
  edit to `~/.claude/CLAUDE.md` with an env-var override — was rejected: edits to global config
  are sometimes correct, a hook can only allow/deny (never *ask*), and blocking-by-default
  inverts the right default. The defense is now: the agent **asks permission per edit** (naming
  the file, via `AskUserQuestion`); the harness gate already prevents silent global edits. The
  hook is **not installed**; `docs/wave1-t8-governance-lock.md` rewritten; the rejected script
  lives in git history (PR #10). The global "Complete-then-ask" section was removed from
  `~/.claude/CLAUDE.md` (with explicit per-edit permission), completing the governance relocation.

### Wave 2 (part 2): evidence-invariant SKILL additions (review cycle 2)

The structural-enforcement half of Wave 2 — turning "embed evidence" from an instruction into
a shape the receiver fills. Net additions weigh against span's per-run cost; that tradeoff is
settled in the cycle's final efficiency-evaluation phase, not per-feature.

### Added — `span-receive`
- **T1 — evidence skeleton (step 1).** The verification output is now a fixed, claim-centric
  table (claim | evidence class | evidence | does-NOT-verify) so evidence is supplied, not
  narrated. `evidence class` ∈ **defended / inherited / attested / absence**. Names the gaps
  0.3.0 left: **absence-as-evidence** (the command that returned empty WITH its count, not a
  blank cell), the **inherited** class, the **attested** class (defended-that-it-was-*said*,
  not that it's *true* — truth stays unverified until checked), and an **instrument-faithfulness**
  note (name the arithmetic basis — a faithful copy of a lying instrument is still wrong, mode 24).
- **T7 — generation-counter gaps (step 1).** A *third* verify outcome — "evidence reshaped the
  claim" (record the reshaped claim, not the original ✓'d); "×1 is not due diligence"; and a
  **dormancy probe** (age axis — probe load-bearing inherited claims when the prior handoff is
  more than a few days old, even at ×1).
- **T13 / T11 / T14 / T9 — report-layer rules (step 3).** Name the memory hole, never fill it
  (user-references-to-unrecorded-events are the hole-detector → offer the transcript breadcrumb,
  don't confabulate, mode 22); surface a cross-project handoff↔folder mismatch loudly; Layer A
  vs READ-FIRST reconciled (a doc you actually opened moves to Layer B for that read); talk to
  the human in plain language by default (the body stays technical).

### Added — `span-start`
- **T2 / T3 — battery-authoring rules (step 1).** Empty-input exit-code trap (`tail`/`head`/`jq`
  exit 0 on empty → `|| MISSING` never fires; `grep` exits 1, the opposite; `| wc -l` masks
  upstream failure — assert the value or set `pipefail`); one **consent-cheap** probe per
  load-bearing claim (the receiver runs it under its own permissions); "attribute vs detect?";
  reserve "functional" for behavior-exercising checks; one trigger per pending action.

### Wave 2 (part 1): reference-file refactor (review cycle 2)

Structural refactor of the three shipped reference files span reads at runtime — making the
taxonomy honest about how completely each mode is defended, and capturing the failure modes
this cycle surfaced. (The heavier Wave 2 piece — the SKILL-level evidence-invariant
step-additions — is intentionally separate, since it changes span's per-run weight and wants
CEO visibility.)

### Changed
- **`handoff-failure-modes.md`:** rows are now **numbered** (1–26), so the routing-guidance
  footer references (`modes 1, 3, 21…`) resolve. Added a **Provenance** column (corpus `#N` /
  `dogfood` / `audit-derived`) and a **Status** column (**defended / partial / open**) — a
  uniform "defended" hid that several modes are only partially covered (e.g. silent-receive's
  cross-worktree case is issue #9; the convention-in-no-store case is inherently hard). Added a
  `cmd-1`/`cmd-3` legend.
- **`handoff-fact-inventory.md`:** added three **fields** (not categories — the 15 stand):
  **consent/authorization grade** (authorship + world-vs-instance-fact + scope + consumed),
  **dormancy/staleness clock** (age-of-prior-handoff → probe inherited claims past a few days),
  **concurrency/other-live-agents**.
- **`handoff-action-ledger-template.md`:** added a **time axis** to the Tool-calls table (a
  check's freshness decays) and a **fifth bucket — synthesized/derived** (a conclusion combining
  several facts, traceable to no single tool call; was previously forced into a wrong bucket).

### Added — new taxonomy entries (observed this cycle)
- **22 narrative-substitution / confabulation-to-fill-holes**, **23 world-vs-instance-fact
  flattening** (a mechanical block recorded as the consent state), **24 instrument-unfaithfulness**
  (faithful evidence from a lying instrument), **25 feedback-file stale-top**, **26 shared-worktree
  gate ownership**.

### Wave 1: keystone + safety (review cycle 2)

First wave of review cycle 2 (the approved tiered roadmap). Thesis of the cycle:
instructions have saturated — the gain now is **structural enforcement (guardrails, not
judgment)**. Raw dev-feedback stays local; decisions in `docs/PLAN.md` and
`docs/wave1-t8-governance-lock.md`.

> **Versioning + queue archival left to the CEO at merge.** Per the plan each wave is one
> minor bump and "reviewed feedback is archived before any bump," but the `c77a8b0` cycle-2
> feedback set is also referenced by Waves 2–3, so the right moment to archive it (and the
> bump number) is a lifecycle call the autonomous build deliberately did not make. 1f
> already archived the **cycle-1** set (`a79f41c` + pre-stamp → `dev-feedback/reviewed/`).

### Changed — the keystone (one step-5 rewrite closes three live findings)
- **`span-start` step 5 rewritten "seal first, then ask."** Finalize now persists every
  artifact, marks the step (releasing the Stop gate), and declares the handoff **sealed and
  ready** in one unhedged line **before** any optional question — closing the
  `/clear`-before-seal window where a closing message mentioning `/clear` invited an early,
  lossy clear. The optional close is now **plain text and non-blocking** ("you can `/clear`
  without answering"), split into a both-modes conventions line and a dev-only span-experience
  line — never `AskUserQuestion`. (Folds in issue #8: finalize questions optional +
  non-blocking + plain-text.)
- **Routing scoped away from global config.** The old step-5 instruction to "route anything
  surfaced to global `CLAUDE.md`" — the root of the 2026-06-06 governance breach — is replaced:
  a project convention goes to *that project's* store at the user's direction; span feedback
  goes to `dev-feedback/`; **global `~/.claude/CLAUDE.md` is never auto-written** (a
  cross-project global edit requires the user to name that file themselves).
- **`span-receive` step 5** mirrors the optional + non-blocking + plain-text principle: any
  closing question to the user is plain text, never gates "proceeding to the work," and an
  autonomous/away handoff proceeds on evidence.

### Added — safety
- **T8 governance lock (built, not armed): `block-global-claudemd-edit.sh`** — a `PreToolUse`
  hook that blocks agent `Edit`/`Write`/`NotebookEdit` to the **global** `~/.claude/CLAUDE.md`
  (matched by inode + case-insensitive path; user-only env-var override). It closes the
  *observed, accidental* breach vector and documents its limits honestly (Bash writes are not
  intercepted; not self-protecting against a determined agent) — a guardrail, not an
  adversarial sandbox. CEO decision: **always-on (every project)**, narrowed to that one file.
  Shipped as a ready-to-install artifact in `docs/wave1-t8-governance-lock.md`; the CEO arms
  it (claude-toolkit + `~/.claude/settings.json`) at merge.
- **Transcript breadcrumb (Wave-1 foundation).** `span-start` now records this session's own
  transcript path (`SENDER TRANSCRIPT:`) in the handoff body, identified deterministically by
  `$CLAUDE_CODE_SESSION_ID` (no newest-file guessing), so a future receiver can look up the
  original conversation instead of confabulating; writes `unavailable` rather than a guessed
  path when the session id is absent. On-demand lookup + the sender tail-sweep remain Wave 3.

### Changed — de-stale & dual-seam hardening
- **De-stale widening (`span-start` step 2).** Re-read now also covers the topic memories the
  session touched, and applies "fix by search, not by memory" — grep every copy of a changed
  fact (memory body + MEMORY.md pointer line + CLAUDE.md). Warns against gratuitous
  "current as of" re-dates that dirty the tree.
- **Codex fence tightened (`span-start` step 3).** The Seam-A prompt now also refuses any path
  under `~/.claude/projects/` not in the explicit artifact list (cheap insurance; the fence
  held 7/7 in audits).
- **Seam symmetry recalibrated.** Docs now state plainly that neither seam is the stronger —
  they are complementary and day-dependent — so the "weaker" one is never skipped.
- **Audit/feedback filename collisions reduced.** Audit artifacts carry a
  `timestamp-project-scope` stamp (`%Y-%m-%dT%H%M%S` + project/worktree token), separating
  sequential same-day runs and different worktrees/projects; the residual case (two runs in
  the same worktree within one second) matches the documented same-worktree-concurrency
  limit. Feedback `<source>` must be a distinctive project/worktree token.

### Chore
- **1f — archived the cycle-1 reviewed feedback** (7 `a79f41c` + 3 pre-stamp/legacy →
  `dev-feedback/reviewed/`), dropping the live queue toward the cap. Local-only, gitignored.

## 0.3.0 — 2026-06-05 — first full review cycle: evidence-embedding + efficiency batch

First update produced by a full feedback-review cycle: 6 dev-mode feedback files
(two complete sender→receiver round trips + two singles, across three projects, all
on build `a79f41c`), reviewed and distilled per the release-cadence loop. Raw
feedback stays local; decisions in `docs/PLAN.md` §Review cycle 1 update.

### Fixed
- **Seam A codex template hung without a stdin redirect** — from non-interactive
  shells, `codex exec` waited on stdin until the 600s timeout fired, leaving a
  0-byte audit file (hit live; cost a silent 10 minutes). `</dev/null` added, plus
  an explicit "verify the audit file is non-empty" check.
- Stale `project_v2_research_pivot.md` reference in PLAN's receiver spec — that
  memory never carried the load; the `CANONICAL:` line (below) replaces implicit
  canonical-doc naming.

### Changed — efficiency (cut redundancy, keep the best-formed variant)
- **Seams run in parallel** (codex in background while the sub-agent works) with
  **declared lanes**: Seam A filesystem-only (cross-doc consistency, dates, counts,
  framing; abstains on network claims by design), Seam B fresh-context semantics
  (writer-invested assumptions, omissions, chat-surfaced conventions — its
  irreplaceable half) plus live-world execution (battery, `gh`/network, freshness).
  First seam overlap was observed this cycle; the lanes redistribute the
  *mechanical* checks only — neither seam's semantic perspective is cut.
- **The battery is executed once, by Seam B** — the writer authors it; fresh context
  is closest to receiver conditions ("batteries need execution, not authorship").
- **Step-1 body is explicitly a DRAFT** — polish once after the seams, not before
  (one run re-edited a polished body 5+ times as findings landed).
- **Incremental-persistence posture documented:** route facts as they happen and the
  pre-/clear walk becomes confirmation, not bulk writing.
- Receiver measurement pass: hand codex the handoff body alongside the feedback
  file; may run in the background (observed zero wall-clock cost).

### Added
- **Embed-the-evidence (mandatory) in feedback files:** raw battery outputs, probe
  statuses, before/after quotes — in two audited runs the majority of measurement
  findings traced to evidence living in chat only, making the artifact unauditable
  standalone (feedback-layer marker substitution, now in the taxonomy).
- **`CANONICAL: <path>` line** in the handoff body's READ FIRST block.
- **Generation counter on inherited-unverified claims** (`relayed unverified ×N`);
  at ×2+ the receiver verifies or escalates — one claim reached two generations
  unchecked this cycle.
- **MEMORY.md over-limit = de-stale failure:** the harness truncates the
  always-loaded index (~24KB observed); an index meant to be fully projected was
  silently partial in one run.
- **Battery design rules:** per-claim coverage; "does NOT verify" annotations;
  inline trap-disarming; guard-then-probe where absence is the signal (an auth
  failure also 404s); `grep -n`-pinned line numbers; prose-count rule extended to
  MEMORY.md pointer lines.
- **"Oriented-and-awaiting" named as a legitimate landing state** — when all pending
  actions are trigger-gated, awaiting the trigger IS the correct next action.
- Suggested-skills rules: only receiver-fireable names; explicit "none apply."
- Fix-by-search rule: multi-copy facts get grepped, not fixed from memory (a second
  inverted-fact copy survived a context-by-context fix this cycle).
- Dated environment quirks added to fact-inventory category 2.
- **Four failure modes added to the shipped taxonomy:** ambiguous residence wording
  read expansively under momentum (promoted from dogfood #1, root of the 0.2.0
  privacy incident); feedback-layer marker substitution; always-loaded index
  truncation; multi-generation inheritance hardening.
- Cross-worktree fallback renamed in plain language (**Bash inline-content write**,
  with "heredoc" as the parenthetical) + a sanction comment required at the call
  site, so the transcript shows the authorization chain; the new-files-only letter
  extended to same-session closeout of files you created (matching its spirit).

### Process
- Batch-size rule for future review cycles: review when a build change is pending OR
  ≥2 independent round trips have accumulated, whichever comes first (~10–12 file
  readability cap). This cycle: 6 files ≈ 2% of context; the strongest finding
  needed 3 independent receivers to converge.

## 0.2.0 — 2026-06-05 — post-dogfood fix batch

First update produced by span's own feedback loop: dogfood #1 (span repo, sender +
receiver halves) and an independent same-day run on a second project. Raw feedback
stays local in `dev-feedback/` (git-ignored, never pushed); decisions recorded in
`docs/PLAN.md` §Post-dogfood update.

**Acknowledged oversight:** dev-mode feedback recording defaulted OFF on span's own
development machine. Three consecutive runs lost — or nearly lost — their feedback at
`/clear`; two were reconstructed post-hoc only because the user intervened. The user
named it correctly: span's oversight, not a user configuration gap. Fixed the simplest
way first: `SPAN_DEV_FEEDBACK=1` is now set persistently on the dev machine, and the
skill documents this as the standing setup for contributor machines.

### Changed
- **State directory moved** from `~/.claude/skills/span/state/` to
  `~/.claude/span-state/` — symlink installs leaked runtime state into the span repo's
  working tree (found by the verification battery on first contact).
- **Stop gate tolerates active-handoff turn ends** (30-min grace on step progress,
  `SPAN_GATE_GRACE_S` to tune). The harness fires Stop at every assistant-turn end,
  not just session close; the old gate blocked normal mid-handoff conversation,
  including the step-5 question to the user.
- **Seam A (codex) stderr separated** from the audit file — a `2>&1` capture buried
  ~40 lines of findings under ~1,100 lines of hook noise.
- `/span-receive` step 5: feedback file written **at the step** (dev mode), auditable
  by a recommended codex measurement pass — the dual-seam strengthening the first
  measurement called for (catch count flat vs baseline, severity down).

### Added
- **Feedback is local-only, enforced:** `dev-feedback/` is git-ignored — raw feedback
  is never committed or pushed (it contains personal project details). Distillation
  into the shipped reference files is the sanitization boundary. (Codex challenge F3
  + user directive; an early revision of this very branch briefly committed raw
  feedback and was history-rewritten to remove it.)
- **Build stamp (mandatory)** at the top of every feedback file — the span build that
  produced it, so maintainers can judge relevance per build.
- **End-of-experience addendum (mandatory)** closing every feedback file — first write
  captures the middle of the experience; the addendum captures the rest.
- Body-writing rules: never assert absence in prose (extend computed-check rule from
  counts to existence claims); remote-destructive pending actions must tell the
  receiver that user authorization names the exact artifact (permission-classifier
  behavior, observed twice).
- Cross-worktree feedback-write fallback documented (Bash heredoc when the
  claude-toolkit hook blocks Write into span's repo from another project).
- Six `/span-start` process clarifications from the second run's deviation list
  (explicit per-category "(nothing this session)", inline severity example,
  read-don't-assume in the de-stale pass, any read-only sub-agent for Seam B,
  sanctioned-deviation disclosure, fold-back as an explicit checklist).

## 0.1.0 — 2026-06-04 — Phase 1 MVP (PR #4)

Two skills (`/span-start`, `/span-receive`), three shipped reference files, Stop-gate
hook. Design: `docs/PLAN.md`.
