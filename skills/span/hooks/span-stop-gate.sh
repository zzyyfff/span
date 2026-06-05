#!/bin/bash
# span-stop-gate.sh — Stop hook: blocks session closure while a /span-start
# handoff is in progress (steps 3-5 incomplete). Registered in
# ~/.claude/settings.json under hooks.Stop.
#
# Contract (Claude Code Stop hook):
#   stdin:  JSON {session_id, stop_hook_active, cwd, ...}
#   stdout: {"decision":"block","reason":"..."} to block; nothing to allow
#   exit 0 always (a misbehaving gate must never wedge the session)
#
# State files are written by /span-start (step 0) at
# ~/.claude/span-state/<cwd-slug>.json (OUTSIDE the skill dir — symlink installs
# leaked runtime state into the repo working tree) and updated per completed step.
#
# Turn-end tolerance: the harness fires Stop at EVERY assistant-turn end, not
# just session close (dogfood #1 discovery). The gate therefore allows turn
# ends while the handoff is actively progressing — last_progress within
# SPAN_GATE_GRACE_S (default 30 min, clamped 0-7200; 0 = strict always-block) —
# and blocks only once an incomplete handoff has gone quiet longer than that.
# Covers mid-handoff conversation and the step-5 question to the user.
#
# HONEST LIMITS (codex review, 0.2.0): (a) within the grace window the harness
# cannot distinguish a turn end from a real /clear or session close, so the
# gate FAILS OPEN for genuine closures during active progress — it narrows the
# abandonment window, it does not eliminate it. (b) last_progress and step
# marks are written by the agent and unverifiable here — a dishonest mark
# extends grace or releases the gate. Honest marking is the contract (same
# posture as the self-reconstructed action ledger); contributor-side ledger
# aggregation is the check for gaming patterns.
#
# Escape hatches (defense against a permanently-blocked session):
#   - EXIT_WITHOUT_HANDOFF=1 in the environment (user-set only) -> allow
#   - state file older than 48h -> abandoned handoff (crashed/dead session),
#     removed, allow. An ACTIVE blocked session can never trip this: every
#     block updates the file's mtime. This is not an agent-reachable override.
# There is deliberately NO retry-N-times bypass: per the design contract the
# gate blocks until steps 3-5 complete, and only the user overrides.

set -u

# User override — never block when the user explicitly opted out.
if [ "${EXIT_WITHOUT_HANDOFF:-0}" = "1" ]; then
  exit 0
fi

STATE_DIR="${SPAN_STATE_DIR:-$HOME/.claude/span-state}"
[ -d "$STATE_DIR" ] || exit 0

INPUT=$(cat 2>/dev/null || true)

PYTHON_CMD=$(command -v python3 || command -v python || true)
[ -z "$PYTHON_CMD" ] && exit 0   # no python -> fail open, never wedge

# NOTE: the hook payload travels via env var, NOT stdin — `python -` consumes
# stdin for the program text (the heredoc), so piping the payload would be
# silently lost and the gate would always fail open.
SPAN_HOOK_INPUT="$INPUT" SPAN_GATE_GRACE_S="${SPAN_GATE_GRACE_S:-1800}" \
  "$PYTHON_CMD" - "$STATE_DIR" <<'PYEOF'
import datetime, json, os, subprocess, sys, time

state_dir = sys.argv[1]

try:
    payload = json.loads(os.environ.get("SPAN_HOOK_INPUT", ""))
except Exception:
    sys.exit(0)

cwd = payload.get("cwd") or os.getcwd()

# Resolve the same key /span-start used: git toplevel if available, else cwd.
try:
    top = subprocess.run(
        ["git", "-C", cwd, "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, timeout=5,
    ).stdout.strip() or cwd
except Exception:
    top = cwd

slug = top.replace("/", "-")
state_path = os.path.join(state_dir, f"{slug}.json")
if not os.path.exists(state_path):
    # Legacy-path compatibility (pre-0.2.0 builds wrote state inside the skill
    # dir): honor an in-flight handoff started by the old build rather than
    # silently failing open across an upgrade.
    legacy = os.path.join(
        os.path.expanduser("~/.claude/skills/span/state"), f"{slug}.json")
    if os.path.exists(legacy):
        state_path = legacy
    else:
        sys.exit(0)

try:
    with open(state_path) as f:
        state = json.load(f)
except Exception:
    # Unreadable state: remove and fail open rather than wedge the session.
    try:
        os.remove(state_path)
    except OSError:
        pass
    sys.exit(0)

# Stale state (abandoned handoff): ignore + clean after 48h.
MAX_AGE_S = 48 * 3600
try:
    age = time.time() - os.path.getmtime(state_path)
except OSError:
    age = 0
if age > MAX_AGE_S:
    try:
        os.remove(state_path)
    except OSError:
        pass
    sys.exit(0)

done = set(state.get("steps_complete", []))
required = {3, 4, 5}
if required <= done:
    # Handoff complete — release the gate and clean up.
    try:
        os.remove(state_path)
    except OSError:
        pass
    sys.exit(0)

# Turn-end tolerance: the harness fires Stop at every assistant-turn end. While
# the handoff is actively progressing (last step completion within the grace
# window), allow the turn to end — this covers conversation between steps and
# the step-5 question to the user. blocked_count writes never touch
# last_progress, so blocking cannot extend its own grace.
try:
    grace_s = int(os.environ.get("SPAN_GATE_GRACE_S", "1800"))
except ValueError:
    grace_s = 1800
# Clamp: negative would block mid-handoff conversation (use 0 explicitly for
# strict always-block); huge values would disable enforcement via a stale
# shell export. Cap at 2h.
grace_s = max(0, min(grace_s, 7200))
last_progress = state.get("last_progress") or state.get("started")
if last_progress:
    try:
        ts = datetime.datetime.strptime(last_progress, "%Y-%m-%dT%H:%M:%SZ")
        ts = ts.replace(tzinfo=datetime.timezone.utc)
        quiet = (datetime.datetime.now(datetime.timezone.utc) - ts).total_seconds()
        if 0 <= quiet < grace_s:
            sys.exit(0)
    except ValueError:
        pass  # unparseable timestamp -> fall through to blocking (fail closed)

blocked = int(state.get("blocked_count", 0))
state["blocked_count"] = blocked + 1
# Atomic write: never leave a half-written state file for a concurrent hook.
try:
    tmp = state_path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, state_path)
except OSError:
    pass

missing = sorted(required - done)
escalation = (
    " You have been blocked repeatedly: STOP retrying — either complete the "
    "steps now, or tell the user the handoff cannot be completed and ask them "
    "to set EXIT_WITHOUT_HANDOFF=1 (only the user may override)."
    if blocked >= 2 else ""
)
print(json.dumps({
    "decision": "block",
    "reason": (
        f"span handoff in progress (started {state.get('started', 'unknown')}, "
        f"project {top}): /span-start steps {missing} are incomplete. Finish the "
        f"dual-seam audit, debrief+ledger, and finalize (steps 3-5), marking each "
        f"complete in the state file.{escalation}"
    ),
}))
sys.exit(0)
PYEOF

exit 0
