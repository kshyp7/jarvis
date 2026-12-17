#!/usr/bin/env python3
"""
jarvis-mode: when Jarvis steps in.

  auto   (default) Jarvis looks at every message and takes the ones in its area:
         building or fixing things in a project, testing, review, deploys, client emails,
         requirements, estimates, proposals and project documents. Quick questions,
         short follow-ups and chat get plain Claude Code.
  named  Jarvis steps in only when you address it ("jarvis ...", "hey jarvis, ...").

  jarvis_mode.py            show the current mode
  jarvis_mode.py auto|named set it (saved in ~/.claude/jarvis/mode)

JARVIS_MODE=auto|named overrides the saved mode.
"""
import os
import sys

HOME = os.path.expanduser(os.environ.get("JARVIS_HOME", "~/.claude/jarvis"))
PATH = os.path.join(HOME, "mode")
MODES = ("auto", "named")


def get():
    env = (os.environ.get("JARVIS_MODE") or "").strip().lower()
    if env in MODES:
        return env
    try:
        with open(PATH) as f:
            m = f.read().strip().lower()
        if m in MODES:
            return m
    except Exception:
        pass
    return "auto"


def main():
    args = [a.lower() for a in sys.argv[1:]]
    if args and args[0] in MODES:
        os.makedirs(HOME, exist_ok=True)
        with open(PATH, "w") as f:
            f.write(args[0] + "\n")
        print(f"Jarvis mode is now: {args[0]}")
        if os.environ.get("JARVIS_MODE"):
            print(f"Note: the JARVIS_MODE environment variable ({os.environ['JARVIS_MODE']}) still overrides this.")
    elif args:
        print("Usage: jarvis_mode.py [auto|named]")
        return 1
    else:
        print(f"Jarvis mode: {get()}")
    print("  auto  = Jarvis takes requests in its area (project work, testing, review, deploys, client and "
          "document work); quick questions get plain Claude Code")
    print("  named = Jarvis steps in only when you say \"jarvis ...\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
