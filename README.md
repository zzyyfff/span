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
└── hooks/span-stop-gate.sh        # Stop hook: blocks turn ends once a mid-flight handoff goes quiet
```

## Install

**Install from a tag-pinned release worktree, not the development working tree.** A
symlink into a dev checkout makes whatever branch is checked out instantly live in every
project on the machine (we learned this the observed-leak way — see CHANGELOG 0.4.0).
The release worktree decouples them: merging is not shipping; checking out a release tag is.

From this repo's root:

```bash
# one-time: a second checkout of this repo, pinned (detached) to the release tag
git worktree add --detach ../span-release v0.4.0

# skill links point at the RELEASE worktree
mkdir -p ~/.claude/skills/span-start ~/.claude/skills/span-receive
ln -s "$(cd ../span-release && pwd)/skills/span" ~/.claude/skills/span
ln -s ~/.claude/skills/span/span-start/SKILL.md ~/.claude/skills/span-start/SKILL.md
ln -s ~/.claude/skills/span/span-receive/SKILL.md ~/.claude/skills/span-receive/SKILL.md
```

Upgrading to a new release (the explicit release act — also the rollback mechanism):

```bash
git -C ../span-release fetch --tags && git -C ../span-release checkout v<X.Y.Z>
```

Dev sessions in the main checkout can sit on any branch with zero effect on live
behavior. (A plain clone pinned to a tag works the same if you don't want worktrees.)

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

Verify all three: links, hook, and that live really is the release:

```bash
ls -l ~/.claude/skills/span/span-start/SKILL.md   # resolves through the symlink
python3 -c "import json,os; h=json.load(open(os.path.expanduser('~/.claude/settings.json')))['hooks']; print('Stop gate registered:', any('span-stop-gate' in str(e) for e in h.get('Stop', [])))"
git -C "$(readlink -f ~/.claude/skills/span)" describe --tags   # expect the release tag
```

No CLI, no PATH changes, no accumulating folders in your projects.

## Use

1. Before `/clear`, compaction, or ending a session: `/span-start` (user-fired only — span never auto-triggers).
2. `/clear`.
3. First action after: `/span-receive`.

Modes: by default span writes **no feedback files** — debriefs and ledgers go to chat; the only out-of-project writes are audit artifacts in `~/.claude/audits/`. Contributors dogfooding span set `SPAN_DEV_FEEDBACK=1` to also write debriefs into this repo's `dev-feedback/` (path override: `SPAN_DEV_FEEDBACK_DIR`). That directory is git-ignored and **local-only — raw feedback is never committed or pushed**; it contains personal project details.

Gate behavior: the Stop hook tolerates turn ends while a handoff is actively progressing (30-minute grace on step completions, `SPAN_GATE_GRACE_S` to tune, clamped to 0–2h) and blocks every turn end once an incomplete handoff goes quiet past that. Known limitation: within the grace window the harness cannot distinguish a turn end from a real `/clear`/session close, so the gate narrows the abandonment window rather than eliminating it. Escape hatches: `EXIT_WITHOUT_HANDOFF=1` (user-set only) and 48h stale-state cleanup. Runtime state lives in `~/.claude/span-state/`.

## Measurement

`tools/span-cost.py` is the measurement layer's first piece: a **read-only** parser that
recovers what every past span run cost from the session transcripts the harness already
writes (`~/.claude/projects/<slug>/<session>.jsonl`). No change to span's runtime behavior;
nothing to install or arm.

```bash
# one transcript
python3 tools/span-cost.py <transcript.jsonl>

# every span run on the machine, appended to a durable history
python3 tools/span-cost.py --scan ~/.claude/projects \
  --append-history ~/.claude/span-measurements/history.jsonl
```

Per run it reports wall-clock split into **unattended / user-idle / suspect-gap** time,
per-step phase durations (from span-start's state-file marks), tool-call counts, token
usage deduplicated by API request, and the **model** that ran it (the model-tier axis).
Wall-clock is the objective; tokens are the stabler run-to-run proxy — read trends, not
single absolutes. Semantics and known limits are documented at the top of the script;
the planned near-miss/catch log (which *does* need small span additions) is the layer's
second piece, not this one.

## Feedback loop

Span improves at release cadence, not per-user runtime: contributors dogfood, accumulate dev-mode feedback locally (git-ignored, never pushed), and PR **sanitized distillations** into the shipped reference files — distillation is the sanitization boundary. `/span-start` never reads feedback files at runtime.
