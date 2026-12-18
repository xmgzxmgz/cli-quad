#!/bin/bash
# CLI Quad — fullscreen Terminal + tmux 2x2 dashboard
# Layout: top-left pi · top-right codex · bottom-left claude · bottom-right codebuddy
# Flow: wait fullscreen → start slowest CLI first → staggered spawn → branded boot animation → attach
export LANG=en_US.UTF-8
export LC_ALL=en_US.UTF-8

# wait for Terminal to enter fullscreen (grid grows), max 4s
for i in $(seq 1 40); do
  sz=$(stty size 2>/dev/null || echo "24 80")
  r=${sz%% *}; c=${sz##* }
  if [ "${r:-24}" -ge 30 ] && [ "${c:-80}" -ge 120 ]; then break; fi
  sleep 0.1
done

S="cb2"
# create tmux at the real terminal size so borders align with the animation
SZ=$(stty size 2>/dev/null || echo "50 200")
TR=${SZ%% *}; TC=${SZ##* }
tmux kill-session -t "$S" 2>/dev/null
tmux new-session -d -s "$S" -n "codebuddy" -c "$HOME" -x "$TC" -y "$TR"
tmux split-window -h -t "$S:codebuddy" -c "$HOME"
tmux split-window -v -t "$S:codebuddy.0" -c "$HOME"
tmux split-window -v -t "$S:codebuddy.1" -c "$HOME"
tmux select-layout -t "$S:codebuddy" tiled
tmux set-option -t "$S" status off
tmux set-option -t "$S" pane-border-style "fg=#3b4a5a"
tmux set-option -t "$S" pane-active-border-style "fg=#5aa9ff"
# read the actual tmux pane border coordinates (works for odd/even sizes)
export CB2_MIDX=$(tmux display-message -p -t "$S:codebuddy.0" '#{pane_width}')
export CB2_MIDY=$(tmux display-message -p -t "$S:codebuddy.0" '#{pane_height}')
export CB2_COLS="$TC" CB2_ROWS="$TR"

# Node compile cache speeds up JS-based CLIs
ENV='export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8; export NODE_COMPILE_CACHE="$HOME/.cache/node-compile-cache";'

sleep 0.25
# bottom-right codebuddy starts first (slowest)
tmux send-keys -t "$S:codebuddy.3" "clear; $ENV codebuddy" Enter

# stagger the remaining three so all become ready together
(
  sleep 0.95
  tmux send-keys -t "$S:codebuddy.0" "clear; $ENV pi" Enter      # top-left pi
  sleep 0.65
  tmux send-keys -t "$S:codebuddy.1" "clear; $ENV codex" Enter   # top-right codex
  sleep 0.05
  tmux send-keys -t "$S:codebuddy.2" "clear; $ENV claude" Enter  # bottom-left claude
) &

# branded boot animation (waits until all four CLIs are ready; final frame matches tmux borders)
CB2_WAIT_TMUX=1 /usr/bin/env python3 "$HOME/.local/bin/cb2-splash.py" 2>/dev/null

exec tmux attach -t "$S"
