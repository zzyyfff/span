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
# ~/.claude/skills/span/state/<cwd-slug>.json and updated per completed step.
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

STATE_DIR="${SPAN_STATE_DIR:-$HOME/.claude/skills/span/state}"
[ -d "$STATE_DIR" ] || exit 0

INPUT=$(cat 2>/dev/null || true)

PYTHON_CMD=$(command -v python3 || command -v python || true)
[ -z "$PYTHON_CMD" ] && exit 0   # no python -> fail open, never wedge

# NOTE: the hook payload travels via env var, NOT stdin — `python -` consumes
# stdin for the program text (the heredoc), so piping the payload would be
# silently lost and the gate would always fail open.
SPAN_HOOK_INPUT="$INPUT" "$PYTHON_CMD" - "$STATE_DIR" <<'PYEOF'
import json, os, subprocess, sys, time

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
