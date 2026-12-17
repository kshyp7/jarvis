#!/usr/bin/env python3
"""
jarvis-guard: a Claude Code hook that watches for runaway loops and token burn.

Install as two hooks (install.sh --with-hook does this):
  PreToolUse  -> jarvis_guard.py pre    (counts calls; BLOCKS a call repeated too often)
  PostToolUse -> jarvis_guard.py post   (injects a WARNING into the model's context)

Detection (per session, within a sliding window of recent calls):
  - Same tool + identical input repeated >= REPEAT_WARN  -> warning
  - Same tool + identical input repeated >= REPEAT_BLOCK -> call blocked (exit 2)
  - Total tool calls hits SOFT, then every SOFT_STEP after -> warning

Env overrides: JARVIS_GUARD_REPEAT_WARN (3), JARVIS_GUARD_REPEAT_BLOCK (5),
JARVIS_GUARD_WINDOW (40), JARVIS_GUARD_SOFT (150), JARVIS_GUARD_SOFT_STEP (50),
JARVIS_GUARD_IGNORE (regex of tool names to skip), JARVIS_GUARD_OFF=1 to disable.

Real token watch (post mode, every TOKEN_EVERY calls): reads the session transcript
Claude Code writes, sums "fresh" tokens (input + cache writes + output, deduplicated
per reply), and warns each time the session crosses another JARVIS_TOKEN_STEP
(default 500000). Full breakdown: jarvis_tokens.py report.

The guard never approves anything: it only warns or denies, so it cannot weaken
the user's permission settings. Any internal error -> exit 0 (fail open, silent).
"""
import hashlib
import json
import os
import re
import sys
import time

STATE_DIR = os.path.expanduser(os.environ.get("JARVIS_GUARD_DIR", "~/.claude/jarvis/guard"))
REPEAT_WARN = int(os.environ.get("JARVIS_GUARD_REPEAT_WARN", "3"))
REPEAT_BLOCK = int(os.environ.get("JARVIS_GUARD_REPEAT_BLOCK", "5"))
WINDOW = int(os.environ.get("JARVIS_GUARD_WINDOW", "40"))
SOFT = int(os.environ.get("JARVIS_GUARD_SOFT", "150"))
SOFT_STEP = int(os.environ.get("JARVIS_GUARD_SOFT_STEP", "50"))
IGNORE = os.environ.get(
    "JARVIS_GUARD_IGNORE",
    r"update_plan|wrap_up|TodoWrite|Task(Create|Update|List|Get)|ScheduleWakeup|AskUserQuestion",
)
PRUNE_AFTER = 3 * 24 * 3600
TOKEN_STEP = int(os.environ.get("JARVIS_TOKEN_STEP", "500000"))
TOKEN_EVERY = int(os.environ.get("JARVIS_TOKEN_EVERY", "5"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return {"total": 0, "recent": [], "last_soft": 0}


def save(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f)
    os.replace(tmp, path)


def prune():
    now = time.time()
    try:
        for name in os.listdir(STATE_DIR):
            p = os.path.join(STATE_DIR, name)
            if now - os.path.getmtime(p) > PRUNE_AFTER:
                os.remove(p)
    except Exception:
        pass


def call_key(tool, tool_input):
    blob = json.dumps({"t": tool, "i": tool_input}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def main():
    if os.environ.get("JARVIS_GUARD_OFF") == "1":
        return 0
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    if not tool or re.search(IGNORE, tool):
        return 0
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(data.get("session_id", "default")))[:80]
    os.makedirs(STATE_DIR, exist_ok=True)
    path = os.path.join(STATE_DIR, session + ".json")
    state = load(path)
    key = call_key(tool, data.get("tool_input", {}))

    if mode == "pre":
        state["total"] += 1
        state["recent"] = (state["recent"] + [key])[-WINDOW:]
        repeats = state["recent"].count(key)
        save(path, state)
        if state["total"] % 25 == 1:
            prune()
        if repeats >= REPEAT_BLOCK:
            sys.stderr.write(
                f"[jarvis-guard] BLOCKED: this exact {tool} call has run {repeats} times in the last "
                f"{WINDOW} tool calls. You are looping. Stop retrying. Summarise what you tried and "
                f"learned, change strategy, or ask the user. Do not work around this guard.\n"
            )
            return 2
        return 0

    # post: warnings go into the model's context, never block
    repeats = state["recent"].count(key)
    msgs = []
    if REPEAT_WARN <= repeats < REPEAT_BLOCK:
        msgs.append(
            f"[jarvis-guard] Warning: identical {tool} call repeated {repeats}x recently. "
            f"Loop rule: same approach failed twice -> change approach; at {REPEAT_BLOCK} repeats it will be blocked."
        )
    total = state["total"]
    if total >= SOFT and (total - SOFT) % SOFT_STEP == 0:
        msgs.append(
            f"[jarvis-guard] Token check: {total} tool calls this session. Pause: is each step still moving "
            f"the result? If not, summarise progress and ask the user before continuing."
        )
    tpath = data.get("transcript_path")
    if TOKEN_STEP > 0 and tpath and os.path.exists(tpath) and total % TOKEN_EVERY == 0:
        from jarvis_tokens import usage_entries, fresh
        ids = state.setdefault("tok_ids", {})
        off = state.get("tok_off", 0)
        if off > os.path.getsize(tpath):
            off, ids = 0, {}
            state["tok_ids"] = ids
        for mid, u, _model, _side, end in usage_entries(tpath, off):
            ids[str(mid)] = fresh(u)
            off = end
        state["tok_off"] = off
        used = sum(ids.values())
        level = used // TOKEN_STEP
        if level > state.get("tok_level", 0):
            state["tok_level"] = level
            msgs.append(
                f"[jarvis-guard] Token watch: this session has used about {used:,} full-price tokens "
                f"(input + cache writes + output). Tell the user this number in one line, say what is left "
                f"to do, and keep going only if each step still moves the result. For a breakdown run: "
                f"python3 {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jarvis_tokens.py')} report"
            )
        save(path, state)
    if msgs:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": " ".join(msgs)}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
