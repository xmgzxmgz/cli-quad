#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI Quad orchestrator.

Flow: fullscreen (with permission fallback) -> tmux 2x2 at real terminal size ->
adaptive staggered launch -> explicit ready-marker files -> branded boot animation -> attach.

Options:
  --no-fullscreen   skip the osascript fullscreen step
  --no-anim         skip the boot animation
  --dry-run         print resolved plan (config, delays, commands) and exit
  --config PATH     use a custom config.json
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.expanduser("~/.config/cli-quad/config.json")
TIMINGS_PATH = os.path.expanduser("~/.cache/cli-quad/timings.json")
SPLASH = os.path.join(HERE, "cb2-splash.py")
DEFAULT_BADGES = os.path.join(HERE, "cb2_badges.json")
THEMES_DIR = os.path.join(HERE, "themes")

STOP = threading.Event()
SESSION_CREATED = False
SESSION = "cb2"


def log(msg):
    sys.stderr.write("[cli-quad] %s\n" % msg)
    sys.stderr.flush()


def load_config(path=None):
    with open(os.path.join(HERE, "config.default.json")) as f:
        cfg = json.load(f)
    p = path or CONFIG_PATH
    if os.path.exists(p):
        try:
            user = json.load(open(p))
            # shallow merge with pane list replacement
            for k, v in user.items():
                cfg[k] = v
        except Exception as e:
            log("config parse error (%s), using defaults" % e)
    return cfg


def expand(p):
    return os.path.abspath(os.path.expanduser(p)) if p else os.getcwd()


def term_size():
    s = shutil.get_terminal_size((80, 24))
    return s.columns, s.lines


def osa(script, timeout=8):
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)


def try_fullscreen(backend="terminal"):
    """Try native fullscreen; fall back to filling the screen with window bounds."""
    if sys.platform != "darwin":
        return False, "not macOS"
    app = {"terminal": "Terminal", "iterm2": "iTerm2"}.get(backend, "Terminal")
    # 1) Accessibility: send Ctrl+Cmd+F
    try:
        # Give Terminal time to create its window (it may still be launching).
        r = osa('tell application "%s" to activate\n'
                'delay 0.8\n'
                'tell application "System Events" to tell process "%s" to keystroke "f" using {control down, command down}'
                % (app, app))
        if r.returncode == 0:
            return True, "fullscreen"
        log("native fullscreen failed (%s); falling back to window bounds" % (r.stderr or "").strip()[:120])
    except Exception as e:
        log("native fullscreen error: %s" % e)
    # 2) Fallback: set window bounds to the visible screen area
    try:
        geo = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e",
             'ObjC.import("AppKit");var s=$.NSScreen.mainScreen,f=s.frame,v=s.visibleFrame;'
             'var x=v.origin.x,t=f.size.height-(v.origin.y+v.size.height),w=v.size.width,h=v.size.height;'
             '[x,t,x+w,t+h].join(",")'],
            capture_output=True, text=True, timeout=6).stdout.strip().split(",")
        if len(geo) == 4:
            x, t, x2, y2 = [int(float(v)) for v in geo]
            r = osa('tell application "%s" to activate\n'
                    'delay 0.3\n'
                    'tell application "%s" to set bounds of front window to {%d, %d, %d, %d}'
                    % (app, app, x, t, x2, y2))
            if r.returncode == 0:
                return True, "window-bounds"
    except Exception as e:
        log("window bounds fallback error: %s" % e)
    return False, "no permission"


def wait_fullscreen(cols0, rows0, timeout=4.0):
    """Wait until the terminal grows beyond the pre-fullscreen size (or reaches
    at least 120x30 and is larger than before). Returns the current size."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        c, r = term_size()
        if r >= 30 and c >= 120 and (r > rows0 or c > cols0):
            return c, r
        time.sleep(0.08)
    return term_size()


def tmux(*args, check=True, capture=True):
    return subprocess.run(["tmux", *args], capture_output=True, text=True, check=check)


def load_timings():
    try:
        return json.load(open(TIMINGS_PATH))
    except Exception:
        return {}


def save_timings(d):
    try:
        os.makedirs(os.path.dirname(TIMINGS_PATH), exist_ok=True)
        json.dump(d, open(TIMINGS_PATH, "w"))
    except Exception:
        pass


def compute_delays(cfg, panes, timings, mode):
    fb = cfg.get("stagger", {}).get("fallback_delays", {})
    delays = {}
    if mode == "auto" and timings:
        avgs = {}
        for p in panes:
            vals = timings.get(p["key"]) or []
            if vals:
                avgs[p["key"]] = sum(vals) / len(vals)
        if len(avgs) == len(panes):
            target = max(avgs.values()) + 0.1
            for p in panes:
                delays[p["key"]] = max(0.0, round(target - avgs[p["key"]], 2))
            return delays
    for p in panes:
        delays[p["key"]] = float(fb.get(p["key"], 0.0))
    return delays


def create_session(session, cols, rows, cfg):
    global SESSION_CREATED, SESSION
    SESSION = session
    subprocess.run(["tmux", "kill-session", "-t", session], capture_output=True)
    tmux("new-session", "-d", "-s", session, "-n", "quad", "-c", expand(cfg.get("cwd", "~")),
         "-x", str(cols), "-y", str(rows))
    tmux("split-window", "-h", "-t", "%s:quad" % session, "-c", expand(cfg.get("cwd", "~")))
    tmux("split-window", "-v", "-t", "%s:quad.0" % session, "-c", expand(cfg.get("cwd", "~")))
    tmux("split-window", "-v", "-t", "%s:quad.1" % session, "-c", expand(cfg.get("cwd", "~")))
    tmux("select-layout", "-t", "%s:quad" % session, "tiled")
    tmux("set-option", "-t", session, "status", "off")
    tmux("set-option", "-t", session, "pane-border-style", "fg=#3b4a5a")
    tmux("set-option", "-t", session, "pane-active-border-style", "fg=#5aa9ff")
    if cfg.get("show_titles"):
        tmux("set-option", "-t", session, "pane-border-status", "top")
        tmux("set-option", "-t", session, "pane-border-format", " #{pane_title} ")
    SESSION_CREATED = True
    # exact tmux border coordinates, derived from neighbouring panes
    # (works for odd/even sizes and when pane-border-status adds a title row)
    p1_left = int(tmux("display-message", "-p", "-t", "%s:quad.1" % session, "#{pane_left}").stdout.strip())
    p2_top = int(tmux("display-message", "-p", "-t", "%s:quad.2" % session, "#{pane_top}").stdout.strip())
    p0_top = int(tmux("display-message", "-p", "-t", "%s:quad.0" % session, "#{pane_top}").stdout.strip())
    return p1_left - 1, p2_top - 1, p0_top


def pane_target(session, idx):
    return "%s:quad.%d" % (session, idx)


def detect_ready(session, idx, patterns, marker, key, t_start, timings_lock, timings):
    """Background thread: poll a pane until any configured pattern appears, then touch marker."""
    deadline = time.time() + 20
    while time.time() < deadline and not STOP.is_set():
        try:
            out = tmux("capture-pane", "-p", "-t", pane_target(session, idx), check=False).stdout
            if any(p in out for p in patterns):
                break
        except Exception:
            pass
        time.sleep(0.12)
    try:
        open(marker, "w").write("1")
    except Exception:
        pass
    elapsed = time.time() - t_start
    with timings_lock:
        arr = timings.setdefault(key, [])
        arr.append(round(elapsed, 2))
        arr[:] = arr[-5:]
        save_timings(timings)


def cleanup(session, marker_dir):
    global SESSION_CREATED
    STOP.set()
    if SESSION_CREATED:
        try:
            subprocess.run(["tmux", "kill-session", "-t", session], capture_output=True, timeout=5)
        except Exception:
            pass
        SESSION_CREATED = False
    if marker_dir:
        shutil.rmtree(marker_dir, ignore_errors=True)
    try:
        sys.stdout.write("\033[?25h\033[0m")
        sys.stdout.flush()
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="CLI Quad launcher")
    ap.add_argument("--config", default=None)
    ap.add_argument("--no-fullscreen", action="store_true")
    ap.add_argument("--no-anim", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not shutil.which("tmux"):
        log("tmux not found — install it first: brew install tmux")
        return 1

    cfg = load_config(args.config)
    panes = cfg.get("panes") or []
    if len(panes) != 4:
        log("config error: exactly 4 panes are required for the 2x2 layout")
        return 1
    session = cfg.get("session") or "cb2"
    marker_dir = "/tmp/cli-quad-%s" % session
    timings = load_timings()
    delays = compute_delays(cfg, panes, timings, cfg.get("stagger", {}).get("mode", "auto"))

    if args.dry_run:
        print(json.dumps({
            "cwd": expand(cfg.get("cwd", "~")),
            "session": session,
            "theme": cfg.get("theme", "default"),
            "delays": delays,
            "panes": [{"slot": i, "key": p["key"], "command": p["command"], "cwd": expand(p.get("cwd", cfg.get("cwd", "~"))),
                       "ready_patterns": p.get("ready_patterns")} for i, p in enumerate(panes)],
        }, ensure_ascii=False, indent=2))
        return 0

    cols0, rows0 = term_size()
    fs_note = "skipped"
    cols, rows = cols0, rows0
    if not args.no_fullscreen:
        backend = os.environ.get("CLI_QUAD_BACKEND", "terminal")
        # The shortcut can be missed if Terminal is still opening its window,
        # so retry once when the terminal didn't actually grow.
        for _attempt in range(2):
            try:
                ok, fs_note = try_fullscreen(backend)
            except Exception as e:
                ok, fs_note = False, str(e)
            cols, rows = wait_fullscreen(cols0, rows0, timeout=1.8)
            if rows > rows0 or cols > cols0:
                break
            time.sleep(0.4)
    log("fullscreen: %s (%dx%d)" % (fs_note, cols, rows))

    # find theme file: ~/.config/cli-quad/themes/<name>.json > <repo>/bin/themes/<name>.json > default
    theme = cfg.get("theme", "default")
    theme_file = DEFAULT_BADGES
    if theme and theme != "default":
        cands = [os.path.expanduser("~/.config/cli-quad/themes/%s.json" % theme),
                 os.path.join(THEMES_DIR, "%s.json" % theme)]
        for c in cands:
            if os.path.exists(c):
                theme_file = c
                break

    os.makedirs(marker_dir, exist_ok=True)
    for f in os.listdir(marker_dir):
        try:
            os.remove(os.path.join(marker_dir, f))
        except Exception:
            pass

    def on_signal(signum, frame):
        cleanup(session, marker_dir)
        sys.exit(130)

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    try:
        midx, midy, topy = create_session(session, cols, rows, cfg)
    except Exception as e:
        log("tmux setup failed: %s" % e)
        return 1

    env_export = ('export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8; '
                  'export NODE_COMPILE_CACHE="$HOME/.cache/node-compile-cache";')

    # schedule launches (slowest first)
    order = sorted(panes, key=lambda p: delays.get(p["key"], 0.0))
    t0 = time.time()
    timings_lock = threading.Lock()
    threads = []
    for idx, p in enumerate(panes):
        cmd = p.get("command", "")
        cwd = expand(p.get("cwd", cfg.get("cwd", "~")))
        line = "clear; cd %s; %s %s" % (shlex_quote(cwd), env_export, cmd)
        tmux("set-option", "-p", "-t", pane_target(session, idx), "@cb2_cmd", line)
        tmux("select-pane", "-t", pane_target(session, idx), "-T", p.get("label", p["key"]))
        marker = os.path.join(marker_dir, "%d_%s.ready" % (idx, p["key"]))
        th = threading.Thread(target=detect_ready, args=(session, idx, p.get("ready_patterns") or [], marker,
                                                         p["key"], time.time(), timings_lock, timings),
                              daemon=True)
        threads.append((th, p, line))

    # launch loop with staggered delays
    launched = set()
    while len(launched) < len(panes) and not STOP.is_set():
        now = time.time() - t0
        for idx, p in enumerate(panes):
            if idx in launched:
                continue
            if now >= delays.get(p["key"], 0.0):
                _, _, line = threads[idx]
                tmux("send-keys", "-t", pane_target(session, idx), line, "Enter")
                threads[idx][0].start()
                launched.add(idx)
        time.sleep(0.02)

    # tmux convenience bindings: R = restart current pane's CLI
    try:
        restart = os.path.join(HERE, "cb2-restart-pane.sh")
        tmux("bind-key", "R", "run-shell", "%s #{pane_id}" % restart)
    except Exception:
        pass

    anim_env = os.environ.copy()
    anim_env.update({
        "CB2_MARKER_DIR": marker_dir,
        "CB2_KEYS": ",".join("%d_%s" % (i, p["key"]) for i, p in enumerate(panes)),
        "CB2_MIDX": str(midx), "CB2_MIDY": str(midy), "CB2_TOPY": str(topy),
        "CB2_COLS": str(cols), "CB2_ROWS": str(rows),
        "CLI_QUAD_THEME_FILE": theme_file,
        "CB2_FPS": str(cfg.get("fps", 120)),
    })
    anim_disabled = args.no_anim or not cfg.get("animation", True)

    try:
        if not anim_disabled:
            subprocess.run([sys.executable, SPLASH], env=anim_env, check=False)
        # attach (replaces process; session stays alive after detach)
        SESSION_CREATED = False
        os.execvp("tmux", ["tmux", "attach", "-t", session])
    except Exception as e:
        log("attach failed: %s" % e)
        cleanup(session, marker_dir)
        return 1


def shlex_quote(s):
    import shlex
    return shlex.quote(s)


if __name__ == "__main__":
    sys.exit(main())
