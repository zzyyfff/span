# 03 — GEN-2: memory-layer verify-or-fallback (public-gate blocker)

**The problem (2026-07-11 gen2 digest):** the `~/.claude/projects/<slug>/memory/` +
`MEMORY.md`-auto-projection convention is load-bearing in ≥15 places (body placement
span-start/SKILL.md:181-183; "pointer is the push" :190-192; the 24KB gate :423-433;
receiver discovery span-receive/SKILL.md:43-46; the three-section template's Layer A;
README:96-99) — and the repo cites **no external spec anywhere** for it. Everything
rests on observed behavior on this one install. Notably: if the assumption is false on
some install, nothing crashes — span degrades to **incorrect epistemic labeling**
(files reported "harness-projected" that were actually Read), which is the exact
misclassification the template exists to prevent. That failure shape is why this is a
blocker: it's silent.

Contrast: transcript-JSONL-under-`projects/<slug>/` is empirically confirmed by
`tools/span-cost.py` actually parsing it — a different evidence class.

## Design: three layers, cheapest first

### V1 — install-time capability probe (the "verify" half)

A documented first-run protocol + tiny state file:
1. On first span-start on an install, write a sentinel line to the project's
   MEMORY.md (`SPAN-CAP-PROBE: <run-id>`), and record
   `{"memory_projection": "pending", "probe_run": "<run-id>"}` to
   `~/.claude/span-state/harness-caps.json`.
2. The NEXT session's span-receive checks: was the sentinel visible in context
   **without a Read**? (The receiver answers from its own Layer-A experience —
   verifiable honestly because the receive protocol already forces that
   classification.) Record `"memory_projection": "native"` or `"absent"` + date +
   harness version; remove the sentinel.
3. `harness-caps.json` is consulted by both skills thereafter.

Cost: one line + one check, once per install. This converts the repo's biggest
unverified portability assumption into a per-install measured fact.

### V2 — labeling rule until verified (zero-build, ships in skill text)

While `memory_projection` is `pending`/unknown: receivers label MEMORY.md content
"projected-or-read (unverified on this install)" in Layer A, and the 24KB check runs
but reports advisory (`INDEX: over 24KB — projection limit unverified here`) instead
of hard-failing. Once `native` is recorded, current behavior (hard gate, Layer A as
written) applies. If `absent`: the 24KB gate no-ops with a stated reason (checking a
truncation mode that doesn't exist misleads).

### V3 — fallback placement when projection is `absent` (or no `~/.claude` at all)

Discovery already half-exists: span-receive/SKILL.md:43-46 falls back to globbing
`memory/span-handoff-*.md`. Complete the fallback chain, in order:
1. MEMORY.md pointer (native installs — unchanged primary).
2. Glob `~/.claude/projects/<slug>/memory/span-handoff-*.md`, newest first (shipped).
3. **NEW:** a marked block in project `CLAUDE.md` — `<!-- SPAN-HANDOFF-POINTER -->
   <absolute path> <!-- /SPAN-HANDOFF-POINTER -->` — written by span-start when
   harness-caps says `absent`. CLAUDE.md loading is the best-documented projection
   mechanism in Claude Code; the pointer instruction rides it. (Write is
   ask-permission per the global config-edit rule if CLAUDE.md is user-owned.)
4. Fail loudly (unchanged last resort).

Body placement itself stays `~/.claude/projects/<slug>/memory/` in all cases — it's a
plain filesystem write, harness-independent (digest's own finding); only *discovery*
needs the fallback. The repo-local `.span/handoffs/` option from the digest's
raw-material list is explicitly NOT adopted: it would put session-narrative content
into committable tree space, fighting the sanitization posture.

## Public-gate resolution

GEN-2 checklist item becomes: "harness-caps probe shipped + fallback chain 1–4
shipped + README documents the convention as *observed on Claude Code <version>,
probed per-install* rather than contractual." That is buildable without ever needing
Anthropic to document the memory layer.

**Cost ledger:** build = small (skill-text edits + one JSON state file + probe
logic); runtime = shell-seconds once per install; risk removed: silent epistemic
misclassification on non-author installs — the blocker to any public user trusting
span's reports.
