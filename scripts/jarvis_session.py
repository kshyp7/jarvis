#!/usr/bin/env python3
"""
jarvis-session: a Claude Code SessionStart hook.

Makes sure Jarvis's personal folder exists (JARVIS_HOME, default ~/.claude/jarvis):
memory/learnings.md, memory/changelog.md, rules.md, agent-notes/. This is where
Jarvis saves what it learns, so plugin updates never wipe it.

It adds nothing to the session and never touches the project. Project setup is
offered only when the user talks to Jarvis (see jarvis_prompt.py). Any error -> silent.
"""
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser(os.environ.get("JARVIS_HOME", "~/.claude/jarvis"))

RULES_SEED = """# My Jarvis rules

Rules Jarvis has learned for this person. They override the defaults in the Jarvis skill.
Jarvis adds to this file itself (and logs each change in memory/changelog.md). You can edit it too.
"""
CHANGELOG_SEED = """# My Jarvis changelog

Every change Jarvis makes to itself is logged here. Format: `- YYYY-MM-DD | file | change | why`
"""


def ensure_home():
    for d in ("memory", "agent-notes"):
        os.makedirs(os.path.join(HOME, d), exist_ok=True)
    learn = os.path.join(HOME, "memory", "learnings.md")
    if not os.path.exists(learn):
        shutil.copy(os.path.join(ROOT, "templates", "memory-seed", "learnings.md"), learn)
    for rel, text in (("rules.md", RULES_SEED), (os.path.join("memory", "changelog.md"), CHANGELOG_SEED)):
        f = os.path.join(HOME, rel)
        if not os.path.exists(f):
            with open(f, "w") as fh:
                fh.write(text)

def main():
    try:
        json.load(sys.stdin)
    except Exception:
        pass
    ensure_home()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
