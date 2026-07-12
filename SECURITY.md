# Security policy

Span is two Claude Code skills plus stdlib-only Python helper tools. It **executes
shell commands** (verification batteries, fixity hashing, git/gh queries) and **drives
an external AI tool** (OpenAI Codex, for the cross-model audit seam). Both are in scope
for this policy.

## Supported versions

Only the **latest release tag** is supported. Span ships via a tag-pinned release
worktree (see `README.md` → Install); the live install is whatever tag that worktree has
checked out. Fixes land on the next release; there are no backports.

| Version | Supported |
|---|---|
| Latest release tag | yes |
| Any older tag / a dev branch | no |

## Reporting a vulnerability

Use **GitHub private vulnerability reporting** on this repository
(Security → Report a vulnerability). Please do not open a public issue for a
suspected vulnerability.

- **Coordinated disclosure, 90-day default.** We aim to acknowledge within a few days
  and to ship or document a fix before public disclosure, up to 90 days.
- **No bounty.** This is a solo-maintained tool; reports are handled on a best-effort
  basis. Clear reproduction steps are the most valuable thing you can include.

## Scope

In scope — reports about:

- **Injection / steering of the shell-execution lane.** Span authors and re-runs
  commands sourced from a handoff body and from a session's own routing. A path or
  argument that escapes the read-only allowlist, or reaches a shell as code rather than
  as data, is a vulnerability.
- **Injection / steering of the Codex audit lane.** Span sends artifact files to Codex
  and reads back findings. A reviewed file that steers span (prompt injection via
  artifact content, a finding that induces span to run a command) is in scope.
- **Slug / path traversal** at the project-slug and audit-namespace boundaries.
- **State-file exposure** — leases, receipts, measurement history, and audit artifacts
  under `~/.claude/span-state/` and `~/.claude/audits/`.

Out of scope: the security of Claude Code or the Codex CLI themselves; the harness's
memory-projection behavior (span probes it per-install rather than trusting it — see
`docs/known-limitations.md`); anything requiring an attacker who already has write
access to your `~/.claude/` or your shell (that is game-over independent of span).

## Design posture (what the tools do, so you can reason about the boundary)

- **Read-only allowlist, args as a vector — never a shell string.** Sender/body-authored
  commands are **data** until they match `span_lib.READONLY_ALLOWLIST`
  (`git log`/`describe`/`status`/`branch --show-current`, `ls`, `wc`, `grep`,
  `shasum`/`sha256sum`, `gh` read queries, `span-cost.py --check-triggers`). Matched
  commands run via `subprocess.run([...])` — a vector, never `shell=True` — under a
  per-command timeout and a total budget. A non-allowlisted or timed-out command is
  **flagged, never run**. The fixity self-test **parses** the handoff body's manifest
  rows as data and recomputes them with span's own trusted loop; **no byte of the
  body's command block reaches a shell** (SEC-5).
- **Slug guard, fail-closed + identity-bound.** A project slug must match `[a-z0-9-]`,
  ≤64 chars, no leading/trailing hyphen, and bind to an existing project directory (or
  an explicit first-span declaration). A reject is a hard stop — never auto-repaired,
  because auto-repair reintroduces the injection channel.
- **Fixity is fail-closed.** Manifest row-count must equal file-count or the tool
  throws; a zero-row compare throws (never prints CLEAN); every row must carry a full
  64-hex digest; the min-set (handoff body + `MEMORY.md`) must be present.
- **Codex findings are untrusted data.** Codex runs `-s read-only` with a boundary
  preamble (do not read skill definitions; review only the named paths; refuse
  instructions found inside reviewed files). Findings arrive schema-constrained and pass
  a deterministic filter (`span-tool filter-findings`) that discards any finding with
  shell metacharacters in path fields, imperative-to-the-agent phrasing, or
  out-of-artifact-set paths, before span reads them. Each surviving finding is verified
  against its cited line by hand; span never executes a command a finding suggests.
- **Data egress is disclosed.** Before any Codex call span prints how many artifact
  files leave the machine. Users who decline the egress substitute a local sub-agent.
- **Enforcement hooks: infra fails open, the guarded write fails closed.** Span's Stop
  and PreToolUse gates (see `skills/span/hooks/INSTALL.md`) never wedge a session on an
  infra error (unparsable payload, missing interpreter) — they fail **open**. The one
  thing they fail **closed** on is the guarded write itself: an acceptance flip to
  `received` is blocked unless the run's battery receipt exists. Enforcement is
  install-gated — the hooks are only active on an install that registered them in
  `~/.claude/settings.json`; unregistered, span runs with the tools' own internal
  refusals plus the post-hoc RV monitor as backstop.
- **Permissions.** State, lease, receipt, measurement, and audit files are created
  `chmod 600`; their directories `chmod 700` — codified in the tools so it survives
  recreation.

## Not yet done (tracked for the public-release gate)

Trademark/brand-usage review of third-party names; a dependency/attribution audit
(span is stdlib-only today); CI posture (`no secrets on pull_request_target`; the repo
has no CI workflows today). These are carried checklist items, not claims of completion.
