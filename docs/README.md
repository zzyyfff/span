# docs/ — reading guide

Two kinds of documents live here. **User-facing** docs are written for someone
adopting span today. **Build-history** docs are the project's working records —
kept public for transparency and provenance, but written for insiders (they use
internal shorthand like spec IDs and severity codes, and each is a snapshot of its
moment, superseded by later ones and by the CHANGELOG).

## User-facing — start here

| doc | what it gives you |
|---|---|
| [`troubleshooting.md`](troubleshooting.md) | Install/first-run problems, version checks, upgrade + rollback, FAQ |
| [`known-limitations.md`](known-limitations.md) | The honest bounds: trust model, what is and is NOT enforced, disclosed risks |
| [`1.0-bar.md`](1.0-bar.md) | What the project requires of itself before claiming 1.0 (the *criteria* stand; item statuses are a 2026-07-10 snapshot — several have since moved, see CHANGELOG) |
| [`PLAN.md`](PLAN.md) | The architecture + failure-mode taxonomy span is designed against (doctrine current; some command mechanics superseded — see its banner) |

## Build-history — the working record (insider shorthand)

| doc | moment it records |
|---|---|
| `cycle2-final-eval.md`, `cycle2-research-findings.md` | Review cycle 2 evaluation + the cross-discipline research distillation |
| `cycle3-research-digest.md`, `cycle3-review.md` | Review cycle 3 (v0.5.0) |
| `cycle4-prep-brief.md`, `cycle4-spec-candidates.md`, `cycle4-review.md` | Review cycle 4 (v0.5.3) |
| `wave1-t8-governance-lock.md`, `wave3-designs.md` | Cycle-2 build-wave design records |
| `0.6.0-spec-pack/` | The seven 0.6.0 specs as adjudicated pre-build |
| `0.6.0-build/` | The 0.6.0 build plan of record |

Reading order for newcomers: the root [`README.md`](../README.md), then
`known-limitations.md`, then `PLAN.md` if you want the why behind the mechanics.
