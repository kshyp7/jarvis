#!/usr/bin/env python3
"""
jarvis-guard: a Claude Code hook that catches real loops and reports token burn.

Wired in hooks/hooks.json as:
  PreToolUse          -> jarvis_guard.py pre    (BLOCKS a call that keeps failing the same way)
  PostToolUse         -> jarvis_guard.py post   (a call succeeded; token watch)
  PostToolUseFailure  -> jarvis_guard.py fail   (a call failed; counts it, may warn)

Only FAILED calls count. Running the same command again and again is normal
(npm test after each edit, git status, screenshots, re-reading a file) and is never
blocked while it succeeds. A loop is the same call failing repeatedly with nothing
changed in between:
  - identical call (same tool + same input) failed >= FAIL_WARN times  -> warning
  - identical call failed >= FAIL_BLOCK times                          -> next try is blocked
  - a successful file edit (Edit/Write/MultiEdit/NotebookEdit) clears the failure counts,
    because retrying after a change is a new attempt, not a loop.

Env overrides: JARVIS_GUARD_REPEAT_WARN (2), JARVIS_GUARD_REPEAT_BLOCK (4),
JARVIS_GUARD_WINDOW (40 failures remembered), JARVIS_GUARD_IGNORE (regex of tool
names to skip), JARVIS_GUARD_OFF=1 to disable.

Real token watch (post mode, every TOKEN_EVERY successful calls): reads the session
transcript Claude Code writes, sums "fresh" tokens (input + cache writes + output,
deduplicated per reply), and tells Jarvis each time the session crosses another
JARVIS_TOKEN_STEP (default 500000; 0 turns it off). Full breakdown: jarvis_tokens.py report.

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
FAIL_WARN = int(os.environ.get("JARVIS_GUARD_REPEAT_WARN", "2"))
FAIL_BLOCK = int(os.environ.get("JARVIS_GUARD_REPEAT_BLOCK", "4"))
WINDOW = int(os.environ.get("JARVIS_GUARD_WINDOW", "40"))
IGNORE = os.environ.get(
    "JARVIS_GUARD_IGNORE",
    r"update_plan|wrap_up|TodoWrite|Task(Create|Update|List|Get)|ScheduleWakeup|AskUserQuestion",
)
EDIT_TOOLS = re.compile(r"^(Edit|Write|MultiEdit|NotebookEdit)$")
# For the "did you test it?" Stop check (jarvis_verify.py).
CODE_FILE = re.compile(
    r"\.(py|js|jsx|ts|tsx|mjs|cjs|vue|svelte|go|rs|java|kt|kts|swift|m|mm|rb|php|cs|c|cc|cpp|h|hpp|"
    r"dart|scala|ex|exs|erl|clj|lua|pl|sh|sql|ipynb)$", re.I)
VERIFY_CMD = re.compile(
    r"\b(test|tests|pytest|unittest|tox|nox|jest|vitest|mocha|karma|cypress|playwright|rspec|minitest|phpunit|pest|"
    r"build|lint|eslint|ruff|flake8|pylint|mypy|pyright|tsc|typecheck|type-check|check|clippy|vet|"
    r"xcodebuild|gradlew?|mvnw?|make|cmake|ctest|bazel|py_compile|compileall|analyze|dotnet|"
    r"detox|maestro|swiftlint|ktlint|detekt|xcrun\s+xctest)\b|\bfastlane\s+(?:scan|test|tests)\b"
    r"|\bnode\s+--check\b|\bphp\s+-l\b|\bbash\s+-n\b", re.I)
PRUNE_AFTER = 3 * 24 * 3600
TOKEN_STEP = int(os.environ.get("JARVIS_TOKEN_STEP", "500000"))
TOKEN_EVERY = int(os.environ.get("JARVIS_TOKEN_EVERY", "5"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def load(path):
    try:
        with open(path) as f:
            state = json.load(f)
        if isinstance(state.get("fails"), list):
            return state
    except Exception:
        pass
    return {"calls": 0, "fails": []}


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


def say(event, text):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))


def token_watch(state, tpath):
    """Return a message when the session crosses another TOKEN_STEP of fresh tokens."""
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
        from jarvis_stats import bump
        bump("token_alerts")
        report = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_tokens.py")
        return (
            f"[jarvis-guard] Token watch: this session has used about {used:,} full-price tokens "
            f"(input + cache writes + output). Mention this number to the user in one line at your next "
            f"natural stopping point, then carry on. For a breakdown: python3 \"{report}\" report"
        )
    return None


def track_verify(state, tool, tool_input, ok):
    """Remember whether this turn edited code and whether anything verified it."""
    if not isinstance(tool_input, dict):
        return
    if ok and EDIT_TOOLS.match(tool):
        path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        if CODE_FILE.search(path):
            state["edited_code"] = os.path.basename(path)
            state["verified"] = False
    elif tool == "Bash" and VERIFY_CMD.search(str(tool_input.get("command", ""))):
        state["verified"] = True  # a failing test run still counts: it was checked


def main():
    if os.environ.get("JARVIS_GUARD_OFF") == "1":
        return 0
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    if not tool or re.search(IGNORE, tool):
        return 0
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(data.get("session_id", "default")))[:80]
    path = os.path.join(STATE_DIR, session + ".json")
    key = call_key(tool, data.get("tool_input", {}))

    if mode == "pre":
        # Read-only fast path: no state file yet means nothing has failed yet.
        if not os.path.exists(path):
            return 0
        failed = load(path)["fails"].count(key)
        if failed >= FAIL_BLOCK:
            sys.stderr.write(
                f"[jarvis-guard] BLOCKED: this exact {tool} call has already failed {failed} times with "
                f"nothing changed in between. Retrying it again will fail the same way. Change the input, "
                f"fix the cause first, or tell the user what you tried and ask how to proceed.\n"
            )
            from jarvis_stats import bump
            bump("loops_blocked")
            return 2
        return 0

    os.makedirs(STATE_DIR, exist_ok=True)
    state = load(path)

    if mode == "fail":
        err = str(data.get("error", ""))
        if "[jarvis-guard]" in err or data.get("is_interrupt"):
            return 0  # our own block or a user interrupt is not a failure of the call
        state["fails"] = (state["fails"] + [key])[-WINDOW:]
        track_verify(state, tool, data.get("tool_input"), ok=False)
        save(path, state)
        failed = state["fails"].count(key)
        if FAIL_WARN <= failed < FAIL_BLOCK:
            from jarvis_stats import bump
            bump("loop_warnings")
            say("PostToolUseFailure",
                f"[jarvis-guard] This exact {tool} call has now failed {failed} times. Loop rule: don't retry it "
                f"unchanged. Find the cause or change approach; after {FAIL_BLOCK} identical failures it is blocked.")
        return 0

    # post: the call succeeded
    state["calls"] = state.get("calls", 0) + 1
    if key in state["fails"]:
        state["fails"] = [k for k in state["fails"] if k != key]
    if EDIT_TOOLS.match(tool):
        state["fails"] = []  # something changed: earlier failures are no longer a loop
    track_verify(state, tool, data.get("tool_input"), ok=True)
    if tool == "Bash" and state.get("safety_asked"):
        # The safety net asked about this command and it ran, so the user allowed it:
        # don't ask about the exact same command in the same folder again this session.
        from jarvis_safety import approval_key
        k = approval_key(str((data.get("tool_input") or {}).get("command", "")), data.get("cwd") or os.getcwd())
        if k in state["safety_asked"]:
            state["safety_asked"].remove(k)
            state["safety_ok"] = (state.get("safety_ok", []) + [k])[-50:]
    if state["calls"] % 25 == 1:
        prune()
    msg = None
    tpath = data.get("transcript_path")
    if TOKEN_STEP > 0 and tpath and os.path.exists(tpath) and state["calls"] % TOKEN_EVERY == 0:
        msg = token_watch(state, tpath)
    save(path, state)
    if msg:
        say("PostToolUse", msg)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
