#!/usr/bin/env bash
# Install (or update) the issue reply watcher as a per-user launchd job. See docs/issue-watch.md.
set -euo pipefail

source_root="$(cd "$(dirname "$0")/.." && pwd -P)"
# The main checkout, even when run from a worktree: issue worktrees are created under it.
checkout="$(dirname "$(git -C "$source_root" rev-parse --path-format=absolute --git-common-dir)")"
state="$HOME/.local/state/pals-issue-watch"
label=dev.pals.issue-watch
plist="$HOME/Library/LaunchAgents/$label.plist"

mkdir -p "$state" "$(dirname "$plist")"
cp "$source_root/pals-scripts/issue_watch.py" "$state/issue_watch.py"
python3 - "$plist" "$label" "$state" "$checkout" "$(command -v python3)" "$(command -v claude)" "$PATH" <<'PY'
import plistlib
import sys

plist, label, state, checkout, python, claude, path = sys.argv[1:]
with open(plist, "wb") as output:
    plistlib.dump({
        "Label": label,
        "ProgramArguments": [python, f"{state}/issue_watch.py", "--checkout", checkout, "--claude", claude],
        "EnvironmentVariables": {"PATH": path},
        "RunAtLoad": True,
        "KeepAlive": True,
        "AbandonProcessGroup": True,
        "StandardOutPath": f"{state}/watch.log",
        "StandardErrorPath": f"{state}/watch.log",
    }, output)
PY
launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
echo "installed $label (checkout: $checkout, log: $state/watch.log)"
