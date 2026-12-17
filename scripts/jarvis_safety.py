#!/usr/bin/env python3
"""
jarvis-safety: a Claude Code PreToolUse hook (Bash) — a safety net for risky commands.

It never blocks and never approves. When a command looks destructive or would commit
a secret, it asks Claude Code to show the user a permission prompt ("ask") with a
plain-words reason, so the user decides. Everything else passes untouched.

Asks before:
  - force-push, `git reset --hard`, `git clean -f`, deleting branches, discarding all changes
  - `rm -rf` on /, ~, the project folder itself, `*`, or anything outside the project
  - SQL that drops or empties data: DROP TABLE/DATABASE/SCHEMA, TRUNCATE, DELETE without WHERE
  - a `git commit` whose changes add something that looks like a secret (API key, token,
    private key) or a secrets file (.env, *.pem, id_rsa, credentials.json …)

Limits, on purpose: it reads the command TEXT. Indirect forms (eval, `bash -c "$(...)"`,
encoded or generated commands, scripts that do the deleting) get past it. It is an extra
warning layer, not a security boundary: Claude Code's permission settings are the real
protection. tests/test_hooks.py lists the known gaps.

JARVIS_SAFETY=0 turns it off. Any error -> silent (the command runs as normal).
"""
import json
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

GIT_RISKS = [
    (r"\bgit\s+push\b[^|;&]*\s(--force(?!-with-lease)\b|-f\b|--force-with-lease\b|\+\S+)", "force-push rewrites history on the remote; teammates can lose work"),
    (r"\bgit\s+push\b[^|;&]*\s(--delete\b|-d\b|:\S+)", "deletes a branch or tag on the remote"),
    (r"\bgit\s+reset\b[^|;&]*--hard\b", "`git reset --hard` throws away uncommitted changes for good"),
    (r"\bgit\s+clean\b[^|;&]*\s-\w*f", "`git clean -f` permanently deletes untracked files"),
    (r"\bgit\s+branch\b[^|;&]*\s-D\b", "force-deletes a branch, even if it isn't merged"),
    (r"\bgit\s+(checkout|restore)\s+(--\s+)?\.(\s|$)", "discards all uncommitted changes in the folder"),
    (r"\bgit\s+stash\s+(drop|clear)\b", "permanently deletes stashed work"),
]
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
    (r"(?i)\b(?:api[_-]?key|secret|password|passwd|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*[\"'][^\"'\s$<>{}]{12,}[\"']",
     "a hard-coded password or key"),
]
SECRET_FILES = re.compile(
    r"(^|/)(\.env(?!\.(example|sample|template|dist)$)(\.[\w-]+)?|[^/]+\.(pem|p12|pfx|key|keystore|jks)|"
    r"id_(rsa|dsa|ecdsa|ed25519)|credentials\.json|service-account[^/]*\.json|\.npmrc|\.pypirc)$", re.I)


TEMP_DIRS = {"/tmp", "/var/tmp", "/var/folders", os.environ.get("TMPDIR") or "/tmp"}


def ask(reason):
    from jarvis_stats import bump
    bump("risky_commands_caught")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": f"[jarvis safety] {reason}. Allow only if you're sure.",
    }}))
    return 0


def rm_risk(cmd, cwd):
    """Reason if an `rm -r -f` targets something outside the project or the project itself."""
    for part in re.split(r"&&|\|\||;|\|", cmd):
        try:
            words = shlex.split(part)
        except ValueError:
            continue
        while words and words[0] in ("sudo", "command", "nohup", "time"):
            words = words[1:]
        if not words or os.path.basename(words[0]) != "rm":
            continue
        flags = "".join(w.lstrip("-") for w in words[1:] if w.startswith("-") and not w.startswith("--")) + \
            " ".join(w for w in words[1:] if w.startswith("--"))
        if not (("r" in flags or "R" in flags or "recursive" in flags) and ("f" in flags or "force" in flags)):
            continue
        for t in (w for w in words[1:] if not w.startswith("-")):
            if t.startswith(("$TMPDIR", "${TMPDIR}")):
                continue
            if t in ("*", ".", "./", "./*", "~", "/", "$HOME", "${HOME}") or t.startswith(("$", "~/", "..")):
                return f"`rm -rf {t}` can delete far more than intended"
            full = os.path.realpath(os.path.join(cwd, os.path.expanduser(t)))
            if any(full.startswith(os.path.realpath(d) + os.sep) for d in TEMP_DIRS):
                continue  # scratch space
            if full == cwd or not full.startswith(cwd + os.sep):
                return f"`rm -rf {t}` deletes something outside this project"
    return None


def git(args, cwd):
    try:
        return subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return ""


def secret_risk(cmd, cwd):
    """Reason if a `git commit` in this command would commit a secret."""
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
    return None


def main():
    if os.environ.get("JARVIS_SAFETY") == "0":
        return 0
    data = json.load(sys.stdin)
    if data.get("tool_name") != "Bash":
        return 0
    cmd = str((data.get("tool_input") or {}).get("command", ""))
    if not cmd.strip():
        return 0
    cwd = os.path.realpath(data.get("cwd") or os.getcwd())
    for pat, why in GIT_RISKS:
        if re.search(pat, cmd):
            return ask(why)
    low = cmd.lower()
    if re.search(r"\b(psql|mysql|mariadb|sqlite3|sqlcmd|mongo|mongosh|redis-cli|prisma|knex|sequelize|rails|manage\.py|artisan)\b|\.sql\b|<<", low):
        for pat, why in SQL_RISKS:
            if re.search(pat, low):
                return ask(why)
    why = rm_risk(cmd, cwd) or secret_risk(cmd, cwd)
    if why:
        return ask(why)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
