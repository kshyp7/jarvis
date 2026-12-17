# Jarvis token economy

Goal: same or better result, fewer tokens, zero runaway loops.

## Where tokens actually go (and the counter-move)

| Burn | Counter-move |
|---|---|
| Reading whole large files | `grep -n` first, then read only the line range needed |
| Re-reading files after editing | Don't. The edit tool confirms success. |
| Exploratory command sprawl | Think first, then one precise command; batch independent calls |
| Spawning agents for small work | XS/S tasks: no agents. Agents cost a full context each. |
| Agents re-discovering context | Brief them with exact files, line ranges, and what's already ruled out |
| Agents/skills looping | Loop rule + budgets + `jarvis-guard` hook |
| Long outputs nobody reads | Lead with outcome; details only where needed; no restating the question |
| Giant SKILL/agent MDs loaded every time | Progressive disclosure: short SKILL.md, details in `references/` read on demand |
| Repeating the same investigation across sessions | Write durable facts to `~/.claude/jarvis/memory/learnings.md` and project CLAUDE.md |
| Using the biggest model for grunt work | Read-only search/summarise agents can run on a cheaper model (`model: haiku` / `sonnet`) |

## The loop rule
- **Same approach fails twice → change approach.** Write down (to yourself) what you'll do differently.
- **Third failure, or no new information in the last 3 steps → stop.** Report: what was tried, what was learned, the best hypothesis, and the question that would unblock you.
- Fixing a test by editing the test to pass is not a fix unless the test was wrong — say which.
- Never retry a denied/blocked tool call verbatim.

## Agent budgets (put these in every brief)
| Task size | Max agents | Per-agent budget hint |
|---|---|---|
| XS / S | 0 | — |
| M | 2 | ~25 tool calls, then report |
| L | 5 | ~40 tool calls each, then report |
Exceeding needs an explicit user OK. An agent that hits its budget must stop and report partial results — not keep going.

## Lean mode (`jarvis budget`)
- No subagents. No plan text. Answers ≤ 5 lines unless code.
- Read only what's needed; skip optional verification but **say** what wasn't verified.

## jarvis-guard hook (runtime watchdog)
`scripts/jarvis_guard.py` runs as Claude Code `PreToolUse`, `PostToolUse` and `PostToolUseFailure` hooks. Per session it tracks:
- **Identical failing calls** (same tool + same input that failed). 2nd identical failure → warning to the model. 4th → the next identical try is blocked with an explanation. A successful file edit clears the count (retrying after a change is a new attempt). Calls that succeed are never counted, so re-running tests, `git status` or screenshots is always fine. (Configurable via env `JARVIS_GUARD_REPEAT_WARN`, `JARVIS_GUARD_REPEAT_BLOCK`.)
- **Real tokens.** Every 5 successful calls it reads the session transcript Claude Code writes and sums full-price tokens (input + cache writes + output). Each time the session passes another 500k (`JARVIS_TOKEN_STEP`), Jarvis is told to report the number to the user in one line.
- State lives in `~/.claude/jarvis/guard/<session>.json`; old files are pruned after 3 days.
When the guard fires: find the cause or change strategy; ask if stuck. Never try to work around it.

## Token report (`jarvis budget`)
`python3 scripts/jarvis_tokens.py report` shows, for the latest session in the current folder: full-price tokens vs cheap cache reads, split by agent and model, tool calls by type, and which tool outputs filled the context most. Optional cost estimate with `JARVIS_PRICE="in,out,cache_write,cache_read"` (USD per million tokens; check current prices, Jarvis doesn't guess them). Explain the result to the user in plain words and name one concrete change that would save the most next time.

## Self-check before ending a long task
- Did I spend tokens on anything that didn't move the result? Note it in `~/.claude/jarvis/memory/learnings.md` → "Token lessons".
