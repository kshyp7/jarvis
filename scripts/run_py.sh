#!/usr/bin/env bash
# Runs a Jarvis hook script with whichever working Python this machine has
# (python3, then python). Skips the Windows Store "python" stub, which only
# opens the Store. No Python at all -> exit 0 silently, so Claude Code keeps
# working and shows no hook error on every tool call.
# Usage: run_py.sh <script.py> [args...]
case "$0" in */*) dir="${0%/*}" ;; *) dir=. ;; esac
script="$1"; shift
for p in python3 python; do
  c="$(command -v "$p" 2>/dev/null)" || continue
  case "$c" in *WindowsApps*) continue ;; esac
  exec "$c" "$dir/$script" "$@"
done
exit 0
