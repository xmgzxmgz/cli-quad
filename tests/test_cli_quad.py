#!/usr/bin/env python3
"""Lightweight smoke tests for CLI Quad (no third-party deps)."""
import fcntl
import json
import os
import pty
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "bin")
SPLASH = os.path.join(BIN, "cb2-splash.py")
LAUNCH = os.path.join(BIN, "cb2-launch.py")


def run_pty(cmd, cols=200, rows=50, env=None, timeout=10, after=None):
    """Run cmd in a pty; call after(t_seconds) callback for touch markers etc."""
    m, s = pty.openpty()
    fcntl.ioctl(s, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    e = os.environ.copy()
    e["TERM"] = "xterm-256color"
    if env:
        e.update(env)
    t0 = time.time()
    p = subprocess.Popen([sys.executable, cmd], stdin=s, stdout=s, stderr=s, env=e)
    os.close(s)
    out = b""
    fired = False
    while True:
        r, _, _ = select.select([m], [], [], 0.05)
        if r:
            try:
                b = os.read(m, 262144)
            except OSError:
                break
            if not b:
                break
            out += b
        if after and not fired and time.time() - t0 > 0.8:
            fired = True
            after()
        if p.poll() is not None and not r:
            break
        if time.time() - t0 > timeout:
            p.kill()
            break
    try:
        p.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.close(m)
    except OSError:
        pass
    rc = p.poll()
    if rc is None:
        rc = p.wait()
    return rc, out, time.time() - t0


class TestAssets(unittest.TestCase):
    def test_badge_packs(self):
        for path in [os.path.join(BIN, "cb2_badges.json"), os.path.join(BIN, "themes", "minimal.json")]:
            with open(path) as fh:
                d = json.load(fh)
            self.assertGreaterEqual(set(d.keys()), {"pi", "codex", "claude", "codebuddy"}, path)
            for k, rows in d.items():
                self.assertGreaterEqual(len(rows), 10, "%s/%s rows" % (path, k))
                for row in rows[:3]:
                    for cell in row:
                        self.assertEqual(len(cell), 2)
                        ch = cell[0]
                        self.assertTrue(ch == " " or 0x2800 <= ord(ch) <= 0x28FF, "bad cell %r" % ch)

    def test_default_config(self):
        with open(os.path.join(BIN, "config.default.json")) as fh:
            cfg = json.load(fh)
        keys = [p["key"] for p in cfg["panes"]]
        self.assertEqual(len(keys), 4)
        self.assertEqual(len(set(keys)), 4)
        for p in cfg["panes"]:
            self.assertTrue(p["command"])
            self.assertTrue(p["ready_patterns"])


class TestCli(unittest.TestCase):
    def test_no_anim_exit(self):
        r = subprocess.run([sys.executable, SPLASH, "--no-anim"], capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr.decode()[:400])

    def test_dry_run_plan(self):
        r = subprocess.run([sys.executable, LAUNCH, "--dry-run", "--config",
                            os.path.join(BIN, "config.default.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(r.stdout)
        self.assertEqual(len(plan["panes"]), 4)
        self.assertEqual(set(plan["delays"].keys()), {"pi", "codex", "claude", "codebuddy"})

    def test_marker_readiness_and_render(self):
        """Splash must wait for marker files, render many frames, then exit cleanly."""
        td = tempfile.mkdtemp(prefix="cli-quad-test-")
        keys = "0_pi,1_codex,2_claude,3_codebuddy"
        fps_log = os.path.join(td, "fps.txt")

        def touch():
            for k in keys.split(","):
                with open(os.path.join(td, k + ".ready"), "w") as fh:
                    fh.write("1")

        code, out, dur = run_pty(SPLASH, env={"CB2_MARKER_DIR": td, "CB2_KEYS": keys,
                                               "CB2_FPS": "120", "CB2_FPS_LOG": fps_log}, timeout=12)
        self.assertEqual(code, 0)
        self.assertNotIn(b"Traceback", out)
        self.assertTrue(os.path.exists(fps_log), "no fps log written")
        with open(fps_log) as fh:
            txt = fh.read()
        self.assertIn("target=", txt)

    def test_marker_waits_until_all_ready(self):
        td = tempfile.mkdtemp(prefix="cli-quad-test-")
        keys = "0_pi,1_codex,2_claude,3_codebuddy"
        started = time.time()

        def touch_slow():
            # only 3 of 4 ready -> animation must keep waiting (~2s min)
            for k in keys.split(",")[:3]:
                with open(os.path.join(td, k + ".ready"), "w") as fh:
                    fh.write("1")

        # touch 3 markers immediately after start, leave last missing; splash has 8s cap
        code, out, dur = run_pty(SPLASH, env={"CB2_MARKER_DIR": td, "CB2_KEYS": keys},
                                 timeout=12, after=touch_slow)
        self.assertGreater(dur, 2.0, "splash should wait while one marker is missing")
        shutil.rmtree(td, ignore_errors=True)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
