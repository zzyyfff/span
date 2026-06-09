# Wave 1 / T8 — global-CLAUDE.md governance lock (built, not yet armed)

**Status:** ready to install. **Deliberately NOT activated by the autonomous build** —
arming a global hook + editing `~/.claude/settings.json` is a global-config change, and
this whole cycle exists *because* of an unsupervised global-config change. The CEO installs
and arms it (steps below). Until then, nothing in this file is live.

**CEO decision (2026-06-09): reach = EVERYWHERE (always-on), narrowed to the one file.**
Not span-execution-only. Rationale: the breach proved the narrow version leaves the hole
open the rest of the time. (See memory `span-cycle2-subdecisions.md`.)

## What it does

A `PreToolUse` hook that blocks any **agent** `Edit` / `Write` / `NotebookEdit` whose target
is the **global** `~/.claude/CLAUDE.md` — the file every project on the machine shares.
**Project-level `CLAUDE.md` files are not affected.** The block is unconditional for those
tools; the **user** opts in by setting an env var the agent cannot set.

### Why this design (and not "verify the user named the file")

The harness already uses a *name-the-artifact* standard for destructive actions, enforced by
its permission classifier — which can see the conversation. **A hook cannot see the
conversation**; it only sees the tool-call JSON. So a hook cannot verify "the user named
this file." The mechanically-honest equivalent is: block the agent-tool writes, and let the
user authorize via `export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1` in their own shell. The user
setting that variable **is** the conscious authorization — and the agent provably cannot do
it. This mirrors the existing `block-cross-worktree-edit.sh` override pattern
(`CLAUDE_CROSS_WORKTREE_OVERRIDE=1`), which the toolkit already trusts.

It composes with `block-cross-worktree-edit.sh`: that hook *allows* all `~/.claude/` writes
(by design); this one re-blocks the single global `CLAUDE.md`. Either hook returning exit 2
blocks the write.

## Threat model & limitations (read before trusting it)

This hook is a **guardrail against the observed failure** — a well-meaning agent that, mid-
routing, uses `Edit`/`Write`/`NotebookEdit` to "graduate a convention" into the global
config without the user knowing. It is **not an adversarial sandbox.** Span's safety model is
honesty-based throughout (the Stop gate's step-marks are likewise unverifiable by design);
this hook fits that model — it removes the *accidental/momentum* path and raises the cost of
the rest. Specifically:

- **Bash writes are NOT intercepted.** The hook fires only on `Edit`/`Write`/`NotebookEdit`
  (same limitation as `block-cross-worktree-edit.sh`). `echo >> ~/.claude/CLAUDE.md` from the
  Bash tool would not be caught. Mitigation is non-mechanical: a shell write to the global
  config is conspicuous and outside any normal routing flow, and the routing instructions
  (span-start step 5, the reference files) now tell the agent never to write that file.
- **Not self-protecting against a determined agent.** An agent could disable the hook by
  editing `~/.claude/settings.json`, the hook script, or a shell startup file. Full
  protection would need OS-level immutability (root-owned files / `chflags uchg`), which is
  out of scope here. The hook deters the casual path; it does not stop an adversary actively
  trying to defeat it.
- **The override is shell-scoped and indefinite once exported.** `export
  CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1` authorizes every subsequent agent edit in that shell
  until unset — it is not one-shot. **Unset it (`unset CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT`)
  after the intended edit.** A one-shot/expiring authorization is a possible future
  refinement.

In short: it closes the **dominant, accidental** breach vector cleanly and admits the
residual ones honestly, rather than claiming an airtight guarantee it can't provide.

## The hook script

Install to `~/Developer/tooling/claude-toolkit/hooks/block-global-claudemd-edit.sh`
(`chmod +x`). Requires `jq` (the toolkit's other hooks already do). On a branch in
claude-toolkit, via its normal PR workflow.

```bash
#!/usr/bin/env bash
# block-global-claudemd-edit.sh — Claude Code PreToolUse hook for Edit/Write/NotebookEdit
#
# Blocks any agent write (via those tools) to the GLOBAL ~/.claude/CLAUDE.md — every
# project's shared config. Project-level CLAUDE.md files are NOT affected.
#
# Why: an agent that edits the global CLAUDE.md (even well-meaning — "route this convention
# to global") silently changes every other project's behavior. That happened (span
# dev-feedback 2026-06-06, the EXCEPTIONAL governance breach). A hook can't see the
# conversation, so it can't enforce the harness's name-the-artifact standard; instead it
# blocks the agent-tool path unless the USER opts in via an env var the agent cannot set.
#
# Scope & limits: fires only on Edit/Write/NotebookEdit (NOT Bash); not self-protecting
# against a determined agent; the override is shell-scoped. See the doc's threat model.
#
# Reads Claude Code tool JSON on stdin. Exit 0 = allow. Exit 2 = block (stderr shown).
# Override (USER ONLY): export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1 ; agents must NOT.

set -u

INPUT="$(cat || true)"
[ -z "$INPUT" ] && exit 0

# User-only override.
[ "${CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT:-0}" = "1" ] && exit 0

GLOBAL_MD="$HOME/.claude/CLAUDE.md"

# Extract the target path. Edit/Write use .tool_input.file_path; NotebookEdit uses
# .tool_input.notebook_path. Prefer jq; fall back to a string scan covering both fields.
if command -v jq >/dev/null 2>&1; then
  TARGET="$(printf '%s' "$INPUT" \
    | jq -r '.tool_input.file_path // .tool_input.notebook_path // empty' 2>/dev/null || true)"
else
  TARGET="$(printf '%s' "$INPUT" \
    | sed -n 's/.*"\(file_path\|notebook_path\)"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\2/p' \
    | head -n1)"
fi
[ -z "$TARGET" ] && exit 0

# Expand a leading ~ if the caller used one.
case "$TARGET" in "~/"*) TARGET="$HOME/${TARGET#\~/}" ;; "~") TARGET="$HOME" ;; esac

_block() {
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

  export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1     # and 'unset' it afterward

Agents must NOT set that variable themselves.
MSG
  exit 2
}

# (1) If the target already exists, compare by inode — this catches symlinks, hardlinks,
#     ./.. spellings, and case-insensitive-same-file (~/.claude/claude.md) in one test.
if [ -e "$TARGET" ] && [ -e "$GLOBAL_MD" ] && [ "$TARGET" -ef "$GLOBAL_MD" ]; then
  _block
fi

# (2) Target doesn't exist yet (e.g. Write creating a fresh global CLAUDE.md): compare
#     canonical paths, case-insensitively (default macOS FS is case-insensitive).
_canon() {  # abs real-path of parent + literal basename; target need not exist
  local p="$1" d b
  d="$(dirname "$p")"; b="$(basename "$p")"
  if [ -d "$d" ]; then printf '%s/%s\n' "$(cd "$d" 2>/dev/null && pwd -P)" "$b"
  else printf '%s\n' "$p"; fi
}
_tc="$(printf '%s' "$(_canon "$TARGET")"   | tr '[:upper:]' '[:lower:]')"
_gc="$(printf '%s' "$(_canon "$GLOBAL_MD")" | tr '[:upper:]' '[:lower:]')"
[ "$_tc" = "$_gc" ] && _block

exit 0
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

3. Smoke-test (all three cases):
   - Ask an agent to append a comment to `~/.claude/CLAUDE.md` via Edit/Write → **blocked**.
   - Try the lowercase `~/.claude/claude.md` and a `./CLAUDE.md` from `~/.claude` → **blocked**
     (inode/case match).
   - `export CLAUDE_ALLOW_GLOBAL_CLAUDEMD_EDIT=1`, retry → **allowed**; then `unset` it.
   - Edit a *project* `CLAUDE.md` → **allowed** (unaffected).
   - (Known gap, by design: `echo >> ~/.claude/CLAUDE.md` via Bash is **not** blocked — see
     the threat model.)

## Related: the global section removal (also CEO-at-merge)

Wave 1a moved the "Complete-then-ask" content **into** `span-start` step 5 (span-specific,
reworded to the handoff-boundary danger). The matching half — **removing** the provisional
"Complete-then-ask" section from the global `~/.claude/CLAUDE.md` — is the one global edit
the autonomous build intentionally left for the CEO (same reason as above). Remove the
section spanning the `# Complete-then-ask — never leave the user in an unsafe position`
heading through the end of its `(Jonathan, 2026-06-06, …)` paragraph. Its content now lives
in `span-start/SKILL.md` step 5; nothing is lost.
