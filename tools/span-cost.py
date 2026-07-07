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
import json
import math
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone

SCHEMA_VERSION = 2
PARSER_VERSION = "2.2"
SKILLS = ("span-start", "span-receive")

# --check-triggers thresholds — TUNABLE; revisit as review-cadence data accumulates.
CAUTION_UNREVIEWED_FILES = 20
CAUTION_DAYS_SINCE_REVIEW = 14
EXHAUSTED_UNREVIEWED_FILES = 40
EXHAUSTED_DAYS_SINCE_REVIEW = 30

DEFAULT_FEEDBACK_DIR = "~/Developer/tooling/span/dev-feedback"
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
# v2 markers (grammar in module docstring); body runs to the closing bracket
MARKER_RE = re.compile(r"\[(SPAN-META|SPAN-CATCH|SPAN-NEARMISS)\s+([^\]]+)\]")
MARKER_KEY_RE = re.compile(r"\b(\w+)=")
# step marks: quoted argv number before a heredoc, STEP=N, or a "# mark step N" comment
MARK_RES = (
    re.compile(r'"(\d)"\s*<<'),
    re.compile(r"STEP=(\d)"),
    re.compile(r"mark step (\d)"),
)
INIT_RE = re.compile(r'"steps_complete":\s*\[\]')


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


def parse_marker_body(body):
    """Parse a marker body into key→value. Keys come in any order; 'would'
    consumes the rest of the body (free text up to the closing bracket, so any
    key= lookalikes inside it are NOT parsed). Duplicate keys: first wins.
    Unknown keys parse like any other — callers decide what to use; the raw
    string preserves everything regardless."""
    fields = {}
    matches = list(MARKER_KEY_RE.finditer(body))
    for idx, m in enumerate(matches):
        key = m.group(1)
        if key == "would":
            fields.setdefault(key, body[m.end():].strip())
            break
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        fields.setdefault(key, body[m.end():end].strip())
    return fields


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
    if end == len(events):
        warnings.append(TRUNCATION_WARNING)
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
        lines.append(
            f"  v2: run={run.get('run_id') or '—'} · span={run.get('span_version') or '—'} · "
            f"effort={run.get('effort') or '—'} · tier={run.get('tier') or '—'} · "
            f"catches={run.get('catch_count', 0)} · near-misses={run.get('near_miss_count', 0)}"
        )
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


def record_review(label, reviews_path):
    """--record-review: append one {ts, epoch, label} row (system clock at write)."""
    p = os.path.expanduser(reviews_path)
    parent = os.path.dirname(p)
    if parent:
        os.makedirs(parent, exist_ok=True)
    now = datetime.now(timezone.utc)
    row = {"ts": now.isoformat(), "epoch": int(now.timestamp()), "label": label}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(f"recorded review {label!r} at {row['ts']} → {p}")
    return 0


def check_triggers(feedback_dir, reviews_path, history_path):
    """--check-triggers: informational review-debt status; ALWAYS exits 0.
    Thresholds are the tunable module constants above."""
    fd = os.path.expanduser(feedback_dir)
    if not os.path.isdir(fd):
        print("SPAN-REVIEW-DEBT: NOMINAL (no feedback dir — not a maintainer machine)")
        return 0

    n_files = sum(
        1
        for n in os.listdir(fd)
        if n.endswith(".md") and os.path.isfile(os.path.join(fd, n))
    )
    newest, reviews_exist = newest_review(reviews_path)
    days = None
    if newest is not None:
        days = max((datetime.now(timezone.utc).timestamp() - newest[0]) / 86400.0, 0.0)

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

    print(f"SPAN-REVIEW-DEBT: {status}")
    print(
        f"  unreviewed feedback: {n_files} .md file(s) directly in {fd} "
        f"(caution ≥{CAUTION_UNREVIEWED_FILES}, exhausted ≥{EXHAUSTED_UNREVIEWED_FILES})"
    )
    if days is not None:
        print(
            f"  last review: {days:.1f} day(s) ago — {newest[1].get('label', '?')!r} "
            f"@ {newest[1].get('ts', '?')} "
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

    hp = os.path.expanduser(history_path)
    if os.path.isfile(hp):
        since = newest[0] if newest else None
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
                    # v1 rows lack the field entirely; clean v2 rows are 0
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
            print(
                f"  near-miss backlog: {backlog} v2 run(s) with near_miss_count>0 "
                f"since last review ({total} history row(s) read)"
            )
        except OSError as e:
            print(f"  near-miss backlog: unknown — history unreadable ({e})")
    else:
        print(f"  near-miss backlog: unknown — no history at {hp}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="span-cost",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("transcripts", nargs="*", help="transcript .jsonl file(s)")
    ap.add_argument("--scan", metavar="DIR",
                    help="recursively scan DIR for transcripts with span runs")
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
                    help="append a {ts, epoch, label} row to the reviews file and exit")
    ap.add_argument("--feedback-dir", metavar="DIR", default=DEFAULT_FEEDBACK_DIR,
                    help=f"dev-feedback dir for --check-triggers; only *.md files directly "
                         f"in it are counted (default {DEFAULT_FEEDBACK_DIR})")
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

    if args.record_review is not None:
        return record_review(args.record_review, args.reviews)
    if args.check_triggers:
        return check_triggers(args.feedback_dir, args.reviews, args.history)
    if args.rebuild_history and args.append_history:
        ap.error("--rebuild-history and --append-history are mutually exclusive")
    if args.rebuild_history and not args.scan:
        ap.error("--rebuild-history requires --scan (it replaces the file; a partial "
                 "transcript list would silently shrink history)")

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
        runs.extend(path_runs)
        if not path_runs:
            empty += 1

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
        summary = untimed_summary_line(runs)
        if summary:
            print(summary)

    if args.append_history and runs:
        append_history(args.append_history, runs)

    if args.rebuild_history:
        return rebuild_history(args.rebuild_history, runs, visited)

    return 0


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
