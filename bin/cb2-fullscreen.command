#!/bin/bash
# CLI Quad entry point (run inside Terminal by CLI Quad.app)
# Fullscreen, tmux setup, stagger, markers and attach are handled by cb2-launch.py.
exec /usr/bin/env python3 "$HOME/.local/bin/cb2-launch.py" "$@"
