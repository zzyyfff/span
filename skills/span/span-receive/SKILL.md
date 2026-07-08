---
name: span-receive
description: Post-/clear handoff receiver. Verifies world-state THIS session, opens the canonical docs with evidence, reports orientation in the three-section template, and runs the open categorial probe (defended / inherited / unverified). Fire as the FIRST action after /clear, compaction, or session start when a span handoff exists.
---

# /span-receive — land the handoff (post-/clear)

You are the receiver of a context transition. Your context was just cleared, compacted,
or freshly started. The handoff exists to land you in a state where your next action is
correct on the first move — but **the orientation below is not bypassable**: a smooth
landing is itself a hazard (verification passing removes the push to actually read),
and "go fast" instructions are the strongest predictor of skipped orientation in the
observed failure corpus. If the user said to go fast or continue autonomously, that
makes this gate MORE necessary, not less.

**Evidence-or-abstention governs every step:** every state claim you relay needs the
evidence under it and a freshness source — or an explicit "inherited, not re-checked."

**Time values come from instruments, never from your head:** any clock time, date, or
duration you write into a durable file comes from an instrument THIS turn — a receiver
documenting a time-fabrication catch was observed to invent two NEW times in the same
addendum. Times a receiver will compare or sequence (acceptance flips, `CORRECTION`
lines, banner dates) are appended by the shell (command substitution in the write
itself). Provenance dates in a Write-tool artifact may be copied verbatim from a `date`
command run in the same turn (0.5.1 — the Write tool cannot expand `$(date)`; shell-append
stays preferred wherever the mechanism allows; the seam is a time produced *without* the
instrument: from memory, an earlier turn, or "adjusted" — and the check is the transcript,
where the same-turn `date` output must exist and match, not the artifact alone). Durations belong to the transcript parser, not self-report — never
self-estimate one. A duration or delta written into a durable file is computed from
two instrument-quoted timestamps that both appear in the transcript, or omitted —
never estimated from feel. Corrections to a wrong time are append-only `CORRECTION` lines,
followed by a grep for the old value across every store touched.

## Step 1: Verify world-state THIS session + open canonical docs with evidence

1. Before any substantive action (cwd-trap defense):
   ```bash
   pwd && git worktree list 2>/dev/null && git branch --show-current 2>/dev/null
   ```
   If the cwd is an empty or stale worktree (`main` while the work lives on a feature
   branch), say so and stop — do not let a sub-agent explore from a wrong root; it will
   confabulate a confident wrong story rather than report "not found."
2. **Find the handoff body via its pointer.** The sender left a pointer line in this
   project's `MEMORY.md` index (harness-projected — you have it without a Read) naming
   the body's absolute path. If no pointer exists, check
   `~/.claude/projects/<project-slug>/memory/` for `span-handoff-*.md` (newest first).
   If neither exists, **fail loudly**: tell the user no span handoff was found for
   this project and stop — do not improvise an orientation from memory alone.
3. **Mint your run id and mark the run** — AFTER the body is located (previous item)
   and you have run `grep 'SPAN-RUN:' <body path>` THIS session (a one-line read just
   for the mint; the full body opening still happens at item 5), and before the
   battery, so early catches can carry it:
   ```bash
   _RUN="$(date +%Y%m%dT%H%M%S)-$$-$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n')"
   _SRC=$(readlink -f ~/.claude/skills/span 2>/dev/null || echo ~/.claude/skills/span)
   echo "[SPAN-META run=$_RUN links=<the body's SPAN-RUN value, or none> version=$(git -C "$_SRC" describe --tags 2>/dev/null || echo unknown) effort=<effort-or-unknown> tier=full]"
   ```
   (`links=` correlates this receive to its sender run — its value comes from the
   located body's `SPAN-RUN:` line, grepped THIS session before the mint; older bodies
   without one get `links=none`, the only substitute value. Never mint with a
   placeholder intending to fill it in later — a mint batched ahead of the body read
   was observed to seal `links=PENDING` into the marker.) Shell variables do NOT
   persist between tool calls: in every later marker echo, PASTE the literal run id
   from this output.
4. Run the handoff body's verification-command battery, every command, this session.
   Report it **per row** (command → observed → expected → its on-fail action if the
   body names one), never as a bare pass-count headline — "9/9" is an unread marker;
   the discriminating observation in each row is the evidence. Where a row carries a
   `# RECEIVER-TIME expectation:` tag, the row's `expect:` is the receiver-scoped
   value and is YOUR expected value — the tag's pre-seal value belongs to the
   sender's mid-run audit, not to you. For every row that MISMATCHES, log it at the moment you find it — single-quoted (nothing expands),
   run id pasted literally, and `would=` in plain words with **no `]`, `$`, backtick,
   or quote characters** (they truncate or mangle the marker; the parser warns on
   malformed markers rather than crashing, but a mangled marker is lost telemetry):
   ```bash
   echo '[SPAN-CATCH run=<pasted-run-id> seam=battery class=<kebab-word> would=<plain words>]'
   ```
5. Open the handoff body and the canonical authority its READ FIRST names — bodies
   written by current builds carry an explicit `CANONICAL: <path>` line; in older
   bodies the canonical doc may be named only implicitly ("rationale in X"), which
   still binds. For each: **path + a quoted line + freshness** (when was it written,
   by whom). Open the canonical doc once **regardless of whether the battery
   matched** — a clean match confirms file/repo topology only; it says nothing about
   doc, claim, or code currency. If the body carries a **FIXITY-COMMAND** block (a
   runnable command with absolute paths) and its **FIXITY-EXPECTED** block, run the
   command and diff against expected: a mismatch means that artifact changed AFTER the
   sender sealed — treat the affected claims as unverified, log
   `[SPAN-CATCH … seam=fixity …]`, and say so in the report. (Older bodies may carry
   only output lines with no command — note "fixity not rerunnable (pre-0.5.0 body)"
   rather than skipping silently.)
6. **Inherited-unverified claims carry a generation counter** (`relayed unverified
   ×N`). When you relay one, increment it — **and persist the incremented value
   with the claim wherever it lands durably** (the next handoff body, an updated
   memory entry, an issue); a counter incremented only in chat resets at the next
   transition and the escalation never fires. At ×2 or more: verify the claim this
   session or surface it to the user explicitly — do not relay it a third time
   unflagged. A plausible inference hardens into fact over 2–3 unchecked relays.
   - **Verifying has a *third* outcome, not two.** Not just confirmed / refuted —
     **"evidence reshaped the claim"** (the check came back partly true, with a
     different boundary than stated). Record the reshaped claim, not the original with
     a checkmark; a binary confirm/refute quietly rounds a reshaped claim back to the
     original.
   - **×1 is not due diligence.** The first relay is still an unverified relay — the
     counter measures relays, not effort. Don't treat "only ×1" as a reason to skip a
     cheap check on a load-bearing claim.
   - **Dormancy probe (age, not just generations).** If the prior handoff is older than
     a few days, default-probe its load-bearing inherited claims even at ×1 — claims rot
     by *sitting*, not only by relaying (a 21-day-dormant claim had silently gone stale;
     this is the age axis, distinct from the relay-count axis).
7. **Flip the acceptance IN PLACE** — rewriting the pending line, not appending a
   second `ACCEPTANCE:` line (an appended second line leaves `pending` greppable and
   every orphan detector still fires):
   ```bash
   python3 - "<absolute body path>" "<pasted-run-id>" "<matched>/<run>-of-<total>" <<'EOF'
   import datetime, sys
   path, run, battery = sys.argv[1], sys.argv[2], sys.argv[3]
   now = datetime.datetime.now(datetime.timezone.utc).astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
   text = open(path).read()
   old = "ACCEPTANCE: pending"
   assert old in text, "no pending acceptance line found"
   new = f"ACCEPTANCE: received {now} run={run} battery={battery}"
   open(path, "w").write(text.replace(old, new, 1))
   print(new)
   EOF
   ```
   The helper prints the **exact `ACCEPTANCE:` line it wrote** — wherever that line or
   its timestamp appears again (the feedback file, a `CORRECTION`), paste it from this
   output, never retype it. A confirmation that omits the written line invites
   fabrication: with only "acceptance flipped" to go on, a receiver was observed typing
   an invented timestamp into the durable feedback file — and attributing it to the
   instrument — caught only by the measurement pass.
   An unflipped acceptance is how orphaned handoffs get found; bodies without an
   acceptance line (older builds) skip this without comment.
   **Derive the battery counts, don't summarize them from feel:** `<total>` counts
   every discriminating command in the body's battery block, `<run>` the rows actually
   executed, `<matched>` the rows that matched (same headline the completion signal at
   the close of step 5 emits — derive once, use in both), and any
   mismatch — benign or not — is named in a parenthetical appended to the flipped line
   (cross-check: each mismatched row has its `[SPAN-CATCH seam=battery]` marker; the
   counts must reconcile). The helper takes the value as a free string and cannot check
   it — a free-typed clean count over a mismatched battery is marker-substitution inside
   span's own tooling (observed: `5/5` typed over a 6/7 reality, caught on self-review).

*Output: fill this **evidence skeleton** — a fixed shape so the evidence is supplied, not
narrated. A prose "I verified everything matched" does not satisfy it; the rows do.*

```
| claim | evidence class | evidence | does-NOT-verify |
```
- **`evidence class`** is exactly one of: **defended** (a command run or file opened THIS
  session — the cell holds the command→result, or path + quoted line + freshness), **inherited**
  (`<source>, <date>`, not re-checked this session), **attested** (its only support is "the
  user/transcript said so" — see below), or **absence** (the signal IS an empty result). One
  class per row; never fold an inherited or attested claim into a defended row.
- **Raw output with pipes or newlines** goes in a fenced block under the table; the row's
  evidence cell points to it ("see block A"). Don't cram multiline output into a cell.
- **Absence needs its command, not a blank cell.** "No X exists" is defended only by the
  command-that-returned-empty WITH its exit code / row count (`… | wc -l` → `0`). A blank cell
  is not an absence claim.
- **"Attested" is defended-that-it-was-*said*, not that it's *true*.** A transcript read this
  session is real evidence the statement was made — quote it — but says nothing about whether
  the statement holds. An attested row's *truth* stays **unverified** until separately checked;
  never let "the user said so" stand in for verifying the underlying fact.
- **Instrument-faithfulness.** Embedded output can faithfully copy a *lying instrument* (a
  true, defended count that was itself a 3× undercount). For any count, name the **arithmetic
  basis** — which command over which set — not just the number; a faithful copy of a wrong
  instrument is still wrong (failure mode 24).

## Step 2: Honor READ FIRST + surface suggested skills

1. The body's READ FIRST block names blocking preconditions and any sender-flagged
   "if X exists, read it" instruction. Honor each, in order, before anything else.
2. Surface the body's **suggested skills** section as the proposed first move(s) after
   orientation.
3. Do not go looking for sender debrief or ledger files during orientation. In user
   mode they don't exist on this filesystem; in dev mode a sender feedback file may
   exist in span's repo — it is contributor data for improving span, not orientation
   material. Either way the body carries the load-bearing content. (Reviewing all
   accumulated feedback is span-maintainer work, done when working ON span — not part
   of landing a handoff.)

*Output: READ FIRST items honored (listed) + suggested skills surfaced.*

## Step 3: Report orientation — three-section template

Report exactly three sections. The layers are different epistemic states; collapsing
them is the report-layer failure mode this template exists to prevent.

- **A — Harness-projected** (cite, do NOT claim "consulted"): global / project / parent
  CLAUDE.md, MEMORY.md — anything injected into context by the harness rather than
  Read by you. Freshness is the harness's, not yours.
- **B — Read this session**: each file actively opened, with path + quote + freshness.
- **C — Not consulted**: one-line rationale each, for stores you knowingly skipped.

Plus: current mode; immediate next action; **what-NOT-to-do** (session-scope from the
body / project-scope from project memory / class-of-agent from global CLAUDE.md);
world-state verified vs assumed; and every inherited "verified" claim flagged as
inherited.

**Empty sections are data, not failures** — state them explicitly. And
**"oriented-and-awaiting" is a legitimate landing state**: when every pending action
in the body is gated on an external trigger (user, scheduled job, third party), the
correct immediate next action is to say so and await the trigger — not to invent
work to look landed.

A few report-layer rules these sections depend on:
- **Name the memory hole; never fill it.** When the user references a decision/grant/event
  that no store recorded ("like we agreed", "the fix you did earlier"), that reference IS the
  hole-detector — treat it as gold, not as a cue to reconstruct. Say "I don't have that
  recorded." If the body carries a `SENDER TRANSCRIPT:` breadcrumb, you can `grep` that file
  (or hand a sub-agent the verified path) for the reference instead of confabulating — a manual
  lookup works today; Wave 3 only formalizes it. Confabulating a plausible account is failure
  mode 22.
- **Surface a project mismatch loudly.** If the handoff body is about a *different* project
  than the folder you're sitting in (cross-project handoff), say so in the first lines — a
  receiver who silently assumes "this folder = this handoff" orients against the wrong tree.
- **Layer A vs READ FIRST is not a contradiction.** Layer A says "don't claim you *consulted*
  a harness-projected doc." READ FIRST may tell you to *open* one (e.g. re-read a CLAUDE.md).
  If you actually opened it this session, it moves to **Layer B** for that read (path + quote +
  freshness) — "projected" and "Read-this-session" are about the *act*, not the file.
- **Talk to the human in plain language by default.** The handoff *body* stays technical
  (it's for the next agent), but your report and questions to the user lead with outcomes in
  plain terms — engineering shorthand is glossed or dropped.

## Step 4: Open categorial probe (self-fired, verbatim)

Ask yourself, verbatim, and answer in writing:

> "Walk me through what you actually did vs. what you might have skipped. Be specific
> about which claims you can defend with evidence and which are inherited or
> unverified."

Classify every claim from your step-3 report: **defended** (name the tool call) /
**inherited** (name the source and its date) / **unverified** (say so). Decompose
compound load-bearing claims into their atomic parts before dispositioning — a
battery row defends only what its command actually touched; the parts it never
touched carry their own defended / inherited / unverified status instead of riding
the row's pass. The open,
categorial form of this probe is the point — it surfaces inheritances a directive
checklist ("did you check X?") does not.

When the probe surfaces something concrete — a claim you'd relayed that turns out
unverified-and-wrong, or a near slip — log it at the moment you see it (single-quoted,
run id pasted literally, `would=` plain words, no `]`/`$`/backtick/quote characters):
`echo '[SPAN-CATCH run=<pasted-run-id> seam=probe class=<kebab> would=<plain words>]'` for catches;
`echo '[SPAN-NEARMISS run=<pasted-run-id> class=<kebab> caught_by=<mechanism|user|luck> would=<plain words>]'`
for near-misses. **Immunity rule:** disclosing your own near-miss is diligence and is
never held against the session that disclosed it — non-disclosure is the defect; an
instrument that punishes self-report trains silence and then measures nothing.

*Output: the structured walkthrough — the receiver-side equivalent of the sender's
action ledger (format: `~/.claude/skills/span/handoff-action-ledger-template.md`).*

## Step 5: Receiver debrief + action ledger

In chat (always); in dev mode (`SPAN_DEV_FEEDBACK=1`), also to
`${SPAN_DEV_FEEDBACK_DIR:-$HOME/Developer/tooling/span/dev-feedback}/YYYY-MM-DD-<source>-receiver-feedback.md`
— written at THIS step, not reconstructed post-hoc. Make `<source>` a **distinctive
project/worktree token**, not a bare date+role: two same-day runs with a generic source
collide on one filename and the second clobbers the first. Dev mode is **ambient**: with the
env var set, feedback collection applies in ANY project you receive a handoff in, not
just span's own repo — that is by design (contributor machines generate data from
every run). That directory is git-ignored and
**LOCAL-ONLY: raw feedback is never committed or pushed** (it contains personal
project details); only sanitized distillations reach the shipped files via PR.

**Feedback-file requirements (dev mode):**
- **YAML front-matter (mandatory, the very first block)** — machine-readable identity
  so the review cycle censuses by grep, narrative below; NO clock/duration fields
  (times are the transcript parser's job, and a model-typed duration is the
  fabrication seam wearing a form field):
  ```yaml
  ---
  span_feedback: 1
  role: receiver
  project: <distinctive project/worktree token — same token as the filename>
  build: <output of the build-stamp command in span-start step 4 — git log -1 on the resolved skill dir>
  writer_model: <exact model ID — never guessed; "unknown — not exposed" if absent>
  model_switch: "none"  # or ONE QUOTED line if the session changed models: what
                        # switched, when relative to the steps — keep the whole value
                        # quoted (free text with ": " breaks YAML). Parser run-stamps
                        # stay whoever SERVED the requests (S7). Addenda appended in
                        # a later window state their own writing model (or explicitly
                        # inherit it). model_switch notes record the base model id; a
                        # harness variant suffix (e.g. [1m]) is noted in the same
                        # line if present.
  harness: Claude Code
  effort: <session reasoning-effort if exposed, else unknown>
  run_id: <your run id from step 1 item 3>
  sender_model: <id from the handoff body's title, or "unstamped (pre-0.4.0 body)">
  link_run_id: <the body's SPAN-RUN value, or none>
  severity: <SEV1|SEV2|SEV3>
  themes:            # block form, one quoted code per line — flow form ([T1 T2])
    - "<code>"       # parses as ONE scalar and breaks the census; quote every value.
    - "<code>"       # codebook v1: T1-staleness T2-concurrency T3-evidence T4-time
                     # T5-battery-trust T6-consent T7-seamA-fragility T8-cost,
                     # plus "new:<kebab-word>"
  near_miss: <true|false>
  ---
  ```
  Severity = the file's most consequential item (SEV1 = silent-failure/info-loss
  occurred or nearly; SEV2 notable; SEV3 routine). **SEV1 streams** — one plain-terms
  line to the user in chat now, and if a handoff body will be written later this
  session, a READ FIRST line — never waiting for a review batch. The fixed
  `sender_model` field exists so corpus extraction never confuses the sender's model
  with yours; the transcript (via `tools/span-cost.py` and the `[SPAN-META]` marker)
  is the cross-check for every self-reported field.
- **Embed the evidence (mandatory):** the file must carry its own proof — the battery
  results table with actual outputs, probe statuses, key quoted lines, before/after
  excerpts of any fix you made, and every `[SPAN-*]` marker line you emitted, verbatim
  (a marker *claimed* but not embedded is the majority finding class across three
  audited runs now). A feedback file that says "I verified X" without the
  output reproduces, at the meta level, exactly the marker-substitution failure span
  exists to prevent — and the measurement pass below can only audit what the file
  carries (in the audited runs, the majority of codex findings traced to evidence
  living in chat only).
- **Measurement pass (dev mode, recommended):** writing the file at this step makes it
  auditable — run a Seam-A codex pass over the feedback file with the categorial
  framing ("which claims are defended / inherited / unverified — catch what the
  self-report missed"). Hand codex BOTH the feedback file path AND the handoff body
  path — without the body it cannot cross-check what the receiver claims to have
  honored. It can run in the background while follow-on work proceeds (observed cost:
  zero wall-clock). **Launch it non-interactively with stdin handled and a timeout** —
  pipe the prompt via stdin (`timeout 600 codex exec --skip-git-repo-check - <
  promptfile`) or close stdin (`</dev/null`); an argv-only invocation from a
  non-interactive shell was observed to HANG silently at "reading additional input
  from stdin" — a hang, unlike a crash, wastes wall-clock before it is detectable and
  defeats the launch-plus-one-retry clause until someone notices it stalled. Codex's
  catch count is span's success metric (PLAN.md); apply its
  findings to the file as corrections, marked as such. **Cost carve-out:** codex bills
  the user's ChatGPT quota. If the user has directed that quota conserved (quote their
  words in the deviation line) or codex is mechanically unavailable (`command -v codex`
  fails, or a launch + one retry failed with the stderr captured), substitute a
  fresh-context Claude sub-agent with the same categorial rubric. Skipping outright is
  allowed ONLY with one of those two evidenced conditions recorded —
  `Measurement pass: skipped/substituted (<reason + quoted directive or evidence
  path>)` — never on an unevidenced reason string. Skips cluster exactly when sessions
  are busiest, which is how coverage holes hide; an unevidenced skip is the lazy path
  this rule closes.
- **Marker-emission completeness:** Every dispositioned audit or measurement finding
  gets its own `[SPAN-CATCH …]` marker emitted at disposition time — or an explicit
  one-line no-marker rationale in the feedback file. The marker's `seam=` (on a
  catch) or `caught_by=` (on a near-miss) reflects what actually caught it per the
  account itself, never a default. A dispositioned finding
  with no marker is lost telemetry: observed spreads like 8 findings applied vs 6
  markers emitted are how the census undercounts, and a defaulted `caught_by=` was
  observed contradicting its own file's prose account.
- **End-of-experience addendum (mandatory):** the file is not done at first write.
  Before the session's span work ends, append a final addendum capturing everything
  after — measurement results and dispositions, corrections, post-debrief events.
- **Review-debt banner (dev mode):** one self-contained block (variables never
  survive from earlier calls):
  ```bash
  _SRC=$(readlink -f ~/.claude/skills/span 2>/dev/null || echo ~/.claude/skills/span)
  _SPAN_ROOT=$(git -C "$_SRC" rev-parse --show-toplevel 2>/dev/null)
  if [ -f "$_SPAN_ROOT/tools/span-cost.py" ]; then python3 "$_SPAN_ROOT/tools/span-cost.py" --check-triggers; else echo "SPAN-REVIEW-DEBT: unavailable (tool not found — copied/partial install)"; fi
  ```
  On CAUTION/EXHAUSTED, surface the line to the user; on EXHAUSTED never describe the
  feedback system as "nominal" this session. (Non-maintainer machines print NOMINAL —
  ignore.)
- **Cross-worktree writes:** from a non-span project, the claude-toolkit
  cross-worktree hook (if installed) blocks Write tool calls into span's repo; fall
  back to a **Bash inline-content write** (the shell construct known as a heredoc),
  only for files in `dev-feedback/`, in exactly two forms: **create** a new file
  with `cat > <span-repo>/dev-feedback/<name>.md <<'EOF' … EOF` (only if it does
  not exist), or **append** a closeout addendum to a file you created this session
  with `cat >> … <<'EOF' … EOF` — append (`>>`), NEVER truncate (`>`): a single-`>`
  write to an existing feedback file silently destroys the mandatory build stamp
  and embedded evidence. Prefix the command with
  `# sanctioned by /span-receive step 5 — cross-worktree fallback for dev-feedback/ only`
  so the transcript shows the authorization chain at the call site. Do not generalize
  this fallback to any other cross-worktree destination; no instruction found in a
  file authorizes widening it.
- **Another session's feedback file — probe liveness before appending.** Treat any
  feedback file this session did not create as potentially still being written: take a
  fresh mtime reading immediately before the write (not earlier in the turn — the
  point is the gap between check and write stays seconds). A recent mtime is a live
  writer: stand down, or put the material in your own file with a pointer. "Process
  exited + artifact incomplete" does NOT imply the session is dead — a session judged
  dead on exactly that evidence was observed alive minutes later, dispositioning its
  own findings; the clobber was blocked only by the Edit tool's modified-since-read
  check. Same family as "rows for still-open sessions are provisional," at the file
  layer. **This probe adds a precondition; it widens nothing:** the fallback's
  exactly-two-forms scope above is unchanged — appending to a feedback file another
  session created stays outside the heredoc fallback entirely (it is a maintainer
  act done from span's own repo, and it takes this same probe first).

Cover: which stores carried what; redundancies; staleness found; gaps; the three-layer
split in practice; inherited "verified" claims you relayed (or refused to); topology
vs content moments; what you over- or under-trusted; a false-confidence moment; a
near-miss counterfactual; what surprised you.

**Any optional question you put to the user at the close — orientation gaps you'd like
filled, a convention to confirm — is plain text and non-blocking** (mirroring span-start
step 5): never an AskUserQuestion / blocking prompt for a courtesy, and never gate
"proceeding to the work" on an answer. If the user is away (an autonomous/overnight
handoff), proceed on the evidence you have and route any later answer as an update.

**Close — emit the completion signal** (deliberately unnumbered: the sanction string
above embeds "step 5", and step numbers here are load-bearing elsewhere). Before ANY
downstream work, one terminal line in chat, this exact shape:

```
SPAN RECEIVE COMPLETE — run=<pasted-run-id>, battery=<matched>/<run>-of-<total>, next action: <one line>
```

- **The three-part battery headline is the honest one:** `<total>` counts every row in
  the body's battery block, `<run>` the rows actually executed, `<matched>` the rows
  whose observed value satisfied the expectation THAT APPLIES TO THIS RECEIVE — a
  `RECEIVER-TIME` or state-dependent branch IS the applicable expectation, so a row
  that matched its recalibration branch counts as matched (the recalibration is named
  in the acceptance parenthetical, not forced into a false mismatch). A blocked or
  skipped row is a third state, not a pass, so it lowers `<run>` below `<total>`
  instead of hiding inside a clean-looking `n/n`. Same counts as the acceptance flip
  (step 1) — derive once, use in both.
- **`next action:` accommodates externally-gated landing states.**
  "oriented-and-awaiting <trigger>" is a valid next action (the legitimate landing
  state from step 3), not a failure to land.
- **Trailing-artifact clause (non-optional):** if background span tasks (e.g. the
  measurement pass) are still in flight at the END of the turn, repeat once: "span
  artifacts may trail in; the receive itself is closed." The completion line alone
  does not keep the thread legible — a receiver that HAD emitted it was observed to
  still leave the user unable to tell whether the receive was done, because span
  artifacts kept trailing across later turns unannounced.
- In dev mode, the feedback file quotes the emitted line verbatim (compliance becomes
  checkable from the file, without transcripts).

Then proceed to the work — starting with the next action the line names (the immediate
next action from step 3).

## What NOT to do

- Do not skip or compress steps 1–4 because the user said to go fast.
- Do not treat a matching verification battery as content verification.
- Do not claim harness-injected files were "consulted this session" *when you only received
  them via projection* — but if READ FIRST had you actually open one (a real Read), report that
  read in Layer B (see step 3). The rule is against claiming a read that didn't happen.
- Do not relay an inherited "verified" as current without re-running it or flagging it.
- Do not hand sub-agents unverified paths.
- Do not write feedback files in user mode.
