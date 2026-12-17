#!/usr/bin/env python3
"""
jarvis-tokens: real token usage for a Claude Code session, read from the session
transcript Claude Code already writes (~/.claude/projects/<project>/<session>.jsonl).

  jarvis_tokens.py report                 latest session of the current folder
  jarvis_tokens.py report <file.jsonl>    a specific session
  jarvis_tokens.py report --cwd <dir>     latest session of another folder

"Fresh" tokens = input + cache writes + output: the part that costs full price.
Cache reads are listed separately; they are much cheaper.
Optional cost estimate: set JARVIS_PRICE="in,out,cache_write,cache_read" in USD per
million tokens for your model (check current pricing; Jarvis doesn't guess prices).
"""
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

PROJECTS = os.path.expanduser("~/.claude/projects")


def fresh(u):
    return (u.get("input_tokens", 0) or 0) + (u.get("cache_creation_input_tokens", 0) or 0) + (u.get("output_tokens", 0) or 0)


def project_dir(cwd):
    return os.path.join(PROJECTS, re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(cwd)))


def latest_transcript(cwd):
    files = glob.glob(os.path.join(project_dir(cwd), "*.jsonl"))
    return max(files, key=os.path.getmtime) if files else None


def read_lines(path, offset=0):
    """Yield (parsed_json, end_offset) from offset; skips bad lines."""
    with open(path, "rb") as f:
        f.seek(offset)
        for raw in f:
            offset += len(raw)
            try:
                yield json.loads(raw), offset
            except Exception:
                continue


def usage_entries(path, offset=0):
    """Yield (message_id, usage, model, is_sidechain, end_offset). Same id may repeat: keep the last."""
    for d, off in read_lines(path, offset):
        m = d.get("message")
        if d.get("type") == "assistant" and isinstance(m, dict) and m.get("usage"):
            yield m.get("id") or d.get("uuid"), m["usage"], m.get("model", "?"), bool(d.get("isSidechain")), off


def analyse(path):
    msgs = {}  # id -> (usage, model, agent)
    tools = Counter()
    result_chars = Counter()
    biggest = []
    id_to_tool = {}

    def scan(file, agent):
        for d, _ in read_lines(file):
            m = d.get("message")
            if not isinstance(m, dict):
                continue
            if d.get("type") == "assistant":
                a = agent or ("subagent" if d.get("isSidechain") else "main")
                if m.get("usage"):
                    msgs[(file, m.get("id") or d.get("uuid"))] = (m["usage"], m.get("model", "?"), a)
                for c in m.get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        tools[c.get("name", "?")] += 1
                        id_to_tool[c.get("id")] = c.get("name", "?")
            elif d.get("type") == "user":
                for c in (m.get("content") if isinstance(m.get("content"), list) else []):
                    if isinstance(c, dict) and c.get("type") == "tool_result":
                        n = len(json.dumps(c.get("content", ""), default=str))
                        name = id_to_tool.get(c.get("tool_use_id"), "?")
                        result_chars[name] += n
                        biggest.append((n, name))

    scan(path, None)
    for sub in sorted(glob.glob(os.path.join(path[:-6], "subagents", "*.jsonl"))):
        name = None
        for d, _ in read_lines(sub):
            name = d.get("agentType") or d.get("subagent_type") or d.get("agentName")
            if name:
                break
        scan(sub, name or os.path.basename(sub)[:-6])
    return msgs, tools, result_chars, sorted(biggest, reverse=True)[:5]


def fmt(n):
    return f"{n/1e6:.2f}M" if n >= 1e6 else f"{n/1e3:.1f}k" if n >= 1e3 else str(n)


def report(path):
    msgs, tools, result_chars, biggest = analyse(path)
    tot = Counter()
    by_agent = defaultdict(Counter)
    by_model = Counter()
    for u, model, agent in msgs.values():
        for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
            tot[k] += u.get(k, 0) or 0
        by_agent[agent]["fresh"] += fresh(u)
        by_agent[agent]["replies"] += 1
        by_model[model] += fresh(u)
    f_total = tot["input_tokens"] + tot["cache_creation_input_tokens"] + tot["output_tokens"]
    print(f"Jarvis token report — {os.path.basename(path)}")
    print(f"  model replies: {len(msgs)}   tool calls: {sum(tools.values())}")
    print(f"  fresh tokens (full price): {fmt(f_total)}  = input {fmt(tot['input_tokens'])} + cache writes {fmt(tot['cache_creation_input_tokens'])} + output {fmt(tot['output_tokens'])}")
    print(f"  cache reads (cheap):       {fmt(tot['cache_read_input_tokens'])}")
    price = os.environ.get("JARVIS_PRICE")
    if price:
        try:
            pin, pout, pw, pr = (float(x) for x in price.split(","))
            cost = (tot["input_tokens"] * pin + tot["output_tokens"] * pout + tot["cache_creation_input_tokens"] * pw + tot["cache_read_input_tokens"] * pr) / 1e6
            print(f"  estimated cost: ${cost:.2f} (from JARVIS_PRICE)")
        except ValueError:
            print("  JARVIS_PRICE is not 4 comma-separated numbers; skipping cost")
    if len(by_agent) > 1 or "main" not in by_agent:
        print("  by agent:")
        for a, c in sorted(by_agent.items(), key=lambda x: -x[1]["fresh"]):
            print(f"    {a:<22} {fmt(c['fresh']):>8} fresh  ({c['replies']} replies)")
    if len(by_model) > 1:
        print("  by model: " + ", ".join(f"{m} {fmt(n)}" for m, n in by_model.most_common()))
    if tools:
        print("  tools used: " + ", ".join(f"{t} ×{n}" for t, n in tools.most_common(8)))
    if result_chars:
        print("  tool output read back into context (≈tokens): " + ", ".join(f"{t} {fmt(n//4)}" for t, n in result_chars.most_common(5)))
    if biggest:
        print("  biggest single tool outputs (≈tokens): " + ", ".join(f"{t} {fmt(n//4)}" for n, t in biggest))
    print("  Tip: big tool outputs and repeated reads are the usual waste — read line ranges, grep first.")


def main():
    args = sys.argv[1:]
    if not args or args[0] != "report":
        print(__doc__)
        return 1
    if len(args) > 1 and args[1] == "--cwd":
        path = latest_transcript(args[2] if len(args) > 2 else ".")
    elif len(args) > 1:
        path = args[1]
    else:
        path = latest_transcript(".")
    if not path or not os.path.exists(path):
        print("No Claude Code session transcript found for this folder yet.")
        return 1
    report(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
