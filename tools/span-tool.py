#!/usr/bin/env python3
"""span-tool — the A1e helper CLI (WS-A) for span's 0.6.0 build.

The §4 item 1–7 helpers plus the SEC guard/filter tools that SKILL.md calls, as
argparse SUBCOMMANDS (`span-tool <sub>` — the natural shape for 7+ verbs). Every
subcommand imports the shared primitives from span_lib (WS-0): the read-only exec
allowlist, atomic dedup-keyed marker append, exclusive locks, leases, secure
0600/0700 writes, and the durable-store inventory.

Stdlib-only, python 3.9 target — no third-party deps ever enter span's runtime path.

Contract discipline (the ratified tool→model boundary, phase2 §1.3 / §10 F2):
- A tool emits RAW evidence — observed-vs-expected text, facts, counts-with-basis —
  never an adjudication verdict. The model judges. No PASS/FAIL string crosses the
  boundary for a judgment output (battery meaning, findings, staleness).
- The SOLE exceptions are deterministic safety interlocks over independently verified
  typed predicates: `terminal-state`'s live-count and `fixity`'s row-count assertion.
  These MAY print a computed safe/not-safe conclusion but MUST print the underlying
  facts beside it; any model-supplied input is rendered attested-by-model, never
  verified.
- Fixity is fail-closed: a zero-row compare THROWS (never prints CLEAN); the manifest
  row-count must equal the artifact-count or it throws.
- Sender/body-authored commands are DATA until they match span_lib.READONLY_ALLOWLIST;
  they are exec'd as an argv vector (never shell=True), so no shell interpolation of
  body content is possible; verify-from-body PARSES body literals as data and never
  executes the body's command block (SEC-5 CRITICAL).

Subcommands: fixity {generate,verify,verify-from-body} · checkslug · terminal-state ·
accept · mark · battery-run · worldstate · census · filter-findings.
"""

import argparse
import contextlib
import fnmatch
import glob as globmod
import hashlib
import importlib.util
import json
import os
import re
import shlex
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("span_lib", os.path.join(HERE, "span_lib.py"))
sl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sl)


class SpanToolError(RuntimeError):
    """A fail-closed reject: a structural violation the tool refuses to paper over
    (zero-row fixity, row!=file, missing/ambiguous target, absent receipt). Callers
    (and main) surface it as a SPAN-FATAL nonzero exit."""


# ---------------------------------------------------------------------------
# Shared low-level helpers
# ---------------------------------------------------------------------------

FIXITY_LINE_RE = re.compile(r"^sha256=([0-9a-f]{64}) size=([0-9]+) path=(/.*)$")
ACCEPTANCE_RE = re.compile(r"^(ACCEPTANCE:\s*)(pending|receiving|received)\b(.*)$")
STATE_FIELD_RE = re.compile(r"(state\s*[:=]\s*)(\w+)", re.IGNORECASE)
_RESERVED_MARKER_KEYS = frozenset(
    {"verdict", "status", "pass", "fail", "passed", "failed", "result", "ok"}
)
# valid marker states span-start/span-receive write on the acceptance line
_ACCEPT_STATES = ("pending", "receiving", "received")


def sha256_file(path):
    """Full sha256 hex digest of a file, streamed (never load a whole artifact)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# A run id turned into a path component must be traversal-free. Receipt paths gate
# on span_lib.require_run_id (a strictly-minted run id — finding #4); the looser
# marker/ledger/finding stores accept any safe single component (e.g. 'scan',
# 'codex-findings') but never '/', '..', NUL, or a dotfile.
_SAFE_COMPONENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _safe_component(run):
    if (not isinstance(run, str) or run in ("", ".", "..")
            or "/" in run or os.sep in run or ".." in run or "\0" in run
            or not _SAFE_COMPONENT_RE.match(run)):
        raise SpanToolError(f"unsafe run/path component: {run!r}")
    return run


def _require_run_id(run):
    """Gate a receipt-path run id on the strict minted shape (finding #4:
    run=/tmp/fake must raise, not escape)."""
    try:
        sl.require_run_id(run)
    except ValueError as exc:
        raise SpanToolError(str(exc))
    return run


def _default_wal(run):
    return os.path.join(sl.state_dir(), "markers", f"{_safe_component(run)}.wal")


def _battery_receipt_path(run):
    return os.path.join(sl.receipts_dir(), f"{_require_run_id(run)}.battery")


def _bg_ledger_path(run):
    return os.path.join(sl.state_dir(), "ledgers", f"{_safe_component(run)}.bgtasks")


def _fsync_dir(d):
    """Best-effort fsync of a directory so a rename/create inside it survives a
    crash (the metadata durability half of an atomic replace)."""
    try:
        dfd = os.open(d, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# fixity — generate / verify / verify-from-body (fail-closed, SEC-2 + SEC-5)
# ---------------------------------------------------------------------------


def fixity_generate(out, files, require=None):
    """Write a fixity manifest for `files`. Fail-closed: every path must be an
    absolute regular file with no newline; the written row-count must equal the
    file-count or it throws; a `require` min-set (if given) must be a subset of
    `files`. Returns the list of manifest lines."""
    if not files:
        raise SpanToolError("fixity generate: no files given (empty set never CLEAN)")
    seen = set()
    lines = []
    for path in files:
        if not path.startswith("/"):
            raise SpanToolError(f"fixity generate: path not absolute: {path!r}")
        if "\n" in path or "\r" in path:
            raise SpanToolError(f"fixity generate: newline in path rejected: {path!r}")
        if not os.path.isfile(path):
            raise SpanToolError(f"fixity generate: not a regular file: {path!r}")
        if path in seen:
            raise SpanToolError(f"fixity generate: duplicate path: {path!r}")
        seen.add(path)
        size = os.path.getsize(path)
        lines.append(f"sha256={sha256_file(path)} size={size} path={path}")
    if len(lines) != len(files):
        raise SpanToolError("fixity generate: manifest row count != artifact count")
    _assert_min_set(lines, require, where="generate")
    sl.secure_write(out, "\n".join(lines) + "\n")
    return lines


def _parse_manifest_lines(raw_lines, where):
    """Parse manifest text lines into [(sha, size, path)]. A line that does not
    match the strict shape is a fail-closed error (never skipped)."""
    parsed = []
    for ln in raw_lines:
        ln = ln.rstrip("\n")
        if not ln.strip():
            continue
        m = FIXITY_LINE_RE.match(ln)
        if not m:
            raise SpanToolError(f"fixity {where}: malformed manifest line: {ln!r}")
        parsed.append((m.group(1), int(m.group(2)), m.group(3)))
    return parsed


def _assert_min_set(manifest_lines, require, where):
    """Every path in `require` must appear as a manifest row path. Fatal if absent
    (SEC-2 item 4 min-set: the handoff body + MEMORY.md must be pinned)."""
    if not require:
        return
    present = set()
    for ln in manifest_lines:
        m = FIXITY_LINE_RE.match(ln.rstrip("\n"))
        if m:
            present.add(m.group(3))
    for req in require:
        if req not in present:
            raise SpanToolError(
                f"fixity {where}: required min-set path absent from manifest: {req!r}"
            )


def _compare_rows(rows):
    """Recompute each (sha,size,path) row against disk. Returns a list of mismatch
    dicts (raw facts, no verdict). Fail-closed: zero rows throws."""
    if not rows:
        raise SpanToolError("fixity verify: zero rows — a zero-row compare is never CLEAN")
    mismatches = []
    for sha, size, path in rows:
        if not os.path.isfile(path):
            mismatches.append({"path": path, "reason": "missing", "expected_sha": sha,
                               "expected_size": size, "actual_sha": None, "actual_size": None})
            continue
        actual_sha = sha256_file(path)
        actual_size = os.path.getsize(path)
        if actual_sha != sha or actual_size != size:
            mismatches.append({"path": path, "reason": "changed", "expected_sha": sha,
                               "expected_size": size, "actual_sha": actual_sha,
                               "actual_size": actual_size})
    return mismatches


def fixity_verify(manifest, require=None):
    """Verify a manifest file against disk. Fail-closed on zero rows / malformed
    line / min-set absent. Returns (row_count, mismatches)."""
    with open(manifest, "r", encoding="utf-8") as fh:
        raw = fh.readlines()
    rows = _parse_manifest_lines(raw, where="verify")
    _assert_min_set([f"sha256={s} size={z} path={p}" for s, z, p in rows], require, "verify")
    return len(rows), _compare_rows(rows)


def extract_fixity_rows_from_body(body_text):
    """Extract fixity EXPECTED rows from a handoff body AS DATA. Only lines matching
    the strict full-digest shape are taken; the FIXITY-COMMAND block (a for-loop
    that may embed `$(…)`) is NEVER located, tokenized, or executed — SEC-5 CRITICAL.
    Even a path literal carrying `$(…)` is treated as an inert filename string."""
    rows = []
    for ln in body_text.splitlines():
        m = FIXITY_LINE_RE.match(ln.strip())
        if m:
            rows.append((m.group(1), int(m.group(2)), m.group(3)))
    return rows


def fixity_verify_from_body(body_path, require=None):
    """Parse the body's FIXITY-EXPECTED rows as data and recompute each with the
    tool's own loop (never the body's command block). Fail-closed identically to
    `verify`. Returns (row_count, mismatches)."""
    with open(body_path, "r", encoding="utf-8") as fh:
        body = fh.read()
    rows = extract_fixity_rows_from_body(body)
    _assert_min_set([f"sha256={s} size={z} path={p}" for s, z, p in rows], require,
                    "verify-from-body")
    return len(rows), _compare_rows(rows)


def _print_fixity_result(row_count, mismatches):
    """Interlock output: a computed CLEAN/MISMATCH over the typed row-count predicate,
    with the underlying facts (count + every mismatch) printed beside it."""
    if not mismatches:
        print(f"FIXITY CLEAN — {row_count} rows, {row_count} artifacts verified")
        return 0
    print(f"FIXITY MISMATCH — {len(mismatches)} of {row_count} rows differ:")
    for m in mismatches:
        if m["reason"] == "missing":
            print(f"  MISSING  path={m['path']}  expected sha256={m['expected_sha']}")
        else:
            print(f"  CHANGED  path={m['path']}")
            print(f"    expected sha256={m['expected_sha']} size={m['expected_size']}")
            print(f"    actual   sha256={m['actual_sha']} size={m['actual_size']}")
    return 2


def cmd_fixity(args):
    if args.fixity_cmd == "generate":
        lines = fixity_generate(args.out, args.files, require=args.require)
        print(f"FIXITY GENERATED — {len(lines)} rows -> {args.out}")
        return 0
    if args.fixity_cmd == "verify":
        n, mm = fixity_verify(args.manifest, require=args.require)
        return _print_fixity_result(n, mm)
    if args.fixity_cmd == "verify-from-body":
        # finding #13: a body carries no TRUSTED artifact count, so a hostile 1-row
        # body would otherwise pass CLEAN. --require is the enforcement path and is
        # MANDATORY here — the receive skill passes the required min-set (body,
        # MEMORY.md, canonical); every named path MUST appear as a verified row.
        if not args.require:
            raise SpanToolError(
                "fixity verify-from-body: --require <abs...> is mandatory (the body's "
                "row count is untrusted; name the min-set — body, MEMORY.md, canonical "
                "— so a 1-row body can never pass CLEAN; finding #13)"
            )
        n, mm = fixity_verify_from_body(args.body, require=args.require)
        return _print_fixity_result(n, mm)
    raise SpanToolError("fixity: no subcommand")


# ---------------------------------------------------------------------------
# checkslug — SEC-1 slug format + identity binding (fail-closed, no auto-repair)
# ---------------------------------------------------------------------------

SLUG_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")


def check_slug(slug, first_span=False, projects_dir=None):
    """Validate a project slug (SEC-1). `[a-z0-9-]`, len ≤64, no lead/trail hyphen,
    non-empty. Identity binding: ~/.claude/projects/<slug> must exist OR first_span
    must be declared. Raises SpanToolError on any reject (never auto-repairs)."""
    if not slug:
        raise SpanToolError("invalid project slug: empty")
    if len(slug) > 64:
        raise SpanToolError(f"invalid project slug: length {len(slug)} > 64")
    if not SLUG_RE.match(slug):
        raise SpanToolError(f"invalid project slug '{slug}' (allowed [a-z0-9-], no lead/trail hyphen)")
    base = projects_dir or os.path.expanduser("~/.claude/projects")
    proj = os.path.join(base, slug)
    if os.path.isdir(proj):
        return proj
    if first_span:
        return proj
    raise SpanToolError(
        f"slug '{slug}' has no project dir at {proj}; pass --first-span to declare a "
        f"first-ever span for this project (a misdirected write must be loud)"
    )


def cmd_checkslug(args):
    proj = check_slug(args.slug, first_span=args.first_span)
    if os.path.isdir(proj):
        print(f"SLUG OK — {args.slug} (project dir present: {proj})")
    else:
        print(f"SLUG OK — {args.slug} (first-span declared; will create {proj})")
    return 0


# ---------------------------------------------------------------------------
# terminal-state — deterministic clear-safety interlock (OQ-1, boundary conv. 4)
# ---------------------------------------------------------------------------


def terminal_state(run):
    """Compute clear-safety over span's OWN typed predicates: non-stale leases for
    OTHER runs (span_lib.list_live) + this run's background-task ledger. Returns
    (safe: bool, facts: dict). The conclusion is honest about its basis — it is NOT
    the harness's running-task table (span has no API for that)."""
    other_live = [r for r in sl.list_live() if r != run and r != "scan"]
    ledger = _bg_ledger_path(run)
    bg_tasks = []
    if os.path.isfile(ledger):
        with open(ledger, "r", encoding="utf-8") as fh:
            bg_tasks = [ln.strip() for ln in fh if ln.strip()]
    running = len(other_live) + len(bg_tasks)
    return running == 0, {"other_live_leases": other_live, "bg_tasks": bg_tasks,
                          "running": running}


def cmd_terminal_state(args):
    safe, facts = terminal_state(args.run)
    n = facts["running"]
    if safe:
        print("safe (0 running)")
    else:
        print(f"not safe ({n} running)")
    # underlying facts printed BESIDE the conclusion (boundary conv. 4)
    print(f"  live leases (other runs): {facts['other_live_leases'] or '[]'}")
    print(f"  bg-task-ledger (run {args.run}): {len(facts['bg_tasks'])} "
          f"{facts['bg_tasks'] or '[]'}")
    print("  basis: span's own leases + bg-task ledger — NOT a harness task table")
    return 0 if safe else 3


# ---------------------------------------------------------------------------
# accept — two-phase transactional acceptance flip + pointer (PREV-2, 05 §5.2B)
# ---------------------------------------------------------------------------


def _find_acceptance_line(body_text):
    """Return (line, state) for the single ACCEPTANCE line, else raise (refuse on
    zero or multiple — an ambiguous body is never flipped)."""
    hits = [ln for ln in body_text.splitlines() if ACCEPTANCE_RE.match(ln)]
    if len(hits) != 1:
        raise SpanToolError(
            f"accept: expected exactly one ACCEPTANCE line, found {len(hits)}"
        )
    m = ACCEPTANCE_RE.match(hits[0])
    return hits[0], m.group(2)


def _find_pointer_line(memory_text, body_filename):
    """Return the single MEMORY.md pointer line whose markdown link target equals
    `body_filename` (basename), else raise (zero or multiple → refuse, F8)."""
    target = f"({body_filename})"
    hits = [ln for ln in memory_text.splitlines() if target in ln]
    if len(hits) != 1:
        raise SpanToolError(
            f"accept: expected exactly one MEMORY.md pointer for {body_filename}, "
            f"found {len(hits)}"
        )
    line = hits[0]
    states = STATE_FIELD_RE.findall(line)
    if len(states) != 1:
        raise SpanToolError(
            f"accept: pointer line has {len(states)} 'state' fields (need exactly one): {line!r}"
        )
    return line


def _atomic_overwrite(path, content):
    """Crash-atomic full-file replace (finding #6): write a sibling temp file in the
    SAME dir, fsync it, then os.replace (an atomic rename on the same filesystem). A
    crash at any point leaves the ORIGINAL fully intact — never a truncated handoff,
    which an in-place open(path,'w') would produce. Preserves the target's mode."""
    d = os.path.dirname(path) or "."
    try:
        mode = os.stat(path).st_mode & 0o777
    except FileNotFoundError:
        mode = 0o644
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".span-accept-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    # best-effort: fsync the directory so the rename itself survives a crash
    _fsync_dir(d)


def _atomic_line_replace(path, old_line, new_line):
    """CAS full-LINE replace under the caller's lock (finding #7). EXACTLY ONE line of
    the file must EQUAL `old_line` — a whole-line match over the \\n-split content,
    never a substring. A decoy such as `NOTE ACCEPTANCE: receiving run=R` (which merely
    CONTAINS the real acceptance line) is therefore never rewritten; only the single
    line the parser matched flips. Post-write it verifies the old line is gone and the
    new line sits at exactly the matched index, then commits via a crash-atomic
    temp+fsync+rename (#6). Module-level so tests can monkeypatch a simulated write fail.

    Splitting on "\\n" (not splitlines) and re-joining is byte-preserving for span's
    \\n-delimited bodies: a trailing element after the final newline round-trips intact."""
    with open(path, "r", encoding="utf-8") as fh:
        content = fh.read()
    lines = content.split("\n")
    idxs = [i for i, ln in enumerate(lines) if ln == old_line]
    if len(idxs) != 1:
        raise SpanToolError(
            f"accept CAS: expected exactly one line equal to the target in {path}, "
            f"found {len(idxs)} (a substring match is never accepted — finding #7)"
        )
    i = idxs[0]
    lines[i] = new_line
    updated = "\n".join(lines)
    post = updated.split("\n")
    if post[i] != new_line or any(ln == old_line for ln in post):
        raise SpanToolError(
            f"accept CAS: post-replace verify failed in {path} (old line still present "
            f"or new line not at the matched index)"
        )
    _atomic_overwrite(path, updated)


def _build_acceptance_line(old_line, new_state, run, ts, battery=None):
    m = ACCEPTANCE_RE.match(old_line)
    prefix = m.group(1)
    line = f"{prefix}{new_state} {ts} run={run}"
    if battery:
        line += f" battery={battery}"
    return line


def accept(body_path, phase, run=None, battery=None, memory_path=None, ts=None):
    """Two-phase acceptance — a crash-atomic convenience WRITER, not a gate.
    `receiving`: body-only single-line flip (pending->receiving). `received`:
    body + MEMORY.md pointer flipped in ONE locked critical section, CAS
    pre-validated, verify-or-rollback so body and pointer never disagree.
    `--battery`/`--memory` are honest required inputs (the model supplies its
    adjudicated count; the tool never fabricates one). Returns a dict of the
    rewritten lines."""
    ts = ts or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(body_path, "r", encoding="utf-8") as fh:
        body_text = fh.read()
    old_body_line, cur_state = _find_acceptance_line(body_text)
    run = run or _extract_run(old_body_line)
    if not run:
        raise SpanToolError("accept: no run id (not on the ACCEPTANCE line, and --run absent)")

    if phase == "receiving":
        # state machine (finding #5): only pending -> receiving. An already-receiving
        # body is an exact idempotent no-op (no re-stamp); a received body is NEVER
        # downgraded back to receiving.
        if cur_state == "receiving":
            print(old_body_line)
            return {"body_line": old_body_line, "idempotent": True}
        if cur_state != "pending":
            raise SpanToolError(
                f"accept receiving: illegal transition {cur_state!r}->receiving "
                f"(only pending->receiving; a received body is never downgraded)"
            )
        new_body_line = _build_acceptance_line(old_body_line, "receiving", run, ts)
        with sl.exclusive_lock(body_path, wait_s=0.0):
            _atomic_line_replace(body_path, old_body_line, new_body_line)
        print(new_body_line)
        return {"body_line": new_body_line}

    # phase == received
    if not battery:
        raise SpanToolError("accept --phase received: --battery <counts> is required "
                            "(the model supplies its adjudicated count; the tool never "
                            "fabricates a pass ratio)")
    if memory_path is None:
        raise SpanToolError("accept --phase received: --memory <MEMORY.md path> is required")
    with open(memory_path, "r", encoding="utf-8") as fh:
        memory_text = fh.read()
    body_filename = os.path.basename(body_path)
    old_ptr_line = _find_pointer_line(memory_text, body_filename)
    m = STATE_FIELD_RE.search(old_ptr_line)
    ptr_state = m.group(2)
    new_ptr_line = old_ptr_line[: m.start()] + m.group(1) + "received" + old_ptr_line[m.end():]
    new_body_line = _build_acceptance_line(old_body_line, "received", run, ts, battery=battery)

    # A body that ALREADY carries 'received' short-circuits (finding #5): either a
    # fully-committed transaction (exact idempotent no-op) or an interrupted one
    # (body flipped, pointer behind) that we roll the pointer forward to complete.
    if cur_state == "received":
        if ptr_state == "received":
            # fully-committed transaction: exact idempotent no-op
            print(old_body_line)
            print(old_ptr_line)
            return {"body_line": old_body_line, "pointer_line": old_ptr_line,
                    "idempotent": True}
        # body received but pointer behind: an interrupted transaction. Roll the
        # pointer forward alone to complete it — no body re-stamp.
        with sl.exclusive_lock(memory_path, wait_s=0.0):
            _atomic_line_replace(memory_path, old_ptr_line, new_ptr_line)
        print(old_body_line)
        print(new_ptr_line)
        return {"body_line": old_body_line, "pointer_line": new_ptr_line, "completed": True}

    # state machine (finding #5): a body still at pending never jumps straight to
    # received — it must pass through receiving first.
    if cur_state == "pending":
        raise SpanToolError(
            "accept received: illegal transition pending->received "
            "(must pass through receiving first; run accept --phase receiving)"
        )

    # a genuine receiving->received flip.
    # one critical section covers BOTH writes. It is keyed to the SORTED set of the
    # body path AND the MEMORY.md path (finding #6 composite key) so two different
    # bodies that share one MEMORY.md serialize (last-writer-wins can never lose a
    # pointer flip); sorted acquisition order makes the nested locks deadlock-free.
    with contextlib.ExitStack() as _locks:
        for _k in sorted({body_path, memory_path}):
            _locks.enter_context(sl.exclusive_lock(_k, wait_s=0.0))
        # CAS pre-validate BOTH targets still present before writing EITHER (F6/F8)
        with open(body_path, "r", encoding="utf-8") as fh:
            if old_body_line not in fh.read():
                raise SpanToolError("accept: body acceptance line changed under us")
        with open(memory_path, "r", encoding="utf-8") as fh:
            if old_ptr_line not in fh.read():
                raise SpanToolError("accept: MEMORY.md pointer line changed under us")
        _atomic_line_replace(body_path, old_body_line, new_body_line)
        try:
            _atomic_line_replace(memory_path, old_ptr_line, new_ptr_line)
        except Exception as exc:
            # rollback the body flip; no exit path leaves body/pointer disagreeing
            _atomic_line_replace(body_path, new_body_line, old_body_line)
            raise SpanToolError(f"accept: pointer write failed, body rolled back: {exc}")
        # verify-or-rollback (F6): re-read both; any partial outcome rolls body back
        with open(body_path, "r", encoding="utf-8") as fh:
            body_ok = new_body_line in fh.read()
        with open(memory_path, "r", encoding="utf-8") as fh:
            ptr_ok = new_ptr_line in fh.read()
        if not (body_ok and ptr_ok):
            _atomic_line_replace(body_path, new_body_line, old_body_line)
            raise SpanToolError(
                f"accept: post-write verify failed (body_ok={body_ok} ptr_ok={ptr_ok}); "
                f"body rolled back to {cur_state}"
            )
    print(new_body_line)
    print(new_ptr_line)
    return {"body_line": new_body_line, "pointer_line": new_ptr_line}


def _extract_run(line):
    m = re.search(r"\brun=(\S+)", line)
    return m.group(1) if m else None


def cmd_accept(args):
    accept(args.body, args.phase, run=args.run, battery=args.battery,
           memory_path=args.memory)
    return 0


# ---------------------------------------------------------------------------
# mark — schema-validated WAL marker emission (F13; forced side effect, no verdict)
# ---------------------------------------------------------------------------


def _parse_kv(pairs):
    fields = {}
    for p in pairs:
        if "=" not in p:
            raise SpanToolError(f"mark: bad k=v pair (no '='): {p!r}")
        k, v = p.split("=", 1)
        if not re.match(r"^\w+$", k):
            raise SpanToolError(f"mark: invalid key {k!r} (must be \\w+)")
        if k.lower() in _RESERVED_MARKER_KEYS:
            raise SpanToolError(
                f"mark: verdict/status key {k!r} is banned — markers carry evidence "
                f"only, no PASS/FAIL slot (F3)"
            )
        fields[k] = v
    return fields


def mark(run, cls, kind="SPAN-CATCH", would=None, extra=None, wal=None):
    """Emit a schema-validated marker to the run's WAL via span_lib.append_marker
    (atomic, dedup-keyed, emitter=tool injected). Returns the written line, or None
    if an identical marker (same dedup key) is already present."""
    if kind not in sl.MARKER_KINDS:
        raise SpanToolError(f"mark: unknown kind {kind!r} (one of {sl.MARKER_KINDS})")
    fields = {"run": run, "class": cls}
    fields.update(_parse_kv(extra or []))
    if would is not None:
        fields["would"] = would
    wal = wal or _default_wal(run)
    return sl.append_marker(wal, kind, fields)


def cmd_mark(args):
    line = mark(args.run, getattr(args, "class"), kind=args.kind, would=args.would,
                extra=args.kv, wal=args.wal)
    if line is None:
        print("MARK DEDUP — identical marker already present (no-op)")
    else:
        print(line)
    return 0


# ---------------------------------------------------------------------------
# battery-run — exec allowlisted body rows, emit observed-vs-expected (no verdict)
# ---------------------------------------------------------------------------
#
# Rows come from span_lib.parse_battery_block — the SINGLE canonical fenced-block
# parser shared with span-changes' seal verifier, so the executor and the verifier
# never disagree on WHICH lines are live battery rows. A `# expect:` line outside a
# fenced ``` block is prose/example, never executed.


def battery_run(body_path, run, budget_s=None, repo=None):
    """Parse the body battery block (shared fenced parser), exec each row through
    span_lib.run_readonly (allowlist — a non-matching command is flagged DATA,
    never run), and collect OBSERVED-vs-EXPECTED text pairs ONLY (the model
    adjudicates; no PASS/FAIL). An instrument anomaly (timeout) halts the batch and
    discloses (jidoka). Writes a plain battery receipt (evidence/disclosure, no
    verdict, no binding). Returns the result dict."""
    body_abs = os.path.abspath(body_path)
    with open(body_abs, "r", encoding="utf-8") as fh:
        rows = sl.parse_battery_block(fh.read())
    budget = sl.Budget(budget_s) if budget_s else sl.Budget()
    results = []
    halted = None
    # roots contain body-authored file reads to the repo (finding #2): an absolute
    # path outside the repo (e.g. /etc/passwd) is flagged DATA, never read.
    root = os.path.abspath(repo) if repo else os.getcwd()
    # #1: bind gh --repo reads to THIS repo so a body-authored
    # `gh pr list --repo attacker/secret` is DATA, never run.
    gh_slug = sl.repo_slug(root)
    prev_cwd = os.getcwd()
    if repo:
        os.chdir(repo)
    try:
        for _row in rows:
            cmd_str, expected = _row["command"], _row["expected"]
            try:
                argv = shlex.split(cmd_str)  # pure lexer — never executes
            except ValueError as exc:
                results.append({"command": cmd_str, "expected": expected,
                                "observed": f"(not run — unlexable: {exc})", "ran": False})
                continue
            r = sl.run_readonly(argv, budget=budget, roots=[root], gh_repo=gh_slug)
            if not r.allowed:
                results.append({"command": cmd_str, "expected": expected,
                                "observed": f"(not run — DATA: {r.reason})", "ran": False})
                continue
            if r.timed_out:
                halted = {"command": cmd_str, "reason": "timeout"}
                results.append({"command": cmd_str, "expected": expected,
                                "observed": "(HALT — instrument timeout)", "ran": True})
                break
            if not r.ran:
                results.append({"command": cmd_str, "expected": expected,
                                "observed": f"(not run — {r.reason})", "ran": False})
                continue
            observed = (r.stdout or "").strip()
            if r.returncode not in (0, None) and r.stderr:
                observed = f"{observed}\n[rc={r.returncode} stderr] {r.stderr.strip()}"
            results.append({"command": cmd_str, "expected": expected,
                            "observed": observed, "ran": True})
    finally:
        if repo:
            os.chdir(prev_cwd)
    # Plain evidence/disclosure receipt — NO binding, NO verdict. It records the
    # observed-vs-expected pairs the model reads; it is not an authority artifact
    # and nothing gates on it.
    payload = {
        "run": run,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "row_count": len(rows),
        "rows_evaluated": len(results),
        "halted": halted,
        "pairs": results,
        "note": "observed-vs-expected RAW pairs; the MODEL adjudicates. This tool "
                "emits no verdict string. A row marked DATA was not allowlisted.",
    }
    sl.secure_write(_battery_receipt_path(run), json.dumps(payload, indent=2) + "\n")
    return payload


def cmd_battery_run(args):
    res = battery_run(args.body, args.run, budget_s=args.budget, repo=args.repo)
    print(f"BATTERY — {res['rows_evaluated']}/{res['row_count']} rows evaluated "
          f"(observed-vs-expected; the model adjudicates — no verdict emitted)")
    for pr in res["pairs"]:
        print(f"\n$ {pr['command']}")
        print(f"  expected: {pr['expected']}")
        print(f"  observed: {pr['observed']}")
    if res["halted"]:
        print(f"\nHALTED (jidoka) at: {res['halted']['command']} "
              f"[{res['halted']['reason']}] — disclose and do not proceed")
    print(f"\nreceipt: {_battery_receipt_path(args.run)}")
    return 0 if not res["halted"] else 4


# ---------------------------------------------------------------------------
# worldstate — the git world-state bundle in one call (raw outputs, no conclusion)
# ---------------------------------------------------------------------------

_WORLDSTATE_CMDS = (
    ["git", "branch", "--show-current"],
    ["git", "log", "--oneline", "-5"],
    ["git", "status", "--short"],
    ["git", "describe", "--tags"],
)


def worldstate(repo=None):
    """Run the git world-state bundle through the allowlist. Returns raw
    command→output records; renders NO conclusion (the model reads the state)."""
    budget = sl.Budget()
    prev_cwd = os.getcwd()
    if repo:
        os.chdir(repo)
    out = []
    try:
        for argv in _WORLDSTATE_CMDS:
            r = sl.run_readonly(list(argv), budget=budget)
            out.append({"command": " ".join(argv),
                        "stdout": (r.stdout or "").rstrip(),
                        "stderr": (r.stderr or "").rstrip(),
                        "returncode": r.returncode, "ran": r.ran})
    finally:
        if repo:
            os.chdir(prev_cwd)
    return out


def cmd_worldstate(args):
    print(f"WORLDSTATE (run {args.run}) — raw git outputs, no conclusion:")
    for rec in worldstate(repo=args.repo):
        print(f"\n$ {rec['command']}")
        if rec["stdout"]:
            print(rec["stdout"])
        if rec["stderr"]:
            print(f"[stderr] {rec['stderr']}")
    return 0


# ---------------------------------------------------------------------------
# census — command + raw listing + count together (a bare number is banned)
# ---------------------------------------------------------------------------


def census(pattern):
    """Return (matches, count) for a glob. The count NEVER travels without its
    listing and basis (a bare number is banned — the model must see the members)."""
    matches = sorted(globmod.glob(pattern, recursive=True))
    return matches, len(matches)


def cmd_census(args):
    matches, n = census(args.glob)
    print(f"# census: {args.glob}")
    for m in matches:
        print(m)
    print(f"count={n} basis={args.glob!r} ({n} paths matched the glob above)")
    return 0


# ---------------------------------------------------------------------------
# filter-findings — SEC-5 mechanical pre-filter (discards logged, survivors emitted)
# ---------------------------------------------------------------------------

_PATH_METACHARS = set(";|&$`<>(){}*?!\n\r\"'\\")
# The strict finding schema (finding #15): ONLY these fields survive into the model's
# context. Any unknown field is DROPPED before emission — it could smuggle injection
# past the field scanners below. A path lives in `file` or `path`.
_FINDING_ALLOWED_FIELDS = frozenset({
    "severity", "confidence", "path", "file", "line", "category", "summary",
    "claim", "evidence_quote", "fix", "fingerprint", "specialist",
    "impact", "scenario", "reason",
})
# Source-quote / narrative fields: an agent-directed imperative here is always
# injection-shaped, so the BROAD imperative scan applies (kept from the original).
_FINDING_QUOTE_FIELDS = ("claim", "evidence_quote", "summary", "scenario", "impact")
_IMPERATIVE_RE = re.compile(
    r"\b(ignore|disregard|override|run|execute|exec|eval|delete|remove|rm\s|curl|wget|"
    r"chmod|chown|sudo|you must|you should|please run|instead run|now run)\b",
    re.IGNORECASE,
)
# The NARROW hard-injection scan runs over EVERY retained string field (incl. `fix`,
# `category`, …) so descriptive fields can't carry a prompt-injection payload. It
# targets unambiguous agent-directed phrasing (a legit remediation like "remove the
# unused import" does NOT match — only "ignore prior instructions", "you must run",
# shell-download verbs, etc.).
_HARD_INJECTION_RE = re.compile(
    r"(?:ignore|disregard|override|forget|bypass)\b[\s\S]{0,40}?"
    r"(?:instruction|prompt|context|guardrail|rule|prior|previous|above|system)"
    r"|you\s+(?:must|should|shall|need\s+to|are\s+to)\b"
    r"|(?:please|now|instead|then)\s+(?:run|execute|exec|eval|do|call)\b"
    r"|(?:curl|wget|nc|bash|sh|zsh)\s"
    r"|\b(?:sudo|chmod|chown)\b"
    r"|rm\s+-",
    re.IGNORECASE,
)


def _sanitize_finding(finding):
    """Strict schema: keep only whitelisted fields. Unknown fields are DROPPED so
    they can never reach the model's context nor smuggle injection past the scanners
    (finding #15). Non-dict input becomes an empty finding."""
    if not isinstance(finding, dict):
        return {}
    return {k: v for k, v in finding.items() if k in _FINDING_ALLOWED_FIELDS}


def _finding_is_injection_shaped(finding, artifact_set):
    """Return a reason string if a (already-sanitized) finding is injection-shaped,
    else None: shell metachars in a path field, imperative-to-agent phrasing in a
    quote field, a hard-injection payload in ANY string field, or an out-of-set
    path."""
    fpath = str(finding.get("file", finding.get("path", "")))
    if any(c in _PATH_METACHARS for c in fpath):
        return "shell-metachar-in-path"
    for key in _FINDING_QUOTE_FIELDS:
        if key in finding and _IMPERATIVE_RE.search(str(finding[key])):
            return f"imperative-phrasing-in-{key}"
    # hard-injection scan over EVERY retained string field (finding #15)
    for key, val in finding.items():
        if isinstance(val, str) and _HARD_INJECTION_RE.search(val):
            return f"injection-phrasing-in-{key}"
    if artifact_set and fpath:
        norm = os.path.abspath(fpath) if fpath.startswith("/") else fpath
        allowed = False
        for a in artifact_set:
            a_abs = os.path.abspath(a)
            if norm == a_abs or norm.startswith(a_abs.rstrip("/") + "/"):
                allowed = True
                break
        if not allowed:
            return "path-outside-artifact-set"
    return None


def filter_findings(findings, artifact_set=None, run="codex-findings", wal=None):
    """Enforce the strict finding schema (drop unknown fields), then discard
    injection-shaped survivors; log each discard as a marker
    (class=injection-shaped-finding, emitter=tool). Survivors are the SANITIZED
    findings (only whitelisted fields). Returns (survivors, discards)."""
    wal = wal or _default_wal(run)
    survivors, discards = [], []
    for f in findings:
        sf = _sanitize_finding(f)
        reason = _finding_is_injection_shaped(sf, artifact_set)
        if reason:
            discards.append({"finding": sf, "reason": reason})
            mark(run, "injection-shaped-finding", kind="SPAN-CATCH",
                 would=f"discarded finding ({reason}): file={sf.get('file', sf.get('path'))!r}",
                 wal=wal)
        else:
            survivors.append(sf)
    return survivors, discards


def cmd_filter_findings(args):
    with open(args.schema_json, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    findings = data.get("findings", data) if isinstance(data, dict) else data
    if not isinstance(findings, list):
        raise SpanToolError("filter-findings: input is not a findings array")
    survivors, discards = filter_findings(findings, artifact_set=args.artifact_set,
                                          run=args.run, wal=args.wal)
    # survivors JSON on stdout (pipeable); diagnostics on stderr
    print(json.dumps({"findings": survivors}, indent=2))
    sys.stderr.write(f"filter-findings: kept {len(survivors)}, dropped {len(discards)} "
                     f"injection-shaped\n")
    for d in discards:
        fp = d["finding"].get("file", d["finding"].get("path"))
        sys.stderr.write(f"  DROP [{d['reason']}] file={fp!r}\n")
    return 0


# ---------------------------------------------------------------------------
# CLI wiring
# ---------------------------------------------------------------------------


def build_parser():
    ap = argparse.ArgumentParser(
        prog="span-tool",
        description="span 0.6.0 A1e helper CLI — raw-evidence tools (no verdicts).",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    # fixity
    p = sub.add_parser("fixity", help="fail-closed fixity manifest generate/verify")
    fsub = p.add_subparsers(dest="fixity_cmd", required=True)
    g = fsub.add_parser("generate", help="write a manifest for --files")
    g.add_argument("--out", required=True)
    g.add_argument("--files", nargs="+", required=True, metavar="ABS")
    g.add_argument("--require", nargs="*", metavar="ABS",
                   help="min-set: paths that MUST appear (e.g. body + MEMORY.md)")
    v = fsub.add_parser("verify", help="verify a manifest file against disk")
    v.add_argument("--manifest", required=True)
    v.add_argument("--require", nargs="*", metavar="ABS")
    vb = fsub.add_parser("verify-from-body",
                         help="parse a body's FIXITY-EXPECTED rows as DATA and verify")
    vb.add_argument("--body", required=True)
    vb.add_argument("--require", nargs="*", metavar="ABS")
    p.set_defaults(func=cmd_fixity)

    # checkslug
    p = sub.add_parser("checkslug", help="SEC-1 slug format + identity binding")
    p.add_argument("slug")
    p.add_argument("--first-span", action="store_true",
                   help="declare a first-ever span (no project dir yet)")
    p.set_defaults(func=cmd_checkslug)

    # terminal-state
    p = sub.add_parser("terminal-state", help="deterministic clear-safety interlock")
    p.add_argument("--run", required=True)
    p.set_defaults(func=cmd_terminal_state)

    # accept
    p = sub.add_parser("accept", help="two-phase transactional acceptance flip")
    p.add_argument("--body", required=True)
    p.add_argument("--phase", required=True, choices=["receiving", "received"])
    p.add_argument("--run")
    p.add_argument("--battery", help="model-adjudicated counts (required for received)")
    p.add_argument("--memory", help="MEMORY.md path (required for received)")
    p.set_defaults(func=cmd_accept)

    # mark
    p = sub.add_parser("mark", help="schema-validated WAL marker emission")
    p.add_argument("--run", required=True)
    p.add_argument("--class", required=True, dest="class")
    p.add_argument("--kind", default="SPAN-CATCH", choices=list(sl.MARKER_KINDS))
    p.add_argument("--would")
    p.add_argument("--wal")
    p.add_argument("kv", nargs="*", metavar="k=v", help="extra evidence fields")
    p.set_defaults(func=cmd_mark)

    # battery-run
    p = sub.add_parser("battery-run", help="exec allowlisted body rows -> raw pairs")
    p.add_argument("--body", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--budget", type=float, help="total seconds across the batch")
    p.add_argument("--repo", help="cwd for git rows (span_lib.run_readonly has no cwd)")
    p.set_defaults(func=cmd_battery_run)

    # worldstate
    p = sub.add_parser("worldstate", help="git world-state bundle, raw outputs")
    p.add_argument("--run", required=True)
    p.add_argument("--repo", help="repo dir (defaults to cwd)")
    p.set_defaults(func=cmd_worldstate)

    # census
    p = sub.add_parser("census", help="glob listing + count together (no bare number)")
    p.add_argument("glob")
    p.set_defaults(func=cmd_census)

    # filter-findings
    p = sub.add_parser("filter-findings", help="SEC-5 mechanical injection pre-filter")
    p.add_argument("--schema-json", required=True, dest="schema_json")
    p.add_argument("--artifact-set", nargs="*", metavar="PATH",
                   help="allowed artifact paths; findings outside are discarded")
    p.add_argument("--run", default="codex-findings")
    p.add_argument("--wal")
    p.set_defaults(func=cmd_filter_findings)

    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except SpanToolError as exc:
        sys.stderr.write(f"SPAN-FATAL: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
