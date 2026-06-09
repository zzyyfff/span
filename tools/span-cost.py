#!/usr/bin/env python3
"""span-cost — behavior-neutral transcript→cost parser (measurement layer, part 1).

Reads Claude Code session transcripts (~/.claude/projects/<slug>/<session>.jsonl),
detects /span-start and /span-receive runs, and reports what each run cost:
wall-clock, user-idle vs unattended time, tool-call counts, deduplicated token
usage, per-step phase timing (span-start), and the model that ran it.

READ-ONLY by design: this tool never modifies transcripts, span state, or skill
behavior. Its only writes are the optional --append-history file you name (and
that file's parent directory, created if missing).

Measurement semantics (stated, not implied):
- A run starts at the skill invocation (Skill tool call, or a typed
  /span-start | /span-receive command wrapper at the start of a user message)
  and ends at the next genuine human prompt, the next span run, or
  end-of-transcript — whichever comes first. For span-start only, if step marks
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
- --append-history skips runs already present in the history file (keyed by
  session id + skill + start time), so repeated scans don't duplicate trends.

Known limits (v1): sub-agent (sidechain) and codex token spend live outside the
main transcript and are not summed here; per-step timing exists only where
span-start's state-file marks appear; a span-receive window with no end marker
extends to the next human prompt, so an autonomous receive that flows straight
into other work over-counts (flagged via tool/token counts, not detectable
structurally); a run truncated by end-of-transcript is flagged, not guessed.
"""

import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

SCHEMA_VERSION = 1
SKILLS = ("span-start", "span-receive")

CMD_RE = re.compile(r"<command-name>/?(span-start|span-receive)</command-name>")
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
    """Yield (skill, start_idx, end_idx) windows; end_idx exclusive."""
    starts = [(i, s) for i, ev in enumerate(events) if (s := run_start_skill(ev))]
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
        yield skill, i, end


def analyze_run(events, skill, start, end, path, idle_threshold, suspect_gap, bad_ids):
    window = events[start:end]
    timed = [(t, ev) for ev in window if (t := parse_ts(ev)) is not None]
    untimed = len(window) - len(timed)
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

    warnings = []
    if n_suspect:
        warnings.append(
            f"{n_suspect} suspect gap(s) totaling {int(suspect // 60)}m excluded from "
            f"unattended time (gap >{int(suspect_gap // 60)}m not ending at a human prompt "
            f"— likely a session left open, not agent work)"
        )
    if untimed:
        warnings.append(f"{untimed} event(s) in window had no usable timestamp")
    if file_order_inversions > len(timed) // 4:
        warnings.append(
            f"unusually many file-order/time-order inversions ({file_order_inversions}) — "
            f"timing is computed on sorted timestamps, but inspect this transcript"
        )
    if end == len(events):
        warnings.append("run window truncated at end-of-transcript")
    if skill == "span-start" and not marks:
        warnings.append("no step marks found — per-step timing unavailable")
    if skill == "span-start" and marks and 5 not in {m for m, _ in marks}:
        warnings.append("step 5 (seal) never marked in this window")
    if not timed:
        warnings.append("no timestamped events in window — durations are zero")

    return {
        "schema_version": SCHEMA_VERSION,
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
        "tool_calls_total": sum(tools.values()),
        "tool_calls": dict(tools.most_common()),
        "tokens": tokens,
        "steps": steps,
        "warnings": warnings,
    }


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
    for w in run["warnings"]:
        lines.append(f"  ⚠ {w}")
    return "\n".join(lines)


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
                    help="append one JSON line per NEW run to FILE (runs already in FILE are "
                         "skipped, keyed by session+skill+start)")
    args = ap.parse_args(argv)

    for name in ("idle_threshold", "suspect_gap"):
        v = getattr(args, name)
        if not math.isfinite(v) or v < 0:
            ap.error(f"--{name.replace('_', '-')} must be a finite non-negative number")

    paths = list(args.transcripts)
    if args.scan:
        paths.extend(scan_dir(args.scan))
    if not paths:
        ap.error("give transcript path(s) or --scan DIR")

    runs, parsed, empty = [], 0, 0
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
        bad_ids = errored_tool_ids(events)
        found = False
        for skill, i, j in find_runs(events, bad_ids):
            found = True
            run = analyze_run(
                events, skill, i, j, path, args.idle_threshold, args.suspect_gap, bad_ids
            )
            if malformed:
                run["warnings"].append(f"{malformed} malformed transcript line(s) skipped")
            runs.append(run)
        if not found:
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

    if args.append_history and runs:
        hist = os.path.expanduser(args.append_history)
        parent = os.path.dirname(hist)
        if parent:
            os.makedirs(parent, exist_ok=True)
        seen = existing_history_keys(hist)
        new = [r for r in runs if run_key(r) not in seen]
        with open(hist, "a", encoding="utf-8") as f:
            for run in new:
                f.write(json.dumps(run) + "\n")
        print(
            f"appended {len(new)} new run(s) to {hist} "
            f"({len(runs) - len(new)} already present, skipped)",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
