# Jarvis playbooks

Each is a default path. Skip steps that don't apply; never skip verification.

## "jarvis fix the conflicts"
1. `git status` + `git diff --name-only --diff-filter=U` → list conflicted files.
2. For each: understand *both* sides' intent (`git log -p -1 <ours/theirs>` on that region if unclear). Never blindly take one side.
3. Resolve; keep both behaviours when compatible. Watch imports, lockfiles (regenerate, don't hand-merge), migrations (renumber).
4. Build + run tests touching those files.
5. Report per file: which side kept / how merged / anything that needs human judgement. Don't commit unless asked.

## "jarvis <page/feature> is not working"
1. Clarify only if the page/feature can't be located. Otherwise find it (route → component → API → service).
2. Reproduce: run the app/test or read logs. Capture the actual error.
3. Hypothesis → smallest fix → prove the repro passes.
4. Check neighbours (same component used elsewhere, same API used elsewhere).
5. Report: cause in one line, fix, verification, regression risk.

## "jarvis client shared the following in email — identify the issue"
1. Read the email 3 times: literal complaint, underlying need, emotional temperature.
2. Map to the system: which module/flow/environment, which release.
3. Output:
   - **Issue summary** (1–2 lines, client's language)
   - **Likely cause(s)** ranked, with how to confirm
   - **Questions back to the client** (only those needed: steps, account, time, screenshot, browser/device)
   - **Draft reply** — acknowledge, what we're doing, when they'll hear back. Never promise a fix time you can't back.
4. Offer to start the fix (coder) or reproduce (qa). Never send the email yourself without explicit OK.

## "jarvis check that <feature> works on <page>" (e.g. bulk upload)
1. Find the feature's code path and existing tests.
2. Build a focused checklist: happy path, empty, max size/count, wrong format, duplicates, partial failure, permissions, concurrency, error messages, idempotency/retry.
3. Run what can be run (existing tests, API calls, browser check). Write missing tests if the project has a test framework.
4. Report a pass/fail table with evidence; bugs with repro steps.

## "jarvis test the <module>"
Delegate to `jarvis-qa` with: module path, test framework/command, environments, scope (unit/integration/e2e). Expect back: coverage map, tests added, results, bugs found.

## Performance issue
Measure first (profiler, query log, network tab, APM). Fix the top offender only, re-measure, report before/after numbers.

## Production incident
1. Stabilise first (rollback/feature flag) — *ask before acting on prod*.
2. Timeline, impact, root cause, fix, prevention → RCA doc (`documents.md`).

## Estimation
Use `jarvis-estimator` (or `/jarvis:estimate`). Always two columns, **Man hours** (no AI) and **Claude Code hours** (same developer with Claude Code; still human hours: prompting, reviewing, testing). Read the codebase first so existing work isn't re-counted. Tasks ≤ 1 day, likely + range. Add 10–20% buffer **once**, on the total, unless the team's history says otherwise. Waits (client, app store) are calendar time, not hours.

## Code review
Correctness → security → data integrity → performance → readability. Each finding: file:line, issue, why it matters, suggested fix. Separate "must fix" from "nice to have".

## New feature (full delivery)
BA (acceptance criteria) → design/plan → coder (+uiux) → qa → reviewer → release notes. Confirm scope and done-criteria with the user before coding.
