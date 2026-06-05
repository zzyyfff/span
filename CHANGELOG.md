# Changelog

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
