# `jarvis init` — project bootstrap

Runs **only with the user's yes.** When the user talks to Jarvis in a project with no `.claude/jarvis-project.md` (or an outdated one), the `jarvis_prompt.py` hook tells Jarvis so. Jarvis does the user's request first, then offers setup in one line ("Want me to set this project up for Jarvis? It adds `.claude/jarvis-project.md` and a short note in `CLAUDE.md`."). "jarvis init" / "jarvis scan this project" is that yes, given up front.

**Never write project files for setup without a yes.** That includes `.claude/jarvis-project.md`, `CLAUDE.md` and project agents/skills. If the user says no, drop it for this session.

**Offer-accepted mode is quick and quiet:** use sensible defaults, write assumptions into the brief under "Assumptions to confirm", and ask at most one question. Total budget: ~10 tool calls.

## Step 1 — Scan cheaply (≈ 1–3 tool calls)
Run the scanner first (the hook's note gives its exact path); it summarises the repo without reading source files:
```bash
bash "<this skill's folder>/scripts/scan_project.sh" .
```
It reports: languages & file counts, frameworks/package managers, test setup, CI, Docker/infra, monorepo layout, existing `.claude/` agents & skills, `CLAUDE.md`, git activity hotspots.
Only then read the 2–5 most informative files (README, main manifest, CI file, entry point).

## Step 2 — Decide the team (Jarvis's judgement)
Always available (global): coder, mobile, qa, ba, uiux, devops, reviewer, estimator, bde, analyst. Stack guides in `references/stacks/` cover Android, iOS, Flutter and React Native.
Create **project-specific** agents/skills only where a global one would keep re-learning the same thing:

| If the scan shows… | Consider creating |
|---|---|
| Distinct stack with strong conventions (e.g. Django + DRF, Rails, Laravel, NestJS, Spring) | skill `<stack>-conventions` (folder layout, patterns, commands) |
| Mobile app (iOS/Android/Flutter/RN) | nothing new by default: `jarvis-mobile` + the stack guide cover it. Record the project's own choices in the brief (state management, architecture, flavors/schemes, test and release commands). Only for unusual needs (e.g. a large native SDK, white-label builds) create a skill `<project>-mobile` that extends the guide |
| Payments, auth/SSO, multi-tenant, HIPAA/PCI | agent `<domain>-expert` with compliance checklist |
| Complex build/test/deploy commands | skill `<project>-runbook` (build, test, seed, deploy, envs) |
| Large test suite or flaky tests | skill `<project>-testing` (how to run subsets, fixtures, known flakes) |
| Data/ML pipelines | agent `ml-pipeline` |
| Frequent client-facing deliverables | skill `<client>-comms` (tone, stakeholders, report format) |

Keep it lean: **0–4 project additions** is typical. Unused agents are clutter.

## Step 3 — Ask (on-demand `jarvis init` only: max 3 questions, with defaults)
Examples: "Main branch is `develop`, right?", "Should QA run against the staging URL or local?", "Who is the client/end user in one line?"

## Step 4 — Write
- `<project>/.claude/jarvis-project.md` — project brief: purpose, stack, commands (install/run/test/lint/build), environments, key modules, conventions, risks, team composition. ≤ 120 lines.
- `<project>/CLAUDE.md` — add (or create) a short "Jarvis notes" section pointing to `jarvis-project.md`. Don't rewrite the user's existing content.
- Project agents/skills from Step 2.
- Log everything in the Jarvis changelog `~/.claude/jarvis/memory/changelog.md`.

## Step 5 — Report
After an accepted offer: one line ("I set this project up for Jarvis: <stack>, <n> project agents. Say `jarvis team` to see them."). On-demand mode: one short summary: stack detected, team set up (global + new), commands Jarvis will use, open questions, and "say `jarvis team` any time to see who does what."

## Re-scan
If `jarvis-project.md` exists but the stack changed (new manifest, new service), update it rather than recreate.
