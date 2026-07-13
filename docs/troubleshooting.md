# Troubleshooting & FAQ

Practical answers for install and first-run problems. Architecture questions →
[`PLAN.md`](PLAN.md); honest bounds → [`known-limitations.md`](known-limitations.md).

## What version am I actually running?

```bash
git -C "$(readlink -f ~/.claude/skills/span)" describe --tags
```

This resolves the skill symlink to the release worktree and prints the checked-out
tag. If it prints a tag plus a suffix (e.g. `v0.5.0-2-gabc1234`), you are on a
non-release commit — normal only during a maintainer's dev-build window. **Merging is
not shipping** in this repo: what's on `main` is not what runs until a release tag is
checked out in the release worktree.

## The skills don't show up in Claude Code

The install creates three symlinks (see README "Install"):

- `~/.claude/skills/span` → `<span-release>/skills/span`
- `~/.claude/skills/span-start/SKILL.md` → through the link above
- `~/.claude/skills/span-receive/SKILL.md` → through the link above

Check each resolves: `readlink -f ~/.claude/skills/span-start/SKILL.md` must print a
real file path inside the release worktree. A dangling link usually means the
worktree was moved or the tag checkout never happened.

## `SPAN-REVIEW-DEBT: CONFIG-ERROR — …`

The review-debt governor found an **explicit override it cannot use** —
`SPAN_DEV_FEEDBACK_DIR` (or `--feedback-dir`) is set but points to a missing
directory, is a relative path, contains a literal `~`, or contains control
characters. This is deliberate fail-loud behavior (GH #41): a mistyped override must
not silently fall back and count the wrong queue. Fix the value — it must be an
absolute path to an existing directory — or unset it.

## `SPAN-REVIEW-DEBT: NOMINAL (no feedback dir — not a maintainer machine)`

Normal and healthy on a non-contributor install. The governor tracks the
*maintainer's* feedback-review debt; without a feedback queue there is nothing to
govern.

## The suite fails / how do I run the tests?

```bash
bash tools/run_tests.sh   # expect: SUITE GREEN — <N> assertions across all present suites
```

Requirements are Python 3 (standard library only) and `git`. If a specific suite
fails on your platform, that's a portability finding we want — open an issue with
the failing assertion line (each prints `FAIL: <description>` with the observed
value).

## Upgrading (and rolling back)

Both are the same one-command mechanism — check out a different tag in the release
worktree:

```bash
git -C ../span-release fetch --tags && git -C ../span-release checkout v<X.Y.Z>
```

Nothing else changes; the symlinks keep pointing at the worktree.

## Does span require the OpenAI Codex CLI?

No — codex is **optional but recommended**. The audit steps that use it
(`span-start`'s dual-seam audit, `span-receive`'s measurement pass) offer a
fresh-context Claude sub-agent substitute when `codex` is absent, and the skill text
requires an evidenced reason only when *skipping* the measurement outright. Note the
disclosure in README/SECURITY.md: the codex lane sends artifact files to OpenAI.

## Which Claude Code versions work?

span is developed and validated against current Claude Code on macOS (zsh). It relies
on: the skills directory convention (`~/.claude/skills/`), Stop-hook support in
`settings.json`, session transcripts as JSONL under `~/.claude/projects/<slug>/`
(read by `span-cost.py`), and the per-project auto-memory directory
(`.../memory/MEMORY.md`) for handoff pointers. On installs where a convention is
absent, skill steps degrade to their documented manual form and the memory-layer
fallback in the skill text applies — but transcript-based measurement requires the
JSONL layout. There is no pinned minimum version; if one of these conventions is
missing on a current Claude Code, please open an issue.

## A copied (non-git) install prints "unavailable" / degrades

By design. The skills call tools from the *resolved install dir*; a copied install
without `tools/` or without git still runs — each mechanized step falls back to its
manual form, and version verification prints `unknown`. You lose instruments, not
correctness.
