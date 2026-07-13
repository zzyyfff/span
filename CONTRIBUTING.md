# Contributing to span

Thanks for your interest. span is small, stdlib-only, and heavily tested — most of the
work is in getting the *semantics* right, not the code volume. This file covers the
mechanics; [`docs/PLAN.md`](docs/PLAN.md) covers the design doctrine.

## Dev setup

```bash
git clone https://github.com/zzyyfff/span && cd span
bash tools/run_tests.sh   # expect: SUITE GREEN — <N> assertions across all present suites
```

That's the whole setup: the tools under `tools/` are Python 3 standard library only —
no packages, no lockfile, no build step. Every tool module has a sibling
`test_*.py`; `run_tests.sh` sums them and prints one SUITE GREEN/RED line.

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
- **Fail loud, never open.** A tool that cannot verify something must say so
  distinctly (`INSPECTION-FAILED`, `CONFIG-ERROR`), never render it as the healthy
  case. PRs that add a silent fallback will be asked to make it loud.
- **Facts, not verdicts.** Tools emit evidence across the tool→model boundary; the
  model adjudicates. Avoid adding tool output that *concludes* on the model's behalf.

## The dev-feedback system (contributors)

With `SPAN_DEV_FEEDBACK=1` exported, every span run you receive or send writes a
structured feedback file. These files are **local-only by design** — `dev-feedback/`
is gitignored (only `.gitkeep` is tracked) and raw feedback must never be committed or
pushed; it invariably contains personal project detail. Sanitized distillations reach
the repo via normal PRs.

If you run a **split install** (dev clone + tag-pinned release worktree, as the README
recommends), export `SPAN_DEV_FEEDBACK_DIR` as an **absolute** path so the writer and
the review-debt governor resolve the same queue — see the README's install section and
GH #41 for why.

## Security

See [`SECURITY.md`](SECURITY.md) — private reporting, coordinated disclosure, and the
project's trust-model bounds. Do not open public issues for suspected vulnerabilities.
Honest bounds live in [`docs/known-limitations.md`](docs/known-limitations.md);
claiming less than we enforce is a bug here, the same as code.

## Where to help

- Open issues are the map — notably #9 (worktree-aware handoffs, a documented known
  limitation) and #38 (the enforcement-layer redesign, scheduled post-1.0 with its
  requirements written in the issue).
- Portability reports are gold: span is developed on macOS + zsh against Claude Code;
  a reproducible "this path/convention doesn't hold on my setup" issue with the
  failing command output is a first-class contribution.
