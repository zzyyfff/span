# span

Two [Claude Code](https://claude.com/claude-code) skills — `/span-start` and `/span-receive` — for the moment an agent's context gets cleared.

The problem: when you `/clear` or compact a long session, the agent forgets everything, and whatever notes it left behind rot or quietly lie — a "verified" that nobody re-checked, a doc whose top half is fresh and bottom half is stale, a count that was true yesterday. The next session then acts confidently on wrong state, and the failure is silent until it bites.

Span brackets that boundary with structural defenses. `/span-start` (before the clear) routes the session's facts into durable files, re-freshens the docs the next session will read first, and has the result adversarially audited by two independent reviewers. `/span-receive` (after the clear) refuses to trust any of it until it re-verifies the world *this* session, with every claim classed by its actual evidence — verified now, inherited, or unverified — never laundered together.

> **Status: v0.5.1** (+ unreleased 0.5.2-dev parser hardening — see CHANGELOG) — actively dogfooded; see [`CHANGELOG.md`](CHANGELOG.md) for maturity. Originally designed against a 9-failure corpus; now calibrated by ongoing measurement (124 runs at the 2026-07-02 rebuild, 109 feedback files, 3 review cycles). Architecture: [`docs/PLAN.md`](docs/PLAN.md) (doctrine current; some command mechanics superseded — see its banner). Current decisions: [`docs/cycle3-review.md`](docs/cycle3-review.md).

## What ships

```
skills/span/
├── span-start/SKILL.md            # pre-/clear writer: route facts, re-freshen entry docs,
│                                  #   dual-seam audit (two independent reviewers), debrief
├── span-receive/SKILL.md          # post-/clear receiver: re-verify world-state, orient with
│                                  #   evidence classes, self-audit probe
├── handoff-failure-modes.md       # the empirical failure-mode taxonomy (shipped reference)
├── handoff-fact-inventory.md      # the 15-category fact-type inventory (shipped reference)
├── handoff-action-ledger-template.md
└── hooks/span-stop-gate.sh        # Stop hook: blocks turn ends once a mid-flight handoff goes quiet
tools/span-cost.py                 # read-only measurement: what every span run cost, from transcripts
```

**Requirements:** Claude Code, `git`, `python3`. Paths below are macOS-shaped (`~/.claude/...`); adjust for your platform.

## Install

**Install from a tag-pinned release worktree, not the development working tree.** A
symlink into a dev checkout makes whatever branch is checked out instantly live in every
project on the machine (we learned this the observed-leak way — see CHANGELOG 0.4.0).
The release worktree decouples them: merging is not shipping; checking out a release tag is.

```bash
git clone https://github.com/zzyyfff/span && cd span

# one-time: a second checkout of this repo, pinned (detached) to the release tag
git worktree add --detach ../span-release v0.5.1

# skill links point at the RELEASE worktree
mkdir -p ~/.claude/skills/span-start ~/.claude/skills/span-receive
ln -s "$(cd ../span-release && pwd)/skills/span" ~/.claude/skills/span
ln -s ~/.claude/skills/span/span-start/SKILL.md ~/.claude/skills/span-start/SKILL.md
ln -s ~/.claude/skills/span/span-receive/SKILL.md ~/.claude/skills/span-receive/SKILL.md
```

(Check `git tag` or the CHANGELOG for the latest release tag.) Upgrading to a new
release — the explicit release act, and also the rollback mechanism:

```bash
git -C ../span-release fetch --tags && git -C ../span-release checkout v<X.Y.Z>
```

Dev sessions in the main checkout can sit on any branch with zero effect on live
behavior. (A plain clone pinned to a tag works the same if you don't want worktrees.)

Register the Stop gate in `~/.claude/settings.json` — merge this into the top-level
`"hooks"` object (create it if absent). The hook is inert unless a `/span-start` is
mid-flight: with no span state file armed, every turn end passes through untouched, in
every project.

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "/Users/<you>/.claude/skills/span/hooks/span-stop-gate.sh"
          }
        ]
      }
    ]
  }
}
```

Verify all three: links, hook, and that live really is the release:

```bash
ls -l ~/.claude/skills/span/span-start/SKILL.md   # resolves through the symlink
python3 -c "import json,os; h=json.load(open(os.path.expanduser('~/.claude/settings.json'))).get('hooks',{}); print('Stop gate registered:', any('span-stop-gate' in str(e) for e in h.get('Stop', [])))"
git -C "$(readlink -f ~/.claude/skills/span)" describe --tags   # expect the release tag
```

No CLI, no PATH changes, no accumulating folders in your projects.

## Use

1. Before `/clear`, compaction, or ending a session: `/span-start` (user-fired only — span never auto-triggers).
2. `/clear`.
3. First action after: `/span-receive`.

What you get: `/span-start` writes a **handoff body** into the project's memory
directory (plus a pointer in its `MEMORY.md` index), updates the durable stores the
facts actually belong in, and leaves an audited, sealed state it announces in one
unambiguous line. `/span-receive` finds the body via the pointer, re-runs its
verification commands, and reports orientation before doing any work. The debrief you
see in chat is the courtesy copy — the durable files are the product.

**What it costs:** measured across 124 real runs (2026-07-02 rebuild), `/span-start` is a median ~15 minutes
of unattended background work (p90 ~33; the two-reviewer audit is ~43% of it and runs
in parallel with the rest) and `/span-receive` ~4.5 minutes. The single biggest
cost-saver is behavioral: sessions that route facts to durable stores *as they happen*
see span-start collapse to a confirmation walk.

Modes: by default span writes **no feedback files** — the out-of-project writes are
audit artifacts (`~/.claude/audits/<project>/<run-id>/`), span's own runtime state
(`~/.claude/span-state/`), and — only if you use the measurement tool — the history file
you point it at. Contributors dogfooding span set `SPAN_DEV_FEEDBACK=1` to also write
debriefs into this repo's `dev-feedback/` (path override: `SPAN_DEV_FEEDBACK_DIR`). That
directory is git-ignored and **local-only — raw feedback is never committed or pushed**;
it contains personal project details.

Gate behavior: the Stop hook tolerates turn ends while a handoff is actively progressing (30-minute grace on step completions, `SPAN_GATE_GRACE_S` to tune, clamped to 0–2h) and blocks every turn end once an incomplete handoff goes quiet past that. Known limitation: within the grace window the harness cannot distinguish a turn end from a real `/clear`/session close, so the gate narrows the abandonment window rather than eliminating it. Escape hatches: `EXIT_WITHOUT_HANDOFF=1` (user-set only) and 48h stale-state cleanup.

## Measurement

`tools/span-cost.py` recovers what every past span run cost from the session transcripts
the harness already writes (`~/.claude/projects/<slug>/<session>.jsonl`). The parser
itself is **read-only** — nothing to install or arm:

```bash
# one transcript
python3 tools/span-cost.py <transcript.jsonl>

# every span run on the machine, appended to a durable history
python3 tools/span-cost.py --scan ~/.claude/projects \
  --append-history ~/.claude/span-measurements/history.jsonl
```

Per run it reports wall-clock split into **unattended / user-idle / suspect-gap** time,
per-step phase durations (from span-start's state-file marks), tool-call counts, token
usage deduplicated by API request, and the **model** that ran it (span treats model tier
as a design axis). Wall-clock is the objective; tokens are the stabler run-to-run
proxy — read trends, not single absolutes. Semantics and known limits are documented at
the top of the script.

As of 0.5.0 (schema v2) it is also the **near-miss/catch instrument**: the skills emit
`[SPAN-META]` / `[SPAN-CATCH]` / `[SPAN-NEARMISS]` markers at the moment of each event,
and the parser harvests them into per-run rows with catch/near-miss counts on every
row — clean runs included, because safety rates need a denominator. The markers are
timestamped by the harness, not typed by the agent — the adversary here is the agent's
own after-the-fact reconstruction, which dogfooding caught inventing plausible clock
times twice. Self-disclosed near-misses are diligence, never findings (the immunity
rule — an instrument that punishes self-report trains silence). `--check-triggers`
prints the review-debt banner the skills surface; `--record-review` marks a completed
review cycle.

## Feedback loop

Span improves at release cadence, not per-user runtime: contributors dogfood, accumulate dev-mode feedback locally (git-ignored, never pushed), and PR **sanitized distillations** into the shipped reference files — distillation is the sanitization boundary. `/span-start` never reads feedback files at runtime.
