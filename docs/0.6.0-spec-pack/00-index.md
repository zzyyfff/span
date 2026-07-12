# 0.6.0 spec pack — index

**Status: v2.2 — MERGE GATE CLEARED 2026-07-12.** Both hold conditions met:
(a) Phase-2 disposition ratified (build medium = prose + A1e tested tools;
`~/.claude/audits/span/mechanization-investigation-20260711/phase2-synthesis.md`
§9b, CEO 2026-07-12) and (b) all four CEO decision points DECIDED 2026-07-12
(stamps inline below). Build may proceed on the merged pack.
*(Superseded hold text, kept for history: v2 held the merge on the Phase-2
disposition + the four decisions, per CEO 2026-07-11. Charter:
`~/.claude/audits/span/mechanization-investigation-20260711/plan.md`.)*
Written 2026-07-11 (Fable 5 synthesis; instrument-dated 2026-07-11T10:20:59+0700);
revised same session after the GPT-5.6-Sol adversarial pass (20 findings, 4 CRITICAL
— findings preserved verbatim at
`~/.claude/audits/span/0.6.0-design-20260711/sol-cross-exam-findings.md`). Notable
v2 reversals: the trim spec's seam choice was re-founded on a measured seam×class
join (zero A/B class overlap — v1's merged-rubric claim withdrawn) plus a randomized
shadow design; the fixity self-test no longer executes anything extracted from a
body; acceptance became two-phase (receiving → received).
Inputs: 8 read-only mining digests (Sonnet workers, workflow run `wf_bc3d8e57-afa`),
persisted at `~/.claude/audits/span/0.6.0-design-20260711/digests/`; the road-to-1.0
plan + adversarial critique at `~/.claude/audits/span/road-to-1.0-20260710/`; the
2026-07-10 #2 handoff body's 0.6.0 candidate list.
**v2.1 (2026-07-12): spec 07 added** — staleness prevention, CEO-directed and
CEO-ratified same day (content addition authorized by the decision owner; the
merge-hold and the four decision points below are UNCHANGED by it). Cross-model
adversarially examined same day (codex/gpt-5.5: 16 findings, 7 HIGH, all applied —
raw at `~/.claude/audits/span/0.6.0-design-20260711/codex-spec07-crossexam-findings-20260712.txt`).
Evidence basis: the Phase-3a F4 marker-mapping + staleness root-cause analysis in
`~/.claude/audits/span/mechanization-investigation-20260711/`. Per the plan's §4 rule, every spec
here is meant to be **buildable verbatim by a cheap tier** — Fable spends once, at
design time.

## Contents

| file | what | build trigger |
|---|---|---|
| `01-trim-spec.md` | Light-path trims: eligibility gate + T1–T3 + validation plan | v0.5.3 field data confirms targets (~2–3 wks) |
| `02-destale-redesign.md` | CONTINGENT §5.2 structural redesign (deterministic index lint) | stale-index class recurs AFTER N5 — else shelf |
| `03-gen2-memory-fallback.md` | Memory-layer verify-or-fallback (public-gate blocker GEN-2) | 0.6.0 batch |
| `04-security.md` | SEC-1..5 + zsh SEV1 fix + fixity-selftest scoping + SECURITY.md | 0.6.0 batch (SEC-1/2/5 precede any public flip) |
| `05-governor-and-small-items.md` | Governor recalibration; turn-end-mid-receive rule; advisory concurrency lock; deferred polish | 0.6.0 batch |
| `06-gh9-decision-memo.md` | GH #9 worktree handoffs: in/out decision memo for the CEO | CEO decision at spec review |
| `07-staleness-prevention.md` | Staleness prevention upstream of detection (deterministic change-reconstruction, atomic accept+pointer, seal re-verify, 3 writer conventions, L3/L4 lints) | 0.6.0 batch (added v2.1) |
| `../1.0-bar.md` | The 1.0 claim-gate, codified (both bars of the fork made explicit) | standing doc from merge |

## Decision points reserved for the CEO — ALL DECIDED (CEO, 2026-07-12)

1. **The 1.0 fork — DECIDED: DECOUPLE.** Public flip at ~0.7.0 on Bar A alone
   (security/hygiene checklist, this-session-fresh verifications), disclosed as
   "1.0 claim pending the frozen window"; the v1.0.0 tag still requires Bar B.
   Stamped in `../1.0-bar.md`.
2. **GH #9 — DECIDED: OUT of 1.0.** Ship as a documented known limitation (all six
   digest-enumerated points, memo at `06-…`); GH #9 stays open, milestone post-1.0.
3. **Trim aggressiveness — DECIDED: adopt as specced** (`01-…` in full: G0–G6 gate,
   T1 seam tiering with randomized shadow, T2 verified-chain delta bodies, T3
   edit-conditioned re-audit, machine-state suspension, within-release randomized
   validation).
4. **Governor constants — DECIDED: CAUTION 40 / EXHAUSTED 60 as provisional priors**
   + the build-time data derivation from actual review-cycle accumulation (`05-…`
   §5.1); day axes unchanged (14/30).

## Provenance discipline

Counts and line numbers cited in these specs come from the 2026-07-11 digests (each
digest names its own arithmetic basis). Line numbers are anchors as of main `57b3e6d`
— re-grep before editing; do not trust them across merges.
