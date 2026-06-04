# Handoff failure modes — shipped reference

The empirical taxonomy span is designed against. Every mode below was observed in real
agent handoffs (span's research corpus, 9 data points), not hypothesized. `/span-start`
reads this during fact routing; the defenses name where each lives in the commands.

| Failure mode | What happens | Defense in span |
|---|---|---|
| **Marker-vs-work substitution** | Agent emits a conclusion ("verified", "no issues", "complete") without attaching the evidence under it. The system accepts the marker; the work was substitutable. | Dual-seam audit (cmd-1 step 3); three-section receiver template; evidence-or-abstention rule at every step |
| **Topology match as content verification** | `git status` + `pwd` + memory all match the handoff's prediction. Receiver feels oriented. Match confirms file/repo *topology* only — says nothing about doc/claim/code currency. | Mandatory canonical-doc open with quote + freshness regardless of match (cmd-3 step 1) |
| **Inherited "verified" laundered as fresh** | Memory says "verified: X." Receiver relays it as current without re-running. The check was real but dated; the relay makes it sound current. | Required pattern per state claim: claim → source → freshness → checked this session? → evidence. Inherited claims flagged as inherited |
| **Action-induced staleness (doc-level)** | Writer commits a doc at hour 6, then acts at hour 10 in a way that invalidates it. Own work outran own documentation. | De-stale pass (cmd-1 step 2) re-checks docs landed earlier this session against later actions |
| **Action-induced staleness (artifact-internal)** | An artifact's count of itself goes stale the moment another item is added ("corpus has 8 files" while writing the 9th). | Computed checks (`ls \| wc -l`) in the verification battery, never numeric assertions in prose |
| **cwd-trap** | Receiver session starts in an empty/stale worktree (`main` while work lives on `feat/foo`). First search finds no code; a sub-agent confabulates "this must be an archive repo." | Required `pwd` + `git worktree list` + branch check before any substantive action (cmd-3 step 1) |
| **Confabulating sub-agent** | Sub-agent given a bad path produces a confident wrong story rather than "I couldn't find it." | Hand sub-agents *verified absolute paths* or don't delegate |
| **Go-fast skips orientation** | Receiver told to "go fast" launches into work before reading orienting docs — most likely to skip orientation, most in need of it. | Orientation gate not bypassable by speed instructions (cmd-3 preamble) |
| **Smooth-landing reduces forcing function** | Verification passes; the smoothness itself removes the push to open the deliberate-read layer. A soft landing reads the body less than a hard one. | Open the canonical doc once regardless of match; emit the evidence artifact (path + quote + freshness) so the open is enforced |
| **Report-layer marker substitution** | The orientation work is honest (files Read, commands run), but the *report* substitutes markers — harness-injected and Read-this-session collapsed into one "consulted" column. | Three-section orientation template; open categorial probe (cmd-3 steps 3–4) |
| **Silent failure on receive** | Writer's handoff succeeds, file lands, hook fires — receiver gets nothing or wrong content. No error; both halves believe it worked. | Loud failure on missing preconditions; the receiver's evidence outputs make a silent miss visible |
| **Audit-recursion non-convergence** | Each audit pass surfaces new findings; each fix introduces new staleness. "Stop when clean" never converges. | Stop when new findings are downstream of *recent fixes* (caused-by-fix), not original-write gaps; record each finding's origin |
| **Maintenance-arc cross-store inconsistency** | Writer persists incrementally across a long session; each store updated in isolation; at handoff time memory says X, repo doc says Y, code does Z. | De-stale pass (cmd-1 step 2): reconcile memory + repo docs + recent actions |
| **Unstated convention violation** | User has a strong opinion captured in no store. Agent commits a violation. Cross-model review can't catch it (not in the rules); self-review can't (writer doesn't know it). | Graduate caught conventions to global CLAUDE.md so reviewers see them; one-line user ping at finalize (cmd-1 step 5) |
| **Cross-model false positive** | The reviewing model reads *local* state as ground truth — e.g. stale remote-tracking refs as live branches — and reports problems that don't exist. Cross-model isn't infallible; it's *differently-fallible*. | "Refresh the authority" before review: `git fetch --prune` for git work; the equivalent elsewhere (cmd-1 step 3.1) |
| **Harness-projected conflation** | Global CLAUDE.md / MEMORY.md arrive via system-context injection, not a Read this session. Agent cites them as "consulted"; the freshness is the harness's, not the agent's. | Three-section template: Harness-projected (cite, don't claim consulted) / Read this session / Not consulted. Empty sections are data |
| **Banner-guarded stale body debt** | A long stale doc gets a "⚠️ STATUS" banner instead of a rewrite. Honest when written; without a trigger the banner becomes permanent — and the banner itself ages out. | Banner requires a trigger field (date / condition / issue); inherited banners re-dated or the de-stale step fails (cmd-1 step 2) |

## Routing guidance

When walking the fact inventory, give extra care to the fact-types these modes prey on:
verification claims (modes 1, 3), counts (mode 5), docs written earlier this session
(modes 4, 13), conventions surfaced in chat but never externalized (mode 14), and
anything a banner currently guards (mode 17).
