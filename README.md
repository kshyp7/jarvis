# Jarvis — your AI engineering lead (a Claude Code plugin)

**How it works (2-minute read):** https://kshyp7.github.io/jarvis/ · **Repo:** https://github.com/kshyp7/jarvis

Jarvis is a **Claude Code plugin**: one assistant, Jarvis, leading a team of 10 specialist agents. It's for anyone who uses Claude Code. That includes developers, experts in a hurry, founders, project managers, and people who don't know IT roles.

You talk only to Jarvis. It reads your request 2–3 times, asks only the questions that matter, and covers the gaps you didn't mention. Small work it does itself; bigger work goes to the right specialist. It checks the result, watches token use, and gets better the more you use it.

```
jarvis fix the conflicts
jarvis login page is not working
jarvis the client sent this email, what is the issue: <paste>
jarvis check that bulk upload works on the orders page
jarvis test the auth module
jarvis team | status | budget | estimate <what> | upgrade | init | doc <type> | advise | feedback | mode
```
Or type `/jarvis` and pick a command: `/jarvis:review`, `/jarvis:estimate`, `/jarvis:budget`, `/jarvis:init`, `/jarvis:feedback`, `/jarvis:mode` and more.

## Install

You need Claude Code (CLI, desktop app or IDE extension) and Python 3 (`python3` or `python`), which macOS and most Linux machines already have. Without Python, Jarvis's hooks switch themselves off quietly and the skill and agents still work.

**Option A — inside Claude Code (recommended).** Type these two commands in the message box:
```
/plugin marketplace add kshyp7/jarvis
/plugin install jarvis@jarvis
```

**Option B — git clone.** One command in a terminal:
```bash
git clone https://github.com/kshyp7/jarvis.git ~/.claude/skills/jarvis
```
Claude Code loads plugins found in `~/.claude/skills/` automatically.

Either way, **start a new Claude Code session**, open a project, and say `jarvis what does this project do?`.

**Try it without installing:** `claude --plugin-dir /path/to/jarvis`

**"Unknown developer" and a plain plug icon are normal.** Claude Code shows them for every plugin installed from GitHub instead of Anthropic's plugin directory. They don't mean anything is wrong.

### How to update
New versions are **not installed automatically** unless you turn auto-update on. Claude Code leaves it off for marketplaces outside Anthropic's own. Check your version on the Jarvis plugin page or in `/plugin`, and see [CHANGELOG.md](CHANGELOG.md) for what changed.

**Option A (plugin menu):** pick one.
- **Turn on auto-update (recommended, once):** type `/plugin`, open the **Marketplaces** tab, choose **jarvis** and switch auto-update on. Claude Code then checks for a new Jarvis version a few minutes after your first message in a session.
- **Update now:** type `/plugin`, open the **Installed** tab, choose **Jarvis** and pick **Update now**. In the desktop app you can also press **Update** on the Jarvis plugin page. From a terminal:
  ```bash
  claude plugin update jarvis@jarvis
  ```

**Option B (git clone):** git-cloned copies never update by themselves.
```bash
cd ~/.claude/skills/jarvis && git pull
```

**Update says "On latest version" but GitHub has a newer one?** Claude Code compares against its own saved copy of the marketplace, which it doesn't refresh on its own. Refresh it first: `/plugin` → **Marketplaces** → **jarvis** → **Update**, or in a terminal:
```bash
claude plugin marketplace update jarvis
```
Then update the plugin as above.

**Then load the new version:** type `/reload-plugins` in a session that's already open, or start a new session. Until then, the old hooks keep running.

### Pause or remove
| | Option A (plugin menu) | Option B (git clone) |
|---|---|---|
| Pause | `/plugin` → disable Jarvis | `claude plugin disable jarvis@skills-dir` |
| Remove | `/plugin` → uninstall Jarvis | `rm -rf ~/.claude/skills/jarvis` |

Removing Jarvis leaves your own settings and agents untouched. What Jarvis learned about you stays in `~/.claude/jarvis/`; delete that folder too for a clean slate.

### For a whole team
Add Jarvis to the project's shared Claude Code settings (`.claude/settings.json`) and commit it. Teammates are then offered Jarvis when they open the project:
```json
{
  "extraKnownMarketplaces": {
    "jarvis": { "source": { "source": "github", "repo": "kshyp7/jarvis" } }
  },
  "enabledPlugins": { "jarvis@jarvis": true }
}
```

## What runs on your computer
When you add Jarvis, Claude Code warns that it "may run code without asking". That's shown for every plugin with **hooks**, small scripts Claude Code runs automatically. Here is exactly what Jarvis's hooks do; all of the code is in [`scripts/`](scripts) to read.

| When | Script | What it does |
|---|---|---|
| A session starts | `jarvis_session.py` | Creates `~/.claude/jarvis/` (rules, memory, notes) if it's missing. Nothing else. |
| You send a message | `jarvis_prompt.py` | Reads your message to decide if Jarvis should step in (auto mode). Checks whether the project has a Jarvis brief, by file name and date only. Adds 1 to a local request counter. |
| Before any tool runs | `jarvis_guard.py pre` | Blocks a call only if that exact call already failed 4 times with nothing changed. |
| Before a shell command | `jarvis_safety.py` | Reads the command. For risky ones, Claude Code shows you a prompt; you decide. Before a `git commit` it runs read-only `git diff` / `git ls-files` in your project to look for secrets. |
| After a tool runs | `jarvis_guard.py post` / `fail` | Records a short fingerprint (hash) of the call, the file name if code was edited, and whether a test ran. Every few calls it reads the token counts in Claude Code's own session log for token alerts. |
| Claude finishes a reply | `jarvis_verify.py` | If code was edited and nothing was tested, sends Claude back once to check. |

**What it never does**
- **No internet.** No script opens a network connection, and `plugin.json` declares no network hosts. Nothing is sent anywhere; feedback is posted only if you say yes.
- **Doesn't change your project.** The hooks write only to `~/.claude/jarvis/`. Project files (like `.claude/jarvis-project.md`) are written by Claude, after you say yes, and go through your normal permission prompts.
- **Nothing extra to install.** Python's standard library only. The one outside program it runs is read-only `git`.
- **Never approves anything.** The hooks can warn, ask you, or stop a looping call. They can't give Claude more permissions than you did.

**What it stores** (all in `~/.claude/jarvis/`): rules and memory Jarvis learned, notes for each specialist, `stats.json` (counts only), `mode`, and `guard/` (per-session fingerprints, deleted after 3 days). Delete the folder any time for a clean slate.

**Cost:** each hook takes a few hundredths of a second. If Python isn't installed, the hooks quietly do nothing. Turn any part off with the [settings](#settings-optional-environment-variables) below, or disable the plugin from `/plugin`.

## What you get
- **Steps in when it helps (auto mode).** You don't have to say its name. When a message is real project work (a fix, a feature, testing, a review, a deploy, a client email, an estimate or a document), Jarvis quietly handles it with its full loop. Quick questions, short replies and chat get plain Claude Code. Prefer to call it yourself? `jarvis mode named` (or `/jarvis:mode named`) makes it step in only when you start with "jarvis".
- **Senior practice per stack.** Stack guides for **Android (Kotlin/Java), iOS (Swift), Flutter and React Native** cover architecture, coding standards, lifecycle and threading, debugging, performance, testing, release and security. Agents load only the guide for your project's stack, and your project's own conventions still win. A dedicated mobile agent handles app features, crashes, performance and store releases, and `/jarvis:review` checks mobile code against the guide's checklist.
- **Honest estimates.** Every estimate comes in two columns: **Man hours** (a developer without AI) and **Claude Code hours** (the same developer with Claude Code). It reads your code first so it doesn't count work that already exists, and adds the buffer once instead of padding every line. Try `/jarvis:estimate add Google login`.
- **Honest with new tech.** No agent or guide for something? Jarvis uses the nearest specialist or does it itself, so nothing waits. For new or recently changed tools it checks the version you actually have and the current docs first, and tells you when it's working from older knowledge instead of guessing an API. If the same thing keeps coming up, it creates a skill for it, and suggests a stack guide for the plugin.
- **Slash commands.** Type `/jarvis` to see everything it can do, no phrases to remember.
- **"Did you test it?"** If Claude changed code but ran no test, build or lint, it's sent back once to check before saying it's done, or to tell you plainly what's unverified.
- **Safety net.** It asks only when work can really be lost: a force-push to a shared branch (main, develop, release/…), a hard reset or `git clean` that would drop changes, deleting an unmerged branch, `rm -rf` on your home folder, the whole project or something outside it, destructive SQL, or a commit that contains a password, API key or `.env` file. Routine work stays quiet: force-pushing your own feature branch, resetting a clean folder, clearing `node_modules`, temp folders or caches like Xcode DerivedData. Once you allow a command, the same command isn't asked again that session. You decide. It's an extra warning layer that reads the command text, so indirect forms (`eval`, encoded or generated commands) can get past it. **Claude Code's own permission settings remain your real protection.**
- **Gap filling.** Jarvis looks at your request the way a BA, QA, security reviewer, designer, DevOps engineer and the client would. It handles what you didn't mention, like the missing test or the client's real question, and tells you in one line.
- **10 specialists:** coder, mobile, QA, BA, UI/UX, DevOps, reviewer, estimator, BDE (proposals and pricing), analyst. Each gets a tight brief and a budget, and stops and reports instead of looping.
- **Project setup, on your yes.** The first time you talk to Jarvis in a project, it does what you asked, then offers to scan the project, pick the team and write a short brief in `.claude/jarvis-project.md`. Nothing is written until you agree (or say `jarvis init`). It offers to refresh the brief when your dependency or build files change.
- **Token control.**
  - Small tasks never start agents.
  - If the same approach fails twice, Jarvis changes approach.
  - A guard warns when the same call keeps failing and blocks real loops. Repeating calls that work, like re-running tests, is never blocked.
  - Every 500k full-price tokens, Jarvis tells you the running total.
  - `jarvis budget` shows where the tokens went.
- **It learns.** Jarvis improves its own rules and its specialists' rules without asking, and logs every change. It never touches agents or skills it didn't create.
- **Human side.** Mentor, friend-and-advisor and team-lead modes. It matches how you talk: short for experts, plain words and the "why" for people outside IT.

## Tell us how it's going
Say `jarvis feedback`. Jarvis shows what it did for you, counted on your machine (requests, retry loops it stopped, token alerts, rules it learned), asks three quick questions, and drafts a feedback note. Nothing is sent until you say so; then it opens an issue for you or gives you the link. You can also fill in the [feedback form](https://github.com/kshyp7/jarvis/issues/new?template=feedback.yml) directly. After about 15 requests Jarvis invites you once; `JARVIS_FEEDBACK_NUDGE=0` turns that off.

## Where things live

```
jarvis/                        the plugin (shared, replaced on update; Jarvis never edits it)
  .claude-plugin/              plugin.json, marketplace.json, icon.png
  SKILL.md                     the operating loop: read 2–3x → size → fill gaps → ask → delegate → budget → verify → report → grow
  references/                  persona, team routing, token rules, playbooks, documents, project setup, self-improvement
    stacks/                    senior practice guides: android, ios, flutter, react-native (+ how to add one)
  commands/                    /jarvis:init, :review, :estimate, :budget, :feedback, :mode, :status, :team, :doc, :advise, :upgrade
  agents/                      jarvis-coder, -mobile, -qa, -ba, -uiux, -devops, -reviewer, -estimator, -bde, -analyst
  hooks/hooks.json             wires the scripts below into Claude Code
  scripts/
    jarvis_prompt.py           "jarvis …" always reaches Jarvis; offers project setup
    run_py.sh                  runs the hooks with whichever Python is installed (silent if none)
    jarvis_session.py          creates your personal folder
    jarvis_guard.py            loop guard + real token alerts
    jarvis_verify.py           "did you test it?" check before Claude finishes
    jarvis_safety.py           asks before risky commands and secret commits
    jarvis_mode.py             auto / named mode
    jarvis_tokens.py           token report (`jarvis budget`)
    jarvis_stats.py            local counters (never sent anywhere)
    jarvis_feedback.py         your numbers + a feedback draft (`jarvis feedback`)
    scan_project.sh            cheap read-only project summary
  templates/                   agent brief, new-agent and new-skill templates, memory seed
  tests/                       hook and packaging tests (run in CI on macOS and Linux)
  docs/                        the Jarvis website (GitHub Pages)

~/.claude/jarvis/              your personal Jarvis (created automatically; updates never touch it)
  rules.md                     rules Jarvis learned for you; they override the defaults
  agent-notes/<agent>.md       extra rules for each specialist
  memory/learnings.md          your preferences, project notes, routing and token lessons
  memory/changelog.md          every change Jarvis made to itself
  stats.json                   local counters for `jarvis feedback`
  mode                         auto or named
  guard/                       guard state per session (auto-pruned after 3 days)

<your project>/.claude/        per project: jarvis-project.md (brief) + any agents/skills Jarvis created there
```

## Rules Jarvis lives by
- **It edits only its own things:** your personal folder above, plus agents and skills it created. Those carry a `<!-- created-by: jarvis -->` line. It never edits, moves or deletes anything without that line. If one of your agents or skills has a problem, Jarvis tells you and you decide.
- **It never edits the plugin itself.** A rule that would help everyone becomes a suggested pull request to this repo.
- **It asks first** before changing your settings or permissions, force-pushing, deleting data, deploying to production, or sending or publishing anything. It never commits secrets.
- **It verifies before it claims.** It runs the tests or the app, and it says what it couldn't check.

## Settings (optional environment variables)
| Variable | Default | What it does |
|---|---|---|
| `JARVIS_MODE` | auto | `auto` or `named` (overrides `jarvis mode`) |
| `JARVIS_VERIFY_CHECK=0` | on | Turn off the "did you test it?" check |
| `JARVIS_SAFETY=0` | on | Turn off the risky-command safety net |
| `JARVIS_AUTO_SETUP=0` | on | Turn off the project setup offer |
| `JARVIS_TOKEN_STEP` | 500000 | Full-price tokens between token alerts |
| `JARVIS_GUARD_REPEAT_WARN` / `_BLOCK` | 2 / 4 | Identical failed tool calls before a warning or a block |
| `JARVIS_GUARD_OFF=1` | off | Turn the guard off |
| `JARVIS_PRICE` | unset | `in,out,cache_write,cache_read` USD per million tokens, to show a cost estimate in `jarvis budget` |
| `JARVIS_FEEDBACK_NUDGE=0` | on | Don't invite me to give feedback |
| `JARVIS_HOME` | `~/.claude/jarvis` | Where your personal Jarvis lives |

Specialists use the `sonnet` model by default, and `opus` for the reviewer. Change the `model:` line in an agent file if you maintain your own fork.

## Requirements
- Claude Code, signed in
- Python 3 (for the hooks; without it they stay off)
- macOS or Linux. Native Windows: the hooks need Git Bash (which Claude Code uses on Windows) and a real Python install; the Microsoft Store "python" shortcut is skipped. WSL works too.

## Tests (maintainers)
Every hook has integration tests that feed it the same JSON Claude Code sends and check what comes back, in a throwaway home folder:
```bash
python3 -m unittest discover -s tests -v
```
They run on every push (macOS and Linux) through GitHub Actions. Add a test with every hook change.

## Releasing a new version (maintainers)
Users only get a release when the version number changes, because Claude Code compares the `version` in `plugin.json` with the copy it has cached. Pushing commits without a new version changes nothing for them.
1. Raise `version` in `.claude-plugin/plugin.json`: patch for fixes (1.1.0 → 1.1.1), minor for new features (1.1.0 → 1.2.0).
2. Add a line to `CHANGELOG.md` saying what changed and why, and update the version badge in `docs/index.html`. The tests fail if any of these disagree.
3. Run the tests (`python3 -m unittest discover -s tests`), check the plugin with `claude plugin validate .`, then try it with `claude --plugin-dir .`.
4. Commit, push, and tag the release (`git tag v1.2.0 && git push --tags`).
5. Announce it (GitHub Releases or wherever your users are), with a reminder to press **Update** or turn on auto-update. Claude Code doesn't tell users that a new version exists.

## Licence
MIT © 2026 Kashyap. See [LICENSE](LICENSE).
