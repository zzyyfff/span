# 0.6.0 "A1e" build plan

**Branch:** `feat/0.6.0-a1e` (work here; NEVER commit on main). **Spec of record:**
`docs/0.6.0-spec-pack/` (00–07) + `docs/1.0-bar.md`; mechanization decision =
`~/.claude/audits/span/mechanization-investigation-20260711/phase2-synthesis.md`
§1 (A1e), §4 (11-item tool surface), §10 F13 (build contracts). Written by the build
planner, 2026-07-12. **Line anchors below are as of main `57b3e6d`/`463f548` — re-grep
before editing (00-index provenance rule).**

This plan partitions the build into **six workstreams with strictly disjoint file
ownership**. Nothing is a build medium re-litigation: the ratified shape is prose
orchestration + A1e enforced tested tools (phase2 §9b). Spec 02 is CONTINGENT/shelf —
**excluded** (00-index build-trigger column). Spec 06 is a decision memo — its only
build output is known-limitations text + a GH #9 comment (WS-F), no code.

---

## Shared conventions (ALL workstreams obey)

1. **Where tool code lives.** Three python modules under `tools/`, matching the shipped
   `span-cost.py` idiom (single-file, argparse, stdlib-only, `#!/usr/bin/env python3`,
   executable bit, python 3.9 target — the dev interpreter):
   - `tools/span_lib.py` — shared primitives (WS-0), imported by the other three.
   - `tools/span-tool.py` — the §4 item 1–7 helpers, **argparse SUBPARSERS** (one
     `span-tool <subcommand>` surface; the natural shape for 7+ verbs, unlike the
     flag-based parser). WS-A.
   - `tools/span-changes.py` — PREV-1 reconstruction + de-stale/PREV-5 lints + PREV-3
     seal-verify (spec 07 names this exact filename; honor it). WS-C.
   - `tools/span-cost.py` — extended in place for parser/governor/monitor/scan/probe.
     WS-B.
2. **Stdlib only, no third-party deps.** `span-cost.py` is stdlib-only today (portability
   criterion 6, phase2 §3). Every new module stays stdlib-only. No `pip install` ever
   enters span's runtime path.
3. **Marker schema (F13, w3-01 F1/F3).** Grammar unchanged:
   `[SPAN-META|SPAN-CATCH|SPAN-NEARMISS key=value … would=<free text to close-bracket>]`,
   first-key-wins, parsed by `MARKER_KEY_RE` (span-cost.py:189). New rules, enforced by
   the `mark` tool (WS-A) and honored by the parser (WS-B):
   - Every tool-emitted marker carries **`emitter=tool`** (F13 sharpest point — the
     judging corpus stays separable from the generated one). Human/model markers carry no
     emitter or `emitter=model`.
   - **Dedup key = `(run_id, class, would-hash)`** (w2-06 F7); re-entry never double-counts.
   - **NO verdict/status field exists in the schema** (w3-01 F3: a `status: pass` slot
     induces fabrication). Markers carry evidence fields only.
   - Marker append is **atomic + dedup-keyed** (`span_lib.append_marker`, WS-0) — S2
     concurrent-span class dies structurally.
4. **Tool→model boundary (phase2 §1.3, §10 F2).** A tool emits **raw evidence** (observed
   vs. expected text, facts, counts-with-basis) — never an adjudication verdict. The
   **sole exceptions** are deterministic safety interlocks over *independently verified
   typed predicates* (terminal-state's live-task count; the fixity row-count assertion):
   these MAY print a computed safe/not-safe conclusion **but MUST print the underlying
   facts beside it**, and any model-supplied input is rendered `attested-by-model`, never
   `verified`. No PASS/FAIL string crosses the boundary for judgment outputs (battery
   meaning, audit findings, staleness calls).
5. **Read-only exec allowlist (F13-i).** Sender/body-authored commands are **DATA** until
   they match `span_lib.READONLY_ALLOWLIST` (git log/describe/status/branch --show-current,
   ls, wc, grep, shasum/sha256sum, gh view/list read queries, `span-cost.py
   --check-triggers`). No shell interpolation of body content into a shell string — args
   are exec'd as a vector (`subprocess.run([...])`), never `shell=True`. Per-command
   timeout + total budget; a non-allowlisted or timed-out command is flagged, never run.
   Used by battery-run (WS-A) and PREV-3 (WS-C).
6. **State/lock/receipt files** live under `~/.claude/span-state/` (existing pattern,
   OUTSIDE the repo tree): `leases/<run-id>.lease`, `leases/scan.lease`,
   `trim-suspension.json`, `harness-caps.json`, `receipts/<run-id>.battery`,
   `receipts/<run-id>.accept`. Locks = `O_EXCL` lockfile keyed to the target path
   (`span_lib.exclusive_lock`). **SEC-3:** every state/measurement/audit file is created
   `chmod 600`, dirs `chmod 700`, codified in the tool so it survives recreation.
7. **Tests: per-module sibling suites**, each reusing the shipped hand-rolled harness
   idiom (`ok(cond, label, detail)` counter + `ALL <N> ASSERTIONS PASSED`, no pytest):
   `test_span_lib.py` (WS-0), `test_span_tool.py` (WS-A), `test_span_cost_v2.py` extended
   in place from its 120 (WS-B), `test_span_changes.py` (WS-C). `tools/run_tests.sh`
   (WS-0) runs all suites and sums assertions; the green bar = every suite passes. The
   §4 "Also banked" **mutation harness** lives in `test_span_tool.py` (injects a broken
   mechanical check, asserts the suite catches it).
8. **Hooks** are shell scripts in `skills/span/hooks/`, registered in the user-global
   `~/.claude/settings.json` (the repo cannot self-register — see OQ-3). Infra errors
   **fail open** (never wedge a session, matching `span-stop-gate.sh`); the *guarded
   write* fails **closed** (block the acceptance flip when the battery receipt is absent).
9. **Durable-store inventory is declared ONCE** (spec 07 F5) in `span_lib.STORE_INVENTORY`
   (the set span-start step 2 already sweeps) with named exclusions (`dev-feedback/`,
   `*/reviewed/`, `phase*-data/`, archive/historical paths). PREV-1/5 and the lints read
   only this; no builder improvises a store list.

---

## Workstreams (disjoint file ownership)

### WS-0 — Foundations (`span_lib.py`)
**Implements:** the F13 build contracts (phase2 §6 fifth premortem block, §10 F13) +
shared schema/store constants. Blocks A/B/C.
**Files owned (create):** `tools/span_lib.py`, `tools/test_span_lib.py`,
`tools/run_tests.sh`.
**Surface (library API, no CLI):** `READONLY_ALLOWLIST`, `run_readonly(argv, timeout,
budget)`; `append_marker(path, marker_dict)` (atomic O_APPEND + dedup on
`(run_id,class,would-hash)`, injects `emitter=tool`); `format_marker`/`parse` shared with
the parser's grammar; `exclusive_lock(key)` (O_EXCL, CAS helper for PREV-2); lease helpers
`lease_create/touch/remove/list_live(stale_s=7200)`; `STORE_INVENTORY` + `iter_durable_files()`;
`secure_write(path, mode=0o600)` / `secure_dir(path, 0o700)` (SEC-3).
**Tests (~20):** allowlist accept/reject; no-shell-interpolation (metachar arg stays
literal); marker dedup (second identical append is a no-op) + atomic concurrent append;
lock contention (one wins, one fails loud); lease live/stale boundary at 2h; store
inventory honors exclusions; secure_write applies 0600.
**Acceptance:** `run_tests.sh` green; a metachar-bearing "command" is never exec'd; two
concurrent `append_marker` calls yield exactly one row.

### WS-A — `span-tool` helper CLI (`span-tool.py`)
**Implements:** §4 items 1–7 + the SEC guard/filter tool code that SKILL.md will call.
Spec anchors: 04 SEC-1 (:491 guard), 04 SEC-2 + GH #37 (:509–510/:601–602 loops), 04
SEC-5 fixity-selftest (parse-never-execute) + findings filter, 05 §5.2b terminal-state,
05 §5.2/PREV-2 accept.
**Files owned (create):** `tools/span-tool.py`, `tools/test_span_tool.py`.
**Depends on:** WS-0.
**CLI surface (`span-tool <sub>`):**
- `fixity generate --out <manifest> --files <abs …>` and `fixity verify --manifest <m>`
  and `fixity verify-from-body --body <path>` — **fail-closed**: row-count == file-count
  or throw; per-line shape `^sha256=[0-9a-f]{64} size=[0-9]+ path=/`; a zero-row compare
  throws, never prints CLEAN; `verify-from-body` **parses** quoted path/sha literals as
  DATA and recomputes with the tool's own loop (never execs the body block — SEC-5
  CRITICAL). Replaces the inline zsh word-split loops (GH #37 / SEC-2). Min-set assertion:
  manifest MUST contain the handoff body + MEMORY.md.
- `checkslug <slug>` — SEC-1: `[a-z0-9-]`, len ≤64, no lead/trail hyphen, non-empty;
  identity-binding check `[ -d ~/.claude/projects/<slug> ]` or explicit first-span
  declaration; hard-exit nonzero on reject, never auto-repair.
- `terminal-state --run <id>` — §4 item 2 / 05 §5.2b: prints exactly one of
  `safe (0 running)` / `not safe (N running)` **with the underlying live-lease list +
  bg-task-ledger count printed beside it** (boundary conv. 4; see OQ-1 for the count
  source).
- `accept --body <path> --phase receiving|received [--battery <counts>]` — §4 item 3 +
  05 §5.2 Change B + PREV-2: two-phase single-line rewrite of the body `ACCEPTANCE:` line
  **and** (on `received`) the MEMORY.md pointer state field in ONE locked critical
  section; pre-validate BOTH targets (exactly-one pointer match or refuse-nonzero);
  verify-or-rollback; writes a durable placekeeping file (steps-complete + **evidence
  pointers, never verdicts**, w2-06 F5); `--phase received` **refuses unless the battery
  receipt for `<run>` exists**. Prints both rewritten lines to stdout.
- `mark --run <id> --class <c> [--would <text>] [k=v …]` — §4 item 4: schema-validated
  WAL marker emission via `span_lib.append_marker` (forced side effect, `emitter=tool`,
  dedup key, no verdict slot).
- `battery-run --body <path> --run <id>` — §4 item 5: parse the body battery block,
  exec each row through `span_lib.run_readonly` (allowlist), emit **observed-vs-expected
  text pairs only** (model adjudicates), anomaly ⇒ halt + disclose (jidoka); writes the
  battery receipt consumed by `accept` and the PreToolUse gate.
- `worldstate --run <id>` — §4 item 6: the git world-state bundle, one call, **raw
  outputs not conclusions**.
- `census <glob>` — §4 item 7: prints command + raw listing + count together (bare number
  banned).
- `filter-findings --schema-json <file>` — SEC-5 mechanical pre-filter: discards findings
  with shell metachars in path fields / imperative-to-agent phrasing / out-of-set paths,
  each discard logged `class=injection-shaped-finding`; emits surviving findings only.
**Tests (~45) + mutation harness:** fixity fail-closed (zero-row throws; row≠file throws;
16-char digest rejected; min-set-absent fatal); `verify-from-body` never execs a `$(…)`
literal (SEC-5 CRITICAL regression test); checkslug hostile-slug fuzz set (SEC-1 Bar-A);
terminal-state one-state output; accept two-phase flip + rollback on simulated write fail
+ duplicate/missing pointer refusal (PREV-2 F6/F8) + concurrent-invocation one-wins (F7) +
received-without-receipt refusal; mark schema reject (verdict field rejected) + dedup;
battery raw-pairs-only (no PASS string) + allowlist refusal + jidoka halt; census
bare-number-banned; filter-findings drops injection-shaped; **mutation harness**: inject a
wrong fixity hash / battery expectation, assert a suite check flags it.
**Acceptance:** Bar-A fuzz assertions for SEC-1/SEC-2/SEC-5/fixity-extraction PASS
(1.0-bar.md Bar A); no subcommand emits a verdict for a judgment output.

### WS-B — Parser / governor / monitor / scan (`span-cost.py`)
**Implements:** §4 item 9 (RV monitor), item 10 / GH #36 (concurrency-safe scan), 05 §5.1
(governor recalibration, span-cost.py:163-167) + §5.5 (record-review coverage,
`record_review` :1232 / `check_triggers` :1246), 05 §5.2 Change C (receive-orphan flag),
05 §5.6 (tier= surfacing), 01 §3.4 (suspension-file writes), 03 V1 (`--probe-verdict`),
F13-iv (emitter=tool corpus separation in `attribute_markers` :425).
**Files owned (edit):** `tools/span-cost.py`, `tools/test_span_cost_v2.py`.
**Depends on:** WS-0.
**CLI surface (new flags on the existing parser):**
- `--scan` gains liveness+completion gating (GH #36): create `leases/scan.lease`
  atomically and REFUSE if any non-stale run lease exists; ingest only
  terminal-marker-bearing runs (else provisional→skipped→retried); idempotent dedup-keyed
  re-scan correcting provisional rows. Retires the no-live-spans-word rule.
- `--i-confirm-no-live-spans "<words>"` — override, logged into the scan row (audit trail,
  not proof — 05 §5.3).
- `--rv-monitor <transcript>` — post-hoc safety-property pass (acceptance-flip-before-
  battery, completion-signal-without-accepted-seal, marker-present-per-disposition);
  **flag-only, never pass** (w2-09 F4); **fail-open BY DESIGN but every monitor outage is
  itself surfaced** (F13-v).
- `--probe-verdict <session.jsonl>` — GEN-2 V1: renders `native`/`absent`/`indeterminate`
  from whether `SPAN-CAP-PROBE` appears in context before any MEMORY.md Read; writes
  `harness-caps.json` (contaminating event → indeterminate).
- `--record-review` gains **required** `--files`/`--files-glob` (05 §5.5): stores reviewed
  file IDs, verifies each left the queue (moved to `reviewed/`), rejects a record naming
  still-queued files; governor cites covered count.
**In-place changes (no new flag):** governor constants → CAUTION 40 / EXHAUSTED 60 (day
axes 14/30 unchanged) **with the build-time distribution derivation from `reviews.jsonl` ×
`dev-feedback/reviewed/` recorded in the constants comment** (OQ-5); near-miss backlog
becomes an escalation trigger input; `attribute_markers` separates `emitter=tool` markers
from the judging corpus; scan output surfaces `receive-orphan` (05 §5.2C) and SPAN-META
`tier=` (05 §5.6); suspension-file write on a light-path-miss / shadow SEV≥2 record (01
§3.4). Optional adjacent (Bar-A, cheap, same file): GEN-1 `DEFAULT_FEEDBACK_DIR` derived
from repo root not author path (OQ-7).
**Tests (~40, extending 120):** scan refuses under a live lease; provisional row skipped
then ingested on quiet re-scan; re-scan corrects not shadows (2026-07-06 class);
rv-monitor flags each safety-property violation + surfaces its own simulated outage;
probe-verdict native/absent/indeterminate/contaminated; record-review rejects still-queued
files + stores coverage; governor fires at 40/60; emitter=tool row excluded from judging
corpus; receive-orphan + tier= surfaced.
**Acceptance:** existing 120 still green; no-live-spans-word rule deletable (SKILL.md side
in WS-F); PARSER_VERSION bumped.

### WS-C — Staleness-prevention tooling (`span-changes.py`)
**Implements:** spec 07 PREV-1 (§ PREV-1), PREV-3 (§ PREV-3), PREV-5 L3/L4/L5 (§ PREV-5),
§4 item 8 de-stale LINT (detection only).
**Files owned (create):** `tools/span-changes.py`, `tools/test_span_changes.py`.
**Depends on:** WS-0 (allowlist, store inventory, marker append).
**CLI surface (`span-changes <sub>` or flags — subparsers to match span-tool):**
- `reconstruct --since <ref|ts>` (PREV-1): git/gh/filesystem session-change reconstruction
  over the bounded entity set (session repos × session window + first-created-this-session
  entities via `gh --search "updated:>=<start>"`, F1); **three-state fail-loud output**
  `CHANGES` / `NO-CHANGES` / `INSPECTION-FAILED: <instrument>: <err>` nonzero (F2);
  per change, old→new + old-value grep over `STORE_INVENTORY` with sha short/full + `#N`/
  bare-N normalization (F3); emits a WORKLIST (informational, fatal to nothing).
- `verify-volatile --body <path>` (PREV-3): re-derive every quoted volatile token by
  re-running battery/FIXITY commands **through the read-only allowlist** (F9/F10), diff
  vs. quoted; non-allowlisted → `unverified-at-seal (non-allowlisted)`; timeout →
  `unverified-at-seal (timeout)`; converge ≤2 iterations then fail loud (F11);
  self-referential body-hash expectations banned.
- `lint --stores` (item 8 + PREV-5): L3 naked-status (status word w/o as-of stamp), L4
  fragile-ref (`item N`/bare line-range/`/tmp`/branch-name x-ref; **skips fenced code +
  `verify:`/`$`-prefixed lines**, F14), L5 duplicate-structured-value (same version/PR/sha
  + status vocab in >1 store outside history/evidence → `copy-suspect`, F13). Worklist
  wiring, unconditional (NOT gated on spec 02).
**Tests (~35):** merged-PR pre-state across two stores; old-value grep hits an index line;
bounded set honored (unrelated-repo PR not walked); first-created-this-session PR walked
(F1); no-change exits 0 quiet; gh failure → INSPECTION-FAILED nonzero not NO-CHANGES (F2);
short-sha docs copy caught when instrument reports full sha (F3); verify-volatile mismatch
fixed/flagged + non-allowlisted flagged-not-run + timeout flagged + non-converge fails
loud; L3/L4/L5 each fire + L4 skips a fenced code block.
**Acceptance:** `reconstruct` never renders "could not look" as "nothing changed"; lint
false-positive-safe on code blocks.

### WS-E — Enforcement hooks (the "e")
**Implements:** phase2 §1 A1e gates — PreToolUse blocks an acceptance-flip Edit unless the
battery tool ran; Stop refuses turn-end mid-receive (05 §5.2 Change A backstop). F2
boundary: deterministic interlocks only.
**Files owned (create):** `skills/span/hooks/span-accept-gate.sh` (PreToolUse),
`skills/span/hooks/span-receive-stop-gate.sh` (Stop), `skills/span/hooks/test-hooks.sh`,
`skills/span/hooks/INSTALL.md` (registration snippet).
**Depends on:** WS-A (battery + accept receipts), WS-B (lease files). Does NOT edit the
existing `span-stop-gate.sh` (disjoint — new file for the receive side).
**Behavior:** `span-accept-gate.sh` inspects the PreToolUse Edit/Write payload; if
`new_string` flips a body `ACCEPTANCE:` line to `received`, block unless
`receipts/<run>.battery` exists (forces the sanctioned path = `span-tool accept`, which
itself re-checks the receipt). Infra error → fail open; guarded write w/o receipt → fail
closed (conv. 8). `span-receive-stop-gate.sh` blocks a turn end while a receive lease
exists with no completion marker (mirrors the start gate's grace/escape-hatch posture).
**Tests (~10, shell):** flip blocked w/o receipt; flip allowed w/ receipt; non-acceptance
edit passes; malformed payload fails open; receive stop blocks mid-protocol, releases
after completion marker; `EXIT_WITHOUT_HANDOFF=1` escape honored.
**Acceptance:** gates active only once registered (OQ-3 documented); RV monitor (WS-B) is
the post-hoc backstop when unregistered.

### WS-F — Skill wiring + docs (SEQUENCED LAST)
**Implements:** every SKILL.md change wiring the frozen tool/hook surface + the prose-only
spec items. Spec anchors: 01 §2 (G0–G6 gate block, span-start step 1 end ~:150-377), 01
§3.1-3.3 (T1 shadow/T2 delta-body PRIOR-BODY hash/T3 re-audit), 03 V2/V3 (labeling +
fallback chain, span-receive :43-46), 04 SEC-1/2/4/5 SKILL.md call sites + preambles
(span-start :491/:509-516, span-receive :324-325), 05 §5.2 Change A + §5.2b terminal line
+ §5.4 battery rule, 07 PREV-4 (3 convention lines) + PREV-1/3/5 step-2/seal wiring, GH
#36 (delete the no-live-spans-word rule from both files).
**Files owned (edit/create):** `skills/span/span-start/SKILL.md`,
`skills/span/span-receive/SKILL.md`, `CHANGELOG.md`, `README.md`, `SECURITY.md` (create,
repo root), `docs/known-limitations.md` (create — single-user trust model, GH #9 per the
06 six-point text, codex egress, `-s read-only`-only sandboxing), plus a GH #9 comment
transcribing the pilot outcome (06 housekeeping).
**Depends on:** WS-A, WS-B, WS-C, WS-E (references their frozen CLI + hook names).
**Acceptance:** every step that formerly ran inline fixity/manifest shell now calls
`span-tool fixity`; the no-live-spans-word rule is gone from both files; terminal line is
the one-state form (05 §5.2b); SECURITY.md + known-limitations shipped; CHANGELOG follows
the existing sectioned convention; version bumped to 0.6.0-dev (release/tag is NOT this
build's act).

---

## DAG (parallel vs. sequenced)

```
        WS-0 (foundations)
        /     |     \
   WS-A     WS-B     WS-C        ← run in PARALLEL after WS-0
     \       /  \      /
      \     /    \    /
       WS-E       (A,B feed E; A,B,C feed F)
         \          |
          \         |
           `----- WS-F (skill wiring + docs) ← LAST, after A,B,C,E
```

- **Sequenced first:** WS-0 (blocks everything — shared primitives).
- **Parallel:** WS-A, WS-B, WS-C (disjoint files, all depend only on WS-0).
- **After A+B:** WS-E (needs battery/accept receipts + lease files; imports/reads, does
  not co-edit).
- **Last:** WS-F (wires the frozen CLI + hook names into SKILL.md; a moving CLI would
  churn the prose).

## Security cross-cut (SEC-1..5 → workstream; no security-only WS under disjoint ownership)

| item | lands in | form |
|---|---|---|
| SEC-1 slug guard | WS-A (`checkslug`) + WS-F (call site) | tool + SKILL.md call |
| SEC-2 / GH #37 fail-closed loops | WS-A (`fixity`) + WS-F (call site) | tool replaces inline zsh loops |
| SEC-3 permissions | WS-0 (`secure_write`) + WS-A/WS-B writers | 600/700 on create |
| SEC-4 egress disclosure | WS-F | SKILL.md line + README section |
| SEC-5 injection hardening | WS-A (`fixity verify-from-body`, `filter-findings`) + WS-F (preambles, `-s read-only`, `--output-schema`) | tool + SKILL.md |
| Bar-A fuzz suite | WS-A (`test_span_tool.py`) | hostile slugs/paths at the guards |
| SECURITY.md | WS-F | repo-root doc |

## Traceability (spec item → WS)

§4 items: 1 fixity→A · 2 terminal-state→A · 3 accept→A · 4 mark→A · 5 battery→A ·
6 worldstate→A · 7 census→A · 8 de-stale lint→C · 9 RV monitor→B · 10 concurrency scan→B ·
11 staleness bundle: PREV-1/3/5→C, PREV-2→A(accept)+B(pointer parse), PREV-4→F.
Specs: 01 trim→F(gate/T1-3)+B(suspension/tier) · 03 gen2→B(probe)+F(V2/V3) · 04 sec→A+B+F ·
05 governor→B, §5.2b/§5.2A/§5.4→F, §5.3 leases→B, §5.5→B, §5.6→B+F · 06→F · 07→C+A+F.
Hooks (the "e")→E. Test extension + mutation harness→A/B/C/0.

---

## OPEN QUESTIONS (load-bearing ambiguities — recommended resolutions, not silently applied)

**OQ-1 — terminal-state's "live-task count" has no authoritative harness source.** 05
§5.2b wants `0 tasks running` "asserted from an actual check," but a python tool has no
API for the harness's running-background-task count. *Recommendation:* `terminal-state`
counts (a) non-stale run leases for OTHER runs (WS-0) and (b) a skill-maintained
bg-task-ledger file that span-start writes whenever it launches background work; absent
any launched bg task the ledger is empty ⇒ `safe (0 running)`. State plainly in the tool
output that the count is over span's own ledger + leases, not a harness task table. This
keeps the interlock honest (conv. 4) without claiming a capability the harness doesn't
expose.

**OQ-2 — PREV-3 seal-verify placement.** It re-runs battery commands (like WS-A
`battery-run`) but is staleness-family and rides PREV-1's worklist (spec 07). *Recommendation:*
put it in `span-changes.py verify-volatile` (WS-C), importing the shared allowlist from
`span_lib` — avoids splitting the staleness bundle across modules and keeps WS-A/WS-C
file-disjoint.

**OQ-3 — hooks cannot be committed into effect.** The Stop/PreToolUse hooks register in
the user-global `~/.claude/settings.json`, which is not in the repo; the existing
`span-stop-gate.sh` is only active because the user registered it. So A1e's *enforcement*
is install-gated — un-registered installs get A1 (tools) + post-hoc RV monitor, not the
"e". *Recommendation:* ship `skills/span/hooks/INSTALL.md` with the exact settings.json
snippet, document in README that the gates require registration, and lean on the RV
monitor (WS-B, always-on, post-hoc) as the un-gated backstop. Flag this to the CEO as a
known bound on the enforcement claim (it does not change the build, but it qualifies phase2
§9 item 1's "gates ship and hold").

**OQ-4 — the acceptance gate must force the sanctioned writer.** A PreToolUse Edit-gate
only sees Edit/Write calls; if the model uses `span-tool accept` (a Bash/tool call) the
Edit-gate never fires. *Recommendation:* two-part — (a) the Edit-gate blocks ANY Edit/Write
that flips a body `ACCEPTANCE:` line to `received` (pushing all flips through the tool),
and (b) `span-tool accept --phase received` refuses without a battery receipt. Residual
(stated): the tool checks the receipt EXISTS, not that judgment happened — the RV monitor +
mutation tests are the backstop, and this is exactly the A1e→A2 escalation signal if
routing-around still shows (phase2 §3).

**OQ-5 — governor derivation data is local-only.** 05 §5.1 wants CAUTION/EXHAUSTED derived
at build time from `reviews.jsonl` × `dev-feedback/reviewed/` — but `dev-feedback/` is
gitignored/local (dev-machine policy). *Recommendation:* run the derivation as a local
build step; commit only its OUTPUT (the computed median/p90 numbers + provenance in the
constants comment); keep 40/60 as the provisional prior if the computation lands close.
Raw feedback is never committed (DO NOT list).

**OQ-6 — `accept`/PREV-2 edit files OUTSIDE the repo** (`~/.claude/projects/<slug>/memory/`
bodies + MEMORY.md). The claude-toolkit cross-worktree edit hook allows `~/.claude/`, so no
conflict; but tests must use temp fixtures, never touch the live memory dir.
*Recommendation:* all WS-A/WS-C tests operate on `tempfile` trees; no test reads or writes
`~/.claude/span-measurements/` or the live memory store.

**OQ-7 — GEN-1 scope.** `DEFAULT_FEEDBACK_DIR` repo-root derivation (span-cost.py:169) is a
Bar-A public-flip blocker but is NOT in the numbered build scope. *Recommendation:* include
it in WS-B as a cheap one-liner (same file, same public-gate batch spirit); if the CEO
wants strict scope discipline, defer to the 0.7 public batch. Flagging rather than silently
folding.

**OQ-8 — `span-tool` vs. `span-changes.py` as separate entry points.** Spec 07 names
`tools/span-changes.py` explicitly; §4 lists census/lint under a unified `span-tool`.
*Recommendation:* honor the sealed spec's filename — two entry points (`span-tool` for the
helper verbs, `span-changes` for the staleness/lint bundle), both importing `span_lib`.
De-stale lint (item 8) lives in `span-changes` (it rides PREV-1's worklist per spec 07),
not `span-tool`.

---

## DO NOT (carried from the ratified decision record)

- **No edits to sealed spec-pack files** (`docs/0.6.0-spec-pack/**`) or fixity-pinned
  charter/audit docs — build FROM them, never rewrite them.
- **No commits on `main`.** Work on `feat/0.6.0-a1e`. **Squash-merge only** at the end.
- **No release/tag act.** This build produces merged code; `checkout v0.6.0` in the
  release worktree is a separate later act. Live stays v0.5.3. Bump to `0.6.0-dev`, not a
  release tag.
- **dev-feedback is NEVER committed** (gitignored, local-only, dev-machine policy). The
  governor derivation commits numbers, not the raw files.
- **zsh loops use quoted explicit for-lists / arrays** (GH #37) — no unquoted
  `for f in $VAR` word-split anywhere; the whole point of the fixity tool is to remove
  that class.
- **No verdict across the tool→model boundary** for judgment outputs; only deterministic
  safety interlocks over verified typed predicates may print a conclusion, facts beside it.
- **Do not build spec 02** (CONTINGENT/shelf) or a span-receive A2 driver (that is the
  post-0.6.0 Phase-3 spike, CEO-gated separately).
- **Adversarial review before merge** (a different model — codex `/codex:adversarial-review`),
  per the global workflow; address findings on-branch; record the trail in the PR body.
