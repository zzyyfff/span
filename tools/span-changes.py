#!/usr/bin/env python3
"""span-changes — staleness-PREVENTION tooling for the 0.6.0 A1e layer (WS-C).

Three deterministic, span-window-only subcommands (spec 07 PREV-1/3/5 + §4 item 8).
No daemons, no watchers: every command runs once, when invoked, and exits.

  reconstruct   PREV-1: deterministic session-change reconstruction from
                git/gh/filesystem over a BOUNDED entity set, with an old-value
                grep across the durable stores. Three-state fail-loud output
                (CHANGES / NO-CHANGES / INSPECTION-FAILED); "could not look" is
                NEVER rendered as "nothing changed".
  verify-volatile  PREV-3: re-derive every quoted volatile token in a handoff
                body by re-running its battery commands through the READ-ONLY
                allowlist, diffing fresh output against the quoted value. A
                non-allowlisted / shell-construct / timed-out command is FLAGGED
                unverified-at-seal, never run-around. A body-self-referential
                hash/count expectation is BANNED (recorded id 144).
  lint          §4 item 8 + PREV-5: L3 naked-status / L4 fragile-ref / L5
                duplicate-structured-value detection over the durable stores.
                DETECTION ONLY — emits a worklist of raw evidence lines for the
                model; no verdict strings, correction stays judgment.

Boundary (phase2 §1.3, §10 F2): a tool emits raw evidence, never an adjudication
verdict. reconstruct's three-state output and verify-volatile's mismatch exit are
deterministic instrument facts (did the world move / does fresh == quoted), not
staleness *calls* — the model dispositions the worklist.

Stdlib-only, python 3.9 target. All exec goes through span_lib.run_readonly (the
allowlisted, vector, never-shell exec path); git-in-a-named-repo is reached by
chdir into that repo around the call (run_readonly exposes no cwd — see the
span_lib-gap note in the WS-C report).
"""

import argparse
import json
import os
import re
import shlex
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import span_lib as sl  # noqa: E402  (sibling module; hyphenless name imports cleanly)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _run(runner, argv, budget=None, cwd=None):
    """Run `argv` through the read-only runner, optionally inside `cwd`.

    run_readonly has no cwd parameter (span_lib gap); we chdir around it so a
    `git -C <repo>`-style query can be reached without leaving the vetted exec
    path. The chdir is restored unconditionally. Returns (ReadonlyResult, err):
    err is set only when the requested cwd is unusable."""
    if cwd is not None:
        try:
            old = os.getcwd()
            os.chdir(cwd)
        except OSError as e:
            return None, f"cwd unusable: {cwd} ({e})"
        try:
            return runner(argv, budget=budget), None
        finally:
            os.chdir(old)
    return runner(argv, budget=budget), None


def _read_lines(path):
    """Read a text file into a list of (lineno, text). Missing/unreadable → []."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return list(enumerate(fh.read().splitlines(), start=1))
    except OSError:
        return []


def _durable_files(repo_root=None, memory_dir=None, slug=None):
    """The durable-store inventory for this session (span_lib F5 — the ONE
    declared set with its exclusions). Returns [(store_name, path)]."""
    return list(sl.iter_durable_files(slug=slug, repo_root=repo_root, memory_dir=memory_dir))


# ---------------------------------------------------------------------------
# Old-value grep — known-form normalization (spec 07 [F3])
# ---------------------------------------------------------------------------

_FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_PRNUM_RE = re.compile(r"^#?(\d+)$")


def value_patterns(value):
    """Compiled regexes for an OLD value, normalized to its known forms [F3]:
      - a full 40-hex sha → the full sha AND its 7- and 12-char short forms;
      - a PR/issue ref (#N or bare N) → both `#N` and word-bounded bare `N`;
      - anything else → the literal string.
    The grep is a FLOOR (semantic/prose synonyms are a stated residual)."""
    v = value.strip()
    pats = []
    m = _FULL_SHA_RE.match(v)
    if m:
        for form in {v, v[:12], v[:7]}:
            pats.append(re.compile(re.escape(form), re.IGNORECASE))
        return pats
    m = _PRNUM_RE.match(v)
    if m:
        n = m.group(1)
        pats.append(re.compile(r"#0*" + re.escape(n) + r"\b"))
        pats.append(re.compile(r"(?<!\d)" + re.escape(n) + r"(?!\d)"))
        return pats
    pats.append(re.compile(re.escape(v)))
    return pats


def grep_stores(value, files):
    """Return ['store:relpath:lineno', ...] where any normalized form of `value`
    appears. `files` is [(store, path)]. Reads the working-tree files directly
    (reading is not exec — the allowlist governs commands, not file reads)."""
    pats = value_patterns(value)
    hits = []
    for store, path in files:
        for lineno, text in _read_lines(path):
            if any(p.search(text) for p in pats):
                hits.append(f"{store}:{os.path.basename(path)}:{lineno}")
                break  # one hit per file is enough for the worklist
    return hits


# ---------------------------------------------------------------------------
# PREV-1 — reconstruct
# ---------------------------------------------------------------------------

Change = tuple  # (kind, entity, old, new, [stale_copies])


def _git_out(res):
    return (res.stdout or "").strip() if res else ""


def _resolve_since(runner, since, repo, budget):
    """Resolve `--since` to (since_sha, since_epoch, err). If `since` is a git
    ref we read its sha + commit-time; otherwise it is treated as a timestamp
    string (epoch parse best-effort) with no sha."""
    res, cwderr = _run(runner, ["git", "log", "-1", "--format=%H\t%ct", since], budget, cwd=repo)
    if cwderr:
        return None, None, cwderr
    if res and res.ran and res.returncode == 0 and _git_out(res):
        sha, _, ct = _git_out(res).partition("\t")
        try:
            return sha.strip(), float(ct.strip()), None
        except ValueError:
            return sha.strip(), None, None
    # Not a ref → maybe a timestamp. Parse a few common forms for the fs sweep.
    epoch = _parse_ts(since)
    if epoch is not None:
        return None, epoch, None
    err = (_git_out(res) or (res.stderr.strip() if res else "") or "not a ref or timestamp")
    return None, None, err


def _parse_ts(s):
    s = s.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    try:
        return float(s)
    except ValueError:
        return None


def _iso(epoch):
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _git_instrument(runner, since, since_sha, since_epoch, repo, budget, files):
    """git deltas since `since`: new commits + the HEAD sha advance (whose OLD
    value — the pre-session HEAD — is the staleness candidate). Returns
    (changes, commit_lines, failure_or_None)."""
    changes, commits = [], []
    if since_sha:
        rng = f"{since_sha}..HEAD"
        res, cwderr = _run(runner, ["git", "log", rng, "--format=%H\t%s"], budget, cwd=repo)
    else:
        res, cwderr = _run(runner, ["git", "log", f"--since={since}", "--format=%H\t%s"], budget, cwd=repo)
    if cwderr:
        return changes, commits, f"git: {cwderr}"
    if not res or not res.ran or res.returncode != 0:
        return changes, commits, f"git: {(res.stderr.strip() if res else 'no result') or 'git log failed'}"
    for line in _git_out(res).splitlines():
        sha, _, subj = line.partition("\t")
        if sha.strip():
            commits.append((sha.strip(), subj.strip()))
    # HEAD sha now
    head_res, _ = _run(runner, ["git", "log", "-1", "--format=%H"], budget, cwd=repo)
    head = _git_out(head_res)
    if head_res and head_res.returncode == 0 and since_sha and head and head != since_sha:
        stale = grep_stores(since_sha, files)
        changes.append(("git-head", f"HEAD ({repo or '.'})", since_sha, head, stale))
    return changes, commits, None


def _gh_candidate_prs(files):
    """PR/issue numbers NAMED in the durable stores (the (a) half of the F1
    bounded set)."""
    nums = set()
    ref = re.compile(r"(?:PR|pr|issue|#)\s*#?(\d+)")
    hashref = re.compile(r"#(\d+)")
    for _store, path in files:
        for _lineno, text in _read_lines(path):
            for m in hashref.finditer(text):
                nums.add(m.group(1))
    return nums


def _gh_instrument(runner, gh_repo, noun, since_epoch, files, budget):
    """gh state deltas for `noun` in {pr, issue} over the F1 bounded set:
    (a) refs named in the stores + (b) items updated in the session window.
    An item counts as CHANGED only if its updatedAt is within the window.
    Returns (changes, failure_or_None)."""
    if not gh_repo:
        return [], None  # no repo given → gh not applicable this session (not a failure)
    changes = []
    candidates = set(_gh_candidate_prs(files)) if noun == "pr" else set()
    # (b) session-window items — surfaces entities FIRST CREATED this session [F1]
    since_iso = _iso(since_epoch) if since_epoch else None
    list_argv = [noun, "list", "--repo", gh_repo, "--state", "all", "--json", "number"]
    if since_iso:
        list_argv += ["--search", f"updated:>={since_iso}"]
    res, _ = _run(runner, ["gh"] + list_argv, budget)
    if res and not res.allowed:
        return [], f"gh: not allowlisted: {res.reason}"
    if res and res.ran and res.returncode == 0:
        try:
            for row in json.loads(res.stdout or "[]"):
                candidates.add(str(row["number"]))
        except (ValueError, KeyError, TypeError) as e:
            return [], f"gh: unparseable {noun} list json ({e})"
    elif res and res.ran:
        return [], f"gh: {noun} list failed: {(res.stderr or '').strip() or res.returncode}"
    elif res and not res.ran:
        return [], f"gh: {noun} list not run: {res.reason}"
    for n in sorted(candidates, key=lambda x: int(x)):
        view = [noun, "view", n, "--repo", gh_repo, "--json", "number,state,updatedAt"]
        r, _ = _run(runner, ["gh"] + view, budget)
        if not r or not r.allowed:
            return [], f"gh: not allowlisted: {r.reason if r else 'no result'}"
        if not r.ran:
            return [], f"gh: {noun} view {n} not run: {r.reason}"
        if r.returncode != 0:
            return [], f"gh: {noun} view {n} failed: {(r.stderr or '').strip() or r.returncode}"
        try:
            obj = json.loads(r.stdout or "{}")
        except ValueError as e:
            return [], f"gh: unparseable {noun} view json ({e})"
        upd = _parse_ts(obj.get("updatedAt", "") or "")
        if since_epoch and upd is not None and upd < since_epoch:
            continue  # not updated this session → no delta
        state = obj.get("state", "?")
        old = "OPEN" if state in ("MERGED", "CLOSED") else "(prior)"
        stale = grep_stores(f"#{n}", files)
        changes.append((f"gh-{noun}", f"{noun.upper()} #{n}", old, state, stale))
    return changes, None


def _fs_instrument(since_epoch, files):
    """Durable-store files modified inside the session window (informational)."""
    if since_epoch is None:
        return []
    touched = []
    for store, path in files:
        try:
            if os.path.getmtime(path) >= since_epoch:
                touched.append(f"{store}:{os.path.basename(path)}")
        except OSError:
            continue
    return touched


def reconstruct(since, repo_root=None, memory_dir=None, slug=None, gh_repo=None,
                runner=sl.run_readonly, budget=None):
    """PREV-1. Returns a dict: status, changes, commits, fs_modified, failures."""
    if budget is None:
        budget = sl.Budget()
    repo = os.path.abspath(repo_root) if repo_root else None
    files = _durable_files(repo_root, memory_dir, slug)
    failures, changes, commits, fs_mod = [], [], [], []

    since_sha, since_epoch, since_err = _resolve_since(runner, since, repo, budget)
    if since_err:
        failures.append(f"git: since resolution: {since_err}")
    else:
        g_changes, commits, g_fail = _git_instrument(
            runner, since, since_sha, since_epoch, repo, budget, files)
        if g_fail:
            failures.append(g_fail)
        else:
            changes += g_changes

    for noun in ("pr", "issue"):
        gh_changes, gh_fail = _gh_instrument(runner, gh_repo, noun, since_epoch, files, budget)
        if gh_fail:
            failures.append(gh_fail)
        else:
            changes += gh_changes

    fs_mod = _fs_instrument(since_epoch, files)

    if failures:
        status = "INSPECTION-FAILED"
    elif changes:
        status = "CHANGES"
    else:
        status = "NO-CHANGES"
    return {"status": status, "changes": changes, "commits": commits,
            "fs_modified": fs_mod, "failures": failures}


def render_reconstruct(result):
    out = [result["status"]]
    for kind, entity, old, new, stale in result["changes"]:
        copies = ", ".join(stale) if stale else "none"
        out.append(f"CHANGE: {entity} {old}→{new}; stale copies: {copies}")
    if result["commits"]:
        out.append(f"new commits: {len(result['commits'])}")
        for sha, subj in result["commits"]:
            out.append(f"  {sha[:12]} {subj}")
    if result["fs_modified"]:
        out.append(f"durable-store files touched this session: {len(result['fs_modified'])}")
        for f in result["fs_modified"]:
            out.append(f"  {f}")
    for f in result["failures"]:
        out.append(f"INSPECTION-FAILED: {f}")
    if result["status"] == "CHANGES":
        out.append("(worklist above is informational — the model dispositions each; "
                   "old values legitimately appear in history/evidence, never rewrite those)")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# PREV-3 — verify-volatile
# ---------------------------------------------------------------------------

_SHELL_METACHARS = set("|&;<>`")
_HASH_CMDS = {"wc", "shasum", "sha256sum"}


def parse_battery(body_path):
    """Extract (command, expected) battery rows from a handoff body via the
    SINGLE shared parser `span_lib.parse_battery_block` — the executor
    (span-tool battery-run) and this seal verifier read rows through the same
    fenced-block logic, so they cannot drift (the divergence that let prose
    become live rows). Also reports whether a FIXITY-COMMAND loop is present.
    Returns (rows, has_fixity_loop); missing/unreadable body → ([], False)."""
    try:
        with open(body_path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return [], False
    rows = [(r["command"], r["expected"]) for r in sl.parse_battery_block(text)]
    has_fixity = "FIXITY-COMMAND" in text
    return rows, has_fixity


def _is_self_referential(argv, body_path):
    """True if the command hashes/counts the body file itself (recorded id 144
    — a value the fix changes, so it can never converge). BANNED as a battery
    expectation."""
    if not argv:
        return False
    base = os.path.basename(argv[0])
    if base not in _HASH_CMDS:
        return False
    body_base = os.path.basename(body_path)
    for tok in argv[1:]:
        t = os.path.expanduser(tok)
        if os.path.basename(t) == body_base or os.path.abspath(t) == os.path.abspath(body_path):
            return True
    return False


def _prepare_command(cmd):
    """(argv, cwd, reason). reason is set when the command cannot be vector-run
    through the allowlist: a shell construct (pipe/redirect/subshell/chain) or a
    tokenization failure. `git -C <repo> <sub>` is unwrapped to (argv=git <sub>,
    cwd=<repo>) so an in-a-named-repo read query is reachable (run_readonly has
    no cwd)."""
    if any(c in _SHELL_METACHARS for c in cmd) or "$(" in cmd or "${" in cmd:
        return None, None, "shell-construct"
    try:
        toks = shlex.split(cmd)
    except ValueError as e:
        return None, None, f"untokenizable ({e})"
    if not toks:
        return None, None, "empty"
    if len(toks) >= 4 and toks[0] == "git" and toks[1] == "-C":
        return ["git"] + toks[3:], os.path.expanduser(toks[2]), None
    return toks, None, None


def _within_roots(path, roots):
    """True iff realpath(path) (symlinks followed in every component) is inside
    some root. Empty roots → nothing is inside (fail CLOSED): with no declared
    repo we cannot bound a body-authored path, so it is DATA, never run."""
    rp = os.path.realpath(os.path.expanduser(path))
    for r in roots:
        rr = os.path.realpath(r)
        if rp == rr or rp.startswith(rr + os.sep):
            return True
    return False


def _run_gated(runner, argv, effective_cwd, roots, budget):
    """chdir into `effective_cwd` (if any), then gate on the READ-ONLY allowlist
    WITH `roots` and — only when allowed — run, all under the SAME cwd so a bare
    relative operand resolves identically at check time and run time (a bare
    `wc -c secret` where `secret -> ~/.ssh/...` is lexists-detected in the repo
    and realpath-contained, #3 round 2). Returns (res, refusal): refusal set (res
    None) when the command is refused before running; res set (refusal None) when
    it ran. The body is UNTRUSTED, so an out-of-roots operand dies here."""
    old = None
    try:
        if effective_cwd is not None:
            try:
                old = os.getcwd()
                os.chdir(effective_cwd)
            except OSError as e:
                return None, f"cwd unusable: {effective_cwd} ({e})"
        allowed, why = sl.is_allowed(argv, roots=roots)
        if not allowed:
            return None, f"non-allowlisted ({why})"
        return runner(argv, budget=budget, roots=roots), None
    finally:
        if old is not None:
            os.chdir(old)


def verify_volatile(body_path, repo_root=None, runner=sl.run_readonly, budget=None):
    """PREV-3. Returns a list of row dicts: command, expected, status, detail.
    status ∈ {match, mismatch, unverified-at-seal, banned-self-referential}.
    A `match` requires the command to have exited 0 AND its stdout to equal the
    quoted value — a nonzero-rc / timed-out / not-run command is always
    unverified-at-seal (#14), so a failed command's empty stdout never passes for
    an empty expectation.

    #3 (round 2): the handoff body is UNTRUSTED input, so every body-authored
    command is bound to `roots=[repo_root]` (the repo the body pertains to,
    resolved absolute) at BOTH the allowlist gate (sl.is_allowed) and exec
    (run_readonly). A file operand — absolute, `..`-climbing, or a bare filename
    naming an in-repo SYMLINK — whose realpath escapes roots is classified DATA
    and never run; a `git -C <dir>` whose target escapes roots is refused the same
    way (the -C target becomes the cwd, so it is bounded explicitly here). With no
    `repo_root` (roots empty) any operand-bearing or `git -C` command is refused —
    fail closed. Operand-free reads (`git log -1`, `gh pr view`) still run."""
    if budget is None:
        budget = sl.Budget()
    roots = [os.path.abspath(repo_root)] if repo_root else []
    rows, has_fixity = parse_battery(body_path)
    results = []
    for cmd, expected in rows:
        argv, cwd, reason = _prepare_command(cmd)
        if reason:
            results.append({"command": cmd, "expected": expected,
                            "status": "unverified-at-seal", "detail": reason})
            continue
        if _is_self_referential(argv, body_path):
            results.append({"command": cmd, "expected": expected,
                            "status": "banned-self-referential",
                            "detail": "expectation over the body's own bytes/hash (id 144)"})
            continue
        # Bound the effective cwd to roots. A body-authored `git -C <dir>` target
        # must realpath-resolve inside roots (it becomes the exec cwd, invisible
        # to is_allowed once unwrapped); a non-`-C` command runs in repo_root so
        # its bare relative operands resolve — and are contained — in the repo.
        if cwd is not None:
            if not _within_roots(cwd, roots):
                results.append({"command": cmd, "expected": expected,
                                "status": "unverified-at-seal",
                                "detail": f"git -C target escapes allowed roots: {cwd}"})
                continue
            effective_cwd = cwd
        else:
            effective_cwd = roots[0] if roots else None
        res, refusal = _run_gated(runner, argv, effective_cwd, roots, budget)
        if refusal:
            results.append({"command": cmd, "expected": expected,
                            "status": "unverified-at-seal", "detail": refusal})
            continue
        if res and getattr(res, "timed_out", False):
            results.append({"command": cmd, "expected": expected,
                            "status": "unverified-at-seal", "detail": "timeout"})
            continue
        if not res or not res.ran:
            results.append({"command": cmd, "expected": expected,
                            "status": "unverified-at-seal",
                            "detail": (res.reason if res else "no result")})
            continue
        # #14: a nonzero (or missing) return code means the command FAILED — its
        # empty stdout is "could not verify", never a match against an empty
        # expectation. A real match requires rc==0 AND stdout == expectation.
        if res.returncode != 0:
            stderr = (res.stderr or "").strip()
            detail = f"rc={res.returncode}"
            if stderr:
                detail += f"; stderr={stderr!r}"
            results.append({"command": cmd, "expected": expected,
                            "status": "unverified-at-seal", "detail": detail})
            continue
        actual = (res.stdout or "").strip()
        if actual == expected.strip():
            results.append({"command": cmd, "expected": expected,
                            "status": "match", "detail": ""})
        else:
            results.append({"command": cmd, "expected": expected,
                            "status": "mismatch", "detail": f"fresh={actual!r}"})
    if has_fixity:
        results.append({"command": "FIXITY-COMMAND block", "expected": "(manifest)",
                        "status": "unverified-at-seal",
                        "detail": "for-loop is a shell construct — verify via span-tool fixity"})
    return results


def render_verify(results):
    out = []
    for r in results:
        line = f"{r['status'].upper()}: {r['command']}   expected={r['expected']!r}"
        if r["detail"]:
            line += f"   {r['detail']}"
        out.append(line)
    hard = sum(1 for r in results if r["status"] in ("mismatch", "banned-self-referential"))
    flags = sum(1 for r in results if r["status"] == "unverified-at-seal")
    out.append(f"---- {len(results)} volatile token(s): {hard} drift/banned, {flags} unverified-at-seal")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# lint — L3 naked-status / L4 fragile-ref / L5 duplicate-structured-value
# ---------------------------------------------------------------------------

# Status vocabulary (spec 07 L1 set). UPPERCASE-only match — the corpus writes
# these markers in caps; that floor avoids "open the file" prose false positives.
STATUS_VOCAB = (
    "OPEN", "CLOSED", "MERGED", "LIVE", "PENDING", "SHIPPED", "RELEASED", "DONE",
    "DRAFT", "ACTIVE", "DEPRECATED", "SUPERSEDED", "HELD", "BLOCKED", "DECIDED",
    "COMPLETE", "WIP", "RESOLVED", "CANCELLED", "DEFERRED",
)
_STATUS_RE = re.compile(r"\b(" + "|".join(STATUS_VOCAB) + r")\b")
# an as-of stamp / verify command that redeems a status line (L3 exempt)
_ASOF_RE = re.compile(r"as[ -]of\b|verify:|\b\d{4}-\d{2}-\d{2}\b|@\s*[0-9a-f]{7,}", re.IGNORECASE)
# fragile-ref forms (L4)
_ITEM_RE = re.compile(r"\bitem\s+\d+\b", re.IGNORECASE)
_LINENUM_RE = re.compile(r"\.\w+:\d+\b|\blines?\s+\d+(?:-\d+)?\b|:\d+-\d+\b")
_TMP_RE = re.compile(r"/tmp/|\$TMPDIR\b")
# branch-prefix cross-refs; `docs`/`chore` omitted — they collide with the
# docs/ and chore/ DIRECTORY paths that pervade the stores (false-positive floor).
_BRANCH_RE = re.compile(r"\b(?:feat|fix|tune|refactor|perf)/[a-z0-9][a-z0-9-]*")
_REGREP_RE = re.compile(r"re-grep|00-index|as[ -]of", re.IGNORECASE)
# structured values (L5)
_VERSION_RE = re.compile(r"\bv?\d+\.\d+\.\d+\b")
_PR_RE = re.compile(r"#\d+\b")
_SHA_RE = re.compile(r"\b[0-9a-f]{7,40}\b")
# history/evidence context that legitimately restates values (L5/L3 skip)
_HISTORY_HEADING_RE = re.compile(r"histor|evidence|changelog|superseded|cross-exam", re.IGNORECASE)
_HISTORY_LINE_RE = re.compile(
    r"histor|superseded|kept for history|\(was:|SUPERSEDED|deprecated", re.IGNORECASE)

Finding = tuple  # (rule, store, path, lineno, match, text)


def _structured_values(text):
    vals = set()
    for m in _VERSION_RE.finditer(text):
        vals.add(("ver", m.group(0)))
    for m in _PR_RE.finditer(text):
        vals.add(("pr", m.group(0)))
    for m in _SHA_RE.finditer(text):
        s = m.group(0)
        if any(c in "abcdef" for c in s):  # skip pure-decimal counts/line numbers
            vals.add(("sha", s))
    return vals


def lint(repo_root=None, memory_dir=None, slug=None):
    """§4 item 8 + PREV-5. Returns [Finding]. Detection only, no verdict."""
    files = _durable_files(repo_root, memory_dir, slug)
    findings = []
    l5_index = {}  # value -> list of (store, path, lineno, text)
    for store, path in files:
        fenced = False
        section_is_history = False
        for lineno, text in _read_lines(path):
            stripped = text.lstrip()
            if stripped.startswith("```"):
                fenced = not fenced
                continue
            if stripped.startswith("#"):  # markdown heading updates section context
                section_is_history = bool(_HISTORY_HEADING_RE.search(text))
            if fenced:
                continue
            is_cmd_line = stripped.startswith("$") or "verify:" in text
            is_history = section_is_history or bool(_HISTORY_LINE_RE.search(text))

            # L3 — naked status (status word, no as-of stamp / verify on the line)
            m = _STATUS_RE.search(text)
            if m and not _ASOF_RE.search(text) and not is_cmd_line:
                findings.append(("L3", store, path, lineno, m.group(1), text.strip()))

            # L4 — fragile cross-references (skip fenced + command lines; F14)
            if not is_cmd_line:
                if _ITEM_RE.search(text):
                    findings.append(("L4", store, path, lineno, "item-N", text.strip()))
                if _LINENUM_RE.search(text) and not _REGREP_RE.search(text):
                    findings.append(("L4", store, path, lineno, "line-ref", text.strip()))
                if _TMP_RE.search(text):
                    findings.append(("L4", store, path, lineno, "tmp-path", text.strip()))
                if _BRANCH_RE.search(text):
                    findings.append(("L4", store, path, lineno, "branch-ref",
                                     _BRANCH_RE.search(text).group(0)))

            # L5 — duplicate structured value paired with status, outside history
            if not is_history and _STATUS_RE.search(text):
                for _vk, val in _structured_values(text):
                    l5_index.setdefault(val, []).append((store, path, lineno, text.strip()))

    for val, occ in l5_index.items():
        stores = {store for store, _p, _l, _t in occ}
        if len(stores) >= 2:
            for store, path, lineno, text in occ:
                findings.append(("L5", store, path, lineno, f"copy-suspect {val}", text))
    return findings


def render_lint(findings):
    if not findings:
        return "LINT: no findings (worklist empty)"
    out = []
    for rule, store, path, lineno, match, text in findings:
        out.append(f"LINT {rule} {store}:{os.path.basename(path)}:{lineno}  "
                   f"match={match}  | {text}")
    out.append(f"---- {len(findings)} lint worklist item(s) (informational; model dispositions)")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="span-changes",
        description="Staleness-prevention tooling (spec 07 PREV-1/3/5 + §4 item 8).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("reconstruct", help="PREV-1: deterministic session-change reconstruction")
    r.add_argument("--since", required=True, metavar="REF|TS",
                   help="session-start git ref or timestamp (bounds every instrument)")
    r.add_argument("--repo", metavar="DIR", help="repo root walked by git + the store sweep")
    r.add_argument("--memory-dir", metavar="DIR", help="project memory dir (durable store)")
    r.add_argument("--slug", metavar="SLUG", help="project slug (derives the memory dir)")
    r.add_argument("--gh-repo", metavar="OWNER/NAME", help="repo for gh PR/issue queries")

    v = sub.add_parser("verify-volatile", help="PREV-3: re-verify quoted volatile tokens at seal")
    v.add_argument("--body", required=True, metavar="PATH", help="handoff body to re-verify")
    v.add_argument("--repo", metavar="DIR", help="repo the body pertains to; bounds every "
                   "body-authored command's file operands (untrusted-body containment, #3)")

    l = sub.add_parser("lint", help="§4 item 8 + PREV-5: L3/L4/L5 de-stale detection")
    l.add_argument("--stores", action="store_true", help="run over the durable-store inventory")
    l.add_argument("--repo", metavar="DIR", help="repo root (durable store)")
    l.add_argument("--memory-dir", metavar="DIR", help="project memory dir (durable store)")
    l.add_argument("--slug", metavar="SLUG", help="project slug (derives the memory dir)")

    args = ap.parse_args(argv)

    if args.cmd == "reconstruct":
        result = reconstruct(args.since, repo_root=args.repo, memory_dir=args.memory_dir,
                             slug=args.slug, gh_repo=args.gh_repo)
        print(render_reconstruct(result))
        return 2 if result["status"] == "INSPECTION-FAILED" else 0

    if args.cmd == "verify-volatile":
        results = verify_volatile(args.body, repo_root=args.repo)
        print(render_verify(results))
        drift = any(r["status"] in ("mismatch", "banned-self-referential") for r in results)
        return 1 if drift else 0

    if args.cmd == "lint":
        findings = lint(repo_root=args.repo, memory_dir=args.memory_dir, slug=args.slug)
        print(render_lint(findings))
        return 0

    ap.error("unknown command")


if __name__ == "__main__":
    sys.exit(main())
