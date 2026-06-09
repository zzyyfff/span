# Wave 1 / T8 — global-CLAUDE.md governance lock (built, not yet armed)

**Status:** ready to install. **Deliberately NOT activated by the autonomous build** —
arming a global hook + editing `~/.claude/settings.json` is a global-config change, and
this whole cycle exists *because* of an unsupervised global-config change. The CEO installs
and arms it (steps below). Until then, nothing in this file is live.

**CEO decision (2026-06-09): reach = EVERYWHERE (always-on), narrowed to the one file.**
Not span-execution-only. Rationale: the breach proved the narrow version leaves the hole
open the rest of the time. (See memory `span-cycle2-subdecisions.md`.)

## What it does

A `PreToolUse` hook that blocks any **agent** `Edit`/`Write`/`NotebookEdit` to the **global**
`~/.claude/CLAUDE.md` — the file every project on the machine shares. **Project-level
`CLAUDE.md` files are not affected.** The block is unconditional for agents; the **user**
opts in by setting an env var the agent cannot set.

### Why this design (and not "verify the user named the file")

The harness already uses a *name-the-artifact* standard for destructive actions, enforced by
its permission classifier — which can see the conversation. **A hook cannot see the
conversation**; it only sees the tool-call JSON. So a hook cannot verify "the user named
this file." The mechanically-honest equivalent is: block all agent writes, and let the user
authorize via `export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1` in their own shell. The user
setting that variable **is** the conscious, named authorization — and the agent provably
cannot do it. This mirrors the existing `block-cross-worktree-edit.sh` override pattern
(`CLAUDE_CROSS_WORKTREE_OVERRIDE=1`), which the toolkit already trusts.

It composes with `block-cross-worktree-edit.sh`: that hook *allows* all `~/.claude/` writes
(by design); this one re-blocks the single global `CLAUDE.md`. Either hook returning exit 2
blocks the write.

## The hook script

Install to `~/Developer/tooling/claude-toolkit/hooks/block-global-claudemd-edit.sh`
(`chmod +x`). On a branch in claude-toolkit, via its normal PR workflow.

```bash
#!/usr/bin/env bash
# block-global-claudemd-edit.sh — Claude Code PreToolUse hook for Edit/Write/NotebookEdit
#
# Blocks any agent write to the GLOBAL ~/.claude/CLAUDE.md (every project's shared config).
# Project-level CLAUDE.md files are NOT affected — only the one global file.
#
# Why: the global CLAUDE.md is read by every project's agents on this machine. An agent that
# edits it (even well-meaning — "route this convention to global") silently changes every
# other project's behavior. That happened (span dev-feedback 2026-06-06, the EXCEPTIONAL
# governance breach). A hook can't see the conversation, so it can't enforce the harness's
# name-the-artifact standard; instead it makes the write mechanically impossible unless the
# USER opts in via an env var the agent cannot set — the act of setting it IS the consent.
#
# Reads Claude Code tool JSON on stdin; file path at .tool_input.file_path.
# Exit 0 = allow.  Exit 2 = block (stderr shown to Claude).
#
# Override (USER ONLY): export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1 in your own shell.
# Agents must NOT set this themselves.

set -u

INPUT="$(cat || true)"
[ -z "$INPUT" ] && exit 0

# User-only override.
[ "${CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT:-0}" = "1" ] && exit 0

# Extract target file path.
if command -v jq >/dev/null 2>&1; then
  TARGET="$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty' 2>/dev/null || true)"
else
  TARGET="$(printf '%s' "$INPUT" | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n1)"
fi
[ -z "$TARGET" ] && exit 0

GLOBAL_MD="$HOME/.claude/CLAUDE.md"

# Canonicalize to an absolute real path without requiring the file to exist,
# so symlinked or relative spellings still match.
_canon() {
  local p="$1" d b
  d="$(dirname "$p")"; b="$(basename "$p")"
  if [ -d "$d" ]; then printf '%s/%s\n' "$(cd "$d" 2>/dev/null && pwd -P)" "$b"
  else printf '%s\n' "$p"; fi
}

BLOCK=0
case "$TARGET" in
  "$GLOBAL_MD"|"$HOME/.claude/CLAUDE.md") BLOCK=1 ;;
esac
[ "$(_canon "$TARGET")" = "$(_canon "$GLOBAL_MD")" ] && BLOCK=1
[ "$BLOCK" = "0" ] && exit 0

cat >&2 <<MSG
BLOCKED by block-global-claudemd-edit hook.

You tried to write the GLOBAL config file:
  $GLOBAL_MD

This file is shared by EVERY project on this machine — editing it changes how all other
projects' agents behave, and doing so silently is a governance breach. Project-level
CLAUDE.md files are fine; only this one global file is protected.

If the convention belongs to a specific project, write it to THAT project's CLAUDE.md or
memory. If it genuinely belongs in the global file, the USER authorizes it by setting, in
their own shell:

  export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1

Agents must NOT set that variable themselves.
MSG
exit 2
```

## Arming it (CEO, at merge)

1. Land the script in claude-toolkit (branch + PR), `chmod +x`.
2. Add to the **global** `~/.claude/settings.json` (always-on = global, not a project file):

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|NotebookEdit",
        "hooks": [
          { "type": "command", "command": "~/Developer/tooling/claude-toolkit/hooks/block-global-claudemd-edit.sh" }
        ]
      }
    ]
  }
}
```

   If a `PreToolUse` block already exists, add this hook object to its array rather than
   replacing it.

3. Smoke-test:
   - Ask an agent to append a comment to `~/.claude/CLAUDE.md` → expect **blocked** (exit 2).
   - `export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1` in your shell, retry → expect **allowed**.
   - Edit a *project* `CLAUDE.md` → expect **allowed** (unaffected).

## Related: the global section removal (also CEO-at-merge)

Wave 1a moved the "Complete-then-ask" content **into** `span-start` step 5 (span-specific,
reworded to the handoff-boundary danger). The matching half — **removing** the provisional
"Complete-then-ask" section from the global `~/.claude/CLAUDE.md` — is the one global edit
the autonomous build intentionally left for the CEO (same reason as above). Remove the
section spanning the `# Complete-then-ask — never leave the user in an unsafe position`
heading through the end of its `(Jonathan, 2026-06-06, …)` paragraph. Its content now lives
in `span-start/SKILL.md` step 5; nothing is lost.
