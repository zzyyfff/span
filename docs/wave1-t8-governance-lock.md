# T8 — global-config governance (ask-permission, not always-block)

**The defense against the global-config breach is ask-permission, per edit.** When an agent
needs to edit a sensitive global file (chiefly `~/.claude/CLAUDE.md`), it **asks the human for
permission first** — naming the exact file, with a clear reversible/appropriate framing (the
`AskUserQuestion` interface is ideal) — and the human grants per-case. The harness's permission
gate already prevents *silent* global edits; this is the discipline layered on top: surface the
edit, get the grant, then execute.

**This supersedes the original Wave-1 design** (an always-on `PreToolUse` hook that hard-blocked
every agent edit to `~/.claude/CLAUDE.md` unless a user-set env var overrode it).

## Why the always-block hook was rejected (CEO, 2026-06-09)

> *"If you're asking if edits should unilaterally always be blocked, then I can't agree to that.
> What we are doing right now is an example of a time when an edit is OK. I'm giving my explicit
> permission via these questions."*

- **Edits to global config are sometimes correct** — e.g. removing the duplicated
  "Complete-then-ask" section (done 2026-06-09 with explicit permission). A block-by-default
  mechanism treats every legitimate edit as an exception and inverts the default.
- **A `PreToolUse` hook can only allow or deny — it can never *ask*.** So it is the wrong tool
  for an ask-permission model. The right tool is the permission/question interface plus the
  agent's discipline to use it.
- The editing is **the agent's job**, not the human's; the human's role is to grant or withhold
  permission, not to perform edits. (Dev-feedback memories `feedback-ceo-decisions-not-engineering`,
  `feedback-ask-permission-not-unilateral-block`.)

The rejected hook script (`block-global-claudemd-edit.sh`) is preserved in this file's git
history (PR #10) if a future, narrower mechanical backstop is ever wanted — but it is **not
installed**, and "always block" is not the model.

## What an agent must do (the live rule)

1. **Never edit a global config file silently.** Before any edit to `~/.claude/CLAUDE.md` (or
   another shared global file), **ask** — name the file, say what changes and why, note whether
   it's reversible. Use `AskUserQuestion` so the grant is one clear action.
2. **Route project conventions to the project's own store**, not the global file — only a
   genuinely cross-project change belongs in `~/.claude/CLAUDE.md`, and only with a per-edit grant.
3. The 2026-06-06 breach (an agent editing global config unilaterally while "routing a
   convention") is prevented by step 1: the breach was the *absence of the ask*, and the harness
   gate now denies the silent path regardless.

This sits with the "Unstated convention violation" failure mode (14) and the consent-flattening
mode (23) — both close on *ask first, grant per-case*.
