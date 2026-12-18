---
description: "Estimate a task or project: Man hours and Claude Code hours, side by side"
argument-hint: "[what to build — a feature, ticket, client requirement or file]"
---

Use the jarvis skill. Estimate $ARGUMENTS (if empty, ask in one line what to estimate). If the request is vague, fill the gaps with the most likely reading and list them as assumptions rather than asking many questions. For anything bigger than a single small change, brief the jarvis-estimator agent with the request, the relevant folders, and any team calibration from `~/.claude/jarvis/agent-notes/jarvis-estimator.md`; otherwise estimate it yourself with the same rules. Always show both columns, Man hours and Claude Code hours, for every task and the total, with the buffer added once. Don't change any files. If the user later shares the actual hours, offer to save the difference as a calibration note for next time.
