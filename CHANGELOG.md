# Jarvis changelog

Every self-edit Jarvis makes is logged here. Format: `- YYYY-MM-DD | file | change | why`

- 2026-12-17 | all | Jarvis v1.0 created | initial build
- 2026-12-17 | install.sh, README, bootstrap, scanner | removed Codex/Antigravity support | Jarvis is Claude Code only
- 2026-12-17 | self-improvement.md, SKILL.md, templates, agents | never edit agents/skills not created by Jarvis; added created-by marker | user rule: hands off others' files
- 2026-12-17 | scripts/jarvis_session.py, project-bootstrap.md, install.sh | automatic project setup at session start | original request: scan and set up projects automatically
- 2026-12-17 | scripts/jarvis_tokens.py, jarvis_guard.py, token-economy.md, SKILL.md | real token counts from transcripts, token report, 500k token alerts | original request: AI token management with full watch
- 2026-12-17 | persona.md, SKILL.md | AI tools expertise (ChatGPT, Gemini, Cursor, Copilot…) while running only in Claude Code | original request listed Claude Code, ChatGPT, Gemini
- 2026-12-17 | SKILL.md (step 2b), persona.md | Jarvis serves everyone (experts, non-IT people, anyone with gaps), not just beginners; added gap-filling step | user clarified the audience
- 2026-12-17 | whole repo | v1.0.0: packaged as a Claude Code plugin (plugin.json, marketplace.json, hooks/hooks.json); install.sh removed; learning moved to ~/.claude/jarvis/; "jarvis" trigger hook added | install with git clone or /plugin, updates never wipe what Jarvis learned
- 2026-12-17 | LICENSE, plugin.json, marketplace.json, README | MIT licence, author Kashyap | ready for open source
- 2026-12-17 | .claude-plugin/icon.png | plugin icon: white J (the lead) in a ring of 8 nodes (the team), one orange node (the gap Jarvis fills), ultramarine | listing icon for the plugin directory
- 2026-12-17 | docs/, README.md, plugin.json | v1.0.1: page moved to docs/index.html (short link kshyp7.github.io/jarvis/) with a redirect from the old name; search and link-preview tags; homepage and repo links | easier sharing and discovery
- 2026-12-17 | scripts/jarvis_guard.py, hooks.json, token-economy.md, SKILL.md, docs | v1.0.2: guard counts only failed calls (warn at 2, block at 4 identical failures, cleared by a file edit); removed the 150-call "ask the user" nudge; added PostToolUseFailure hook | users reported normal work (re-running tests, screenshots) being blocked and long tasks pausing
- 2026-12-17 | scripts/jarvis_session.py, jarvis_prompt.py, project-bootstrap.md, README, docs | project setup is offered after the user talks to Jarvis and needs a yes; nothing is injected into sessions that never mention Jarvis | Jarvis was writing .claude/jarvis-project.md and CLAUDE.md into every repo unasked
- 2026-12-17 | SKILL.md, scripts/jarvis_prompt.py | skill and trigger hook fire only when Jarvis is addressed ("jarvis …", "hey jarvis, …", "…, jarvis"), not on any mention | the broad description took over ordinary Claude Code requests
- 2026-12-17 | scripts/run_py.sh, hooks.json | hooks run through a wrapper that finds python3 or python and exits quietly if neither works | Windows users saw a hook error on every tool call
- 2026-12-17 | scripts/jarvis_stats.py, jarvis_feedback.py, jarvis_prompt.py, jarvis_guard.py, SKILL.md, README, .github/ISSUE_TEMPLATE/feedback.yml | v1.0.3: `jarvis feedback` shows local numbers (requests, loops stopped, token alerts, rules learned) and drafts a feedback issue; one-time invite after 15 requests; GitHub feedback form | measure whether Jarvis actually reduces problems, with nothing sent without the user's OK
- 2026-12-17 | plugin.json, marketplace.json | author url, displayName, icon, supportUrl; author/homepage/repository on the marketplace entry; description updated for v1.0.2 behaviour | plugin page showed "Unknown developer" and a stale "sets projects up automatically"
- 2026-12-17 | commands/ | v1.1.0: /jarvis: slash commands (init, status, team, budget, feedback, review, doc, advise, upgrade, mode) | users shouldn't have to remember phrases
- 2026-12-17 | scripts/jarvis_verify.py, jarvis_guard.py, hooks.json | Stop hook: if code was edited and no test/build/lint ran, Claude is sent back once to check or say what's unverified | make "verify before you claim" enforced, not just written
- 2026-12-17 | scripts/jarvis_safety.py, hooks.json | PreToolUse (Bash) asks the user before force-push, hard reset, branch delete, rm -rf outside the project, destructive SQL, and commits containing secrets | beginners rarely configure permissions; never blocks, never approves
- 2026-12-17 | scripts/jarvis_prompt.py, jarvis_mode.py, SKILL.md | auto mode (default): Jarvis takes software-delivery requests without being named and stays out of quick questions; `jarvis mode named` for name-only | better answers without the user changing how they ask
- 2026-12-17 | tests/, .github/workflows/tests.yml | v1.1.1: integration tests for every hook (guard, verify, safety, prompt, session, scanner, packaging), fed the same JSON Claude Code sends; CI on macOS and Linux | external review: Jarvis needs its own QA, and claims about the hooks should be checkable
- 2026-12-17 | scripts/scan_project.sh | paths with spaces stay whole (null-delimited find) | review: "My App/package.json" was split in two
- 2026-12-17 | agents/jarvis-reviewer.md, commands/review.md, team-roster.md | reviewer is genuinely read-only (no Bash); Jarvis hands it the diff and runs confirming commands | review: "read-only" was only an instruction
- 2026-12-17 | README, docs, jarvis_safety.py, SKILL.md | safety net described as an extra warning layer, not a security boundary; known gaps listed in tests | review: don't oversell it
