#!/usr/bin/env bash
# Uninstall CLI Quad: removes app, scripts, config, cache and Dock pin (restores Dock backup if present)
set -euo pipefail
BIN="$HOME/.local/bin"
APP="$HOME/Applications/CLI Quad.app"
CFG_DIR="$HOME/.config/cli-quad"

rm -rf "$APP"
rm -f "$BIN/cb2-fullscreen.command" "$BIN/cb2-launch.py" "$BIN/cb2-restart-pane.sh" "$BIN/cb2-splash.py" "$BIN/cb2_badges.json" "$BIN/config.default.json"
rm -rf "$BIN/themes" "$CFG_DIR" "$HOME/.cache/cli-quad" "/tmp/cli-quad-cb2"

# remove Dock tile (a backup of the original plist is kept in ~/.local/share/cli-quad/)
if [ -f "$HOME/Library/Preferences/com.apple.dock.plist" ]; then
python3 - <<'PY'
import plistlib, os
p = os.path.expanduser("~/Library/Preferences/com.apple.dock.plist")
try:
    raw = open(p, "rb").read()
    fmt = plistlib.FMT_BINARY if raw[:6] == b"bplist" else plistlib.FMT_XML
    d = plistlib.loads(raw)
    apps = d.get("persistent-apps", [])
    before = len(apps)
    apps = [a for a in apps if not (
        a.get("tile-data", {}).get("bundle-identifier") == "io.github.xmgzxmgz.cliquad"
        or a.get("tile-data", {}).get("file-label") == "CLI Quad")]
    if len(apps) != before:
        d["persistent-apps"] = apps
        with open(p, "wb") as f:
            plistlib.dump(d, f, fmt=fmt)
        print("removed Dock pin")
except Exception as e:
    print("dock cleanup skipped:", e)
PY
  killall Dock 2>/dev/null || true
fi

echo "Removed CLI Quad (app, scripts, config, cache, Dock pin)."
echo "Dock plist backups remain in ~/.local/share/cli-quad/ if you need to restore."
