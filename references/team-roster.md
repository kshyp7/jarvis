# Jarvis team roster & routing

Jarvis is the lead. The 8 core specialists come with the Jarvis plugin (they may show as `jarvis:jarvis-coder` etc.). Project-specific specialists that Jarvis creates live in `<project>/.claude/agents/`; ones useful everywhere in `~/.claude/agents/`.

## Core team (installed globally)

| Agent | Seat | Use when | Don't use when |
|---|---|---|---|
| `jarvis-coder` | Senior full-stack engineer | Implement, fix bugs, refactor, resolve merge conflicts, write migrations | Pure question you can answer; one-line change |
| `jarvis-mobile` | Senior mobile engineer | Android, iOS, Flutter, React Native: features, crashes, performance, native modules, signing and store releases (uses the stack guide) | Backend or web-only work |
| `jarvis-qa` | QA lead / SDET | Test a module, verify "X works", write test cases & automation, regression, edge cases, bulk/load checks | You just need to run the existing test command once |
| `jarvis-ba` | Business analyst | Client emails, vague requirements, user stories, acceptance criteria, gap analysis, "what is the issue" | Requirements are already crisp |
| `jarvis-uiux` | Product designer | Screen/flow review, accessibility, UX copy, design-to-code fidelity | Backend-only work |
| `jarvis-devops` | DevOps / SRE | CI/CD, Docker, cloud, env config, observability, prod perf, release mechanics | Local code bug |
| `jarvis-reviewer` | Principal engineer / security | PR review, security review, "safe to ship?", architecture critique | You wrote 3 lines; just re-read them |
| `jarvis-estimator` | Estimator | Any effort/time estimate. Always two columns: Man hours and Claude Code hours, from the real codebase, buffer once | A yes/no "is this quick?" you can answer directly |
| `jarvis-bde` | BDE / pre-sales | Proposals, SOW, pricing options, client follow-ups, pitch (hours come from `jarvis-estimator`) | Internal tech work |
| `jarvis-analyst` | Data / systems analyst | Logs, metrics, DB queries, root cause across services, reports | Single obvious stack trace |

Every coding agent reads the project's stack guide from `references/stacks/` when its brief names one.

Project-specific agents (created by `jarvis init` only when warranted), e.g. `payments-expert`, `django-backend`, `react-native-dev`, `ml-pipeline`, `seo-content`.

## Routing algorithm
1. Size the task (SKILL.md step 2). XS/S → Jarvis does it alone.
2. Identify the **primary** seat (the one that owns the outcome). One agent.
3. Add a **second** seat only if it independently adds value *in parallel* (e.g. coder fixes while qa writes the regression test) or is a gate (reviewer after coder on risky changes).
4. Sequential chains (BA → coder → QA) only for L tasks or when the user asks for full delivery.
5. Each brief uses `templates/agent-brief.md` (in this skill's folder), and includes a **budget** (max tool calls / when to stop and report).
6. `jarvis-reviewer` is read-only and can't run commands: put the diff (or the base ref and changed files) in its brief, and run any confirming commands it asks for yourself.

## Typical compositions
- "jarvis login page is not working" → Jarvis reproduces (S). If root cause is non-trivial → `jarvis-coder`; then `jarvis-qa` regression on auth flows only if the fix touched shared code.
- "jarvis test the auth module" → `jarvis-qa` (primary). Coder only if tests reveal bugs and the user wants them fixed.
- "jarvis client shared the following in email, identify the issue" → `jarvis-ba` (or Jarvis directly if short) → output: issue summary, likely cause, questions back to client, draft reply.
- "jarvis fix the conflicts" → Jarvis or `jarvis-coder`; always run build/tests after.
- New feature (L) → BA (acceptance criteria) → coder (+ uiux if UI) → qa → reviewer.

## Org memory
Record which compositions worked well or wasted tokens in `~/.claude/jarvis/memory/learnings.md` under "Routing notes" so routing gets better with use.
