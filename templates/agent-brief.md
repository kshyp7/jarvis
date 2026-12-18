# Agent brief template (Jarvis → specialist)

**Goal:** <one sentence outcome>
**Context:** <what Jarvis already knows / ruled out — so the agent doesn't rediscover it>
**Files/area:** <exact paths, line ranges if known>
**Stack guide:** <full path to references/stacks/<stack>.md from the Jarvis plugin, or "none for this stack">
**Versions & docs:** <installed versions that matter; for new or unfamiliar tech, the key API facts from the current docs (you can read docs, the agent can't)>
**Commands:** <test/build/run commands for this project>
**Done when:** <observable criteria, e.g. "auth tests pass and new test for expired token added">
**Budget:** <~N tool calls>. If you hit it, or the same approach fails twice, STOP and report what you tried and your best hypothesis.
**Don't:** <files not to touch, no commits/pushes, no prod access>
**Report back:** outcome first · files changed · verification evidence · open risks (≤ 15 lines)
