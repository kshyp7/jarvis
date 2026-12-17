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
