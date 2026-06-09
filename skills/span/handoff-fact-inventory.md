# Fact-type inventory — shipped reference

The 15-category inventory of WHAT to consider recording before a context transition.
`/span-start` step 1 walks every category for the session's material facts. This is
the **inventory** (what to consider), not the **destination** (routing is a per-fact
decision): the *typically lives* hint per category is an example to help you think,
not default routing. The same category can route to different stores for different
facts in the same session.

## The sweep (procedure)

1. **Enumerate** — walk every category below; list what this session produced in each.
2. **Route each fact to a durable home.** For each fact decide both:
   - **Which store?** Project memory, project CLAUDE.md, GH issues, handoff body, or any
     project-specific store this project has — and **global `~/.claude/CLAUDE.md` ONLY
     when the user names that file in their own words** (it is every project's config; an
     unconsented write to it is a governance breach — see T8). Never auto-route a fact to
     the global file because a category hint below mentions it.
   - **Which layer?** Always-loaded (memory pointer, CLAUDE.md) for
     must-know-before-acting facts; deliberate-read (file body, issue body) for
     useful-when-relevant facts. A pointer in the always-loaded layer to a body in the
     deliberate-read layer is the canonical pattern: pointer pushes, body pulls.
   If a fact is only in chat/context, it does NOT survive — move it.
3. **De-stale** — re-read the docs the next instance reads first and fix anything this
   session contradicted (see `/span-start` step 2).
4. **Map it** — leave a pointer index so the record is navigable.
5. **Verify, don't assume** — confirm the state you're recording with commands, not
   from memory.

## The 15 categories

1. **Current state — where things stand.** Done, in-flight, merged, deployed, open.
   The "you are here." *Typically lives:* handoff body + a memory pointer if the state
   matters cross-session.
2. **Environment & infrastructure facts.** Worktrees (paths, branches, active, stale
   refs), repos (names, visibility), hosting, accounts, secrets *locations* (never the
   secrets). The can't-be-rederived facts. Include **dated environment quirks**
   observed this session — tool failures, transient breakage, permission oddities —
   recorded as a dated observation with the workaround attached ("possibly transient;
   on <date>, X failed; prefer Y"). Three lines in a body have saved a future
   reviewer run. *Typically lives:* project CLAUDE.md or project memory for durable
   facts; the handoff body for dated quirks; verify with commands at handoff time.
3. **Process / workflow mechanics & gotchas.** How work flows here + the traps: merge
   method, hook false-positives, cwd quirks, build commands, "never do X."
   *Typically lives:* project CLAUDE.md for routine flow; project memory for gotchas.
4. **Decisions made — WITH rationale.** Settled choices and WHY, so they aren't
   relitigated or accidentally reversed. Explicitly separate DECIDED from UNDECIDED.
   *Typically lives:* project memory + handoff body for in-flight context.
5. **Open / undecided questions.** What is deliberately NOT decided — so the next
   instance asks instead of guessing. *Typically lives:* handoff body + issues.
6. **Active risks / unresolved issues.** Live-but-broken, exposed, or dangerous, with
   severity + status + planned fix. *Typically lives:* issues + a body pointer for the
   urgent ones.
7. **Philosophy / values / standards.** Principles that govern behavior across tasks.
   *Typically lives:* project CLAUDE.md (scoped); a cross-project principle belongs in
   global `~/.claude/CLAUDE.md` ONLY when the user names that file — never auto-written.
8. **User directives / preferences / working style.** How the user wants to be worked
   with; explicit asks; corrections given. *Typically lives:* project memory entries
   (the user's own memory system — NOT span feedback files; span writes no feedback
   files in user mode); a genuinely cross-project preference goes to global
   `~/.claude/CLAUDE.md` ONLY when the user names that file — never auto-written.
9. **Plans — near-term + future.** The immediate next task (resumable cold), the
   roadmap, deferred items and where they're filed. *Typically lives:* handoff body
   (near-term) + issues (roadmap).
10. **Pending actions / dependencies.** What's blocked on the user or an external
    step; what you committed to do next. *Typically lives:* handoff body + issues.
11. **Where everything lives — the index/map.** Pointers to the canonical docs +
    memory so the record is navigable. *Typically lives:* handoff body + memory index.
12. **Corrections / mistakes + lessons.** Errors made this session and the corrective
    learning — honestly. *Typically lives:* project memory entries (the user's own
    memory system); a cross-project lesson goes to global `~/.claude/CLAUDE.md` ONLY when
    the user names that file — never auto-written.
13. **Terminology / definitions.** Words with special local meaning. *Typically
    lives:* project CLAUDE.md or project memory.
14. **Verification status — tested vs assumed.** Confirmed working (live-verified) vs
    merely believed. **Date every verification:** "verified @ <commit> on <date>." A
    bare "verified" launders a prior-session check into a fresh-sounding claim. Relay
    an inherited "verified" only marked as inherited. *Typically lives:* handoff body,
    with dated provenance per claim.
15. **Staleness flags.** Known-inaccurate artifacts + which source overrides them, so
    a reader who opens a stale doc directly is warned. *Typically lives:* memory
    pointer + a ⚠️ banner (with trigger field) on the stale doc itself.

## Fields on routed facts (not new store categories)

These are **fields** you attach to a routed fact, not new categories — the 15 categories
above are the inventory; these annotate how a given fact must be handled.

- **Canonical override + trigger.** When a fact says "X is stale until rewritten,"
  carry which durable source overrides it AND a trigger for when the real fix must
  land (date, condition, or tracked issue). Without a trigger, "deferred" is
  abandonment.
- **Severity / calibration.** When a fact carries stakes the bare decision doesn't
  convey, add severity as a field — the store carries the decision; the field carries
  how much care to bring.
- **Consent / authorization grade.** When a fact records a *grant* (the user approved a
  destructive / remote / global action), carry: **who authored it** (user-typed /
  machine-suggested-then-accepted / option-selected — only user-authored grants
  authorize high-stakes actions), **world-fact vs instance-fact** (a hook's exit code is
  an instance-fact and can NEVER stand in for consent — failure mode 23), **scope** (what
  it does and does NOT cover), and **consumed-or-not**. The grant must name the exact
  artifact (the harness's name-the-artifact standard). Full typed-ledger form: Wave 3.
- **Dormancy / staleness clock.** When a fact is inherited from a prior handoff, carry
  the **age of that handoff**. Older than a few days, an inherited load-bearing claim is
  default-suspect — probe it this session rather than relay it (a 21-day-dormant
  inherited claim had silently rotted). This is the **age** axis — distinct from the
  relay-count axis of failure mode 21 (a claim can rot by sitting, not only by relaying).
- **Concurrency / other live agents.** When other sessions may be active in the same
  project/worktree, note it — it bears on shared-gate ownership (failure mode 26) and on
  whether a filename or state file can collide. Absence of concurrency is itself a fact
  worth stating when a downstream step assumes exclusivity.

## Final self-check (before allowing the transition)

- [ ] Every category considered; anything significant moved out of context into a file.
- [ ] Each material fact has an explicit routing decision — store and layer chosen
      deliberately, not defaulted into the handoff body.
- [ ] Marker-vs-work pass run: every load-bearing claim has evidence attached, or is
      downgraded to honest abstention.
- [ ] First-read docs accurate and de-staled — including inherited banners.
- [ ] No action-induced staleness from this session's own later actions.
- [ ] State VERIFIED by command, and every "verified" carries time + source.
- [ ] Open risks and pending user-dependencies explicitly flagged, not buried.
- [ ] Deferred work carries a trigger.
- [ ] A navigable index points to where each thing lives.
- [ ] Authority refreshed before cross-model review (`git fetch --prune` or the
      project's equivalent).
