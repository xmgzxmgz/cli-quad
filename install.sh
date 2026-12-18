#!/usr/bin/env bash
# CLI Quad installer (macOS)
# Usage: ./install.sh [--dry-run]
#   installs scripts to ~/.local/bin, config to ~/.config/cli-quad, builds ~/Applications/CLI Quad.app
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"
CFG_DIR="$HOME/.config/cli-quad"
APP_NAME="CLI Quad"
APP="$HOME/Applications/$APP_NAME.app"
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

say()  { printf "\033[1;36m▸\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33m!\033[0m %s\n" "$*"; }
run()  { if [ "$DRY" = "1" ]; then printf "  [dry-run] %s\n" "$*"; else "$@"; fi; }

if [ "$DRY" = "1" ]; then
  say "Dry run — no changes will be made"
fi

say "Installing scripts to $BIN"
run mkdir -p "$BIN/themes" "$CFG_DIR/themes" "$APP/Contents/MacOS" "$APP/Contents/Resources"
for f in cb2-fullscreen.command cb2-launch.py cb2-restart-pane.sh cb2-splash.py cb2_badges.json config.default.json; do
  run cp "$ROOT/bin/$f" "$BIN/$f"
done
run cp -R "$ROOT/bin/themes/." "$BIN/themes/"
run chmod +x "$BIN/cb2-fullscreen.command" "$BIN/cb2-launch.py" "$BIN/cb2-restart-pane.sh" "$BIN/cb2-splash.py"

if [ ! -f "$CFG_DIR/config.json" ]; then
  say "Writing default config → $CFG_DIR/config.json"
  run cp "$ROOT/bin/config.default.json" "$CFG_DIR/config.json"
else
  say "Keeping existing config ($CFG_DIR/config.json)"
fi

say "Building $APP"
run cp "$ROOT/docs/icon.icns" "$APP/Contents/Resources/app.icns"
if [ "$DRY" = "0" ]; then
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>CLI Quad</string>
  <key>CFBundleDisplayName</key><string>CLI Quad</string>
  <key>CFBundleIdentifier</key><string>io.github.xmgzxmgz.cliquad</string>
  <key>CFBundleVersion</key><string>2.0.0</string>
  <key>CFBundleShortVersionString</key><string>2.0.0</string>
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
# Fullscreen, permission fallback and tmux are handled by cb2-launch.py
exec /usr/bin/open -a Terminal "$HOME/.local/bin/cb2-fullscreen.command"
LAUNCH
chmod +x "$APP/Contents/MacOS/launcher"
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true
fi

# ---- dependency checks ----
say "Checking dependencies"
for c in python3 tmux; do
  if ! command -v "$c" >/dev/null 2>&1; then
    warn "$c not found"
    if [ "$c" = "tmux" ] && command -v brew >/dev/null 2>&1 && [ -t 0 ] && [ "$DRY" = "0" ]; then
      printf "Install tmux with Homebrew now? [y/N] "; read -r a || a=""
      case "$a" in y|Y|yes|YES) brew install tmux ;; esac
    fi
  fi
done
for c in pi codex claude codebuddy; do
  command -v "$c" >/dev/null 2>&1 || warn "$c not found on PATH — its pane will show 'command not found' (edit $CFG_DIR/config.json to change commands)"
done

# ---- optional Dock pin ----
if [ -t 0 ] && [ "$DRY" = "0" ]; then
  printf "Pin %s to Dock? [y/N] " "$APP_NAME"
  read -r ans || ans=""
  case "$ans" in
    y|Y|yes|YES)
      python3 - "$APP" <<'PY'
import plistlib, os, sys, time, urllib.parse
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
def is_ours(a):
    td = a.get("tile-data", {})
    return td.get("bundle-identifier") == "io.github.xmgzxmgz.cliquad" or td.get("file-label") == "CLI Quad"
if any(is_ours(a) for a in apps):
    print("already pinned")
else:
    apps.append({"tile-type": "file-tile",
                 "tile-data": {"file-label": "CLI Quad", "bundle-identifier": "io.github.xmgzxmgz.cliquad",
                               "file-data": {"_CFURLString": url, "_CFURLStringType": 15}}})
    with open(prefs, "wb") as f:
        plistlib.dump(d, f, fmt=fmt)
    print("pinned to Dock")
PY
      killall Dock 2>/dev/null || true
      ;;
  esac
fi

say "Done. Open $APP (or click the Dock icon)."
say "Config: $CFG_DIR/config.json · Themes: $CFG_DIR/themes/ · Default theme pack: minimal / default"
warn "First click will prompt for Automation (control Terminal/System Events) and Accessibility — needed for the automatic fullscreen shortcut. If denied, CLI Quad fills the screen with window bounds instead."
