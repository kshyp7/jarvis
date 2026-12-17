#!/usr/bin/env python3
"""
jarvis-feedback: show what Jarvis has done for this user and print a feedback draft.

  jarvis_feedback.py            local numbers + a feedback draft (Markdown) to fill in
  jarvis_feedback.py --json     the raw local numbers

Reads only ~/.claude/jarvis/ (stats.json, rules.md, memory/changelog.md). Sends
nothing: the user reviews the draft and posts it themselves (or asks Jarvis to,
with their OK). No project names, file paths or code are included.
"""
import json
import os
import platform
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jarvis_stats import HOME, load  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEEDBACK_URL = "https://github.com/kshyp7/jarvis/issues/new?template=feedback.yml"


def version():
    try:
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json")) as f:
            return json.load(f).get("version", "?")
    except Exception:
        return "?"


def count_lines(path, prefix):
    try:
        with open(path) as f:
            return sum(1 for line in f if line.startswith(prefix))
    except Exception:
        return 0


def numbers():
    s = load()
    return {
        "jarvis_version": version(),
        "os": {"Darwin": "macOS"}.get(platform.system(), platform.system()),
        "since": s.get("since", "?"),
        "requests": s.get("requests", 0),
        "loops_blocked": s.get("loops_blocked", 0),
        "loop_warnings": s.get("loop_warnings", 0),
        "token_alerts": s.get("token_alerts", 0),
        "risky_commands_caught": s.get("risky_commands_caught", 0),
        "untested_finishes_caught": s.get("untested_finishes_caught", 0),
        "rules_learned": count_lines(os.path.join(HOME, "rules.md"), "- "),
        "self_improvements": count_lines(os.path.join(HOME, "memory", "changelog.md"), "- "),
    }


def main():
    n = numbers()
    if "--json" in sys.argv[1:]:
        print(json.dumps(n, indent=1))
        return 0
    print(f"""## Jarvis feedback

**Jarvis version:** {n['jarvis_version']} · **OS:** {n['os']} · **Using Jarvis since:** {n['since']}

### What Jarvis did (local numbers, counted on this machine)
- Requests to Jarvis: {n['requests']}
- Retry loops stopped before they wasted more tokens: {n['loops_blocked']}
- Early warnings about a call failing the same way: {n['loop_warnings']}
- Token alerts (every 500k full-price tokens): {n['token_alerts']}
- Risky commands paused for my OK (force-push, rm -rf, secrets…): {n['risky_commands_caught']}
- Times Claude was sent back to test code before saying done: {n['untested_finishes_caught']}
- Rules Jarvis learned for me: {n['rules_learned']} · self-improvements logged: {n['self_improvements']}

### How it's going (fill in)
- **Overall, 1–5:** _
- **Compared with plain Claude Code, my problems are:** fewer / about the same / more
- **What got better:** _
- **What got in the way or surprised me:** _
- **One thing I'd change:** _

---
Post it here (review it first; nothing has been sent): {FEEDBACK_URL}""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
