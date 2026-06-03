# `span` v1 — system plan (brand-new context-transition system, spiritual successor to agent-handoff v1.x)

> Designed 2026-06-02; revised 2026-06-03 by Claude (Opus 4.7, 1M) working with the CEO. Replaces agent-handoff v1.x (dispensed with). Informed by 9 corpus data points + the dogfood pair + landscape survey of 11+ existing handoff/memory tools + an adversarial Plan-agent review that caught 5 P1s on the prior draft + CEO direction this session that resolved all open questions including the final name (`span`).
>
> **The new project is `span` v1** — *not* agent-handoff v2. The corpus historically used "v2" as shorthand for "the brand-new project that replaces v1.x"; the final name is `span` and the version is v1 (this is `span`'s inaugural release, not a continuation of agent-handoff's version numbering). Where this plan still uses "v2" in historical text it means "the spiritual successor being designed" — read as "`span`".
>
> **Revision history within this plan-mode session:**
> 1. Initial draft — 3-command architecture, 12-step + 10-step commands, mechanical-action-ledger claim, 10 open questions.
> 2. Landscape-survey added — Context Mode, ClaudeMem, thepushkarp/handoff, mem0, MemMachine, mattpocock and 5+ others; the "no other tool has audit/evidence/feedback/ledger" claim grounded.
> 3. Adversarial-review fixes applied — action ledger honestly reframed as self-reconstructed (not mechanical); cross-model review IS the writer/auditor seam; 2 commands not 5; 3 open questions not 10; three-section orientation template; categorial-probe baked in; feedback loop closes.
> 4. Cryptic-items expansion (post-CEO feedback 2026-06-03) — plan survives `/clear`; corpus data points (#1–#9) given a quick-reference legend; failure modes get "what happens" cells; primitives get full explanations; landscape tools each get a one-line description; dual-seam audit confirmed (both codex + sub-agent); no hook-trigger (CEO explicitly opted out); working name was `bridge` at this draft.
> 5. Phase 0 completed inline (per CEO directive 2026-06-03: "all of the research to support the process of analysis, doing the choice analysis, and then making a decision can all happen in information space, during planning mode"). Investigated `codex-plugin-cc` (https://github.com/openai/codex-plugin-cc) and re-read the gstack `/codex` skill source. Decision committed in-plan: `span`'s audit seam invokes `codex exec` directly via Bash from inside command 1 step 3; neither wrapper is a dependency. gstack `/codex` skill stays installed for other workflows; OpenAI plugin is user-optional. No install changes required to start Phase 1.
> 6. Final naming committed. Project is `span` (CEO's choice over `bridge`/`relay`/`handoff`). Skills are `/span-start` and `/span-receive`, grouped under `~/.claude/skills/span/`. Versioned as `span` v1 — *not* "agent-handoff v2." The "v2" framing in earlier corpus text was working shorthand; the new project starts at v1 because it is a new project, not a continuation.
>
> 7. **This revision: data-residence model rewritten** (CEO clarification 2026-06-03). The prior draft conflated "data the system reads" with "data the system writes" and conflated "skill internals" with "data global to the user across all their projects." The CEO's sharp questions resolved both: (a) writes to taxonomy/template only happen during span's own DEVELOPMENT, not normal user operation — so they're skill internals shipped by the maintainer, not user-scoped data; (b) per-session feedback files are useful only for span's continued research — gate them behind a dev-mode flag; (c) `/span-start` should NEVER read local feedback files (wrong project scope, context bloat at the worst moment, folder bloat over time); (d) feedback files don't belong in the user's project at all — they belong in the span project's own folder, for contributor use only. Plan now reflects: skill ships with reference data (taxonomy + template); user mode writes nothing outside their project; dev mode writes feedback files only into span's repo. Closed-loop intrinsic feedback is at the project-release cadence (contributors PR improvements; users get updates via skill releases), not per-user runtime.

---

## Context

agent-handoff v1.x shipped 4 silent-failure patches in 9 days, all on the receive path. The 2026-05-31 pivot: dispense with v1.x; build a brand-new project from observation, not from naive assumptions. The v1.x repo lives at `~/Developer/tooling/agent-handoff/`; v1.0.4 was the last release; the v1.x `/handoff` skill is still installed but slated for uninstall as part of `span` v1 rollout.

The corpus at `~/.claude/` now holds 9 data points (#1–#7 plus the dogfood pair #8/#9 — see the philosophy section below for the quick-reference legend). The dogfood surfaced one new finding: marker-vs-work has migrated from "downstream work" (#5) to "the report describing the orientation itself" (#9). The CEO has invoked plan mode to consolidate findings into `span`'s design.

CEO directives this session: 3-command architecture (compressed to `/span-start` + `/clear` + `/span-receive`); intrinsic feedback that closes the loop (write-data isn't enough; the next run must read the prior run's data); elegant / surgical / "simplest single thing"; hard `/clear` as design center (if it works there, it works in weaker cases); preserve what's working without losing sight of it; no bullshit sycophancy; the plan itself must survive `/clear` before implementation (so the plan is its own next-session orientation material — expansions and inline definitions everywhere).

The plan's prior draft over-engineered: claimed mechanical-action-ledger when it was self-reported, claimed a writer/auditor "seam" via a sentence-in-a-prompt, inflated 3 commands to 5 over time, deferred 10 decisions to the CEO. This revision applies the adversarial review's fixes AND the CEO's direct feedback — the system is *shorter and sharper*, not more comprehensive.

---

## Goals

1. **Make context transitions reliable.** Every `/clear`, compaction, or session-end lands the receiver in a state where their next action is correct on the first move.
2. **Refuse markers structurally.** Honest abstention is the path of least resistance; faking depth requires effort. Architecture is the check, not user vigilance.
3. **Improve through use — at release cadence, not per-user runtime.** Contributors dogfooding span generate feedback files in the span repo; periodic review distills findings into PRs that update the shipped taxonomy / template / prompts; users get improvements via skill releases. The skill itself never reads users' local feedback at runtime (that would pull historical artifacts into the very context window the handoff is freeing). The loop closes at the project level, not per-user.

---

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

## Guiding philosophy (load-bearing)

The corpus data points are abbreviated below as `#N`. Quick legend so this plan survives `/clear`:
- **#1** (`pre-handoff-record-checklist.md`) — writer-side 15-category checklist from a manual project-A handoff. The CEO's source artifact.
- **#2** (`handoff-design-lessons-from-v1-build.md`) — 8 builder-side lessons from shipping v1.0.1–1.0.4 of agent-handoff.
- **#3** (`handoff-receiver-experience.md`) — receiver-side retro of the same project-A manual handoff as #1. Surfaced the cwd-trap.
- **#4a** (`handoff-active-session-2026-05-31.md`) — the bespoke handoff artifact written 2026-05-31 (same-agent round-trip half).
- **#4b** (`handoff-sender-experience-by-claude.md`) — sender debrief on writing #4a.
- **#5** (`handoff-receiver-experience-by-claude.md`) — receiver debrief on receiving #4a. First same-agent round-trip; surfaced marker-vs-work as the failure mode that survives full continuity.
- **#6** (`handoff-sender-experience-project-A-2026-06-02.md`) — sender feedback from a long maintenance-arc engineering session on project-B. Surfaced action-induced staleness from own later actions.
- **#7** (`handoff-receiver-experience-project-A-2026-06-02.md`) — parallel receiver in project-A. Surfaced "smooth landing as hazard" and "freshness provenance" as the next frontier.
- **#8** (`2026-06-02-claude-dogfood-sender-feedback.md`, in inbox) — dogfood sender debrief. Caught the `/tmp` policy violation. Codex P1 fix: receiver must read sender debrief.
- **#9** (`2026-06-02-claude-dogfood-receiver-feedback.md`, in inbox) — dogfood receiver debrief. Surfaced: marker-vs-work migrating to the report layer; harness-projected as third layer; in-prompt forcing function = ~30% self-catch, external probe surfaces remaining ~70%.

Now the principles. Each one expanded with what it prevents and where it grounds.

1. **The handoff is not the persistence layer; it is one channel within it.** Most facts route to durable stores (project memory, global CLAUDE.md, GitHub issues, PR comments, git tags); the handoff body is the smallest output, not the largest. *Prevents:* form-filling completeness, bloated handoffs that bury the load-bearing facts. *Grounded:* #2 lesson 1 (the builder's own observation after shipping v1.x); reinforced #4b through #9.

2. **Context is transient; only durable files survive `/clear`.** Anything not on disk by command-end is lost — including the Claude task list itself (it's session-state, wiped at `/clear`). *Prevents:* designs that rely on in-session-state crossing the boundary. *Grounded:* observed directly across every same-agent receive in the corpus.

3. **Topology match ≠ content verification.** When `git status` + `pwd` + memory all match what the handoff predicted, that confirms *file/repo topology* — it says nothing about whether the docs, code, or "verified" claims are current. *Prevents:* the smooth-landing failure where a clean check removes the receiver's forcing function to dig. *Grounded:* #7 (receiver "no layering issues found" without opening the canonical doc), #9 (verification table's 8 matches felt like content verification).

4. **Pointer pushes; body pulls.** A short pointer in always-loaded memory pointing at a longer body in deliberate-read is the canonical primitive. The memory loads automatically; the body requires a Read tool call. *Prevents:* critical fact in deliberate-read with no always-loaded pointer being invisible to a cold receiver. *Grounded:* #5 called this "the corpus's most cleanly working primitive"; #9 confirmed (first tool call was Read of the body).

5. **Markers are the system's failure surface.** "verified", "complete", "looks fine", "no issues found" — every phrase that emits a conclusion without the evidence under it is a place where the work could have been substituted. The fix is structural: require evidence or honest abstention, never bare judgment. *Prevents:* the receiver substituting a summary for the work the summary is supposed to summarize. *Grounded:* #5 (3-bullet summaries substituted for extraction), #7 ("no layering issues found"), #9 (orientation report's section-6 marker-vs-work pass produced only ~30% catch).

6. **Cross-perspective is the only seam that holds.** A "fresh-eyes" sentence inside the same agent's same context is cosmetic — the same model with the same memory of what it just wrote rereads its own work with full investment. The seam that produces a genuinely different perspective requires either a different model (codex via `codex exec`) or a sub-agent in a fresh context. *Prevents:* writer/auditor seam being a phrase instead of a structural separation. *Grounded:* #4b (codex caught 10 findings 4 same-model passes missed), #9 (adversarial review of this very plan caught 5 P1s).

7. **The reporting layer is its own failure surface.** Doing the orientation work correctly (running commands, reading files) and *describing* the orientation correctly (the orientation report) are separate failure modes. An honest set of Reads can be reported as if it includes harness-injected content not actually re-Read this session. *Prevents:* the meta-level marker-substitution where the work is real but the report about the work isn't. *Grounded:* #9 novel finding (section 6 of the orientation report was the marker site; external probe surfaced ~10 inheritances the report had collapsed).

8. **Action-induced staleness is the dominant maintenance-arc failure mode.** Your own LATER actions can invalidate docs/memory/banners you committed EARLIER in the same session. A doc landed at hour 6 saying "AR PAUSED" becomes stale when you MERGE the AR at hour 10. *Prevents:* writers trusting "I recorded it" as equivalent to "the record is still true." *Grounded:* #6 (the AR PAUSED → AR MERGED case in project-A), #4b (audit edits invalidating earlier counts), #8 (off-by-one corpus count invalidated by writing the new corpus member).

9. **Deferral without a trigger is abandonment.** "Deferred until <date | condition | tracked issue>" is a real deferral. "Deferred" alone is abandonment with better manners. Every deferred fix ships with a date, a condition, or a tracked issue or the deferral isn't honored. *Prevents:* permanent banner debt — a "⚠️ STATUS" banner that was supposed to be temporary becomes permanent when no trigger forces the real fix. *Grounded:* #7 (the project CLAUDE.md banner-over-stale-body), now in global epistemic-integrity rules.

10. **Negative knowledge is half the corpus's value.** "What NOT to do" is as load-bearing as "what to do." A handoff that lists 5 don'ts but only 2 dos may be more useful than the reverse, because the don'ts prevent immediate wrong moves that the receiver is otherwise primed to make. *Prevents:* receivers re-litigating shelved directions or repeating known-bad patterns. *Grounded:* #3 takeaway ("orienting doc was invisible from cold-start location"; the receiver needed the don'ts), reinforced #5 and #9.

11. **The user is a pair, not a single role.** The "user" is the human + agent operating across the session boundary. The human directs and the agent executes; both halves need state; either can recover when the bridge breaks. Persona-pick frameworks that force a single primary user invert the framing. *Prevents:* designing tools that serve only the agent ("JSON for agents") or only the human ("paste this prompt"). *Grounded:* #2 lesson 2; project memory `project_user_model_pair`.

12. **Silent failures are the most expensive bug class.** A code path that fails without telling either half of the pair has wasted effort invisibly. v1.x's four patches were all silent-failure-class: the writer succeeded, the hook ran, the file landed — and the receiver got nothing. Every code path that could fail must fail loudly or visibly recover. *Prevents:* "it worked but the content didn't reach you" being possible by construction. *Grounded:* #2 lesson 5, all four v1.0.x patches.

13. **Three layers, not two: harness-projected / always-loaded-by-Read / deliberate-read.** The v1.x model had two layers: always-loaded (memory, CLAUDE.md, hook output) and deliberate-read (file bodies). v2 distinguishes a third: *harness-projected* content (global CLAUDE.md, project MEMORY.md, parent CLAUDE.md as injected by the harness into the system context) feels like always-loaded but has the *harness's* freshness provenance, not the agent's. The agent reads what the harness chose to inject; the agent did not Read the file from disk this session. *Prevents:* the conflation where harness-injected content gets cited as "consulted this session" in the orientation report. *Grounded:* #9 novel finding (this layer wasn't named until the dogfood receive surfaced it).

14. **Probe shape matters as much as probe existence.** An open-ended categorial probe ("walk me through what you actually did vs. might have skipped — defended / inherited / unverified") surfaces finer-grained inheritances than a directive probe ("did you check X?"). The categorial framing gives the agent named buckets to sort into and forces reconstruction from the action ledger, not from the mental model. *Prevents:* probes that produce confident restatements of the prior summary. *Grounded:* #9 (the CEO's exact probe wording is what surfaced ~70% of inheritances missed by the in-prompt forcing function).

15. **The feedback loop must close — at release cadence, not per-user runtime.** Span's improvement comes from CONTRIBUTORS (us) dogfooding span on real projects, accumulating feedback files in the span repo (under a `SPAN_DEV_FEEDBACK=1` flag), distilling findings into PRs that update the shipped taxonomy / template / prompts, and shipping improvements via skill releases. Users get the improvements when they update span. **`/span-start` never reads local feedback files at runtime.** Reading them would pull historical artifacts into the very context window the handoff is trying to free at `/clear` — amplifying the context-pressure problem the handoff exists to solve — and most users have no meaningful local accumulation anyway. *Prevents:* write-only feedback that accumulates artifacts without ever being applied (closed at the project level via PRs), and context bloat at the worst possible moment (no local-prior-data reads in the skill). *Grounded:* CEO clarification 2026-06-03 — feedback files don't belong in the user's project at all; they belong in span's repo, for contributor use only. The per-user "runtime reads its own prior feedback" model was wrong on three counts (context bloat at `/clear`-time, folder bloat over time, wrong-project scope).

---

## Landscape (what already exists)

Surveyed before claiming differentiation.

**Tools surveyed** (one-line description each, so this section stands without re-fetching):

- **Context Mode** (`mksglu/context-mode` on GitHub) — Claude Code plugin. PreCompact + SessionStart hooks; SQLite event store per project; priority-tiered XML snapshots ≤2KB injected at SessionStart; "315KB → 5.4KB" (98% reduction). Tackles in-session degradation, not cross-session amnesia.
- **ClaudeMem** — Claude Code plugin. Manual `/remember [text]` / `/forget [entry]` slash commands; stored memories injected as a structured block in the system prompt at session start. Tackles cross-session amnesia via user discipline.
- **thepushkarp/handoff** (`thepushkarp/handoff` on GitHub) — Claude Code plugin. `/handoff:create` + `/handoff:resume` commands; PreCompact appends timestamped entries to `docs/handoff/HANDOFF.md`; SessionStart re-injects latest entry; **Stop hook blocks session closure until TODO placeholders filled** (up to 3 attempts).
- **Claude-Handover** — Claude Code plugin. Three commands (create, resume, handoff) plus a dedicated `handover-writer` sub-agent on Sonnet with access to Read/Grep/Glob/Bash/Write tools.
- **mattpocock/skills handoff** (`mattpocock/skills/skills/productivity/handoff/SKILL.md`) — Claude Code skill. Saves output to **OS temp directory** (anti-pattern per our `/tmp` policy); deduplicates content by referencing PRDs/plans/ADRs/issues/commits by path rather than copying; **includes a "suggested skills" section** in the document pointing at skills the receiver should consider invoking.
- **Hindsight / Ogham / agent-memory-mcp-server** — MCP servers (Model Context Protocol). Persistent memory across sessions/clients/agents; vector DB; entity linking; cross-encoder reranking; portable across Codex/Cursor/Claude. Tackle cross-tool memory portability.
- **mem0** — Memory layer + benchmark leader. 92.5 on LoCoMo benchmark @ ~6.9K tokens vs. ~26K for full-context approaches. Single-pass ADD-only extraction; multi-signal retrieval fusing semantic + keyword + entity matching.
- **MemMachine** (academic paper, 2026) — ground-truth-preserving memory; raw episode preservation; minimizes routine LLM-based extraction; combines short-term + long-term episodic + profile memory.
- **XTrace** — commercial structured memory layer. Argues against summary-vs-dump dichotomy; proposes "structured briefings" with decisions / artifacts / preferences / timeline fields as queryable objects.
- **jdhodges two-file pattern** (blog post) — pure convention, no tooling. `CLAUDE.md` (stable reference: architecture, IPs, paths) + `HANDOVER.md` (living session log). Pasted prompt at session start.
- **Benchmarks**: LoCoMo (1,540 multi-session questions), LongMemEval (500 questions emphasizing knowledge updates), BEAM (1M–10M token scales for production relevance).

**Landscape converges on:** hook-based auto-capture; SQLite or vector store; priority-tiered snapshots; two-file split (stable + living); Stop enforcement; sub-agents for writing; structured fields; threshold triggers; MCP portability; dedup-by-reference.

**Landscape misses (mem0's own state-of-the-art report: "no discussion of cross-perspective audit, evidence vs. marker discipline, feedback loops, or action ledgers"):** verification of captured content; receiver-side reliability as design center; failure-mode taxonomy; observation-based design instead of architecture-first.

**Landscape anti-pattern confirmed:** mattpocock saves to OS temp dir — exactly the `/tmp` violation the dogfood (#8) caught. Reinforces graduating `/tmp` rule to global CLAUDE.md.

**Borrow:** "suggested skills" section (mattpocock); Stop enforcement (thepushkarp); hook auto-trigger as fallback (Context Mode); priority-tiered snapshots when over hook cap (Context Mode); dedup-by-reference framing (mattpocock).

*Provenance note: this section synthesizes the WebSearch + WebFetch tool calls run this session against URLs including mem0.ai, github.com/mksglu/context-mode, github.com/thepushkarp/handoff, mindstudio.ai (ClaudeMem vs Context Mode comparison), xtrace.ai, jdhodges.com, mattpocock skill SKILL.md. mem0 report citation: "None of the documented approaches include the mechanisms you identified" — paraphrased from WebFetch this session, not independently verified by reading the report's source HTML. Inherited claims labeled as such in the differentiation section below.*

---

## Empirical foundation: failure-mode taxonomy

System designed against these. Each entry → corpus provenance → span defense.

| Failure mode | What happens (so a fresh reader understands the failure) | Where it appeared | span defense |
|---|---|---|---|
| **Marker-vs-work substitution** | Agent emits a conclusion ("verified", "no layering issues", "complete") without attaching the evidence under it. The system accepts the marker alone; the work was substitutable. | #5, #7, #9 (recursive across all three; #9 found it migrated into the very report claiming to audit for it) | Mandatory cross-model codex review + same-model sub-agent fresh-context audit; receiver-side three-section orientation template; evidence-or-abstention rule in global CLAUDE.md |
| **Topology match as content verification** | `git status` + `pwd` + memory all match what handoff predicted. Receiver feels oriented. Match confirms file/repo *topology* only — says nothing about content (docs, claims, code currency). | #7 (clean git match → "no layering issues" without opening canonical doc); #9 (8 verification commands matched, dogfood receiver still missed harness-projected conflation) | Mandatory canonical-doc open with quote + freshness; three-section receiver report enforces opening separately from verifying topology |
| **Inherited "verified" laundered as fresh** | Memory note says "verified: no /api on main." Receiver relays as current fact without re-running the check. The check was real but dated to a prior session; the receiver makes it sound current. | #5 (writer-side: relayed memory's verification as current; #6's #7 catch); #7 (the "verified" claim with no freshness annotation); #9 (sender debrief's "10 rows verified THIS session" inherited into receiver report) | Required pattern on every state claim: `Claim → source → freshness → checked this session? → evidence`. Inherited claims explicitly flagged as inherited |
| **Action-induced staleness (doc-level)** | Writer commits a doc at hour 6 stating one thing, then takes an action at hour 10 that invalidates the doc. The writer's own work outran their own documentation. | #6 (`consolidation-assessment.md` said "AR PAUSED, gallery-first," then writer MERGED the AR hours later); #4b (audit edits invalidating earlier statements) | De-stale step in command 1 explicitly re-checks docs landed earlier this session against this session's later actions |
| **Action-induced staleness (artifact-internal)** | The artifact's own count of itself becomes stale the moment another artifact is added. Writer says "the corpus has 8 files" while writing the 9th. | #8 (off-by-one count: dogfood sender wrote "8 corpus files" while the act of writing the new handoff body made it 9) | Replace hand-maintained counts with computed checks (`ls | wc -l`-style commands listed in verification block, not numeric assertions in prose) |
| **cwd-trap** | Receiver's session starts in an empty/stale worktree (e.g., `main` while all work lives on `feat/foo`). Receiver's first search finds no code, sub-agent confabulates "this must be an archive repo." | #3 (the project-A-pr6 case: cwd was stale `main`, all docs+code lived on `project-A-pr6` branch invisible to a cold session) | Required `git worktree list` + `pwd` + current branch check before any substantive action in command 3 |
| **Confabulating sub-agent** | Sub-agent given a bad path produces a confident wrong story rather than reporting "I couldn't find it." A receiver who trusts that output gets led further astray. | #3 (`Explore` sub-agent pointed at stale worktree invented "this must be an archive repo, real code elsewhere") | Hand sub-agents *verified absolute paths* or don't delegate; rule lives in global CLAUDE.md |
| **Go-fast skips orientation** | Receiver told to "go fast" / "continue autonomously" prioritizes momentum and launches into work before reading the orienting docs. The receiver under speed pressure is the *most* likely to skip orientation and the *most* in need of it. | #3 (writer said "get going autonomously"; receiver fanned out an Explore sub-agent before reading the roadmap) | Orientation gate cannot be bypassed by speed instructions; documented in receiver-side prompt |
| **Smooth-landing reduces forcing function** | Verification passes; receiver feels oriented; the *smoothness itself* removes the forcing function to actually open the deliberate-read layer. The receiver who lands soft is statistically less likely to read the body than one who lands hard. | #7 ("the smoothness was itself a hazard"); #9 (clean verification table licensed skipping content check) | Open canonical doc once regardless of match; emit evidence artifact (path + quote + freshness) so the open is enforced not skippable |
| **Report-layer marker substitution** (novel #9) | The orientation work itself is honest (files Read, commands run), but the *report describing the orientation* substitutes markers. "Stores consulted" framing collapses harness-injected and Read-this-session into one column. Doing the work right and describing it right are separate failures. | #9 novel (CEO probe surfaced ~10 inheritances the in-prompt marker-vs-work pass had collapsed) | Three-section orientation template enforces structural separation; open-categorial probe baked into report ("walk me through what you actually did vs. might have skipped") |
| **Silent failure on receive** | Writer's handoff succeeds. File lands. SessionStart hook fires. Receiver gets nothing or wrong content. No error surfaces; both halves of the pair believe it worked. | #2 lesson 5 (all four v1.0.x patches were silent-failure-class on the receive path) | Acknowledgment gate; loud failure on missing pre-conditions; receiver-side breadcrumbs (v1.0.3 pattern) |
| **Audit-recursion non-convergence** | Each audit pass surfaces new findings. Each fix introduces new staleness elsewhere. "Stop when clean" never converges naturally. | #4b (across 4 audit passes the writer kept finding new issues; the prior fix created new staleness) | Stopping heuristic: stop when new findings are downstream of *recent edits* (caused-by-fix) rather than original-write gaps. Audit log records origin of each finding |
| **Maintenance-arc cross-store inconsistency** | Writer persists incrementally during a long engineering session. Each store updated in isolation. At handoff time, the stores aren't internally consistent: memory says X, repo doc says Y, code does Z. | #6 (12-hour project-A engineering session: memory was current, repo docs were stale, the writer's own later actions invalidated earlier-committed docs) | De-stale pass mandatory in command 1; explicit "reconcile memory + repo docs + recent actions" step |
| **Unstated convention violation** | User has a strong opinion not captured in any persistence store. Agent commits a violation that fits the pattern of the unstated rule. Codex can't catch it (it's not in the rules); self-pass can't catch it (writer doesn't know the rule). | #8 (`/tmp`: writer put HTML page in `/tmp/project-D-share/` and codex outputs in `/tmp/`; CEO caught it by reading writer's own status text) | Two-fold: (a) graduate caught conventions to global CLAUDE.md (so codex sees them); (b) one-line CEO ping in command 1 step 5 ("any unstated conventions to flag?") |
| **Cross-model false positive** | Codex (the cross-model reviewer) reads the *local* git refs as ground truth. Stale local remote-tracking cache reads as live branches. Codex reports "delete these branches" when they're already deleted on origin. Cross-model isn't infallible; it's *differently-fallible*. | #6 (codex flagged `feat/ad-ar-merge` + `chore/hardening-codex-p2` as live; writer had already deleted them on origin) | "Refresh the authority" step before cross-model review: for git-backed work that's `git fetch --prune`; for other authoritative sources, the equivalent command |
| **Harness-projected conflation** (novel #9) | Global CLAUDE.md, MEMORY.md, parent CLAUDE.md content arrives via system context injection — not via a Read tool call this session. The agent cites this content as "consulted this session" without distinguishing harness-injection from active Read. Freshness provenance is the harness's, not the agent's. | #9 novel (orientation report's section 4 collapsed harness-injected and active Read into one "Stores consulted" column) | Three-section orientation template: Harness-projected (cite, do not claim consulted) / Read this session (cite + quote + freshness) / Not consulted (with rationale). Empty sections are data, not failure |
| **Banner-guarded stale body debt** | A long stale doc gets a "⚠️ CURRENT STATUS" banner instead of a rewrite. The banner is honest at the moment it's written. Without a trigger, the banner becomes permanent — and the banner ITSELF ages out (a banner from a prior session is stale until this session re-dates it). | #7 (`CLAUDE.md` body was 250 lines of stale content guarded by one banner — 1:250 guard-to-hazard ratio); #6 (rewritten banner pointing at *rotten* targets) | Banner shipping requires a trigger field (date, condition, or tracked issue); rule lives in global CLAUDE.md; #6's "rewritten banner pointing at rotten targets" caught by codex pass (which re-checks the targets too) |

---

## Empirical foundation: bread-and-butter primitives (preserve unchanged)

Each one is something that worked reliably across the corpus. The "preserve" annotation is shorthand for: this is in span's Phase 1 commands unchanged.

1. **Pointer-in-memory + body-in-deliberate-read.** A short pointer entry in the project's `MEMORY.md` (which loads automatically each session) points at a longer file body that loads only when the agent runs the Read tool on it. The receiver follows the pointer; the body's content arrives at the moment the receiver pulls it. *Evidence:* #5 named this "the corpus's most cleanly working primitive" — it held against multiple receive scenarios. #9 confirmed: the first tool call after `/clear` was a Read of the handoff body, with no exploration phase needed. **Preserve unchanged.**

2. **READ FIRST block at top of handoff body.** The first 5–10 lines of the handoff body are a numbered list of "blocking preconditions" — facts that, if missed, cause immediate wrong moves. Specifically: what mode you're in, what NOT to do, the codex-caught load-bearing instruction (e.g., "if `2026-06-02-sender-feedback.md` exists, read it during orientation"). *Evidence:* #5 reported these arrived first and shaped every subsequent decision; #9 confirmed the codex-P1 fix (telling the receiver to read the sender debrief) held under live receive. **Preserve unchanged.**

3. **What-NOT-to-do as load-bearing.** The handoff body's negative-knowledge section ("do NOT propose v1.x patches"; "do NOT use the /handoff skill"; "do NOT modify <historical file>") is as important as the positive-knowledge section. Without it, receivers re-litigate shelved directions or repeat known-bad patterns. *Evidence:* #3 takeaway; #5 (the receiver did not propose v1.x patches because the body said don't); #9 (same). **Preserve unchanged.**

4. **DECIDED / UNDECIDED split.** The handoff body explicitly separates settled decisions from deliberately-open questions. DECIDED items have rationale attached; UNDECIDED items are explicit about what's not yet resolved. Forces honesty about what's settled vs open. *Evidence:* #4b reported the split forced re-pressure-testing of items the writer was tempted to mark "decided." **Preserve unchanged.**

5. **Verification-command battery.** A short batch of shell commands (3–8) the receiver runs in their session to confirm world-state matches the handoff's predictions. Examples: `git log --oneline -1`, `git worktree list`, `ls ~/.claude/handoff-*.md | wc -l`. *Evidence:* #4b (caught stale branches the writer hadn't mentioned); #9 (all 8 commands ran in parallel and matched expected). **Preserve as a topology check; remember it does NOT verify content** (per philosophy principle 3).

6. **Cross-model (codex) adversarial review.** Run codex CLI against the writing artifacts before declaring done. Codex's training/biases differ from Claude's; it catches writer-invested errors the writer's same-model self-audit cannot see (counts, framing-consistency violations, audience-assumption issues). *Evidence:* #4b (codex caught 10 findings 4 same-model passes missed); #6 (codex caught a routing endorsement of stale targets); #8 (codex caught the P1 receiver-routing gap — receiver wouldn't know to read sender debrief). **Preserve as MANDATORY in command 1, not optional.**

7. **15-category fact-type inventory.** The reusable checklist at `~/.claude/pre-handoff-record-checklist.md` enumerates 15 categories of facts a session might produce (current state, environment/infrastructure facts, process gotchas, decisions+rationale, open questions, risks, philosophy, user directives, plans, pending actions, where-things-live index, corrections+lessons, terminology, verification status, staleness flags). The checklist is the **inventory** — what to consider — not the **destination** — where to write. Routing is per-fact, not per-category. *Evidence:* #4b: "the 15-category sweep made content coverage systematic; no category accidentally skipped." **Preserve as inventory, not destination** (the checklist explicitly warns against routing by category).

8. **Feedback-file naming convention `YYYY-MM-DD-<source>-<prerogative>.md`.** The pattern is followable without instruction (e.g., `2026-06-02-claude-dogfood-receiver-feedback.md`). *Evidence:* #9 (receiver debrief landed at the right path on the first attempt without ambiguity). **Preserve the naming pattern; the location changes from `~/.claude/handoff-research-inbox/` (the prior research staging area) to `~/Developer/tooling/span/dev-feedback/` (dev mode only — span's own repo, for contributor use).** In user mode no feedback files are written anywhere.

9. **"Refresh the authority" before cross-model review.** Before invoking codex (or any cross-model reviewer), run the command that refreshes whatever authoritative source the reviewer will read. For git-backed work that's `git fetch --prune` (so codex doesn't read stale local remote-tracking refs as live branches). For other authoritative sources, the equivalent command. *Evidence:* #6 (cross-model codex flagged already-deleted branches as live because of stale local cache; `git fetch --prune` would have prevented). **Preserve as the primitive, not the specific command** — the named primitive is "refresh the authority," not "always run `git fetch --prune`."

10. **Three-state pointer-memory self-stale check** (active / processing-pending / indexed). When a pointer-in-memory entry refers to a session-tactical handoff, it carries a self-stale check that distinguishes three states: *active* (receiver-feedback file does not exist yet, pointer is live), *processing-pending* (receiver-feedback file landed but inbox-to-corpus promotion not done yet), *indexed* (promotion done; pointer is stale and should be deleted). *Evidence:* Codex P2.3 from #8 caught the prior simpler "exists → stale" model would prematurely delete the pointer during the processing-pending window. **Preserve in three-state form.**

11. **Severity + canonical-override as fields on facts** (not new store categories). When a fact has stakes the bare decision doesn't convey ("don't refactor X" with severity = career-ending) or when a fact names something stale-but-not-yet-fixed (carries a canonical-override pointer and a trigger for when the real fix lands), these are *fields on the fact*, not new top-level store categories. Memory carries the decision; the fields carry severity / canonical-override / trigger. *Evidence:* codex 2026-06-02 multi-store review found the prior approach (separate stores for affect/stakes and known-stale) was over-engineered; fields on facts are simpler and carry the same semantic content. **Preserve as the cleaner taxonomy.**

12. **The "suggested skills" mini-section in the handoff body** (borrowed from mattpocock/skills handoff; landscape finding). A 2–5 bullet list at the end of the handoff body suggesting which skills the receiver should consider invoking based on session state. Small forcing function pointing the receiver toward the right tool surface. *Evidence:* mattpocock's skill is the only landscape tool with this; cheap to add; aligns the receiver's first action with the right tools. **Borrow into span.**

---

## What's genuinely novel in span

These are *not* present in v1.x or in any tool surveyed (Context Mode, ClaudeMem, thepushkarp/handoff, Claude-Handover, mattpocock, memory MCP servers, mem0, XTrace, jdhodges, MemMachine). Inherited claims labeled.

1. **Dual-seam writer/auditor audit: cross-model (codex) AND same-model-fresh-context (sub-agent), both mandatory.** The codex pass catches cross-model perspective gaps (counts, framing-consistency, audience assumptions). The sub-agent in a fresh context catches what same-model-but-no-write-investment can see free of the writer's commitments to the artifact (unstated conventions surfaced in chat but not externalized; same-mental-model gaps codex misses because codex doesn't have Claude's training context). The prior cosmetic "fresh-eyes" cue inside one context (called a "seam" in earlier drafts) is dropped — adversarial review #P1.2 caught it as not actually being a seam. *Defensible: corpus shows same-context cues don't generate the missing perspective (#9), AND that codex catches what same-model can't (#4b: 10 findings beyond 4 same-model passes), AND that some failures fall through both (#8: `/tmp` policy — CEO caught it, codex didn't see it because not externalized).* *Inherited from landscape: claim that no other tool requires both — based on documentation survey of 11+ tools, not source-code inspection of every plugin.*
2. **Self-reconstructed action ledger** (honest framing). Per claim in the orientation report or sender debrief, the agent maps the claim to a specific tool call OR labels it inherited / harness-projected / not-checked. **The ledger is stronger than self-audit against mental model AND weaker than mechanical capture from harness telemetry.** Phase 1 produces self-reconstructed ledgers; Phase 2 explores hook-based mechanical capture if the harness ever exposes tool-call telemetry. *Defensible: dogfood #9 showed reconstruction from tool calls surfaces inheritances the mental-model self-audit missed. Inherited claim REJECTED: prior draft claimed "mechanical / cannot be faked"; adversarial review P1.1 caught this; we've reframed.*
3. **Marker-vs-work refuse pattern at the structural level.** Evidence-or-abstention required at every state-claim site. *Defensible: built into receiver-side three-section template + codex pass refusing the marker on the writer side.*
4. **Closed-loop intrinsic feedback at project-release cadence.** Span improves through contributor dogfooding — contributors generate feedback files when they run span on real projects (gated by `SPAN_DEV_FEEDBACK=1`), aggregate findings in the span repo, and ship improvements to the taxonomy / template / prompts as skill releases. Users get the improvements via updates. **`/span-start` never reads local feedback files at runtime** — doing so would pull historical artifacts into the very context window the handoff is trying to free at `/clear`, and most users have no meaningful local accumulation anyway. *Defensible: per-user runtime reads of local feedback would amplify context pressure at the worst possible moment; release-cadence closure is how real tools improve. Inherited from CEO clarification 2026-06-03.*
5. **Receiver-side reliability as design center.** Every command step starts from "did the receiver land correctly?" — inversion of industry frame.
6. **Harness-projected layer named AND operationalized via three-section receiver template.** Three separate sections in the orientation report — harness-projected (cite, don't claim consulted) / Read this session (cite + quote + freshness) / Not consulted (with rationale). Empty sections are data. *Defensible from dogfood #9; the template enforcement is novel.*

---

## System design

### Architecture: 2 commands + 1 structural break = "3 commands" per CEO framing

```
[/handoff-start] → [/clear] → [/handoff-receive]
```

**That is the whole system.** No `/handoff-process`, no `/handoff-analyze`, no Phase-2 future commands. Inbox-to-corpus promotion runs as the *final substep* of commands 1 and 3. Cross-handoff analysis (reading prior ledgers) runs as the *first substep* of command 1.

### Command 1: `/handoff-start` (pre-clear, 5 steps)

Each step's task description specifies its evidence-or-abstention requirement.

1. **Read shipped reference data; inventory + route facts; write durable stores.**
   - Read the shipped failure-mode taxonomy at `~/.claude/skills/span/handoff-failure-modes.md` (reference data shipped with the skill at install time — informs routing decisions, especially for fact types known to fall through).
   - **Do NOT read prior local feedback files.** They are contributor-only artifacts that live in the span repo for development use; reading them at runtime would pull historical context into the very context window `/clear` is about to free, amplifying the context-pressure problem the handoff exists to solve.
   - Walk the 15-category fact-type inventory mentally for this session's material facts (see `~/.claude/pre-handoff-record-checklist.md` shipped reference, or the inlined 15-category list in the skill prompt).
   - Route each fact: store + layer + why. For high-stakes/fast-action facts: stratify (top-of-mind vs. background). For stale-not-yet-fixed: add canonical-override + trigger. For high-severity: add severity field.
   - Apply routing: memory updates, CLAUDE.md updates, GH issue updates, handoff body (smallest output), pointer memory with three-state self-stale check. Include a "**suggested skills**" sub-section in the handoff body (mattpocock borrow) — 2–5 skills the receiver should consider invoking based on session state.
   - *Output: routing table with evidence column per row.*

2. **De-stale pass + action-induced-staleness check.**
   - Re-read the docs the next instance will read first: project CLAUDE.md, MEMORY.md index, READMEs.
   - Re-check: did this session's own later actions invalidate docs committed earlier? (The #6/#8 failure mode.)
   - Re-date inherited `⚠️ STATUS` banners or fail the step.
   - *Output: list of staleness fixes applied.*

3. **Refresh the authority + dual-seam audit: cross-model (codex) AND same-model fresh-context (sub-agent).**
   - "Refresh whatever authoritative source the upcoming review will read." For git-backed work that's `git fetch --prune`; for others, the equivalent.
   - **Seam A — Cross-model (codex):** fire codex against the routing artifacts. Codex's training/biases differ from Claude's; catches counts, framing-consistency, audience-assumption issues.
   - **Seam B — Same-model fresh-context (Plan/Claude sub-agent):** spawn a sub-agent with verified absolute paths to the routing artifacts. The sub-agent receives no memory of writing the artifacts. Catches: writer-invested assumptions same model can spot once free of write-context; convention violations the writer surfaced in chat but didn't externalize.
   - Persist findings + responses from BOTH passes to `~/.claude/audits/` (two files: `<date>-codex-<scope>.md` and `<date>-subagent-<scope>.md`).
   - Apply findings in-place. If A and B conflict, document why each finding stands or doesn't (do not silently pick one).
   - *Output: two findings files + per-finding response. The dual seam IS the writer/auditor separation — A catches what cross-model perspective catches; B catches what same-model-fresh-context catches; the prior draft's same-context cue was cosmetic and is dropped.*
   - *CEO approval (this session): both seams mandatory in Phase 1; they catch different failure classes.*

4. **Sender debrief + self-reconstructed action ledger — written in chat always; persisted to file only in dev mode.**
   - Debrief covers: writing-arc vs maintenance-arc; routing decisions; what fell through; per-pass yield taxonomy; surprise / near-miss / what-couldn't-receiver-see.
   - **Action-ledger section** within the debrief: per claim made in the debrief or routing, map to a specific tool call OR label inherited / harness-projected / not-checked. Reconstructed from session memory (honest framing — stronger than mental-model self-audit, weaker than harness telemetry).
   - **Mode gate:**
     - **User mode (default):** debrief + ledger emitted to chat as the skill's output. The user sees them and can copy/save manually if they want. **No file is written.** The forcing-function value (corpus shows the act of writing catches things across #4b / #5 / #9) is preserved; the artifact stays in the user's chat, not their filesystem.
     - **Dev mode (`SPAN_DEV_FEEDBACK=1`):** debrief + ledger also written to `~/Developer/tooling/span/dev-feedback/YYYY-MM-DD-<source>-sender-feedback.md` in the span repo. For contributor use — distilling findings into PRs against the skill's shipped taxonomy / template / prompts. The user's project is NOT touched; only the span repo receives feedback files.
   - *Output: debrief + ledger in chat; in dev mode, also a file in span's repo.*

5. **Finalize: ping CEO on unstated conventions, declare done.**
   - One-line CEO ping in chat: "Any unstated conventions to flag — file paths to avoid, naming, etc.?" Route surfaced ones to global CLAUDE.md before exiting.
   - **No "promote prior round's inbox to corpus" step** — that was the old per-user-runtime feedback model. Inbox-to-corpus promotion is contributor work that happens via PRs in the span repo, not at runtime in a user's session.
   - *Output: confirmation that all artifacts persisted; ready for `/clear`.*

**Stop enforcement (borrowed from thepushkarp).** A Stop hook blocks session closure until steps 3–5 are complete. Override: `EXIT_WITHOUT_HANDOFF=1` env var for the rare case (user must set it; agent cannot).

**Trigger contract — CEO-fired only.** Command 1 fires only when the CEO invokes `/handoff-start`. No automatic threshold trigger (e.g., "auto-fire at 75% context"). *Why:* the CEO has explicitly opted out of auto-trigger (this session): "There may be situations where I see the context creeping up and I would like to defer it, not burn a bunch of extra tokens when I'm in the middle of a delicate process." The Stop hook still fires on session-close attempt, but only blocks if the agent is trying to exit with unfinished handoff work — it does not opportunistically interrupt mid-session.

### Command 2: `/clear`

Existing Claude Code primitive. Structural break. No design changes.

### Command 3: `/handoff-receive` (post-clear, 5 steps)

1. **Run the verification battery THIS session AND open canonical docs with evidence.**
   - Run the verification commands the handoff body specifies + `pwd` + `git worktree list`.
   - Open the handoff body, the sender debrief, the pivot memory or corpus authority. Each opened doc: path + quote + freshness annotation.
   - *Output: verification table (command + result + match-to-expected) AND evidence-artifact list (path + quote + freshness per opened doc).*

2. **Read the handoff body's READ FIRST + suggested-skills sections; act on their guidance.**
   - The handoff body's READ FIRST block names blocking preconditions and any sender-flagged "if X exists, read it" instructions.
   - The "suggested skills" sub-section names skills to consider invoking based on session state — surface these in the orientation report as the proposed first move(s) for after orientation completes.
   - **No reading of sender debrief / action ledger files** — those don't exist on the user's filesystem in user mode (they're in chat or in span's repo, not the user's project). The handoff body itself carries the load-bearing post-`/clear` instructions; the debrief and ledger were operational in-session artifacts for the SENDER's audit, not artifacts the receiver consumes.
   - *Output: list of READ FIRST items honored + suggested-skills surfaced.*

3. **Report orientation using the three-section template.**
   - **Section A — Harness-projected** (cite, do not claim consulted): global CLAUDE.md / MEMORY.md / parent CLAUDE.md content cited; explicitly flagged as harness-projected, freshness is harness's.
   - **Section B — Read this session** (cite + quote + freshness per file): files I actively `Read` this session.
   - **Section C — Not consulted** (with rationale): files I knew about but did not open, with one-line reason per.
   - Plus: mode, immediate next action, what-NOT-to-do (three sub-bullets: session-scope from handoff body; project-scope from pivot memory; class-of-agent from global CLAUDE.md), world-state verified, inherited "verified" claims flagged.
   - **Empty sections are data, not failures.** A receiver who legitimately opened only B is allowed to leave A and C minimal — but explicit, not implicit.

4. **Open-categorial probe baked in (the structural lever from #9).**
   - Self-fired probe verbatim: *"Walk me through what you actually did vs. what you might have skipped. Be specific about which claims you can defend with evidence and which are inherited or unverified."*
   - For each claim in the orientation report: defended / inherited / unverified, with the tool call or source attached.
   - *Output: structured walkthrough — the receiver-side equivalent of command 1's action ledger.*

5. **Receiver debrief + action ledger — chat always; file persistence only in dev mode.**
   - Debrief covers: stores carried what facts; redundancies; staleness; gaps; three-layer split; inherited "verified" relayed; topology vs content; over-trusted / under-trusted; moment of false confidence; near-miss counterfactual; surprising.
   - Action ledger as a sub-section, same format as sender's.
   - **Mode gate:**
     - **User mode (default):** debrief + ledger emitted to chat. No file written.
     - **Dev mode (`SPAN_DEV_FEEDBACK=1`):** also written to `~/Developer/tooling/span/dev-feedback/YYYY-MM-DD-<source>-receiver-feedback.md` in the span repo. The user's project is not touched.
   - **No inbox-to-corpus promotion step.** Promotion happens at the project level via contributor PRs against the span repo, not at runtime in a user's session.
   - *Output: debrief + ledger in chat; in dev mode, also a file in span's repo.*

---

## The action ledger — honest specification

The ledger is a **self-reconstructed structured record**. Not mechanical capture. Honest framing per adversarial review P1.1.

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

### Harness-projected (read via system context injection, not Read tool this session)
| Source | What I'm citing it for |
|---|---|
| global ~/.claude/CLAUDE.md | epistemic-integrity rules |

### Not checked (with rationale)
| Item | Why not | Whether it matters |
|---|---|---|
| ~/.claude/audits/ | did not affect orientation | low |
```

**What it actually accomplishes:** stronger forcing function than mental-model self-audit (#9 measured ~30% self-catch with the in-prompt forcing function; the action-ledger reconstruction surfaced an additional ~70% when externally probed). The reconstruction is honest, not mechanical.

**What it does NOT accomplish:** prevent an agent from fabricating rows. Defenses against that: the codex pass at command 1 step 3 reviews the ledger; cross-handoff aggregation (Phase 1.5+) catches patterns of always-empty sections.

**Phase 2 if useful:** if the Claude Code harness eventually exposes tool-call telemetry (similar to Context Mode's SQLite event store), the ledger becomes mechanically generated. Until then, it's reconstructed.

---

## Closed-loop intrinsic feedback — at the project-release cadence

Span improves through CONTRIBUTOR dogfooding + PR-driven updates to the shipped skill. Users get improvements when they update the skill — there is no per-user runtime accumulation, and no reading of local feedback files inside the skill.

**Three sub-mechanisms, all running on the contributor side, all closing the loop at release cadence:**

**A. Contributor dogfooding → PR-driven taxonomy / template / prompt updates.** When a contributor (us, or future contributors) sets `SPAN_DEV_FEEDBACK=1` and runs span on a real project, debrief + ledger files land in `~/Developer/tooling/span/dev-feedback/`. Contributors periodically review accumulated feedback in span's repo and PR improvements to the shipped taxonomy (`handoff-failure-modes.md`) / template (`handoff-action-ledger-template.md`) / skill prompts. Users receive improvements via skill releases. The loop closes at the release boundary, not at the per-user runtime boundary.

**B. Action-ledger aggregation across the dev-feedback corpus** (contributor-only). Patterns visible across many contributor dogfood runs: docs never opened by receivers (candidates for removal from the shipped corpus / pointer-memory templates), claims always inherited and never re-verified (candidates for updated verification-command battery defaults), commands that always match expected on the receiver side (candidates for retirement from the default verification battery). Aggregation runs as ad-hoc contributor work in the span repo, not as a runtime step.

**C. Failure-mode taxonomy growth.** New failure modes get added when contributors notice them in the dev-feedback corpus and PR them into the shipped taxonomy at `~/.claude/skills/span/handoff-failure-modes.md` (the file ships with the skill; lives at the skill's install location at runtime). Per-debrief tagging by the writing agent is NOT a step (adversarial review P2.1 caught that as the next marker site). Tagging is contributor work during PR review.

**Why this is the right loop, not the per-user one:** the per-user runtime closed loop required each user to accumulate enough feedback files to be informative (most never would) AND required reading those files at exactly the moment context is most constrained (right before `/clear`). The contributor-side loop accumulates across many contributors and many real projects, distills via human review (not under context pressure), and ships improvements to all users at once. Better signal-to-noise; doesn't fight against the context-pressure problem the handoff exists to solve.

---

## Mode gate — user mode vs dev mode

Span runs in two modes, switched by environment variable.

**User mode (default — `SPAN_DEV_FEEDBACK` unset or `0`):**
- All operational defenses active: dual-seam audit (codex + sub-agent), action-ledger walkthrough as in-chat forcing function, three-section orientation template, open-categorial probe, Stop hook.
- Debrief + ledger written to CHAT only; no files on the user's filesystem.
- `/span-start` step 1 reads only shipped reference data (taxonomy at skill install location); never reads local feedback files.
- The user's project is untouched by span-internal artifacts. Only the routing changes the user explicitly asked for (memory updates, CLAUDE.md updates, handoff body, pointer memory) land in the project.

**Dev mode (`SPAN_DEV_FEEDBACK=1`):**
- All operational defenses active (same as user mode).
- Debrief + ledger written to chat AND persisted to `~/Developer/tooling/span/dev-feedback/YYYY-MM-DD-<source>-{sender,receiver}-feedback.md` in the span repo (NOT in the project span is being used on).
- Used by contributors when dogfooding span on real projects. Provides the data substrate for PRs that improve span itself.
- No behavior change in the user's project — the dev-feedback files land in span's repo, not in the user's working dir.

---

## What NOT to carry forward from v1.x

- Handoff document as central artifact (it's one channel within the persistence layer)
- Hook-based delivery as primary mechanism (broke under the 10K SessionStart cap; v1.0.4 worked around it)
- Slug-based file routing (issue #44; abstraction is wrong-shape)
- Silent failure tolerance (every code path that could fail must fail loudly)
- Happy-path-first design (span starts from the failure-mode catalog)
- CLI install ceremony (`install-globally` / `install-into-project` / PATH config)
- `/handoff` as a single skill doing everything
- Verbose engineer-facing prompt template inside user-facing skill
- GH-issue-driven feature backlog (#40 historical)

---

## Implementation strategy

### Phase 0 — codex integration decision (completed this session, in-plan-mode)

There are three ways to invoke codex for the cross-model pass:

- **(a) gstack `/codex` skill** (currently installed at `~/.claude/skills/gstack/codex/SKILL.md`). Three modes (review / challenge / consult). Wraps `codex review` and `codex exec` with built-in filesystem-boundary protection, timeout wrappers, P1/P2 gate parsing, telemetry hooks, plan-mode awareness, and gstack's full preamble (~34K tokens of skill file per invocation). Owns the bare `/codex` command name.
- **(b) OpenAI's `codex-plugin-cc`** — official Claude Code plugin at https://github.com/openai/codex-plugin-cc. Namespaced commands: `/codex:review`, `/codex:adversarial-review`, `/codex:rescue`, `/codex:status`, `/codex:result`, `/codex:cancel`, `/codex:setup`. Wraps the Codex app server via the local `codex` CLI; supports `--background`, `--wait`, `--resume` session continuity; includes a write-capable `codex:codex-rescue` sub-agent for full task delegation; no explicit filesystem-boundary protection documented; no explicit file persistence for output.
- **(c) Direct invocation of `codex exec -s read-only --skip-git-repo-check -c model_reasoning_effort=high` from inside span's command 1 step 3 via the Bash tool.** No wrapper. Output captured by stdout redirect to `~/.claude/audits/<date>-codex-<scope>.md`.

**Comparison against span's audit-seam needs:**

| Criterion | (a) gstack `/codex` skill | (b) OpenAI `codex-plugin-cc` | (c) Direct `codex exec` |
|---|---|---|---|
| Refresh-the-authority precondition (e.g., `git fetch --prune`) | Caller's responsibility | Caller's responsibility | Caller's responsibility |
| Output persistence to `~/.claude/audits/` | Output to stderr file + parsed; must redirect | Inline display + session IDs; no documented file persistence | Direct stdout redirect — simplest |
| Read-only sandbox | `-s read-only` explicit | "Read-only for review commands"; `rescue` is write-capable | `-s read-only` explicit |
| Reasoning effort control | `model_reasoning_effort="high"` or `--xhigh` for xhigh | Configurable via plugin config | Direct CLI flag |
| Pre-invocation overhead | Heavy gstack preamble fires per skill use | Minimal — slash command directly invokes wrapper | Zero — Bash tool call |
| Plan-mode-aware | Yes (built-in logic) | Unknown / undocumented | N/A (caller handles) |
| Filesystem-boundary protection | Built-in prepended instruction | Not documented; would need to add | Caller-provided in the prompt |
| Session resume / async | None | `--background` / `--wait` / `--resume` | None |
| Adversarial-review mode | `/codex challenge` mode | `/codex:adversarial-review` | Same prompt as direct review with adversarial framing |
| Cost/timeout visibility | tokens-used parsing; 330s wrapper | Not documented | Caller handles via Bash timeout |
| Namespace collision risk | Owns root `/codex` | Uses `/codex:` (namespaced); does NOT technically collide with `/codex` | None — Bash invocation only |

**Key observations:**

1. **The technical "namespace collision" doesn't actually collide.** Claude Code parses `/codex` (gstack) and `/codex:review` (openai plugin) as distinct commands — bare vs. namespaced. They can coexist. Conceptual confusion is still possible (user types `/codex` and gets gstack; types `/codex:review` and gets openai). Not a blocker.

2. **For span's audit seam specifically, (c) direct `codex exec` is the simplest fit.** Command 1 step 3 needs: read-only review of a specific routing-artifact set; output captured to a file at `~/.claude/audits/`; predictable invocation without onboarding flows; configurable reasoning effort. (c) does all four with one Bash call. Both (a) and (b) layer features span's audit seam doesn't need (gstack: telemetry / feature discovery / plan-mode logic per invocation; openai plugin: session resume / sub-agent delegation / async management).

3. **span does NOT depend on either wrapper.** This is the load-bearing finding. The audit seam in command 1 step 3 uses `codex exec` directly. Both wrappers stay user-optional for other workflows.

4. **The openai plugin's `/codex:adversarial-review` is interesting but not necessary for span's audit seam.** Its added value over `codex exec` is session continuity and sub-agent delegation. span's audit is a one-shot read-only pass; neither feature is load-bearing here. If the user wants `/codex:adversarial-review` for OTHER workflows (e.g., a longer iterative review of a large PR), installing the plugin is a separate, independent choice.

5. **gstack `/codex` skill stays useful for other workflows.** Interactive code review (`/codex review` before merge), interactive adversarial challenge (`/codex challenge` for plan stress-testing), interactive consult (`/codex` for general "ask another model"). span doesn't supplant these.

**Decision (committed in plan, no separate memo):**

1. **span's command 1 step 3 invokes `codex exec` directly via the Bash tool.** No wrapper. Output persists to `~/.claude/audits/<date>-codex-<scope>.md` via stdout redirect. The Phase 1 skill prompt for `/span-start` includes this invocation pattern as a concrete instruction.

2. **gstack `/codex` skill remains installed.** Used for other workflows; not part of span's audit seam. No conflict with span.

3. **OpenAI `codex-plugin-cc` is user-optional.** CEO can install it (it does not collide technically with gstack) if `/codex:rescue` (write-capable delegation) or session-resume workflows are wanted. Not a span requirement. If installed, span's audit seam still uses `codex exec` directly — the plugin is independent.

4. **The Phase 1 dogfood will exercise the direct `codex exec` integration**, producing the first piece of evidence about whether direct invocation handles the audit-seam needs cleanly. If it doesn't, Phase 1.5 revisits this decision with real data.

**Install-state delta required (post-plan-mode):**
- No install changes required to proceed with Phase 1. The direct-`codex exec` path uses the codex CLI that's already on the system (verified by the gstack skill's auth-probe step which currently runs successfully).
- Optional, separate: CEO can decide later whether to install the openai plugin for non-span workflows.

### Phase 1 MVP (the simplest single thing)

Two skills + their shipped reference data, all grouped under `~/.claude/skills/span/`:

**Skill files (shipped, read-only at runtime):**
1. **`~/.claude/skills/span/span-start/SKILL.md`** — 5-step task list; Seam A invokes codex via direct `codex exec -s read-only --skip-git-repo-check -c model_reasoning_effort=high` (Phase 0 decision, no wrapper); Seam B spawns a Plan or Claude sub-agent in a fresh context with verified absolute paths; Stop hook for closure enforcement; mode gate on debrief/ledger persistence (`SPAN_DEV_FEEDBACK=1`).
2. **`~/.claude/skills/span/span-receive/SKILL.md`** — 5-step task list, three-section orientation template, self-fired categorial probe, mode gate on debrief/ledger persistence.

**Reference data (shipped with the skill at install location, read by the skill at runtime, updated by contributors via PRs against span's repo):**
3. **`~/.claude/skills/span/handoff-failure-modes.md`** — the taxonomy from this plan.
4. **`~/.claude/skills/span/handoff-action-ledger-template.md`** — the action ledger format from this plan.
5. **`~/.claude/skills/span/corpus/`** (optional in Phase 1) — the 9 existing data points (#1–#9) shipped as seed knowledge. Decision: defer to Phase 1.5 if at all; users probably don't need this at runtime, and shipping it increases the install footprint. The taxonomy distills the corpus findings; that's the load-bearing reference. **Decision for Phase 1: don't ship the corpus inside the skill; keep it as research data in span's repo only.**

**Global config update (a one-time edit, separate from the skill):**
6. **`~/.claude/CLAUDE.md`** — graduate the `/tmp` rule (CEO clarification this session: important files never live in `/tmp`).

**v1.x uninstall (per CEO directive this session):** the existing v1.x `/handoff` skill at `~/.claude/skills/handoff/` (or wherever it currently installs) gets removed during Phase 1 rollout. The learning from building v1.x is preserved as corpus data point #2 in span's repo.

**What does NOT install into the user's environment:**
- No feedback files anywhere.
- No accumulating folders in the user's project.
- No CLI binary.
- No PATH config.
- No new install mechanism beyond standard Claude Code skill install.

**Dev-mode artifacts (contributor-only, in span's own repo):**
- `~/Developer/tooling/span/dev-feedback/` — where contributor-mode debrief + ledger files land when `SPAN_DEV_FEEDBACK=1`. Not part of the shipped product; lives in span's repo for PR-driven distillation back into the shipped taxonomy / template / prompts.

### Phase 1.5 (add only if Phase 1 surfaces need)

- Cross-handoff ledger aggregation tooling in span's repo (contributor-side, not runtime). Aggregates the dev-feedback corpus across many dogfood runs to surface patterns: docs receivers never open, claims always inherited, commands that always match expected. Produces input for PRs against the shipped taxonomy / template.
- Optional shipping of the corpus (#1–#9 + new entries) inside the skill at `~/.claude/skills/span/corpus/` for users who want example data.

(**NO hook-trigger for auto-fire at threshold.** Per CEO directive this session: "I'm not curious to experiment with what that hook trigger is like as a user. There may be situations where I see the context creeping up and I would like to defer it, not burn a bunch of extra tokens when I'm in the middle of a delicate process." Command 1 is CEO-fired only.)

### Phase 2 (defer until concretely needed)

- Mechanical action ledger from harness telemetry (if exposed by Claude Code).
- MCP-exposed memory + corpus for cross-tool portability (Codex / Cursor / other clients).

### Phase 1 success criterion

Run the dogfood on the span v1 system itself once Phase 1 ships. Apply a codex pass with the "walk me through what you actually did vs. might have skipped — defended / inherited / unverified" framing. **Codex's catch count is the measurement**, not the agent's own marker-vs-work pass. Specifically:

- If codex catches fewer inheritances on the span dogfood than the prior round (#8/#9), the in-prompt forcing function moved the needle.
- If codex catches the same or more, the dual-seam audit (codex + sub-agent) needs strengthening; investigate whether the sub-agent seam (Seam B) is providing distinct signal from the codex seam (Seam A).
- The agent's own self-reported catch rate is *not* the measurement — that's the failure mode span is designed against.

---

## Open questions

**All open questions from prior drafts are now resolved per CEO direction this session.** Listed below for traceability.

### Decisions resolved this session

- **Project name:** `span` (CEO this session; previously working name `bridge`).
- **Audit seam:** BOTH codex pass AND sub-agent fresh-context (CEO this session: "Both sounds great"). Mandatory in Phase 1; they catch different failure classes.
- **No hook-trigger auto-fire** (CEO this session: "I'm not curious to experiment with what that hook trigger is like"). Command 1 is CEO-fired only.
- **Phase 0 codex integration:** Direct `codex exec` invocation from inside command 1 step 3 — no wrapper required. gstack `/codex` skill stays installed for other workflows; OpenAI `codex-plugin-cc` is user-optional and doesn't technically collide with gstack (different namespaces).
- **v1.x `/handoff` skill uninstalls as part of span v1 rollout** (CEO this session).
- **Feedback files don't belong in the user's project at all** (CEO clarification 2026-06-03). They live in span's repo, gated by `SPAN_DEV_FEEDBACK=1`, used by contributors only. The skill's runtime never reads local feedback files.
- **Reference data (taxonomy, template) ships with the skill** at `~/.claude/skills/span/` rather than at `~/.claude/handoff-*.md` (corpus root). Skill is self-contained; data ships with it; contributors update via PRs.

### Decisions the engineer commits without asking (per simplicity)

- Skill layout: grouped under `~/.claude/skills/span/<sub-skill>/` (CEO confirmed grouping; mirrors gstack pattern).
- `/tmp` graduation: yes, graduate to global CLAUDE.md.
- v1.x repo: archive on GitHub; local clone untouched. (Skill uninstall is separate from repo archival.)
- MCP exposure: defer to Phase 2.
- Corpus shipping with the skill: defer to Phase 1.5 (taxonomy is the load-bearing distillation; the 9 raw data points are research material in span's repo, not user-facing).

---

## Critical files (read or modify)

**To Read for design context** (all read this session):
- Corpus #1–#7 + dogfood #8/#9 at `~/.claude/`
- Process tools at `~/.claude/handoff-prompts/`
- Codex audits at `~/.claude/audits/`
- Pivot memory at `~/.claude/projects/-Users-jonathan-Developer-tooling-agent-handoff/memory/project_v2_research_pivot.md`

**Phase 0:** complete — decision inlined in the Phase 0 section above; no separate memo to produce. No install changes required.

**To create in Phase 1 (all under `~/.claude/skills/span/`):**
- `~/.claude/skills/span/span-start/SKILL.md` — uses `codex exec` directly per Phase 0 decision
- `~/.claude/skills/span/span-receive/SKILL.md`
- `~/.claude/skills/span/handoff-failure-modes.md` — taxonomy, shipped reference
- `~/.claude/skills/span/handoff-action-ledger-template.md` — template, shipped reference

**To modify in Phase 1:**
- `~/.claude/CLAUDE.md` — graduate `/tmp` rule
- Pivot memory `project_v2_research_pivot.md` — note span v1 now in use; corpus state updates after Phase 1 dogfood

**No longer to modify (was in prior drafts, removed):**
- `~/.claude/handoff-research-inbox/README.md` — not modified. The inbox at `~/.claude/handoff-research-inbox/` was the prior research staging area; feedback files no longer land here. Dev-mode feedback in span's repo, not in the corpus inbox.

**To uninstall in Phase 1:**
- v1.x `/handoff` skill (per CEO directive this session)

**To archive after Phase 1 dogfood:**
- `~/Developer/tooling/agent-handoff/` (v1.x repo; archive on GitHub; local clone untouched)
- `~/.claude/handoff-prompts/` (v1-era 4 prompts; semantic content lives in span's 2 commands)
- `~/.claude/handoff-research-prompt-library.md` (engineer reference; rationale carried forward into the span commands)

---

## Plan provenance (action ledger applied to this plan)

### Defended (this session's tool calls back the claim)
| Claim | Tool call(s) | Quote / evidence |
|---|---|---|
| Corpus is 9 data points | Read of all 7 prior + write of #9 | Files at `~/.claude/handoff-*.md` and inbox |
| Marker-vs-work migrated to report layer in #9 | Read of `2026-06-02-claude-dogfood-receiver-feedback.md` | "What didn't go well" #1 in the debrief |
| Codex caught P1 receiver-routing gap in #8 | Read of `~/.claude/audits/2026-06-02-codex-dogfood-routing.md` | "P1 — The post-`/clear` receiver is not explicitly told to read the prompt-02 sender debrief" |
| mem0 report identifies the gap | WebFetch of mem0.ai state-of-2026 page this session | "None of the documented approaches include the mechanisms you identified" |
| mattpocock saves to OS temp dir | WebFetch of mattpocock SKILL.md this session | "Saves to the temporary directory of the user's OS — not the current workspace" |
| Stop hook pattern from thepushkarp/handoff | WebFetch of github.com/thepushkarp/handoff this session | "Stop enforcement: Blocks session closure until TODO placeholders are filled" |
| Context Mode 98% reduction + SQLite | WebFetch of mksglu/context-mode | "315 KB becomes 5.4 KB. 98% reduction" |
| Prior plan over-engineered | Plan-agent adversarial review this session | 5 P1s including ledger-as-marker, cosmetic seam, 3-becoming-5 commands |

### Inherited (not re-verified this session)
| Claim | Source | Action |
|---|---|---|
| Corpus data points #1–#7 contents | Read this session | Defensible from reads |
| v1.0.1–1.0.4 silent failures | Cited from #2 builder lessons | Inherited; not re-derived from git history |
| "Claude-Handover uses subagent on Sonnet" | WebSearch result paraphrase | Not verified by reading plugin source |

### Not checked
| Item | Why not |
|---|---|
| Direct test of mem0 / Context Mode / ClaudeMem in practice | Plan-mode is read-only; can't install or run |
| LoCoMo / LongMemEval / BEAM benchmarks against span | span not yet built |
| System clock vs. injected `2026-06-02` | Trivial; would not change plan |

---

## What this plan still needs before implementation

- All open questions resolved. Decisions all made (this session).
- Decision on whether to dogfood Phase 1 immediately on this project, or on a fresh project (cleaner data). (Implementation-time question, not blocking.)
- The implementation itself (Phase 1 skills + files) — currently zero lines of code; the plan is the artifact.

---

## One-line summary

**`span` v1** is **2 skills + 2 shipped reference files + a structural break**, all under `~/.claude/skills/span/`, designed against a 9-data-point corpus of observed handoff failures, with a **dual-seam writer/auditor audit (cross-model codex via direct `codex exec` + same-model fresh-context sub-agent, both mandatory)**, a self-reconstructed action ledger as the in-chat structural lever against marker-vs-work, and a **release-cadence closed feedback loop where contributors aggregate dogfood feedback in span's repo and ship improvements as skill updates** — surveyed against 11+ existing handoff tools, none of which have the audit / evidence / feedback / ledger primitives span's central differentiation rests on. **CEO-fired only, no auto-trigger. User mode (default) writes no files outside the user's project; dev mode (`SPAN_DEV_FEEDBACK=1`) writes feedback files only into span's repo, never into the user's project.** Phase 0 codex-integration decision: direct `codex exec`, no wrapper required. v1.x `/handoff` skill uninstalls as part of span v1 rollout.
