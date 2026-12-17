#!/usr/bin/env python3
"""
jarvis-safety: a Claude Code PreToolUse hook (Bash) — a safety net for risky commands.

It never blocks and never approves. When a command could really lose work or leak a
secret, it asks Claude Code to show the user a permission prompt ("ask") with a
plain-words reason, so the user decides. Everything else passes untouched.

It asks only when something can actually be lost, so routine work stays quiet:
  - force-push or remote branch delete            -> only for shared branches (main, master,
                                                     develop, release/*, staging, production …)
  - `git reset --hard`                             -> only if it drops uncommitted changes or commits
  - `git clean -f`                                 -> only if there are untracked files to delete
  - `git checkout -- .` / `git restore .`          -> only if there are changes to discard
  - `git branch -D`                                -> only for branches not merged and not pushed
  - `git stash drop/clear`                         -> always (stashes can't be recovered)
  - `rm -rf`                                       -> only for /, your home folder, the project
                                                     itself, unknown $VARIABLES, or paths outside
                                                     the project; temp folders and caches (Xcode
                                                     DerivedData, ~/.cache, ~/Library/Caches …) are fine
  - SQL that drops or empties data: DROP TABLE/DATABASE/SCHEMA, TRUNCATE, DELETE without WHERE
  - a `git commit` that adds a likely secret (API key, token, private key, real-looking
    password) or a secrets file (.env, *.pem, id_rsa, credentials.json …)
Once you allow a command, the same command in the same folder isn't asked again this session.

Limits, on purpose: it reads the command TEXT. Indirect forms (eval, `bash -c "$(...)"`,
encoded or generated commands, scripts that do the deleting) get past it. It is an extra
warning layer, not a security boundary: Claude Code's permission settings are the real
protection. tests/test_hooks.py lists the known gaps.

JARVIS_SAFETY=0 turns it off. Any error -> silent (the command runs as normal).
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HOME = os.path.realpath(os.path.expanduser("~"))
SHARED_BRANCH = re.compile(
    r"^(main|master|trunk|develop|development|dev|staging|stage|prod|production|live|"
    r"release|releases?/.+|release-.+|hotfix/.+|gh-pages)$", re.I)
TEMP_DIRS = [os.path.realpath(d) for d in ("/tmp", "/var/tmp", "/var/folders", os.environ.get("TMPDIR") or "/tmp")]
CACHE_DIRS = [os.path.realpath(os.path.expanduser(d)) for d in (
    "~/Library/Developer/Xcode/DerivedData", "~/Library/Developer/CoreSimulator/Caches", "~/Library/Caches",
    "~/.cache", "~/.npm/_cacache", "~/.npm/_npx", "~/.gradle/caches", "~/.cocoapods/repos/trunk",
    "~/.pub-cache/hosted", "~/.cargo/registry/cache", "~/go/pkg/mod/cache")]
SQL_RISKS = [
    (r"\bdrop\s+(table|database|schema|collection)\b", "drops a table/database: the data is gone unless there's a backup"),
    (r"\btruncate\s+(table\s+)?\w", "empties a table"),
    (r"\bdelete\s+from\s+[\w.\"`]+\s*(;|\"|'|$)", "DELETE without a WHERE clause removes every row"),
    (r"\.drop\(\)|\bdropDatabase\(\)|\bflushall\b|\bflushdb\b", "wipes a collection or database"),
]
SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "an AWS access key"),
    (r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----", "a private key"),
    (r"\bsk-ant-[A-Za-z0-9_-]{20,}", "an Anthropic API key"),
    (r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}", "an OpenAI-style API key"),
    (r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}", "a GitHub token"),
    (r"\bxox[abprs]-[A-Za-z0-9-]{10,}", "a Slack token"),
    (r"\bAIza[0-9A-Za-z_-]{35}\b", "a Google API key"),
    (r"\b[rs]k_live_[0-9A-Za-z]{20,}", "a Stripe live key"),
    (r"\bnpm_[A-Za-z0-9]{36}\b", "an npm token"),
]
# Generic "password = '...'" lines: only real-looking values, not obvious placeholders.
GENERIC_SECRET = re.compile(
    r"(?i)\b(?:api[_-]?key|secret|password|passwd|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*[\"']([^\"'\s$<>{}]{12,})[\"']")
PLACEHOLDER = re.compile(r"(?i)example|sample|dummy|test|fake|mock|changeme|change[_-]me|placeholder|your[_-]|xxx|\*\*\*|redacted|todo|<|\.\.\.")
SECRET_FILES = re.compile(
    r"(^|/)(\.env(?!\.(example|sample|template|dist)$)(\.[\w-]+)?|[^/]+\.(pem|p12|pfx|key|keystore|jks)|"
    r"id_(rsa|dsa|ecdsa|ed25519)|credentials\.json|service-account[^/]*\.json)$", re.I)
WRAPPERS = {"sudo", "command", "nohup", "time", "env", "exec", "xargs"}


# ---------- helpers ----------

def git(args, cwd):
    try:
        p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=3)
        return p.stdout if p.returncode == 0 else ""
    except Exception:
        return ""


def git_ok(args, cwd):
    try:
        return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, timeout=3).returncode == 0
    except Exception:
        return False


def under(path, roots):
    return any(path == r or path.startswith(r.rstrip(os.sep) + os.sep) for r in roots)


def approval_key(command, cwd):
    """Same command in the same folder = same approval (shared with jarvis_guard.py post)."""
    return hashlib.sha1(json.dumps([command, os.path.realpath(cwd or ".")]).encode()).hexdigest()[:16]


def segments(cmd):
    """Split a shell line into simple commands (good enough for safety checks)."""
    return [s for s in re.split(r"&&|\|\||;|\||\n", cmd) if s.strip()]


def expand(word, env):
    """Expand $VAR/${VAR} and ~ from known values; None if something stays unknown."""
    def sub(m):
        name = m.group(1) or m.group(2)
        return env.get(name, "\0")
    out = re.sub(r"\$\{(\w+)\}|\$(\w+)", sub, word)
    if "\0" in out or "$(" in word or "`" in word:
        return None
    return os.path.expanduser(out)


# ---------- git ----------

def current_branch(cwd):
    return git(["rev-parse", "--abbrev-ref", "HEAD"], cwd).strip() or None


def dirty(cwd, paths=None):
    return bool(git(["status", "--porcelain", "--untracked-files=no", "--"] + (paths or []), cwd).strip())


def git_risk(argv, cwd):
    args = argv[1:]
    while args and args[0] in ("-C", "-c"):  # git -C dir / -c key=val
        if args[0] == "-C" and len(args) > 1:
            cwd = os.path.realpath(os.path.join(cwd, os.path.expanduser(args[1])))
        args = args[2:]
    if not args:
        return None
    sub, rest = args[0], args[1:]
    opts = [a for a in rest if a.startswith("-")]
    pos = [a for a in rest if not a.startswith("-")]

    if sub == "push":
        force = any(o in ("-f", "--force") or o.startswith("--force-with-lease") for o in opts) or any(p.startswith("+") for p in pos[1:])
        delete = any(o in ("-d", "--delete") for o in opts) or any(p.startswith(":") for p in pos[1:])
        if "--mirror" in opts or ("--all" in opts and force):
            return "makes the remote match this copy exactly, rewriting or deleting its branches"
        if not (force or delete):
            return None
        dests = []
        for r in pos[1:]:
            r = r.lstrip("+")
            dst = r.split(":", 1)[1] if ":" in r else r
            dst = re.sub(r"^refs/heads/", "", dst)
            dests.append(current_branch(cwd) if dst in ("HEAD", "@") else dst)
        if not dests:
            dests = [current_branch(cwd)]
        risky = [d for d in dests if d is None or SHARED_BRANCH.match(d)]
        if not risky:
            return None  # your own feature branch: routine after a rebase
        name = risky[0] or "the current branch"
        if delete and not force:
            return f"deletes the shared branch `{name}` on the remote"
        return f"force-push to the shared branch `{name}` rewrites history; teammates can lose work"

    if sub == "reset" and "--hard" in opts:
        target = pos[0] if pos else "HEAD"
        lose_changes = dirty(cwd)
        lose_commits = target not in ("HEAD", "@") and not git_ok(["merge-base", "--is-ancestor", "HEAD", target], cwd)
        if lose_changes and lose_commits:
            return f"`git reset --hard {target}` throws away uncommitted changes and commits not in `{target}`"
        if lose_changes:
            return "`git reset --hard` throws away your uncommitted changes for good"
        if lose_commits:
            return f"`git reset --hard {target}` drops commits that aren't in `{target}`"
        return None

    if sub == "clean":
        letters = "".join(o.lstrip("-") for o in opts if re.match(r"^-[a-zA-Z]+$", o))
        if not ("f" in letters or "--force" in opts) or "n" in letters or "--dry-run" in opts:
            return None
        keep = "".join(c for c in letters if c in "dxX")
        files = git(["clean", "-n"] + (["-" + keep] if keep else []) + (["--"] + pos if pos else []), cwd).splitlines()
        if not files:
            return None
        names = ", ".join(f.replace("Would remove ", "") for f in files[:3])
        return f"`git clean` permanently deletes {len(files)} untracked file(s), e.g. {names}"

    if sub in ("checkout", "restore"):
        everything = any(p in (".", ":/", "*") for p in pos)
        if not everything:
            return None
        if sub == "checkout" and "--" not in rest and pos[0] != ".":
            return None  # `git checkout branch .`-style forms: leave to normal git safety
        if sub == "restore" and "--staged" in opts and "--worktree" not in opts and "-W" not in opts:
            return None  # only unstages
        return "discards all your uncommitted changes" if dirty(cwd) else None

    if sub == "branch":
        force_del = "-D" in opts or (("-d" in opts or "--delete" in opts) and ("-f" in opts or "--force" in opts))
        if not force_del:
            return None
        merged = set(git(["branch", "--merged", "HEAD", "--format=%(refname:short)"], cwd).split())
        for b in pos:
            if b in merged or git(["branch", "-r", "--contains", b], cwd).strip():
                continue  # merged here or pushed somewhere: nothing is lost
            return f"force-deletes `{b}`, which has commits that aren't merged or pushed anywhere"
        return None

    if sub == "stash" and pos[:1] in (["drop"], ["clear"]):
        return "permanently deletes stashed work"
    return None


# ---------- rm ----------

def rm_risk(argv, cwd, project, env):
    flags = "".join(w.lstrip("-") for w in argv[1:] if re.match(r"^-[a-zA-Z]+$", w))
    longs = [w for w in argv[1:] if w.startswith("--")]
    if not (("r" in flags or "R" in flags or "--recursive" in longs) and ("f" in flags or "--force" in longs)):
        return None
    for t in (w for w in argv[1:] if not w.startswith("-")):
        x = expand(t, env)
        if x is None:
            return f"can't tell what `{t}` points to, so `rm -rf` on it could delete anything"
        # a glob deletes inside its folder: judge the folder
        base = re.split(r"[*?\[]", x, 1)[0]
        globbed = base != x
        if globbed:
            base = base if base.endswith("/") or base == "" else os.path.dirname(base)
        full = os.path.realpath(os.path.join(cwd, base or "."))
        if full == "/" or full == HOME or HOME.startswith(full.rstrip("/") + "/"):
            return f"`rm -rf {t}` can delete far more than intended"
        if full == project or project.startswith(full.rstrip("/") + "/"):
            return f"`rm -rf {t}` deletes this whole project"
        if under(full, [project]) or under(full, TEMP_DIRS) or under(full, CACHE_DIRS):
            continue
        return f"`rm -rf {t}` deletes something outside this project"
    return None


# ---------- secrets ----------

def secret_risk(cmd, cwd):
    if not re.search(r"\bgit\s+commit\b", cmd):
        return None
    adds_in_cmd = re.search(r"\bgit\s+add\b", cmd) or re.search(r"\bgit\s+commit\b[^|;&]*\s-\w*a", cmd)
    diff = git(["diff", "--cached", "-U0", "--no-color"], cwd)
    names = git(["diff", "--cached", "--name-only"], cwd).split()
    if adds_in_cmd:  # files the same command will stage
        diff += git(["diff", "-U0", "--no-color"], cwd)
        names += git(["diff", "--name-only"], cwd).split()
        if re.search(r"\bgit\s+add\s+(-A|--all|\.)(\s|$)", cmd):
            names += git(["ls-files", "--others", "--exclude-standard"], cwd).split()
    for n in names:
        if SECRET_FILES.search(n):
            return f"this commit would include `{n}`, which usually holds secrets"
    added = "\n".join(l[1:] for l in diff[:400000].splitlines() if l.startswith("+") and not l.startswith("+++"))
    for pat, what in SECRET_PATTERNS:
        if re.search(pat, added):
            return f"this commit adds what looks like {what}. Move it to an environment variable or secrets store"
    for m in GENERIC_SECRET.finditer(added):
        if not PLACEHOLDER.search(m.group(1)):
            return "this commit adds what looks like a hard-coded password or key. Move it to an environment variable or secrets store"
    return None


# ---------- main ----------

def risk(cmd, project):
    """Walk the command left to right, following `cd` and VAR=value, and return a reason or None."""
    env = {k: v for k, v in os.environ.items()}
    env.update(HOME=HOME, PWD=project)
    cwd = project
    low = cmd.lower()
    if re.search(r"\b(psql|mysql|mariadb|sqlite3|sqlcmd|mongo|mongosh|redis-cli|prisma|knex|sequelize|rails|manage\.py|artisan)\b|\.sql\b|<<", low):
        for pat, why in SQL_RISKS:
            if re.search(pat, low):
                return why
    for seg in segments(cmd):
        try:
            words = shlex.split(seg)
        except ValueError:
            continue
        if words[:1] == ["export"]:
            words = words[1:]
        while words and re.match(r"^\w+=", words[0]):  # VAR=value (alone or before a command)
            k, v = words[0].split("=", 1)
            env[k] = expand(v, env) or "\0"
            words = words[1:]
        while words and os.path.basename(words[0]) in WRAPPERS:
            words = words[1:]
            while words and words[0].startswith("-"):
                words = words[1:]
        if not words:
            continue
        prog = os.path.basename(words[0])
        if prog == "cd":
            dest = expand(words[1], env) if len(words) > 1 else HOME
            cwd = os.path.realpath(os.path.join(cwd, dest)) if dest and "\0" not in dest else cwd
            env["PWD"] = cwd
            continue
        why = git_risk(words, cwd) if prog == "git" else rm_risk(words, cwd, project, env) if prog == "rm" else None
        if why:
            return why
    return secret_risk(cmd, cwd)


def main():
    if os.environ.get("JARVIS_SAFETY") == "0":
        return 0
    data = json.load(sys.stdin)
    if data.get("tool_name") != "Bash":
        return 0
    cmd = str((data.get("tool_input") or {}).get("command", ""))
    if not cmd.strip():
        return 0
    project = os.path.realpath(data.get("cwd") or os.getcwd())
    why = risk(cmd, project)
    if not why:
        return 0

    # Already allowed this exact command here in this session? Don't ask again.
    from jarvis_guard import STATE_DIR, load, save
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(data.get("session_id", "default")))[:80]
    path = os.path.join(STATE_DIR, session + ".json")
    key = approval_key(cmd, project)
    state = load(path) if os.path.exists(path) else {"calls": 0, "fails": []}
    if key in state.get("safety_ok", []):
        return 0
    state["safety_asked"] = (state.get("safety_asked", []) + [key])[-50:]
    os.makedirs(STATE_DIR, exist_ok=True)
    save(path, state)

    from jarvis_stats import bump
    bump("risky_commands_caught")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": f"[jarvis safety] {why}. Allow only if you're sure.",
    }}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
