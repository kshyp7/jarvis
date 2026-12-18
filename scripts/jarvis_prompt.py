#!/usr/bin/env python3
"""
jarvis-prompt: a Claude Code UserPromptSubmit hook that makes "jarvis ..." reliable.

Skills normally load only when the model decides a message matches. When the user
ADDRESSES Jarvis ("jarvis fix the login page", "hey jarvis, ...", "..., jarvis?"), this
hook adds a short line telling Claude to use the Jarvis skill. A message that only
mentions the word ("how do I uninstall the jarvis plugin") is left alone.

When Jarvis is addressed inside a project that has no Jarvis brief yet (or an outdated
one), it also tells Jarvis to OFFER setup; Jarvis never writes to the project without a
yes. JARVIS_AUTO_SETUP=0 turns that offer off. Costs ~60 tokens, only on messages
addressed to Jarvis. Any error -> silent.

Auto mode (the default; see jarvis_mode.py): every other message gets one short line
letting Claude judge whether it is in Jarvis's area (project work, testing, review,
deploys, client/requirements/estimate/document work). If it is, Claude uses the Jarvis
loop quietly; if not (quick question, follow-up, chat, exact instructions), it answers
as plain Claude Code. Slash commands and very short replies ("yes", "go on") are skipped.
`jarvis mode named` switches this off. Costs ~90 tokens per message in auto mode.

It also counts requests in ~/.claude/jarvis/stats.json (local only). After
FEEDBACK_AFTER requests it asks Jarvis, once, to invite the user to run
`jarvis feedback`. JARVIS_FEEDBACK_NUDGE=0 turns that off.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
FEEDBACK_AFTER = int(os.environ.get("JARVIS_FEEDBACK_AFTER", "15"))

# "jarvis ..." / "hey jarvis, ..." / "@jarvis ..." at the start, or "..., jarvis" at the end.
# Not when the message is ABOUT Jarvis: "jarvis plugin is slow", "jarvis's hooks",
# "jarvis can detect …", "jarvis doesn't work" (Jarvis is the subject, not the listener).
# "jarvis, can you …" and "jarvis can you …" still count. Messages that don't count still
# get the auto-mode note when they're project work, so little is lost on an unclear one.
ABOUT_JARVIS = (
    r"is|isn't|was|wasn't|are|can|can't|cannot|could|couldn't|does|doesn't|did|didn't|"
    r"will|won't|would|wouldn't|should|shouldn't|has|hasn't|have|had|works|worked|working|"
    r"seems|keeps|shows|showed|gets|got|needs|not|detects|detected|asks|asked|blocks|blocked"
)
ADDRESSED = re.compile(
    r"^\s*(?:(?:hey|hi|hello|ok|okay|yo|dear)[\s,]+)?@?jarvis\b"
    r"(?!\s*(?:plugin|skill|repo|hook|agent|command|setting)s?\b)"
    r"(?!['\u2019]s\b)"
    rf"(?!\s+(?:{ABOUT_JARVIS})\b(?!\s+(?:you|u|we|please)\b))"
    r"|,\s*jarvis\s*[.!?]*\s*$",
    re.I,
)

MARKERS = [
    ".git", "package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "pom.xml",
    "build.gradle", "build.gradle.kts", "composer.json", "Gemfile", "pubspec.yaml", "Package.swift",
    "Podfile", "CMakeLists.txt", "Makefile", "mix.exs", "deno.json",
]
MANIFESTS = [m for m in MARKERS if m != ".git"] + ["docker-compose.yml", "compose.yaml", "Dockerfile"]


def project_note(cwd):
    """A one-line setup offer for a project folder, or None."""
    if os.environ.get("JARVIS_AUTO_SETUP") == "0":
        return None
    cwd = os.path.abspath(cwd)
    if cwd in ("/", os.path.expanduser("~")):
        return None
    if not any(os.path.exists(os.path.join(cwd, m)) for m in MARKERS) and not any(
        n.endswith((".xcodeproj", ".csproj", ".sln")) for n in os.listdir(cwd)
    ):
        return None
    brief = os.path.join(cwd, ".claude", "jarvis-project.md")
    if not os.path.exists(brief):
        return (
            " This project has no Jarvis brief (.claude/jarvis-project.md). Do the user's request first. "
            "If it was a project task, end with a one-line offer to set the project up (references/"
            f"project-bootstrap.md; scanner: bash \"{ROOT}/scripts/scan_project.sh\" .). "
            "Do not create or change any project file for setup unless the user says yes."
        )
    bt = os.path.getmtime(brief)
    changed = [m for m in MANIFESTS if os.path.exists(os.path.join(cwd, m)) and os.path.getmtime(os.path.join(cwd, m)) > bt]
    if changed:
        return (
            f" Project files changed since the Jarvis brief was written ({', '.join(changed[:4])}); "
            "if it matters for this request, offer in one line to refresh .claude/jarvis-project.md."
        )
    return None


def feedback_note():
    """Count this request; once, after FEEDBACK_AFTER requests, invite feedback."""
    from jarvis_stats import bump, save
    s = bump("requests")
    if os.environ.get("JARVIS_FEEDBACK_NUDGE") == "0" or s.get("feedback_asked") or s.get("requests", 0) < FEEDBACK_AFTER:
        return None
    s["feedback_asked"] = 1
    save(s)
    return (
        f" The user has now worked with Jarvis {s['requests']} times. After you finish this request, add one short, "
        "friendly line inviting them to say `jarvis feedback` to share whether Jarvis is helping (takes a minute, "
        "nothing is sent without their OK). Ask only this once; don't repeat it if they ignore it."
    )


AUTO_NOTE = (
    "[jarvis] Auto mode. Decide silently: is this message a software-delivery request — building, fixing or "
    "changing something in this project, testing, code review, deploy/CI, a client email or requirement, an "
    "estimate, proposal or project document? If yes, handle it with the jarvis skill's operating loop (load the "
    "skill if needed): understand it fully, fill the gaps, size it, bring in a specialist only if it pays off, "
    "verify. Don't announce Jarvis or change your tone for it. If no — a quick question, a follow-up to your "
    "last reply, chat, or exact step-by-step instructions to follow — just answer normally and ignore this note."
)


def main():
    data = json.load(sys.stdin)
    prompt = data.get("prompt") or ""
    if not ADDRESSED.search(prompt):
        from jarvis_mode import get
        stripped = prompt.strip()
        if get() == "auto" and not stripped.startswith(("/", "!", "#")) and len(stripped.split()) >= 4:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": AUTO_NOTE}}))
        return 0
    text = ("[jarvis] The user is talking to Jarvis. Use the jarvis skill (load it now if it isn't loaded) "
            "and follow its operating loop for this request.")
    try:
        text += project_note(data.get("cwd") or os.getcwd()) or ""
    except Exception:
        pass
    try:
        text += feedback_note() or ""
    except Exception:
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
