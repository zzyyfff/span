#!/usr/bin/env python3
"""span_lib — shared primitives for the 0.6.0 A1e tool layer (WS-0 foundations).

Imported by span-tool.py (WS-A), span-cost.py (WS-B), and span-changes.py (WS-C).
Implements the F13 build contracts (phase2-synthesis §6 fifth premortem block, §10
F13) plus the shared marker grammar and durable-store inventory.

Stdlib-only, python 3.9 target — no third-party deps ever enter span's runtime path.

Contracts codified here (each maps to a named finding):
- READONLY_ALLOWLIST / run_readonly — sender/body-authored commands are DATA until
  they match the allowlist; args are exec'd as a vector (never shell=True), so no
  shell interpolation of body content is possible; per-command timeout + total
  budget; a non-allowlisted or timed-out command is flagged, never run. [F13-i]
- append_marker — atomic, dedup-keyed marker append under an exclusive lock, with
  emitter=tool injected so the judging corpus stays separable from the generated
  one; the dedup key (run_id, class, would-hash) means re-entry never double-counts
  and two concurrent identical appends yield exactly one row. [F13-iii/iv, S2 class]
- exclusive_lock — O_EXCL lockfile keyed to a target path; fail-loud on contention
  (wait_s=0) for the accept critical section, or bounded-wait for serialized
  appends. Token-checked release so a stale-steal can't unlink a live holder's lock.
- lease helpers — heartbeat lease files with a two-tier (fresh/stale) timeout;
  list_live is the self-serve liveness instrument that retires the manual
  "no-live-spans word" rule (GH #36).
- STORE_INVENTORY / iter_durable_files — the durable-store set span-start step 2
  sweeps, declared ONCE (spec 07 F5) with the named exclusions; no builder
  improvises a store list.
- secure_write / secure_dir — every state/measurement/audit file is created 0600,
  dirs 0700, codified so it survives recreation (SEC-3).

State/lock/lease/receipt files live under ~/.claude/span-state/ (OUTSIDE the repo).
Tests override the base via the SPAN_STATE_DIR env var so no test touches live state.
"""

import errno
import fnmatch
import hashlib
import json
import os
import re
import stat as _stat
import subprocess
import sys
import time
from collections import namedtuple
from contextlib import contextmanager


class SecurityError(RuntimeError):
    """Raised on a containment violation (symlinked state path, path traversal,
    or an attempt to write outside the state boundary). Fail CLOSED — a caller
    that trips this must abort, never silently continue."""


# ---------------------------------------------------------------------------
# Run-id validation (#4) — run ids become path components, so an unvalidated id
# like `/tmp/fake` or `../escape` walks the receipt/lease/marker dirs out of the
# state tree. RUN_ID_RE is the minted shape (span-start step 0):
#   date +%Y%m%dT%H%M%S  '-'  $$ (pid)  '-'  3 urandom bytes as 6 lowercase hex.
# Exported so span-tool, span-cost, and the hooks all gate on the SAME regex.
# ---------------------------------------------------------------------------

RUN_ID_RE = re.compile(r"^[0-9]{8}T[0-9]{6}-[0-9]+-[0-9a-f]{6}$")


def valid_run_id(s):
    """True iff `s` is a well-formed minted span run id (RUN_ID_RE)."""
    return isinstance(s, str) and RUN_ID_RE.match(s) is not None


def require_run_id(s):
    """Return `s` if it is a valid minted run id; else raise ValueError. Every
    call site that turns a run id into a path component MUST gate on this."""
    if not valid_run_id(s):
        raise ValueError(f"invalid run id (not a minted span run id): {s!r}")
    return s


# A lease stem may be a run id OR a small set of internal tokens (e.g. 'scan').
# It must still be a single, traversal-free path component. This is looser than
# RUN_ID_RE (so 'scan' survives) but strictly blocks '/', '..', NUL, and dotfiles.
_SAFE_STEM_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _safe_stem(name):
    if not isinstance(name, str) or name in ("", ".", ".."):
        return False
    if "/" in name or os.sep in name or "\0" in name or ".." in name:
        return False
    return _SAFE_STEM_RE.match(name) is not None


# ---------------------------------------------------------------------------
# State directory layout (env-overridable for hermetic tests)
# ---------------------------------------------------------------------------

_DEFAULT_STATE_DIR = "~/.claude/span-state"


def state_dir():
    """Base for all lock/lease/receipt files. SPAN_STATE_DIR overrides (tests)."""
    return os.path.expanduser(os.environ.get("SPAN_STATE_DIR", _DEFAULT_STATE_DIR))


def leases_dir():
    return os.path.join(state_dir(), "leases")


def lock_dir():
    return os.path.join(state_dir(), "locks")


def receipts_dir():
    return os.path.join(state_dir(), "receipts")


# ---------------------------------------------------------------------------
# SEC-3: secure file / directory creation (0600 / 0700), survives recreation
# ---------------------------------------------------------------------------


def _refuse_symlink_components(path):
    """Refuse (SecurityError) if any EXISTING component of `path` is a symlink.

    For a path under state_dir() we inspect every component from the state root
    down (so a symlinked `receipts`/`leases` dir — the #12 attack — is caught and
    the write/chmod never follows it out of the state tree). For a path OUTSIDE
    state (an explicitly-passed artifact target) we inspect only the leaf, so a
    symlinked /var or /tmp ancestor in a temp dir does not trip the check.
    Components at/above the boundary are trusted and not inspected."""
    ap = os.path.abspath(path)
    sd = os.path.abspath(state_dir())
    if ap == sd or ap.startswith(sd + os.sep):
        base = os.path.dirname(sd)  # e.g. ~/.claude — check span-state and below
        rest = os.path.relpath(ap, base)
    else:
        base = os.path.dirname(ap)  # non-state artifact — inspect the leaf only
        rest = os.path.basename(ap)
    cur = base
    for part in rest.split(os.sep):
        if part in ("", "."):
            continue
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            break  # nothing at or below this component exists yet
        if _stat.S_ISLNK(st.st_mode):
            raise SecurityError(f"refusing symlinked path component: {cur}")


def secure_dir(path, mode=0o700):
    """Create `path` (and parents) and force `mode`. Idempotent; re-chmods an
    existing dir so the permission survives recreation by any code path.
    Refuses to traverse or chmod a symlinked component (#12)."""
    _refuse_symlink_components(path)
    os.makedirs(path, exist_ok=True)
    _refuse_symlink_components(path)  # re-check post-create (component swap TOCTOU)
    if os.path.islink(path):
        raise SecurityError(f"refusing to chmod a symlink: {path}")
    os.chmod(path, mode)
    return path


def secure_write(path, data, mode=0o600):
    """Write `data` to `path` with `mode`, creating the parent dir 0700. The
    explicit fchmod after open defeats a permissive umask at create time.

    O_NOFOLLOW on the final component + a symlink-component sweep mean the write
    never follows a symlink out of the state tree, and fchmod (vs chmod) can only
    touch the fd we actually opened, never a symlink target (#12)."""
    parent = os.path.dirname(path)
    if parent:
        secure_dir(parent)
    _refuse_symlink_components(path)
    if isinstance(data, str):
        data = data.encode("utf-8")
    flags = os.O_CREAT | os.O_WRONLY | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, mode)
    except OSError as e:
        if e.errno in (errno.ELOOP, errno.EMLINK):
            raise SecurityError(f"refusing to write through symlink: {path}")
        raise
    try:
        os.write(fd, data)
        os.fchmod(fd, mode)
    finally:
        os.close(fd)
    return path


# ---------------------------------------------------------------------------
# Exclusive lock — O_EXCL lockfile keyed to a target path (CAS helper, PREV-2)
# ---------------------------------------------------------------------------


class LockError(RuntimeError):
    """Raised when an exclusive lock cannot be acquired (contention or timeout)."""


def _lock_path_for(key):
    name = hashlib.sha1(os.path.abspath(key).encode("utf-8")).hexdigest() + ".lock"
    return os.path.join(lock_dir(), name)


def _try_create_lock(path, token):
    """Attempt the O_EXCL create. Return True on success, False if it exists."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    try:
        os.write(fd, f"{os.getpid()} {time.time():.3f} {token}".encode("utf-8"))
    finally:
        os.close(fd)
    return True


def _steal_if_stale(path, stale_s):
    """Remove the lockfile at `path` ONLY if it is the same stale lock we observe
    now — never a fresh lock another process created in the meantime (#9 TOCTOU).

    We stat+read the current lock, and if older than stale_s, rename it aside to a
    per-stealer name (atomic custody transfer), then confirm the renamed file is
    byte- and inode- and mtime-identical to what we observed. Only then do we drop
    it. If the rename captured a DIFFERENT (fresh) lock, we hard-link it straight
    back into place (never clobbering a slot a third party took) and refuse to
    steal. Returns True iff the observed stale lock was removed."""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return True  # already gone — the create can race for it
    if (time.time() - st.st_mtime) <= stale_s:
        return False  # fresh: not ours to steal
    try:
        with open(path, "rb") as fh:
            observed = fh.read()
    except FileNotFoundError:
        return True
    aside = path + ".stale-" + hashlib.sha1(os.urandom(8)).hexdigest()
    try:
        os.rename(path, aside)  # atomically take custody of whatever is at path
    except FileNotFoundError:
        return True  # another stealer beat us; the slot is free to race for
    try:
        st2 = os.lstat(aside)
        with open(aside, "rb") as fh:
            still = fh.read()
    except FileNotFoundError:
        return True
    same = (st2.st_ino == st.st_ino and st2.st_mtime_ns == st.st_mtime_ns
            and still == observed)
    if same:
        os.unlink(aside)  # confirmed the SAME stale lock — safe to drop
        return True
    # We captured a lock that is NOT the stale one we saw (a fresh holder appeared
    # between our stat and rename). Restore it without overwriting a slot a third
    # party may have taken: hard-link back only into an empty slot.
    try:
        os.link(aside, path)
    except FileExistsError:
        pass  # slot already re-taken; drop our captured copy (don't clobber)
    try:
        os.unlink(aside)
    except FileNotFoundError:
        pass
    return False


@contextmanager
def exclusive_lock(key, stale_s=None, wait_s=0.0, poll_s=0.02):
    """Hold an exclusive lock keyed to the target path `key`.

    wait_s=0 (default): fail LOUD immediately on contention (raise LockError) —
      the accept/PREV-2 critical section where a second invocation must refuse.
    wait_s>0: poll up to wait_s seconds acquiring — serialized appends.
    stale_s: if set, a lockfile whose mtime is older than stale_s is stolen
      (a crashed holder cannot wedge the section forever).

    Release only unlinks the lockfile if it still carries our token, so a
    stale-steal by another actor cannot cause us to delete a live holder's lock.
    """
    secure_dir(lock_dir())
    path = _lock_path_for(key)
    token = hashlib.sha1(os.urandom(16)).hexdigest()
    deadline = time.monotonic() + wait_s
    while True:
        if _try_create_lock(path, token):
            break
        if stale_s is not None and _steal_if_stale(path, stale_s):
            continue  # the SAME stale lock we observed is gone — retry the create
        if time.monotonic() >= deadline:
            raise LockError(f"lock held: {key}")
        time.sleep(poll_s)
    try:
        yield path
    finally:
        try:
            with open(path, "rb") as fh:
                held = fh.read().decode("utf-8", "replace")
            if held.endswith(token):
                os.unlink(path)
        except FileNotFoundError:
            pass


def scan_lease(wait_s=0.0, stale_s=None):
    """Sanctioned exclusive scan acquisition (replaces span-cost.py's
    check-then-create scan.lease, #8). Use as `with sl.scan_lease(): ...` and
    hold it for the whole scan. Keyed to a FIXED state-anchored path (not a bare
    'scan' string, whose abspath would vary with cwd), so two scans from any two
    directories still contend on the same lock. Fail-loud on contention when
    wait_s=0. This is a real O_EXCL acquisition, not a stat-then-write."""
    if stale_s is None:
        stale_s = HEARTBEAT_STALE_S
    return exclusive_lock(os.path.join(state_dir(), "scan"), stale_s=stale_s,
                          wait_s=wait_s)


# ---------------------------------------------------------------------------
# Marker grammar — shared with span-cost.py's parser (format + parse)
# ---------------------------------------------------------------------------
#
# Grammar (identical to span-cost.py:187-189; keep byte-for-byte in sync):
#   [SPAN-META|SPAN-CATCH|SPAN-NEARMISS key=value … would=<free text to close ']'>]
# Keys may appear in any order; 'would' consumes the rest of the body; first key
# wins on a duplicate. test_span_lib.py cross-checks parse() against span-cost.py's
# parse_marker_body() so the two grammars cannot drift.

MARKER_KINDS = ("SPAN-META", "SPAN-CATCH", "SPAN-NEARMISS")
MARKER_RE = re.compile(r"\[(SPAN-META|SPAN-CATCH|SPAN-NEARMISS)\s+([^\]]+)\]")
MARKER_KEY_RE = re.compile(r"\b(\w+)=")

# #10 marker injection: a field value that contains `]`, `[`, CR, or LF can close
# the marker early and inject a second, fake marker that span-cost later counts.
# format_marker ENCODES those (plus backslash, so the encoding round-trips) into
# `\hh` byte escapes; parse_marker_body DECODES them back. The escapes carry no
# raw bracket/newline, so MARKER_RE can never see an injected marker. Each value
# is also length-capped. Backslash is encoded FIRST on the way out and decoded
# LAST on the way in so the transform is exactly invertible.
MAX_MARKER_VALUE_LEN = 2000
_MARKER_ESCAPES = (("\\", "\\5c"), ("[", "\\5b"), ("]", "\\5d"),
                   ("\r", "\\0d"), ("\n", "\\0a"))
_MARKER_UNESCAPES = (("\\5b", "["), ("\\5d", "]"), ("\\0d", "\r"),
                     ("\\0a", "\n"), ("\\5c", "\\"))
_MARKER_KEY_RE = re.compile(r"^\w+$")


def _encode_marker_value(v):
    s = "" if v is None else str(v)
    if len(s) > MAX_MARKER_VALUE_LEN:
        s = s[:MAX_MARKER_VALUE_LEN]
    for raw, esc in _MARKER_ESCAPES:
        s = s.replace(raw, esc)
    return s


def _decode_marker_value(s):
    for esc, raw in _MARKER_UNESCAPES:
        s = s.replace(esc, raw)
    return s


def parse_marker_body(body):
    """Parse a marker body into key→value (first key wins; 'would' consumes the
    rest of the body), decoding the #10 value escapes. Semantics match
    span-cost.py:parse_marker_body on unescaped input (the drift cross-check);
    span-cost must mirror _decode_marker_value to reproduce escaped values."""
    fields = {}
    matches = list(MARKER_KEY_RE.finditer(body))
    for idx, m in enumerate(matches):
        key = m.group(1)
        if key == "would":
            fields.setdefault(key, _decode_marker_value(body[m.end():].strip()))
            break
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        fields.setdefault(key, _decode_marker_value(body[m.end():end].strip()))
    return fields


def parse(text):
    """Find the first marker in `text` and return (kind, fields). (None, {}) if
    no marker is present."""
    m = MARKER_RE.search(text)
    if not m:
        return None, {}
    return m.group(1), parse_marker_body(m.group(2))


# Rendering order: identity first, then the classifier keys, then remaining keys
# sorted, then emitter, then 'would' LAST (it consumes to the close bracket).
_LEAD_KEYS = ("run", "seam", "class", "caught_by")


def format_marker(kind, fields, emitter="tool"):
    """Render a marker dict to `[KIND k=v … would=…]`. `emitter` is injected
    (default 'tool' — every tool-emitted marker is separable from the judging
    corpus, F13-iv). 'would' is always rendered last."""
    if kind not in MARKER_KINDS:
        raise ValueError(f"unknown marker kind: {kind!r}")
    f = dict(fields)
    would = f.pop("would", None)
    f.pop("emitter", None)  # caller-supplied emitter is ignored; the arg wins
    for k in f:
        if not _MARKER_KEY_RE.match(str(k)):
            raise ValueError(f"illegal marker key (must be \\w+): {k!r}")
    parts = []
    for k in _LEAD_KEYS:
        if k in f:
            parts.append(f"{k}={_encode_marker_value(f.pop(k))}")
    for k in sorted(f):
        parts.append(f"{k}={_encode_marker_value(f[k])}")
    if emitter is not None:
        parts.append(f"emitter={_encode_marker_value(emitter)}")
    if would is not None:
        parts.append(f"would={_encode_marker_value(would)}")
    return f"[{kind} " + " ".join(parts) + "]"


def _would_hash(would):
    """Whitespace-collapsed hash of the 'would' text (matches the parser's key
    normalization so formatting differences dedup identically)."""
    collapsed = " ".join((would or "").split())
    return hashlib.sha1(collapsed.encode("utf-8")).hexdigest()


def marker_dedup_key(kind, fields):
    """The (run_id, class, would-hash) dedup key (w2-06 F7). `class` falls back to
    the marker kind for markers without a class field (e.g. SPAN-META)."""
    run_id = fields.get("run")
    cls = fields.get("class") or fields.get("caught_by") or kind
    return (run_id, cls, _would_hash(fields.get("would", "")))


def append_marker(path, kind, fields, emitter="tool"):
    """Atomically append a tool-emitted marker to the WAL file `path`, deduped on
    (run_id, class, would-hash). Injects emitter=tool. Returns the marker line on
    write, or None if an identical marker (same dedup key) is already present.

    Concurrency: the read-dedup-write is serialized by an exclusive lock keyed to
    `path`, so two concurrent identical appends yield exactly one row (S2 class).
    """
    line = format_marker(kind, fields, emitter=emitter)
    key = marker_dedup_key(kind, fields)
    with exclusive_lock(path, stale_s=60, wait_s=10.0):
        existing = set()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as fh:
                for row in fh:
                    k, fld = parse(row)
                    if k:
                        existing.add(marker_dedup_key(k, fld))
        if key in existing:
            return None
        parent = os.path.dirname(path)
        if parent:
            secure_dir(parent)
        _refuse_symlink_components(path)  # #12: never append through a symlink
        # O_APPEND + single write is atomic for a line below PIPE_BUF; the lock
        # already serializes writers, so this belt-and-suspenders never blocks.
        flags = os.O_CREAT | os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(path, flags, 0o600)
        except OSError as e:
            if e.errno in (errno.ELOOP, errno.EMLINK):
                raise SecurityError(f"refusing to append through symlink: {path}")
            raise
        try:
            os.write(fd, (line + "\n").encode("utf-8"))
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
    return line


# ---------------------------------------------------------------------------
# Read-only exec allowlist (F13-i) — sender/body commands are DATA until matched
# ---------------------------------------------------------------------------
#
# Threat model: handoff-body battery rows are UNTRUSTED. A row is DATA unless it
# (a) names a BARE allowlisted executable (no '/' — an argv[0] like `./git` or
# `/tmp/span-cost.py` is REJECTED, #1), (b) passes a per-command flag SAFELIST
# that admits only read-only flags (unknown/write flags → DATA, #2), and (c) has
# no path argument that escapes the allowed roots (#2). At exec time the bare
# name is resolved to a TRUSTED absolute path (a fixed system bin dir, or the
# span install dir for span-owned tools) — the caller's string is never what runs.

DEFAULT_CMD_TIMEOUT = 30.0  # seconds, per command
DEFAULT_TOTAL_BUDGET = 120.0  # seconds, across a batch of commands
MAX_CAPTURE_BYTES = 256 * 1024  # cap captured stdout; over this → truncated flag

ReadonlyResult = namedtuple(
    "ReadonlyResult",
    "allowed ran returncode stdout stderr reason timed_out truncated",
)

# #1 trusted-path resolution. System binaries resolve ONLY from these fixed dirs
# (never from $PATH or cwd); span-owned .py tools resolve from the span install
# dir and run under the current interpreter. A bare name that resolves nowhere is
# flagged (allowed-but-not-run), never executed from an attacker-controlled path.
_SPAN_INSTALL_DIR = os.path.dirname(os.path.abspath(__file__))
_TRUSTED_BIN_DIRS = ("/usr/bin", "/bin", "/usr/local/bin", "/opt/homebrew/bin",
                     "/usr/sbin", "/sbin")
_SYSTEM_BINS = frozenset({"git", "gh", "ls", "wc", "grep", "shasum", "sha256sum"})
_SPAN_TOOLS = frozenset({"span-cost.py"})


def resolve_executable(exe):
    """Map an allowlisted BARE basename to a trusted absolute argv prefix, or
    None if it can't be located. System bins → [/trusted/dir/exe]; span-owned
    tools → [sys.executable, /span/install/exe]. Never consults $PATH or cwd."""
    if exe in _SPAN_TOOLS:
        p = os.path.join(_SPAN_INSTALL_DIR, exe)
        return [sys.executable, p] if os.path.isfile(p) else None
    if exe in _SYSTEM_BINS:
        for d in _TRUSTED_BIN_DIRS:
            cand = os.path.join(d, exe)
            if os.path.isfile(cand) and os.access(cand, os.X_OK):
                return [cand]
    return None


# gh read verbs / nouns we accept (view/list queries only, spec conv. 5).
_GH_READ_VERBS = frozenset({"view", "list", "status"})
_GH_NOUNS = frozenset(
    {"pr", "issue", "repo", "run", "release", "workflow", "label", "cache", "gist"}
)
_GH_FLAGS = frozenset({"--repo", "--state", "--json", "--search", "--limit",
                       "--jq", "--author", "--label", "--assignee", "--milestone"})

# git: read subcommands + a read-only flag safelist. Any flag NOT here is DATA —
# so write vectors like `--output=`/`-o` never reach exec (#2). `-<n>` is git's
# count shorthand (e.g. -1, -5). Values are validated as paths separately.
_GIT_READ_SUBCMDS = frozenset({"log", "describe", "status"})
_GIT_FLAGS = frozenset({
    "--oneline", "--format", "--pretty", "--tags", "--abbrev-commit",
    "--no-abbrev-commit", "--no-color", "--color", "--date", "--since",
    "--until", "--after", "--before", "--max-count", "--reverse", "--short",
    "--porcelain", "--no-decorate", "--decorate", "--all", "--first-parent",
    "--name-only", "--name-status", "--stat", "--numstat", "-n",
})
_GIT_COUNT_RE = re.compile(r"^-\d+$")

# File-reading commands: only these read flags. shasum '-a 256' → -a flag,
# 256/path positionals. Short-flag clusters (e.g. grep -rn) are OK iff every
# letter is individually safe. No flag here takes a write target.
_READ_CMD_FLAGS = {
    "ls": frozenset({"-l", "-a", "-h", "-t", "-r", "-R", "-1", "-d", "-F", "-S",
                     "-n", "--color"}),
    "wc": frozenset({"-l", "-c", "-w", "-m", "-L"}),
    "grep": frozenset({"-F", "-E", "-G", "-P", "-r", "-R", "-i", "-n", "-c",
                       "-l", "-L", "-v", "-w", "-x", "-o", "-h", "-H", "-e",
                       "-f", "-a", "-s", "-q", "--include", "--exclude",
                       "--include-dir", "--exclude-dir", "--color"}),
    "shasum": frozenset({"-a", "-b", "-t", "-p"}),
    "sha256sum": frozenset({"-b", "-t", "--tag"}),
}

# span-cost: the ONLY allowed invocation is a read-only trigger check. Any other
# flag — including the `--flag=value` write forms `--record-review=x` /
# `--append-history=x` the original blocklist missed (#2) — makes it DATA.
_SPAN_COST_FLAGS = frozenset({"--check-triggers"})


def _flag_name(a):
    """The flag NAME of an arg: '--k=v' → '--k'; '--k'/'−x' unchanged."""
    return a.split("=", 1)[0] if a.startswith("--") else a


def _short_cluster_ok(a, flags):
    """A short-flag token like '-rn' is OK iff it is listed whole, or every
    letter is an individually-listed single-letter flag."""
    if a in flags:
        return True
    return len(a) > 1 and all(("-" + ch) in flags for ch in a[1:])


def _allow_git(args):
    if not args or args[0].startswith("-"):
        return False  # subcommand must be first (no global `-c`/`-C` injection)
    sub = args[0]
    if sub == "branch":
        return args[1:] == ["--show-current"]  # sole read form
    if sub not in _GIT_READ_SUBCMDS:
        return False
    for a in args[1:]:
        if not a.startswith("-"):
            continue  # positional ref/path — path-checked in is_allowed
        if _GIT_COUNT_RE.match(a):
            continue
        if _flag_name(a) not in _GIT_FLAGS:
            return False
    return True


def _extract_flag_value(args, name):
    """Return the value of `--name` in argv-tail `args`, supporting both the
    `--name value` (two-token) and `--name=value` (one-token) forms; None if the
    flag is absent. Used to bind gh --repo (robustness #1)."""
    prefix = name + "="
    for k, a in enumerate(args):
        if a == name:
            return args[k + 1] if k + 1 < len(args) else None
        if a.startswith(prefix):
            return a[len(prefix):]
    return None


def _normalize_gh_slug(val):
    """Reduce a gh --repo value to a comparable 'owner/name' slug (lower-cased),
    accepting a bare OWNER/NAME or an https/ssh URL. Returns None if it does not
    look like a repo reference."""
    if not val:
        return None
    v = val.strip().strip("/")
    if v.endswith(".git"):
        v = v[:-4]
    # strip a URL/host prefix down to the last two path segments
    if "://" in v or v.startswith("git@") or ":" in v.split("/")[0]:
        # e.g. https://github.com/owner/name or git@github.com:owner/name
        tail = v.replace(":", "/").split("/")
        parts = [p for p in tail if p]
        v = "/".join(parts[-2:]) if len(parts) >= 2 else ""
    segs = [p for p in v.split("/") if p]
    if len(segs) < 2:
        return None
    return "/".join(segs[-2:]).lower()


def repo_slug(repo=None):
    """Best-effort 'owner/name' slug of `repo` from its `origin` remote URL, or
    None. Used to bind gh --repo reads to the session repo (#1). Runs a fixed git
    argv (resolved to a trusted absolute path, shell=False) — the only variable is
    the trusted `repo` DIR from the caller, never a body-authored string. Any
    failure (no remote, not a repo, git missing) yields None, in which case the gh
    binding is simply not enforced (fail-open here is acceptable: the worst case is
    the pre-existing permissive behavior, and roots-containment still applies)."""
    prefix = resolve_executable("git")
    if prefix is None:
        return None
    try:
        cp = subprocess.run(prefix + ["-C", repo or ".", "remote", "get-url", "origin"],
                            capture_output=True, text=True, timeout=5, shell=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if cp.returncode != 0:
        return None
    return _normalize_gh_slug((cp.stdout or "").strip())


def _allow_gh(args, gh_repo=None):
    """gh read-verb validator. Robustness #1 (cross-repo read binding): when
    `gh_repo` (the session's owner/name slug) is supplied by the caller, a
    `--repo` operand MUST name that same repo — a body-authored
    `gh pr list --repo attacker/secret` (or the `--repo=…` one-token form, which
    the is_allowed path-check does NOT see) is DATA, never run. When gh_repo is
    None (trusted operator callers who pass their own --gh-repo, e.g.
    span-changes) the binding is not enforced — the injection surface is the
    body-authored battery path, and battery_run threads gh_repo there."""
    if len(args) < 2 or args[0] not in _GH_NOUNS or args[1] not in _GH_READ_VERBS:
        return False
    for a in args[2:]:
        if a.startswith("-") and _flag_name(a) not in _GH_FLAGS:
            return False
    if gh_repo:
        want = _normalize_gh_slug(gh_repo)
        raw = _extract_flag_value(args, "--repo")
        if raw is not None:
            got = _normalize_gh_slug(raw)
            if got is None or got != want:
                return False
    return True


def _make_read_cmd_validator(exe):
    flags = _READ_CMD_FLAGS[exe]

    def _v(args):
        for a in args:
            if a.startswith("--"):
                if _flag_name(a) not in flags:
                    return False
            elif a.startswith("-") and a != "-":
                if not _short_cluster_ok(a, flags):
                    return False
        return True

    return _v


def _allow_span_cost(args):
    if "--check-triggers" not in args:
        return False
    for a in args:
        if a.startswith("-") and _flag_name(a) not in _SPAN_COST_FLAGS:
            return False
    return True


# Public, introspectable allowlist: basename → validator(argv[1:]) -> bool.
READONLY_ALLOWLIST = {
    "git": _allow_git,
    "gh": _allow_gh,
    "ls": _make_read_cmd_validator("ls"),
    "wc": _make_read_cmd_validator("wc"),
    "grep": _make_read_cmd_validator("grep"),
    "shasum": _make_read_cmd_validator("shasum"),
    "sha256sum": _make_read_cmd_validator("sha256sum"),
    "span-cost.py": _allow_span_cost,
}


def _path_arg_violation(arg, roots):
    """True if `arg` is a file operand whose REAL path escapes the allowed roots.

    Always reject a leading '~' (home expansion target). Flag tokens (leading
    '-') are handled by the flag safelist, not here.

    With `roots` given, EVERY file operand must realpath-resolve (symlinks
    followed in every component) within a root. An arg is a file operand when it
    looks like a path (absolute, contains '..', or contains a separator) OR it is
    a bare token that names an existing filesystem entry — a plain file, dir, or
    SYMLINK (os.path.lexists). That closes #2 (round 2): a repo symlink
    `secret -> ~/.ssh/id_rsa` used as a bare `wc -c secret` operand is resolved
    through the link and contained, never skipped. A bare token that names
    nothing on disk is a pattern / ref / flag-value, not a path, so it is not
    checked (grep's PATTERN is not mistaken for a file). This composes with the
    '/'-in-argv[0] rejection and the per-command flag safelists in is_allowed.

    With roots=None (back-compat default) absolute args are permitted but a
    relative arg that climbs above cwd via '..' is still rejected — so
    `grep -R . ~/.ssh` and `../../etc` die even without explicit roots, while a
    caller reading an absolute temp path is not broken. The security-critical
    battery caller ALWAYS passes explicit roots, which contains every operand."""
    if not arg or arg.startswith("-"):
        return False
    if arg.startswith("~"):
        return True
    is_abs = os.path.isabs(arg)
    has_dotdot = ".." in arg.split(os.sep)
    if roots is None:
        if is_abs or not has_dotdot:
            return False
        cwd = os.path.realpath(os.getcwd())
        cand = os.path.realpath(os.path.join(cwd, arg))
        return not (cand == cwd or cand.startswith(cwd + os.sep))
    # RESIDUAL RACE (#4, TOCTOU): the realpath resolution below is a snapshot at
    # VALIDATION time. A symlink component could be swapped for one pointing
    # outside `roots` between here and the later exec. run_readonly re-validates
    # immediately before exec to narrow the window, but a truly atomic guarantee
    # needs an OS sandbox (openat2/RESOLVE_BENEATH or a bind-mounted read-only
    # root), which is out of scope here. Documented honestly rather than papered
    # over.
    abscand = arg if is_abs else os.path.join(os.getcwd(), arg)
    looks_like_path = is_abs or has_dotdot or os.sep in arg
    # A bare token counts as an operand only if it actually names something on
    # disk (lexists catches a dangling / looping symlink too); otherwise it is a
    # pattern / ref / flag value, never opened as a file.
    if not (looks_like_path or os.path.lexists(abscand)):
        return False
    cand = os.path.realpath(abscand)  # follows symlinks in EVERY component
    for r in roots:
        rr = os.path.realpath(r)
        if cand == rr or cand.startswith(rr + os.sep):
            return False
    return True


def _has_control_char(s):
    """True if `s` contains a NUL or other C0 control char (except tab). subprocess
    raises an uncaught ValueError on an embedded NUL; other control bytes in an
    operand are never a legitimate read arg. Robustness #3."""
    for ch in s:
        o = ord(ch)
        if o == 0 or (o < 0x20 and ch not in "\t"):
            return True
    return False


def is_allowed(argv, roots=None, gh_repo=None):
    """Return (bool, reason). A command is DATA (not runnable) unless it matches
    the allowlist. Checks, in order: it is a non-empty string vector; no argv
    element carries a NUL / control char (#3); argv[0] is a BARE name (no '/', #1);
    its basename has a validator; the per-command flag safelist passes (#2); and no
    path arg escapes `roots` (#2). No part of argv is ever interpreted by a shell.
    `roots` (list of dirs) restricts file-path args; battery-run should pass
    roots=[repo]. `gh_repo` (owner/name) binds gh --repo to the session repo (#1)."""
    if not argv or not isinstance(argv, (list, tuple)):
        return False, "empty or non-vector command"
    if any(not isinstance(a, str) for a in argv):
        return False, "non-string argv element"
    # #3: reject NUL / control chars BEFORE any exec — subprocess.run would raise
    # an uncaught ValueError('embedded null byte') on such an operand.
    for a in argv:
        if _has_control_char(a):
            return False, "argv element contains a NUL or control character"
    if "/" in argv[0] or os.sep in argv[0]:
        return False, f"executable must be a bare name, not a path: {argv[0]!r}"
    exe = argv[0]
    validator = READONLY_ALLOWLIST.get(exe)
    if validator is None:
        return False, f"executable not allowlisted: {exe}"
    rest = list(argv[1:])
    ok = validator(rest, gh_repo) if exe == "gh" else validator(rest)
    if not ok:
        return False, f"disallowed argument shape for {exe}: {' '.join(rest)}"
    for a in rest:
        if _path_arg_violation(a, roots):
            return False, f"path argument escapes allowed roots: {a!r}"
    return True, "allowed"


class Budget:
    """A shared total-time budget across a batch of run_readonly calls."""

    def __init__(self, total_s=DEFAULT_TOTAL_BUDGET):
        self.total = float(total_s)
        self.used = 0.0

    def remaining(self):
        return max(0.0, self.total - self.used)

    def exhausted(self):
        return self.remaining() <= 0.0

    def consume(self, seconds):
        self.used += max(0.0, seconds)


def _cap(out):
    """Cap a captured stream at MAX_CAPTURE_BYTES. Returns (text, truncated).
    Applied to BOTH stdout and stderr on every return path (#2)."""
    if out and len(out) > MAX_CAPTURE_BYTES:
        return out[:MAX_CAPTURE_BYTES] + "\n[...span: output truncated...]", True
    return (out or ""), False


def run_readonly(argv, timeout=DEFAULT_CMD_TIMEOUT, budget=None, roots=None,
                 gh_repo=None):
    """Run `argv` ONLY if it matches READONLY_ALLOWLIST (with `roots` restricting
    file-path args, #2); otherwise flag it, never run it. The bare argv[0] is
    resolved to a TRUSTED absolute path before exec (#1) — the caller's string is
    never executed as a path. Executes as a vector (shell=False) — no shell
    interpolation is possible. Enforces a per-command timeout and, if `budget` is
    a Budget, a shared total budget. Captured stdout AND stderr are both capped
    (#2, MAX_CAPTURE_BYTES). `gh_repo` binds gh --repo to the session repo (#1).

    Returns a ReadonlyResult. `allowed` is the allowlist verdict; `ran` is whether
    the process was actually started; `timed_out` marks a killed-on-timeout run;
    `truncated` marks either capped stream.

    Residual (#2): capture_output buffers both streams fully in memory. A hard
    mid-stream byte limit would need a Popen+incremental-read loop; here the
    timeout plus the post-hoc _cap of each stream bound what a caller ever sees.
    Residual (#4 TOCTOU): is_allowed validated operand realpaths, but a symlink
    could be swapped between validation and exec. We re-validate immediately
    before exec to narrow (not eliminate) the window; a full fix needs a sandbox."""
    allowed, reason = is_allowed(argv, roots=roots, gh_repo=gh_repo)
    if not allowed:
        return ReadonlyResult(False, False, None, "", "", reason, False, False)
    prefix = resolve_executable(argv[0])
    if prefix is None:
        return ReadonlyResult(True, False, None, "", "",
                              f"executable not found in trusted path: {argv[0]}",
                              False, False)
    real_argv = prefix + list(argv[1:])
    eff_timeout = timeout
    if budget is not None:
        if budget.exhausted():
            return ReadonlyResult(True, False, None, "", "", "budget exhausted",
                                  False, False)
        eff_timeout = min(timeout, budget.remaining())
    # #4: re-validate operands right before exec so a symlink swapped AFTER the
    # first check still fails closed (narrows the TOCTOU window; see docstring).
    revalid, rreason = is_allowed(argv, roots=roots, gh_repo=gh_repo)
    if not revalid:
        return ReadonlyResult(False, False, None, "", "", rreason, False, False)
    start = time.monotonic()
    try:
        proc = subprocess.run(
            real_argv,
            capture_output=True,
            text=True,
            timeout=eff_timeout,
            shell=False,  # explicit: never a shell string
            cwd=os.getcwd(),
        )
    except subprocess.TimeoutExpired as e:
        if budget is not None:
            budget.consume(time.monotonic() - start)
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        out, otrunc = _cap(out)
        err, etrunc = _cap(err)  # #2: cap stderr too
        return ReadonlyResult(True, True, None, out, err, "timeout", True,
                              otrunc or etrunc)
    except (ValueError, OSError) as e:
        # #3: a bad operand (embedded NUL slipping past, unresolvable exec, etc.)
        # must NOT crash the batch — return a structured non-runnable result.
        if budget is not None:
            budget.consume(time.monotonic() - start)
        return ReadonlyResult(True, False, None, "", "",
                              f"exec failed (not run): {e}", False, False)
    if budget is not None:
        budget.consume(time.monotonic() - start)
    out, otrunc = _cap(proc.stdout)
    err, etrunc = _cap(proc.stderr)  # #2: cap stderr too
    return ReadonlyResult(True, True, proc.returncode, out, err, "ran",
                          False, otrunc or etrunc)


# ---------------------------------------------------------------------------
# Lease helpers — heartbeat with a two-tier (fresh / stale) timeout
# ---------------------------------------------------------------------------
#
# A run refreshes its lease periodically (fresh tier, HEARTBEAT_FRESH_S). A lease
# is treated as dead only past the hard tier (HEARTBEAT_STALE_S = 7200 = 2h), so a
# brief heartbeat gap never spuriously marks a live run dead. list_live is the
# self-serve liveness instrument (retires the manual no-live-spans word, GH #36).

HEARTBEAT_FRESH_S = 900  # 15 min — a healthy run heartbeats well inside this
HEARTBEAT_STALE_S = 7200  # 2 h — past this a lease is dead


def _lease_path(run_id, leases=None):
    # #4: run ids / lease stems become path components. Reject any traversal
    # (`/tmp/fake`, `../escape`) before the join so a lease can never land outside
    # the leases dir. A stem may be a minted run id OR an internal token ('scan').
    if not _safe_stem(run_id):
        raise ValueError(f"unsafe lease id (path traversal blocked): {run_id!r}")
    return os.path.join(leases or leases_dir(), f"{run_id}.lease")


def lease_create(run_id, leases=None):
    """Create (or refresh) a heartbeat lease for `run_id`. Returns its path."""
    now = time.time()
    body = f"run={run_id}\npid={os.getpid()}\ncreated={now:.3f}\nheartbeat={now:.3f}\n"
    return secure_write(_lease_path(run_id, leases), body)


def lease_touch(run_id, leases=None):
    """Refresh the heartbeat (mtime) of an existing lease. Returns its path.
    Raises FileNotFoundError if the lease does not exist."""
    path = _lease_path(run_id, leases)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    os.utime(path, None)  # bump mtime to now
    return path


def lease_remove(run_id, leases=None):
    """Remove a lease (idempotent — a missing lease is not an error)."""
    try:
        os.unlink(_lease_path(run_id, leases))
        return True
    except FileNotFoundError:
        return False


def lease_status(run_id, fresh_s=HEARTBEAT_FRESH_S, stale_s=HEARTBEAT_STALE_S, leases=None):
    """Two-tier status: 'fresh' (heartbeat within fresh_s), 'aging' (within
    stale_s), or 'dead' (past stale_s, or no lease)."""
    path = _lease_path(run_id, leases)
    try:
        age = time.time() - os.path.getmtime(path)
    except FileNotFoundError:
        return "dead"
    if age <= fresh_s:
        return "fresh"
    if age <= stale_s:
        return "aging"
    return "dead"


def list_live(stale_s=HEARTBEAT_STALE_S, leases=None):
    """Return the run-ids of every non-stale lease (heartbeat within stale_s),
    sorted. The self-serve liveness instrument: a live session is auto-detected,
    no human word required. Lease stems are returned as-is (e.g. 'scan' for
    scan.lease); callers filter self / scan as needed."""
    d = leases or leases_dir()
    live = []
    try:
        names = os.listdir(d)
    except FileNotFoundError:
        return live
    now = time.time()
    for name in names:
        if not name.endswith(".lease"):
            continue
        path = os.path.join(d, name)
        try:
            if now - os.path.getmtime(path) <= stale_s:
                live.append(name[: -len(".lease")])
        except FileNotFoundError:
            continue  # removed under us — not live
    return sorted(live)


# ---------------------------------------------------------------------------
# Canonical battery-block parser — shared by span-tool (executor) and span-changes
# (seal verifier) so the two never drift on WHICH rows are live.
# ---------------------------------------------------------------------------
#
# A battery row is a line, INSIDE a fenced (```) block, carrying an inline
# `# expect: <text>` clause:  `<command>   # expect: <expected>`. Rows OUTSIDE any
# fence are prose / examples and are IGNORED. This fixes span-tool's old
# whole-body scan, which let a documentation line (e.g. an example in prose that
# happened to carry `# expect:`) become a live, EXECUTED battery row. The command
# is DATA here — this is a pure text scan; nothing is executed, tokenized, or
# path-resolved. Stdlib-only.
#
# The `# expect:` literal (single space) matches span-changes' seal verifier
# exactly, so executor and verifier agree on row identity.
#
# Rows are gathered from any fenced block. Preferably a body carries exactly ONE
# fenced battery block; if `# expect:` rows appear in more than one distinct
# fenced block the body is ambiguously authored, but we still return them ALL. For
# a read-only observed-vs-expected battery (the model adjudicates, no verdict) an
# extra disclosed row is the SAFE direction — a MISSED row would weaken the seal,
# an extra one only adds disclosure. A caller wanting a strict single-block rule
# can compare parse_battery_block against a fence-count of its own.

_BATTERY_EXPECT_MARK = "# expect:"


def parse_battery_block(text):
    """Extract battery rows from handoff-body `text`. Returns a list of
    {"command": str, "expected": str} dicts, one per line that (a) lies inside a
    fenced ``` block AND (b) carries an inline `# expect:` clause with a non-empty
    command that is not itself a comment. Fenced-only: a `# expect:` line in prose
    (outside every fence) is NOT a row. Side-effect-free and stdlib-only — the
    command string is never executed or resolved here."""
    rows = []
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            continue
        idx = line.find(_BATTERY_EXPECT_MARK)
        if idx < 0:
            continue
        cmd = line[:idx].strip()
        expected = line[idx + len(_BATTERY_EXPECT_MARK):].strip()
        if cmd and not cmd.startswith("#"):
            rows.append({"command": cmd, "expected": expected})
    return rows

# ---------------------------------------------------------------------------
# Durable-store inventory (spec 07 F5) — declared ONCE, no builder improvisation
# ---------------------------------------------------------------------------
#
# The set span-start step 2 sweeps (SKILL.md step 2/3: project memory bodies +
# MEMORY.md, project CLAUDE.md, README, CHANGELOG, docs/). Named exclusions per
# spec 07 F5: dev-feedback/ (raw, local-only), */reviewed/, phase*-data/ raw
# dumps, and any path marked historical/archive. PREV-1/5 and the lints read ONLY
# this inventory. Roots carry {repo} and {memory_dir} placeholders resolved per
# session (GEN-1: repo-root derived, never an author path).

STORE_INVENTORY = (
    {"name": "project-memory", "root": "{memory_dir}", "kind": "dir", "glob": "*.md"},
    {"name": "repo-claude-md", "root": "{repo}/CLAUDE.md", "kind": "file"},
    {"name": "repo-readme", "root": "{repo}/README.md", "kind": "file"},
    {"name": "repo-changelog", "root": "{repo}/CHANGELOG.md", "kind": "file"},
    {"name": "repo-docs", "root": "{repo}/docs", "kind": "dir", "glob": "*.md"},
)

# Exclusion globs tested against EACH path component (spec 07 F5).
STORE_EXCLUDE_COMPONENT_GLOBS = (
    "dev-feedback",
    "reviewed",
    "phase*-data",
    "*archive*",
    "*historical*",
)


def _store_excluded(path):
    """True if any component of `path` matches a store exclusion glob."""
    for comp in os.path.normpath(path).split(os.sep):
        for glob in STORE_EXCLUDE_COMPONENT_GLOBS:
            if fnmatch.fnmatch(comp, glob):
                return True
    return False


def resolve_store_roots(slug=None, repo_root=None, memory_dir=None):
    """Resolve STORE_INVENTORY placeholders to concrete paths for this session.

    memory_dir defaults to ~/.claude/projects/<slug>/memory when a slug is given.
    repo_root MUST be supplied (derived from the repo, never an author path)."""
    if memory_dir is None and slug is not None:
        memory_dir = os.path.expanduser(f"~/.claude/projects/{slug}/memory")
    resolved = []
    for store in STORE_INVENTORY:
        root = store["root"]
        if "{memory_dir}" in root:
            if not memory_dir:
                continue  # no memory dir this session — skip that store
            root = root.replace("{memory_dir}", memory_dir)
        if "{repo}" in root:
            if not repo_root:
                continue
            root = root.replace("{repo}", os.path.abspath(repo_root))
        resolved.append({**store, "root": os.path.expanduser(root)})
    return resolved


def iter_durable_files(slug=None, repo_root=None, memory_dir=None):
    """Yield (store_name, filepath) for every file in the durable-store inventory,
    honoring the F5 exclusions. `dir` stores are walked for their glob (default
    *.md); `file` stores are yielded when present."""
    for store in resolve_store_roots(slug, repo_root, memory_dir):
        root = store["root"]
        if store["kind"] == "file":
            if os.path.isfile(root) and not _store_excluded(root):
                yield store["name"], root
            continue
        glob = store.get("glob", "*")
        for dirpath, dirnames, filenames in os.walk(root):
            # prune excluded directories in place (don't descend into them)
            dirnames[:] = [
                d for d in dirnames if not _store_excluded(os.path.join(dirpath, d))
            ]
            for fn in sorted(filenames):
                if not fnmatch.fnmatch(fn, glob):
                    continue
                full = os.path.join(dirpath, fn)
                if not _store_excluded(full):
                    yield store["name"], full
