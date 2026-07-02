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
    runs, _ = sc.analyze_events(events, "/synthetic/fake-session.jsonl", 120.0, 1800.0)
    return runs


def analyze_with_orphans(events):
    return sc.analyze_events(events, "/synthetic/fake-session.jsonl", 120.0, 1800.0)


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
    ok(r["parser_version"] == "2.1", "parser_version == '2.1'")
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

    # ---- v2.1 defect #1: same-call mint+echo — command string is unexpanded ($_RUN),
    # tool_result is expanded; the expanded output must win (2026-07-02 dogfood #3:
    # v2.0 recorded literal '$_RUN' from the command string despite correct output)
    mint_cmd = ('_RUN="$(date +%Y%m%dT%H%M%S)-$$-x" && echo "[SPAN-META run=$_RUN '
                'links=r-sender9 version=$(git describe --tags) effort=high tier=full]"')
    expanded = ("[SPAN-META run=20260702T999999-1-abcdef links=r-sender9 "
                "version=v0.5.1 effort=high tier=full]")
    events3 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event(mint_cmd, 1, tid="tu-m3"),
        tool_result_event(expanded, 1, 30, tid="tu-m3"),
        user_text("looks good", 5),
    ]
    r3 = analyze(events3)[0]
    ok(r3["run_id"] == "20260702T999999-1-abcdef",
       "same-call mint+echo: expanded tool_result wins over unexpanded command", repr(r3["run_id"]))
    ok(r3["span_version"] == "v0.5.1",
       "same-call mint+echo: version from expanded output, not $(git ...)", repr(r3["span_version"]))
    ok(r3["link_run_id"] == "r-sender9", "same-call mint+echo: links intact", repr(r3["link_run_id"]))
    ok(not any("template/unexpanded" in w for w in r3["warnings"]),
       "recovered META: no template-only warning", json.dumps(r3["warnings"]))

    # ---- v2.1 defect #1b: marker NEVER expanded (single-quoted echo, id not pasted) —
    # identity unrecoverable, said out loud; catch with unexpanded run= still window-attributes
    events4 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=$_RUN links=$_LINK version=$_V effort=high tier=full]'", 1, tid="tu-m4"),
        tool_result_event("[SPAN-META run=$_RUN links=$_LINK version=$_V effort=high tier=full]", 1, 30, tid="tu-m4"),
        bash_event("echo '[SPAN-CATCH run=$_RUN seam=A class=real-finding would=lost the plot]'", 2, tid="tu-c4"),
        tool_result_event("[SPAN-CATCH run=$_RUN seam=A class=real-finding would=lost the plot]", 2, 30, tid="tu-c4"),
        user_text("ok", 5),
    ]
    r4 = analyze(events4)[0]
    ok(r4["run_id"] is None, "never-expanded META: run_id stays None (no '$_RUN' pollution)",
       repr(r4["run_id"]))
    ok(any("template/unexpanded" in w for w in r4["warnings"]),
       "never-expanded META: template-only warning present", json.dumps(r4["warnings"]))
    ok(r4["catch_count"] == 1 and r4["catches"][0]["class"] == "real-finding",
       "catch with unexpanded run= still attributes by window", json.dumps(r4["catches"]))
    ok(r4["catches"][0]["in_window"] is True and r4["catches"][0]["marker_run_id"] == "$_RUN",
       "window-fallback catch carries marker_run_id + in_window", json.dumps(r4["catches"]))
    ok(any("unexpanded run=" in w for w in r4["warnings"]),
       "unexpanded run= fallback is warned", json.dumps(r4["warnings"]))

    # ---- v2.1: skill-text templates seen via grep/Read results never become data
    events5 = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event("grep -n 'SPAN-CATCH' skills/span-receive/SKILL.md", 1, tid="tu-g5"),
        tool_result_event(
            "echo '[SPAN-CATCH run=<pasted-run-id> seam=battery class=<kebab-word> would=<plain words>]'",
            1, 30, tid="tu-g5"),
        user_text("ok", 5),
    ]
    r5 = analyze(events5)[0]
    ok(r5["catch_count"] == 0, "skill-text catch template via grep: not counted as a catch")
    ok(any("template-form" in w for w in r5["warnings"]),
       "skill-text template in window: counted in template warning", json.dumps(r5["warnings"]))

    # ---- v2.1 defect #3: typed wrapper + its own Skill call = ONE run, earliest start
    # (v2.0: a ~12s zero-token ghost run + the real run — polluted history counts)
    def skill_event(skill, minute, second=0):
        return {
            "type": "assistant", "timestamp": ts(minute, second),
            "requestId": f"req-sk-{minute}-{second}",
            "message": {"model": "test-model", "usage": {"output_tokens": 3, "input_tokens": 2},
                        "content": [{"type": "tool_use", "name": "Skill",
                                     "id": f"sk-{minute}-{second}", "input": {"skill": skill}}]},
        }
    events6 = [
        user_text("<command-name>/span-start</command-name>", 0),      # wrapper (start A)
        skill_event("span-start", 0, 15),                                # its Skill call (start A')
        bash_event("echo working", 1, tid="tu-w6"),
        user_text("thanks", 5),                                          # closes run 1
        user_text("<command-name>/span-receive</command-name>", 10),     # a genuinely new run
        bash_event("echo receiving", 11, tid="tu-w6b"),
        user_text("done", 15),
    ]
    runs6 = analyze(events6)
    ok(len(runs6) == 2, "ghost coalescing: wrapper+Skill = one run; real second run kept",
       f"got {len(runs6)}: {[x['skill'] for x in runs6]}")
    ok(runs6[0]["skill"] == "span-start" and runs6[0]["started_at"] == "2026-07-02T10:00:00+00:00",
       "coalesced run starts at the wrapper (earliest)", runs6[0]["started_at"])
    ok(runs6[1]["skill"] == "span-receive", "second run detected independently")
    # different skills back-to-back (no human prompt between) must NOT coalesce
    events6b = [
        user_text("<command-name>/span-start</command-name>", 0),
        skill_event("span-receive", 0, 15),
        user_text("done", 5),
    ]
    ok(len(analyze(events6b)) == 2, "different-skill adjacent starts do not coalesce")
    # the ghost class OBSERVED 2026-07-02: /span-start typed, user immediately runs
    # /model (a human prompt!) and re-types /span-start 15s later — the first start
    # saw ZERO assistant events and is superseded, not a separate 12s zero-token run
    events6c = [
        user_text("<command-name>/span-start</command-name>", 0),        # abandoned
        user_text("<command-name>/model</command-name>", 0, 10),          # human prompt between
        user_text("<local-command-stdout>Set model to Opus</local-command-stdout>", 0, 12),
        user_text("<command-name>/span-start</command-name>", 0, 15),     # the real invocation
        bash_event("echo '[SPAN-META run=r-run6c version=v0.5.1 effort=high tier=full links=none]'",
                   1, tid="tu-m6c"),
        user_text("thanks", 5),
    ]
    runs6c = analyze(events6c)
    ok(len(runs6c) == 1, "abandoned start (zero assistant events) superseded by re-invocation",
       f"got {len(runs6c)}")
    ok(runs6c[0]["started_at"] == "2026-07-02T10:00:15+00:00",
       "superseded ghost: surviving run starts at the re-invocation", runs6c[0]["started_at"])
    ok(any("superseded" in w for w in runs6c[0]["warnings"]),
       "superseded ghost: said out loud on the surviving run", json.dumps(runs6c[0]["warnings"]))
    # an abandoned start with NO re-invocation stays visible (never silently dropped)
    events6d = [
        user_text("<command-name>/span-start</command-name>", 0),
        user_text("never mind", 3),
    ]
    ok(len(analyze(events6d)) == 1, "abandoned start without re-invocation is kept")

    # ---- v2.1 defect #2: post-window catch/near-miss joins its run by run-id;
    # foreign-id markers outside every window are orphans, attributed nowhere
    events7 = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event("echo '[SPAN-META run=r-recv7 links=r-sender9 version=v0.5.1 effort=high tier=full]'",
                   1, tid="tu-m7"),
        user_text("assess the run please", 5),                            # closes the window
        bash_event("echo '[SPAN-CATCH run=r-recv7 seam=measurement class=late-finding "
                   "would=found after the window closed]'", 8, tid="tu-c7"),
        tool_result_event("[SPAN-CATCH run=r-recv7 seam=measurement class=late-finding "
                          "would=found after the window closed]", 8, 30, tid="tu-c7"),
        bash_event("echo '[SPAN-NEARMISS run=r-recv7 class=late-nm caught_by=review "
                   "would=nearly shipped it]'", 9, tid="tu-n7"),
        # embedded copy of ANOTHER session's catch, read from a feedback file post-window:
        tool_result_event("[SPAN-CATCH run=r-other-session seam=A class=foreign "
                          "would=belongs to another transcript]", 10, 0, tid="tu-r7"),
    ]
    runs7, orphans7 = analyze_with_orphans(events7)
    ok(len(runs7) == 1, "defect-2 fixture: one run")
    r7 = runs7[0]
    ok(r7["catch_count"] == 1 and r7["catches"][0]["class"] == "late-finding",
       "post-window catch joined by run-id (v2.0 dropped it)", json.dumps(r7["catches"]))
    ok(r7["catches"][0]["in_window"] is False, "post-window catch flagged in_window=false")
    ok(r7["near_miss_count"] == 1 and r7["near_misses"][0]["in_window"] is False,
       "post-window near-miss joined by run-id too", json.dumps(r7["near_misses"]))
    ok(orphans7 == 1, "foreign-id marker outside windows = orphan, not attributed", str(orphans7))

    # ---- v2.1: same raw marker echoed AND later embedded in a heredoc write counts once
    events8 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=r-run8 version=v0.5.1 effort=high tier=full links=none]'",
                   1, tid="tu-m8"),
        bash_event("echo '[SPAN-CATCH run=r-run8 seam=A class=once would=counted exactly once]'",
                   2, tid="tu-c8"),
        tool_result_event("[SPAN-CATCH run=r-run8 seam=A class=once would=counted exactly once]",
                          2, 30, tid="tu-c8"),
        bash_event("cat >> feedback.md <<'EOF'\nmarkers:\n"
                   "[SPAN-CATCH run=r-run8 seam=A class=once would=counted exactly once]\nEOF",
                   3, tid="tu-h8"),
        user_text("ok", 6),
    ]
    r8 = analyze(events8)[0]
    ok(r8["catch_count"] == 1, "echo + result + heredoc embed of same raw = one catch",
       json.dumps(r8["catches"]))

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

    # ---- v2.1 --rebuild-history: scan rows win where the transcript exists;
    # rows for deleted transcripts carried forward (tagged); backup taken; empty
    # scan refused
    with tempfile.TemporaryDirectory() as td:
        alive = os.path.join(td, "alive-session.jsonl")
        open(alive, "w").close()  # this transcript still exists on disk
        hist2 = os.path.join(td, "hist2.jsonl")
        stale_row = {"schema_version": 2, "session_id": "alive-session", "skill": "span-start",
                     "started_at": "2026-07-01T00:00:00+00:00", "run_id": "$_RUN",
                     "transcript": alive}
        gone_row = {"schema_version": 1, "session_id": "gone-session", "skill": "span-receive",
                    "started_at": "2026-05-01T00:00:00+00:00",
                    "transcript": os.path.join(td, "deleted-session.jsonl")}
        with open(hist2, "w") as f:
            f.write(json.dumps(stale_row) + "\n")
            f.write(json.dumps(gone_row) + "\n")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rc = sc.rebuild_history(hist2, [r])  # r = window-1 run from above
        ok(rc == 0, "--rebuild-history exits 0 on a non-empty scan")
        rows = [json.loads(x) for x in open(hist2)]
        ok(len(rows) == 2, "rebuild: scan row + carried row only (stale live-transcript row dropped)",
           json.dumps([x.get("session_id") for x in rows]))
        ok(rows[0]["run_id"] == "r-abc123", "rebuild: fresh scan row written", rows[0].get("run_id"))
        ok(rows[1]["session_id"] == "gone-session" and rows[1].get("carried_forward") is True,
           "rebuild: deleted-transcript row carried forward, tagged", json.dumps(rows[1]))
        ok(not any(x.get("run_id") == "$_RUN" for x in rows),
           "rebuild: no '$_RUN' rows survive where the transcript still exists")
        backups = [n for n in os.listdir(td) if n.startswith("hist2.jsonl.bak-")]
        ok(len(backups) == 1, "rebuild: prior file backed up", json.dumps(backups))
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rc = sc.rebuild_history(hist2, [])
        ok(rc == 1 and "refusing" in buf.getvalue(), "rebuild with zero runs is refused")
        ok(len([json.loads(x) for x in open(hist2)]) == 2, "refused rebuild leaves file untouched")

    print(f"\nALL {PASS} ASSERTIONS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
