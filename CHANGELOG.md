# Changelog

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
