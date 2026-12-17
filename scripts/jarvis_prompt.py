#!/usr/bin/env python3
"""
jarvis-prompt: a Claude Code UserPromptSubmit hook that makes "jarvis ..." reliable.

Skills normally load only when the model decides a message matches. When the user's
message addresses Jarvis by name, this hook adds one short line telling Claude to use
the Jarvis skill, so "jarvis fix the login page" works every time. Costs ~40 tokens,
only on messages that mention Jarvis. Any error -> silent.
"""
import json
import re
import sys


def main():
    data = json.load(sys.stdin)
    prompt = data.get("prompt") or ""
    if re.search(r"(?<![\w/-])jarvis\b", prompt, re.I):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": "[jarvis] The user is talking to Jarvis. Use the jarvis skill (load it now if it "
                                 "isn't loaded) and follow its operating loop for this request.",
        }}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
