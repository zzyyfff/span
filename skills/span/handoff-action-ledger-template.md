# Action ledger — shipped template

A **self-reconstructed** structured record of what you actually did, mapped to the
claims you're making. Reconstructed from session memory — honest, not mechanical.
Used by `/span-start` step 4 (sender) and `/span-receive` step 4 (receiver).

**What it accomplishes:** a stronger forcing function than auditing your own mental
model — checking the report against a ledger of tool calls surfaces inheritances the
in-prompt "did I verify that?" pass misses. **What it does not:** prevent fabricated
rows. Its checks are downstream: the receiver's categorial probe tests the sender's
claims next session, and contributor-side aggregation catches always-empty sections
across runs.

```markdown
## Action ledger — <command> — <date> — <source>

### Tool calls (in order, reconstructed from session memory)
| # | Tool | Target | Result summary | Claim it supports |
|---|------|--------|----------------|-------------------|
| 1 | Read | path/to/file.md | full read, 200 lines | "I read the canonical doc" |
| 2 | Bash | `git status --short` | empty | "working tree clean" |

### Inheritances (not verified this session)
| Claim | Source | Last verified by | Last verified when |
|---|---|---|---|
| "No /api on main" | project memory | prior session | unknown |

### Harness-projected (system-context injection, not a Read this session)
| Source | What I'm citing it for |
|---|---|
| global ~/.claude/CLAUDE.md | epistemic-integrity rules |

### Not checked (with rationale)
| Item | Why not | Whether it matters |
|---|---|---|
| ~/.claude/audits/ | did not affect orientation | low |
```

Rules:

- Every claim in your debrief or orientation report appears in exactly one section.
- A claim you can't place in "Tool calls" is inherited, harness-projected, or
  not-checked — say which. There is no fifth bucket.
- Empty sections stay in the ledger, marked empty — an empty "Inheritances" section is
  a claim too, and the audit will test it.
- Dates on everything inherited: "unknown" is an honest value; a blank is not.
