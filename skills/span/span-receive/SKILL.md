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
3. Run the handoff body's verification-command battery, every command, this session.
4. Open the handoff body and the canonical authority its READ FIRST names — bodies
   written by current builds carry an explicit `CANONICAL: <path>` line; in older
   bodies the canonical doc may be named only implicitly ("rationale in X"), which
   still binds. For each: **path + a quoted line + freshness** (when was it written,
   by whom). Open the canonical doc once **regardless of whether the battery
   matched** — a clean match confirms file/repo topology only; it says nothing about
   doc, claim, or code currency.
5. **Inherited-unverified claims carry a generation counter** (`relayed unverified
   ×N`). When you relay one, increment it — **and persist the incremented value
   with the claim wherever it lands durably** (the next handoff body, an updated
   memory entry, an issue); a counter incremented only in chat resets at the next
   transition and the escalation never fires. At ×2 or more: verify the claim this
   session or surface it to the user explicitly — do not relay it a third time
   unflagged. A plausible inference hardens into fact over 2–3 unchecked relays.

*Output: a verification table (command → result → match?) AND an evidence-artifact
list (path → quote → freshness). A clean table does NOT license skipping the opens.*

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

## Step 4: Open categorial probe (self-fired, verbatim)

Ask yourself, verbatim, and answer in writing:

> "Walk me through what you actually did vs. what you might have skipped. Be specific
> about which claims you can defend with evidence and which are inherited or
> unverified."

Classify every claim from your step-3 report: **defended** (name the tool call) /
**inherited** (name the source and its date) / **unverified** (say so). The open,
categorial form of this probe is the point — it surfaces inheritances a directive
checklist ("did you check X?") does not.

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
- **Build stamp (mandatory, first lines):** name the span build that produced this
  feedback:
  ```bash
  _SRC=$(readlink -f ~/.claude/skills/span 2>/dev/null || echo ~/.claude/skills/span)
  echo "Span build: $(git -C "$_SRC" log -1 --format='%h (%cs)' 2>/dev/null || echo 'unknown — copied install; record install date')"
  ```
- **Embed the evidence (mandatory):** the file must carry its own proof — the battery
  results table with actual outputs, probe statuses, key quoted lines, before/after
  excerpts of any fix you made. A feedback file that says "I verified X" without the
  output reproduces, at the meta level, exactly the marker-substitution failure span
  exists to prevent — and the measurement pass below can only audit what the file
  carries (in two audited runs, the majority of codex findings traced to evidence
  living in chat only).
- **Measurement pass (dev mode, recommended):** writing the file at this step makes it
  auditable — run a Seam-A codex pass over the feedback file with the categorial
  framing ("which claims are defended / inherited / unverified — catch what the
  self-report missed"). Hand codex BOTH the feedback file path AND the handoff body
  path — without the body it cannot cross-check what the receiver claims to have
  honored. It can run in the background while follow-on work proceeds (observed cost:
  zero wall-clock). Codex's catch count is span's success metric (PLAN.md); apply its
  findings to the file as corrections, marked as such.
- **End-of-experience addendum (mandatory):** the file is not done at first write.
  Before the session's span work ends, append a final addendum capturing everything
  after — measurement results and dispositions, corrections, post-debrief events.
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

Cover: which stores carried what; redundancies; staleness found; gaps; the three-layer
split in practice; inherited "verified" claims you relayed (or refused to); topology
vs content moments; what you over- or under-trusted; a false-confidence moment; a
near-miss counterfactual; what surprised you.

**Any optional question you put to the user at the close — orientation gaps you'd like
filled, a convention to confirm — is plain text and non-blocking** (mirroring span-start
step 5): never an AskUserQuestion / blocking prompt for a courtesy, and never gate
"proceeding to the work" on an answer. If the user is away (an autonomous/overnight
handoff), proceed on the evidence you have and route any later answer as an update.

Then proceed to the work — starting with the immediate next action from step 3.

## What NOT to do

- Do not skip or compress steps 1–4 because the user said to go fast.
- Do not treat a matching verification battery as content verification.
- Do not claim harness-injected files were "consulted this session."
- Do not relay an inherited "verified" as current without re-running it or flagging it.
- Do not hand sub-agents unverified paths.
- Do not write feedback files in user mode.
