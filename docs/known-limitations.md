# Known limitations

Honest bounds on what span does and does not defend. Span's whole premise is that a
stale or over-claimed marker misleads worse than a missing one — so its own limits are
documented rather than papered over.

## Trust model: single-user, single-machine

Span assumes **one trusted operator on one machine.** Its state, leases, receipts,
measurement history, and audit artifacts live under `~/.claude/` and are created
`chmod 600` (dirs `700`), but that protects against other local users, not against an
attacker who already controls your `~/.claude/` or your shell — at that point the
attacker owns the handoff regardless of span. Span is not a multi-tenant or
adversarial-collaborator system; the read-only allowlists and consistency writers raise
the floor against accident and drift, not against a privileged local adversary. (Span
ships **no in-line acceptance-enforcement** — see the two sections below.)

## Cross-worktree handoffs (GH #9 — OUT of 1.0, documented mitigation)

**Decided OUT of 1.0** (CEO, 2026-07-12): worktree-aware handoffs ship as a documented
limitation, not a fix. GH #9 stays open, milestone post-1.0 — this documents a mitigated
symptom, not a closed issue. The six points that matter:

1. **Cross-worktree handoff read/write keying is inconsistent** — do not run
   `/span-start` from a non-main worktree without the explicit-write workaround below.
2. **Single- / main-worktree operation is unaffected.** The common case is *safe*, not
   merely less risky — cwd-slug equals projected-slug equals the canonical store.
3. **Workaround if a worktree run is unavoidable:** write the handoff body explicitly to
   the canonical **main-slug** memory dir; receivers check the worktree slug dir first
   if a handoff goes missing.
4. **The defect surface is asymmetric:** cross-worktree *read* works (the harness
   projects the main worktree's memory for any worktree session); *write* is what
   fragments — `span-start` writes keyed to slugified-cwd, which from a non-main worktree
   lands where no receiver ever looks. Confirmed live once (an `secondary-project`
   worktree received the wrong repo's handoff).
5. **After a worktree merge, `git -C <main-repo> pull`** — the skill-install symlink
   targets the main worktree's tree; worktree merges do not auto-update it.
6. **F1 (the keying split) remains the open root cause.** The harness keys project
   memory by slugified cwd path, not by git identity; a real fix (anchor the handoff
   store to git identity) wants its own design cycle, not a rider on this release.

## Memory-projection is observed, not contractual (GEN-2)

The `MEMORY.md` auto-projection convention span relies on for the push-pointer, the 24KB
index gate, and the receiver's Layer A labeling is **observed behavior on Claude Code**,
with no external spec. Span now **probes it per-install** (a first-run sentinel +
transcript-arbitrated verdict in `~/.claude/span-state/harness-caps.json`) rather than
assuming it. Until a `native` verdict is recorded, the receiver labels MEMORY.md content
"projected-or-read (unverified on this install)" and the 24KB check runs advisory rather
than hard-failing. If projection is `absent`, span falls back to a marked pointer block
in the project `CLAUDE.md`. The residual: on an install span has not yet probed, the
epistemic labels are conservative by design, which is the safe direction.

## The Codex audit lane leaves the machine

The cross-model audit seam and the receiver's measurement pass send artifact files to
**OpenAI (Codex)** — content leaves your machine, and it bills your ChatGPT quota. Span
discloses the file count before every call and offers a **local Claude sub-agent
substitute** for users who decline. The sandboxing span can apply is `codex exec
-s read-only` plus a boundary preamble and a deterministic findings filter; it is
defense against a *steered reviewer*, not a guarantee about Codex's own behavior. A
schema-conformant finding can still steer interpretation — the preregistered escalation
(an isolated verifier that never sees raw finding text) fires only if an
`injection-shaped-finding` marker is ever observed in the field.

## The acceptance-flip tools are NOT a security boundary

Span's acceptance-flip tooling (`span-tool accept`, the two-phase
`pending → receiving → received` transaction) is a **convenience/consistency writer**,
not an enforcement mechanism. It moves the handoff body's `ACCEPTANCE:` line and the
MEMORY.md pointer's state field together atomically so the two never diverge, but it
takes the adjudicated battery counts as a free string and **cannot verify that the
adjudication actually happened**. A hostile handoff body, a compromised session, or a
receiver that simply free-types a clean count over a mismatched battery is **out of scope
for mechanical prevention in 0.6.0** — the honest count is the receiver's discipline,
backstopped only by the post-hoc RV monitor (which flags after the fact and never
blocks), the dual-seam audit, and the review cycle. Nothing in span blocks the flip
in-line.

## The enforcement layer (the "e" in the working "A1e" name) was pulled

0.6.0 was built under the working name "A1e," where the "e" was an install-gated
**enforcement** layer — hooks that would have blocked a receipt-less acceptance flip
(`span-accept-gate.sh`) and a turn-end mid-receive (`span-receive-stop-gate.sh`) in line.
**That layer was removed.** Three adversarial review rounds did not converge on a sound
design: the receipts and journals the hooks gated on were themselves **agent-writable
authority**, so the "gate" could be satisfied without the work behind it — a marker
substituted for the thing it was supposed to prove, which is the exact failure class span
exists to prevent. Shipping it would have been an enforcement *claim* without an
enforcement *guarantee*, which misleads worse than shipping no gate at all.

0.6.0 therefore ships as **A1**: sound helper tools + staleness prevention + the
review-debt governor + the post-hoc RV monitor, with **no in-line acceptance-enforcement**.
Enforcement is **deferred to a dedicated hardening effort** ([GH #38](https://github.com/zzyyfff/span/issues/38)) — not abandoned. That effort's
gate is a design that clears all three of: (1) an explicit **threat model** for the
handoff channel; (2) **capability separation** so receipts and journals are not
agent-writable authority (the writer of a receipt cannot be the party the receipt is
meant to bind); and (3) **fault injection** demonstrating the gate holds under a session
actively trying to forge or replay its way past it. Until a design clears that bar, span
makes no enforcement claim.

The one hook that ships, the pre-existing start-side `span-stop-gate.sh`, is unaffected:
it guards only against abandoning a mid-flight `/span-start` (a quiet, incomplete handoff
past its grace window), a narrow abandonment defense, not an acceptance-enforcement gate.
It is registered separately (see the README install section) and a repo must never write
your `~/.claude/settings.json`.

## Concurrency is advisory, not locked

The per-run lease files reduce how often a scan needs a fresh human no-live-spans word,
but they do not eliminate the race: a pre-flip session is invisible, a crashed session's
lease is stale-marked only after 2h, and the `--i-confirm-no-live-spans` override is an
audit trail, not proof of human origin (an agent can type it). A scan during a live span
still poisons rows; the skill-text NEVER-scan-during-a-live-span rule remains the real
enforcement.

## The staleness-prevention tools are a floor, not a ceiling

The reconstruction and lint tools catch the **instrument-derivable** portion of the
recorded staleness classes (git/gh/filesystem-visible changes, structured duplicate
values). They do **not** see conversation-only changes (verbal decisions), semantic
old-value forms a literal grep can't match, or prose-form fragile references. Those
remain the model's judgment job, backstopped by the dual-seam audit and the review cycle.
Every mechanism feeds the model evidence; adjudication stays a fallible judgment act.
