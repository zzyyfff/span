# 0.6.0 spec pack — index

**Status: v2 — Sol cross-exam DONE, all 20 findings applied. MERGE HELD (CEO,
2026-07-11): PR #35 stays open until (a) the mechanization investigation's Phase-2
synthesis dispositions this pack — it may reorder priorities (e.g. progressive
prose disclosure vs spec-01's seam tiering as the primary time lever) and choose
build medium (prose / helper tools / driver) — and (b) the CEO's four decision
points below are decided. Trigger for merge: Phase-2 output = "merge as-is +
medium addendum" or a v3 revision, plus CEO word. Charter:
`~/.claude/audits/span/mechanization-investigation-20260711/plan.md`. No spec here
proceeds to BUILD before that gate regardless of merge state.**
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

## Decision points reserved for the CEO (everything else is engineering)

1. **The 1.0 fork** — public-worthy flip decoupled earlier (mid-bake, at 0.7.0) vs
   held to the validated-time-savings bar (~Sept). Codified as Bar A / Bar B in
   `../1.0-bar.md`; decide by 0.6.0 ship, not before.
2. **GH #9 in or out of 1.0** — memo at `06-…`; recommendation: OUT (documented
   limitation).
3. **Trim aggressiveness** — `01-…` recommends: single-seam light path (keep Seam B),
   short-form inventory, re-audit cap 1, all gated on mechanical eligibility.
4. **Governor constants** — `05-…` recommends CAUTION 40 files / EXHAUSTED 60 (time
   axes unchanged).

## Provenance discipline

Counts and line numbers cited in these specs come from the 2026-07-11 digests (each
digest names its own arithmetic basis). Line numbers are anchors as of main `57b3e6d`
— re-grep before editing; do not trust them across merges.
