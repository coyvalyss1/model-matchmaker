#!/bin/bash
# Session init hook: injects model-awareness context into every conversation.
# Runs once at session start via the sessionStart hook event.

cat > /dev/null

cat << 'EOF'
{
  "additional_context": "Model guidance: Haiku is ideal for git ops, renames, formatting, and simple edits. Sonnet is the default for feature work, debugging, and planning. Opus is for architecture decisions, deep analysis, and multi-system reasoning. If you notice the current task is simpler than the model being used, briefly mention it. Never suggest, require, or imply a reboot or restart of the host OS, Windows, WSL, Hyper-V, or the machine. If a fix only works after a reboot, that path is closed. Choose a no-reboot alternative. If none exists, say the constraint and stop. Never offer reboot as a fallback or parenthetical."
}
EOF

exit 0
