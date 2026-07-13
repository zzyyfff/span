#!/usr/bin/env python3
"""span-cost — behavior-neutral transcript→cost parser (measurement layer, part 1).

Reads Claude Code session transcripts (~/.claude/projects/<slug>/<session>.jsonl),
detects /span-start and /span-receive runs, and reports what each run cost:
wall-clock, user-idle vs unattended time, tool-call counts, deduplicated token
usage, per-step phase timing (span-start), and the model that ran it.

READ-ONLY by design: this tool never modifies transcripts, span state, or skill
behavior. Its only writes are the optional --append-history file you name, the
--rebuild-history file you name (backed up first), and the --record-review
reviews file (and those files' parent directories, created if missing).

Measurement semantics (stated, not implied):
- A run starts at the skill invocation (Skill tool call, or a typed
  /span-start | /span-receive command wrapper at the start of a user message)
  and ends at the next genuine human prompt, the next span run, or
  end-of-transcript — whichever comes first. A typed command wrapper followed
  by its own Skill tool call (same skill, no genuine human prompt between) is
  ONE invocation, not two — v2.0 counted such pairs as a ~12s zero-token ghost
  run plus the real run; v2.1 coalesces them, keeping the earliest start
  (ghost-run fix, 2026-07-02 dogfood #3). For span-start only, if step marks
  continue past a mid-run human reply (the user answering a span question), the
  window extends through the last mark's turn; mid-run interaction is included
  by design (it is part of the run's cost).
- The gap from the run's last event to the terminating human prompt is NOT
  counted — that is the human reading/away after span finished, not span cost.
- Within the window, an inter-event gap longer than --idle-threshold that ends
  at a human prompt counts as user-idle. A gap longer than --suspect-gap
  (default 30 min) that ends anywhere else is a suspect gap — almost always a
  session left open, not agent work — and is excluded too, with a warning.
  Trade-off: a legitimate tool that emits no event for longer than the
  threshold would be wrongly excluded; raise --suspect-gap if you run such
  tools. unattended = wall_clock - user_idle - suspect_gaps.
- Step marks are detected from span's state-file Bash commands whose tool
  result did NOT error. A mark whose result is missing counts as attempted.
- Token usage is deduplicated by requestId (one API call emits several
  transcript events repeating the same usage object; the last occurrence
  wins). Usage carried by events without a requestId is counted per-event.
- "model" is the model serving the most API requests in the window; the JSON
  output carries the full per-model request split in "models".
- Wall-clock is the objective; tokens are the stabler run-to-run proxy
  (memory: span-objective-and-measurement). Read trends, not single absolutes.
- --append-history is refresh-aware (v2.2): a history row is a snapshot, but
  its transcript keeps growing. New keys (session id + skill + start time)
  append; a same-key row materially identical to the fresh parse is skipped
  (warning REWORDING alone never refreshes — the compare reads material
  fields only: truncation status, catch/near-miss counts AND their full
  payloads, wall/unattended seconds, token totals, and the marker-derived
  identity fields run_id / span_version / link_run_id / effort / tier /
  span_meta_raw — so a parser upgrade that corrects payloads self-heals
  stored rows); a same-key row that DIFFERS on a material
  field is REFRESHED in place, in BOTH directions — counts can shrink under
  a corrected parser, not just grow — after a once-per-invocation backup of
  the file (same mechanism as --rebuild-history), printing what changed.
  The single never-downgrade rule, scoped strictly to truncation: a stored
  COMPLETE row is never replaced by a truncated (mid-flight) capture of the
  same run; the refusal is printed. Do not scan while a span run is live —
  a mid-flight capture is a wrong row even when a later rescan heals it.
  Rows for still-open sessions are provisional until the session ends
  (post-append markers join their run at the next rescan via refresh).

Known limits (v1): sub-agent (sidechain) and codex token spend live outside the
main transcript and are not summed here; per-step timing exists only where
span-start's state-file marks appear; a span-receive window with no end marker
extends to the next human prompt, so an autonomous receive that flows straight
into other work over-counts (flagged via tool/token counts, not detectable
structurally); a run truncated by end-of-transcript is flagged, not guessed.

Schema v2 — additive-only policy:
- v2 only ADDS fields. It never renames, removes, or re-types a v1 field, and
  the history dedup key (session_id + skill + started_at) is unchanged. v1
  rows already in history stay loadable everywhere this tool reads history —
  the new fields are simply absent there; consumers must treat a missing
  field as null/0, never as an error. Future schema bumps follow the same
  rule.
- Every v2 row carries schema_version=2 plus parser_version (string), the
  nullable marker-derived fields (run_id, span_version, effort, tier,
  link_run_id, span_meta_raw), the catches / near_misses lists, and the
  catch_count / near_miss_count ints — present on EVERY row, 0 when none.
  Clean runs are the denominator; that is the point.
- v2.1 adds two keys to each catch/near-miss object (additive): marker_run_id
  (the run= value the marker itself carried, or null) and in_window (whether
  the marker's event lies inside the cost window of the run it attributed to).
- v2.2 adds two row fields (additive; schema_version stays 2):
  untimed_events (count of window events with no usable timestamp) and
  untimed_by_type (the same count keyed by event type). The per-run untimed
  warning fires only when a type OUTSIDE the NON_TEMPORAL_TYPES allowlist
  appears; known-safe harness metadata is summarized once per scan in text
  output instead (it warned on ~every run, training readers to skip
  warnings). Identity-loss warnings are unchanged and stay per-run.

Marker grammar (v2; the 0.5.x skills emit these as standalone Bash echo
commands inside the run window — the harness timestamps them):
  [SPAN-META run=<id> version=<v> effort=<e> tier=<t>]        (optional links=<id>)
  [SPAN-CATCH run=<id> seam=<word> class=<word> would=<free text up to ']'>]
  [SPAN-NEARMISS run=<id> class=<word> caught_by=<word> would=<free text up to ']'>]
Keys may appear in any order after the marker name; 'would' consumes the rest
of the marker body (so it is effectively last). Unknown keys are not errors —
they are preserved in the raw marker string, which is kept verbatim on each
catch/near-miss object ("raw") and on the row ("span_meta_raw"). A malformed
marker (required keys missing) never crashes a scan; it is counted in the
run's warnings.

Marker channels and attribution (v2.1 — the 2026-07-02 dogfood-#3 fixes):
- CHANNEL PREFERENCE (run-id fix). A marker echoed in the same Bash call that
  mints its id appears TWICE in the transcript: unexpanded in the command
  string (run=$_RUN) and expanded in the tool_result. v2.0 scanned command
  strings first and recorded the literal '$_RUN'. v2.1 prefers, in order:
  (1) tool_result text of a Bash call whose command contains a span marker
  (the echo's own expanded output — authoritative), (2) Bash command strings
  (a fully-pasted marker), (3) other tool_result text (e.g. a grep). A META
  candidate whose known-field values are unexpanded ($ present) or an unfilled
  placeholder (<...>) is skipped as template-form — if only template-form
  METAs exist, identity fields stay null and a warning says so. 'would' free
  text is never template-tested (a literal '<' there is legal).
- SESSION-WIDE CATCH/NEARMISS ATTRIBUTION (post-window fix). The cost window
  is unchanged, but catches/near-misses are collected across the WHOLE
  transcript and attributed by run-id join: a marker whose run= equals a
  run's recovered run_id joins that run even if emitted after the window
  closed (v2.0 silently dropped post-window markers — under-counted the
  safety instrument). Markers with no usable run= (missing, unexpanded, or
  matching no run in this transcript while inside a window) fall back to
  window attribution, v2.0 behavior. Markers with a valid-looking run=
  matching no run here and outside every window are ORPHANS — counted per
  transcript on stderr, attributed nowhere (typically embedded copies of
  other sessions' markers, read from feedback files during review).
- CATCH/NEARMISS occurrences deduplicate SESSION-WIDE on normalized content
  — attributed run + seam/class/caught_by + would — not on the raw string
  (v2.1 behavior). One emission surfaces up to 4× in a transcript: the echo's
  command string (run= often unexpanded), its expanded tool_result, and
  re-injections when the feedback file that embeds the marker verbatim (by
  mandate) is written and read back. Raw-string dedup collapsed only
  byte-identical copies, so the unexpanded command twin + expanded result
  twin counted the same catch TWICE (v2.1 rows: every catch on the affected
  runs exactly ×2; attributed from run 20260704T100439's transcript). The
  expanded, run-id-bearing occurrence is preferred as authoritative. Content
  dedup is NOT (seam,class) collapse: two genuine same-class catches with
  different would= text both survive.

Immunity rule (policy, load-bearing): a self-disclosed [SPAN-NEARMISS] marker
is diligence, not a defect. Tooling and reviews must NEVER treat emitting one
as a mark against the emitting session; non-disclosure is the defect.
Anything else teaches sessions to stop disclosing, which destroys the
denominator this schema exists to measure.
"""

import argparse
import glob as globmod
import json
import math
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone

# span_lib (WS-0) is the single source of truth for the marker grammar, the
# read-only exec allowlist, lease/liveness helpers, and secure file writes. It
# sits beside this file; add our own directory to sys.path so `import span_lib`
# resolves both when span-cost.py is run as a script and when a test loads it
# via importlib (the hyphen in the filename forces importlib, not a plain import).
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import span_lib  # noqa: E402

SCHEMA_VERSION = 2
PARSER_VERSION = "2.3"
SKILLS = ("span-start", "span-receive")

# --check-triggers thresholds.
# CAUTION/EXHAUSTED file axes RECALIBRATED 2026-07-12 (spec 05 §5.1, CEO
# decision point 4): CAUTION 40 / EXHAUSTED 60 (was 20 / 40); day axes
# UNCHANGED (14 / 30 — the time axis is the real urgency signal).
#
# Build-time derivation (OQ-5 / spec 05 §5.1, computed 2026-07-12 on this dev
# machine over the LOCAL-ONLY dev-feedback/reviewed/ — only the derived numbers
# below are committed, never the raw files): per-review file accumulation from
# `reviews.jsonl` intervals × the dated filenames in `dev-feedback/reviewed/`
# (153 dated files, 2026-06-04→07-10; 4 review rows, 3 of them same-day
# 2026-07-02). Per-interval accumulation = [111, 0, 0, 42, 0]. The distribution
# is DEGENERATE for a median/p90 read: three same-day reviews create
# zero-width intervals, and 111 is the one-time cycle-3 seeding dump (an
# outlier, not a steady cycle). The single genuine steady-state review cycle
# (2026-07-02→07-10) accumulated 42 files — which is exactly what made the old
# EXHAUSTED=40 cry wolf at 43 while the process was healthy (the miscalibration
# 05 §5.1 names). CAUTION=40 (≈ the observed healthy-cycle 42) and EXHAUSTED=60
# (headroom above it) therefore stand as PROVISIONAL PRIORS that land close to
# the data: a normal ~42-file cycle now reads CAUTION, not EXHAUSTED. Recompute
# when reviews.jsonl carries ≥3 non-same-day steady-state intervals so a real
# median/p90 exists.
CAUTION_UNREVIEWED_FILES = 40
CAUTION_DAYS_SINCE_REVIEW = 14
EXHAUSTED_UNREVIEWED_FILES = 60
EXHAUSTED_DAYS_SINCE_REVIEW = 30

# A sudden near-miss backlog escalates status INDEPENDENTLY of the file/day axes
# (spec 05 §5.1: the near-miss-backlog line becomes a trigger input, not just
# display). Unreviewed near-miss-bearing runs are an unaudited safety signal;
# past this many since the last review, status is raised to at least CAUTION.
CAUTION_NEARMISS_BACKLOG = 5

# GEN-1 (OQ-7, Bar-A public-flip blocker): the maintainer dev-feedback dir is
# derived from THIS repo's root (three levels up: tools/ → repo → derive), never
# hard-pinned to an author's home path. On a public checkout the dir simply does
# not exist and --check-triggers reports NOMINAL (not-a-maintainer), instead of
# leaking "~/Developer/tooling/span" into every help string and error.
# GH #41: this is only the FALLBACK — resolve_feedback_dir() (call time, not
# import time) prefers --feedback-dir, then SPAN_DEV_FEEDBACK_DIR (the same env
# var the skill-text writer resolves first). On a split dev/release install the
# repo-root fallback counts the live checkout's empty dev-feedback/ while
# feedback is written to the dev repo — the governor goes silently blind — so
# split installs MUST set the env var (README documents this).
DEFAULT_FEEDBACK_DIR = os.path.join(os.path.dirname(_HERE), "dev-feedback")
FEEDBACK_DIR_ENV = "SPAN_DEV_FEEDBACK_DIR"


def resolve_feedback_dir(flag_value):
    """GH #41: resolve the feedback dir at CALL time. Precedence: --feedback-dir
    (explicit flag) > SPAN_DEV_FEEDBACK_DIR (the writer's env var) > repo-root
    fallback. Returns (path, None) on success or (None, error_message).

    An EXPLICIT override that is unusable is a configuration ERROR, surfaced
    loudly — never folded into the public-checkout NOMINAL fallback: a
    set-but-mistyped override failing open as "not a maintainer machine" is the
    silent-failure class this resolver exists to kill. Overrides must be
    absolute AS WRITTEN (the shell writer does not expand a literal `~` or
    resolve a relative path the way this process would, so those diverge
    between writer and counter) and free of control characters (the value is
    echoed into governor output lines a transcript parser reads). Only the
    repo-root fallback may be absent without error — check_triggers() renders
    that as the not-a-maintainer NOMINAL."""
    env = os.environ.get(FEEDBACK_DIR_ENV)
    if flag_value is not None:
        path, src = flag_value, "--feedback-dir"
    elif env:
        path, src = env, FEEDBACK_DIR_ENV
    else:
        return os.path.join(os.path.dirname(_HERE), "dev-feedback"), None
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return None, f"{src} contains control characters — refusing to use or echo it"
    if not os.path.isabs(path):
        return None, (
            f"{src} must be an absolute path (got {path!r}) — a literal '~' or a "
            "relative path resolves differently for the shell writer and this tool, "
            "splitting the queue between two directories"
        )
    if not os.path.isdir(path):
        return None, (
            f"{src} points to a missing or non-directory path: {path} — fix the "
            "override; refusing to fall back (a wrong override failing open would "
            "silently count the wrong queue)"
        )
    return path, None
DEFAULT_REVIEWS = "~/.claude/span-measurements/reviews.jsonl"
DEFAULT_HISTORY = "~/.claude/span-measurements/history.jsonl"

# The exact mid-flight-capture warning analyze_run() emits. is_truncated() and
# the --append-history never-downgrade rule key on this string — do NOT reword
# it (stored rows and feedback files quote it verbatim).
TRUNCATION_WARNING = "run window truncated at end-of-transcript"

# S8 (v2.2): harness metadata event types that structurally carry no
# timestamp. These four were 100% of the untimed-event volume across the
# 142-row 2026-07-06 census, with zero effect on timing math (2026-07-02
# release investigation; cycle4-prep-brief §7). Untimed events of any OTHER
# type still warn loudly per run — that is the real signal; allowlisted ones
# are summarized once per scan instead of warned 142 times.
NON_TEMPORAL_TYPES = {"custom-title", "mode", "last-prompt", "file-history-snapshot"}

CMD_RE = re.compile(r"<command-name>/?(span-start|span-receive)</command-name>")
# v2 marker grammar — the SINGLE SOURCE OF TRUTH is span_lib (WS-0). We re-export
# its compiled regexes and body parser here so this module and span-tool.py /
# span-changes.py cannot drift (test_span_lib.py cross-checks parse_marker_body
# equivalence, and the shared grammar is what makes emitter=tool separation and
# the append_marker dedup key mean the same thing on both sides). Body runs to
# the closing bracket; keys in any order; first key wins; 'would' is last.
MARKER_RE = span_lib.MARKER_RE
MARKER_KEY_RE = span_lib.MARKER_KEY_RE
parse_marker_body = span_lib.parse_marker_body
# step marks: quoted argv number before a heredoc, STEP=N, or a "# mark step N" comment
MARK_RES = (
    re.compile(r'"(\d)"\s*<<'),
    re.compile(r"STEP=(\d)"),
    re.compile(r"mark step (\d)"),
)
INIT_RE = re.compile(r'"steps_complete":\s*\[\]')

# Terminal / completion signals (GH #36 completion-gating, 05 §5.2 orphan check).
# A span-start seals at step 5 / "HANDOFF SEALED"; a span-receive completes at
# "SPAN RECEIVE COMPLETE". An acceptance write is the two-phase receiving/received
# stamp (05 §5.2 Change B). These BROAD phrase forms feed the RV monitor's
# advisory flags (a completion signal anywhere is worth a flag) — they are NOT
# the ingestion seal (see the STRICT markers below, finding #8).
SEAL_RE = re.compile(r"HANDOFF SEALED")
RECEIVE_COMPLETE_RE = re.compile(r"SPAN RECEIVE COMPLETE")
ACCEPTANCE_WRITE_RE = re.compile(r"ACCEPTANCE:\s*(received|receiving)")

# STRICT terminal-seal markers for the ingestion gate (finding #8). A run counts
# as sealed only when the ACTUAL emitted completion-marker LINE appears — not the
# bare phrase anywhere in the window. Two guards, together, defeat content spoofing:
#   (1) CHANNEL — the seal is scanned only in ASSISTANT-authored text
#       (_sealing_text), the channel the skill emits it on. A handoff body or a doc
#       QUOTED in the transcript lands in a tool_result or a Bash command string,
#       never in assistant prose, so quoting the phrase can no longer seal a run.
#   (2) SHAPE — line-anchored (MULTILINE ^) to the exact marker the skill emits:
#       span-start  → "HANDOFF SEALED — <safe|NOT safe> …" (05 §5.2b terminal line);
#       span-receive→ "SPAN RECEIVE COMPLETE — run=<well-formed minted id> …"
#       (skills/span/span-receive step 5). The run= tail must be a real minted id
#       (span_lib.RUN_ID_RE shape) so a template placeholder (run=<pasted-run-id>,
#       run=$_RUN) does NOT seal. Leading markdown emphasis/quote glyphs are tolerated.
_RUN_ID_BODY = r"[0-9]{8}T[0-9]{6}-[0-9]+-[0-9a-f]{6}"  # span_lib.RUN_ID_RE, unanchored
_SEAL_LEAD = r"^[ \t>*_`]*"          # line start + optional markdown/quote/space
_SEAL_DASH = r"[ \t*_`]*[—-]+[ \t]*"  # em-dash (or hyphen) separator, emphasis-tolerant
SEAL_MARKER_RE = re.compile(
    _SEAL_LEAD + r"HANDOFF SEALED" + _SEAL_DASH + r"(?:safe|NOT safe)\b", re.MULTILINE)
RECEIVE_COMPLETE_MARKER_RE = re.compile(
    _SEAL_LEAD + r"SPAN RECEIVE COMPLETE" + _SEAL_DASH + r"run=" + _RUN_ID_BODY, re.MULTILINE)


def _window_text(window):
    """All human/assistant text, Bash command strings, and tool_result text in a
    window, concatenated — the surface the terminal/acceptance regexes scan.
    (Marker echoes appear here too, which is fine: a seal line is a seal line.)"""
    parts = []
    for ev in window:
        parts.append(text_of(ev))
        for name, inp, _ in tool_uses(ev):
            if name == "Bash" and isinstance(inp.get("command"), str):
                parts.append(inp["command"])
        for t in tool_result_texts(ev):
            parts.append(t)
    return "\n".join(p for p in parts if p)


def _sealing_text(window):
    """ASSISTANT-authored text only — the sole channel the skill emits a terminal
    seal on (finding #8). Excludes tool_result text (where a Read/cat'd handoff body
    or doc lands) and Bash command strings, so a quoted terminal phrase cannot seal
    an unsealed run. The STRICT seal markers scan THIS surface, not _window_text."""
    return "\n".join(
        text_of(ev) for ev in window
        if ev.get("type") == "assistant" and text_of(ev)
    )


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else 0


def parse_ts(ev):
    raw = ev.get("timestamp")
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def content_blocks(ev):
    msg = ev.get("message")
    if not isinstance(msg, dict):
        return []
    c = msg.get("content")
    return [b for b in c if isinstance(b, dict)] if isinstance(c, list) else []


def text_of(ev):
    msg = ev.get("message")
    if not isinstance(msg, dict):
        return ""
    c = msg.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return " ".join(
            b.get("text", "")
            for b in c
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
        )
    return ""


def tool_uses(ev):
    """Yield (name, input, tool_use_id) for each tool call in an assistant event."""
    if ev.get("type") != "assistant":
        return
    for b in content_blocks(ev):
        if b.get("type") == "tool_use":
            inp = b.get("input")
            yield b.get("name", "?"), (inp if isinstance(inp, dict) else {}), b.get("id")


def errored_tool_ids(events):
    """tool_use_ids whose tool_result carried is_error — used to discard failed step marks."""
    bad = set()
    for ev in events:
        if ev.get("type") != "user":
            continue
        for b in content_blocks(ev):
            if b.get("type") == "tool_result" and b.get("is_error"):
                tid = b.get("tool_use_id")
                if isinstance(tid, str):
                    bad.add(tid)
    return bad


def tool_result_texts(ev):
    """Yield the text carried by tool_result blocks in a user event."""
    for _, text in tool_result_texts_tid(ev):
        yield text


def tool_result_texts_tid(ev):
    """Yield (tool_use_id, text) for each tool_result block in a user event."""
    if ev.get("type") != "user":
        return
    for b in content_blocks(ev):
        if b.get("type") != "tool_result":
            continue
        tid = b.get("tool_use_id")
        c = b.get("content")
        if isinstance(c, str):
            yield tid, c
        elif isinstance(c, list):
            for x in c:
                if isinstance(x, dict) and x.get("type") == "text" and isinstance(x.get("text"), str):
                    yield tid, x["text"]


# parse_marker_body is re-exported from span_lib above (single source of truth).

META_KEYS = {"run", "version", "effort", "tier", "links"}
# marker channel preference (v2.1): expanded echo output > pasted command > other results
_SRC_RANK = {"echo-result": 0, "command": 1, "result": 2}


def _is_template_value(v):
    """True for a field value that is unexpanded shell text ($_RUN, $(...), ${...})
    or an unfilled skill-text placeholder (<pasted-run-id>, <kebab-word>, ...).
    Applied to identity fields only — never to 'would' free text."""
    return not isinstance(v, str) or "$" in v or v.startswith("<")


# META values that are syntactically present but carry no real identity — a
# degraded capture writes these when the real value was unavailable. They do
# NOT count toward completeness (finding 1), so a later META with real values
# beats an earlier all-degraded one instead of tying and losing to
# first-arrival. They remain VALID to record when no better META exists.
# 'pending' is the skills' not-yet-known links= placeholder.
_UNFILLED_META_VALUES = {"", "unknown", "none", "pending"}


def _meta_field_filled(v):
    """True when a META identity value is REAL — a string that is neither a
    template/unexpanded form ($_RUN, <placeholder>) nor a degraded fill
    ('unknown', 'none', 'PENDING', empty). Only real values score toward
    completeness; everything else is present-but-unfilled."""
    return (
        isinstance(v, str)
        and not _is_template_value(v)
        and v.strip().lower() not in _UNFILLED_META_VALUES
    )


def _meta_completeness(fields):
    """Count of identity fields present with a REAL value (see
    _meta_field_filled). Basis of the v2.2 most-complete-wins META ranking: a
    later META carrying real values must beat an earlier degraded one — e.g.
    version=v0.5.2 effort=high links=<real id> over version=unknown
    effort=unknown links=none (or links=PENDING) — rather than tie on a naive
    present-key count and lose to first-arrival. Degraded values stay VALID to
    record when they are the only META present; they simply do not score."""
    return sum(1 for k in META_KEYS if _meta_field_filled(fields.get(k)))


def _marker_hits(events, lo, hi):
    """Yield (idx, source, raw, kind, fields, ts_iso) for every span-marker
    occurrence in events[lo:hi], in event order. source is 'echo-result' (the
    tool_result of a Bash call whose command string itself contains a COMPLETE
    span marker — i.e. the expanded output of a marker echo/embed; a mere
    mention like `grep -n 'SPAN-META'` does NOT qualify), 'command' (a Bash
    tool-call command string), or 'result' (any other tool_result text, e.g. a
    grep or a Read of a file that embeds markers — an OBSERVATION channel,
    never an emission channel). No dedup here — callers dedup as needed."""
    bash_cmd_by_tid = {}
    for k in range(lo, hi):
        for name, inp, tid in tool_uses(events[k]):
            if name == "Bash" and isinstance(inp.get("command"), str) and isinstance(tid, str):
                bash_cmd_by_tid[tid] = inp["command"]
    for k in range(lo, hi):
        ev = events[k]
        texts = [
            ("command", inp["command"])
            for name, inp, _ in tool_uses(ev)
            if name == "Bash" and isinstance(inp.get("command"), str)
        ]
        for tid, text in tool_result_texts_tid(ev):
            cmd = bash_cmd_by_tid.get(tid) if isinstance(tid, str) else None
            texts.append(
                ("echo-result" if cmd and MARKER_RE.search(cmd) else "result", text)
            )
        if not texts:
            continue
        t = parse_ts(ev)
        ts_iso = t.isoformat() if t is not None else None
        for src, text in texts:
            for m in MARKER_RE.finditer(text):
                yield k, src, m.group(0), m.group(1), parse_marker_body(m.group(2)), ts_iso


def extract_meta(events, start, end):
    """Pick the run's SPAN-META from its window (identity is window-scoped).
    Returns (fields_or_None, raw_or_None, malformed_count, template_only_seen).

    Selection (v2.1): EMISSION channels only — 'echo-result' (expanded output
    of the run's own marker echo, best) then 'command' (a fully-pasted echo
    command). Plain 'result' text (grep/Read of marker-bearing files) is an
    observation, never this run's identity — a foreign META read from a file
    must not become this run's run_id (codex review finding 2). A candidate
    with any template-form identity value (run=$_RUN, version=$(git ...),
    effort=<effort-or-unknown>) is skipped — the expanded twin of a same-call
    mint+echo is preferred over its unexpanded command string, which is the
    v2.0 defect that recorded '$_RUN' as run_id (dogfood #3, 2026-07-02).

    Most-complete wins (v2.2, the F7 fix): among surviving candidates, one
    with MORE real identity fields beats one with fewer — 'PENDING' is not
    real — so a later corrected META with links=<real id> beats an earlier
    links=PENDING instead of losing to first-arrival. Ties keep the v2.1
    order: channel rank, then earliest."""
    best = None  # ((-completeness, src_rank, arrival_order), fields, raw)
    malformed, template_seen, order = 0, False, 0
    seen_raw = set()
    for _, src, raw, kind, fields, _ in _marker_hits(events, start, end):
        if kind != "SPAN-META" or raw in seen_raw:
            continue
        seen_raw.add(raw)
        if src == "result":
            continue  # observation channel: file/grep content, not this run's emission
        present = META_KEYS & fields.keys()
        if not present:
            malformed += 1
            continue
        if any(_is_template_value(fields[k]) for k in present):
            template_seen = True
            continue
        key = (-_meta_completeness(fields), _SRC_RANK[src], order)
        order += 1
        if best is None or key < best[0]:
            best = (key, fields, raw)
    if best is None:
        return None, None, malformed, template_seen
    return best[1], best[2], malformed, template_seen


def attribute_markers(events, run_specs, runs):
    """Session-wide CATCH/NEARMISS attribution (v2.1). Fills each run's
    catches/near_misses lists and counts, appends per-run warnings, and
    returns the transcript's orphan count.

    Rules, in order, for each well-formed marker:
    - run= equals a run's recovered run_id → that run, wherever the marker
      sits (attribution window is the session; the COST window is unchanged).
    - otherwise, marker EMITTED (echo command / echo output — never a plain
      file-read 'result') inside a run's cost window → that run (v2.0
      fallback; covers markers whose run= is missing/unexpanded and runs
      whose META was lost). A foreign marker merely READ mid-window stays
      un-attributed (codex review finding 2).
    - otherwise → orphan: counted once per raw string, attributed nowhere
      (embedded copies of other sessions' markers, read during review).
    Dedup (v2.2) is per (attribution target, normalized content) — kind +
    seam/class/caught_by + whitespace-collapsed would — NOT per raw string:
    the echo command (run= possibly unexpanded), its expanded tool_result,
    and any feedback-file embed or read-back of ONE emission collapse to one
    count even where their raw strings differ. The v2.1 (raw, target) dedup
    missed the unexpanded-command/expanded-result twin pair, counting every
    such catch ×2. Among duplicates the expanded, run-id-joined occurrence
    wins (authoritative marker_run_id/in_window; no spurious unexpanded-run
    warning when an expanded twin exists), emission channels beat read-backs,
    then earliest. The same content legitimately emitted in TWO different
    runs' windows still counts in both (codex review finding 3), and two
    genuine same-class catches with different would= text both survive —
    (seam,class) alone would be lossy. ACCEPTED LOSS (documented trade-off,
    codex finding 4): because the key whitespace-collapses would=, two GENUINE
    catches that differ ONLY in would= whitespace formatting collapse to one —
    deliberately, since re-injected marker copies routinely differ only in
    line-wrapping across echo/read-back contexts, which is exactly the
    duplication this kills.
    Template-form markers (placeholder seam/class/caught_by) and markers with
    required keys missing are counted per containing window, never attributed."""
    id_to_run = {}
    for n, run in enumerate(runs):
        rid = run.get("run_id")
        if isinstance(rid, str) and rid and rid not in id_to_run:
            id_to_run[rid] = n

    def window_index(k):
        for n, (_, i, j) in enumerate(run_specs):
            if i <= k < j:
                return n
        return None

    per_run = [
        {"catches": [], "near_misses": [], "malformed": 0, "template": 0, "unexpanded_run": 0}
        for _ in runs
    ]
    orphans = 0
    seen_invalid = set() # raw — malformed/template/orphan counted once per raw
    best = {}            # (target, kind, content key) → best-ranked occurrence
    seq = 0
    for k, src, raw, kind, fields, ts_iso in _marker_hits(events, 0, len(events)):
        if kind == "SPAN-META":
            continue
        seq += 1
        widx = window_index(k)
        required = {"seam", "class"} if kind == "SPAN-CATCH" else {"class", "caught_by"}
        if not (required <= fields.keys()):
            if raw not in seen_invalid:
                seen_invalid.add(raw)
                if widx is not None:
                    per_run[widx]["malformed"] += 1
            continue
        if any(_is_template_value(fields[key]) for key in required):
            if raw not in seen_invalid:
                seen_invalid.add(raw)
                if widx is not None:
                    per_run[widx]["template"] += 1
            continue
        mrid = fields.get("run")
        run_usable = isinstance(mrid, str) and mrid and not _is_template_value(mrid)
        unexpanded_fallback = False
        if run_usable and mrid in id_to_run:
            target = id_to_run[mrid]
        elif widx is not None and src != "result":
            # emission channels only — a marker READ from a file mid-window is
            # someone else's marker, not this run's
            target = widx
            unexpanded_fallback = isinstance(mrid, str) and "$" in mrid
        else:
            if raw not in seen_invalid:
                seen_invalid.add(raw)
                orphans += 1
            continue
        # content key: run= is deliberately EXCLUDED (the unexpanded twin says
        # $_RUN where the expanded twin says the real id — that is the ×2 bug);
        # would= is whitespace-collapsed for the key only, stored verbatim
        content = (
            (fields["seam"],) if kind == "SPAN-CATCH" else (fields["caught_by"],)
        ) + (fields["class"], " ".join(fields.get("would", "").split()))
        key = (target, kind) + content
        # rank: expanded (usable run=) beats template-form, emission channels
        # beat read-backs, then earliest occurrence wins
        rank = (0 if run_usable else 1, 0 if src != "result" else 1, seq)
        cand = {
            "rank": rank, "order": seq, "kind": kind, "fields": fields,
            "raw": raw, "mrid": mrid, "widx": widx, "target": target,
            "ts": ts_iso, "unexpanded_fallback": unexpanded_fallback,
        }
        prev = best.get(key)
        if prev is None:
            best[key] = cand
        elif rank < prev["rank"]:
            cand["order"] = prev["order"]  # keep first-seen position: stable output order
            best[key] = cand

    for cand in sorted(best.values(), key=lambda c: c["order"]):
        fields, target = cand["fields"], cand["target"]
        if cand["unexpanded_fallback"]:
            per_run[target]["unexpanded_run"] += 1
        obj = {
            "class": fields["class"],
            "would": fields.get("would", ""),
            "ts": cand["ts"],
            "raw": cand["raw"],
            "marker_run_id": cand["mrid"] if isinstance(cand["mrid"], str) else None,
            "in_window": cand["widx"] == target,
            # emitter split (F13-iv): a tool-emitted marker carries emitter=tool
            # (a forced, deterministic side effect from span_lib.append_marker);
            # a human/model marker carries no emitter or emitter=model. Recording
            # it per occurrence keeps the JUDGING corpus (model-adjudicated
            # catches, the yield metric) separable from the generated one — a
            # tool marker is a mechanical instrument firing, never evidence that
            # a MODEL noticed something, so it must never inflate catch-yield.
            "emitter": (fields.get("emitter") or "model").strip().lower(),
        }
        if cand["kind"] == "SPAN-CATCH":
            obj["seam"] = fields["seam"]
            per_run[target]["catches"].append(obj)
        else:
            obj["caught_by"] = fields["caught_by"]
            per_run[target]["near_misses"].append(obj)

    for run, bucket in zip(runs, per_run):
        run["catches"] = bucket["catches"]
        run["near_misses"] = bucket["near_misses"]
        run["catch_count"] = len(bucket["catches"])
        run["near_miss_count"] = len(bucket["near_misses"])
        # Separable corpus counts (F13-iv). catch_count / near_miss_count stay
        # the TOTAL (unchanged contract). The *_judging_* counts exclude
        # emitter=tool markers — they are the model-yield denominator/numerator;
        # the *_tool_* counts are the mechanical-instrument corpus.
        run["tool_catch_count"] = sum(1 for c in bucket["catches"] if c["emitter"] == "tool")
        run["judging_catch_count"] = run["catch_count"] - run["tool_catch_count"]
        run["tool_near_miss_count"] = sum(
            1 for c in bucket["near_misses"] if c["emitter"] == "tool"
        )
        run["judging_near_miss_count"] = run["near_miss_count"] - run["tool_near_miss_count"]
        if bucket["malformed"]:
            run["warnings"].append(
                f"{bucket['malformed']} malformed span marker(s) ignored (required keys missing)"
            )
        if bucket["template"]:
            run["warnings"].append(
                f"{bucket['template']} template-form marker(s) in window ignored "
                f"(unexpanded $-form or <placeholder> identity fields)"
            )
        if bucket["unexpanded_run"]:
            run["warnings"].append(
                f"{bucket['unexpanded_run']} marker(s) with unexpanded run= (e.g. $_RUN) "
                f"attributed by window fallback — writer did not paste the minted id"
            )
    return orphans


def is_human_prompt(ev):
    """A user event that is the human acting (typed text or a slash command) —
    not a tool result, not harness meta, not captured command output."""
    if ev.get("type") != "user" or ev.get("isMeta"):
        return False
    if any(b.get("type") == "tool_result" for b in content_blocks(ev)):
        return False
    text = text_of(ev)
    if not text.strip() or "<local-command-stdout>" in text:
        return False
    return True


def run_start_skill(ev):
    """Return the span skill name if this event begins a run, else None."""
    for name, inp, _ in tool_uses(ev):
        if name == "Skill" and inp.get("skill") in SKILLS:
            return inp["skill"]
    if ev.get("type") == "user":
        text = text_of(ev).lstrip()
        # only a command wrapper AT THE START of the message is an invocation —
        # quoted/discussed markers deeper in ordinary text are not
        if text.startswith("<command-"):
            m = CMD_RE.search(text[:300])
            if m:
                return m.group(1)
    return None


def step_mark(ev, bad_ids=frozenset()):
    """Return the step number marked by this event's non-errored Bash call(s), else None."""
    for name, inp, tid in tool_uses(ev):
        if name != "Bash" or (isinstance(tid, str) and tid in bad_ids):
            continue
        cmd = inp.get("command")
        if not isinstance(cmd, str):
            continue
        if "span-state" not in cmd and "steps_complete" not in cmd:
            continue
        for rx in MARK_RES:
            m = rx.search(cmd)
            if m:
                return int(m.group(1))
        if INIT_RE.search(cmd):
            return 0
    return None


def load_events(path):
    events, malformed = [], 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            if isinstance(ev, dict):
                events.append(ev)
    return events, malformed


def find_runs(events, bad_ids):
    """Return ([(skill, start_idx, end_idx)], notes); end_idx exclusive.

    Ghost coalescing (v2.1, two classes — both split one human invocation into
    a zero/near-zero ghost run plus the real run, polluting history counts;
    observed 2026-07-02 dogfood #3):
    - Same-skill starts with no genuine human prompt between them (a typed
      wrapper re-detected via the assistant's own Skill tool call) coalesce
      into one run at the earliest start.
    - A start with ZERO assistant events before the next same-skill start was
      abandoned before the skill ran (e.g. /span-start, then /model, then
      /span-start again 15s later) — it is dropped as superseded; the
      re-invocation is the run. A note is attached to the surviving run's
      warnings. An abandoned start with no re-invocation is kept (zero-token
      row, visible as such), never silently dropped."""
    raw_starts = [(i, s) for i, ev in enumerate(events) if (s := run_start_skill(ev))]
    starts, notes = [], {}
    for i, s in raw_starts:
        if starts:
            pi, ps = starts[-1]
            if ps == s and not any(is_human_prompt(events[k]) for k in range(pi + 1, i)):
                continue  # same invocation re-detected (wrapper → Skill call) — coalesce
            if ps == s and not any(
                events[k].get("type") == "assistant" for k in range(pi, i)
            ):
                # prior same-skill start never got a single assistant event:
                # abandoned (user re-invoked, often after /model) — superseded
                starts[-1] = (i, s)
                notes[i] = (
                    "a same-skill invocation shortly before this one produced no "
                    "assistant activity and was superseded by this start (ghost "
                    "coalesced; v2.0 counted it as a separate zero-token run)"
                )
                continue
        starts.append((i, s))
    specs = []
    for n, (i, skill) in enumerate(starts):
        hard_end = starts[n + 1][0] if n + 1 < len(starts) else len(events)
        end = next(
            (j for j in range(i + 1, hard_end) if is_human_prompt(events[j])), hard_end
        )
        # span-start only: a mid-run human reply must not truncate measurement
        # while step marks are still landing — extend through the last mark's turn.
        if skill == "span-start":
            while True:
                later_marks = [
                    j
                    for j in range(end, hard_end)
                    if step_mark(events[j], bad_ids) is not None
                ]
                if not later_marks:
                    break
                end = next(
                    (
                        j
                        for j in range(later_marks[-1] + 1, hard_end)
                        if is_human_prompt(events[j])
                    ),
                    hard_end,
                )
        specs.append((skill, i, end))
    return specs, notes


def analyze_run(events, skill, start, end, path, idle_threshold, suspect_gap, bad_ids):
    window = events[start:end]
    timed = [(t, ev) for ev in window if (t := parse_ts(ev)) is not None]
    # S8 (v2.2): count untimed events by type — a missing type is "?" so it
    # can never silently pass the NON_TEMPORAL_TYPES allowlist below
    untimed_by_type = Counter(
        ev.get("type") if isinstance(ev.get("type"), str) else "?"
        for ev in window
        if parse_ts(ev) is None
    )
    untimed = sum(untimed_by_type.values())
    # transcript file order is write order, not event-time order (attachment and
    # queue events are stamped early, written late — inversions up to ~30s observed);
    # sort by timestamp for all timing math
    file_order_inversions = sum(1 for a, b in zip(timed, timed[1:]) if b[0] < a[0])
    timed.sort(key=lambda p: p[0])

    tools = Counter()
    usage_by_req = {}
    models = Counter()
    marks = []
    for k, ev in enumerate(window):
        for name, _, _ in tool_uses(ev):
            tools[name] += 1
        if ev.get("type") == "assistant":
            msg = ev.get("message") if isinstance(ev.get("message"), dict) else {}
            usage, req = msg.get("usage"), ev.get("requestId")
            if isinstance(usage, dict):
                key = req if isinstance(req, str) else f"_noreq_{k}"
                usage_by_req[key] = (usage, msg.get("model"))  # last occurrence wins
        mk = step_mark(ev, bad_ids)
        if mk is not None:
            t = parse_ts(ev)
            if t is not None:
                marks.append((mk, t))

    for usage, model in usage_by_req.values():
        if isinstance(model, str) and model != "<synthetic>":
            models[model] += 1
    tokens = {
        "output": sum(_num(u.get("output_tokens")) for u, _ in usage_by_req.values()),
        "input_uncached": sum(_num(u.get("input_tokens")) for u, _ in usage_by_req.values()),
        "cache_creation": sum(
            _num(u.get("cache_creation_input_tokens")) for u, _ in usage_by_req.values()
        ),
        "cache_read": sum(
            _num(u.get("cache_read_input_tokens")) for u, _ in usage_by_req.values()
        ),
        "api_calls": len(usage_by_req),
    }

    wall = user_idle = suspect = 0.0
    n_suspect = 0
    if len(timed) >= 2:
        wall = (timed[-1][0] - timed[0][0]).total_seconds()
        for (ta, _), (tb, evb) in zip(timed, timed[1:]):
            gap = (tb - ta).total_seconds()
            if gap > idle_threshold and is_human_prompt(evb):
                user_idle += gap
            elif gap > suspect_gap:
                suspect += gap
                n_suspect += 1

    steps = []
    if marks:
        marks.sort(key=lambda p: p[1])
        prev = timed[0][0] if timed else marks[0][1]
        for mk, t in marks:
            steps.append(
                {
                    "step": mk,
                    "at": t.isoformat(),
                    "since_prev_s": round(max((t - prev).total_seconds(), 0.0), 1),
                }
            )
            prev = t

    meta, meta_raw, malformed_meta, template_meta = extract_meta(events, start, end)

    warnings = []
    if malformed_meta:
        warnings.append(
            f"{malformed_meta} malformed SPAN-META marker(s) ignored (no recognized keys)"
        )
    if meta is None and template_meta:
        warnings.append(
            "SPAN-META seen only in template/unexpanded form (e.g. run=$_RUN from the echo "
            "command string) — identity fields unrecoverable; catches attribute by window fallback"
        )
    if n_suspect:
        warnings.append(
            f"{n_suspect} suspect gap(s) totaling {int(suspect // 60)}m excluded from "
            f"unattended time (gap >{int(suspect_gap // 60)}m not ending at a human prompt "
            f"— likely a session left open, not agent work)"
        )
    loud_untimed = sorted(t for t in untimed_by_type if t not in NON_TEMPORAL_TYPES)
    if loud_untimed:
        # only non-allowlisted types warn per run (S8) — these are NOT known-safe
        # harness metadata and could distort timing; allowlisted ones are counted
        # in the row fields and summarized once per scan in text output
        warnings.append(
            f"{untimed} event(s) in window had no usable timestamp, including "
            f"non-allowlisted type(s): {', '.join(loud_untimed)} — inspect this transcript"
        )
    if file_order_inversions > len(timed) // 4:
        warnings.append(
            f"unusually many file-order/time-order inversions ({file_order_inversions}) — "
            f"timing is computed on sorted timestamps, but inspect this transcript"
        )
    truncated = end == len(events)
    if truncated:
        warnings.append(TRUNCATION_WARNING)

    # Terminal / completion state (GH #36 + 05 §5.2; findings #7, #8). `sealed` = the
    # run reached its explicit terminal marker — the ACTUAL emitted marker line, in
    # assistant text, matched by the STRICT markers (step-5 mark / "HANDOFF SEALED —
    # <safe|NOT safe>" for span-start, "SPAN RECEIVE COMPLETE — run=<minted id>" for
    # span-receive), NOT the bare phrase anywhere in the window (finding #8; see the
    # STRICT-marker note at the module top). `provisional` = a run that has NOT sealed
    # and must not be ingested yet — it is skipped and retried on the next quiet scan.
    #
    # A run is provisional when it is unsealed AND either:
    #   - its window ran to end-of-transcript (truncated — still live / mid-flight), or
    #   - it is INSTRUMENTED, i.e. it emitted a SPAN-META marker in ANY form —
    #     well-formed, template-only (run=$_RUN), or malformed (finding #8) — which
    #     places it in the 0.5.0+/A1e marker-bearing era that is EXPECTED to seal. An
    #     instrumented run that ended before EOF without a seal — a /span-start
    #     superseded by a later human prompt, say — is NOT complete just because its
    #     window is closed; ingesting it would count an un-sealed run as sealed
    #     (finding #7). Such a run stays provisional and is retried once it seals.
    # A pre-marker LEGACY run (NO SPAN-META token at all) never emitted a terminal
    # marker by design, so requiring one would strand it forever. It keeps its existing
    # truncation-only gate: quarantined only while mid-flight (window at EOF),
    # ingestable once its window is stable (ended before EOF).
    mark_steps = {m for m, _ in marks}
    wtext = _window_text(window)
    # Seal detection uses the STRICT markers over the ASSISTANT channel only
    # (finding #8): the emitted completion-marker LINE, not the bare phrase anywhere
    # in the window. A quoted body/doc (tool_result / Bash) or a template placeholder
    # can no longer mark an unsealed run as sealed. The step-5 mark stays a valid
    # span-start seal — it is a structured state write, not a free-text phrase.
    stext = _sealing_text(window)
    if skill == "span-start":
        sealed = (5 in mark_steps) or bool(SEAL_MARKER_RE.search(stext))
    else:
        sealed = bool(RECEIVE_COMPLETE_MARKER_RE.search(stext))
    # A run is INSTRUMENTED (0.5.0+/A1e era, EXPECTED to seal) if it emitted a
    # SPAN-META marker in ANY form — including a template-only (run=$_RUN) or
    # malformed one. A degraded marker is still proof the run is marker-bearing, so
    # an unsealed one stays provisional and is retried, never ingested as legacy
    # (finding #8). Only a truly pre-marker run (no SPAN-META token at all) gets the
    # legacy truncation-only carve-out below.
    instrumented = (meta is not None) or template_meta or (malformed_meta > 0)
    provisional = (not sealed) and (truncated or instrumented)
    # receive-orphan (05 §5.2 Change C): an acceptance write with no completion
    # signal in the same receive window — a received-stamped body with no closed
    # receive. On 0.6.0 bodies Change B prevents this; it should only catch
    # pre-0.6.0 stragglers.
    receive_orphan = (
        skill == "span-receive"
        and bool(ACCEPTANCE_WRITE_RE.search(wtext))
        and not RECEIVE_COMPLETE_RE.search(wtext)
    )
    if receive_orphan:
        warnings.append(
            "receive-orphan: an ACCEPTANCE write exists in this window with no "
            "'SPAN RECEIVE COMPLETE' — a received-stamped handoff with no closed receive"
        )

    if skill == "span-start" and not marks:
        warnings.append("no step marks found — per-step timing unavailable")
    if skill == "span-start" and marks and 5 not in {m for m, _ in marks}:
        warnings.append("step 5 (seal) never marked in this window")
    if not timed:
        warnings.append("no timestamped events in window — durations are zero")

    return {
        "schema_version": SCHEMA_VERSION,
        "parser_version": PARSER_VERSION,
        "skill": skill,
        "transcript": os.path.abspath(path),
        "session_id": os.path.splitext(os.path.basename(path))[0],
        "project_slug": os.path.basename(os.path.dirname(os.path.abspath(path))),
        "model": models.most_common(1)[0][0] if models else "unknown",
        "models": dict(models.most_common()),
        "started_at": timed[0][0].isoformat() if timed else None,
        "ended_at": timed[-1][0].isoformat() if timed else None,
        "wall_clock_s": round(wall, 1),
        "user_idle_s": round(user_idle, 1),
        "suspect_gap_s": round(suspect, 1),
        "unattended_s": round(max(wall - user_idle - suspect, 0.0), 1),
        "idle_threshold_s": idle_threshold,
        "events_in_window": len(window),
        # completion / concurrency-gate fields (v2.3; GH #36 + 05 §5.2). All
        # additive; consumers treating a missing field as null/False stay correct
        # on v1/v2.2 rows.
        "sealed": sealed,
        "provisional": provisional,
        "receive_orphan": receive_orphan,
        # v2.2 additive fields (S8) — untimed-event census for this window
        "untimed_events": untimed,
        "untimed_by_type": dict(untimed_by_type),
        "tool_calls_total": sum(tools.values()),
        "tool_calls": dict(tools.most_common()),
        "tokens": tokens,
        "steps": steps,
        # v2 marker-derived fields (all null / empty / 0 on runs that emitted
        # no markers — i.e., every pre-0.5.0 run)
        "run_id": meta.get("run") if meta else None,
        "span_version": meta.get("version") if meta else None,
        "effort": meta.get("effort") if meta else None,
        "tier": meta.get("tier") if meta else None,
        "link_run_id": meta.get("links") if meta else None,
        "span_meta_raw": meta_raw,
        # catches/near_misses are filled by attribute_markers() after ALL runs
        # in the transcript are analyzed (session-wide run-id join, v2.1)
        "catches": [],
        "near_misses": [],
        "catch_count": 0,
        "near_miss_count": 0,
        # emitter-split corpus counts (F13-iv); filled by attribute_markers().
        # Total counts above stay the contract; these separate the mechanical
        # (emitter=tool) corpus from the model-judged one.
        "tool_catch_count": 0,
        "judging_catch_count": 0,
        "tool_near_miss_count": 0,
        "judging_near_miss_count": 0,
        "warnings": warnings,
    }


def analyze_events(events, path, idle_threshold, suspect_gap):
    """The one pipeline over a transcript's events: find runs (ghost-coalesced),
    analyze each (cost + META identity), then attribute catches/near-misses
    session-wide. Returns (runs, orphan_marker_count). Used by main() and tests
    so there is exactly one code path."""
    bad_ids = errored_tool_ids(events)
    specs, notes = find_runs(events, bad_ids)
    runs = []
    for skill, i, j in specs:
        run = analyze_run(events, skill, i, j, path, idle_threshold, suspect_gap, bad_ids)
        if i in notes:
            run["warnings"].append(notes[i])
        runs.append(run)
    orphans = attribute_markers(events, specs, runs) if runs else 0
    return runs, orphans


def fmt_duration(s):
    s = int(round(s))
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m{s % 60:02d}s"
    return f"{s // 3600}h{(s % 3600) // 60:02d}m"


def render(run):
    lines = []
    lines.append(
        f"{run['skill']}  ·  {run['project_slug']}  ·  {run['model']}  ·  "
        f"{run['started_at'] or '??'}"
    )
    parts = (
        f"  wall {fmt_duration(run['wall_clock_s'])}"
        f"  =  unattended {fmt_duration(run['unattended_s'])}"
        f"  +  user-idle {fmt_duration(run['user_idle_s'])}"
    )
    if run["suspect_gap_s"]:
        parts += f"  +  suspect-gap {fmt_duration(run['suspect_gap_s'])}"
    lines.append(
        parts + f"  (idle = gaps >{int(run['idle_threshold_s'])}s before a human prompt)"
    )
    t = run["tokens"]
    lines.append(
        f"  tokens: out {t['output']:,} · in {t['input_uncached']:,} · "
        f"cache-write {t['cache_creation']:,} · cache-read {t['cache_read']:,} "
        f"({t['api_calls']} api calls, deduped by requestId)"
    )
    top = ", ".join(f"{k}×{v}" for k, v in list(run["tool_calls"].items())[:6])
    lines.append(f"  tools: {run['tool_calls_total']} calls — {top}")
    if run["steps"]:
        seq = "  ".join(
            f"[{s['step']}] +{fmt_duration(s['since_prev_s'])}" for s in run["steps"]
        )
        lines.append(f"  steps: {seq}")
    if run.get("run_id") or run.get("catch_count") or run.get("near_miss_count"):
        tool_c = run.get("tool_catch_count", 0)
        catch_note = (
            f"{run.get('catch_count', 0)}"
            + (f" ({tool_c} tool-emitted)" if tool_c else "")
        )
        lines.append(
            f"  v2: run={run.get('run_id') or '—'} · span={run.get('span_version') or '—'} · "
            f"effort={run.get('effort') or '—'} · tier={run.get('tier') or '—'} · "
            f"catches={catch_note} · near-misses={run.get('near_miss_count', 0)}"
        )
    if run.get("provisional"):
        lines.append("  ⧗ provisional (un-sealed) — not ingested this scan")
    for w in run["warnings"]:
        lines.append(f"  ⚠ {w}")
    return "\n".join(lines)


def untimed_summary_line(runs):
    """One scan-level line summarizing ALLOWLISTED untimed events across runs
    (S8), or None when there are none. Non-allowlisted untimed types are not
    summarized here — they already warned loudly on their own run — and
    identity-loss warnings are untouched by this demotion."""
    total = Counter()
    n_runs = 0
    for run in runs:
        by_type = run.get("untimed_by_type")
        if not isinstance(by_type, dict):
            continue
        allowed = {t: c for t, c in by_type.items() if t in NON_TEMPORAL_TYPES}
        if allowed:
            n_runs += 1
            total.update(allowed)
    if not total:
        return None
    parts = ", ".join(f"{t}×{c}" for t, c in total.most_common())
    return (
        f"{sum(total.values())} untimed event(s) across {n_runs} run(s) were "
        f"non-temporal harness metadata ({parts}) — no effect on timing math"
    )


def scan_dir(root):
    for dirpath, _, names in os.walk(os.path.expanduser(root)):
        for n in sorted(names):
            if n.endswith(".jsonl") and not n.startswith("agent-"):
                yield os.path.join(dirpath, n)


def run_key(run):
    return (run.get("session_id"), run.get("skill"), run.get("started_at"))


def existing_history_keys(hist_path):
    keys = set()
    if not os.path.isfile(hist_path):
        return keys
    with open(hist_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                keys.add(run_key(row))
    return keys


def is_truncated(row):
    """True if this row is a mid-flight capture — its window ended at
    end-of-transcript (the exact TRUNCATION_WARNING string in its warnings).
    v1 rows and rows without warnings are complete."""
    ws = row.get("warnings")
    if not isinstance(ws, list):
        return False
    return any(isinstance(w, str) and TRUNCATION_WARNING in w for w in ws)


# Material fields for the --append-history refresh compare (S2). Warning TEXT
# is deliberately NOT material — rewording a warning must never refresh a row;
# these are the fields trend analysis actually reads. Identity fields are
# included so parser-side META fixes (e.g. links=PENDING → real id, the F7
# most-complete rule) reach stored rows via append, not only via
# --rebuild-history; span_version is one of them (finding 2).
MATERIAL_NUMERIC_FIELDS = ("catch_count", "near_miss_count", "wall_clock_s", "unattended_s")
MATERIAL_TOKEN_FIELDS = ("output", "input_uncached", "cache_creation", "cache_read", "api_calls")
MATERIAL_IDENTITY_FIELDS = ("run_id", "span_version", "link_run_id", "effort", "tier")


def _payload_digest(row, field):
    """Order-preserving canonical serialization of a row's catches or
    near_misses list — the FULL content of every object (class, would,
    seam/caught_by, marker_run_id, in_window, ts, raw), not just its length.
    material_diff compares these so a parser upgrade that corrects catch
    payloads (a recovered marker_run_id, a healed raw) with UNCHANGED counts is
    still seen as material and refreshes the stored row."""
    items = row.get(field)
    if not isinstance(items, list):
        items = []
    return json.dumps(
        [x for x in items if isinstance(x, dict)], sort_keys=True, default=str
    )


def material_diff(stored, incoming):
    """List of 'field old→new' strings where two same-key rows differ
    MATERIALLY. Empty = materially identical (append skips the incoming row).
    Missing numeric fields compare as 0 (additive-schema rule: v1 rows lack
    the v2 counts); identity fields compare as-is (None ≠ a recovered id).

    Beyond counts, this also compares span_version, span_meta_raw, and the FULL
    payloads of the catches / near_misses lists (finding 2). A parser upgrade
    that corrects catch payloads or a row's META raw — same counts, better data
    — is therefore material, so stored rows SELF-HEAL on the next append-scan
    rather than only via --rebuild-history. Refresh runs in both directions;
    the sole never-downgrade rule stays STRICTLY truncation-scoped (enforced in
    append_history, not here)."""
    diffs = []
    if is_truncated(stored) != is_truncated(incoming):
        diffs.append(f"truncated {is_truncated(stored)}→{is_truncated(incoming)}")
    for f in MATERIAL_NUMERIC_FIELDS:
        a, b = _num(stored.get(f)), _num(incoming.get(f))
        if a != b:
            diffs.append(f"{f} {a}→{b}")
    st = stored.get("tokens") if isinstance(stored.get("tokens"), dict) else {}
    it = incoming.get("tokens") if isinstance(incoming.get("tokens"), dict) else {}
    for f in MATERIAL_TOKEN_FIELDS:
        a, b = _num(st.get(f)), _num(it.get(f))
        if a != b:
            diffs.append(f"tokens.{f} {a}→{b}")
    for f in MATERIAL_IDENTITY_FIELDS:
        a, b = stored.get(f), incoming.get(f)
        if a != b:
            diffs.append(f"{f} {a!r}→{b!r}")
    if stored.get("span_meta_raw") != incoming.get("span_meta_raw"):
        diffs.append(
            f"span_meta_raw {stored.get('span_meta_raw')!r}→{incoming.get('span_meta_raw')!r}"
        )
    for f in ("catches", "near_misses"):
        if _payload_digest(stored, f) != _payload_digest(incoming, f):
            diffs.append(f"{f} payload changed")
    return diffs


def _backup_history(hist):
    """Copy hist to a UNIQUE .bak path and return it. The name carries the UTC
    second, this PID, and 6 random hex chars; the file is created with
    O_CREAT|O_EXCL, so even a suffix collision can never silently overwrite an
    existing backup — on EEXIST a fresh suffix is drawn (finding 3, round-2
    hardening: exclusive-create, not collision-resistance). One backup per
    invocation. NOTE: unique names prevent silent backup loss; they do NOT make
    concurrent scans over the same history file safe — the
    no-scan-while-a-span-is-live rule is the operational guard for that."""
    while True:
        backup = "{}.bak-{}-{}-{}".format(
            hist,
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
            os.getpid(),
            os.urandom(3).hex(),
        )
        try:
            fd = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            break
        except FileExistsError:
            continue
    with os.fdopen(fd, "wb") as out, open(hist, "rb") as src:
        shutil.copyfileobj(src, out)
    shutil.copystat(hist, backup)
    return backup


def _atomic_replace_lines(hist, out_lines):
    """Write out_lines (one JSON row per line) to a per-invocation UNIQUE temp
    file in hist's own directory, then os.replace it onto hist. The unique temp
    name (tempfile.NamedTemporaryFile) means parallel invocations can never
    clobber a shared '<hist>.tmp' mid-write (finding 3); the same-directory
    placement keeps os.replace atomic on one filesystem. Concurrent scans over
    the same history file remain unsupported — see _backup_history."""
    parent = os.path.dirname(hist) or "."
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=parent,
        prefix=os.path.basename(hist) + ".tmp-", delete=False,
    ) as tf:
        tmp = tf.name
        for line in out_lines:
            tf.write(line + "\n")
    os.replace(tmp, hist)


def append_history(hist_path, runs):
    """--append-history, refresh-aware (S2, v2.2). A history row is a snapshot
    of a transcript that may still have been growing, so a same-key incoming
    run is COMPARED (material_diff) instead of blindly skipped:

    - key not in the file → appended, as always;
    - materially identical → skipped (warning rewording alone never refreshes);
    - stored row complete + incoming truncated → refused with a printed reason
      (the never-downgrade rule, scoped STRICTLY to truncation: a mid-flight
      capture must not shadow a completed row);
    - any other material difference → refreshed in place, in BOTH directions —
      counts legitimately SHRINK under a corrected parser as well as grow when
      a still-open session emitted post-append markers.

    Any refresh backs the file up ONCE per invocation (a uniquely-named .bak)
    and rewrites it via a uniquely-named temp file + atomic rename (the
    --rebuild-history mechanism); untouched lines — including unparseable ones —
    are preserved verbatim. Prints one line per refresh/refusal and a summary to
    stderr. Returns {"appended", "refreshed", "skipped", "refused_downgrade"}
    counts.

    Concurrent scans over the same history file are unsupported: the unique
    backup/temp names prevent silent backup loss and mid-write clobbering, but
    they do NOT serialize two writers — the no-scan-while-a-span-is-live rule is
    the operational guard for that."""
    hist = os.path.expanduser(hist_path)
    parent = os.path.dirname(hist)
    if parent:
        os.makedirs(parent, exist_ok=True)
    lines, rows_by_idx, key_to_idxs = [], {}, {}
    if os.path.isfile(hist):
        with open(hist, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                lines.append(line.rstrip("\n"))
                try:
                    row = json.loads(lines[-1])
                except json.JSONDecodeError:
                    continue  # not a row; preserved verbatim on rewrite
                if isinstance(row, dict):
                    idx = len(lines) - 1
                    rows_by_idx[idx] = row
                    key_to_idxs.setdefault(run_key(row), []).append(idx)

    stats = {"appended": 0, "refreshed": 0, "skipped": 0, "refused_downgrade": 0}
    replacements = {}  # line index → refreshed row
    to_append, appended_keys = [], set()
    for run in runs:
        key = run_key(run)
        idxs = key_to_idxs.get(key)
        if not idxs:
            if key in appended_keys:
                stats["skipped"] += 1  # duplicate incoming key this invocation
                continue
            appended_keys.add(key)
            to_append.append(run)
            stats["appended"] += 1
            continue
        stored = replacements.get(idxs[-1], rows_by_idx[idxs[-1]])
        diffs = material_diff(stored, run)
        if not diffs:
            stats["skipped"] += 1
            continue
        if is_truncated(run) and not is_truncated(stored):
            stats["refused_downgrade"] += 1
            print(
                f"NOT refreshed (never-downgrade): stored row {key} is complete but "
                f"the incoming parse is truncated at end-of-transcript — a mid-flight "
                f"capture must not shadow a completed row",
                file=sys.stderr,
            )
            continue
        for idx in idxs:
            replacements[idx] = run
        stats["refreshed"] += 1
        print(
            f"refreshed {run.get('skill')} {run.get('session_id')} @ "
            f"{run.get('started_at')}: " + "; ".join(diffs),
            file=sys.stderr,
        )

    if replacements:
        backup = _backup_history(hist)  # one unique backup per invocation, before any rewrite
        out = [
            json.dumps(replacements[idx]) if idx in replacements else line
            for idx, line in enumerate(lines)
        ]
        out.extend(json.dumps(run) for run in to_append)
        _atomic_replace_lines(hist, out)
        print(f"history backed up to {backup}", file=sys.stderr)
    elif to_append:
        with open(hist, "a", encoding="utf-8") as f:
            for run in to_append:
                f.write(json.dumps(run) + "\n")
    print(
        f"appended {stats['appended']} new run(s) to {hist} "
        f"({stats['refreshed']} refreshed, {stats['skipped']} materially identical "
        f"skipped, {stats['refused_downgrade']} truncated-downgrade(s) refused)",
        file=sys.stderr,
    )
    return stats


def newest_review(reviews_path):
    """(epoch, row) of the newest parseable review row, or None. Second return
    value: whether the file exists at all."""
    p = os.path.expanduser(reviews_path)
    if not os.path.isfile(p):
        return None, False
    newest = None
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            epoch = row.get("epoch")
            if not isinstance(epoch, (int, float)) or isinstance(epoch, bool):
                try:
                    epoch = datetime.fromisoformat(
                        str(row.get("ts")).replace("Z", "+00:00")
                    ).timestamp()
                except ValueError:
                    continue
            if newest is None or epoch > newest[0]:
                newest = (epoch, row)
    return newest, True


# ---------------------------------------------------------------------------
# Trim suspension state (spec 01 §3.4) — the PARSER writes it; G0 (skill) reads
# it. While present, every span run is FULL. Written on a scan/review miss
# record (class=light-path-miss, or a shadow run's seam-A unique SEV≥2 finding),
# cleared only by a maintainer --record-review that names the evidence run.
# ---------------------------------------------------------------------------


def _suspension_path():
    return os.path.join(span_lib.state_dir(), "trim-suspension.json")


def write_trim_suspension(reason, evidence_run):
    """Write (0600) the trim-suspension record. Idempotent — a later miss
    overwrites with the newer evidence. Returns the path."""
    path = _suspension_path()
    rec = {
        "suspended": True,
        "reason": reason,
        "evidence_run": evidence_run,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    span_lib.secure_write(path, json.dumps(rec) + "\n")
    return path


def read_trim_suspension():
    """Return the suspension record dict, or None if no non-empty file exists."""
    path = _suspension_path()
    try:
        if os.path.getsize(path) == 0:
            return None
        with open(path, "r", encoding="utf-8") as fh:
            rec = json.loads(fh.read())
        return rec if isinstance(rec, dict) else None
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def clear_trim_suspension(evidence_run):
    """Clear the suspension IFF the live record's evidence_run matches
    `evidence_run` (a maintainer must name the record being cleared, §3.4).
    Returns (cleared_bool, message)."""
    rec = read_trim_suspension()
    if rec is None:
        return False, "no active trim suspension to clear"
    if rec.get("evidence_run") != evidence_run:
        return False, (
            f"refused: active suspension is for evidence_run "
            f"{rec.get('evidence_run')!r}, not {evidence_run!r} — name the live record"
        )
    try:
        os.unlink(_suspension_path())
    except FileNotFoundError:
        pass
    return True, f"cleared trim suspension (evidence_run={evidence_run!r})"


def record_review(label, reviews_path, files, feedback_dir, clear_suspension=None):
    """--record-review (spec 05 §5.5): append one review row that carries the
    COVERAGE of the review, not just its timestamp — a bare {ts, epoch, label}
    marker resets the governor's time axis whether or not the queue was actually
    reviewed (marker-substitution inside span's own tooling).

    `files` is the resolved list of reviewed feedback files (required; from
    --files or --files-glob). Each must have LEFT the queue — i.e. no longer sit
    directly in `feedback_dir` (it was moved to reviewed/). A record naming any
    file STILL in the queue is REJECTED (nonzero, nothing written). The row
    stores the reviewed basenames + covered count; check_triggers cites it.

    `clear_suspension` (optional): if given, also clear an active trim suspension
    whose evidence_run matches (spec 01 §3.4 — a maintainer names the record)."""
    if not files:
        print(
            "refusing to record review: --files/--files-glob is required (spec 05 §5.5) "
            "— a review record must name the covered files, not just a timestamp",
            file=sys.stderr,
        )
        return 1

    fd = os.path.expanduser(feedback_dir) if feedback_dir else None
    if not fd or not os.path.isdir(fd):
        # GH #41: never record a review against an unverifiable queue — with no
        # readable feedback dir the still-queued check below cannot run, and a
        # review row written anyway resets the governor's time axis on nothing.
        print(
            "refusing to record review: feedback dir missing or not a directory "
            f"({fd}) — the still-queued check cannot run (GH #41)",
            file=sys.stderr,
        )
        return 1
    ids = sorted({os.path.basename(f) for f in files})
    still_queued = [b for b in ids if os.path.isfile(os.path.join(fd, b))]
    if still_queued:
        print(
            "refusing to record review: these named file(s) are still in the queue "
            f"({fd}) — move them to reviewed/ first, a review must not claim coverage "
            f"of un-triaged files: {', '.join(still_queued)}",
            file=sys.stderr,
        )
        return 1

    p = os.path.expanduser(reviews_path)
    parent = os.path.dirname(p)
    if parent:
        os.makedirs(parent, exist_ok=True)
    now = datetime.now(timezone.utc)
    row = {
        "ts": now.isoformat(),
        "epoch": int(now.timestamp()),
        "label": label,
        "files": ids,
        "covered": len(ids),
    }
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(f"recorded review {label!r} at {row['ts']} covering {len(ids)} file(s) → {p}")

    if clear_suspension is not None:
        cleared, msg = clear_trim_suspension(clear_suspension)
        print(msg, file=sys.stderr)
        if not cleared and read_trim_suspension() is not None:
            # naming a non-matching suspension is a maintainer error worth a
            # nonzero exit — the review row is still written (above), but the
            # clear intent failed loudly.
            return 1
    return 0


def near_miss_backlog(history_path, since):
    """Count history rows with near_miss_count>0 started AFTER `since` (epoch, or
    None for all-time). Returns (backlog, total_rows_read, error_or_None). v1
    rows lack the field and never count; a clean v2 run is 0. This is the
    unreviewed self-disclosed near-miss signal — spec 05 §5.1 promotes it from a
    display line to a status TRIGGER INPUT."""
    hp = os.path.expanduser(history_path)
    if not os.path.isfile(hp):
        return None, 0, "no history"
    backlog, total = 0, 0
    try:
        with open(hp, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(row, dict):
                    continue
                total += 1
                nm = row.get("near_miss_count")
                if not isinstance(nm, int) or isinstance(nm, bool) or nm <= 0:
                    continue
                if since is not None:
                    try:
                        t = datetime.fromisoformat(
                            str(row.get("started_at")).replace("Z", "+00:00")
                        ).timestamp()
                    except ValueError:
                        t = None
                    if t is not None and t <= since:
                        continue
                backlog += 1
    except OSError as e:
        return None, total, str(e)
    return backlog, total, None


def check_triggers(feedback_dir, reviews_path, history_path):
    """--check-triggers: informational review-debt status; ALWAYS exits 0.
    Thresholds are the module constants above. Status is escalated by whichever
    of three signals is worst: unreviewed-file count, days-since-review, and
    (spec 05 §5.1) a sudden unreviewed near-miss backlog — the last raises status
    to at least CAUTION independently of the file/day axes."""
    fd = os.path.expanduser(feedback_dir)
    if not os.path.isdir(fd):
        print("SPAN-REVIEW-DEBT: NOMINAL (no feedback dir — not a maintainer machine)")
        return 0

    try:
        _names = os.listdir(fd)
    except OSError as e:
        # GH #41: an existing-but-unreadable dir is a config error, not a crash
        # and not a silent NOMINAL.
        print(f"SPAN-REVIEW-DEBT: CONFIG-ERROR — feedback dir unreadable: {e}")
        return 0
    n_files = sum(
        1
        for n in _names
        if n.endswith(".md") and os.path.isfile(os.path.join(fd, n))
    )
    newest, reviews_exist = newest_review(reviews_path)
    days = None
    if newest is not None:
        days = max((datetime.now(timezone.utc).timestamp() - newest[0]) / 86400.0, 0.0)

    # near-miss backlog is computed BEFORE the status decision so it can escalate.
    since = newest[0] if newest else None
    backlog, bl_total, bl_err = near_miss_backlog(history_path, since)

    if n_files >= EXHAUSTED_UNREVIEWED_FILES or (
        days is not None and days >= EXHAUSTED_DAYS_SINCE_REVIEW
    ):
        status = "EXHAUSTED"
    elif n_files >= CAUTION_UNREVIEWED_FILES or (
        days is not None and days >= CAUTION_DAYS_SINCE_REVIEW
    ):
        status = "CAUTION"
    else:
        status = "NOMINAL"

    backlog_escalated = False
    if backlog is not None and backlog >= CAUTION_NEARMISS_BACKLOG and status == "NOMINAL":
        status = "CAUTION"
        backlog_escalated = True

    print(f"SPAN-REVIEW-DEBT: {status}")
    print(
        f"  unreviewed feedback: {n_files} .md file(s) directly in {fd} "
        f"(caution ≥{CAUTION_UNREVIEWED_FILES}, exhausted ≥{EXHAUSTED_UNREVIEWED_FILES})"
    )
    if days is not None:
        # cite the covered file count from the review record (spec 05 §5.5): a
        # review that reset the clock without covering the queue is a marker with
        # less meaning than one that names its coverage.
        cov = newest[1].get("covered")
        cov_note = f", covered {cov} file(s)" if isinstance(cov, int) else ""
        print(
            f"  last review: {days:.1f} day(s) ago — {newest[1].get('label', '?')!r} "
            f"@ {newest[1].get('ts', '?')}{cov_note} "
            f"(caution ≥{CAUTION_DAYS_SINCE_REVIEW}d, exhausted ≥{EXHAUSTED_DAYS_SINCE_REVIEW}d)"
        )
    elif not reviews_exist:
        print(
            f"  last review: unknown — reviews file missing "
            f"({os.path.expanduser(reviews_path)}); days-since-review not applied to status"
        )
    else:
        print(
            f"  last review: unknown — no parseable rows in "
            f"{os.path.expanduser(reviews_path)}; days-since-review not applied to status"
        )

    if backlog is not None:
        esc = " → escalates status to CAUTION" if backlog_escalated else ""
        print(
            f"  near-miss backlog: {backlog} v2 run(s) with near_miss_count>0 "
            f"since last review ({bl_total} history row(s) read; "
            f"escalates at ≥{CAUTION_NEARMISS_BACKLOG}){esc}"
        )
    elif bl_err == "no history":
        print(f"  near-miss backlog: unknown — no history at {os.path.expanduser(history_path)}")
    else:
        print(f"  near-miss backlog: unknown — history unreadable ({bl_err})")
    return 0


# ---------------------------------------------------------------------------
# RV monitor (§4 item 9 / phase2 §4) — post-hoc safety-property pass. Flag-only:
# it can NEVER emit a pass (w2-09 F4). Fail-open on infra error BY DESIGN, but
# every outage is itself surfaced as a line (F13-v) — never silently swallowed.
# ---------------------------------------------------------------------------

# Evidence that the battery actually RAN — NOT `battery=<counts>`, which is part
# of the received acceptance STAMP itself (the two-phase seal carries the counts)
# and would falsely satisfy the property it exists to check.
BATTERY_SIGNAL_RE = re.compile(r"seam=battery|SPAN-BATTERY|battery-run|\.battery\b")


def rv_monitor(events):
    """Return (flags, properties_checked). Each flag is a dict with a `property`,
    a human `detail`, and evidence. NEVER returns a pass verdict — an empty flag
    list means 'no violation of these three properties was detected', not 'safe'.

    Properties (post-hoc, over the event stream):
    - acceptance-flip-before-battery: an `ACCEPTANCE: received` flip appears with
      no battery signal at or before it (the received seal must follow the
      battery, 05 §5.2/§5.4).
    - completion-signal-without-accepted-seal: a completion signal
      (SPAN RECEIVE COMPLETE / HANDOFF SEALED) with no `ACCEPTANCE: received`
      in the stream.
    - marker-present-per-disposition: a completion/acceptance disposition exists
      but NO SPAN-META marker was emitted (the run reached a terminal state with
      no identity/telemetry marker)."""
    first = {}  # signal name → first event index
    for i, ev in enumerate(events):
        txt = _window_text([ev])
        if "SPAN-CAP-PROBE" in txt:
            pass  # not an RV signal; kept out of the way
        if ACCEPTANCE_WRITE_RE.search(txt):
            m = ACCEPTANCE_WRITE_RE.search(txt)
            key = "acc_received" if m.group(1) == "received" else "acc_receiving"
            first.setdefault(key, i)
        if BATTERY_SIGNAL_RE.search(txt):
            first.setdefault("battery", i)
        if RECEIVE_COMPLETE_RE.search(txt) or SEAL_RE.search(txt):
            first.setdefault("completion", i)
        kind, _ = span_lib.parse(txt)
        if kind == "SPAN-META":
            first.setdefault("meta", i)

    flags = []
    # P1 — acceptance-flip-before-battery
    if "acc_received" in first:
        b = first.get("battery")
        if b is None or b > first["acc_received"]:
            flags.append({
                "property": "acceptance-flip-before-battery",
                "detail": "an ACCEPTANCE: received flip has no battery signal at or "
                          "before it — the received seal must follow the battery run",
                "acceptance_event": first["acc_received"],
                "battery_event": b,
            })
    # P2 — completion-signal-without-accepted-seal
    if "completion" in first and "acc_received" not in first:
        flags.append({
            "property": "completion-signal-without-accepted-seal",
            "detail": "a completion signal (SPAN RECEIVE COMPLETE / HANDOFF SEALED) "
                      "appears with no ACCEPTANCE: received in the stream",
            "completion_event": first["completion"],
        })
    # P3 — marker-present-per-disposition
    if ("completion" in first or "acc_received" in first) and "meta" not in first:
        flags.append({
            "property": "marker-present-per-disposition",
            "detail": "a terminal disposition (completion/acceptance) exists but no "
                      "SPAN-META marker was emitted — the run has no telemetry marker",
            "disposition_event": first.get("completion", first.get("acc_received")),
        })
    return flags, 3


def run_rv_monitor(path):
    """IO wrapper for rv_monitor over one transcript. Fail-open (returns 0) on
    infra error, but the outage is ALWAYS surfaced as a line. Prints flag lines
    (never a pass). Returns an exit code that is 0 even when flags fire — the
    monitor reports, it does not gate (the enforcement hooks are WS-E)."""
    try:
        events, _ = load_events(path)
    except OSError as e:
        # fail-open BY DESIGN, but surface the outage (F13-v)
        print(f"RV-MONITOR-OUTAGE: could not read {path}: {e}", file=sys.stderr)
        return 0
    try:
        flags, nprops = rv_monitor(events)
    except Exception as e:  # pragma: no cover - defensive; still surfaced
        print(f"RV-MONITOR-OUTAGE: monitor raised over {path}: {e!r}", file=sys.stderr)
        return 0
    for fl in flags:
        print(f"RV-FLAG [{fl['property']}]: {fl['detail']}")
    print(
        f"RV monitor: {os.path.basename(path)} — {nprops} propert(ies) checked, "
        f"{len(flags)} flag(s) (flag-only monitor; absence of flags is NOT a pass)"
    )
    return 0


# ---------------------------------------------------------------------------
# GEN-2 probe verdict (spec 03 V1) — install-time memory-projection capability.
# ---------------------------------------------------------------------------

_CONTAMINATION_SUBSTRINGS = (
    "This session is being continued",
    "<summary>",
    "context-restore",
    "conversation is summarized",
    "compacted",
)


def _touches_memory_md(inp):
    """True if a tool-call input references MEMORY.md (a Read/Grep/cat of it)."""
    for v in inp.values() if isinstance(inp, dict) else []:
        if isinstance(v, str) and "MEMORY.md" in v:
            return True
    return False


def _is_contaminating(ev):
    if ev.get("type") == "summary" or ev.get("isCompactSummary"):
        return True
    txt = text_of(ev)
    return any(s in txt for s in _CONTAMINATION_SUBSTRINGS)


def probe_verdict(events, project=None, probe_run=None):
    """Render native / absent / indeterminate for the memory-projection probe
    (spec 03 V1). The verdict is TRANSCRIPT-ARBITRATED (finding 13): does the
    SPAN-CAP-PROBE sentinel appear in context BEFORE any MEMORY.md Read?

    - native: the sentinel appears in a context message before any MEMORY.md
      Read (the harness projected MEMORY.md into context on its own).
    - absent: the sentinel never appears before a MEMORY.md Read (it only shows
      up via/after an explicit Read, or never) — no evidence of native projection.
    - indeterminate: a contaminating event (summary/compaction/restore/paste)
      precedes the sentinel — introspection is unreliable, treat as pending.

    Returns (verdict, evidence_dict)."""
    mem_read_idx = sentinel_ctx_idx = contam_idx = None
    for i, ev in enumerate(events):
        for name, inp, _ in tool_uses(ev):
            if _touches_memory_md(inp) and mem_read_idx is None:
                mem_read_idx = i
        if contam_idx is None and _is_contaminating(ev):
            contam_idx = i
        # sentinel "in context" = present in a message's own text (projected /
        # pasted content), NOT merely inside a tool_result of the MEMORY.md read
        if sentinel_ctx_idx is None and "SPAN-CAP-PROBE" in text_of(ev):
            sentinel_ctx_idx = i

    if contam_idx is not None and (sentinel_ctx_idx is None or contam_idx <= sentinel_ctx_idx):
        verdict = "indeterminate"
    elif sentinel_ctx_idx is not None and (mem_read_idx is None or sentinel_ctx_idx < mem_read_idx):
        verdict = "native"
    else:
        verdict = "absent"
    evidence = {
        "sentinel_ctx_event": sentinel_ctx_idx,
        "memory_read_event": mem_read_idx,
        "contamination_event": contam_idx,
        "project": project,
        "probe_run": probe_run,
    }
    return verdict, evidence


def run_probe_verdict(path, project=None, probe_run=None):
    """--probe-verdict: arbitrate one receive session's transcript and WRITE the
    keyed harness-caps.json record (spec 03 V1 step 3). A contaminating event
    yields `indeterminate`, which behaves as pending — never a verdict. Prints
    the verdict + writes state 0600."""
    try:
        events, _ = load_events(path)
    except OSError as e:
        print(f"⚠ probe-verdict: could not read {path}: {e}", file=sys.stderr)
        return 1
    verdict, evidence = probe_verdict(events, project=project, probe_run=probe_run)
    rec = {
        "verdict": verdict,
        "date": datetime.now(timezone.utc).isoformat(),
        "harness_version": os.environ.get("CLAUDE_CODE_VERSION", "unknown"),
        "project": project or evidence.get("project"),
        "probe_run": probe_run,
        "memory_projection": "native" if verdict == "native" else "pending",
        "evidence": evidence,
    }
    path_out = os.path.join(span_lib.state_dir(), "harness-caps.json")
    span_lib.secure_write(path_out, json.dumps(rec, indent=2) + "\n")
    print(f"probe verdict: {verdict} → {path_out}")
    print(f"  evidence: {json.dumps(evidence)}")
    return 0


def tier_summary_line(runs):
    """One scan-level line of the SPAN-META tier= distribution (05 §5.6 — the
    instrumentation 01-trim-spec's validation reads), or None when no run carries
    a tier. Surfaces the light/full split the trim spec's randomization needs."""
    dist = Counter(r.get("tier") for r in runs if r.get("tier"))
    if not dist:
        return None
    parts = ", ".join(f"{t}×{c}" for t, c in dist.most_common())
    n = sum(dist.values())
    return f"tier census: {parts} ({n} of {len(runs)} run(s) carry a SPAN-META tier=)"


def scan_liveness_gate(override_words):
    """GH #36 self-serve LIVENESS gate for --scan. Returns (ok, message). Refuses
    (ok=False) if any non-stale span RUN lease exists, unless `override_words`
    (the human's --i-confirm-no-live-spans quote) is supplied — in which case it
    logs the override to the scan-audit trail and allows.

    Concurrent-SCAN exclusion is NOT this gate's job — main() holds
    span_lib.scan_lease() (a real O_EXCL) around the whole scan, so two scans
    contend there. This gate is purely about live span RUNs poisoning rows.

    Stated plainly (05 §5.3): the logged quote is an AUDIT TRAIL, not proof of
    human origin (an agent can type it). The real human gate lives in the skill
    text; this instrument only removes the common-case friction."""
    live = [r for r in span_lib.list_live() if r != "scan"]
    if override_words:
        # audit the override regardless of whether a live lease was present
        try:
            audit = os.path.join(span_lib.state_dir(), "scan-audit.jsonl")
            rec = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "override_words": override_words,
                "live_leases": live,
            }
            span_lib.secure_dir(os.path.dirname(audit))
            with open(audit, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            os.chmod(audit, 0o600)
        except OSError:
            pass
        return True, (
            f"proceeding under --i-confirm-no-live-spans override "
            f"(logged; live leases at scan time: {live or 'none'}; NOT proof of human origin)"
        )
    if live:
        return False, (
            f"refusing to scan: live span lease(s) present {live} — a mid-flight "
            f"transcript would ingest as a wrong row (GH #36). Wait for them to "
            f"complete, or pass --i-confirm-no-live-spans \"<words>\" to override."
        )
    return True, "no live span leases — scan clear"


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="span-cost",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("transcripts", nargs="*", help="transcript .jsonl file(s)")
    ap.add_argument("--scan", metavar="DIR",
                    help="recursively scan DIR for transcripts with span runs")
    ap.add_argument("--i-confirm-no-live-spans", metavar="WORDS", default=None,
                    help="override the GH #36 liveness gate for --scan; the quoted words "
                         "are logged to the scan-audit trail (an audit trail, NOT proof of "
                         "human origin — an agent can type it)")
    ap.add_argument("--rv-monitor", metavar="TRANSCRIPT",
                    help="run the post-hoc RV safety-property monitor over TRANSCRIPT and "
                         "exit; flag-only (never emits a pass), fail-open (outages surfaced)")
    ap.add_argument("--probe-verdict", metavar="SESSION",
                    help="arbitrate the GEN-2 memory-projection probe over a receive SESSION "
                         "transcript (native|absent|indeterminate), write harness-caps.json, "
                         "and exit")
    ap.add_argument("--probe-project", metavar="SLUG", default=None,
                    help="project slug recorded in the harness-caps.json probe record")
    ap.add_argument("--probe-run", metavar="RUN_ID", default=None,
                    help="probe run-id recorded in the harness-caps.json probe record")
    ap.add_argument("--idle-threshold", type=float, default=120.0, metavar="S",
                    help="gap (seconds) before a human prompt counted as user-idle (default 120)")
    ap.add_argument("--suspect-gap", type=float, default=1800.0, metavar="S",
                    help="gap (seconds) NOT ending at a human prompt treated as a session left "
                         "open and excluded from unattended time (default 1800)")
    ap.add_argument("--json", action="store_true", help="emit runs as JSON instead of text")
    ap.add_argument("--append-history", metavar="FILE",
                    help="append one JSON line per NEW run to FILE; a run already in FILE "
                         "(keyed by session+skill+start) is REFRESHED in place when material "
                         "fields differ (counts, times, tokens, truncation, identity — "
                         "backup taken first, complete rows never downgraded to truncated "
                         "captures) and skipped when materially identical")
    ap.add_argument("--rebuild-history", metavar="FILE",
                    help="REPLACE FILE with this scan's runs (requires --scan): backs up "
                         "FILE first, then writes scan results plus every old row whose "
                         "transcript this scan did NOT re-parse (deleted from disk or "
                         "outside the scan root — carried forward, tagged "
                         "carried_forward=true; a partial scan never silently drops live "
                         "rows). Use after a parser fix changes what rows look like — "
                         "--append-history would duplicate re-derived runs under their "
                         "corrected keys instead of correcting them")
    ap.add_argument("--check-triggers", action="store_true",
                    help="print review-debt status (NOMINAL|CAUTION|EXHAUSTED) and exit 0; "
                         "informational only, never blocks")
    ap.add_argument("--record-review", metavar="LABEL",
                    help="append a review row (ts, epoch, label, files, covered) to the "
                         "reviews file and exit; REQUIRES --files or --files-glob naming the "
                         "reviewed feedback files (spec 05 §5.5) — each must have left the "
                         "queue (moved to reviewed/), a record naming a still-queued file is "
                         "rejected")
    ap.add_argument("--files", metavar="FILE", nargs="+", default=None,
                    help="explicit reviewed-file list for --record-review")
    ap.add_argument("--files-glob", metavar="GLOB", default=None,
                    help="glob resolved at record time for --record-review (e.g. "
                         "'dev-feedback/reviewed/*.md')")
    ap.add_argument("--clear-suspension", metavar="EVIDENCE_RUN", default=None,
                    help="with --record-review, also clear an active trim suspension whose "
                         "evidence_run matches (spec 01 §3.4 — the maintainer names the record)")
    ap.add_argument("--feedback-dir", metavar="DIR", default=None,
                    help=f"dev-feedback dir for --check-triggers and --record-review; only "
                         f"*.md files directly in it are counted. Must be an absolute path. "
                         f"Precedence: this flag > ${FEEDBACK_DIR_ENV} > {DEFAULT_FEEDBACK_DIR} "
                         f"(GH #41: split dev/release installs must set the env var)")
    ap.add_argument("--reviews", metavar="FILE", default=DEFAULT_REVIEWS,
                    help=f"reviews JSONL for --check-triggers / --record-review "
                         f"(default {DEFAULT_REVIEWS})")
    ap.add_argument("--history", metavar="FILE", default=DEFAULT_HISTORY,
                    help=f"history JSONL --check-triggers reads for the near-miss backlog "
                         f"(default {DEFAULT_HISTORY})")
    args = ap.parse_args(argv)

    for name in ("idle_threshold", "suspect_gap"):
        v = getattr(args, name)
        if not math.isfinite(v) or v < 0:
            ap.error(f"--{name.replace('_', '-')} must be a finite non-negative number")

    if args.rv_monitor is not None:
        return run_rv_monitor(args.rv_monitor)
    if args.probe_verdict is not None:
        return run_probe_verdict(
            args.probe_verdict, project=args.probe_project, probe_run=args.probe_run
        )
    if args.record_review is not None:
        fd, fd_err = resolve_feedback_dir(args.feedback_dir)
        if fd_err:
            print(f"refusing to record review: {fd_err}", file=sys.stderr)
            return 1
        files = list(args.files) if args.files else []
        if args.files_glob:
            files.extend(globmod.glob(os.path.expanduser(args.files_glob)))
        return record_review(
            args.record_review, args.reviews, files, fd,
            clear_suspension=args.clear_suspension,
        )
    if args.check_triggers:
        fd, fd_err = resolve_feedback_dir(args.feedback_dir)
        if fd_err:
            # Loud, not silent — but still exit 0: --check-triggers is
            # informational and never blocks (its documented contract). The
            # first line is what the skill-text banner surfaces.
            print(f"SPAN-REVIEW-DEBT: CONFIG-ERROR — {fd_err}")
            return 0
        return check_triggers(fd, args.reviews, args.history)
    if args.rebuild_history and args.append_history:
        ap.error("--rebuild-history and --append-history are mutually exclusive")
    if args.rebuild_history and not args.scan:
        ap.error("--rebuild-history requires --scan (it replaces the file; a partial "
                 "transcript list would silently shrink history)")

    # GH #36 concurrency-safe scan: refuse while a live span lease exists (self-serve
    # liveness — no human word required in the common case), hold the sanctioned
    # O_EXCL scan lease for the duration (span_lib.scan_lease — a real exclusive
    # acquisition, not a stat-then-write; fixed state-anchored path so scans from
    # any cwd contend), and only ingest terminal (non-provisional) runs.
    if not args.scan:
        return _run_scan(args, ap)
    ok_scan, msg = scan_liveness_gate(args.i_confirm_no_live_spans)
    print(msg, file=sys.stderr)
    if not ok_scan:
        return 2
    try:
        with span_lib.scan_lease():
            return _run_scan(args, ap)
    except span_lib.LockError:
        print(
            "refusing to scan: another scan holds the exclusive scan lease — "
            "concurrent scans over one history file are unsupported. Wait for it "
            "to finish and retry.",
            file=sys.stderr,
        )
        return 2


def _run_scan(args, ap):
    paths = list(args.transcripts)
    if args.scan:
        paths.extend(scan_dir(args.scan))
    if not paths:
        ap.error("give transcript path(s) or --scan DIR")

    runs, parsed, empty = [], 0, 0
    visited = set()  # abspaths this scan actually re-parsed (rebuild carry rule)
    for path in paths:
        if not os.path.isfile(path):
            print(f"⚠ not a file, skipped: {path}", file=sys.stderr)
            continue
        try:
            events, malformed = load_events(path)
        except OSError as e:
            print(f"⚠ unreadable, skipped: {path} ({e})", file=sys.stderr)
            continue
        parsed += 1
        visited.add(os.path.abspath(path))
        path_runs, orphans = analyze_events(
            events, path, args.idle_threshold, args.suspect_gap
        )
        if malformed:
            for run in path_runs:
                run["warnings"].append(f"{malformed} malformed transcript line(s) skipped")
        if orphans:
            print(
                f"⚠ {path}: {orphans} span marker(s) reference run id(s) not in this "
                f"transcript, outside every window — not attributed (likely embedded "
                f"copies of other sessions' markers)",
                file=sys.stderr,
            )
        for run in path_runs:
            if run.get("receive_orphan"):
                print(
                    f"⚠ {path}: receive-orphan — {run.get('run_id') or run.get('session_id')} "
                    f"has an ACCEPTANCE write with no SPAN RECEIVE COMPLETE (05 §5.2C)",
                    file=sys.stderr,
                )
        runs.extend(path_runs)
        if not path_runs:
            empty += 1

    # Suspension write (01 §3.4): a scan that surfaces a light-path-miss (or a
    # shadow seam-A unique SEV≥2 finding) writes the trim-suspension record the
    # G0 gate reads. The PARSER is the writer — no README-line-someone-notices.
    _maybe_write_suspension(runs)

    # Completion-gated ingestion (GH #36 + finding #7): a provisional (un-sealed,
    # no terminal marker) run is NOT ingested into history — it is skipped and retried on the
    # next quiet scan when its transcript has sealed. Terminal runs ingest; the
    # dedup-keyed refresh in append_history/rebuild corrects any earlier row.
    terminal_runs = [r for r in runs if not r.get("provisional")]
    provisional = [r for r in runs if r.get("provisional")]

    if args.json:
        print(json.dumps(runs, indent=2))
    else:
        for run in runs:
            print(render(run))
            print()
        print(
            f"{len(runs)} span run(s) in {parsed - empty} of {parsed} readable "
            f"transcript(s); {empty} had no span runs."
        )
        if provisional:
            print(
                f"{len(provisional)} provisional (un-sealed) run(s) NOT "
                f"ingested — retried on the next quiet scan (GH #36 completion gate)."
            )
        summary = untimed_summary_line(runs)
        if summary:
            print(summary)
        tsum = tier_summary_line(runs)
        if tsum:
            print(tsum)

    if args.append_history and terminal_runs:
        append_history(args.append_history, terminal_runs)

    if args.rebuild_history:
        return rebuild_history(args.rebuild_history, terminal_runs, visited)

    return 0


# class values a scan treats as a trim-suspension trigger (spec 01 §3.4).
_LIGHT_MISS_CLASSES = {"light-path-miss"}


def _maybe_write_suspension(runs):
    """Write the trim-suspension record if any scanned run carries a
    light-path-miss catch, or a shadow seam-A unique SEV≥2 finding (01 §3.4)."""
    for run in runs:
        for c in run.get("catches", []):
            cls = (c.get("class") or "").strip().lower()
            seam = (c.get("seam") or "").strip().lower()
            sev = (str(c.get("class", "")) + " " + str(c.get("would", ""))).lower()
            shadow_sev = seam in ("a", "codex") and ("sev1" in sev or "sev2" in sev)
            if cls in _LIGHT_MISS_CLASSES or shadow_sev:
                path = write_trim_suspension(
                    reason=f"scan surfaced class={c.get('class')} seam={c.get('seam')}",
                    evidence_run=run.get("run_id") or run.get("session_id"),
                )
                print(
                    f"⚠ trim suspension written ({path}): {c.get('class')} on "
                    f"{run.get('run_id') or run.get('session_id')} — all runs FULL until "
                    f"a maintainer --record-review --clear-suspension names it (01 §3.4)",
                    file=sys.stderr,
                )
                return


def rebuild_history(hist_path, runs, visited):
    """--rebuild-history: replace the history file with this scan's runs. Old rows
    are carried forward unless their transcript was VISITED by this scan — for a
    visited transcript the fresh parse is authoritative (corrected run ids, joined
    catches, coalesced ghosts — including finding FEWER runs than before). Rows
    whose transcript is gone from disk (Claude Code prunes old transcripts) or
    sits outside the scanned root are carried, tagged carried_forward=true — a
    partial --scan must never silently drop live rows it did not re-derive
    (codex review finding 1). The old file is backed up first; the new file is
    written to a temp path and atomically renamed."""
    if not runs:
        print(
            "refusing to rebuild: this scan found ZERO span runs — a wrong --scan dir "
            "would gut the history file. Nothing written.",
            file=sys.stderr,
        )
        return 1

    hist = os.path.expanduser(hist_path)
    parent = os.path.dirname(hist)
    if parent:
        os.makedirs(parent, exist_ok=True)

    old_rows, old_total = [], 0
    if os.path.isfile(hist):
        with open(hist, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(row, dict):
                    old_total += 1
                    old_rows.append(row)

    scanned_keys = {run_key(r) for r in runs}
    carried, carried_keys = [], set()
    for row in old_rows:
        tp = row.get("transcript")
        if isinstance(tp, str) and os.path.abspath(tp) in visited:
            continue  # this scan re-parsed that transcript — the fresh result owns it
        key = run_key(row)
        if key in scanned_keys or key in carried_keys:
            continue
        carried_keys.add(key)
        row = dict(row)
        row["carried_forward"] = True
        carried.append(row)

    backup = None
    if os.path.isfile(hist):
        backup = _backup_history(hist)

    out = [json.dumps(run) for run in runs]
    out.extend(json.dumps(row) for row in carried)
    _atomic_replace_lines(hist, out)

    print(
        f"rebuilt {hist}: {len(runs)} run(s) from this scan + {len(carried)} carried-forward "
        f"row(s) (transcript gone) = {len(runs) + len(carried)} total; was {old_total} row(s)"
        + (f"; backup: {backup}" if backup else "; no prior file"),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
