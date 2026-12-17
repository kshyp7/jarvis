#!/usr/bin/env python3
"""
jarvis-verify: a Claude Code Stop hook — "did you test it?"

When Claude is about to finish a reply, it checks what the loop guard recorded for
this session: if a code file was edited and no test, build, lint or type-check
command ran after the last edit, Claude is sent back ONCE with a short reminder to
run them, or to say plainly why it can't. It never fires twice in a row
(stop_hook_active), never for docs/config-only edits, and stays silent on any error.

JARVIS_VERIFY_CHECK=0 turns it off.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    if os.environ.get("JARVIS_VERIFY_CHECK") == "0" or os.environ.get("JARVIS_GUARD_OFF") == "1":
        return 0
    data = json.load(sys.stdin)
    from jarvis_guard import STATE_DIR, load, save
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(data.get("session_id", "default")))[:80]
    path = os.path.join(STATE_DIR, session + ".json")
    if not os.path.exists(path):
        return 0
    state = load(path)
    edited = state.get("edited_code")
    untested = edited and not state.get("verified")
    # Each turn starts clean, whatever happens below.
    state.pop("edited_code", None)
    state.pop("verified", None)
    save(path, state)
    if not untested or data.get("stop_hook_active"):
        return 0
    from jarvis_stats import bump
    bump("untested_finishes_caught")
    print(json.dumps({
        "decision": "block",
        "reason": (
            f"[jarvis] You changed code ({edited}) but ran no test, build, lint or type check after it. "
            "Run the quickest check that proves the change works (the project's tests for that area, or a "
            "build/compile), then finish. If nothing can be run here, don't run anything: finish your reply and "
            "tell the user plainly what is unverified and how they can check it."
        ),
    }))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
