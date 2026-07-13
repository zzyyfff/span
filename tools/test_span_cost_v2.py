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


def assistant_text(text, minute, second=0):
    """An assistant turn carrying prose text — the channel the skill emits the
    terminal seal on (finding #8). Distinct from a tool_result (quoted body/doc)."""
    return {
        "type": "assistant",
        "timestamp": ts(minute, second),
        "requestId": f"req-a-{minute}-{second}",
        "message": {
            "model": "test-model",
            "usage": {"output_tokens": 10, "input_tokens": 5},
            "content": [{"type": "text", "text": text}],
        },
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
    ok(r["parser_version"] == "2.3", "parser_version == '2.3'")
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

    # ---- codex finding 2: a foreign marker READ from a file (grep/Read output) must
    # never become this run's META nor window-attach as this run's catch
    events9 = [
        user_text("<command-name>/span-receive</command-name>", 0),
        # grep output arrives FIRST in the window — a clean, well-formed foreign META+catch
        bash_event("grep -rn 'SPAN' old-feedback.md", 1, tid="tu-g9"),
        tool_result_event("[SPAN-META run=r-foreign version=v0.4.0 effort=low tier=full links=none]\n"
                          "[SPAN-CATCH run=r-foreign-b seam=A class=stolen would=someone elses catch]",
                          1, 30, tid="tu-g9"),
        # the run's own mint+echo comes later
        bash_event("echo '[SPAN-META run=r-own9 version=v0.5.1 effort=high tier=full links=none]'",
                   2, tid="tu-m9"),
        user_text("ok", 5),
    ]
    r9 = analyze(events9)[0]
    ok(r9["run_id"] == "r-own9",
       "foreign META in grep output never becomes the run's identity", repr(r9["run_id"]))
    ok(r9["catch_count"] == 0,
       "foreign catch READ mid-window (unmatched id, result channel) is not window-attached",
       json.dumps(r9["catches"]))
    # a window with ONLY read-in markers stays identity-less rather than adopting them
    events9b = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event("cat old-feedback.md", 1, tid="tu-c9b"),
        tool_result_event("[SPAN-META run=r-foreign version=v0.4.0 effort=low tier=full links=none]",
                          1, 30, tid="tu-c9b"),
        user_text("ok", 5),
    ]
    r9b = analyze(events9b)[0]
    ok(r9b["run_id"] is None, "window with only READ-in META: identity stays null, not foreign",
       repr(r9b["run_id"]))

    # ---- codex finding 3: the SAME raw fallback marker emitted in TWO runs' windows
    # counts once in EACH (dedup is per emission target, not global per raw)
    dup_cmd = "echo '[SPAN-CATCH run=$_X seam=A class=repeat would=same words twice]'"
    dup_out = "[SPAN-CATCH run=$_X seam=A class=repeat would=same words twice]"
    events10 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event(dup_cmd, 1, tid="tu-d10a"),
        tool_result_event(dup_out, 1, 30, tid="tu-d10a"),
        user_text("first done", 5),
        user_text("<command-name>/span-start</command-name>", 10),
        bash_event(dup_cmd, 11, tid="tu-d10b"),
        tool_result_event(dup_out, 11, 30, tid="tu-d10b"),
        user_text("second done", 15),
    ]
    runs10 = analyze(events10)
    ok(len(runs10) == 2, "finding-3 fixture: two runs")
    ok(runs10[0]["catch_count"] == 1 and runs10[1]["catch_count"] == 1,
       "identical raw catch emitted in two windows counts in both runs",
       json.dumps([runs10[0]["catch_count"], runs10[1]["catch_count"]]))

    # ---- P0 (cycle-4, v2.2): one emission surfaces ×2..×4 per session — the
    # echo's command string carries run=$_R unexpanded while its tool_result is
    # expanded (different raws), plus feedback-file embeds re-inject the text on
    # write and read-back; (raw,target) dedup counted the twins separately.
    # Attributed from transcript 21790131-e0ee (run 20260704T100439): every
    # catch on that row exactly ×2. Dedup is now session-wide on normalized
    # content, expanded occurrence authoritative.
    f9_meta_cmd = ('_R="20260704T100439-1-f9f9f9" && echo "[SPAN-META run=$_R '
                   'version=v0.5.2 effort=high tier=full links=none]"')
    f9_meta_out = ("[SPAN-META run=20260704T100439-1-f9f9f9 version=v0.5.2 "
                   "effort=high tier=full links=none]")
    events11 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event(f9_meta_cmd, 1, tid="tu-m11"),
        tool_result_event(f9_meta_out, 1, 30, tid="tu-m11"),
        bash_event('echo "[SPAN-CATCH run=$_R seam=A class=stale-count '
                   'would=README said 41 runs, history says 55]"', 2, tid="tu-c11"),
        tool_result_event("[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=A class=stale-count "
                          "would=README said 41 runs, history says 55]", 2, 30, tid="tu-c11"),
        user_text("done", 6),
    ]
    r11 = analyze(events11)[0]
    ok(r11["catch_count"] == 1,
       "F9 ×2 pattern (seam=A): unexpanded command twin + expanded result twin = ONE catch",
       json.dumps(r11["catches"]))
    ok(r11["catches"][0]["marker_run_id"] == "20260704T100439-1-f9f9f9",
       "F9 ×2: expanded occurrence authoritative (real run id recorded, not $_R)",
       json.dumps(r11["catches"]))
    ok(not any("unexpanded run=" in w for w in r11["warnings"]),
       "F9 ×2: no unexpanded-run warning when an expanded twin exists",
       json.dumps(r11["warnings"]))

    # seam=probe twins (the F7/F10 dup pattern — the fix must not be seam-A-only),
    # plus a near-miss twin pair: same mechanism, same collapse
    events12 = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event(f9_meta_cmd, 1, tid="tu-m12"),
        tool_result_event(f9_meta_out, 1, 30, tid="tu-m12"),
        bash_event('echo "[SPAN-CATCH run=$_R seam=probe class=unembedded-defended-claim '
                   'would=defended row cites no embedded output]"', 2, tid="tu-c12"),
        tool_result_event("[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=probe "
                          "class=unembedded-defended-claim "
                          "would=defended row cites no embedded output]", 2, 30, tid="tu-c12"),
        bash_event('echo "[SPAN-NEARMISS run=$_R class=stale-relay caught_by=probe '
                   'would=relayed an inherited claim unmarked]"', 3, tid="tu-n12"),
        tool_result_event("[SPAN-NEARMISS run=20260704T100439-1-f9f9f9 class=stale-relay "
                          "caught_by=probe would=relayed an inherited claim unmarked]",
                          3, 30, tid="tu-n12"),
        user_text("done", 6),
    ]
    r12 = analyze(events12)[0]
    ok(r12["catch_count"] == 1 and r12["catches"][0]["seam"] == "probe",
       "seam=probe twins (F7/F10 pattern) collapse to one catch", json.dumps(r12["catches"]))
    ok(r12["near_miss_count"] == 1 and r12["near_misses"][0]["marker_run_id"]
       == "20260704T100439-1-f9f9f9",
       "near-miss twins collapse too, expanded twin authoritative",
       json.dumps(r12["near_misses"]))

    # preservation property: two GENUINE same-seam same-class catches with
    # different would= text are NOT the same catch — a (seam,class)-keyed dedup
    # would lose one (the lossy design the fix explicitly rejects)
    events13 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event(f9_meta_cmd, 1, tid="tu-m13"),
        tool_result_event(f9_meta_out, 1, 30, tid="tu-m13"),
        bash_event("echo '[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=A class=stale-count "
                   "would=README run total stale]'", 2, tid="tu-a13"),
        tool_result_event("[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=A class=stale-count "
                          "would=README run total stale]", 2, 30, tid="tu-a13"),
        bash_event("echo '[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=A class=stale-count "
                   "would=CHANGELOG assertion count stale]'", 3, tid="tu-b13"),
        tool_result_event("[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=A class=stale-count "
                          "would=CHANGELOG assertion count stale]", 3, 30, tid="tu-b13"),
        user_text("done", 6),
    ]
    r13 = analyze(events13)[0]
    ok(r13["catch_count"] == 2,
       "two genuine same-class catches with different would= BOTH survive",
       json.dumps(r13["catches"]))
    ok({c["would"] for c in r13["catches"]}
       == {"README run total stale", "CHANGELOG assertion count stale"},
       "preserved catches keep their distinct would= text", json.dumps(r13["catches"]))

    # ---- finding 4 (codex, ACCEPTED loss mode — NOT a bug, documented): the
    # dedup key whitespace-collapses would=, so two catches whose would= differ
    # ONLY in whitespace formatting collapse to ONE. This is the deliberate
    # trade-off: re-injected marker copies routinely differ in line-wrapping
    # across echo/read-back contexts, and that is the exact duplication killed.
    # Any NON-whitespace would= difference still keeps both (events13 above).
    events_ws = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=r-ws version=v0.5.2 effort=high tier=full links=none]'",
                   1, tid="tu-mws"),
        tool_result_event("[SPAN-META run=r-ws version=v0.5.2 effort=high tier=full links=none]",
                          1, 30, tid="tu-mws"),
        bash_event("echo '[SPAN-CATCH run=r-ws seam=A class=c would=one   two    three]'",
                   2, tid="tu-aws"),
        tool_result_event("[SPAN-CATCH run=r-ws seam=A class=c would=one   two    three]",
                          2, 30, tid="tu-aws"),
        bash_event("echo '[SPAN-CATCH run=r-ws seam=A class=c would=one two three]'",
                   3, tid="tu-bws"),
        tool_result_event("[SPAN-CATCH run=r-ws seam=A class=c would=one two three]",
                          3, 30, tid="tu-bws"),
        user_text("done", 6),
    ]
    r_ws = analyze(events_ws)[0]
    # ACCEPTED, documented loss: 'one   two    three' and 'one two three' are two
    # emissions but collapse to one catch because the key normalizes would=
    # whitespace. Asserting the loss so a future change to it is a conscious one.
    ok(r_ws["catch_count"] == 1,
       "finding 4 (accepted loss): whitespace-only would= difference collapses to one catch",
       json.dumps(r_ws["catches"]))

    # full ×4 re-injection: command (unexpanded) + tool_result (expanded) +
    # heredoc feedback-file embed (write) + read-back of that file = ONE catch
    events14 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event(f9_meta_cmd, 1, tid="tu-m14"),
        tool_result_event(f9_meta_out, 1, 30, tid="tu-m14"),
        bash_event('echo "[SPAN-CATCH run=$_R seam=measurement class=x4-echo '
                   'would=same marker text everywhere]"', 2, tid="tu-c14"),
        tool_result_event("[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=measurement "
                          "class=x4-echo would=same marker text everywhere]", 2, 30, tid="tu-c14"),
        bash_event("cat >> feedback.md <<'EOF'\nmarkers:\n"
                   "[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=measurement class=x4-echo "
                   "would=same marker text everywhere]\nEOF", 3, tid="tu-h14"),
        bash_event("cat feedback.md", 4, tid="tu-r14"),
        tool_result_event("markers:\n[SPAN-CATCH run=20260704T100439-1-f9f9f9 seam=measurement "
                          "class=x4-echo would=same marker text everywhere]", 4, 30, tid="tu-r14"),
        user_text("done", 8),
    ]
    r14 = analyze(events14)[0]
    ok(r14["catch_count"] == 1,
       "×4 re-injection (command + result + embed + read-back) collapses to ONE catch",
       json.dumps(r14["catches"]))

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

        # governor RECALIBRATED (spec 05 §5.1): CAUTION 40 / EXHAUSTED 60 (was
        # 20 / 40). 45 files is now the healthy-cycle range → CAUTION, not
        # EXHAUSTED; the old 40-EXHAUSTED cried wolf at 43.
        fd = os.path.join(td, "feedback")
        os.makedirs(os.path.join(fd, "reviewed"))  # subdir must NOT be counted
        for i in range(45):
            open(os.path.join(fd, f"f{i}.md"), "w").close()
        for i in range(30):
            open(os.path.join(fd, "reviewed", f"old{i}.md"), "w").close()
        rc, out = triggers(fd, os.path.join(td, "r.jsonl"))
        ok("SPAN-REVIEW-DEBT: CAUTION" in out and "45 .md file(s)" in out,
           "45 files (subdir excluded) + no reviews file → CAUTION (recalibrated 40/60)", out)
        ok("reviews file missing" in out, "missing reviews file is said out loud", out)
        # below the new CAUTION floor stays NOMINAL — the 43-cry-wolf case
        fd0 = os.path.join(td, "feedback0")
        os.makedirs(fd0)
        for i in range(30):
            open(os.path.join(fd0, f"f{i}.md"), "w").close()
        rc, out = triggers(fd0, os.path.join(td, "r.jsonl"))
        ok("SPAN-REVIEW-DEBT: NOMINAL" in out and "30 .md file(s)" in out,
           "30 files → NOMINAL under recalibrated 40 CAUTION floor", out)

        for i in range(45, 60):
            open(os.path.join(fd, f"f{i}.md"), "w").close()
        rc, out = triggers(fd, os.path.join(td, "r.jsonl"))
        ok("SPAN-REVIEW-DEBT: EXHAUSTED" in out, "60 files → EXHAUSTED (recalibrated)", out)

        # fresh review recorded, few files → NOMINAL; stale review → CAUTION → EXHAUSTED
        # record_review now REQUIRES --files (spec 05 §5.5); files must have left
        # the queue (not present directly in the feedback dir).
        fd2 = os.path.join(td, "feedback2")
        os.makedirs(fd2)
        open(os.path.join(fd2, "one.md"), "w").close()
        reviews = os.path.join(td, "reviews.jsonl")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            # covers a file that is NOT in the queue (already moved) → accepted
            rc_rr = sc.record_review("cycle-3", reviews, ["/elsewhere/reviewed-a.md"], fd2)
        row = json.loads(open(reviews).read())
        ok(rc_rr == 0 and row["label"] == "cycle-3" and isinstance(row["epoch"], int)
           and "ts" in row and row["covered"] == 1 and row["files"] == ["reviewed-a.md"],
           "--record-review appends {ts, epoch, label, files, covered}", json.dumps(row))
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

    # ---- v2.1 --rebuild-history (visited-set rule, codex finding 1): the fresh
    # scan owns only transcripts it VISITED; rows for unvisited transcripts —
    # deleted OR merely outside a partial scan — are carried forward (tagged);
    # backup taken; empty scan refused
    with tempfile.TemporaryDirectory() as td:
        visited_t = os.path.join(td, "visited-session.jsonl")
        unvisited_t = os.path.join(td, "alive-but-unvisited-session.jsonl")
        open(visited_t, "w").close()
        open(unvisited_t, "w").close()  # exists on disk but NOT in this scan
        hist2 = os.path.join(td, "hist2.jsonl")
        stale_row = {"schema_version": 2, "session_id": "visited-session", "skill": "span-start",
                     "started_at": "2026-07-01T00:00:00+00:00", "run_id": "$_RUN",
                     "transcript": visited_t}
        live_unvisited_row = {"schema_version": 2, "session_id": "alive-but-unvisited-session",
                              "skill": "span-start", "started_at": "2026-06-20T00:00:00+00:00",
                              "run_id": "r-keepme", "transcript": unvisited_t}
        gone_row = {"schema_version": 1, "session_id": "gone-session", "skill": "span-receive",
                    "started_at": "2026-05-01T00:00:00+00:00",
                    "transcript": os.path.join(td, "deleted-session.jsonl")}
        with open(hist2, "w") as f:
            f.write(json.dumps(stale_row) + "\n")
            f.write(json.dumps(live_unvisited_row) + "\n")
            f.write(json.dumps(gone_row) + "\n")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rc = sc.rebuild_history(hist2, [r], visited={os.path.abspath(visited_t)})
        ok(rc == 0, "--rebuild-history exits 0 on a non-empty scan")
        rows = [json.loads(x) for x in open(hist2)]
        by_sid = {x.get("session_id"): x for x in rows}
        ok(len(rows) == 3, "rebuild: scan row + 2 carried rows (visited stale row dropped)",
           json.dumps(sorted(by_sid)))
        ok(rows[0]["run_id"] == "r-abc123", "rebuild: fresh scan row written", rows[0].get("run_id"))
        ok(by_sid["alive-but-unvisited-session"].get("carried_forward") is True,
           "rebuild: live-but-UNVISITED transcript row carried (partial scan loses nothing)",
           json.dumps(by_sid.get("alive-but-unvisited-session")))
        ok(by_sid["gone-session"].get("carried_forward") is True,
           "rebuild: deleted-transcript row carried forward, tagged")
        ok("visited-session" not in by_sid,
           "rebuild: no '$_RUN' rows survive for transcripts this scan re-parsed")
        backups = [n for n in os.listdir(td) if n.startswith("hist2.jsonl.bak-")]
        ok(len(backups) == 1, "rebuild: prior file backed up", json.dumps(backups))
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rc = sc.rebuild_history(hist2, [], visited=set())
        ok(rc == 1 and "refusing" in buf.getvalue(), "rebuild with zero runs is refused")
        ok(len([json.loads(x) for x in open(hist2)]) == 3, "refused rebuild leaves file untouched")

    # ---- append_history (module-level; main() delegates): new keys appended,
    # materially identical same-key runs skipped
    with tempfile.TemporaryDirectory() as td:
        hist3 = os.path.join(td, "hist3.jsonl")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            stats = sc.append_history(hist3, [r, r7])
        ok(stats == {"appended": 2, "refreshed": 0, "skipped": 0, "refused_downgrade": 0},
           "append_history: fresh file gets both runs", json.dumps(stats))
        ok(len(open(hist3).readlines()) == 2, "append_history: two rows on disk")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            stats = sc.append_history(hist3, [r, r7])
        ok(stats["appended"] == 0 and stats["skipped"] == 2,
           "append_history: re-append of identical runs skips both", json.dumps(stats))
        ok(len(open(hist3).readlines()) == 2, "append_history: file unchanged on skip")
        ok("appended 0 new run(s)" in buf.getvalue(),
           "append_history: summary line still printed", buf.getvalue())

    # ---- S2: refresh-aware --append-history (v2.2). A history row is a
    # snapshot; the transcript keeps growing. Same-key rows refresh on material
    # diffs (both directions), never downgrade complete→truncated, skip on
    # material identity; one backup per invocation.
    def hrow(sid="s-live", started="2026-07-03T08:24:00+00:00", truncated=False,
             catches=0, nm=0, wall=1800.0, unattended=1500.0, out_tokens=40000,
             link="r-sender", warnings=(), **extra):
        row = {
            "schema_version": 2, "session_id": sid, "skill": "span-start",
            "started_at": started, "wall_clock_s": wall, "unattended_s": unattended,
            "catch_count": catches, "near_miss_count": nm,
            "tokens": {"output": out_tokens, "input_uncached": 100,
                       "cache_creation": 0, "cache_read": 0, "api_calls": 30},
            "run_id": f"r-{sid}", "link_run_id": link, "effort": "high",
            "tier": "full",
            "warnings": list(warnings) + ([sc.TRUNCATION_WARNING] if truncated else []),
        }
        row.update(extra)
        return row

    def refresh(hist_rows, incoming):
        with tempfile.TemporaryDirectory() as td:
            hist = os.path.join(td, "h.jsonl")
            with open(hist, "w") as f:
                for row in hist_rows:
                    f.write(json.dumps(row) + "\n")
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                stats = sc.append_history(hist, incoming)
            rows = [json.loads(x) for x in open(hist)]
            backups = [n for n in os.listdir(td) if ".bak-" in n]
            return stats, rows, backups, buf.getvalue()

    # spec test 1: truncated→complete replacement (the 2026-07-06 mid-flight
    # capture: 2.4min/0 catches appended live; true row 30.2min/6 catches)
    stats, rows, backups, err = refresh(
        [hrow(truncated=True, wall=144.0, unattended=144.0, catches=0)],
        [hrow(truncated=False, wall=1812.0, unattended=1512.0, catches=6)])
    ok(stats["refreshed"] == 1 and stats["appended"] == 0,
       "S2: truncated→complete refreshes the stored row", json.dumps(stats))
    ok(len(rows) == 1 and rows[0]["catch_count"] == 6
       and not sc.is_truncated(rows[0]),
       "S2: completed row replaced the mid-flight capture", json.dumps(rows[0]["warnings"]))
    ok(len(backups) == 1, "S2: refresh took exactly one backup", json.dumps(backups))
    ok("refreshed span-start s-live" in err and "truncated True→False" in err,
       "S2: what was refreshed is printed", err)

    # spec test 2: count growth with no truncation involved (the armed 07-03
    # receive row: appended catch_count 0, session later emitted the catch)
    stats, rows, _, err = refresh([hrow(catches=0)], [hrow(catches=1)])
    ok(stats["refreshed"] == 1 and rows[0]["catch_count"] == 1,
       "S2: post-append marker growth refreshes (no truncation flag involved)",
       json.dumps(stats))
    ok("catch_count 0→1" in err, "S2: count growth named in the refresh line", err)

    # spec test 3: complete→truncated NEVER downgrades, even with other diffs
    stats, rows, backups, err = refresh(
        [hrow(catches=6, wall=1812.0)],
        [hrow(truncated=True, catches=0, wall=144.0, unattended=100.0)])
    ok(stats["refused_downgrade"] == 1 and stats["refreshed"] == 0,
       "S2: complete→truncated refused (never-downgrade, truncation-scoped)",
       json.dumps(stats))
    ok(rows[0]["catch_count"] == 6 and not backups,
       "S2: refusal leaves the file untouched, no backup burned", json.dumps(rows[0]))
    ok("never-downgrade" in err, "S2: refusal reason printed", err)

    # judge-required direction test: counts refresh DOWNWARD too — a stored
    # 2.1 row with doubled catches vs a fresh 2.2 parse with the lower true
    # count (never-downgrade must NOT block legitimate count shrink)
    stats, rows, _, err = refresh([hrow(catches=2)], [hrow(catches=1)])
    ok(stats["refreshed"] == 1 and rows[0]["catch_count"] == 1,
       "S2: doubled-catch 2.1 row refreshes DOWN to the true 2.2 count",
       json.dumps(stats))

    # spec test 4: materially identical rows untouched — S8's warning
    # rewording and additive fields must NOT trigger refresh
    stats, rows, backups, _ = refresh(
        [hrow(warnings=["7 event(s) in window had no usable timestamp"])],
        [hrow(warnings=["reworded warning text entirely"], untimed_events=7,
              untimed_by_type={"file-history-snapshot": 7})])
    ok(stats == {"appended": 0, "refreshed": 0, "skipped": 1, "refused_downgrade": 0},
       "S2: warning rewording + additive fields alone do not refresh", json.dumps(stats))
    ok("untimed_events" not in json.dumps(rows[0]) and not backups,
       "S2: materially identical incoming row leaves the stored row byte-true")

    # spec test 5: unrelated keys untouched by a refresh invocation
    bystander = hrow(sid="s-other", started="2026-07-01T10:00:00+00:00", catches=3)
    stats, rows, _, _ = refresh(
        [bystander, hrow(catches=0)],
        [hrow(catches=1), hrow(sid="s-new", started="2026-07-07T09:00:00+00:00")])
    ok(stats["refreshed"] == 1 and stats["appended"] == 1, "S2: mixed refresh+append stats",
       json.dumps(stats))
    by_sid = {x["session_id"]: x for x in rows}
    ok(by_sid["s-other"] == bystander, "S2: unrelated key carried byte-identical")
    ok(by_sid["s-live"]["catch_count"] == 1 and "s-new" in by_sid,
       "S2: refresh lands in place, new key appended at end", json.dumps(sorted(by_sid)))

    # judge-required identity-field test: the F7 prefer-later-META fix must
    # reach stored rows via append — links=PENDING → real id, all else equal
    stats, rows, _, err = refresh([hrow(link="PENDING")], [hrow(link="r-sender9")])
    ok(stats["refreshed"] == 1 and rows[0]["link_run_id"] == "r-sender9",
       "S2: identity fields are material — links=PENDING row refreshes to real id",
       json.dumps(stats))
    ok("link_run_id" in err, "S2: identity refresh named in the refresh line", err)

    # ---- finding 2 (codex): material_diff sees catch/near-miss PAYLOAD changes
    # and span_version / span_meta_raw, not just counts — a parser upgrade that
    # heals a stored row's marker_run_id ($_R → real id) with an UNCHANGED count
    # must self-heal the row on the next append-scan.
    def with_catches(catch_objs, **kw):
        row = hrow(catches=len(catch_objs), **kw)
        row["catches"] = catch_objs
        return row

    catch_stale = [{"seam": "A", "class": "stale-count", "would": "x",
                    "marker_run_id": "$_R", "in_window": True, "ts": None, "raw": "[…$_R…]"}]
    catch_fixed = [{"seam": "A", "class": "stale-count", "would": "x",
                    "marker_run_id": "r1", "in_window": True, "ts": None, "raw": "[…r1…]"}]
    stats, rows, backups, err = refresh([with_catches(catch_stale)],
                                        [with_catches(catch_fixed)])
    ok(stats["refreshed"] == 1 and rows[0]["catches"][0]["marker_run_id"] == "r1",
       "finding 2: catch payload change (marker_run_id $_R→r1) refreshes despite equal count",
       json.dumps(stats))
    ok("catches payload changed" in err,
       "finding 2: payload change named in the refresh line", err)
    # identical payloads (same count, same content) still skip — no backup burned
    stats, rows, backups, _ = refresh([with_catches(catch_fixed)],
                                      [with_catches(catch_fixed)])
    ok(stats == {"appended": 0, "refreshed": 0, "skipped": 1, "refused_downgrade": 0}
       and not backups,
       "finding 2: identical catch payloads still skip", json.dumps(stats))
    # span_version alone is material (added to MATERIAL_IDENTITY_FIELDS)
    stats, _, _, err = refresh([hrow(span_version="v0.5.1")], [hrow(span_version="v0.5.2")])
    ok(stats["refreshed"] == 1 and "span_version" in err,
       "finding 2: span_version change is material", err)
    # span_meta_raw alone is material
    stats, _, _, err = refresh([hrow(span_meta_raw="[SPAN-META run=r …old]")],
                               [hrow(span_meta_raw="[SPAN-META run=r …new]")])
    ok(stats["refreshed"] == 1 and "span_meta_raw" in err,
       "finding 2: span_meta_raw change is material", err)

    # ---- finding 3 (codex): backup names carry pid+random, so two same-second
    # refresh invocations leave TWO distinct backups (the old seconds-only stamp
    # let the second overwrite the first). Temp files are unique too
    # (NamedTemporaryFile), so os.replace leaves no '<hist>.tmp-…' behind.
    with tempfile.TemporaryDirectory() as td:
        histf = os.path.join(td, "h.jsonl")
        with open(histf, "w") as f:
            f.write(json.dumps(hrow(catches=0)) + "\n")
        with contextlib.redirect_stderr(io.StringIO()):
            sc.append_history(histf, [hrow(catches=1)])   # refresh #1: 0→1
            sc.append_history(histf, [hrow(catches=2)])   # refresh #2: 1→2 (same second)
        backups = [n for n in os.listdir(td) if ".bak-" in n]
        ok(len(backups) == 2,
           "finding 3: two same-second refresh invocations leave two distinct backups",
           json.dumps(sorted(backups)))
        ok(not any(".tmp-" in n for n in os.listdir(td)),
           "finding 3: no leftover temp file after atomic replace",
           json.dumps(sorted(os.listdir(td))))

    # ---- F7 (parsing side): a later META with a real links= beats an earlier
    # links=PENDING (PENDING passes the template test; first-wins kept it)
    events15 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=r-f7 version=v0.5.2 effort=high tier=full links=PENDING]'",
                   1, tid="tu-m15a"),
        tool_result_event("[SPAN-META run=r-f7 version=v0.5.2 effort=high tier=full links=PENDING]",
                          1, 30, tid="tu-m15a"),
        bash_event("echo '[SPAN-META run=r-f7 version=v0.5.2 effort=high tier=full links=r-real-sender]'",
                   2, tid="tu-m15b"),
        tool_result_event("[SPAN-META run=r-f7 version=v0.5.2 effort=high tier=full links=r-real-sender]",
                          2, 30, tid="tu-m15b"),
        user_text("done", 5),
    ]
    r15 = analyze(events15)[0]
    ok(r15["link_run_id"] == "r-real-sender",
       "F7: later most-complete META (real links=) beats earlier links=PENDING",
       repr(r15["link_run_id"]))
    ok(r15["run_id"] == "r-f7", "F7: identity fields otherwise unchanged", repr(r15["run_id"]))

    # ---- finding 1 (codex): 'unknown'/'none'/'' are NOT real values, so an
    # earlier degraded META must not tie-and-win over a later real-valued one.
    # Earlier fills version=unknown effort=unknown links=none (all present, so a
    # naive present-key count scores it 5 and earliest-wins keeps it); real-value
    # completeness scores it 2 (run, tier) and the later META wins.
    events18 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=r version=unknown effort=unknown tier=full links=none]'",
                   1, tid="tu-m18a"),
        tool_result_event("[SPAN-META run=r version=unknown effort=unknown tier=full links=none]",
                          1, 30, tid="tu-m18a"),
        bash_event("echo '[SPAN-META run=r version=v0.5.2 effort=high tier=full links=r-sender9]'",
                   2, tid="tu-m18b"),
        tool_result_event("[SPAN-META run=r version=v0.5.2 effort=high tier=full links=r-sender9]",
                          2, 30, tid="tu-m18b"),
        user_text("done", 5),
    ]
    r18 = analyze(events18)[0]
    ok(r18["span_version"] == "v0.5.2" and r18["effort"] == "high"
       and r18["link_run_id"] == "r-sender9",
       "finding 1: later real-valued META beats earlier unknown/none-filled META",
       json.dumps({k: r18[k] for k in ("span_version", "effort", "link_run_id")}))
    # a lone degraded META is still recorded — unfilled ≠ discarded
    events18b = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=r version=unknown effort=unknown tier=full links=none]'",
                   1, tid="tu-m18c"),
        tool_result_event("[SPAN-META run=r version=unknown effort=unknown tier=full links=none]",
                          1, 30, tid="tu-m18c"),
        user_text("done", 5),
    ]
    r18b = analyze(events18b)[0]
    ok(r18b["run_id"] == "r" and r18b["span_version"] == "unknown",
       "finding 1: a lone degraded META is still recorded (unfilled ≠ discarded)",
       json.dumps({k: r18b[k] for k in ("run_id", "span_version")}))

    # ---- S8: untimed-event triage (v2.2). Known non-temporal harness metadata
    # is counted in additive row fields and summarized once per scan; only
    # untimed events of NON-allowlisted types warn per run.
    events16 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo hi", 1, tid="tu-s16"),
        {"type": "custom-title", "customTitle": "cycle-4 build"},
        {"type": "file-history-snapshot"},
        {"type": "file-history-snapshot"},
        {"type": "mode"},
        {"type": "last-prompt"},
        user_text("done", 5),
    ]
    r16 = analyze(events16)[0]
    ok(r16["untimed_events"] == 5 and r16["untimed_by_type"]
       == {"custom-title": 1, "file-history-snapshot": 2, "mode": 1, "last-prompt": 1},
       "S8: untimed events counted per type in additive row fields",
       json.dumps(r16["untimed_by_type"]))
    ok(r16["schema_version"] == 2, "S8: schema_version stays 2 (fields are additive)")
    ok(not any("no usable timestamp" in w for w in r16["warnings"]),
       "S8: allowlisted-only untimed events raise NO per-run warning",
       json.dumps(r16["warnings"]))

    # MERGE CONDITION (judge 1): an untimed event of a type OUTSIDE the
    # allowlist must still warn loudly per run — unknown types fail loud.
    # A typeless event counts as '?' and can never pass the allowlist.
    events17 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo hi", 1, tid="tu-s17"),
        {"type": "file-history-snapshot"},
        {"type": "user",
         "message": {"content": [{"type": "tool_result", "tool_use_id": "tu-s17",
                                  "content": "hi"}]}},
        {"unstamped": "and typeless"},
        user_text("done", 5),
    ]
    r17 = analyze(events17)[0]
    ok(any("no usable timestamp" in w and "non-allowlisted type(s): ?, user" in w
           for w in r17["warnings"]),
       "S8 merge condition: non-allowlisted untimed types warn LOUDLY per run",
       json.dumps(r17["warnings"]))
    ok(r17["untimed_events"] == 3 and r17["untimed_by_type"].get("?") == 1,
       "S8: loud row still counts every untimed event, typeless as '?'",
       json.dumps(r17["untimed_by_type"]))

    # scan-level summary: aggregates the ALLOWLISTED untimed counts only
    line = sc.untimed_summary_line([r16, r17, r2])
    ok(line is not None and line.startswith("6 untimed event(s) across 2 run(s)")
       and "file-history-snapshot×3" in line,
       "S8: one summary line per scan over allowlisted untimed events", repr(line))
    ok(sc.untimed_summary_line([r2]) is None,
       "S8: no allowlisted untimed events → no summary line")

    # =====================================================================
    # v2.3 (WS-B, 0.6.0 A1e) — emitter split, completion gate, RV monitor,
    # probe verdict, concurrency-safe scan, record-review coverage, suspension.
    # Every state-touching test runs under a tempdir SPAN_STATE_DIR so it never
    # reads or writes the real ~/.claude/span-state.
    # =====================================================================
    sl = sc.span_lib  # span-cost.py imported span_lib; reuse that same module

    # ---- grammar single-source-of-truth: span-cost re-exports span_lib's ----
    ok(sc.parse_marker_body is sl.parse_marker_body,
       "WS-B: span-cost parse_marker_body IS span_lib's (single source of truth)")
    ok(sc.MARKER_RE is sl.MARKER_RE, "WS-B: MARKER_RE re-exported from span_lib")

    # ---- emitter=tool corpus split (F13-iv) -----------------------------
    em_meta = "[SPAN-META run=r-em version=0.6 effort=high tier=full]"
    em_tool = ("[SPAN-CATCH run=r-em seam=fixity class=hash-drift emitter=tool "
               "would=manifest row-count mismatch]")
    em_model = "[SPAN-CATCH run=r-em seam=A class=stale-doc would=README says v0.4.0]"
    em_events = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '%s'" % em_meta, 1, tid="tu-m"),
        tool_result_event(em_meta, 1, 20, tid="tu-m"),
        bash_event("echo '%s'" % em_tool, 2, tid="tu-tc"),
        tool_result_event(em_tool, 2, 20, tid="tu-tc"),
        bash_event("echo '%s'" % em_model, 3, tid="tu-mc"),
        tool_result_event(em_model, 3, 20, tid="tu-mc"),
        user_text("done", 6),
    ]
    rem = analyze(em_events)[0]
    ok(rem["catch_count"] == 2, "emitter: two catches total", json.dumps(rem["catches"]))
    emitters = sorted(c["emitter"] for c in rem["catches"])
    ok(emitters == ["model", "tool"], "emitter: each catch carries its emitter", str(emitters))
    ok(rem["tool_catch_count"] == 1 and rem["judging_catch_count"] == 1,
       "emitter: tool corpus separable from judging corpus",
       f"tool={rem['tool_catch_count']} judging={rem['judging_catch_count']}")

    # ---- completion gate: provisional / sealed (GH #36) -----------------
    # span-start ending at EOF, no step-5 mark, no seal → provisional
    prov_events = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo working", 1, tid="tu-p"),
        tool_result_event("still going", 1, 30, tid="tu-p"),
    ]
    rprov = analyze(prov_events)[0]
    ok(rprov["provisional"] is True and rprov["sealed"] is False,
       "gate: mid-flight span-start (EOF, no seal) is provisional", json.dumps(
           {k: rprov[k] for k in ("provisional", "sealed")}))
    # sealed by an explicit HANDOFF SEALED marker (assistant channel) even though the
    # window runs to EOF. The seal is the ACTUAL emitted marker LINE in assistant text
    # (finding #8), not the bare phrase in a tool_result.
    sealed_eof = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo sealing", 1, tid="tu-s"),
        tool_result_event("marked", 1, 20, tid="tu-s"),
        assistant_text("HANDOFF SEALED — safe to /clear — 0 tasks running", 1, 30),
    ]
    rseal = analyze(sealed_eof)[0]
    ok(rseal["sealed"] is True and rseal["provisional"] is False,
       "gate: HANDOFF SEALED marker (assistant channel) at EOF → sealed, not provisional",
       json.dumps({k: rseal[k] for k in ("provisional", "sealed")}))
    # finding #8 — CONTENT SPOOFING: an unsealed span-start whose transcript merely
    # QUOTES the seal line inside a Read'd body/doc (a tool_result) but never emits it
    # in assistant text is NOT sealed. The window ends before EOF (a later human turn),
    # so only the seal-channel guard — not truncation — keeps it provisional.
    spoof_start = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("cat prior-handoff.md", 1, tid="tu-q"),
        tool_result_event("… quoting the last handoff: HANDOFF SEALED — safe to /clear — "
                          "0 tasks running …", 1, 30, tid="tu-q"),
        user_text("actually, one more thing", 8),
    ]
    rspoof = analyze(spoof_start)[0]
    ok(rspoof["sealed"] is False,
       "gate: quoted HANDOFF SEALED phrase in a tool_result does NOT seal (finding #8)",
       json.dumps({k: rspoof[k] for k in ("sealed", "provisional")}))
    # A genuine span-receive completion marker (well-formed minted run id) in assistant
    # text seals and ingests.
    RID = "20260712T111342-72554-414800"
    recv_sealed = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event(f"echo '[SPAN-META run={RID} version=0.6.0 effort=high tier=full links=none]'",
                   1, tid="tu-rm"),
        tool_result_event(f"[SPAN-META run={RID} version=0.6.0 effort=high tier=full links=none]",
                          1, 15, tid="tu-rm"),
        assistant_text(f"SPAN RECEIVE COMPLETE — run={RID}, battery=9/9-of-9, next action: build",
                       1, 30),
    ]
    rrs = analyze(recv_sealed)[0]
    ok(rrs["sealed"] is True and rrs["provisional"] is False,
       "gate: SPAN RECEIVE COMPLETE marker (well-formed run id, assistant channel) → sealed",
       json.dumps({k: rrs[k] for k in ("sealed", "provisional")}))
    # finding #8 — SPOOF + TEMPLATE: an instrumented (SPAN-META) span-receive that only
    # QUOTES "SPAN RECEIVE COMPLETE — run=<pasted-run-id>" (a doc/template placeholder)
    # in a tool_result, never emitting a well-formed marker in assistant text, is NOT
    # sealed → provisional (instrumented + unsealed), never ingested.
    spoof_recv = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event(f"echo '[SPAN-META run={RID} version=0.6.0 effort=high tier=full links=none]'",
                   1, tid="tu-rm2"),
        tool_result_event(f"[SPAN-META run={RID} version=0.6.0 effort=high tier=full links=none]",
                          1, 15, tid="tu-rm2"),
        bash_event("cat span-receive/SKILL.md", 2, tid="tu-tmpl"),
        tool_result_event("SPAN RECEIVE COMPLETE — run=<pasted-run-id>, battery=<m>/<r>-of-<t>, "
                          "next action: <one line>", 2, 15, tid="tu-tmpl"),
        user_text("hold on", 8),
    ]
    rsr = analyze(spoof_recv)[0]
    ok(rsr["sealed"] is False and rsr["provisional"] is True,
       "gate: quoted/template SPAN RECEIVE COMPLETE does NOT seal; instrumented+unsealed "
       "→ provisional (finding #8)", json.dumps({k: rsr[k] for k in ("sealed", "provisional")}))
    # finding #8 — TEMPLATE-ONLY META as instrumented: a run whose only SPAN-META is
    # template form (run=$_RUN), no seal, ended BEFORE EOF, must NOT ingest as a legacy
    # pre-marker run — it is marker-bearing (instrumented) and stays provisional.
    template_meta_run = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=$_RUN version=0.6.0 effort=high tier=full links=none]'",
                   1, tid="tu-tm"),
        tool_result_event("[SPAN-META run=$_RUN version=0.6.0 effort=high tier=full links=none]",
                          1, 30, tid="tu-tm"),
        user_text("next unrelated thing", 8),
    ]
    rtm = analyze(template_meta_run)[0]
    ok(rtm["provisional"] is True and rtm["sealed"] is False,
       "gate: template-only SPAN-META (run=$_RUN), unsealed, stable window → provisional, "
       "not legacy-ingested (finding #8)", json.dumps({k: rtm[k] for k in ("provisional", "sealed")}))
    # CONTRACT (finding #7): an INSTRUMENTED run (carries a SPAN-META marker → the
    # 0.5.0+/A1e era that is EXPECTED to seal) that ends BEFORE EOF — superseded by
    # a later human prompt — but NEVER emits a terminal marker is provisional and is
    # NOT ingested. A closed window is not a seal; only the terminal marker is.
    a1e_unsealed = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo '[SPAN-META run=r-a1e version=0.6.0 effort=high tier=full links=none]'",
                   1, tid="tu-am"),
        tool_result_event("[SPAN-META run=r-a1e version=0.6.0 effort=high tier=full links=none]",
                          1, 30, tid="tu-am"),
        user_text("next unrelated thing", 8),
    ]
    ra1e = analyze(a1e_unsealed)[0]
    ok(ra1e["provisional"] is True and ra1e["sealed"] is False,
       "gate: instrumented A1e run, window closed but never sealed, is provisional (finding #7)",
       json.dumps({k: ra1e[k] for k in ("provisional", "sealed", "run_id")}))
    # LEGACY carve-out: a pre-marker run (no SPAN-META) never sealed by design, so a
    # stable window (ended before EOF) is NOT provisional — it stays ingestable on
    # its existing truncation-only path rather than being stranded forever.
    legacy_stable = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("echo work", 1, tid="tu-x"),
        tool_result_event("ok", 1, 30, tid="tu-x"),
        user_text("next unrelated thing", 8),
    ]
    rlegacy = analyze(legacy_stable)[0]
    ok(rlegacy["provisional"] is False and rlegacy["run_id"] is None,
       "gate: legacy pre-marker run with a stable window is not provisional (legacy-safe)")
    # span-start step-5 mark → sealed
    step5 = [
        user_text("<command-name>/span-start</command-name>", 0),
        bash_event("span-state write STEP=5 seal", 1, tid="tu-5"),
        tool_result_event("marked", 1, 30, tid="tu-5"),
    ]
    r5 = analyze(step5)[0]
    ok(r5["sealed"] is True, "gate: step-5 mark seals a span-start")

    # ---- receive-orphan (05 §5.2C) --------------------------------------
    orphan = [
        user_text("<command-name>/span-receive</command-name>", 0),
        bash_event("echo accept", 1, tid="tu-a"),
        tool_result_event("ACCEPTANCE: received 2026-07-12 run=r-o battery=9/9", 1, 30, tid="tu-a"),
    ]
    rorph = analyze(orphan)[0]
    ok(rorph["receive_orphan"] is True,
       "receive-orphan: ACCEPTANCE received with no completion signal flagged")
    ok(any("receive-orphan" in w for w in rorph["warnings"]),
       "receive-orphan: surfaced as a warning", json.dumps(rorph["warnings"]))
    not_orphan = orphan[:-1] + [
        tool_result_event("ACCEPTANCE: received run=r-o\nSPAN RECEIVE COMPLETE — run=r-o", 1, 30, tid="tu-a"),
        user_text("done", 5),
    ]
    ok(analyze(not_orphan)[0]["receive_orphan"] is False,
       "receive-orphan: completion signal present → not an orphan")

    # ---- tier census surfacing (05 §5.6) --------------------------------
    ok(sc.tier_summary_line([rem]) is not None and "full×1" in sc.tier_summary_line([rem]),
       "tier: census line reflects SPAN-META tier=", repr(sc.tier_summary_line([rem])))
    ok(sc.tier_summary_line([rprov]) is None, "tier: no tier → no census line")

    # ---- near-miss backlog ESCALATION (05 §5.1) -------------------------
    with tempfile.TemporaryDirectory() as td:
        reviews = os.path.join(td, "rev.jsonl")
        rold = datetime.now(timezone.utc) - timedelta(days=1)
        with open(reviews, "w") as f:
            f.write(json.dumps({"ts": rold.isoformat(), "epoch": int(rold.timestamp()),
                                "label": "recent"}) + "\n")
        histb = os.path.join(td, "h.jsonl")
        with open(histb, "w") as f:
            for i in range(6):  # 6 near-miss runs AFTER the review → ≥5 escalates
                f.write(json.dumps({
                    "schema_version": 2, "session_id": f"nm{i}", "skill": "span-receive",
                    "started_at": (datetime.now(timezone.utc)).isoformat(),
                    "near_miss_count": 1}) + "\n")
        fdq = os.path.join(td, "fbk")
        os.makedirs(fdq)
        open(os.path.join(fdq, "a.md"), "w").close()  # 1 file → below file/day axes
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sc.check_triggers(fdq, reviews, histb)
        out = buf.getvalue()
        ok("SPAN-REVIEW-DEBT: CAUTION" in out and "escalates status to CAUTION" in out,
           "backlog: ≥5 unreviewed near-misses escalate NOMINAL→CAUTION", out)

    # ---- record-review coverage (05 §5.5) -------------------------------
    with tempfile.TemporaryDirectory() as td:
        reviews = os.path.join(td, "rev.jsonl")
        fdq = os.path.join(td, "queue")
        os.makedirs(fdq)
        queued = os.path.join(fdq, "still.md")
        open(queued, "w").close()
        # naming a still-queued file → rejected, nothing written
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rc = sc.record_review("bad", reviews, [queued], fdq)
        ok(rc == 1 and not os.path.exists(reviews),
           "record-review: still-queued file rejected, no row written", buf.getvalue())
        # no files at all → rejected
        with contextlib.redirect_stderr(io.StringIO()):
            rc = sc.record_review("empty", reviews, [], fdq)
        ok(rc == 1, "record-review: missing --files rejected")
        # a file that has LEFT the queue → accepted, row carries coverage
        with contextlib.redirect_stdout(io.StringIO()):
            rc = sc.record_review("good", reviews, [os.path.join(td, "reviewed", "left.md")], fdq)
        row = json.loads(open(reviews).read())
        ok(rc == 0 and row["covered"] == 1 and row["files"] == ["left.md"],
           "record-review: file that left the queue accepted with coverage", json.dumps(row))

    # ---- RV monitor: flag-only, fail-open with surfaced outage -----------
    rv_flip = [
        user_text("<command-name>/span-receive</command-name>", 0),
        tool_result_event("ACCEPTANCE: received run=r battery=9/9", 1, tid="tu-rv1"),
    ]
    flags, nprops = sc.rv_monitor(rv_flip)
    ok(nprops == 3 and any(f["property"] == "acceptance-flip-before-battery" for f in flags),
       "rv: acceptance-flip-before-battery flagged", json.dumps([f["property"] for f in flags]))
    rv_complete = [tool_result_event("SPAN RECEIVE COMPLETE — run=r", 1, tid="tu-rv2")]
    flags2, _ = sc.rv_monitor(rv_complete)
    ok(any(f["property"] == "completion-signal-without-accepted-seal" for f in flags2),
       "rv: completion-without-accepted-seal flagged")
    ok(any(f["property"] == "marker-present-per-disposition" for f in flags2),
       "rv: disposition-without-SPAN-META flagged")
    # a clean sequence: battery THEN received, META present → no acceptance flag
    rv_clean = [
        tool_result_event("[SPAN-META run=r version=0.6]", 0, tid="tu-rvm"),
        tool_result_event("battery-run seam=battery ok", 1, tid="tu-rvb"),
        tool_result_event("ACCEPTANCE: received run=r battery=9/9\nSPAN RECEIVE COMPLETE — run=r", 2, tid="tu-rvc"),
    ]
    flagsc, _ = sc.rv_monitor(rv_clean)
    ok(not any(f["property"] == "acceptance-flip-before-battery" for f in flagsc),
       "rv: battery-before-received is not flagged", json.dumps([f["property"] for f in flagsc]))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = sc.run_rv_monitor("/no/such/transcript.jsonl")
    # outage goes to stderr; stdout must never say "pass"
    ok(rc == 0, "rv: monitor fails open (rc 0) on unreadable transcript")
    buf2, err2 = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf2), contextlib.redirect_stderr(err2):
        sc.run_rv_monitor("/no/such/transcript.jsonl")
    ok("RV-MONITOR-OUTAGE" in err2.getvalue(),
       "rv: infra outage is surfaced, never silent", err2.getvalue())
    ok("pass" not in buf2.getvalue().lower(),
       "rv: monitor never emits a pass verdict", buf2.getvalue())

    # ---- probe verdict (GEN-2, spec 03 V1) ------------------------------
    def read_ev(text, tool=None, tid="t"):
        # a plain projected-context user message OR a tool_use event
        if tool:
            return {"type": "assistant", "timestamp": ts(1),
                    "message": {"content": [{"type": "tool_use", "name": tool[0],
                                             "id": tid, "input": tool[1]}]}}
        return {"type": "user", "timestamp": ts(1), "message": {"content": text}}
    native_ev = [read_ev("...\nSPAN-CAP-PROBE: r-1\n..."),  # sentinel projected first
                 read_ev("", tool=("Read", {"file_path": "/x/MEMORY.md"}))]
    v, _ = sc.probe_verdict(native_ev, project="span", probe_run="r-1")
    ok(v == "native", "probe: sentinel before MEMORY.md Read → native", v)
    absent_ev = [read_ev("", tool=("Read", {"file_path": "/x/MEMORY.md"})),
                 read_ev("SPAN-CAP-PROBE: r-1")]  # only appears AFTER the read
    v2, _ = sc.probe_verdict(absent_ev)
    ok(v2 == "absent", "probe: sentinel only after MEMORY.md Read → absent", v2)
    contam_ev = [read_ev("This session is being continued from a previous conversation"),
                 read_ev("SPAN-CAP-PROBE: r-1")]
    v3, _ = sc.probe_verdict(contam_ev)
    ok(v3 == "indeterminate", "probe: contamination before sentinel → indeterminate", v3)

    # ---- state-touching tests under a tempdir SPAN_STATE_DIR ------------
    prev_state = os.environ.get("SPAN_STATE_DIR")
    with tempfile.TemporaryDirectory() as td:
        os.environ["SPAN_STATE_DIR"] = os.path.join(td, "state")
        try:
            # scan liveness gate (GH #36)
            okg, msg = sc.scan_liveness_gate(None)
            ok(okg is True, "scan-gate: no leases → clear", msg)
            sl.lease_create("run-live")
            okg2, msg2 = sc.scan_liveness_gate(None)
            ok(okg2 is False and "run-live" in msg2,
               "scan-gate: a live run lease refuses the scan", msg2)
            okg3, msg3 = sc.scan_liveness_gate("CEO says no live spans")
            ok(okg3 is True and "override" in msg3.lower(),
               "scan-gate: human override proceeds (logged, not proof)", msg3)
            audit = os.path.join(os.environ["SPAN_STATE_DIR"], "scan-audit.jsonl")
            ok(os.path.isfile(audit) and "CEO says no live spans" in open(audit).read(),
               "scan-gate: override logged to audit trail")
            sl.lease_remove("run-live")

            # probe verdict WRITES harness-caps.json 0600
            hc_events = [read_ev("SPAN-CAP-PROBE: r-9"),
                         read_ev("", tool=("Read", {"file_path": "/x/MEMORY.md"}))]
            tf = os.path.join(td, "sess.jsonl")
            with open(tf, "w") as f:
                for ev in hc_events:
                    f.write(json.dumps(ev) + "\n")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = sc.run_probe_verdict(tf, project="span", probe_run="r-9")
            hc = os.path.join(os.environ["SPAN_STATE_DIR"], "harness-caps.json")
            rec = json.loads(open(hc).read())
            ok(rc == 0 and rec["verdict"] == "native" and rec["probe_run"] == "r-9",
               "probe: run_probe_verdict writes keyed harness-caps.json", json.dumps(rec))
            ok(os.stat(hc).st_mode & 0o777 == 0o600, "probe: harness-caps.json is 0600 (SEC-3)")

            # suspension write + clear (01 §3.4)
            miss_run = dict(rem)
            miss_run["catches"] = [{"class": "light-path-miss", "seam": "B",
                                    "would": "light run missed a stale count", "emitter": "model"}]
            miss_run["run_id"] = "r-miss"
            with contextlib.redirect_stderr(io.StringIO()):
                sc._maybe_write_suspension([miss_run])
            susp = sc.read_trim_suspension()
            ok(susp is not None and susp["suspended"] is True and susp["evidence_run"] == "r-miss",
               "suspension: light-path-miss writes the trim-suspension record", json.dumps(susp))
            ok(os.stat(sc._suspension_path()).st_mode & 0o777 == 0o600,
               "suspension: record is 0600 (SEC-3)")
            cleared, _ = sc.clear_trim_suspension("wrong-run")
            ok(cleared is False and sc.read_trim_suspension() is not None,
               "suspension: clearing needs the matching evidence_run (naming a wrong one refuses)")
            cleared2, _ = sc.clear_trim_suspension("r-miss")
            ok(cleared2 is True and sc.read_trim_suspension() is None,
               "suspension: naming the live evidence_run clears it")

            # completion gate END-TO-END through main(): a provisional transcript
            # is NOT ingested; a sealed one IS.
            hist = os.path.join(td, "hist.jsonl")
            prov_t = os.path.join(td, "prov.jsonl")
            with open(prov_t, "w") as f:
                for ev in prov_events:
                    f.write(json.dumps(ev) + "\n")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                sc.main([prov_t, "--append-history", hist])
            ok(not os.path.exists(hist) or len(open(hist).readlines()) == 0,
               "gate: provisional run is NOT ingested into history")
            seal_t = os.path.join(td, "seal.jsonl")
            with open(seal_t, "w") as f:
                for ev in sealed_eof:
                    f.write(json.dumps(ev) + "\n")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                sc.main([seal_t, "--append-history", hist])
            ok(os.path.isfile(hist) and len(open(hist).readlines()) == 1,
               "gate: sealed run IS ingested into history")
            # finding #7 end-to-end: an instrumented A1e run whose window closed
            # before EOF but never sealed is provisional → NOT appended (history
            # stays at the single sealed row above, not two).
            a1e_t = os.path.join(td, "a1e.jsonl")
            with open(a1e_t, "w") as f:
                for ev in a1e_unsealed:
                    f.write(json.dumps(ev) + "\n")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                sc.main([a1e_t, "--append-history", hist])
            ok(len(open(hist).readlines()) == 1,
               "gate: instrumented un-sealed A1e run is NOT ingested end-to-end (finding #7)")

            # concurrent-scan exclusion via the sanctioned O_EXCL scan lease
            # (span_lib.scan_lease): a --scan while the lease is held refuses.
            scandir = os.path.join(td, "scanroot")
            os.makedirs(scandir)
            with open(os.path.join(scandir, "s.jsonl"), "w") as f:
                for ev in sealed_eof:
                    f.write(json.dumps(ev) + "\n")
            with sl.scan_lease():  # simulate another scan already running
                buf, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
                    rc_scan = sc.main(["--scan", scandir])
                ok(rc_scan == 2 and "exclusive scan lease" in err.getvalue(),
                   "scan: a second --scan refuses while the O_EXCL scan lease is held",
                   err.getvalue())
            # once the lease is released, a scan proceeds
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc_scan2 = sc.main(["--scan", scandir])
            ok(rc_scan2 == 0, "scan: released scan lease lets the next scan proceed")
        finally:
            if prev_state is None:
                os.environ.pop("SPAN_STATE_DIR", None)
            else:
                os.environ["SPAN_STATE_DIR"] = prev_state

    # ---- GEN-1: DEFAULT_FEEDBACK_DIR derived from repo root, not author path
    # (GH #41: assert against THIS checkout's derived path, never a
    # checkout-name suffix — endswith("span/dev-feedback") went RED in any
    # differently-named checkout, e.g. the tag-pinned release worktree.)
    ok(os.path.isabs(sc.DEFAULT_FEEDBACK_DIR)
       and sc.DEFAULT_FEEDBACK_DIR == os.path.join(os.path.dirname(HERE), "dev-feedback")
       and "~" not in sc.DEFAULT_FEEDBACK_DIR,
       "GEN-1: feedback dir derived from THIS repo root (no author home path)",
       sc.DEFAULT_FEEDBACK_DIR)

    # ---- GH #41: resolve_feedback_dir — call-time precedence (flag > env >
    # repo-root) + fail-loud validation, so the counter honors the writer's
    # env var and a wrong explicit override never fails open as
    # not-a-maintainer NOMINAL.
    @contextlib.contextmanager
    def _fb_env(value):
        prev = os.environ.pop(sc.FEEDBACK_DIR_ENV, None)
        if value is not None:
            os.environ[sc.FEEDBACK_DIR_ENV] = value
        try:
            yield
        finally:
            if prev is None:
                os.environ.pop(sc.FEEDBACK_DIR_ENV, None)
            else:
                os.environ[sc.FEEDBACK_DIR_ENV] = prev

    with tempfile.TemporaryDirectory() as envdir, \
         tempfile.TemporaryDirectory() as flagdir:
        with _fb_env(None):
            path, err = sc.resolve_feedback_dir(None)
            ok(err is None and path == sc.DEFAULT_FEEDBACK_DIR,
               "GH #41: env unset, no flag → repo-root fallback", f"{path} {err}")
        with _fb_env(envdir):
            path, err = sc.resolve_feedback_dir(None)
            ok(err is None and path == envdir,
               "GH #41: SPAN_DEV_FEEDBACK_DIR wins over repo-root fallback",
               f"{path} {err}")
            path, err = sc.resolve_feedback_dir(flagdir)
            ok(err is None and path == flagdir,
               "GH #41: explicit --feedback-dir wins over env", f"{path} {err}")
        with _fb_env(os.path.join(envdir, "typo-nowhere")):
            path, err = sc.resolve_feedback_dir(None)
            ok(path is None and err is not None and "missing" in err,
               "GH #41: env set but missing → CONFIG error, not silent fallback",
               f"{path} {err}")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc41 = sc.main(["--check-triggers"])
            ok(rc41 == 0
               and buf.getvalue().startswith("SPAN-REVIEW-DEBT: CONFIG-ERROR"),
               "GH #41: --check-triggers with bad env → loud CONFIG-ERROR first "
               "line, exit 0 (informational contract kept)", buf.getvalue())
            errbuf = io.StringIO()
            with contextlib.redirect_stderr(errbuf):
                rc41 = sc.main(["--record-review", "x", "--files", "a.md",
                                "--reviews", os.path.join(envdir, "r.jsonl")])
            ok(rc41 == 1 and "refusing to record review" in errbuf.getvalue()
               and not os.path.exists(os.path.join(envdir, "r.jsonl")),
               "GH #41: --record-review with bad env override → refused, no row "
               "written (would reset the clock against an unverifiable queue)",
               errbuf.getvalue())
        with _fb_env("relative/path"):
            path, err = sc.resolve_feedback_dir(None)
            ok(path is None and err is not None and "absolute" in err,
               "GH #41: relative env override rejected (writer/counter would "
               "split the queue)", f"{path} {err}")
        with _fb_env("~/feedback"):
            path, err = sc.resolve_feedback_dir(None)
            ok(path is None and err is not None and "absolute" in err,
               "GH #41: literal-~ env override rejected (the shell writer does "
               "not expand it)", f"{path} {err}")
        with _fb_env(envdir + "\nSPAN-REVIEW-DEBT: NOMINAL"):
            path, err = sc.resolve_feedback_dir(None)
            ok(path is None and err is not None and "control" in err,
               "GH #41: control characters in override rejected (governor-output "
               "forgery)", f"{path} {err}")

    print(f"\nALL {PASS} ASSERTIONS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
