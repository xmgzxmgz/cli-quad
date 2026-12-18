#!/usr/bin/env bash
# CLI Quad installer (macOS)
# - installs launcher + animation into ~/.local/bin
# - builds ~/Applications/CLI Quad.app
# - optionally pins the app to the Dock
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"
APP_NAME="CLI Quad"
APP="$HOME/Applications/$APP_NAME.app"

say() { printf "\033[1;36m▸\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33m!\033[0m %s\n" "$*"; }

mkdir -p "$BIN" "$APP/Contents/MacOS" "$APP/Contents/Resources"

say "Installing scripts to $BIN"
cp "$ROOT/bin/cb2-fullscreen.command" "$BIN/"
cp "$ROOT/bin/cb2-splash.py" "$BIN/"
cp "$ROOT/bin/cb2_badges.json" "$BIN/"
chmod +x "$BIN/cb2-fullscreen.command" "$BIN/cb2-splash.py"

say "Building $APP"
cp "$ROOT/docs/icon.icns" "$APP/Contents/Resources/app.icns" 2>/dev/null || true
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>CLI Quad</string>
  <key>CFBundleDisplayName</key><string>CLI Quad</string>
  <key>CFBundleIdentifier</key><string>io.github.xmgzxmgz.cliquad</string>
  <key>CFBundleVersion</key><string>1.0.0</string>
  <key>CFBundleShortVersionString</key><string>1.0.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launcher</string>
  <key>CFBundleIconFile</key><string>app.icns</string>
  <key>LSUIElement</key><true/>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/launcher" <<'LAUNCH'
#!/bin/bash
# Open a Terminal window running the quad script, then toggle macOS fullscreen (⌃⌘F)
/usr/bin/open -a Terminal "$HOME/.local/bin/cb2-fullscreen.command"
sleep 1.2
/usr/bin/osascript <<'EOF'
try
  tell application "Terminal" to activate
  delay 0.3
  tell application "System Events"
    tell process "Terminal"
      keystroke "f" using {control down, command down}
    end tell
  end tell
end try
EOF
LAUNCH
chmod +x "$APP/Contents/MacOS/launcher"

# dependency check
say "Checking dependencies"
for c in tmux python3; do
  command -v "$c" >/dev/null 2>&1 || warn "$c not found — install it first (brew install $c)"
done
for c in pi codex claude codebuddy; do
  command -v "$c" >/dev/null 2>&1 || warn "$c not found on PATH — the corresponding pane will show 'command not found'"
done

# optional Dock pin
if [ -t 0 ]; then
  printf "Pin %s to Dock? [y/N] " "$APP_NAME"
  read -r ans || ans=""
  case "$ans" in
    y|Y|yes|YES)
      python3 - "$APP" <<'PY'
import plistlib, os, sys, time, urllib.parse, shutil
app = sys.argv[1]
prefs = os.path.expanduser("~/Library/Preferences/com.apple.dock.plist")
raw = open(prefs, "rb").read()
fmt = plistlib.FMT_BINARY if raw[:6] == b"bplist" else plistlib.FMT_XML
bkdir = os.path.expanduser("~/.local/share/cli-quad")
os.makedirs(bkdir, exist_ok=True)
open(os.path.join(bkdir, "dock-backup-%s.plist" % time.strftime("%Y%m%d-%H%M%S")), "wb").write(raw)
d = plistlib.loads(raw)
apps = d.setdefault("persistent-apps", [])
url = "file://" + urllib.parse.quote(os.path.abspath(app)) + "/"
if any("CLI%20Quad" in str(a.get("tile-data", {}).get("file-data", {}).get("_CFURLString", "")) or "CLI Quad" in str(a.get("tile-data", {}).get("file-label", "")) for a in apps):
    print("already pinned")
else:
    tile = {"tile-type": "file-tile",
            "tile-data": {"file-label": "CLI Quad", "bundle-identifier": "io.github.xmgzxmgz.cliquad",
                          "file-data": {"_CFURLString": url, "_CFURLStringType": 15}}}
    apps.append(tile)
    with open(prefs, "wb") as f:
        plistlib.dump(d, f, fmt=fmt)
    print("pinned to Dock")
PY
      killall Dock 2>/dev/null || true
      ;;
  esac
fi

say "Done. Open $APP (or click the Dock icon)."
warn "First click: allow Automation to control Terminal, and Accessibility (System Settings → Privacy & Security → Accessibility) for auto ⌃⌘F fullscreen."
