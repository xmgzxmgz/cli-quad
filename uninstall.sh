#!/usr/bin/env bash
# Uninstall CLI Quad
set -euo pipefail
BIN="$HOME/.local/bin"
APP="$HOME/Applications/CLI Quad.app"
rm -rf "$APP"
rm -f "$BIN/cb2-fullscreen.command" "$BIN/cb2-splash.py" "$BIN/cb2_badges.json"
echo "Removed CLI Quad app and scripts. (Dock icon can be dragged out; a backup of dock plist is in ~/.local/share/cli-quad/)"
