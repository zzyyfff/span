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
| # | When | Tool | Target | Result summary | Claim it supports |
|---|------|------|--------|----------------|-------------------|
| 1 | ~hr 0 | Read | path/to/file.md | full read, 200 lines | "I read the canonical doc" |
| 2 | ~hr 6 | Bash | `git status --short` | empty | "working tree clean" |

The **When** column matters because a check's freshness decays: "working tree clean" at
hr 0 says little about hr 6 if you edited in between. A claim resting on an early check
that later actions could have invalidated must be re-run, not carried forward on its
original row.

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

### Synthesized / derived (a conclusion, not a single observation)
| Conclusion | Derived from (the facts under it) | Confidence |
|---|---|---|
| "the queue is the cycle-2 set minus this run" | rows 3–5 (build stamps) + the plan's count | medium — arithmetic, not a single read |
```

Rules:

- Every claim in your debrief or orientation report appears in exactly one section.
- A claim you can't place in "Tool calls" is **inherited**, **harness-projected**,
  **not-checked**, or **synthesized/derived** — say which. A *synthesized* conclusion is
  built by combining several session facts and traces to no single tool call; it is not
  inherited (you derived it now) nor directly observed (no one call shows it). Naming it
  honestly stops a reasoned inference from masquerading as a direct observation.
- Empty sections stay in the ledger, marked empty — an empty "Inheritances" section is
  a claim too, and the audit will test it.
- Dates on everything inherited: "unknown" is an honest value; a blank is not.
