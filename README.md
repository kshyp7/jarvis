# Jarvis — your AI engineering lead (a Claude Code plugin)

**How it works (2-minute read):** https://kshyp7.github.io/jarvis/ · **Repo:** https://github.com/kshyp7/jarvis

Jarvis is a **Claude Code plugin**: one assistant, Jarvis, leading a team of 8 specialist agents. It's for anyone who uses Claude Code. That includes developers, experts in a hurry, founders, project managers, and people who don't know IT roles.

You talk only to Jarvis. It reads your request 2–3 times, asks only the questions that matter, and covers the gaps you didn't mention. Small work it does itself; bigger work goes to the right specialist. It checks the result, watches token use, and gets better the more you use it.

```
jarvis fix the conflicts
jarvis login page is not working
jarvis the client sent this email, what is the issue: <paste>
jarvis check that bulk upload works on the orders page
jarvis test the auth module
jarvis team | status | budget | upgrade | init | doc <type> | advise
```

## Install

You need Claude Code (CLI, desktop app or IDE extension) and `python3`, which macOS and most Linux machines already have.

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

### Update and remove
| | Option A (plugin menu) | Option B (git clone) |
|---|---|---|
| Update | `/plugin` → update Jarvis | `cd ~/.claude/skills/jarvis && git pull` |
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

## What you get
- **One assistant, one name.** Start a message with "jarvis" and it takes over every time. A small hook makes sure of that.
- **Gap filling.** Jarvis looks at your request the way a BA, QA, security reviewer, designer, DevOps engineer and the client would. It handles what you didn't mention, like the missing test or the client's real question, and tells you in one line.
- **8 specialists:** coder, QA, BA, UI/UX, DevOps, reviewer, BDE (proposals and estimates), analyst. Each gets a tight brief and a budget, and stops and reports instead of looping.
- **Automatic project setup.** The first time you use Jarvis in a project, it scans it, picks the team and writes a short brief in `.claude/jarvis-project.md`. Then it does what you asked. It refreshes the brief when your dependency or build files change.
- **Token control.**
  - Small tasks never start agents.
  - If the same approach fails twice, Jarvis changes approach.
  - A guard warns on repeated actions and blocks real loops.
  - Every 500k full-price tokens, Jarvis tells you the running total.
  - `jarvis budget` shows where the tokens went.
- **It learns.** Jarvis improves its own rules and its specialists' rules without asking, and logs every change. It never touches agents or skills it didn't create.
- **Human side.** Mentor, friend-and-advisor and team-lead modes. It matches how you talk: short for experts, plain words and the "why" for people outside IT.

## Where things live

```
jarvis/                        the plugin (shared, replaced on update; Jarvis never edits it)
  .claude-plugin/              plugin.json, marketplace.json, icon.png
  SKILL.md                     the operating loop: read 2–3x → size → fill gaps → ask → delegate → budget → verify → report → grow
  references/                  persona, team routing, token rules, playbooks, documents, project setup, self-improvement
  agents/                      jarvis-coder, -qa, -ba, -uiux, -devops, -reviewer, -bde, -analyst
  hooks/hooks.json             wires the scripts below into Claude Code
  scripts/
    jarvis_prompt.py           "jarvis …" always reaches Jarvis
    jarvis_session.py          creates your personal folder; sets up new projects automatically
    jarvis_guard.py            loop guard + real token alerts
    jarvis_tokens.py           token report (`jarvis budget`)
    scan_project.sh            cheap read-only project summary
  templates/                   agent brief, new-agent and new-skill templates, memory seed
  docs/                        the "How Jarvis works" page (GitHub Pages)

~/.claude/jarvis/              your personal Jarvis (created automatically; updates never touch it)
  rules.md                     rules Jarvis learned for you; they override the defaults
  agent-notes/<agent>.md       extra rules for each specialist
  memory/learnings.md          your preferences, project notes, routing and token lessons
  memory/changelog.md          every change Jarvis made to itself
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
| `JARVIS_AUTO_SETUP=0` | on | Turn off automatic project setup |
| `JARVIS_TOKEN_STEP` | 500000 | Full-price tokens between token alerts |
| `JARVIS_GUARD_REPEAT_WARN` / `_BLOCK` | 3 / 5 | Identical tool calls before a warning or a block |
| `JARVIS_GUARD_SOFT` | 150 | Tool calls before a "pause and check" nudge |
| `JARVIS_GUARD_OFF=1` | off | Turn the guard off |
| `JARVIS_PRICE` | unset | `in,out,cache_write,cache_read` USD per million tokens, to show a cost estimate in `jarvis budget` |
| `JARVIS_HOME` | `~/.claude/jarvis` | Where your personal Jarvis lives |

Specialists use the `sonnet` model by default, and `opus` for the reviewer. Change the `model:` line in an agent file if you maintain your own fork.

## Requirements
- Claude Code, signed in
- `python3` (for the hooks)
- macOS or Linux. Windows works under WSL; native Windows isn't tested.

## Licence
MIT © 2026 Kashyap. See [LICENSE](LICENSE).
