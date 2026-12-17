#!/usr/bin/env python3
"""
jarvis-stats: small local counters that show whether Jarvis is helping.

Stored in ~/.claude/jarvis/stats.json (JARVIS_HOME). Never sent anywhere: the user
reads them with `jarvis feedback` and decides what, if anything, to share.

Counters:
  since              first day counted
  requests           messages addressed to Jarvis
  loop_warnings      times the guard warned about a call failing the same way
  loops_blocked      times the guard stopped a call that kept failing (wasted retries saved)
  token_alerts       500k-token alerts given
  risky_commands_caught     risky commands paused for the user's OK (jarvis_safety.py)
  untested_finishes_caught  times Claude was sent back to test edited code (jarvis_verify.py)
  feedback_asked     whether Jarvis has already asked for feedback once
"""
import json
import os
import time

HOME = os.path.expanduser(os.environ.get("JARVIS_HOME", "~/.claude/jarvis"))
PATH = os.path.join(HOME, "stats.json")


def load():
    try:
        with open(PATH) as f:
            s = json.load(f)
        if isinstance(s, dict):
            return s
    except Exception:
        pass
    return {"since": time.strftime("%Y-%m-%d")}


def save(s):
    os.makedirs(HOME, exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, PATH)


def bump(name, n=1):
    """Add n to a counter; returns the new stats. Never raises."""
    try:
        s = load()
        s[name] = s.get(name, 0) + n
        save(s)
        return s
    except Exception:
        return {}
