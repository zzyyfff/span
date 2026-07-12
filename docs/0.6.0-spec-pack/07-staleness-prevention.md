# 07 — Staleness PREVENTION (rate reduction upstream of detection) — v2, cross-examined

**Provenance:** CEO directive 2026-07-12 ("It would be better to prevent the staleness
than it would be to rely on repairing... bring down the staleness rate"), ratified same
day AFTER a CEO load/scope design review that imposed two binding constraints:
(1) **no ongoing process outside span windows** — everything here is deterministic
non-AI code or a writer-side convention line; an always-on discipline was explicitly
rejected (see Deferred); (2) **reconcile with the trim goal** — total prose delta is
3 convention lines, priced by the trim governor like any other line.
**v2 same day:** cross-model adversarial pass (codex/gpt-5.5 xhigh) returned 16
findings (7 HIGH); ALL applied in place, tagged `[F n]`; raw findings preserved at
`~/.claude/audits/span/0.6.0-design-20260711/codex-spec07-crossexam-findings-20260712.txt`.
**Evidence basis:** root-cause analysis over the 78 recorded staleness markers
(`~/.claude/audits/span/mechanization-investigation-20260711/phase3a-staleness-rootcause.md`,
ids listed per mechanism there): action-induced / missed-write-time-sweep 31%,
copy-divergence 28%, mutable-coordinate refs 10%, naked present tense 9%,
capture-vs-seal drift 6%. **Recorded-only caveat (CEO, binding):** all shares are
floors over the caught-and-recorded corpus; zero recorded never means never happened.

**Relationship to spec 02:** 02 is the CONTINGENT detection net (index lint, builds on
recurrence); 07 is unconditional upstream prevention. They compose — 07 should reduce
02's trigger likelihood; 02's build constraints 1–6 bind every mechanism here too
(no new model passes; cost ledger; bounded scope; pointer-not-copy stays architecture;
24KB MEMORY.md gate; cross-model adversarial review of built mechanisms).

**Build trigger:** 0.6.0 batch.

**The durable-store inventory is defined ONCE [F5]:** the store list is the same set
span-start step 2 already sweeps, declared in ONE machine-readable place (the tool's
config), with named exclusions: `dev-feedback/` (raw, local-only), `*/reviewed/`,
`phase*-data/` raw dumps, and any path marked historical/archive. Every mechanism
below that says "durable stores" means THIS inventory — no builder improvisation.

## PREV-1 — `tools/span-changes.py`: deterministic session-change reconstruction
*(targets action-induced staleness, 31% — the largest recorded class)*

The class is born in the gap between "the session changed the world" and "the sweep,
hours later, from recall." Most such changes are already recorded deterministically for
free. At span-start step 2, BEFORE the de-stale pass, a non-AI script reconstructs them:

- **git:** commits / merges / tags / branch create+delete on the repo(s) touched this
  session (bounded by a session-start ref or timestamp).
- **gh:** PR/issue state deltas for the union of [F1]: (a) PRs/issues named in the
  durable stores, AND (b) PRs/issues in the session-touched repo(s) updated within the
  session window (`--search "updated:>=<session-start>"`) — so entities FIRST CREATED
  this session are seen, not just pre-named ones. Still bounded: session repos ×
  session window; no unconditional world-walks (02 constraint 3).
- **filesystem:** files modified in the session window under the durable stores.

**Three-state output, fail-loud [F2]:** `CHANGES` (list follows) / `NO-CHANGES` (all
instruments queried successfully, none reported deltas) / `INSPECTION-FAILED:
<instrument>: <error>` (gh auth/rate-limit, missing start ref, etc.) — nonzero exit.
"Could not look" is NEVER rendered as "nothing changed."

For each change, emit the entity with OLD value → NEW value, then mechanically grep
the durable-store inventory for the **OLD value**, with known-form normalization
[F3]: shas grepped in both short and full form; PR/issue refs in `#N` and bare-N
forms. Semantic synonyms (e.g. a status described in prose) are a stated residual —
the grep is a floor, not a ceiling.
`CHANGE: <entity> <old>→<new>; stale copies: <file:line, ...>`.
Output is a WORKLIST feeding the existing step-2 model pass (02's wiring pattern —
no new model pass; flags informational, fatal to nothing). **Adjudication note in the
wiring [F4]:** old values legitimately appear in history/evidence/changelog sections;
the model dismisses those hits and NEVER rewrites historical records — the worklist
locates candidates, judgment dispositions them. The old-value grep is the teeth: the
two recorded sweep-coverage misses (ids 66, 90 — swept state *words* but never the old
*value*) become mechanical hits.

**Stated limitation:** conversation-only changes (verbal decisions, confirmations)
leave no instrument trail; they remain the existing span-start fact-sweep's job (see
Deferred for the measurable re-open trigger [F15]).

**Acceptance:** suite tests for (a) a merged-PR pre-state detected across two stores;
(b) an old-value grep hitting an index line; (c) the bounded entity set honored (an
unrelated repo PR is NOT walked); (d) a PR first created this session IS walked [F1];
(e) a no-change session exits 0 quietly; (f) a gh failure yields INSPECTION-FAILED +
nonzero, not NO-CHANGES [F2]; (g) short-sha docs copy caught when the instrument
reports full sha [F3].

## PREV-2 — Transactional accept + pointer update
*(targets the top copy-divergence instance: body ACCEPTANCE vs MEMORY.md index line)*

Extends 05 §5.2 Change B: the completion-step rewrite to `ACCEPTANCE: received …` ALSO
rewrites the corresponding MEMORY.md index pointer's state field in the SAME helper
invocation (the 2026-07-12 receive performed these as two hand edits minutes apart;
the window between them is exactly where the recorded index-vs-body class lives).
Both written lines print to stdout for verbatim embedding.

**Transaction discipline [F6][F7][F8] — "one process" alone is not atomicity:**
- **Pre-validate BOTH targets before writing EITHER:** locate the body's acceptance
  line AND the pointer line; the pointer line is the MEMORY.md line whose markdown
  link target equals the body's filename, and the match must be EXACTLY ONE — zero or
  multiple matches → refuse, flip NOTHING, exit nonzero [F8]. Missing/ambiguous state
  field → same refusal. (v1's "flip body, report the miss" acceptance case is VOID —
  it specced the very partial state this tool exists to prevent [F6].)
- **Lock, then compare-and-swap:** take an exclusive lock (O_EXCL lockfile in the 05
  §5.3 `span-state/` pattern, keyed to the body path, MEMORY.md writes covered by the
  same critical section); each write fires only if the expected old line is still
  present at write time; contention or CAS failure → release, report, exit nonzero —
  never interleave with a concurrent helper [F7].
- **Verify-or-rollback:** after both writes, re-read both; any partial outcome rolls
  the body line back to its prior value and exits nonzero with both states printed.
  No exit path leaves body and pointer disagreeing silently.

**Acceptance:** pending body + stale pointer → both flipped in one call; missing or
duplicate pointer line → NOTHING flips, nonzero [F6][F8]; simulated write failure
after body flip → rollback restores `receiving`, nonzero [F6]; two concurrent
invocations → one wins, one fails loud, files consistent [F7].

## PREV-3 — Seal-time re-verification of volatile values
*(targets capture-vs-seal drift)*

span-start's seal step re-derives every volatile token quoted in the body (counts,
shas, versions, governor state) from its instrument AT SEAL — mechanically: re-run the
body's battery commands + FIXITY-COMMAND and diff quoted values against fresh output;
any mismatch is fixed before seal, never shipped.

**Read-only execution contract [F9][F10]:** battery commands are DATA until they match
a READ-ONLY allowlist (git log/describe/status/branch --show-current, ls, wc, grep,
shasum, gh view/list with read queries, the parser's --check-triggers — the same
sender-command-as-data posture the ratified phase2 §6 F13 contract requires of the
driver). A non-allowlisted command is NOT re-run; its quoted value is flagged
`unverified-at-seal (non-allowlisted)` and the author must restate it as an invariant
(05 §5.4) or justify it in the body. Every re-run gets a per-command timeout and a
total budget; a timeout flags `unverified-at-seal (timeout)` — the seal never hangs
[F10].

**Convergence [F11]:** after fixing mismatches, re-verify once more; stable → seal.
Self-referential values that the fix itself changes (the body's own byte count/hash
quoted inside the body — recorded id 144) are BANNED as battery expectations
(authoring rule, alongside 05 §5.4); the loop is capped at 2 iterations and a
non-converging seal fails loud.

Kin of 05 §5.4 (authoring: invariants over counts); PREV-3 verifies whatever was
authored, at the last moment it can still be corrected.

## PREV-4 — Writer conventions (the ONLY prose additions: 3 lines, trim-priced)

1. **As-of stamps:** a status word (the 02 L1 vocabulary: OPEN/LIVE/PENDING/SHIPPED/…)
   in a durable doc carries `as of <date|commit>` or a verify command. A stamped line
   that rots fails SAFE (reader sees the age and re-checks); a naked one fails
   DANGEROUS (reads as current forever).
2. **One-home rule:** new durable state gets exactly ONE writable home; every other
   mention is a pointer, not a restatement (generalizes the SKILL.md:412-414
   pointer-not-copy architecture from the index layer to all durable stores).
3. **Stable keys:** cross-references by quoted string or heading anchor — never item
   number, list position, line number, tmp path, or branch name. (Line-number
   citations only with the 00-index "re-grep before editing" caveat pattern.)

**Honesty bound [F12]:** conventions are fail-safe CUES, not tamper-proof mechanisms —
a writer can stamp a wrong date, exactly as 05 §5.3's logged quote "is an audit trail,
not proof of human origin." The date's provenance stays governed by the existing
times-from-instruments rule (transcript-checkable); the conventions raise the floor,
the seams and review cycle stay the integrity layer.

## PREV-5 — Lint extensions (deterministic; ride PREV-1's runner, NOT gated on 02)

- **L3 naked-status:** status-vocabulary word in a durable store with no as-of stamp
  or verify command in the same line → flag.
- **L4 fragile-ref:** `item N` / bare line-range without the re-grep caveat / `/tmp/`
  or `$TMPDIR` path / branch name used as a cross-reference in a durable store → flag.
  **Scope [F14]:** skips fenced code blocks and command lines (`verify:` / `$`-prefixed)
  — examples and runnable commands are not cross-references. Prose-form fragile refs
  ("the migration branch") are a stated false-negative residual: the lint is a floor.
- **L5 duplicate-structured-value [F13]:** the same version string / PR number / sha
  paired with status vocabulary in MORE than one durable store (outside history/
  evidence sections) → `copy-suspect` flag — the one-home rule's detection side,
  unconditional (02's L2 covers index lines only, and only if 02 builds).

Same worklist wiring as PREV-1; informational, fatal to nothing. (These live here
rather than in 02 because prevention-hygiene runs unconditionally; 02's L1/L2 stay
gated on its recurrence trigger.)

## Deferred — with triggers (a deferral without a trigger is an abandonment)

- **P2b ongoing change ledger** (mid-session, model-written, one line per state
  change): REJECTED for 0.6.0 by the CEO load/scope review — it is an ongoing AI
  process outside span windows, and a mid-session discipline is itself skippable
  (skip-under-pressure is the corpus's top pattern). **Re-open trigger (measurable,
  de-circularized [F15]):** the observing instrument is the EXISTING feedback-review
  cycle, not PREV-1 — at review time, staleness catches are attributed to their change
  source (the marker narrative names it, as this analysis itself demonstrated);
  **≥3 post-0.6.0 staleness catches attributed to conversation-only changes** re-opens
  P2b. The gap is observed by the corpus, which exists independently of the deferred
  mechanism.
- **P6 session-wide user-confusion seam** (log a `seam=user` catch whenever the user
  surfaces confusion the docs should have prevented): deliberately NOT bundled — it is
  an outside-span-window convention, so it is a separate CEO opt-in. Within span-window
  work it already holds (first instance logged 2026-07-12:
  `class=recorded-vs-happened-conflation`).

## Cost ledger (ratchet directive)

- **Runtime:** bounded shell-seconds (PREV-1/3/5 — per-command timeouts + total budget
  [F10]); zero model passes added anywhere; PREV-2 *replaces* two hand-edits with one
  call (negative model time).
- **Prose:** +3 convention lines (PREV-4), trim-governor priced; offset candidates in 01.
- **Risk removed (bounded honestly [F16]):** upstream production of the
  INSTRUMENT-DERIVABLE portion of the two dominant recorded staleness classes — the
  git/gh/filesystem-visible majority of action-induced staleness, and the highest-
  traffic copy-divergence instance (accept/pointer) plus L5 detection for the rest.
  NOT a removal of the classes outright.
- **Risks NOT removed (stated):** conversation-only changes (measurable trigger above
  [F15]); semantic old-value forms the grep can't see [F3]; prose-form fragile refs
  [F14]; gameable stamps [F12]; the invisible/uncaught tail (recorded-only caveat);
  correction-judgment errors — every mechanism here FEEDS the model evidence;
  adjudication stays a fallible judgment act.

## Acceptance criteria for the build

Suite tests per PREV-1/2/3/5 above (including every [F n]-added case); PREV-4 lands in
both skills' text; cross-model adversarial review of the built mechanisms (02
constraint 6 — this spec's own cross-exam covered the DESIGN; the BUILD gets its own);
cost-ledger row recorded at build.

## Cross-exam record (2026-07-12, codex/gpt-5.5 xhigh, first try, 16 findings)

All 16 applied in place above. HIGH findings and their teeth: F1 first-created-entity
blindness → session-window gh search added; F2 silent instrument failure →
three-state fail-loud output; F5 undefined store inventory → single declared inventory
with exclusions; F6 partial-state acceptance case → void, replaced with
verify-or-rollback; F7 no concurrency story → lock + CAS + fail-loud; F9 side-effectful
re-runs → read-only allowlist (F13-contract posture); F15 circular deferral trigger →
review-cycle-attributed, count-based trigger. MED findings F3/F4/F8/F10/F11/F12/F13/
F14/F16 applied as normalization, adjudication guidance, grammar+refusal rules,
timeouts, convergence cap + self-reference ban, honesty bounds, L5 lint, lint scoping,
and the bounded risk-removed claim respectively. Raw findings preserved (path in
Provenance).
