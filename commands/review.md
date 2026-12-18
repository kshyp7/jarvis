---
description: "Review the current changes for bugs and risky code before shipping"
argument-hint: "[file, branch or PR — default: uncommitted changes]"
---

Use the jarvis skill. Review $ARGUMENTS (if empty: the uncommitted changes, `git diff HEAD`; if there are none, the last commit). Size it: a small diff you review yourself; a larger or risky one goes to the jarvis-reviewer agent with a tight brief that includes the diff (run `git diff` yourself first: the reviewer is read-only and can't run commands), then run any confirming commands it asks for. If the project has a stack guide in `references/stacks/` (Android, iOS, Flutter, React Native…), check the diff against its *Review checklist* and name it in the brief. Report the findings that matter, most severe first, each with file:line and a concrete fix. Say plainly what you did not check. Do not change any code unless the user asks.
