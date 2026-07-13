# Contributing to span

Thanks for your interest. span is small, stdlib-only, and heavily tested — most of the
work is in getting the *semantics* right, not the code volume. This file covers the
mechanics; [`docs/PLAN.md`](docs/PLAN.md) covers the design doctrine.

## Dev setup

Fork the repo on GitHub (external contributors won't have push access here), then:

```bash
git clone https://github.com/<you>/span && cd span
bash tools/run_tests.sh   # expect: SUITE GREEN — <N> assertions across all present suites
```

After cloning, the test suite is that one command: the tools under `tools/` are Python
standard library only (**Python ≥ 3.9**; the runner needs `bash`) — no packages, no
lockfile, no build step. Every tool module has a sibling `test_*.py`. Note
`run_tests.sh` does **not** auto-discover suites — a new `test_*.py` must be added to
the `SUITES` list in that script or it will be silently skipped while SUITE GREEN
still prints.

Work on a branch in your fork, push there, and open a PR against `main`.

## The freeze rule (read before proposing changes)

span validates releases by **letting them bake**: a release line must survive a window
of real instrumented runs with zero structural changes before the next version's
claims mean anything. Practically:

- **Docs, README, comments, CHANGELOG** — welcome anytime; zero validation cost.
- **Anything that changes runtime behavior** (skill text under `skills/`, tool code
  under `tools/`) — batched into the next structural release rather than landed
  piecemeal. Open an issue first; a PR may sit until the batch opens. This is a
  feature: it is how the project can honestly claim its release line was validated.

## Conventions

- **Branch + PR always**, even for small changes. The default branch takes
  squash-merges only.
- **Suite green before review.** `bash tools/run_tests.sh` must print SUITE GREEN.
  New tool behavior needs new assertions in the sibling test file.
- **Adversarial review culture:** substantive changes here are reviewed by a
  *different* model/reviewer with an explicitly adversarial prompt before merge, and
  the findings + dispositions go in the PR body. If you can't run one, say so in the
  PR — a maintainer will.
- **Fail loud, never open.** A *tool* that cannot verify something must say so
  distinctly (`INSPECTION-FAILED`, `CONFIG-ERROR`), never render it as the healthy
  case. PRs that add a silent fallback will be asked to make it loud. (Known scoped
  exception: the optional `span-stop-gate.sh` hook deliberately fails open when its
  interpreter or state is unavailable — an availability-over-blocking choice for a
  best-effort guard; don't cite it as precedent for tools.)
- **Facts, not verdicts.** Tools emit evidence across the tool→model boundary; the
  model adjudicates. Avoid adding tool output that *concludes* on the model's behalf.

## The dev-feedback system (contributors)

With `SPAN_DEV_FEEDBACK=1` exported, every span run you receive or send writes a
structured feedback file. These files are **local-only by design** — `dev-feedback/`
is gitignored (only `.gitkeep` is tracked) and raw feedback must never be committed or
pushed; it invariably contains personal project detail. Sanitized distillations reach
the repo via normal PRs.

If you enable dev feedback, **always export `SPAN_DEV_FEEDBACK_DIR` as an absolute
path to your clone's `dev-feedback/`** — don't rely on defaults. The skill-text
writer's fallback assumes the original author's clone location, and the governor's
fallback assumes its own checkout; on any contributor machine (and especially a split
dev/release install) those can be three different places. One explicit env var makes
the writer and the review-debt governor resolve the same queue — see the README's
install section and GH #41 for the failure this prevents.

## Security

See [`SECURITY.md`](SECURITY.md) — private reporting, coordinated disclosure, and the
project's trust-model bounds. Do not open public issues for suspected vulnerabilities.
Honest bounds live in [`docs/known-limitations.md`](docs/known-limitations.md);
claiming less than we enforce is a bug here, the same as code.

## Where to help

- The issue tracker is the map — each substantial deferred effort carries its
  scope, requirements, and schedule in its own issue (at writing: #9 worktree-aware
  handoffs, #38 enforcement-layer redesign; check the tracker for current state).
- Portability reports are gold: span is developed on macOS + zsh against Claude Code;
  a reproducible "this path/convention doesn't hold on my setup" issue with the
  failing command output is a first-class contribution.
