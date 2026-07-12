#!/usr/bin/env python3
"""Tests for span-changes — WS-C staleness-prevention tooling (spec 07 PREV-1/3/5).

Stdlib-only, self-contained: every test builds a tempfile tree (a real throwaway
git repo for the git instrument, canned runners for gh) and points
SPAN_STATE_DIR at it, so NO test reads or writes the real ~/.claude/span-state/
or any live memory store (OQ-6).

Run: python3 tools/test_span_changes.py
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc = _load("span_changes", "span-changes.py")
sl = _load("span_lib", "span_lib.py")

PASS = 0


def ok(cond, label, detail=""):
    global PASS
    if not cond:
        print(f"FAIL: {label}  {detail}")
        sys.exit(1)
    PASS += 1
    print(f"pass: {label}")


def _git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def _init_repo(repo):
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "commit.gpgsign", "false")


def _commit(repo, path, content, msg):
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full), exist_ok=True) if os.path.dirname(path) else None
    with open(full, "w") as fh:
        fh.write(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(content)


def _ro(stdout="", returncode=0, ran=True, allowed=True, timed_out=False, reason="ran",
        truncated=False):
    """Build a span_lib.ReadonlyResult for a canned gh response. ReadonlyResult
    carries a trailing `truncated` field (span_lib hardening); default it False."""
    return sl.ReadonlyResult(allowed, ran, returncode, stdout, "", reason, timed_out, truncated)


# ---------------------------------------------------------------------------


def test_reconstruct_git(tmp):
    """PREV-1 git: new commits + HEAD advance + old-value grep (short/full sha, F3)."""
    repo = os.path.join(tmp, "repo")
    mem = os.path.join(tmp, "mem")
    os.makedirs(repo)
    os.makedirs(mem)
    _init_repo(repo)
    since = _commit(repo, "README.md", "# hi\n", "initial")
    _commit(repo, "a.txt", "one\n", "c1")
    head = _commit(repo, "a.txt", "two\n", "c2")

    # a memory doc quotes the OLD (pre-session) HEAD in SHORT form
    _write(os.path.join(mem, "notes.md"), f"main is at {since[:7]} per the last handoff\n")

    res = sc.reconstruct(since, repo_root=repo, memory_dir=mem, runner=sl.run_readonly)
    ok(res["status"] == "CHANGES", "reconstruct: status CHANGES", res["status"])
    ok(len(res["commits"]) == 2, "reconstruct: 2 new commits since <since>", str(res["commits"]))
    head_changes = [c for c in res["changes"] if c[0] == "git-head"]
    ok(len(head_changes) == 1, "reconstruct: one HEAD-advance change")
    kind, entity, old, new, stale = head_changes[0]
    ok(old == since and new == head, "reconstruct: HEAD old=since new=head")
    ok(any("notes.md" in s for s in stale),
       "reconstruct: short-sha docs copy caught when instrument reports full sha [F3][g]", str(stale))


def test_reconstruct_no_change(tmp):
    """PREV-1: a session with no new commits + no gh exits quietly NO-CHANGES [e]."""
    repo = os.path.join(tmp, "repo2")
    mem = os.path.join(tmp, "mem2")
    os.makedirs(repo)
    os.makedirs(mem)
    _init_repo(repo)
    head = _commit(repo, "README.md", "# hi\n", "initial")
    res = sc.reconstruct(head, repo_root=repo, memory_dir=mem, runner=sl.run_readonly)
    ok(res["status"] == "NO-CHANGES", "reconstruct: NO-CHANGES when nothing moved [e]", res["status"])
    ok(res["changes"] == [], "reconstruct: no changes listed")
    ok(res["failures"] == [], "reconstruct: no failures")


def test_reconstruct_gh_merged(tmp):
    """PREV-1 gh: merged PR pre-state detected across TWO stores [a][b]; bounded
    set honored (unrelated repo PR not walked) [c]; first-created-this-session PR
    walked [F1][d]; gh failure → INSPECTION-FAILED not NO-CHANGES [F2][f]."""
    repo = os.path.join(tmp, "repo3")
    mem = os.path.join(tmp, "mem3")
    os.makedirs(repo)
    os.makedirs(mem)
    _init_repo(repo)
    since = _commit(repo, "README.md", "# see PR #35 and issue #40\n", "initial")
    # #35 named in a SECOND store too (the memory dir)
    _write(os.path.join(mem, "index.md"), "- span-handoff: PR #35 is OPEN, awaiting review\n")

    now = time.time()
    in_window = sc._iso(now + 10)
    before_window = sc._iso(now - 300000)  # earlier than --since (now-200000)
    calls = []

    def fake(argv, timeout=None, budget=None):
        calls.append(list(argv))
        exe = os.path.basename(argv[0])
        if exe == "git":
            return sl.run_readonly(argv, budget=budget)  # real git, tool has chdir'd in
        if exe == "gh":
            noun, verb = argv[1], argv[2]
            # pr list --search updated>=window → one PR FIRST CREATED this session (#99)
            if verb == "list" and noun == "pr":
                return _ro(stdout=json.dumps([{"number": 99}]))
            if verb == "list" and noun == "issue":
                return _ro(stdout=json.dumps([]))
            if verb == "view":
                n = argv[3]
                table = {
                    "35": {"number": 35, "state": "MERGED", "updatedAt": in_window},
                    "99": {"number": 99, "state": "OPEN", "updatedAt": in_window},
                    "40": {"number": 40, "state": "CLOSED", "updatedAt": before_window},
                }
                return _ro(stdout=json.dumps(table[n]))
        return _ro(allowed=False, ran=False, reason="unexpected")

    res = sc.reconstruct(sc._iso(now - 200000), repo_root=repo, memory_dir=mem,
                         gh_repo="zzyyfff/span", runner=fake)
    ok(res["status"] == "CHANGES", "reconstruct-gh: CHANGES", res["status"])
    pr35 = [c for c in res["changes"] if c[1] == "PR #35"]
    ok(len(pr35) == 1 and pr35[0][3] == "MERGED", "reconstruct-gh: PR #35 → MERGED [a]")
    ok(pr35[0][2] == "OPEN", "reconstruct-gh: PR #35 pre-state inferred OPEN")
    stale35 = pr35[0][4]
    ok(len(stale35) >= 2, "reconstruct-gh: #35 stale copies across TWO stores [a][b]", str(stale35))
    ok(any(c[1] == "PR #99" for c in res["changes"]),
       "reconstruct-gh: first-created-this-session PR #99 walked [F1][d]")
    ok(not any(c[1] == "PR #40" for c in res["changes"]),
       "reconstruct-gh: PR #40 (updated before window) NOT a delta")
    # bounded set: only repo-named/window numbers were viewed; no unrelated repo walk
    viewed = {argv[3] for argv in calls if argv[0] == "gh" and argv[2] == "view"}
    ok(viewed <= {"35", "99", "40"}, "reconstruct-gh: bounded entity set honored [c]", str(viewed))


def test_reconstruct_gh_failure(tmp):
    """PREV-1 [F2]: a gh failure yields INSPECTION-FAILED + nonzero, never
    NO-CHANGES — even when git found nothing."""
    repo = os.path.join(tmp, "repo4")
    mem = os.path.join(tmp, "mem4")
    os.makedirs(repo)
    os.makedirs(mem)
    _init_repo(repo)
    head = _commit(repo, "README.md", "PR #35\n", "initial")

    def fake(argv, timeout=None, budget=None):
        if os.path.basename(argv[0]) == "git":
            return sl.run_readonly(argv, budget=budget)
        return _ro(stdout="", returncode=1, ran=True, reason="ran")  # gh auth/rate-limit

    res = sc.reconstruct(head, repo_root=repo, memory_dir=mem,
                         gh_repo="zzyyfff/span", runner=fake)
    ok(res["status"] == "INSPECTION-FAILED",
       "reconstruct: gh failure → INSPECTION-FAILED not NO-CHANGES [F2][f]", res["status"])
    ok(any("gh:" in f for f in res["failures"]), "reconstruct: failure names the gh instrument")
    # CLI exit code is nonzero on inspection failure — reproduced hermetically via an
    # unresolvable --since (real git, no gh/network), which fails loud the same way.
    rc = sc.main(["reconstruct", "--since", "no-such-ref-xyz", "--repo", repo])
    ok(rc == 2, "reconstruct: CLI exit 2 on inspection failure", str(rc))


# ---------------------------------------------------------------------------


def test_verify_volatile(tmp):
    """PREV-3: match / mismatch(fail loud) / non-allowlisted flagged-not-run /
    shell-construct flagged / timeout flagged / self-referential banned."""
    repo = os.path.join(tmp, "vrepo")
    os.makedirs(repo)
    _init_repo(repo)
    head = _commit(repo, "README.md", "# hi\n", "initial")
    onelines = _git(repo, "log", "--oneline", "-1").stdout.strip()

    body = os.path.join(tmp, "body.md")
    _write(body, "\n".join([
        "# handoff",
        "```bash",
        f"git -C {repo} log --oneline -1   # expect: {onelines}",
        f"git -C {repo} log --oneline -1   # expect: deadbeef wrong subject",
        "python3 tools/test_x.py 2>&1 | tail -1   # expect: ALL 5 PASSED",
        "gh pr view 35 --repo zzyyfff/span --json state   # expect: MERGED",
        f"wc -c body.md   # expect: 999",
        "```",
        "",
    ]))

    def fake(argv, timeout=None, budget=None, roots=None):
        # gh row → simulate a TIMEOUT (allowlisted, ran, killed)
        if os.path.basename(argv[0]) == "gh":
            return _ro(stdout="", returncode=None, ran=True, timed_out=True, reason="timeout")
        return sl.run_readonly(argv, budget=budget, roots=roots)

    results = sc.verify_volatile(body, repo_root=repo, runner=fake)
    by_status = {}
    for r in results:
        by_status.setdefault(r["status"], []).append(r)

    ok(any(r["status"] == "match" for r in results),
       "verify-volatile: git -C unwrapped + matched fresh output")
    ok(any(r["status"] == "mismatch" for r in results),
       "verify-volatile: wrong expected → mismatch (fail loud)")
    nonallow = [r for r in results if r["status"] == "unverified-at-seal"
                and "non-allowlisted" not in r["detail"] and r["detail"] == "shell-construct"]
    ok(nonallow, "verify-volatile: piped python3 row → shell-construct flagged, not run")
    ok(any(r["status"] == "unverified-at-seal" and r["detail"] == "timeout" for r in results),
       "verify-volatile: gh timeout → unverified-at-seal (timeout)")
    ok(any(r["status"] == "banned-self-referential" for r in results),
       "verify-volatile: wc on the body itself → banned-self-referential [id 144]")
    # exit code: any mismatch/banned → nonzero. Use a LOCAL-ONLY body (the CLI runs
    # the real allowlist runner; no gh/network row so the test stays hermetic).
    body_cli = os.path.join(tmp, "body_cli.md")
    _write(body_cli, "\n".join([
        "```bash",
        f"git -C {repo} log --oneline -1   # expect: deadbeef definitely-wrong",
        "```", "",
    ]))
    rc = sc.main(["verify-volatile", "--body", body_cli, "--repo", repo])
    ok(rc == 1, "verify-volatile: CLI nonzero when drift/banned present", str(rc))


def test_verify_volatile_nonzero_rc(tmp):
    """PREV-3 (#14): a FAILED command (nonzero rc) with EMPTY stdout must NOT be
    reported `match` against an empty expectation — it is unverified-at-seal with
    the return code in the detail. A real match requires rc==0 AND stdout equal."""
    repo = os.path.join(tmp, "rcrepo")
    os.makedirs(repo)
    _init_repo(repo)
    _commit(repo, "README.md", "# hi\n", "initial")
    # `git log <bad-ref>` exits 128 with empty stdout — the exact false-match trap.
    body = os.path.join(tmp, "rcbody.md")
    _write(body, "\n".join([
        "```bash",
        f"git -C {repo} log --oneline no-such-ref-xyz   # expect:",
        "```", "",
    ]))
    results = sc.verify_volatile(body, repo_root=repo)
    ok(len(results) == 1, "verify-volatile #14: one battery row parsed", str(results))
    r = results[0]
    ok(r["status"] != "match",
       "verify-volatile #14: a failed command is NEVER reported match", r["status"])
    ok(r["status"] == "unverified-at-seal",
       "verify-volatile #14: nonzero-rc empty-stdout → unverified-at-seal", r["status"])
    ok("rc=" in r["detail"],
       "verify-volatile #14: detail carries the failing return code", r["detail"])


def test_verify_volatile_non_allowlisted(tmp):
    """PREV-3: a non-allowlisted single command is FLAGGED and NOT run."""
    body = os.path.join(tmp, "body2.md")
    _write(body, "```bash\ncurl https://example.com   # expect: ok\n```\n")
    ran = []

    def fake(argv, timeout=None, budget=None):
        ran.append(list(argv))
        return sl.run_readonly(argv, budget=budget)

    results = sc.verify_volatile(body, runner=fake)
    ok(len(results) == 1 and results[0]["status"] == "unverified-at-seal",
       "verify-volatile: curl flagged unverified-at-seal")
    ok("non-allowlisted" in results[0]["detail"], "verify-volatile: reason = non-allowlisted")
    ok(ran == [], "verify-volatile: non-allowlisted command was NEVER handed to the runner")


# ---------------------------------------------------------------------------


def test_verify_volatile_roots(tmp):
    """PREV-3 (#3 round 2): a body command reading OUTSIDE the repo root is
    refused unverified-at-seal and NEVER handed to the runner — whether via an
    absolute path, a bare-name in-repo symlink pointing outside, or a `git -C`
    target that escapes roots. An in-repo read still executes."""
    repo = os.path.join(tmp, "rootrepo")
    outside = os.path.join(tmp, "outsidestore")
    os.makedirs(repo)
    os.makedirs(outside)
    _init_repo(repo)
    _commit(repo, "README.md", "# hi\n", "initial")
    with open(os.path.join(repo, "count.txt"), "w") as fh:
        fh.write("abc")  # 3 bytes, in-repo
    secret = os.path.join(outside, "id_rsa")
    with open(secret, "w") as fh:
        fh.write("PRIVATE-KEY-MATERIAL\n")
    os.symlink(secret, os.path.join(repo, "leak"))  # repo/leak -> outside/id_rsa

    ran = []

    def fake(argv, timeout=None, budget=None, roots=None):
        ran.append(list(argv))
        return sl.run_readonly(argv, budget=budget, roots=roots)

    body = os.path.join(tmp, "rootbody.md")
    _write(body, "\n".join([
        "```bash",
        "wc -c count.txt   # expect: 3",                            # in-repo → runs
        "grep -R needle /etc/passwd   # expect: root",              # absolute outside → refused
        "wc -c leak   # expect: 20",                                # bare symlink outside → refused
        f"git -C {outside} log --oneline -1   # expect: whatever",  # git -C escapes roots → refused
        "```", "",
    ]))
    results = sc.verify_volatile(body, repo_root=repo, runner=fake)

    inrepo = [r for r in results if r["command"].startswith("wc -c count.txt")][0]
    ok(inrepo["status"] in ("match", "mismatch"),
       "verify-volatile roots: in-repo read executed (not refused)", inrepo["status"])
    for needle in ("grep -R needle /etc/passwd", "wc -c leak", f"git -C {outside}"):
        r = [x for x in results if x["command"].startswith(needle)][0]
        ok(r["status"] == "unverified-at-seal",
           f"verify-volatile roots: out-of-roots read refused ({needle})", r["status"])
    ok(ran == [["wc", "-c", "count.txt"]],
       "verify-volatile roots: only the in-repo read reached the runner", str(ran))


def test_lint_l3(tmp):
    """L3 naked-status: a status word with no as-of stamp fires; a stamped one
    is exempt; a code line is skipped."""
    mem = os.path.join(tmp, "lmem")
    os.makedirs(mem)
    _write(os.path.join(mem, "a.md"), "\n".join([
        "The migration is SHIPPED and running.",           # L3 fires
        "The rollout is LIVE as of 2026-07-01.",            # exempt (date)
        "State is PENDING; verify: git status.",            # exempt (verify:)
        "```",
        "echo MERGED  # code block, DONE",                  # skipped (fenced)
        "```",
        "",
    ]))
    findings = sc.lint(memory_dir=mem)
    l3 = [f for f in findings if f[0] == "L3"]
    ok(any(f[4] == "SHIPPED" for f in l3), "L3: naked SHIPPED flagged")
    ok(not any(f[4] == "LIVE" for f in l3), "L3: 'as of <date>' exempts LIVE")
    ok(not any(f[4] == "PENDING" for f in l3), "L3: 'verify:' exempts PENDING")
    ok(not any(f[4] in ("MERGED", "DONE") for f in l3), "L3: fenced code block skipped [F14]")


def test_lint_l4(tmp):
    """L4 fragile-ref: item-N / line-ref / tmp path / branch ref fire; the
    re-grep caveat exempts a line-ref; fenced + command lines are skipped [F14]."""
    mem = os.path.join(tmp, "lmem4")
    os.makedirs(mem)
    _write(os.path.join(mem, "b.md"), "\n".join([
        "See item 5 above for the rationale.",                       # item-N
        "Anchored at SKILL.md:412 (re-grep before editing).",        # line-ref BUT exempt
        "Pointer at parser.py:189 in the body.",                     # line-ref fires
        "Scratch lives in /tmp/span-run for now.",                   # tmp path
        "Built on feat/mechanization-phase.",                        # branch ref
        "```",
        "grep -n foo bar.py:42  # item 9 in code",                   # skipped (fenced)
        "```",
        "$ ls docs/foo:12   # command line, item 3",                 # skipped ($ cmd)
        "",
    ]))
    findings = sc.lint(memory_dir=mem)
    l4 = [f for f in findings if f[0] == "L4"]
    matches = {f[4] for f in l4}
    lines = {f[3] for f in l4}
    ok("item-N" in matches, "L4: 'item 5' fragile ref flagged")
    ok("tmp-path" in matches, "L4: /tmp path flagged")
    ok("branch-ref" in matches, "L4: branch name cross-ref flagged")
    ok(any(f[4] == "line-ref" and f[3] == 3 for f in l4), "L4: bare line-ref (parser.py:189) flagged")
    ok(not any(f[4] == "line-ref" and f[3] == 2 for f in l4),
       "L4: re-grep caveat exempts the SKILL.md:412 line-ref [F14]")
    # fenced (line 7) and $-command (line 9) never contribute
    ok(7 not in lines and 9 not in lines, "L4: fenced + command lines skipped [F14]", str(lines))


def test_lint_l5(tmp):
    """L5 duplicate-structured-value: same value+status in >1 store → copy-suspect;
    a history-section restatement is NOT flagged."""
    mem = os.path.join(tmp, "lmem5")
    repo = os.path.join(tmp, "lrepo5")
    os.makedirs(mem)
    os.makedirs(repo)
    # same version+status in TWO stores (memory + repo CHANGELOG)
    _write(os.path.join(mem, "c.md"), "Release v0.5.3 is LIVE in production.\n")
    _write(os.path.join(repo, "CHANGELOG.md"), "\n".join([
        "## Current",
        "v0.5.3 is LIVE — the shipped tag.",         # duplicate → copy-suspect
        "## History",
        "v0.5.3 was SHIPPED historically (superseded).",  # history section → NOT flagged
        "",
    ]))
    findings = sc.lint(repo_root=repo, memory_dir=mem)
    l5 = [f for f in findings if f[0] == "L5"]
    ok(any("v0.5.3" in f[4] for f in l5), "L5: v0.5.3 across two stores → copy-suspect")
    stores = {f[1] for f in l5}
    ok(len(stores) >= 2, "L5: flagged in both stores", str(stores))
    # the history-section line (repo-changelog line 4) must not be among the copy-suspects
    ok(not any(f[1] == "repo-changelog" and f[3] == 4 for f in l5),
       "L5: history-section restatement excluded")


def test_lint_no_verdict(tmp):
    """The lint worklist carries evidence, never a verdict string (boundary)."""
    mem = os.path.join(tmp, "lmem6")
    os.makedirs(mem)
    _write(os.path.join(mem, "d.md"), "Task is DONE.\n")
    out = sc.render_lint(sc.lint(memory_dir=mem))
    banned = ("STALE", "VERDICT", "FAIL:", "PASS:", "BAD", "WRONG")
    ok(not any(b in out for b in banned), "lint: worklist has no verdict string", out)


# ---------------------------------------------------------------------------


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["SPAN_STATE_DIR"] = os.path.join(tmp, "span-state")
        test_reconstruct_git(tmp)
        test_reconstruct_no_change(tmp)
        test_reconstruct_gh_merged(tmp)
        test_reconstruct_gh_failure(tmp)
        test_verify_volatile(tmp)
        test_verify_volatile_nonzero_rc(tmp)
        test_verify_volatile_non_allowlisted(tmp)
        test_verify_volatile_roots(tmp)
        test_lint_l3(tmp)
        test_lint_l4(tmp)
        test_lint_l5(tmp)
        test_lint_no_verdict(tmp)
    print(f"\nALL {PASS} ASSERTIONS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
