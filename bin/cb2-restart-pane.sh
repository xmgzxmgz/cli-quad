#!/bin/bash
# tmux keybinding helper: restart the CLI in the given pane (bound to prefix + R)
PANE="${1:-}"
[ -z "$PANE" ] && exit 0
CMD=$(tmux display-message -p -t "$PANE" '#{@cb2_cmd}' 2>/dev/null)
[ -z "$CMD" ] && exit 0
tmux send-keys -t "$PANE" C-c
sleep 0.2
tmux send-keys -t "$PANE" "clear; $CMD" Enter
