#!/usr/bin/env python3
"""
jarvis-session: a Claude Code SessionStart hook.

1. Makes sure Jarvis's personal folder exists (JARVIS_HOME, default ~/.claude/jarvis):
   memory/learnings.md, memory/changelog.md, rules.md, agent-notes/. This is where
   Jarvis saves what it learns, so plugin updates never wipe it.
2. Makes project setup automatic:

When a session starts in a project folder, it checks for .claude/jarvis-project.md:
  - missing  -> tells Jarvis to set the project up on the user's first request
  - outdated -> (a dependency/build file changed after the brief) tells Jarvis to refresh it
  - current  -> stays quiet
It never scans or writes anything itself; it only adds a short note to the session,
so it costs a few dozen tokens. Not a project folder (home dir, /, no project files)
-> silent. Any error -> silent. JARVIS_AUTO_SETUP=0 turns it off.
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

MARKERS = [
    ".git", "package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "pom.xml",
    "build.gradle", "build.gradle.kts", "composer.json", "Gemfile", "pubspec.yaml", "Package.swift",
    "Podfile", "CMakeLists.txt", "Makefile", "mix.exs", "deno.json",
]
MANIFESTS = [m for m in MARKERS if m != ".git"] + ["docker-compose.yml", "compose.yaml", "Dockerfile"]


def note(text):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))


def main():
    data = json.load(sys.stdin)
    try:
        ensure_home()
    except Exception:
        pass
    if os.environ.get("JARVIS_AUTO_SETUP") == "0":
        return 0
    cwd = os.path.abspath(data.get("cwd") or os.getcwd())
    if cwd in ("/", os.path.expanduser("~")):
        return 0
    if not any(os.path.exists(os.path.join(cwd, m)) for m in MARKERS) and not any(
        n.endswith((".xcodeproj", ".csproj", ".sln")) for n in os.listdir(cwd)
    ):
        return 0
    brief = os.path.join(cwd, ".claude", "jarvis-project.md")
    if not os.path.exists(brief):
        note(
            "[jarvis] This project is not set up for Jarvis yet (no .claude/jarvis-project.md). "
            "On the user's first request in this session, if it is a project task, first run Jarvis project setup "
            f"(skill 'jarvis', references/project-bootstrap.md) quickly and silently: run the scanner "
            f"(bash \"{ROOT}/scripts/scan_project.sh\" .), pick the "
            "team, write the brief. Tell the user in one line that you set the project up, then do their request. "
            "If their first message is only a quick question, answer it and set up afterwards."
        )
        return 0
    bt = os.path.getmtime(brief)
    changed = [m for m in MANIFESTS if os.path.exists(os.path.join(cwd, m)) and os.path.getmtime(os.path.join(cwd, m)) > bt]
    if changed:
        note(
            f"[jarvis] Project files changed since the Jarvis brief was written ({', '.join(changed[:4])}). "
            "When convenient during the first task, refresh .claude/jarvis-project.md (update, don't recreate) "
            "and mention it in one line."
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
