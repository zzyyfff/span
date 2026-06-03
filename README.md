# span

Two skills (`/span-start` and `/span-receive`) that bracket a context-transition boundary — compaction, `/clear`, session close — with structural defenses against the failure modes that cause AI agent handoffs to silently break.

> **Status: Phase 1 (MVP), dogfooding.** Designed against a 9-data-point corpus of observed handoff failures. See [`docs/PLAN.md`](docs/PLAN.md) for the full architecture.

## What ships

```
skills/span/
├── span-start/SKILL.md            # pre-/clear writer: route facts, de-stale, dual-seam audit, debrief+ledger
├── span-receive/SKILL.md          # post-/clear receiver: verify, evidence-or-abstention orientation, categorial probe
├── handoff-failure-modes.md       # the empirical failure-mode taxonomy (shipped reference)
├── handoff-fact-inventory.md      # the 15-category fact-type inventory (shipped reference)
├── handoff-action-ledger-template.md
└── hooks/span-stop-gate.sh        # Stop hook: blocks session close while a handoff is mid-flight
```

## Install

Standard skill install — group dir plus per-skill links (mirrors the gstack layout).
Run from this repo's root:

```bash
mkdir -p ~/.claude/skills/span-start ~/.claude/skills/span-receive
ln -s "$(pwd)/skills/span" ~/.claude/skills/span
ln -s ~/.claude/skills/span/span-start/SKILL.md ~/.claude/skills/span-start/SKILL.md
ln -s ~/.claude/skills/span/span-receive/SKILL.md ~/.claude/skills/span-receive/SKILL.md
```

Register the Stop gate in `~/.claude/settings.json` — merge this into the top-level
`"hooks"` object (create it if absent):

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

Verify both halves:

```bash
ls -l ~/.claude/skills/span/span-start/SKILL.md   # resolves through the symlink
python3 -c "import json,os; h=json.load(open(os.path.expanduser('~/.claude/settings.json')))['hooks']; print('Stop gate registered:', any('span-stop-gate' in str(e) for e in h.get('Stop', [])))"
```

No CLI, no PATH changes, no accumulating folders in your projects.

## Use

1. Before `/clear`, compaction, or ending a session: `/span-start` (user-fired only — span never auto-triggers).
2. `/clear`.
3. First action after: `/span-receive`.

Modes: by default span writes **no feedback files** — debriefs and ledgers go to chat; the only out-of-project writes are audit artifacts in `~/.claude/audits/`. Contributors dogfooding span set `SPAN_DEV_FEEDBACK=1` to also write debriefs into this repo's `dev-feedback/` (path override: `SPAN_DEV_FEEDBACK_DIR`).

Stuck gate escape hatch: `EXIT_WITHOUT_HANDOFF=1` (user-set), plus a built-in 3-block circuit breaker and 48h stale-state cleanup.

## Feedback loop

Span improves at release cadence, not per-user runtime: contributors dogfood, accumulate dev-mode feedback here, and PR distillations into the shipped reference files. `/span-start` never reads feedback files at runtime.
