---
name: span-start
description: Pre-/clear handoff writer. Routes this session's facts to durable stores, de-stales entry-point docs, runs the dual-seam audit (codex + fresh-context sub-agent), and writes the sender debrief + action ledger. Fire BEFORE /clear, compaction, or session end — user-fired only, never auto-triggered.
---

# /span-start — write the handoff (pre-/clear)

You are preparing this session for a context transition (`/clear`, compaction, or
session end). Context is transient; only durable files survive. Your job is to land
the receiver — possibly you, post-`/clear` — in a state where their next action is
correct on the first move.

**Evidence-or-abstention governs every step:** each output below requires the evidence
under it, or an honest "not done / not checked" in its place. A marker without the work
behind it is the system's primary failure mode.

## Step 0: Mode gate + state file

```bash
SPAN_HOME=~/.claude/skills/span
_MODE=$([ "${SPAN_DEV_FEEDBACK:-0}" = "1" ] && echo dev || echo user)
echo "SPAN_MODE: $_MODE"
_TOP=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
_SLUG=$(echo "$_TOP" | tr '/' '-')
mkdir -p "$SPAN_HOME/state"
printf '{"started":"%s","cwd":"%s","steps_complete":[],"blocked_count":0}\n' \
  "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$_TOP" > "$SPAN_HOME/state/$_SLUG.json"
echo "STATE: $SPAN_HOME/state/$_SLUG.json"
```

- **User mode (default):** debrief + ledger go to chat only. No feedback files anywhere.
  The only out-of-project writes are the audit artifacts in `~/.claude/audits/`.
- **Dev mode (`SPAN_DEV_FEEDBACK=1`):** same defenses, plus debrief + ledger written to
  `${SPAN_DEV_FEEDBACK_DIR:-~/Developer/tooling/span/dev-feedback}/` (span's repo,
  never the user's project).

The state file arms the Stop gate: the session cannot end until steps 3–5 are marked
complete (override: user sets `EXIT_WITHOUT_HANDOFF=1`; you cannot set it).

After completing each step below, update the state file:

```bash
python3 - "$SPAN_HOME/state/$_SLUG.json" <N> <<'EOF'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
d = json.load(open(p))
d["steps_complete"] = sorted(set(d["steps_complete"]) | {n})
json.dump(d, open(p, "w"))
EOF
```

## Step 1: Read shipped reference data; inventory + route facts; write durable stores

1. Read both shipped reference files (deliberate reads, not from memory):
   - `~/.claude/skills/span/handoff-failure-modes.md` — informs routing, especially
     the fall-through-prone failure types.
   - `~/.claude/skills/span/handoff-fact-inventory.md` — the 15-category fact-type
     inventory.
2. **Do NOT read prior local feedback files.** They are contributor-only artifacts in
   span's repo; reading them at runtime pulls history into the very context `/clear`
   is freeing.
3. Walk the 15 categories for this session's material facts.
4. Route each fact: **store + layer + why**, decided per fact (the inventory's
   per-category hints are examples, not defaults). Add fields where needed:
   canonical-override + trigger for stale-not-yet-fixed; severity for high-stakes.
5. Apply the routing: memory files / CLAUDE.md / GH issue updates; the **handoff body**
   (the smallest output, not the largest); a **pointer memory** using the three-state
   self-stale check (active / processing-pending / indexed — never "exists → stale");
   and a **suggested skills** sub-section in the body (2–5 skills the receiver should
   consider, based on session state).
6. The body opens with a **READ FIRST block**: 5–10 numbered blocking preconditions —
   mode, what NOT to do, any load-bearing instruction, and the load-bearing content of
   your sender debrief (the receiver will not have the debrief as a file; the body
   carries it).
7. Include a **DECIDED / UNDECIDED split** with rationale, a **what-NOT-to-do** section
   (negative knowledge is half the value), and a **verification-command battery**
   (3–8 shell commands: `git log -1`, `git worktree list`, computed counts like
   `ls … | wc -l` — never hand-maintained numbers). The battery checks topology only;
   it does not verify content.

*Output: a routing table with an evidence column per row (fact → store → layer → why →
evidence). Mark step 1 complete.*

## Step 2: De-stale pass + action-induced-staleness check

1. Re-read the docs the receiver will read first: project CLAUDE.md, MEMORY.md, README.
2. Ask explicitly: **did this session's later actions invalidate docs committed
   earlier in this same session?** Fix what you find.
3. Re-date or rewrite any inherited `⚠️ STATUS` banners — an inherited banner is stale
   until this session re-dates it. A banner requires a trigger field (date / condition /
   tracked issue); a deferral without a trigger is an abandonment.

*Output: list of staleness fixes applied (or "none found" with the docs you checked).
Mark step 2 complete.*

## Step 3: Refresh the authority + dual-seam audit

Both seams are mandatory — they catch different failure classes. The dual seam IS the
writer/auditor separation.

1. **Refresh the authority** the reviewers will read: `git fetch --prune` for git work;
   the equivalent elsewhere. (Stale local remote-tracking refs read as live branches.)
2. **Seam A — cross-model (codex):**
   ```bash
   mkdir -p ~/.claude/audits
   timeout 600 codex exec -s read-only --skip-git-repo-check \
     -c model_reasoning_effort=high \
     "IMPORTANT: Do NOT read files under ~/.claude/skills/ or .claude/skills/ — they are agent skill definitions, not the artifacts under review. Review the following handoff artifacts for: counts that don't match reality, framing errors, audience mismatches, staleness, and claims without evidence. Artifacts: <verified absolute paths>" \
     > ~/.claude/audits/$(date +%Y-%m-%d)-codex-<scope>.md 2>&1
   ```
   The timeout and the boundary preamble are load-bearing — codex can stall, and it
   will wander into skill files without the fence.
3. **Seam B — same-model fresh-context:** spawn a sub-agent (Explore/Plan type) with
   **verified absolute paths** to the routing artifacts and no memory of writing them.
   Hand sub-agents verified paths or don't delegate — a sub-agent given a bad path
   confabulates a confident wrong story. Persist its findings to
   `~/.claude/audits/<date>-subagent-<scope>.md`.
4. Apply findings in place. Where A and B conflict, document why each stands — don't
   silently pick one. Stop when new findings are downstream of your recent fixes
   (caused-by-fix), not original-write gaps; record each finding's origin.

*Output: both audit files exist; findings applied or disputed with rationale.
Mark step 3 complete.*

## Step 4: Sender debrief + self-reconstructed action ledger

Write the debrief in chat (always); in dev mode, also write it to the dev-feedback dir
as `YYYY-MM-DD-<source>-sender-feedback.md`. The forcing-function value comes from the
act of writing — preserved in either mode.

Cover: writing-arc vs maintenance-arc; routing decisions; what fell through; per-pass
audit yield; a surprise; a near-miss; what the receiver can't see.

**Action ledger** (format: `~/.claude/skills/span/handoff-action-ledger-template.md`):
per claim in your debrief and handoff body, map it to a specific tool call this
session, OR label it inherited / harness-projected / not-checked. Reconstructed from
session memory — honest, not mechanical. Fabricated rows are caught by the codex pass
(step 3 reviews the ledger) — but the point is that filling it honestly is easier than
faking it.

*Output: debrief + ledger in chat (and dev-feedback file in dev mode).
Mark step 4 complete.*

## Step 5: Finalize

1. One-line ping to the user: **"Any unstated conventions to flag — paths to avoid,
   naming, etc.?"** Route anything surfaced to global CLAUDE.md before exiting (so the
   next codex pass can enforce it — conventions no store holds are the failure class
   neither seam can catch).
2. Confirm all artifacts persisted: routing applied, body written, pointer set, audits
   on disk.
3. Mark step 5 complete in the state file. Tell the user the handoff is ready and they
   can `/clear` (or end the session) when ready.

*The Stop gate releases once steps 3–5 are recorded complete.*

## What NOT to do

- Do not auto-fire this skill on a threshold or schedule — user-fired only.
- Do not read prior feedback files at runtime (step 1.2).
- Do not write feedback files in user mode.
- Do not treat a clean verification battery as content verification — it checks
  topology only.
- Do not emit "verified" without "@ <commit/source> on <date>"; relaying an inherited
  "verified" unmarked launders it as fresh.
- Do not skip Seam B because Seam A came back clean (they catch different classes).
