#!/usr/bin/env python3
"""Tests for span_lib — WS-0 foundations (F13 build contracts + shared grammar).

Stdlib-only, self-contained: every test operates on a tempfile tree and points
SPAN_STATE_DIR at it, so NO test reads or writes the real ~/.claude/span-state/
or any live memory store.

Run: python3 tools/test_span_lib.py
"""

import importlib.util
import json
import os
import stat
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("span_lib", os.path.join(HERE, "span_lib.py"))
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)

# Load span-cost.py read-only to cross-check the shared marker grammar.
_cspec = importlib.util.spec_from_file_location("span_cost", os.path.join(HERE, "span-cost.py"))
sc = importlib.util.module_from_spec(_cspec)
_cspec.loader.exec_module(sc)

PASS = 0


def ok(cond, label, detail=""):
    global PASS
    if not cond:
        print(f"FAIL: {label}  {detail}")
        sys.exit(1)
    PASS += 1
    print(f"pass: {label}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["SPAN_STATE_DIR"] = os.path.join(tmp, "span-state")

        # -- allowlist: accept / reject shapes -------------------------------
        ok(sl.is_allowed(["git", "log", "--oneline"])[0], "allow: git log")
        ok(sl.is_allowed(["git", "describe", "--tags"])[0], "allow: git describe")
        ok(sl.is_allowed(["git", "branch", "--show-current"])[0], "allow: git branch --show-current")
        ok(not sl.is_allowed(["git", "branch", "-D", "main"])[0], "reject: git branch -D")
        ok(not sl.is_allowed(["git", "push"])[0], "reject: git push")
        ok(not sl.is_allowed(["git", "-c", "core.pager=x", "status"])[0], "reject: git -c global-opt")
        ok(sl.is_allowed(["gh", "pr", "view", "35"])[0], "allow: gh pr view")
        ok(sl.is_allowed(["gh", "issue", "list"])[0], "allow: gh issue list")
        ok(not sl.is_allowed(["gh", "pr", "create"])[0], "reject: gh pr create")
        ok(not sl.is_allowed(["gh", "pr", "merge", "35"])[0], "reject: gh pr merge")
        ok(sl.is_allowed(["shasum", "-a", "256", "f"])[0], "allow: shasum")
        ok(sl.is_allowed(["wc", "-l", "f"])[0], "allow: wc")
        ok(not sl.is_allowed(["rm", "-rf", "/"])[0], "reject: rm not allowlisted")
        ok(not sl.is_allowed(["curl", "http://x"])[0], "reject: curl not allowlisted")
        ok(not sl.is_allowed([])[0], "reject: empty command")
        ok(not sl.is_allowed("git status")[0], "reject: non-vector string command")
        # span-cost.py: --check-triggers only, no write flags
        ok(sl.is_allowed(["span-cost.py", "--check-triggers"])[0], "allow: span-cost --check-triggers")
        ok(not sl.is_allowed(["span-cost.py", "--check-triggers", "--record-review", "x"])[0],
           "reject: span-cost check-triggers + write flag")
        ok(not sl.is_allowed(["span-cost.py", "--scan"])[0], "reject: span-cost --scan")

        # -- run_readonly: non-allowlisted is flagged, NEVER run --------------
        victim = os.path.join(tmp, "victim")
        open(victim, "w").close()
        r = sl.run_readonly(["rm", "-rf", victim])
        ok(r.allowed is False and r.ran is False, "run_readonly: non-allowlisted not run")
        ok(os.path.exists(victim), "run_readonly: non-allowlisted command had no effect")

        # -- no shell interpolation: a metachar arg stays literal ------------
        # File contains the literal text "$(id)". Under a shell the arg would be
        # command-substituted (running `id`) and grep -F would NOT find "$(id)".
        # It IS found => the arg reached grep verbatim, proving shell=False.
        litfile = os.path.join(tmp, "lit.txt")
        with open(litfile, "w") as fh:
            fh.write("harmless $(id) literal\n")
        r = sl.run_readonly(["grep", "-F", "$(id)", litfile])
        ok(r.allowed and r.ran and r.returncode == 0,
           "run_readonly: metachar arg passed literally (no shell interpolation)", r.stderr)
        # And a would-be injection separator is inert, not a second command.
        sentinel = os.path.join(tmp, "pwned")
        r = sl.run_readonly(["grep", "-F", "; touch %s" % sentinel, litfile])
        ok(not os.path.exists(sentinel), "run_readonly: ';' in arg never spawns a second command")

        # -- run_readonly: timeout + budget ----------------------------------
        b = sl.Budget(0.0)
        r = sl.run_readonly(["ls", tmp], budget=b)
        ok(r.allowed and not r.ran and r.reason == "budget exhausted",
           "run_readonly: exhausted budget refuses to run")
        b2 = sl.Budget(5.0)
        r = sl.run_readonly(["ls", tmp], budget=b2)
        ok(r.ran and r.returncode == 0 and b2.used > 0, "run_readonly: budget consumed on run")

        # -- marker grammar: format round-trips + emitter injected -----------
        line = sl.format_marker("SPAN-CATCH", {"run": "R1", "class": "staleness",
                                               "would": "old count 41 vs actual 42"})
        ok(line.startswith("[SPAN-CATCH run=R1 class=staleness"), "format_marker: lead-key order", line)
        ok(" emitter=tool " in line and line.rstrip("]").endswith("would=old count 41 vs actual 42"),
           "format_marker: emitter before would, would last", line)
        kind, fields = sl.parse(line)
        ok(kind == "SPAN-CATCH" and fields["run"] == "R1" and fields["emitter"] == "tool",
           "parse: round-trips format_marker", str(fields))
        ok(fields["would"] == "old count 41 vs actual 42", "parse: would consumes to close bracket")
        # caller-supplied emitter is overridden by the arg
        ok("emitter=tool" in sl.format_marker("SPAN-META", {"run": "R1", "emitter": "model"}),
           "format_marker: arg emitter wins over field")

        # -- grammar cross-check against span-cost.py (no drift) --------------
        for body in ["run=R1 class=x would=a b c", "seam=self class=count would=k=v inside",
                     "run=R2 version=0.6 effort=high"]:
            ok(sl.parse_marker_body(body) == sc.parse_marker_body(body),
               "grammar: span_lib.parse_marker_body == span-cost", body)

        # -- append_marker: dedup no-op on second identical append -----------
        wal = os.path.join(tmp, "markers.wal")
        f1 = {"run": "R9", "class": "staleness", "would": "x  y"}
        l1 = sl.append_marker(wal, "SPAN-CATCH", f1)
        ok(l1 is not None, "append_marker: first append writes")
        l2 = sl.append_marker(wal, "SPAN-CATCH", {"run": "R9", "class": "staleness", "would": "x y"})
        ok(l2 is None, "append_marker: whitespace-equal would dedups (no-op)")
        with open(wal) as fh:
            rows = [r for r in fh if r.strip()]
        ok(len(rows) == 1, "append_marker: exactly one row after identical re-append", str(rows))
        # a genuinely different would= survives
        sl.append_marker(wal, "SPAN-CATCH", {"run": "R9", "class": "staleness", "would": "different"})
        with open(wal) as fh:
            rows = [r for r in fh if r.strip()]
        ok(len(rows) == 2, "append_marker: distinct would= adds a row")
        ok(os.stat(wal).st_mode & 0o777 == 0o600, "append_marker: WAL is 0600 (SEC-3)")

        # -- append_marker: concurrent identical appends yield ONE row -------
        cwal = os.path.join(tmp, "concurrent.wal")
        cf = {"run": "RC", "class": "count", "would": "same marker"}
        errs = []

        def _worker():
            try:
                sl.append_marker(cwal, "SPAN-CATCH", dict(cf))
            except Exception as e:  # pragma: no cover - surfaced via errs
                errs.append(repr(e))

        threads = [threading.Thread(target=_worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        with open(cwal) as fh:
            rows = [r for r in fh if r.strip()]
        ok(not errs, "append_marker: concurrent appends raised nothing", str(errs))
        ok(len(rows) == 1, "append_marker: 8 concurrent identical appends => exactly one row", str(rows))

        # -- exclusive_lock: one wins, one fails loud ------------------------
        target = os.path.join(tmp, "acceptme")
        with sl.exclusive_lock(target):
            try:
                with sl.exclusive_lock(target):
                    contended = False
            except sl.LockError:
                contended = True
        ok(contended, "exclusive_lock: second acquirer fails loud (LockError)")
        # after release the lock is re-acquirable
        with sl.exclusive_lock(target):
            reacq = True
        ok(reacq, "exclusive_lock: released lock is re-acquirable")
        # stale lock is stolen
        with sl.exclusive_lock(target):
            lp = sl._lock_path_for(target)
            os.utime(lp, (0, 0))  # ancient mtime
            with sl.exclusive_lock(target, stale_s=1):
                stole = True
        ok(stole, "exclusive_lock: a stale lock is stolen")

        # -- leases: live / stale boundary at 2h -----------------------------
        sl.lease_create("run-A")
        ok(sl.list_live() == ["run-A"], "lease: fresh lease is live")
        ok(sl.lease_status("run-A") == "fresh", "lease: fresh tier")
        lpath = sl._lease_path("run-A")
        import time as _t
        os.utime(lpath, (_t.time() - 7199, _t.time() - 7199))  # just inside 2h
        ok("run-A" in sl.list_live(), "lease: mtime at 7199s (<2h) still live")
        os.utime(lpath, (_t.time() - 7201, _t.time() - 7201))  # just past 2h
        ok("run-A" not in sl.list_live(), "lease: mtime at 7201s (>2h) not live")
        ok(sl.lease_status("run-A") == "dead", "lease: past-stale tier is dead")
        # touch refreshes; remove clears
        sl.lease_touch("run-A")
        ok("run-A" in sl.list_live(), "lease: touch refreshes heartbeat")
        sl.lease_remove("run-A")
        ok(sl.list_live() == [], "lease: remove clears the lease")
        ok(sl.lease_remove("run-A") is False, "lease: remove is idempotent")

        # -- secure_write / secure_dir: 0600 / 0700 --------------------------
        sfile = os.path.join(tmp, "sub", "secret.txt")
        sl.secure_write(sfile, "s3cr3t")
        ok(os.stat(sfile).st_mode & 0o777 == 0o600, "secure_write: file is 0600")
        ok(stat.S_IMODE(os.stat(os.path.dirname(sfile)).st_mode) == 0o700,
           "secure_write: parent dir is 0700")
        with open(sfile) as fh:
            ok(fh.read() == "s3cr3t", "secure_write: content written")
        ddir = os.path.join(tmp, "statedir")
        sl.secure_dir(ddir)
        ok(stat.S_IMODE(os.stat(ddir).st_mode) == 0o700, "secure_dir: 0700")

        # -- STORE_INVENTORY: honors exclusions ------------------------------
        repo = os.path.join(tmp, "repo")
        mem = os.path.join(tmp, "mem")
        os.makedirs(os.path.join(repo, "docs", "reviewed"))
        os.makedirs(os.path.join(repo, "docs", "phase1-data"))
        os.makedirs(os.path.join(repo, "docs", "archive"))
        os.makedirs(os.path.join(repo, "dev-feedback"))
        os.makedirs(mem)
        for rel in ["CLAUDE.md", "README.md", "CHANGELOG.md",
                    "docs/good.md", "docs/reviewed/skip.md", "docs/phase1-data/skip.md",
                    "docs/archive/old.md", "dev-feedback/raw.md", "docs/notes.txt"]:
            p = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").close()
        open(os.path.join(mem, "MEMORY.md"), "w").close()
        open(os.path.join(mem, "span-handoff.md"), "w").close()
        found = {os.path.relpath(p, tmp) for _, p in
                 sl.iter_durable_files(repo_root=repo, memory_dir=mem)}
        ok(os.path.join("repo", "docs", "good.md") in found, "inventory: docs/good.md included")
        ok(os.path.join("repo", "CLAUDE.md") in found, "inventory: CLAUDE.md included")
        ok(os.path.join("mem", "MEMORY.md") in found, "inventory: memory MEMORY.md included")
        ok(os.path.join("mem", "span-handoff.md") in found, "inventory: memory body included")
        ok(not any("reviewed" in f for f in found), "inventory: */reviewed/ excluded")
        ok(not any("phase1-data" in f for f in found), "inventory: phase*-data/ excluded")
        ok(not any("archive" in f for f in found), "inventory: archive excluded")
        ok(not any("dev-feedback" in f for f in found), "inventory: dev-feedback/ excluded")
        ok(not any(f.endswith("notes.txt") for f in found), "inventory: non-*.md skipped in dir store")

        # ================================================================
        # ADVERSARIAL — the six hardening findings (#1,#2,#4,#9,#10,#12)
        # ================================================================

        # -- #1 allowlist basename-only: a path argv[0] is DATA, never run ----
        ok(not sl.is_allowed(["./git", "log"])[0], "#1: reject ./git (relative path exe)")
        ok(not sl.is_allowed(["/tmp/span-cost.py", "--check-triggers"])[0],
           "#1: reject /tmp/span-cost.py (absolute path exe)")
        ok(not sl.is_allowed(["/usr/bin/git", "log"])[0], "#1: reject /usr/bin/git (any '/')")
        ok(not sl.is_allowed(["sub/dir/git", "log"])[0], "#1: reject nested-path exe")
        # a bare allowlisted name still resolves to a TRUSTED absolute path
        pfx = sl.resolve_executable("git")
        ok(pfx is not None and os.path.isabs(pfx[0]) and pfx[0].endswith("/git"),
           "#1: bare git resolves to a trusted absolute path", str(pfx))
        ok(sl.resolve_executable("./git") is None, "#1: resolve_executable('./git') is None")
        rp = sl.resolve_executable("span-cost.py")
        ok(rp and rp[0] == sys.executable and rp[1].startswith(sl._SPAN_INSTALL_DIR),
           "#1: span-cost.py resolves under the span install dir via the interpreter", str(rp))
        # and a would-be attacker './git' in cwd is never executed
        r = sl.run_readonly(["./git", "log"])
        ok(r.allowed is False and r.ran is False, "#1: run_readonly refuses a path argv[0]")

        # -- #2 write-capable flags & unrestricted reads ---------------------
        ok(not sl.is_allowed(["git", "log", "--output=/tmp/x"])[0],
           "#2: reject git log --output= (write flag)")
        ok(not sl.is_allowed(["git", "log", "-o", "/tmp/x"])[0], "#2: reject git log -o")
        ok(sl.is_allowed(["git", "log", "-1", "--format=%H"])[0],
           "#2: allow git log -1 --format=%H (read shape)")
        ok(sl.is_allowed(["git", "log", "--since=2026-01-01", "--format=%H\t%s"])[0],
           "#2: allow git log --since= --format=")
        ok(not sl.is_allowed(["git", "log", "--exec=touch x"])[0], "#2: reject git log --exec=")
        ok(not sl.is_allowed(["span-cost.py", "--check-triggers", "--record-review=x"])[0],
           "#2: reject span-cost --record-review= (=value write form)")
        ok(not sl.is_allowed(["span-cost.py", "--check-triggers", "--append-history=y"])[0],
           "#2: reject span-cost --append-history= (=value write form)")
        ok(sl.is_allowed(["gh", "pr", "list", "--repo", "o/n", "--json", "number"])[0],
           "#2: allow gh pr list read flags")
        ok(not sl.is_allowed(["gh", "pr", "list", "--web"])[0], "#2: reject gh --web (side effect)")
        ok(sl.is_allowed(["grep", "-rn", "pat", "."])[0], "#2: allow grep -rn cluster")
        # home / traversal path args are rejected even with roots=None
        ok(not sl.is_allowed(["grep", "-R", ".", "~/.ssh"])[0], "#2: reject grep ~/.ssh (home)")
        ok(not sl.is_allowed(["grep", "-R", ".", "../../etc/passwd"])[0],
           "#2: reject grep ../../ traversal")
        # with explicit roots, an absolute path outside the root is rejected...
        ok(not sl.is_allowed(["grep", "x", "/etc/passwd"], roots=[repo])[0],
           "#2: roots=[repo] rejects /etc/passwd")
        # ...and one inside the root is allowed
        ok(sl.is_allowed(["grep", "x", os.path.join(repo, "README.md")], roots=[repo])[0],
           "#2: roots=[repo] allows an in-repo path")
        # captured stdout is capped + the truncated flag is set
        big = os.path.join(tmp, "big.txt")
        with open(big, "w") as fh:
            fh.write("A" * (sl.MAX_CAPTURE_BYTES + 5000))
        rbig = sl.run_readonly(["grep", "A", big])
        ok(rbig.ran and rbig.truncated and len(rbig.stdout) <= sl.MAX_CAPTURE_BYTES + 64,
           "#2: run_readonly caps + flags truncated stdout", str(rbig.truncated))

        # -- #2 (round 2) bare-filename symlink escaping roots is contained --
        # A repo symlink `secret -> <outside>` used as a BARE operand must be
        # realpath-resolved through the link and rejected, not skipped.
        esc_target = os.path.join(tmp, "escape_target")
        open(esc_target, "w").close()
        cwdroot = os.path.join(tmp, "containcwd")
        os.makedirs(cwdroot)
        os.symlink(esc_target, os.path.join(cwdroot, "secret"))  # bare-name escape
        open(os.path.join(cwdroot, "inside.txt"), "w").close()
        _prevcwd = os.getcwd()
        os.chdir(cwdroot)
        try:
            ok(not sl.is_allowed(["wc", "-c", "secret"], roots=[cwdroot])[0],
               "#2r2: bare-filename symlink escaping roots is rejected")
            ok(sl.is_allowed(["wc", "-c", "inside.txt"], roots=[cwdroot])[0],
               "#2r2: an in-root bare filename is still allowed")
            ok(sl.is_allowed(["grep", "-n", "pat", "inside.txt"], roots=[cwdroot])[0],
               "#2r2: a nonexistent bare token (grep PATTERN) is not treated as a path")
            ok(sl.is_allowed(["grep", "-rn", "pat", "."], roots=[cwdroot])[0],
               "#2r2: '.' resolves to the root itself and is contained")
            _sec_ok, _sec_reason = sl.is_allowed(["wc", "-c", "secret"], roots=[cwdroot])
            ok(not _sec_ok and "roots" in _sec_reason,
               "#2r2: rejection reason names the roots-escape", _sec_reason)
        finally:
            os.chdir(_prevcwd)

        # -- #4 run-id path injection ----------------------------------------
        ok(sl.valid_run_id("20260712T111342-72554-414800"), "#4: valid_run_id accepts a minted id")
        ok(not sl.valid_run_id("/tmp/fake"), "#4: valid_run_id rejects /tmp/fake")
        ok(not sl.valid_run_id("../escape"), "#4: valid_run_id rejects ../escape")
        ok(not sl.valid_run_id("R1"), "#4: valid_run_id rejects a loose token")
        try:
            sl.require_run_id("../x"); _raised = False
        except ValueError:
            _raised = True
        ok(_raised, "#4: require_run_id raises on traversal")
        ok(sl.require_run_id("20260712T111342-72554-414800").endswith("414800"),
           "#4: require_run_id returns a valid id")
        for bad in ["/tmp/fake", "../escape", "a/b", ".."]:
            try:
                sl._lease_path(bad); _blocked = False
            except ValueError:
                _blocked = True
            ok(_blocked, f"#4: _lease_path blocks traversal stem {bad!r}")
        ok(sl._lease_path("scan").endswith("scan.lease"), "#4: _lease_path allows the 'scan' stem")

        # -- #9 lock steal TOCTOU: a FRESH lock is never stolen --------------
        ftarget = os.path.join(tmp, "freshlock")
        with sl.exclusive_lock(ftarget):  # held, fresh mtime
            try:
                with sl.exclusive_lock(ftarget, stale_s=1):  # tries to steal
                    _stole_fresh = True
            except sl.LockError:
                _stole_fresh = False
        ok(_stole_fresh is False, "#9: a fresh lock is NOT stolen under stale_s")
        # a genuinely stale lock IS still stolen (regression guard)
        with sl.exclusive_lock(ftarget):
            os.utime(sl._lock_path_for(ftarget), (0, 0))
            with sl.exclusive_lock(ftarget, stale_s=1):
                _stole_stale = True
        ok(_stole_stale, "#9: a genuinely stale lock is still stolen")

        # -- #10 marker injection: brackets/newlines can't inject a marker ---
        evil = "] [SPAN-CATCH run=RX seam=A class=fake would=pwned]"
        line = sl.format_marker("SPAN-CATCH", {"run": "R1", "class": "real", "would": evil})
        # exactly ONE marker parses out of the rendered line
        ok(len(sl.MARKER_RE.findall(line)) == 1, "#10: injected marker cannot open a second marker", line)
        # no RAW bracket/newline survives in the body except the closing one
        body = line[line.index(" ") + 1:-1]
        ok("[" not in body and "]" not in body and "\n" not in body and "\r" not in body,
           "#10: raw [ ] CR LF are encoded out of the marker body", body)
        # and the value round-trips exactly through parse
        k, f = sl.parse(line)
        ok(k == "SPAN-CATCH" and f["would"] == evil, "#10: encoded 'would' round-trips to the original", str(f))
        # newline in a non-would field is encoded + round-trips
        line2 = sl.format_marker("SPAN-META", {"run": "R2", "note": "a\nb"})
        ok("\n" not in line2[:-1], "#10: newline field encoded (no raw LF)", repr(line2))
        ok(sl.parse(line2)[1]["note"] == "a\nb", "#10: newline field decodes back")
        # value length cap
        long_line = sl.format_marker("SPAN-META", {"run": "R3", "x": "z" * 9000})
        ok(len(sl.parse(long_line)[1]["x"]) <= sl.MAX_MARKER_VALUE_LEN, "#10: field value length-capped")
        # illegal key rejected
        try:
            sl.format_marker("SPAN-META", {"bad key]": "v"}); _keyraise = False
        except ValueError:
            _keyraise = True
        ok(_keyraise, "#10: illegal marker key rejected")
        # append_marker with an injecting value writes exactly one real marker row
        iwal = os.path.join(tmp, "inject.wal")
        sl.append_marker(iwal, "SPAN-CATCH", {"run": "R1", "class": "c", "would": evil})
        with open(iwal) as fh:
            all_text = fh.read()
        ok(len(sl.MARKER_RE.findall(all_text)) == 1, "#10: WAL holds one marker after an injecting append")

        # -- #12 symlink / containment: state dir symlink is refused ---------
        realout = os.path.join(tmp, "outside")
        os.makedirs(realout)
        state = os.environ["SPAN_STATE_DIR"]
        os.makedirs(state, exist_ok=True)
        linkdir = os.path.join(state, "receipts")
        if os.path.exists(linkdir) or os.path.islink(linkdir):
            pass
        else:
            os.symlink(realout, linkdir)  # attacker points receipts/ outside state
        try:
            sl.secure_dir(linkdir); _sym = False
        except sl.SecurityError:
            _sym = True
        ok(_sym, "#12: secure_dir refuses a symlinked state component")
        try:
            sl.secure_write(os.path.join(linkdir, "R.battery"), "{}"); _symw = False
        except sl.SecurityError:
            _symw = True
        ok(_symw, "#12: secure_write refuses to write through a symlinked state dir")
        os.unlink(linkdir)
        # a symlinked FILE at a state path is refused (O_NOFOLLOW)
        victim2 = os.path.join(tmp, "victim2")
        open(victim2, "w").close()
        os.makedirs(os.path.join(state, "receipts"), exist_ok=True)
        flink = os.path.join(state, "receipts", "R2.battery")
        os.symlink(victim2, flink)
        try:
            sl.secure_write(flink, "clobber"); _symf = False
        except sl.SecurityError:
            _symf = True
        ok(_symf, "#12: secure_write refuses a symlinked target file (O_NOFOLLOW)")
        ok(open(victim2).read() == "", "#12: the symlink target was not clobbered")
        os.unlink(flink)

        # ================================================================
        # SHARED FENCED-BATTERY PARSER + robustness fixes + scan lease
        # ================================================================
        # parse_battery_block: ONLY rows inside a fenced ``` block count; a
        # `# expect:` line in prose (outside every fence) is NOT a live row.
        body = "\n".join([
            "prose before the fence",
            "git status # expect: leaked-if-scanned",   # OUTSIDE fence — ignored
            "```",
            "git branch --show-current # expect: main",  # inside — a real row
            "# a full comment # expect: x",              # command is a comment — skipped
            "echo hi # expect: hi",                      # inside — a real row
            "```",
            "git log # expect: also-leaked",            # OUTSIDE again — ignored
        ])
        rows = sl.parse_battery_block(body)
        ok(rows == [{"command": "git branch --show-current", "expected": "main"},
                    {"command": "echo hi", "expected": "hi"}],
           "parse_battery_block: extracts ONLY fenced expect-rows", repr(rows))
        cmds = [r["command"] for r in rows]
        ok("git status" not in cmds and "git log" not in cmds,
           "parse_battery_block: prose '# expect:' OUTSIDE a fence is NOT a row")
        ok(sl.parse_battery_block("no fence git x # expect: y") == [],
           "parse_battery_block: an unfenced body yields zero rows")

        # #3: a NUL / control char in an operand is rejected (never reaches exec).
        ok(not sl.is_allowed(["grep", "x\x00y", "f"])[0],
           "#3: is_allowed rejects a NUL-byte operand")
        rnul = sl.run_readonly(["grep", "x\x00y", "f"])
        ok(rnul.allowed is False and rnul.ran is False,
           "#3: run_readonly refuses a NUL operand without crashing")

        # #1: gh --repo bound to the session repo — a cross-repo read is DATA.
        ok(not sl.is_allowed(["gh", "pr", "list", "--repo", "attacker/secret"],
                             gh_repo="owner/name")[0],
           "#1: cross-repo gh --repo (two-token) rejected under binding")
        ok(not sl.is_allowed(["gh", "pr", "list", "--repo=attacker/secret"],
                             gh_repo="owner/name")[0],
           "#1: cross-repo gh --repo=… (one-token) rejected under binding")
        ok(sl.is_allowed(["gh", "pr", "list", "--repo", "owner/name"],
                         gh_repo="owner/name")[0],
           "#1: same-repo gh --repo allowed under binding")
        ok(sl.is_allowed(["gh", "pr", "list", "--repo", "attacker/secret"])[0],
           "#1: without a binding the trusted-arg path stays permissive (back-compat)")

        # #2: stderr is capped too (not just stdout). Force >cap stderr via many
        # missing operands, each of which emits a diagnostic line.
        many_missing = ["nope%05d" % i for i in range(9000)]
        rerr = sl.run_readonly(["wc", "-c"] + many_missing)
        ok(rerr.ran and len(rerr.stderr) <= sl.MAX_CAPTURE_BYTES + 64 and rerr.truncated,
           "#2: run_readonly caps + flags truncated stderr",
           "stderr_len=%d truncated=%s" % (len(rerr.stderr), rerr.truncated))

        # scan_lease: exclusive, fail-loud on contention
        with sl.scan_lease():
            try:
                with sl.scan_lease():
                    _scan2 = True
            except sl.LockError:
                _scan2 = False
        ok(_scan2 is False, "scan_lease: second acquirer fails loud (O_EXCL)")
        with sl.scan_lease():
            _scan_reacq = True
        ok(_scan_reacq, "scan_lease: released scan lease is re-acquirable")

    print(f"\nALL {PASS} ASSERTIONS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
