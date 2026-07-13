# Troubleshooting & FAQ

Practical answers for install and first-run problems. Architecture questions →
[`PLAN.md`](PLAN.md); honest bounds → [`known-limitations.md`](known-limitations.md).

## What version am I actually running?

```bash
_S="$(readlink -f ~/.claude/skills/span)" && git -C "$_S" describe --tags --dirty --always
```

This resolves the skill symlink to the release worktree and prints the checked-out
tag (`--dirty` flags locally modified files in the live copy; the guard stops the
command from running against your current directory if the symlink doesn't resolve). If it prints a tag plus a suffix (e.g. `v0.5.0-2-gabc1234`), you are on a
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

Usually the review-debt governor found an **explicit override it cannot use** —
`SPAN_DEV_FEEDBACK_DIR` (or `--feedback-dir`) is set but points to a missing
directory, is not an absolute path as written (a literal unexpanded `~/...` counts as
non-absolute), or contains control characters. The same prefix also covers an
existing-but-unreadable directory (permissions). This is deliberate fail-loud
behavior (GH #41): a mistyped override must not silently fall back and count the
wrong queue. Fix the value — an absolute path to an existing readable directory — or
unset it.

## `SPAN-REVIEW-DEBT: NOMINAL (no feedback dir — not a maintainer machine)`

Normal and healthy on a non-contributor install. The governor tracks the
*maintainer's* feedback-review debt; without a feedback queue there is nothing to
govern.

## The suite fails / how do I run the tests?

```bash
bash tools/run_tests.sh   # expect: SUITE GREEN — <N> assertions across all present suites
```

Requirements are Python ≥ 3.9 (standard library only), `bash` for the runner, and
`git`. If a specific suite fails on your platform, that's a portability finding we
want — open an issue with the failing `FAIL: <description>` line (many, though not
all, also print the observed value).

## Upgrading (and rolling back)

Both are the same one-command mechanism — check out a different tag in the release
worktree. From anywhere (deriving the worktree from the installed symlink):

```bash
_R="$(readlink -f ~/.claude/skills/span)/../.." && git -C "$_R" fetch --tags && git -C "$_R" checkout v<X.Y.Z>
```

(Equivalent to `git -C ../span-release …` from the dev clone.) Nothing else changes;
the symlinks keep pointing at the worktree.

## Does span require the OpenAI Codex CLI?

No — codex is **optional but recommended**. The audit steps that use it
(`span-start`'s dual-seam audit, `span-receive`'s measurement pass) offer a
fresh-context Claude sub-agent substitute when `codex` is absent; the skill text
requires a recorded, evidenced reason for substituting as well as for skipping
outright. Note the
disclosure in README/SECURITY.md: the codex lane sends artifact files to OpenAI.

## Which Claude Code versions work?

span is developed and validated against Claude Code as current at each release date
(v0.6.0: July 2026), on macOS with zsh. There is no pinned minimum version; instead
span relies on a small set of harness conventions: the skills directory convention (`~/.claude/skills/`), Stop-hook support in
`settings.json`, session transcripts as JSONL under `~/.claude/projects/<slug>/`
(read by `span-cost.py`), and the per-project auto-memory directory
(`.../memory/MEMORY.md`) for handoff pointers. On installs where a convention is
absent, most skill steps degrade to their documented manual form and the
memory-layer fallback in the skill text applies — but transcript-based measurement
requires the JSONL layout. If one of these conventions is missing on a current
Claude Code, please open an issue.

## A copied (non-git) install prints "unavailable" / degrades

Largely by design, with honest limits. The skills call tools from the *resolved
install dir*; on a copied install without `tools/` or without git, most mechanized
steps fall back to their documented manual forms and version verification prints
`unknown`. But the degradation is not total — a few steps are tool-shaped end to end
(and the manual acceptance flip is not atomic like `span-tool accept` is), so expect
a noisier, more manual, less-instrumented run. The git + release-worktree install in
the README is the supported path; treat a copied install as a preview.
