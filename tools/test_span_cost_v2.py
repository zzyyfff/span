#!/usr/bin/env python3
"""Tests for span-cost schema v2 (markers, denominators, --check-triggers).

Stdlib-only, self-contained: builds synthetic transcripts and scratch
review/feedback fixtures in a temp dir. NEVER touches the real
~/.claude/span-measurements/ files or the real dev-feedback/ dir.

Run: python3 tools/test_span_cost_v2.py
"""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("span_cost", os.path.join(HERE, "span-cost.py"))
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

PASS = 0


def ok(cond, label, detail=""):
    global PASS
    if not cond:
        print(f"FAIL: {label}  {detail}")
        sys.exit(1)
    PASS += 1
    print(f"pass: {label}")


def ts(minute, second=0):
    return f"2026-07-02T10:{minute:02d}:{second:02d}.000Z"


def user_text(text, minute, second=0):
    return {"type": "user", "timestamp": ts(minute, second), "message": {"content": text}}


def bash_event(command, minute, second=0, tid="tu1"):
    return {
        "type": "assistant",
        "timestamp": ts(minute, second),
        "requestId": f"req-{minute}-{second}",
        "message": {
            "model": "test-model",
            "usage": {"output_tokens": 10, "input_tokens": 5},
            "content": [{"type": "tool_use", "name": "Bash", "id": tid, "input": {"command": command}}],
        },
    }


def tool_result_event(text, minute, second=0, tid="tu1"):
    return {
        "type": "user",
        "timestamp": ts(minute, second),
        "message": {"content": [{"type": "tool_result", "tool_use_id": tid, "content": text}]},
    }


def analyze(events):
    bad = sc.errored_tool_ids(events)
    runs = [
        sc.analyze_run(events, skill, i, j, "/synthetic/fake-session.jsonl", 120.0, 1800.0, bad)
        for skill, i, j in sc.find_runs(events, bad)
    ]
    return runs


def main():
    # ---- window 1: all three markers, out-of-order keys, malformed marker, echo dedup
    meta_cmd = "echo '[SPAN-META effort=high run=r-abc123 tier=opus version=0.5.0 links=r-sender9 novel=kept]'"
    catch_cmd = ("echo '[SPAN-CATCH seam=codex run=r-abc123 class=stale-doc "
                 "would=merged README claiming v=0.4.0 still current]'")
    nearmiss_cmd = ("echo '[SPAN-NEARMISS caught_by=self-review run=r-abc123 class=orphaned-handoff "
                    "would=left the ledger pointing at a deleted branch]'")
    malformed_cmd = "echo '[SPAN-CATCH oops no keys here]'"
    events = [
        user_text("<command-name>/span-start</command-name><command-args></command-args>", 0),
        bash_event(meta_cmd, 1, tid="tu-meta"),
        tool_result_event("[SPAN-META effort=high run=r-abc123 tier=opus version=0.5.0 links=r-sender9 novel=kept]", 1, 30, tid="tu-meta"),
        bash_event(catch_cmd, 2, tid="tu-catch"),
        tool_result_event("[SPAN-CATCH seam=codex run=r-abc123 class=stale-doc would=merged README claiming v=0.4.0 still current]", 2, 30, tid="tu-catch"),
        bash_event(nearmiss_cmd, 3, tid="tu-nm"),
        bash_event(malformed_cmd, 4, tid="tu-bad"),
        user_text("thanks, wrapping up", 6),
    ]
    runs = analyze(events)
    ok(len(runs) == 1, "window 1: one run detected")
    r = runs[0]
    ok(r["schema_version"] == 2, "schema_version == 2")
    ok(r["parser_version"] == "2.0", "parser_version == '2.0'")
    ok(r["run_id"] == "r-abc123", "META run_id", repr(r["run_id"]))
    ok(r["span_version"] == "0.5.0", "META span_version (out-of-order keys)", repr(r["span_version"]))
    ok(r["effort"] == "high", "META effort", repr(r["effort"]))
    ok(r["tier"] == "opus", "META tier", repr(r["tier"]))
    ok(r["link_run_id"] == "r-sender9", "META link_run_id", repr(r["link_run_id"]))
    ok("novel=kept" in (r["span_meta_raw"] or ""), "unknown key kept in raw string", repr(r["span_meta_raw"]))
    ok(r["catch_count"] == 1 and len(r["catches"]) == 1, "catch echoed in tool_result deduped to 1",
       json.dumps(r["catches"]))
    c = r["catches"][0]
    ok(c["seam"] == "codex" and c["class"] == "stale-doc", "catch seam/class exact", json.dumps(c))
    ok(c["would"] == "merged README claiming v=0.4.0 still current",
       "catch would = free text incl. '=' lookalike", repr(c["would"]))
    ok(c["ts"] == "2026-07-02T10:02:00+00:00", "catch ts = event harness timestamp", repr(c["ts"]))
    ok(r["near_miss_count"] == 1, "near_miss_count == 1")
    n = r["near_misses"][0]
    ok(n["class"] == "orphaned-handoff" and n["caught_by"] == "self-review",
       "near-miss class/caught_by exact", json.dumps(n))
    ok(n["would"] == "left the ledger pointing at a deleted branch", "near-miss would exact", repr(n["would"]))
    ok(any("malformed span marker" in w for w in r["warnings"]),
       "malformed marker counted in warnings, no crash", json.dumps(r["warnings"]))

    # ---- window 2: no markers at all → zero denominator row, nulls
    events2 = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event("cat ~/.claude/span-state.json", 1),
        user_text("ok proceed", 3),
    ]
    r2 = analyze(events2)[0]
    ok(r2["catch_count"] == 0 and r2["near_miss_count"] == 0, "no markers: counts == 0")
    ok(r2["catches"] == [] and r2["near_misses"] == [], "no markers: empty lists")
    ok(all(r2[k] is None for k in ("run_id", "span_version", "effort", "tier", "link_run_id", "span_meta_raw")),
       "no markers: nullable fields all None")
    ok(not any("malformed" in w for w in r2["warnings"]), "no markers: no malformed warning")

    # ---- v1 rows stay loadable; dedup key unchanged
    v1_row = {"schema_version": 1, "session_id": "s1", "skill": "span-start",
              "started_at": "2026-06-08T21:57:09+00:00"}
    with tempfile.TemporaryDirectory() as td:
        hist = os.path.join(td, "hist.jsonl")
        with open(hist, "w") as f:
            f.write(json.dumps(v1_row) + "\n")
            f.write(json.dumps(r) + "\n")
        keys = sc.existing_history_keys(hist)
        ok(("s1", "span-start", "2026-06-08T21:57:09+00:00") in keys, "v1 row loadable, dedup key unchanged")
        ok(sc.run_key(r) in keys, "v2 row same dedup key shape")

        # ---- --check-triggers threshold logic on scratch fixtures only
        def triggers(fd, reviews, hist_path="/nonexistent/h.jsonl"):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = sc.check_triggers(fd, reviews, hist_path)
            return rc, buf.getvalue()

        rc, out = triggers(os.path.join(td, "no-such-dir"), os.path.join(td, "r.jsonl"))
        ok(rc == 0 and "NOMINAL (no feedback dir — not a maintainer machine)" in out,
           "missing feedback dir → NOMINAL not-a-maintainer", out)

        fd = os.path.join(td, "feedback")
        os.makedirs(os.path.join(fd, "reviewed"))  # subdir must NOT be counted
        for i in range(25):
            open(os.path.join(fd, f"f{i}.md"), "w").close()
        for i in range(30):
            open(os.path.join(fd, "reviewed", f"old{i}.md"), "w").close()
        rc, out = triggers(fd, os.path.join(td, "r.jsonl"))
        ok("SPAN-REVIEW-DEBT: CAUTION" in out and "25 .md file(s)" in out,
           "25 files (subdir excluded) + no reviews file → CAUTION", out)
        ok("reviews file missing" in out, "missing reviews file is said out loud", out)

        for i in range(25, 45):
            open(os.path.join(fd, f"f{i}.md"), "w").close()
        rc, out = triggers(fd, os.path.join(td, "r.jsonl"))
        ok("SPAN-REVIEW-DEBT: EXHAUSTED" in out, "45 files → EXHAUSTED", out)

        # fresh review recorded, few files → NOMINAL; stale review → CAUTION → EXHAUSTED
        fd2 = os.path.join(td, "feedback2")
        os.makedirs(fd2)
        open(os.path.join(fd2, "one.md"), "w").close()
        reviews = os.path.join(td, "reviews.jsonl")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sc.record_review("cycle-3", reviews)
        row = json.loads(open(reviews).read())
        ok(row["label"] == "cycle-3" and isinstance(row["epoch"], int) and "ts" in row,
           "--record-review appends {ts, epoch, label}")
        rc, out = triggers(fd2, reviews)
        ok("SPAN-REVIEW-DEBT: NOMINAL" in out and "0.0 day(s) ago" in out,
           "1 file + fresh review → NOMINAL", out)
        old = datetime.now(timezone.utc) - timedelta(days=15)
        with open(reviews, "w") as f:
            f.write(json.dumps({"ts": old.isoformat(), "epoch": int(old.timestamp()), "label": "old"}) + "\n")
        rc, out = triggers(fd2, reviews)
        ok("SPAN-REVIEW-DEBT: CAUTION" in out, "15 days since review → CAUTION", out)
        old = datetime.now(timezone.utc) - timedelta(days=31)
        with open(reviews, "w") as f:
            f.write(json.dumps({"ts": old.isoformat(), "epoch": int(old.timestamp()), "label": "older"}) + "\n")
        rc, out = triggers(fd2, reviews, hist)
        ok("SPAN-REVIEW-DEBT: EXHAUSTED" in out, "31 days since review → EXHAUSTED", out)
        # hist holds 1 v1 row (no field → skipped) + 1 v2 row with
        # near_miss_count=1 started AFTER the review → backlog is exactly 1
        ok("near-miss backlog: 1 v2 run(s)" in out and "2 history row(s) read" in out,
           "near-miss backlog reads mixed v1/v2 history", out)

    print(f"\nALL {PASS} ASSERTIONS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
