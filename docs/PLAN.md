# `span` v1 — system plan

> **⚠️ STATUS (re-dated 2026-07-02, at 0.5.0):** the *doctrine* here — failure-mode
> taxonomy, philosophy, decisions-not-to-relitigate — remains current and is still
> cited by later docs. The *command mechanics* are point-in-time: in particular, any
> flat `~/.claude/audits/<date>-...` audit-path examples were **superseded in 0.5.0**
> by the per-project/per-run namespace with a committed-artifact protocol (cycle-3
> found the flat scheme was the corpus's highest-severity defect class — see
> `cycle3-review.md` §5, C1+C2). The shipped SKILL.md files are the mechanics
> authority; this doc is the design record.

> `span` is a brand-new context-transition system — the spiritual successor to agent-handoff v1.x (dispensed with). Two skills (`/span-start`, `/span-receive`) bracket a `/clear` / compaction / session-end boundary with structural defenses against the failure modes that make AI-agent handoffs silently break. Designed 2026-06-02, revised 2026-06-03 by Claude (Opus 4.7, 1M) with the CEO. Grounded in 9 corpus data points (#1–#9) + a landscape survey of 11+ existing tools + an adversarial Plan-agent review that caught 5 P1s.
>
> **It is `span` v1, not agent-handoff v2.** The corpus historically used "v2" as shorthand for "the brand-new project replacing v1.x"; the final name is `span` and this is its inaugural release. Any remaining "v2" in cited corpus text means "the successor being designed" — read as `span`.

## Decisions reached / designs rejected (don't relitigate)

These were settled this session (CEO direction + the adversarial review). Re-proposing a rejected item wastes the next session's budget.

- **2 commands, not 5.** `/span-start` → `/clear` → `/span-receive`. *Rejected:* command inflation (`/handoff-process`, `/handoff-analyze`, Phase-2 commands crept the count to 5 across drafts).
- **Action ledger is self-reconstructed, NOT mechanical.** *Rejected (review P1.1):* the "mechanical / cannot be faked" framing — the harness exposes no tool-call telemetry today.
- **Dual-seam audit, both mandatory:** cross-model (codex) AND same-model fresh-context (sub-agent). *Rejected (review P1.2):* a "fresh-eyes" sentence inside one context — cosmetic, not a seam.
- **Feedback closes at release cadence, not per-user runtime.** Contributors dogfood span, accumulate feedback LOCALLY in span's working tree (`dev-feedback/`, git-ignored — raw feedback is NEVER committed or pushed; CEO directive 2026-06-05, same rule as the research corpus), and PR sanitized distillations into the shipped skill. *Rejected:* `/span-start` reading local feedback files at runtime (would pull history into the very context `/clear` is freeing); committing raw feedback to the repo (contains personal project details — caught by codex challenge F3 + CEO on PR #5).
- **CEO-fired only — no auto-trigger hook.** *Rejected:* threshold auto-fire (CEO wants to defer mid-delicate-process, not burn tokens).
- **Codex invoked via `codex exec` directly, no wrapper** (Phase 0, below).
- **v1.x `/handoff` skill uninstalls** as part of span v1 rollout.
- **Name = `span` v1** (CEO's pick over `bridge` / `relay`).

---

## Context

agent-handoff v1.x shipped 4 silent-failure patches in 9 days, all on the receive path. The 2026-05-31 pivot: dispense with v1.x and build a new system from observation, not from naive assumptions. v1.0.4 was the last release; the v1.x repo lives at `~/Developer/tooling/agent-handoff/`. The corpus at `~/.claude/` now holds 9 data points; the CEO invoked plan mode to consolidate them into span's design. CEO design center: hard `/clear` (if it works there it works in weaker cases); elegant / surgical / simplest-single-thing; preserve what's working; no sycophancy.

## Goals

1. **Make context transitions reliable.** Every `/clear`, compaction, or session-end lands the receiver in a state where their next action is correct on the first move.
2. **Refuse markers structurally.** Honest abstention is the path of least resistance; faking depth requires effort. Architecture is the check, not user vigilance.
3. **Improve through use — at release cadence, not per-user runtime** (see §Feedback & modes).

## Values (with their counterforce)

| Value | What we reject |
|---|---|
| Receiver-side reliability | Beautiful bodies that never land usable |
| Honest abstention | Confident summary with no evidence under it |
| Structural defenses | "Be more careful next time" |
| Cross-perspective review | Same-model self-audit as the floor |
| Intrinsic feedback that closes the loop | Write-only feedback that doesn't shape the next run |
| Simplest single answer | 5 paths when 1 obvious one exists |
| Verify before relay | Inherit "verified" as "verified now" |
| Elegance | Form-filling completeness |
| Loud failure | Silent success that didn't reach |
| The pair is the user | Single-role framing |

---

## Corpus legend (#1–#9)

The data points are cited as `#N` throughout. Legend so this plan resolves them without the corpus:

- **#1** `pre-handoff-record-checklist.md` — writer-side 15-category checklist from a manual handoff on another project (“project-A”, anonymized). The CEO's source artifact.
- **#2** `handoff-design-lessons-from-v1-build.md` — 8 builder-side lessons from shipping v1.0.1–1.0.4.
- **#3** `handoff-receiver-experience.md` — receiver retro of the same project-A handoff as #1. Surfaced the cwd-trap.
- **#4a** `handoff-active-session-2026-05-31.md` — the bespoke handoff artifact (same-agent round-trip half).
- **#4b** `handoff-sender-experience-by-claude.md` — sender debrief on writing #4a (codex caught 10 findings 4 same-model passes missed).
- **#5** `handoff-receiver-experience-by-claude.md` — receiver debrief on #4a. First same-agent round-trip; surfaced marker-vs-work as the failure that survives full continuity.
- **#6** `handoff-sender-experience-project-A-2026-06-02.md` (filename anonymized) — maintenance-arc sender. Surfaced action-induced staleness.
- **#7** `handoff-receiver-experience-project-A-2026-06-02.md` (filename anonymized) — parallel receiver. Surfaced "smooth landing as hazard" + freshness provenance.
- **#8** dogfood sender debrief (inbox). Caught the `/tmp` violation; codex P1: receiver must read sender debrief.
- **#9** dogfood receiver debrief (inbox). Surfaced marker-vs-work migrating to the report layer; the harness-projected third layer; ~30% self-catch vs ~70% via external probe.

## Guiding philosophy (load-bearing)

Each principle is one line + its corpus anchor; problem-concepts are detailed once in the failure-mode taxonomy below (pointers given).

1. **The handoff is one channel within the persistence layer, not the layer itself.** Most facts route to durable stores; the handoff body is the smallest output, not the largest. (#2 lesson 1)
2. **Context is transient; only durable files survive `/clear`** — including the task list (session-state, wiped at `/clear`). (observed across every same-agent receive)
3. **Topology match ≠ content verification** (→ failure mode: *topology match as content verification*).
4. **Pointer pushes; body pulls.** A short always-loaded pointer at a deliberate-read body is the canonical primitive — "a pointer is not a push." (#5 "most cleanly working primitive"; #3; #9)
5. **Markers are the system's failure surface** — every conclusion emitted without evidence under it (→ failure mode: *marker-vs-work substitution*).
6. **Cross-perspective is the only seam that holds.** A same-context "fresh-eyes" cue is cosmetic; a genuinely different perspective needs a different model or a fresh-context sub-agent. (#4b, #9)
7. **The reporting layer is its own failure surface** — doing the work right and describing it right are separate failures (→ failure mode: *report-layer marker substitution*).
8. **Action-induced staleness** — your own later actions invalidate docs you committed earlier (→ failure modes: *action-induced staleness, doc-level & artifact-internal*).
9. **Deferral without a trigger is abandonment.** Every deferred fix ships with a date, condition, or tracked issue. (#7; now in global epistemic-integrity rules)
10. **Negative knowledge is half the value.** "What NOT to do" prevents the immediate wrong moves a receiver is primed to make. (#3, #5, #9)
11. **The user is a pair, not a single role** — human directs, agent executes, both need state, either can recover. (#2 lesson 2)
12. **Silent failures are the most expensive bug class** — fail loudly or visibly recover (→ failure mode: *silent failure on receive*).
13. **Three layers, not two:** harness-projected (injected by the harness each session — global/project CLAUDE.md, MEMORY.md — present without any Read), Read-this-session (actively opened now), deliberate-read (bodies pulled on purpose via pointers) (→ failure mode: *harness-projected conflation*).
14. **Probe shape matters as much as probe existence** — an open-ended categorial probe ("defended / inherited / unverified") surfaces finer inheritances than a directive one ("did you check X?"). (#9)
15. **The feedback loop closes at release cadence, not per-user runtime** (see §Feedback & modes).

---

## Landscape (what already exists)

Surveyed before claiming differentiation. One line each so the section stands without re-fetching.

- **Context Mode** (`mksglu/context-mode`) — plugin; PreCompact + SessionStart hooks; SQLite event store; priority-tiered XML snapshots ≤2KB ("315KB → 5.4KB", 98%). Tackles in-session degradation, not cross-session amnesia.
- **ClaudeMem** — plugin; manual `/remember` / `/forget`; memories injected at session start. Cross-session amnesia via user discipline.
- **thepushkarp/handoff** — plugin; `/handoff:create` + `:resume`; PreCompact appends to `docs/handoff/HANDOFF.md`; **Stop hook blocks closure until TODO placeholders filled**.
- **Claude-Handover** — plugin; three commands + a `handover-writer` sub-agent on Sonnet.
- **mattpocock/skills handoff** — skill; saves to **OS temp dir** (anti-pattern per our `/tmp` policy); dedups by referencing paths; **includes a "suggested skills" section**.
- **Hindsight / Ogham / agent-memory-mcp-server** — MCP servers; persistent vector memory; entity linking; portable across Codex/Cursor/Claude.
- **mem0** — memory layer + benchmark leader (92.5 LoCoMo @ ~6.9K tokens vs ~26K full-context); single-pass ADD-only extraction.
- **MemMachine** (paper, 2026) — ground-truth-preserving memory; raw episode preservation.
- **XTrace** — commercial; "structured briefings" with decisions / artifacts / preferences / timeline as queryable objects.
- **jdhodges two-file pattern** (blog) — pure convention: `CLAUDE.md` (stable) + `HANDOVER.md` (living log).
- **Benchmarks:** LoCoMo, LongMemEval, BEAM.

**Landscape misses** (mem0's own state-of-the-art report: "no discussion of cross-perspective audit, evidence vs. marker discipline, feedback loops, or action ledgers"): verification of captured content; receiver-side reliability as design center; failure-mode taxonomy; observation-based design over architecture-first. The mattpocock OS-temp-dir save confirms the `/tmp` anti-pattern #8 caught.

*Provenance: synthesizes WebSearch + WebFetch this session (mem0.ai, github.com/mksglu/context-mode, github.com/thepushkarp/handoff, mindstudio.ai, xtrace.ai, jdhodges.com, mattpocock SKILL.md). The mem0 "none of the documented approaches include the mechanisms you identified" line is paraphrased from WebFetch, not verified against source HTML — inherited claims are labeled as such below.*

---

## Empirical foundation: failure-mode taxonomy

The canonical home for every problem-concept. System designed against these; each entry → corpus provenance → span defense.

| Failure mode | What happens | Where it appeared | span defense |
|---|---|---|---|
| **Marker-vs-work substitution** | Agent emits a conclusion ("verified", "no issues", "complete") without attaching the evidence under it. The system accepts the marker; the work was substitutable. | #5, #7, #9 (#9 found it migrated into the very report claiming to audit for it) | Dual-seam audit (codex + fresh-context sub-agent); three-section receiver template; evidence-or-abstention rule in global CLAUDE.md |
| **Topology match as content verification** | `git status` + `pwd` + memory all match the handoff's prediction. Receiver feels oriented. Match confirms file/repo *topology* only — says nothing about doc/claim/code currency. | #7 (clean match → "no layering issues" without opening the canonical doc); #9 (8 commands matched, conflation still missed) | Mandatory canonical-doc open with quote + freshness; three-section report separates opening from verifying topology |
| **Inherited "verified" laundered as fresh** | Memory says "verified: no /api on main." Receiver relays it as current without re-running. The check was real but dated; the receiver makes it sound current. | #5; #7 (no freshness annotation); #9 (sender's "10 rows verified THIS session" inherited into receiver report) | Required pattern per state claim: `claim → source → freshness → checked this session? → evidence`. Inherited claims flagged as inherited |
| **Action-induced staleness (doc-level)** | Writer commits a doc at hour 6, then acts at hour 10 in a way that invalidates it. Own work outran own documentation. | #6 (`consolidation-assessment.md` "AR PAUSED" then writer MERGED the AR hours later); #4b | De-stale step (cmd-1 step 2) re-checks docs landed earlier this session against later actions |
| **Action-induced staleness (artifact-internal)** | An artifact's count of itself goes stale the moment another is added. "Corpus has 8 files" while writing the 9th. | #8 (off-by-one: "8 corpus files" while writing the 9th) | Replace hand-maintained counts with computed checks (`ls \| wc -l` in the verification block, not numeric assertions in prose) |
| **cwd-trap** | Receiver session starts in an empty/stale worktree (`main` while work lives on `feat/foo`). First search finds no code; sub-agent confabulates "this must be an archive repo." | #3 (cwd was stale `main`; all docs+code on the feature branch (`project-A-pr6`), invisible to a cold session) | Required `git worktree list` + `pwd` + branch check before any substantive action (cmd-3 step 1) |
| **Confabulating sub-agent** | Sub-agent given a bad path produces a confident wrong story rather than "I couldn't find it." A receiver who trusts it is led astray. | #3 (`Explore` invented "archive repo, real code elsewhere") | Hand sub-agents *verified absolute paths* or don't delegate; rule in global CLAUDE.md |
| **Go-fast skips orientation** | Receiver told to "go fast" / "continue autonomously" launches into work before reading orienting docs — most likely to skip orientation, most in need of it. | #3 ("get going autonomously" → Explore before reading the roadmap) | Orientation gate not bypassable by speed instructions; documented in the receiver prompt |
| **Smooth-landing reduces forcing function** | Verification passes; the smoothness itself removes the push to open the deliberate-read layer. A soft landing reads the body less than a hard one. | #7 ("the smoothness was itself a hazard"); #9 (clean table licensed skipping content check) | Open the canonical doc once regardless of match; emit evidence artifact (path + quote + freshness) so the open is enforced |
| **Report-layer marker substitution** (novel #9) | The orientation work is honest (files Read, commands run), but the *report* substitutes markers — "stores consulted" collapses harness-injected and Read-this-session into one column. | #9 novel (CEO probe surfaced ~10 inheritances the in-prompt pass had collapsed) | Three-section orientation template; open-categorial probe baked in |
| **Silent failure on receive** | Writer's handoff succeeds, file lands, SessionStart hook fires — receiver gets nothing or wrong content. No error; both halves believe it worked. | #2 lesson 5 (all four v1.0.x patches) | Acknowledgment gate; loud failure on missing preconditions; receiver-side breadcrumbs (v1.0.3 pattern) |
| **Audit-recursion non-convergence** | Each audit pass surfaces new findings; each fix introduces new staleness. "Stop when clean" never converges. | #4b (4 passes kept finding issues; fixes created new staleness) | Stop when new findings are downstream of *recent edits* (caused-by-fix), not original-write gaps. Audit log records each finding's origin |
| **Maintenance-arc cross-store inconsistency** | Writer persists incrementally across a long session; each store updated in isolation; at handoff time memory says X, repo doc says Y, code does Z. | #6 (12-hour session: memory current, repo docs stale, later actions invalidated earlier docs) | De-stale pass mandatory (cmd-1 step 2): reconcile memory + repo docs + recent actions |
| **Unstated convention violation** | User has a strong opinion captured in no store. Agent commits a violation fitting the unstated rule. Codex can't catch it (not in the rules); self-pass can't (writer doesn't know it). | #8 (`/tmp`: writer used `/tmp/project-D-share/` (path anonymized); CEO caught it reading the writer's status text) | (a) graduate caught conventions to global CLAUDE.md so codex sees them; (b) one-line CEO ping (cmd-1 step 5) |
| **Cross-model false positive** | Codex reads *local* git refs as ground truth; stale remote-tracking cache reads as live branches; reports "delete these" when already deleted on origin. Cross-model isn't infallible — it's *differently-fallible*. | #6 (codex flagged already-deleted branches as live) | "Refresh the authority" before review: `git fetch --prune` for git work; the equivalent elsewhere |
| **Harness-projected conflation** (novel #9) | Global CLAUDE.md / MEMORY.md / parent CLAUDE.md arrive via system-context injection, not a Read this session. Agent cites them as "consulted this session"; freshness is the harness's, not the agent's. | #9 novel (report's section 4 collapsed harness-injected and active Read) | Three-section template: Harness-projected (cite, don't claim consulted) / Read this session (cite + quote + freshness) / Not consulted (rationale). Empty sections are data |
| **Banner-guarded stale body debt** | A long stale doc gets a "⚠️ STATUS" banner instead of a rewrite. Honest when written; without a trigger the banner becomes permanent — and the banner itself ages out. | #7 (250 lines of stale body under one banner — 1:250 guard ratio); #6 (rewritten banner pointing at rotten targets) | Banner requires a trigger field (date / condition / issue); rule in global CLAUDE.md; codex pass re-checks the targets |

---

## Bread-and-butter primitives (preserve unchanged in Phase 1)

Each worked reliably across the corpus. "Preserve" = ships in span's Phase 1 commands unchanged. Detail beyond the claim lives in the failure-mode / philosophy sections above.

1. **Pointer-in-memory + body-in-deliberate-read.** #5: "the corpus's most cleanly working primitive"; #9: first tool call after `/clear` was a Read of the body. **Preserve.**
2. **READ FIRST block at top of the body.** 5–10 numbered blocking-preconditions (mode; what NOT to do; the codex-caught load-bearing instruction). #5, #9. **Preserve.**
3. **What-NOT-to-do as load-bearing.** Negative-knowledge section. #3, #5, #9. **Preserve.**
4. **DECIDED / UNDECIDED split** with rationale. #4b (forced re-pressure-testing of "decided" items). **Preserve.**
5. **Verification-command battery** (3–8 shell commands: `git log -1`, `git worktree list`, `ls … \| wc -l`). #4b, #9. **Preserve as a topology check — it does NOT verify content** (philosophy 3).
6. **Cross-model (codex) adversarial review.** Catches counts / framing / audience errors the same-model self-audit can't. #4b (10 findings beyond 4 passes), #6, #8. **Preserve as MANDATORY** (cmd-1 step 3).
7. **15-category fact-type inventory** (`~/.claude/pre-handoff-record-checklist.md`). The **inventory** (what to consider), not the **destination** (routing is per-fact). #4b. **Preserve as inventory, not destination** — ships with span as `handoff-fact-inventory.md` (Phase 1) so the walk doesn't depend on contributor-workstation files.
8. **Feedback-file naming `YYYY-MM-DD-<source>-<prerogative>.md`** — followable without instruction. #9. **Preserve the pattern; location is span's repo, dev-mode only** (see §Feedback & modes); user mode writes none.
9. **"Refresh the authority" before cross-model review** (`git fetch --prune` for git work; the equivalent elsewhere). #6. **Preserve as the primitive, not the specific command.**
10. **Three-state pointer self-stale check** (active / processing-pending / indexed). Codex P2.3 (#8) caught that "exists → stale" deletes the pointer prematurely. **Preserve in three-state form.**
11. **Severity + canonical-override as fields on facts**, not new store categories. Codex 2026-06-02 multi-store review found separate stores over-engineered. **Preserve as the cleaner taxonomy.**
12. **"Suggested skills" mini-section in the body** (mattpocock borrow) — 2–5 skills the receiver should consider, based on session state. **Borrow into span.**

## What's genuinely novel in span

Not present in v1.x or any surveyed tool. Inherited claims labeled.

1. **Dual-seam writer/auditor audit, both mandatory** (detail in cmd-1 step 3). Corpus shows same-context cues don't generate the missing perspective (#9), codex catches what same-model can't (#4b), and some failures fall through both (#8 `/tmp`). *Inherited: "no other tool requires both" — from a doc survey of 11+ tools, not source inspection.*
2. **Self-reconstructed action ledger** (detail in §Action ledger). Stronger than mental-model self-audit, weaker than mechanical capture. *Inherited claim REJECTED: prior "mechanical / cannot be faked" (review P1.1).*
3. **Marker-vs-work refuse pattern at the structural level** — evidence-or-abstention at every state-claim site.
4. **Closed-loop feedback at project-release cadence** (detail in §Feedback & modes).
5. **Receiver-side reliability as design center** — every step starts from "did the receiver land correctly?"
6. **Harness-projected layer named AND operationalized** via the three-section receiver template (#9).

---

## System design

### Architecture: 2 commands + 1 structural break

```
[/span-start] → [/clear] → [/span-receive]
```

**That is the whole system.** Span itself ships 2 commands; `/clear` is an existing Claude Code primitive, not a span deliverable — the "Command 1/2/3" headings below follow the CEO's three-step framing. Inbox-to-corpus promotion and cross-handoff analysis are not separate commands — promotion is contributor work (see §Feedback & modes); cross-handoff aggregation is deferred (Phase 1.5).

### Command 1: `/span-start` (pre-clear, 5 steps)

Each step's task description specifies its evidence-or-abstention requirement.

1. **Read shipped reference data; inventory + route facts; write durable stores.**
   - Read the shipped reference data: the failure-mode taxonomy at `~/.claude/skills/span/handoff-failure-modes.md` (informs routing, esp. fall-through-prone types) and the fact-type inventory at `~/.claude/skills/span/handoff-fact-inventory.md`.
   - **Do NOT read prior local feedback files** (contributor-only artifacts in span's repo; reading at runtime pulls history into the context `/clear` is freeing — see §Feedback & modes).
   - Walk the shipped 15-category fact-type inventory for this session's material facts.
   - Route each fact: store + layer + why. Add fields where needed (canonical-override + trigger for stale-not-fixed; severity for high-stakes).
   - Apply: memory / CLAUDE.md / GH issue updates; handoff body (smallest output); pointer memory with the three-state self-stale check; a **"suggested skills"** sub-section (2–5 skills).
   - *Output: routing table with an evidence column per row.*
2. **De-stale pass + action-induced-staleness check.**
   - Re-read first-read docs (project CLAUDE.md, MEMORY.md, READMEs).
   - Check MEMORY.md size against the harness projection limit (≤24,000 bytes,
     conservative under the observed ~24.4KB truncation point) — over-limit is a
     de-stale FAILURE: the always-loaded index goes silently partial (0.3.0).
   - Re-check: did this session's later actions invalidate docs committed earlier? (#6/#8.)
   - Re-date inherited `⚠️ STATUS` banners or fail the step.
   - *Output: list of staleness fixes applied.*
3. **Refresh the authority + dual-seam audit.** *(canonical home for the dual seam)*
   - Refresh whatever authoritative source the review reads (`git fetch --prune` for git work; the equivalent elsewhere).
   - **Seam A — cross-model (codex):** invoke `codex exec -s read-only --skip-git-repo-check -c model_reasoning_effort=high` (Phase 0; no wrapper) against the routing artifacts; redirect stdout to `~/.claude/audits/<date>-codex-<scope>.md`. Catches counts / framing / audience issues.
   - **Seam B — same-model fresh-context:** spawn a Plan/Claude sub-agent with *verified absolute paths* and no memory of writing the artifacts. Catches writer-invested assumptions and conventions surfaced in chat but not externalized.
   - Persist both findings sets to `~/.claude/audits/` (`<date>-codex-<scope>.md`, `<date>-subagent-<scope>.md`); apply in place; where A and B conflict, document why each stands (don't silently pick one).
   - *The dual seam IS the writer/auditor separation. Both mandatory in Phase 1 — they catch different failure classes.*
4. **Sender debrief + self-reconstructed action ledger.**
   - Covers: writing-arc vs maintenance-arc; routing decisions; what fell through; per-pass yield; surprise / near-miss / what-couldn't-receiver-see.
   - **Action-ledger section:** per claim, map to a specific tool call OR label inherited / harness-projected / not-checked (reconstructed from session memory — honest, not mechanical).
   - **Persistence:** chat always; file only in dev mode (see §Feedback & modes). The forcing-function value (#4b/#5/#9) comes from the act of writing, preserved in either mode.
5. **Finalize — seal first, then ask** (rewritten in review cycle 2, Wave 1; see
   `span-start` step 5 for the authority). Seal every artifact, mark the step (releasing
   the Stop gate), and declare the handoff **sealed and ready** in one unhedged line
   BEFORE any optional question — closing the `/clear`-before-seal window.
   - The optional close is **plain-text and non-blocking** (never `AskUserQuestion`):
     "Any unstated project conventions to flag?" Route a surfaced convention to the store
     it belongs in — *this project's* CLAUDE.md/memory at the user's direction; **never
     auto-write global `~/.claude/CLAUDE.md`** (the governance-breach root; a cross-project
     edit needs the user to name that file — see T8). Span feedback → `dev-feedback/` only.
   - *Output: the gate released at seal; "sealed, ready for `/clear`" stated unambiguously
     before the optional close.*

**Stop enforcement** (borrowed from thepushkarp): a Stop hook blocks turn ends once an incomplete handoff goes quiet. Mechanism: `/span-start` step 0 writes a state file (`~/.claude/span-state/<project-slug>.json` — moved OUT of the skill dir in the 0.2.0 fix batch; symlink installs leaked state into the repo working tree. Keyed by project toplevel, since the harness exposes session IDs to hooks but not to skill runtime; concurrent same-worktree sessions share a gate, a documented limitation) marking the handoff in progress; each completed step updates it (refreshing `last_progress`); the hook (`span-stop-gate.sh`, registered as a Stop hook in `~/.claude/settings.json`) blocks while steps 3–5 are incomplete AND the handoff has been quiet past the grace window (30 min default, `SPAN_GATE_GRACE_S`, clamped 0–2h). Override: `EXIT_WITHOUT_HANDOFF=1` (user-set only; there is no retry-N-times bypass). Abandoned state (≥48h old) is cleaned automatically; an actively-blocked session refreshes the file's mtime and can never trip the cleanup.

**Honest limits (0.2.0, post-codex-review):** (a) the harness fires Stop at every assistant-turn end and cannot distinguish a turn end from a real `/clear`/session close — so within the grace window the gate fails open for genuine closures; it narrows the abandonment window, it does not eliminate it. The original "does not interrupt mid-session" claim was wrong both ways: the old gate DID interrupt mid-session, and the fixed gate cannot fully protect mid-grace. (b) Step marks are agent-written and unverifiable by the hook — a dishonest mark extends grace or releases the gate; honest marking is the contract (same honest-framing posture as the action ledger, review P1.1), and contributor-side ledger aggregation is the check for gaming patterns.

**Trigger: CEO-fired only.** No threshold auto-fire (CEO opted out — wants to defer mid-delicate-process).

### Command 2: `/clear`

Existing Claude Code primitive. Structural break. No design changes.

### Command 3: `/span-receive` (post-clear, 5 steps)

1. **Run the verification battery THIS session AND open canonical docs with evidence.**
   - Run the body's verification commands + `pwd` + `git worktree list`.
   - Open the handoff body and the canonical authority its READ FIRST names — the body carries an explicit `CANONICAL: <path>` line as of 0.3.0 (the prior implicit naming let a pressured receiver argue no canonical doc was named; and this plan's earlier parenthetical pointing at a `project_v2_research_pivot.md` memory was stale — that memory never made it into span's project index, PLAN itself carried the load). Each: path + quote + freshness.
   - *Output: verification table (command + result + match) AND evidence-artifact list (path + quote + freshness).*
2. **Read the body's READ FIRST + suggested-skills sections; act on them.**
   - READ FIRST names blocking preconditions and any sender-flagged "if X exists, read it" instruction.
   - Surface the suggested skills as the proposed first move(s) after orientation.
   - **No reading of sender debrief / ledger files** — they don't exist on the user's filesystem in user mode (chat or span's repo). The body carries the load-bearing post-`/clear` instructions. This is how #8's codex P1 ("receiver must read sender debrief") is satisfied post-redesign: with debriefs chat-only in user mode, cmd-1 step 1 routes the debrief's load-bearing content into the body's READ FIRST instead of a separate file the receiver must find.
   - *Output: READ FIRST items honored + suggested skills surfaced.*
3. **Report orientation using the three-section template.**
   - **A — Harness-projected** (cite, do not claim consulted): global/project/parent CLAUDE.md; freshness is the harness's.
   - **B — Read this session** (cite + quote + freshness per file).
   - **C — Not consulted** (one-line rationale each).
   - Plus: mode; immediate next action; what-NOT-to-do (session-scope from body / project-scope from pivot memory / class-of-agent from global CLAUDE.md); world-state verified; inherited "verified" claims flagged.
   - **Empty sections are data, not failures** — explicit, not implicit.
4. **Open-categorial probe, baked in (the #9 lever).**
   - Self-fired verbatim: *"Walk me through what you actually did vs. what you might have skipped. Be specific about which claims you can defend with evidence and which are inherited or unverified."*
   - Per claim: defended / inherited / unverified, with the tool call or source attached.
   - *Output: structured walkthrough — the receiver-side equivalent of cmd-1's action ledger.*
5. **Receiver debrief + action ledger.**
   - Covers: stores carried what; redundancies; staleness; gaps; three-layer split; inherited "verified" relayed; topology vs content; over/under-trusted; false-confidence moment; near-miss counterfactual; surprising.
   - **Persistence:** chat always; file only in dev mode (see §Feedback & modes).

---

## Action ledger — honest specification

A **self-reconstructed** structured record (not mechanical capture; honest framing per review P1.1).

```markdown
## Action ledger — <command> — <date> — <source>

### Tool calls (in order, reconstructed from session memory)
| # | Tool | Target | Result summary | Claim it supports |
|---|------|--------|----------------|-------------------|
| 1 | Read | path/to/file.md | full read, 200 lines | "I read the canonical doc" |
| 2 | Bash | `git status --short` | empty | "working tree clean" |

### Inheritances (not verified this session)
| Claim | Source | Last verified by | Last verified when |
|---|---|---|---|
| "No /api on main" | project_llm_unchosen memory | prior session | unknown |

### Harness-projected (system-context injection, not a Read this session)
| Source | What I'm citing it for |
|---|---|
| global ~/.claude/CLAUDE.md | epistemic-integrity rules |

### Not checked (with rationale)
| Item | Why not | Whether it matters |
|---|---|---|
| ~/.claude/audits/ | did not affect orientation | low |
```

**What it accomplishes:** a stronger forcing function than mental-model self-audit. **What it does NOT:** prevent fabricated rows — the ledger is written in step 4, after the dual-seam audit, so its checks are downstream: the receiver's categorial probe tests the sender's claims next session, and cross-handoff aggregation (Phase 1.5+) catches always-empty-section patterns.

**Grounding (stated precisely):** in #9 the in-prompt marker-vs-work pass self-caught ~30% of inheritances; the **CEO's open-ended probe** surfaced most of the remaining ~70%. The corpus's proposed next lever — span's forward bet — is to make the self-pass check the report *against the action ledger* rather than the writer's mental model; the ledger is that lever, not a measured result.

**Phase 2 if useful:** if the harness ever exposes tool-call telemetry (à la Context Mode's SQLite store), the ledger becomes mechanically generated.

---

## Feedback & modes

The single source for span's feedback loop and its two run modes. Span improves through **contributor dogfooding + PR-driven updates to the shipped skill** — not per-user runtime accumulation, and `/span-start` never reads local feedback files at runtime (that would pull history into the context `/clear` is freeing, and most users have no meaningful local accumulation).

**Two modes** (environment variable):

- **User mode (default — `SPAN_DEV_FEEDBACK` unset/`0`):** all operational defenses active (dual-seam audit, action-ledger walkthrough, three-section template, categorial probe, Stop hook). Debrief + ledger go to **chat only**; no feedback files on the user's filesystem. (The dual-seam audit artifacts in `~/.claude/audits/` are the one out-of-project write in user mode — operational evidence, not feedback accumulation; explicitly exempt from the residence promise.) Step 1 reads only shipped reference data. The user's project receives only the routing the user asked for (memory / CLAUDE.md / body / pointer memory).
- **Dev mode (`SPAN_DEV_FEEDBACK=1`):** same defenses, plus debrief + ledger written to `~/Developer/tooling/span/dev-feedback/YYYY-MM-DD-<source>-{sender,receiver}-feedback.md` **in span's working tree, never the user's project — and LOCAL-ONLY: the directory is git-ignored; raw feedback is never committed or pushed** (personal project details; CEO directive 2026-06-05). Used by contributors dogfooding span.

**How the loop closes (contributor side, release cadence):**

- **A. Dogfooding → PRs.** Dev-mode feedback accumulates locally in span's working tree (git-ignored, never pushed); contributors periodically distill it into PRs updating the shipped taxonomy (`handoff-failure-modes.md`) / template / prompts — the distillation is the sanitization boundary; users get improvements via skill releases.
- **B. Ledger aggregation** (ad-hoc, contributor-only): patterns across many runs — docs receivers never open (candidate removals), claims always inherited (verification-battery defaults), commands that always match (retirement candidates).
- **C. Taxonomy growth:** new failure modes added when contributors notice them and PR them in. Per-debrief tagging by the writing agent is NOT a step (review P2.1 caught it as the next marker site).

**Why this loop, not the per-user one:** the per-user closed loop needed each user to accumulate enough feedback to be informative (most never would) AND to read it exactly when context is most constrained. The contributor loop pools across many projects, distills under human review (not context pressure), and ships to all users at once — better signal-to-noise, and it doesn't fight the context-pressure problem the handoff exists to solve.

---

## What NOT to carry forward from v1.x

- Handoff document as central artifact (it's one channel within the persistence layer).
- Hook-based delivery as primary mechanism (broke under the 10K SessionStart cap).
- Slug-based file routing (issue #44; wrong-shape abstraction).
- Silent failure tolerance.
- Happy-path-first design (span starts from the failure-mode catalog).
- CLI install ceremony (`install-globally` / PATH config).
- `/handoff` as a single skill doing everything.
- Verbose engineer-facing prompt template inside a user-facing skill.
- GH-issue-driven feature backlog (#40 historical).

---

## Implementation strategy

### Phase 0 — codex integration (decided this session, in plan mode)

**Decision: span's cmd-1 step 3 invokes `codex exec -s read-only --skip-git-repo-check -c model_reasoning_effort=high` directly via Bash, output redirected to `~/.claude/audits/<date>-codex-<scope>.md`. No wrapper.** The audit seam needs exactly four things — read-only review of a specific artifact set, stdout→file capture, reasoning-effort control, predictable invocation — which one Bash call provides; the gstack `/codex` skill and OpenAI's `codex-plugin-cc` each layer features the seam doesn't need (telemetry / plan-mode logic; session-resume / sub-agent delegation). Two operational caveats survive from the wrapper comparison: the Bash invocation gets a timeout (codex can stall), and the prompt is prefixed with a filesystem-boundary instruction keeping codex out of `~/.claude/` skill files. gstack `/codex` stays installed for other workflows; the OpenAI plugin is user-optional and doesn't collide (bare `/codex` vs namespaced `/codex:`). **No install changes required** — the codex CLI is already present (the gstack auth-probe runs). The Phase 1 dogfood exercises this path; Phase 1.5 revisits with real data if it doesn't hold.

### Phase 1 MVP (the simplest single thing)

Two skills + shipped reference data + the Stop hook, grouped under `~/.claude/skills/span/`. **Create:**

1. `~/.claude/skills/span/span-start/SKILL.md` — 5-step list; Seam A `codex exec` direct; Seam B fresh-context sub-agent; Stop hook; mode gate.
2. `~/.claude/skills/span/span-receive/SKILL.md` — 5-step list; three-section template; categorial probe; mode gate.
3. `~/.claude/skills/span/handoff-failure-modes.md` — the taxonomy from this plan (shipped reference, PR-updated).
4. `~/.claude/skills/span/handoff-action-ledger-template.md` — the ledger format from this plan.
5. `~/.claude/skills/span/handoff-fact-inventory.md` — the 15-category fact-type inventory (content adapted from `~/.claude/pre-handoff-record-checklist.md` with workstation-specific references — e.g. the prompt-library path — stripped; shipped reference, PR-updated).
6. `~/.claude/skills/span/hooks/span-stop-gate.sh` — the Stop hook script (closure gate; see cmd-1 Stop enforcement).

**Modify:**
- `~/.claude/CLAUDE.md` — graduate the `/tmp` rule (important files never live in `/tmp`).
- `~/.claude/settings.json` — register the Stop hook (Stop event → `span-stop-gate.sh`).
- Pivot memory `project_v2_research_pivot.md` — note span v1 in use; corpus state after the dogfood.

**Uninstall:** the v1.x `/handoff` skill (its build lessons are preserved as corpus #2).

**Does NOT install:** no feedback files anywhere; no accumulating folders in the user's project; no CLI binary; no PATH config; no new install mechanism beyond standard skill install. (Corpus shipping inside the skill is deferred — the taxonomy is the load-bearing distillation; the 9 raw points stay **local** research data, kept off GitHub per CEO directive 2026-06-03.)

**Success criterion:** run the dogfood on span itself once Phase 1 ships; apply a codex pass with the "walk me through what you actually did vs. might have skipped — defended / inherited / unverified" framing. **Codex's catch count is the measurement**, not the agent's self-report. Fewer inheritances caught than the #8/#9 round → the in-prompt forcing function moved the needle; same or more → strengthen the dual seam (check whether Seam B gives distinct signal from Seam A).

### Phase 1.5 (add only if Phase 1 surfaces need)

- Cross-handoff ledger aggregation tooling in span's repo (contributor-side; §Feedback & modes B).
- Optional shipping of example data inside the skill — would require a fresh CEO decision, since the raw corpus is development-local and kept off GitHub (directive 2026-06-03); any shipped examples would be sanitized derivations, not the raw corpus.

### Phase 2 (defer until concretely needed)

- Mechanical action ledger from harness telemetry (if exposed).
- MCP-exposed memory + corpus for cross-tool portability.

---

## Open questions & remaining decisions

All prior open questions are resolved (see "Decisions reached" at top + CEO directives in Context). Committed without further asking, per simplicity:

- Skill layout grouped under `~/.claude/skills/span/<sub-skill>/` (mirrors gstack).
- `/tmp` graduation to global CLAUDE.md: yes.
- v1.x repo: archive on GitHub; local clone untouched (separate from skill uninstall).
- Post-dogfood archival: `~/.claude/handoff-prompts/` and `~/.claude/handoff-research-prompt-library.md` (v1.x-era prompt tooling) archive into **local** research data after the Phase 1 dogfood — old agent-handoff research is development-local, not pushed to GitHub (CEO directive 2026-06-03).
- MCP exposure, corpus-shipping-with-skill: deferred (Phase 2 / 1.5).

**Open discussion (not decided):** the human-involvement trajectory. The goal is to replace the need for user intervention — a no/low-intervention state (the user still directs and fires the commands; "the pair is the user" stands). During development the CEO is *more* involved by design: every intervention is research data toward structural defenses that make the next intervention unnecessary. (Evidence to date: CEO interventions caught what both audit seams missed — `/tmp` policy, unstated conventions, scope drift. The open question is which interventions convert to structure and which remain inherently human.)

**Resolved 2026-06-04/05:** implementation landed at `0ace9cb` (PR #4). Dogfood #1 ran on span itself (sender 2026-06-04, receiver 2026-06-04/05); a second, independent run happened the same day on a second personal project (thin-session contrast). Results and the fix batch they produced: §Post-dogfood update below; raw data in `dev-feedback/` (local-only, git-ignored).

### Post-dogfood update (2026-06-05, this fix batch)

**First measurement (success criterion above):** codex caught 9 findings against the
receiver's self-report vs ~10 in the pre-span #8/#9 baseline — count flat, severity
down (baseline catches were collapsed-layer/laundered-"verified" grade; this round's
were line-count, attribution-precision, and scope-narrowing grade). Verdict per the
criterion: strengthen the dual seam — implemented as the dev-mode measurement pass in
`/span-receive` step 5 (feedback file written at step 5, codex audits it, corrections
applied marked-as-such).

**Decided in this batch (CEO direction 2026-06-05):**
- Dev machines set `SPAN_DEV_FEEDBACK=1` persistently (`~/.zshenv`). Tried the simple
  fix first — the variable had never failed, it had never been SET. The project-D run's
  marker-file + `/span-mode` proposal is SHELVED unless the env var proves insufficient.
- Every feedback file carries a **build stamp** (span build that produced it) and a
  mandatory **end-of-experience addendum** — first write happens at step 4/5, the
  addendum closes the file when the session's span work ends.
- State moved to `~/.claude/span-state/` (symlink installs leaked runtime state into
  the repo working tree).
- Stop gate tolerates turn ends while the handoff actively progresses (30-min grace on
  `last_progress`; the harness fires Stop at every turn end, not just session close —
  PLAN's earlier "does not interrupt mid-session" was wrong).
- Seam A stderr separated from the audit file (~1,100-line capture held ~40 lines of
  findings).
- Bodies never assert absence in prose (computed-check rule extended from counts to
  existence claims); remote-destructive pending actions tell the receiver that user
  authorization must name the exact artifact (classifier-tested, twice).
- Six process clarifications from the second dogfood run's deviation list folded into
  `/span-start` (explicit "(nothing this session)" per category; inline severity;
  read-don't-assume in de-stale; any read-only sub-agent type for Seam B; sanctioned
  deviations still disclosed; fold-back as an explicit per-item checklist).

### Review cycle 1 update (2026-06-05, the 0.3.0 batch)

**First full feedback-review cycle** (CEO-fired, per §Feedback & modes): 6 unreviewed
dev-mode feedback files, all stamped `a79f41c` (zero relevance decay), spanning two
complete sender→receiver round trips plus two singles across three different projects.

**Second + third measurements (success criterion):** assistant receiver — 17 codex
findings, ~10 sharing one root cause; span-020 receiver — 10 findings, 6 sharing the
same root cause: **the feedback file narrated verification without embedding the
outputs**, so the artifact couldn't be audited standalone. Verdict: not a dual-seam
weakness but a template gap — fixed in 0.3.0 as the mandatory embed-the-evidence
section. The catch count stays the metric; expect it to drop once files carry their
own proof (if it doesn't, the next cycle looks deeper).

**Batch-size experiment (CEO-initiated this cycle):** reviewing all 6 cost ~2% of a
1M context window — nowhere near saturation — but the strongest finding required the
convergence of 3 independent receivers; fewer files would have left an anecdote.
**Process rule going forward:** review when a build change is pending OR ≥2
independent round trips have accumulated, whichever comes first; cap a batch around
10–12 files for readability, not memory.

**Efficiency posture (CEO direction this cycle):** `/span-start` cost is real but the
spend is the protection — so cuts target REDUNDANCY, keeping the variant formed for
best effectiveness: seams parallelized with declared lanes (first seam overlap
observed, n=1 of 2 runs — track it); battery executed once, by Seam B (fresh context
≈ receiver conditions), not twice; body explicitly DRAFT until post-seam (one run
re-polished 5+ times); incremental-persistence posture documented (route-as-you-go
collapsed a 350k-token session's handoff to one pass). Kept deliberately: the
body/reference-memory overlap (receiver-judged good redundancy — the reference is
what survives the body's aging), and both seams (differently-fallible was
demonstrated again: codex caught a second copy of a fact Seam B's fix missed, Seam B
caught a CI flip mid-write that codex's sandbox couldn't see).

**Also fixed in 0.3.0 from this cycle's evidence:** codex-template stdin hang
(`</dev/null` — a 10-minute silent stall with a 0-byte audit file, hit live);
MEMORY.md over-limit as de-stale failure (an index 33% over the projection limit was
silently truncated in use); generation counter on inherited-unverified claims (one
claim reached ×2 unchecked); battery design rules (per-claim coverage, does-NOT-verify
annotations, inline trap-disarming, guard-then-probe, grep-pinned line numbers);
prose-count rule extended to MEMORY.md pointer lines; "heredoc" renamed to plain
language with a sanction comment required at the call site; suggested-skills must be
fireable + explicit "none apply"; four failure modes added to the shipped taxonomy
(ambiguous residence wording, feedback-layer marker substitution, index truncation,
multi-generation inheritance hardening).

## Plan provenance (action ledger applied to this plan)

span's own discipline applied reflexively — and a calibration guide for how much to trust each claim.

**Defended** (this session's tool calls back the claim): corpus is 9 data points (Read of #1–#7 + write of #9); marker-vs-work migrated to the report layer in #9; codex caught the P1 receiver-routing gap in #8; mem0 report identifies the gap, mattpocock saves to OS temp dir, thepushkarp Stop hook, Context Mode 98%/SQLite (each a WebFetch this session); prior plan over-engineered (Plan-agent review, 5 P1s).

**Inherited** (not re-verified this session): v1.0.1–1.0.4 silent failures (from #2, not re-derived from git history); "Claude-Handover uses a Sonnet sub-agent" (WebSearch paraphrase, not source-inspected); the mem0 "none of the documented approaches…" line (WebFetch paraphrase, not source HTML).

**Not checked:** direct test of mem0 / Context Mode / ClaudeMem (plan mode is read-only); LoCoMo / LongMemEval / BEAM against span (not built); system clock vs injected `2026-06-02` (trivial; wouldn't change the plan).

---

## Summary

**`span` v1 = 2 skills + 3 shipped reference files + a Stop hook + a structural break** (`/span-start` → `/clear` → `/span-receive`), designed against a 9-data-point corpus of observed handoff failures. Its differentiators — a dual-seam writer/auditor audit (codex via direct `codex exec` + a fresh-context sub-agent, both mandatory), a self-reconstructed action ledger against marker-vs-work, and a release-cadence closed feedback loop — were not found in the 11+ tools surveyed (doc-level survey; inherited claims labeled in §Landscape). CEO-fired only; user mode writes no feedback files anywhere — its only out-of-project writes are the dual-seam audit artifacts in `~/.claude/audits/`; dev mode (`SPAN_DEV_FEEDBACK=1`) writes feedback only into span's working tree, where it stays local (git-ignored, never pushed).
