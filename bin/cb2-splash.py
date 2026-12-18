#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI Quad — 2x2 terminal dashboard with branded boot animation (120fps, colored Braille logos)"""
import os
import sys
import time
import fcntl
import math
import json
import random
import struct
import termios
import threading
import signal
import argparse
import pickle
import subprocess

if os.environ.get("CB2_NO_ANIM") == "1":
    sys.exit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
RESET = "\033[0m"
HIDE = "\033[?25l"
SHOW = "\033[?25h"
CLEAR = "\033[2J\033[H"
TARGET_FPS = 120
FRAME_DT = 1.0 / TARGET_FPS
CACHE_DIR = os.path.expanduser("~/.cache/cli-quad")
NO_COLOR_FLAG = ("NO_COLOR" in os.environ)
COLORTERM = os.environ.get("COLORTERM", "").lower()
TRUE_COLOR = ("truecolor" in COLORTERM or "24bit" in COLORTERM or "direct" in os.environ.get("TERM", "").lower())

THEME = {
    "pi":        {"color": (110, 240, 190), "stops": [(105, 235, 190), (90, 210, 255)],
                  "sub": "π  ·  PI CODING AGENT",           "style": "pulse"},
    "codex":     {"color": (24, 190, 150),  "stops": [(20, 180, 140), (150, 250, 210)],
                  "sub": "OPENAI  ·  CODEX CLI",        "style": "orbit"},
    "claude":    {"color": (228, 124, 90),  "stops": [(225, 118, 88), (255, 200, 160)],
                  "sub": "ANTHROPIC  ·  CLAUDE CODE",    "style": "flicker"},
    "codebuddy": {"color": (116, 122, 255), "stops": [(96, 132, 255), (170, 120, 255), (92, 222, 255)],
                  "sub": "TENCENT  ·  CODEBUDDY", "style": "shift"},
}
QUAD_ORDER = ["pi", "codex", "claude", "codebuddy"]


def _hex(c):
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def load_badges(path):
    """Load braille badge JSON, with a pickle pre-render cache keyed by theme path/mtime/size."""
    try:
        st = os.stat(path)
        key = "badges-%s-%d-%d.pkl" % (abs(hash(os.path.abspath(path))) % 10**10, int(st.st_mtime), st.st_size)
        cache = os.path.join(CACHE_DIR, key)
        if os.path.exists(cache):
            try:
                return pickle.load(open(cache, "rb"))
            except Exception:
                pass
        raw = json.load(open(path))
        out = {}
        for k, rows in raw.items():
            out[k] = [[(cell[0], _hex(cell[1]) if cell[1] else (0, 0, 0)) for cell in row] for row in rows]
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            old = [f for f in os.listdir(CACHE_DIR) if f.startswith("badges-%s-" % (abs(hash(os.path.abspath(path))) % 10**10))]
            for f in old:
                try:
                    os.remove(os.path.join(CACHE_DIR, f))
                except Exception:
                    pass
            pickle.dump(out, open(cache, "wb"))
        except Exception:
            pass
        return out
    except Exception:
        return {}


BADGES = {}

def log(msg):
    sys.stderr.write("[cli-quad] %s\n" % msg)


def get_size():
    try:
        buf = fcntl.ioctl(sys.stdout.fileno(), termios.TIOCGWINSZ, b"\0" * 8)
        rows, cols, _, _ = struct.unpack("HHHH", buf)
        if rows > 0 and cols > 0:
            return cols, rows
    except Exception:
        pass
    s = os.get_terminal_size()
    return s.columns, s.lines


_col_cache = {}


def rgb_to_256(rgb):
    r, g, b = [max(0, min(255, int(v))) for v in rgb]
    if r == g == b:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return 232 + round((r - 8) / 247 * 24)
    return 16 + (round(r / 255 * 5) * 36) + (round(g / 255 * 5) * 6) + round(b / 255 * 5)


def col_code(rgb, bold=True):
    if NO_COLOR_FLAG:
        return "\033[1m" if bold else ""
    key = (int(rgb[0]), int(rgb[1]), int(rgb[2]), bool(bold))
    c = _col_cache.get(key)
    if c is None:
        r, g, b = [max(0, min(255, v)) for v in key[:3]]
        if TRUE_COLOR:
            c = "\033[%s38;2;%d;%d;%dm" % ("1;" if bold else "", r, g, b)
        else:
            c = "\033[%s38;5;%dm" % ("1;" if bold else "", rgb_to_256((r, g, b)))
        _col_cache[key] = c
    return c


def fg(rgb, s, bold=False):
    return col_code(rgb, bold) + s + "\033[0m"


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def grad(t, stops):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    if len(stops) == 1:
        return tuple(stops[0])
    seg = t * (len(stops) - 1)
    i = min(len(stops) - 2, int(seg))
    return lerp(stops[i], stops[i + 1], seg - i)


def at(x, y, s):
    return "\033[%d;%dH%s" % (y + 1, x + 1, s)


def badge_size(rows):
    return max(len(r) for r in rows), len(rows)


# ---------------- 名称 / 进度条 ----------------
def name_text(name):
    return " ".join(name.upper())


def draw_name(name, x0, x1, y, stops, upto=None):
    full = name_text(name)
    text = full if upto is None else full[:upto]
    if not text:
        return ""
    x = x0 + max(0, (x1 - x0 + 1 - len(text)) // 2)
    out = []
    for k, ch in enumerate(text):
        if ch == " ":
            out.append(" ")
        else:
            out.append(fg(grad(k / max(1, len(full) - 1), stops), ch, True))
    return at(x, y, "".join(out))


def bar_row(bx, ly, bw, color, style, frame, frac):
    filled = int(bw * frac)
    seg = []
    if style == "pulse":
        for k in range(bw):
            if k < filled:
                if (k - int(frame * 2)) % max(6, bw // 3) == 0:
                    c = (245, 255, 252)
                else:
                    tt = ((k / max(1, bw - 1)) + frame * 0.025) % 1.0
                    c = grad(tt, [color, (140, 245, 225), color])
                seg.append(col_code(c) + "━")
            else:
                seg.append(col_code((36, 46, 52), False) + "╌")
    elif style == "orbit":
        head = int((frame * 1.5) % max(1, bw))
        for k in range(bw):
            if k < filled:
                d = (head - k) % max(1, bw)
                if k == head:
                    c = (240, 255, 248)
                elif d in (1, 2, 3):
                    c = lerp(color, (255, 255, 255), 0.5 - 0.12 * d)
                else:
                    c = grad(k / max(1, bw - 1), [color, (130, 235, 200), color])
                seg.append(col_code(c) + "▰")
            else:
                seg.append(col_code((34, 46, 44), False) + "▱")
    elif style == "flicker":
        pos = int((math.sin(frame * 0.18) * 0.5 + 0.5) * max(1, bw - 1))
        for k in range(bw):
            if k == pos:
                seg.append(col_code((255, 242, 225)) + "✦")
            elif k < filled:
                seg.append(col_code(grad(k / max(1, bw - 1), [color, (255, 225, 205), color])) + "━")
            else:
                seg.append(col_code((46, 40, 42), False) + "┄")
    else:
        for k in range(bw):
            if k < filled:
                tt = ((k / max(1, bw - 1)) + frame * 0.045) % 1.0
                c = grad(tt, [color, (172, 120, 255), (92, 222, 255), color])
                seg.append(col_code(c) + "█")
            else:
                seg.append(col_code((32, 36, 54), False) + "░")
    return at(bx, ly, "".join(seg) + RESET)


# ---------------- 徽章基础 / 覆盖层 / 环境粒子 ----------------
def make_base(badge, x, y):
    cells = []
    emit = {}
    for i, row in enumerate(badge):
        for j, (ch, rgb) in enumerate(row):
            if ch != " ":
                cells.append((j, i, x + j, y + i, ch, rgb))
                emit[(x + j, y + i)] = col_code(rgb) + ch
    return cells, emit


def draw_badge_base(cells, bright=1.0, style=None, frame=0, bh=16):
    """整块重绘（用于出厂渐亮 / claude 呼吸 glow），返回 (str, cells_changed_list)"""
    seg = []
    for (j, i, x, y, ch, rgb) in cells:
        if bright < 1.0:
            rgb = (rgb[0] * bright, rgb[1] * bright, rgb[2] * bright)
        elif style == "flicker":
            breath = 0.5 + 0.5 * math.sin(frame * 0.14)
            rgb = lerp(rgb, (255, 226, 200), 0.06 + 0.16 * breath)
            k = 0.92 + 0.12 * breath
            rgb = (rgb[0] * k, rgb[1] * k, rgb[2] * k)
        seg.append(at(x, y, col_code(rgb) + ch))
    return "".join(seg) + RESET


def build_overlay_index(bd):
    style = bd["style"]
    idx = {}
    cells = bd["cells"]
    if style == "pulse":
        for c in cells:
            idx.setdefault(c[0], []).append(c)
    elif style == "orbit":
        for c in cells:
            ang = bd["polar"][(c[2], c[3])]
            if ang is not None:
                b = int(ang / (2 * math.pi) * 64) % 64
                idx.setdefault(b, []).append(c)
    elif style == "flicker":
        for c in cells:
            s_ = c[0] + c[1] * 1.7
            b = int(s_ / 3.0)
            idx.setdefault(b, []).append(c)
    elif style == "shift":
        for c in cells:
            idx.setdefault(c[1], []).append(c)
    bd["ov_idx"] = idx


def compute_overlay(bd, elapsed):
    """返回 {(x,y): (rgb, ch)}：只遍历候选格（桶索引），CPU 开销极小"""
    style = bd["style"]
    out = {}
    idx = bd.get("ov_idx") or {}
    if style == "pulse":
        w = bd["bw"]
        sx = (elapsed * 14.0) % (w + 14) - 7
        for j in range(int(sx) - 2, int(sx) + 3):
            for (jj, i, x, y, ch, rgb) in idx.get(j, ()):
                d = abs(jj - sx)
                if d < 1.9:
                    t = 0.60 * (1 - d / 1.9)
                    out[(x, y)] = (lerp(rgb, (245, 255, 252), t), ch)
    elif style == "orbit":
        a0 = (elapsed * 1.9) % (2 * math.pi)
        b0 = int(a0 / (2 * math.pi) * 64) % 64
        for db in (-2, -1, 0, 1, 2):
            for (j, i, x, y, ch, rgb) in idx.get((b0 + db) % 64, ()):
                ang = bd["polar"].get((x, y))
                if ang is None:
                    continue
                da = abs((ang - a0 + math.pi) % (2 * math.pi) - math.pi)
                if da < 0.30:
                    t = 0.60 * (1 - da / 0.30)
                    out[(x, y)] = (lerp(rgb, (238, 255, 248), t), ch)
    elif style == "flicker":
        band = (elapsed * 13.0) % (bd["bw"] + bd["bh"] * 2.2)
        b0 = int(band / 3.0)
        for db in (-1, 0, 1):
            for (j, i, x, y, ch, rgb) in idx.get(b0 + db, ()):
                d = abs((j + i * 1.7) - band)
                if d < 2.0:
                    t = 0.38 * (1 - d / 2.0)
                    out[(x, y)] = (lerp(rgb, (255, 228, 202), t), ch)
    elif style == "shift":
        h = bd["bh"]
        yscan = (elapsed * 9.5) % h
        for ii in (int(yscan), int(yscan) + 1):
            for (j, i, x, y, ch, rgb) in idx.get(ii % h, ()):
                dy = abs(i - yscan)
                if dy < 0.95:
                    t = 0.52 * (1 - dy / 0.95)
                    out[(x, y)] = (lerp(rgb, (242, 252, 255), t), ch)
    return out


def ambient_cells(bd, elapsed, frame):
    style = bd["style"]
    color = bd["color"]
    cells = []
    bcx = bd["bxx"] + bd["bw"] // 2
    bcy = bd["bty"] + bd["bh"] // 2
    top_limit = bd["name_y"] - 1

    if style == "pulse":
        if int(elapsed * 2.2) % 2 == 0:
            cx = bd["bxx"] + bd["bw"] + 2
            if cx <= bd["x1"] and bcy <= top_limit:
                cells.append((cx, bcy, "▌", color))
        for k in range(3):
            x = bd["x0"] + 4 + int((elapsed * 12 + k * 13) % max(1, bd["x1"] - bd["x0"] - 8))
            y = top_limit - 1 - (k % 2)
            if y >= bd["y0"]:
                cells.append((x, y, "·", lerp((20, 44, 36), color, 0.75)))
    elif style == "orbit":
        rx = bd["bw"] // 2 + 3
        ry = bd["bh"] // 2 + 1
        for k in range(3):
            a = elapsed * 2.0 + k * 2.094
            x = int(round(bcx + rx * math.cos(a)))
            y = int(round(bcy + ry * math.sin(a)))
            if bd["x0"] <= x <= bd["x1"] and bd["y0"] <= y <= top_limit:
                cells.append((x, y, "●" if k == 0 else "○",
                              lerp(color, (255, 255, 255), 0.60 - 0.16 * k)))
    elif style == "flicker":
        for k in range(8):
            base_x = bd["x0"] + 6 + (k * 13) % max(1, bd["x1"] - bd["x0"] - 12)
            drift = int(math.sin(elapsed * 0.9 + k * 1.7) * 3.5)
            span = max(2, bd["y1"] - bd["y0"] - 2)
            rise = (elapsed * 6.0 + k * 7) % span
            x = base_x + drift
            y = int(bd["y1"] - 2 - rise)
            if bd["y0"] <= y <= top_limit:
                fade = 1 - rise / span
                ch = "✦" if int(elapsed * 6 + k) % 9 == 0 else "·"
                cells.append((x, y, ch, lerp((60, 34, 26), color, 0.45 + 0.45 * fade)))
    elif style == "shift":
        cols = [bd["x0"] + 3, bd["x0"] + 5, bd["x1"] - 3, bd["x1"] - 5]
        span = max(2, bd["y1"] - bd["y0"] - 1)
        for k, cx in enumerate(cols):
            y = bd["y0"] + 1 + int((elapsed * 11.0 + k * 6) % span)
            ch = "1" if int(elapsed * 12 + k) % 2 == 0 else "0"
            col = grad((elapsed * 0.22 + k * 0.23) % 1.0, [color, (176, 116, 255), (86, 226, 255)])
            cells.append((cx, y, ch, lerp((18, 22, 38), col, 0.78)))
    return cells


# ---------------- 主流程 ----------------
def should_animate(args):
    if args.no_anim or os.environ.get("CB2_NO_ANIM") == "1" or os.environ.get("TERM") == "dumb":
        return False
    if os.environ.get("CLI_QUAD_REDUCE_MOTION") == "1":
        return False
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["defaults", "read", "com.apple.universalaccess", "reduceMotion"],
                                 capture_output=True, text=True, timeout=1).stdout.strip()
            if out in ("1", "true", "TRUE"):
                return False
        except Exception:
            pass
    return True


def main():
    try:
        os.nice(10)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="CLI Quad boot animation")
    ap.add_argument("--no-anim", action="store_true")
    ap.add_argument("--fps", type=int, default=int(os.environ.get("CB2_FPS", "120")))
    ap.add_argument("--theme", default=os.environ.get("CLI_QUAD_THEME_FILE", os.path.join(HERE, "cb2_badges.json")))
    ap.add_argument("--debug", action="store_true")
    args, _ = ap.parse_known_args()

    if not should_animate(args):
        sys.stdout.write(SHOW + "\033[0m")
        return

    global TARGET_FPS, FRAME_DT, BADGES
    TARGET_FPS = max(30, min(240, args.fps))
    FRAME_DT = 1.0 / TARGET_FPS
    BADGES = load_badges(args.theme)

    cols, rows = get_size()
    if cols < 80 or rows < 20 or not BADGES:
        sys.stdout.write(CLEAR + SHOW)
        return

    try:
        midx = int(os.environ["CB2_MIDX"]) if os.environ.get("CB2_MIDX") else cols // 2 - 1
        midy = int(os.environ["CB2_MIDY"]) if os.environ.get("CB2_MIDY") else rows // 2 - 1
    except Exception:
        midx, midy = cols // 2 - 1, rows // 2 - 1
    midx = max(1, min(cols - 2, midx))
    midy = max(1, min(rows - 2, midy))
    wb = sys.stdout.buffer
    wb.write((CLEAR + HIDE).encode())
    wb.flush()

    # 1) 极简星空
    random.seed(20261218)
    parts = []
    for _ in range(min(140, cols * rows // 70)):
        x = random.randint(0, cols - 1)
        y = random.randint(0, rows - 1)
        if x == midx or y == midy:
            continue
        col = random.choice([(26, 36, 54), (32, 28, 52), (20, 40, 46)])
        parts.append(at(x, y, fg(col, "·", False)))
    wb.write(("".join(parts) + RESET).encode())
    wb.flush()

    # 2) 十字线生长
    stops = [(70, 190, 255), (140, 120, 255), (255, 110, 170), (255, 160, 90)]
    for s in range(1, 6):
        frac = s / 5
        seg = []
        vh = max(1, int((rows // 2) * frac))
        for y in range(max(0, midy - vh), min(rows - 1, midy + vh) + 1):
            if y != midy:
                seg.append(at(midx, y, fg(grad(y / max(1, rows - 1), stops), "│", False)))
        hw = max(1, int((cols // 2) * frac))
        for x in range(max(0, midx - hw), min(cols - 1, midx + hw) + 1):
            seg.append(at(x, midy, fg(grad(x / max(1, cols - 1), stops),
                                      "┼" if x == midx else "─", False)))
        seg.append(at(midx, midy, fg((255, 255, 255), "┼", True)))
        wb.write(("".join(seg) + RESET).encode())
        wb.flush()
        time.sleep(0.03)

    # 3) 四象限：logo 渐亮 → 品牌名逐字 → 副标题/进度条
    try:
        topy = int(os.environ.get("CB2_TOPY", "0"))
    except Exception:
        topy = 0
    regions = [
        (0, topy, midx - 1, midy - 1),
        (midx + 1, topy, cols - 1, midy - 1),
        (0, midy + 1, midx - 1, rows - 1),
        (midx + 1, midy + 1, cols - 1, rows - 1),
    ]
    bars = []
    for (x0, y0, x1, y1), name in zip(regions, QUAD_ORDER):
        th = THEME[name]
        color, sub, style = th["color"], th["sub"], th["style"]
        badge = BADGES.get(name)
        if not badge:
            continue
        bw, bh = badge_size(badge)
        reg_w, reg_h = x1 - x0 + 1, y1 - y0 + 1
        name_txt = name_text(name)
        if bw > reg_w - 2 or bh + 6 > reg_h:
            cx = x0 + max(0, (reg_w - len(name)) // 2)
            cy = y0 + max(0, (reg_h - 1) // 2)
            wb.write((at(cx, cy, fg(color, "● " + name, True)) + RESET).encode())
            wb.flush()
            time.sleep(0.08)
            continue

        total_h = bh + 1 + 1 + 1 + 1
        top = y0 + max(0, (reg_h - total_h) // 2)
        bxx = x0 + max(0, (reg_w - bw) // 2)
        name_y = top + bh + 1
        sub_y = name_y + 1
        bar_y = sub_y + 1
        bar_w = max(10, min(46, reg_w - 8))
        bar_x = x0 + max(0, (reg_w - bar_w) // 2)
        sx = x0 + max(0, (reg_w - len(sub)) // 2)

        cells, emit = make_base(badge, bxx, top)
        # 极坐标预计算（codex 雷达）
        polar = {}
        cx, cy = bw / 2.0, bh / 2.0
        for (j, i, x, y, ch, rgb) in cells:
            dx, dy = (j + 0.5 - cx), (i + 0.5 - cy) * 2.0
            dist = math.hypot(dx, dy)
            polar[(x, y)] = (math.atan2(dy, dx) % (2 * math.pi)) if dist > 2.0 else None

        for brt in (0.25, 0.50, 0.74, 0.90, 1.0):
            wb.write(draw_badge_base(cells, bright=brt).encode())
            wb.flush()
            time.sleep(0.018)

        for upto in range(1, len(name_txt) + 1):
            wb.write((draw_name(name, x0, x1, name_y, th["stops"], upto=upto) + RESET).encode())
            wb.flush()
            if name_txt[upto - 1] != " ":
                time.sleep(0.012)

        wb.write((at(sx, sub_y, fg((160, 172, 195), sub, False)) + RESET
                  + bar_row(bar_x, bar_y, bar_w, color, style, 0, 1.0)).encode())
        wb.flush()
        bars.append({
            "name": name, "x0": x0, "y0": y0, "x1": x1, "y1": y1,
            "color": color, "style": style, "sub": sub, "stops": th["stops"],
            "cells": cells, "emit": emit, "polar": polar,
            "bxx": bxx, "bty": top, "bw": bw, "bh": bh,
            "name_y": name_y, "sub_y": sub_y, "bar_x": bar_x, "bar_y": bar_y,
            "bar_w": bar_w, "sx": sx,
            "shown": {}, "amb_prev": [],
        })
        build_overlay_index(bars[-1])
        time.sleep(0.05)

    # 3.5) 后台线程轮询 tmux 就绪状态（渲染循环不再被 subprocess 拖慢）
    import subprocess

    marker_dir = os.environ.get("CB2_MARKER_DIR", "")
    marker_keys = [k.strip() for k in os.environ.get("CB2_KEYS", "").split(",") if k.strip()]

    def ready_count():
        # 1) explicit marker files written by cb2-launch.py when each pane becomes ready
        if marker_dir and marker_keys:
            n = 0
            for k in marker_keys:
                if os.path.exists(os.path.join(marker_dir, k + ".ready")):
                    n += 1
            return n
        if os.environ.get("CB2_WAIT_TMUX") != "1":
            return 4
        pats = [
            ["Press ctrl+o"],
            ["Ask Codex", "OpenAI Codex"],
            ["auto mode on", "Claude Code v"],
            ["CodeBuddy Code v", "hy4flash"],
        ]
        n = 0
        for i, ps in enumerate(pats):
            try:
                txt = subprocess.run(["tmux", "capture-pane", "-p", "-t", "cb2:codebuddy.%d" % i],
                                     capture_output=True, text=True, timeout=1).stdout
            except Exception:
                txt = ""
            if any(p in txt for p in ps):
                n += 1
        return n

    state = {"ready": 0, "stop": False}

    def poller():
        while not state["stop"]:
            try:
                state["ready"] = ready_count()
            except Exception:
                pass
            if state["ready"] >= 4 or state["stop"]:
                break
            time.sleep(0.18)

    if (marker_dir and marker_keys) or os.environ.get("CB2_WAIT_TMUX") == "1":
        threading.Thread(target=poller, daemon=True).start()

    # 4) 120fps 渲染循环（只输出变化区域）
    t_start = time.perf_counter()
    frame = 0
    ready_shown = False
    next_t = t_start
    late_frames = 0
    frame_time_sum = 0.0
    frame_time_n = 0
    while True:
        now = time.perf_counter()
        elapsed = now - t_start
        ready = state["ready"]
        if ready >= 4 or elapsed > 8.0:
            break
        seg = []
        # （claude 不再整块重绘呼吸，改由流光带 + 星屑承担动效，避免周期性卡顿）
        # ---- 差量覆盖层 + 环境粒子（120fps）----
        for bd in bars:
            # 1) 擦掉上一帧环境粒子
            for (px, py, _, _) in bd["amb_prev"]:
                seg.append(at(px, py, " "))
            # 2) 覆盖层做 cell 级差量（60fps；环境粒子仍 120fps）
            if bd["style"] != "flicker" and frame % 2 == 0:
                desired = compute_overlay(bd, elapsed)
                shown = bd["shown"]
                for k in list(shown.keys()):
                    if k not in desired:
                        x, y = k
                        seg.append(at(x, y, bd["emit"][k]))
                        del shown[k]
                for k, (rgb, ch) in desired.items():
                    q = (rgb[0] // 18, rgb[1] // 18, rgb[2] // 18)
                    old = shown.get(k)
                    if old is None or old[0] != q:
                        x, y = k
                        seg.append(at(x, y, col_code(rgb) + ch))
                        shown[k] = (q, rgb, ch)
            # 3) 新环境粒子
            amb = ambient_cells(bd, elapsed, frame)
            bd["amb_prev"] = amb
            for (px, py, ch, c) in amb:
                seg.append(at(px, py, fg(c, ch, True)))
            # 4) 进度条：只在填充格数变化时重绘（整条带渐变，约 10-15 次/秒）
            frac = max(0.0, min(1.0, max(elapsed / 3.2, ready / 4.0)))
            fb = int(bd["bar_w"] * frac)
            if bd.get("bar_filled") != fb:
                bd["bar_filled"] = fb
                seg.append(bar_row(bd["bar_x"], bd["bar_y"], bd["bar_w"], bd["color"],
                                   bd["style"], int(elapsed * 30), frac))
        if ready >= 4 and not ready_shown:
            ready_shown = True
            for bd in bars:
                seg.append(at(bd["sx"], bd["sub_y"], fg(bd["color"], "● READY", True)))
        if seg:
            wb.write(("".join(seg) + RESET).encode())
            wb.flush()
        frame += 1
        next_t += FRAME_DT
        dt = next_t - time.perf_counter()
        if dt > 0:
            time.sleep(dt)
            ft = FRAME_DT - dt
        else:
            next_t = time.perf_counter()
            ft = FRAME_DT - dt
            late_frames += 1
        frame_time_sum += ft
        frame_time_n += 1
        # adaptive frame budget: if the terminal can't keep up, drop to 60fps
        if frame_time_n >= 30:
            avg_ft = frame_time_sum / frame_time_n
            if late_frames > 8 and TARGET_FPS > 60:
                TARGET_FPS = 60
                FRAME_DT = 1.0 / TARGET_FPS
                next_t = time.perf_counter()
                if args.debug:
                    log("adaptive fps -> 60 (avg frame %.1fms, late %d/30)" % (avg_ft * 1000, late_frames))
            frame_time_sum = 0.0
            frame_time_n = 0
            late_frames = 0

    state["stop"] = True
    elapsed_total = time.perf_counter() - t_start

    # 收尾：恢复 base + 满进度 + READY
    seg = []
    for bd in bars:
        for (px, py, _, _) in bd["amb_prev"]:
            seg.append(at(px, py, " "))
        for k in list(bd["shown"].keys()):
            seg.append(at(k[0], k[1], bd["emit"][k]))
        bd["shown"].clear()
        seg.append(bar_row(bd["bar_x"], bd["bar_y"], bd["bar_w"], bd["color"], bd["style"], int(elapsed_total * 30), 1.0))
        seg.append(at(bd["sx"], bd["sub_y"], fg(bd["color"], "● READY", True)))
    wb.write(("".join(seg) + RESET).encode())
    wb.flush()

    fps_out = os.environ.get("CB2_FPS_LOG", "")
    if args.debug or fps_out:
        eff = frame / elapsed_total if elapsed_total > 0 else 0
        text = "frames=%d elapsed=%.2f fps=%.1f target=%d color=%s\n" % (
            frame, elapsed_total, eff, TARGET_FPS, "truecolor" if TRUE_COLOR else ("none" if NO_COLOR_FLAG else "256"))
        if args.debug:
            sys.stderr.write("[cli-quad] " + text)
        if fps_out:
            try:
                open(fps_out, "w").write(text)
            except Exception:
                pass

    time.sleep(0.1)

    # 5) 十字线脉冲交接
    for pulse in range(2):
        seg = []
        for x in range(cols):
            seg.append(at(x, midy, fg((235, 245, 255), "┼" if x == midx else "─", True)))
        for y in range(rows):
            if y != midy:
                seg.append(at(midx, y, fg((235, 245, 255), "│", True)))
        seg.append(at(midx, midy, fg((255, 255, 255), "┼", True)))
        wb.write(("".join(seg) + RESET).encode())
        wb.flush()
        time.sleep(0.04)
        seg = []
        for x in range(cols):
            seg.append(at(x, midy, fg(grad(x / max(1, cols - 1), stops),
                                      "┼" if x == midx else "─", False)))
        for y in range(rows):
            if y != midy:
                seg.append(at(midx, y, fg(grad(y / max(1, rows - 1), stops), "│", False)))
        seg.append(at(midx, midy, fg((255, 255, 255), "┼", True)))
        wb.write(("".join(seg) + RESET).encode())
        wb.flush()
        time.sleep(0.04)

    wb.write((SHOW + RESET).encode())
    wb.flush()


if __name__ == "__main__":
    # Behave like a well-mannered CLI when the pty goes away: never let the
    # interpreter print "Exception ignored on flushing sys.stdout" at shutdown.
    try:
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    except Exception:
        pass
    code = 0
    try:
        main()
    except (BrokenPipeError, OSError):
        pass
    except Exception:
        import traceback
        traceback.print_exc()
        code = 1
    try:
        sys.stdout.flush()
    except Exception:
        pass
    # Hard-exit on success so atexit never re-flushes a dead pty buffer.
    if code == 0:
        try:
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(0)
    sys.exit(code)
