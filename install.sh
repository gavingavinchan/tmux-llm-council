#!/usr/bin/env bash
# Install tmux-llm-council into the current project directory.
#
# Run this from the project where you want to run the council, e.g.:
#   cd ~/my-project
#   /path/to/tmux-llm-council/install.sh
#
# It will:
#   - seed ./council/ with COUNCIL.md and .gitignore
#   - install the council skill into .claude/skills/ and .opencode/skill/
#   - register the send_signal MCP server with Claude Code (.mcp.json)
#   - register the send_signal MCP server with opencode (opencode.jsonc)
#
# Idempotent. Re-run any time the repo moves.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER="$REPO_DIR/server/send_signal_server.py"
PROJECT_DIR="$(pwd)"

if [[ ! -f "$SERVER" ]]; then
  echo "error: server not found at $SERVER" >&2
  exit 1
fi
if [[ "$REPO_DIR" == "$PROJECT_DIR" ]]; then
  echo "error: run this from your project directory, not from inside the tmux-llm-council repo." >&2
  exit 1
fi

echo "Installing tmux-llm-council"
echo "  repo:    $REPO_DIR"
echo "  project: $PROJECT_DIR"
echo

command -v tmux >/dev/null 2>&1 || \
  echo "  [warn] tmux not on PATH — install with your package manager (apt/brew/etc); the council needs it to deliver signals."
command -v python3 >/dev/null 2>&1 || \
  echo "  [warn] python3 not on PATH — required to run the MCP server."

# 1. Seed council/ working directory.
mkdir -p council/notes
[[ -f council/COUNCIL.md ]] || cp "$REPO_DIR/council/COUNCIL.md" council/COUNCIL.md
[[ -f council/.gitignore ]] || cp "$REPO_DIR/council/.gitignore" council/.gitignore
echo "  [ok] council/ seeded"

# 2. Install the skill for both CLIs (project scope).
mkdir -p .claude/skills/council .opencode/skill/council
cp "$REPO_DIR/skill/SKILL.md" .claude/skills/council/SKILL.md
cp "$REPO_DIR/skill/SKILL.md" .opencode/skill/council/SKILL.md
echo "  [ok] skill installed for Claude Code and opencode"

# 3. Register MCP server with Claude Code.
if command -v claude >/dev/null 2>&1; then
  # Remove first so re-runs pick up a moved server path.
  claude mcp remove council --scope project >/dev/null 2>&1 || true
  claude mcp add council --scope project \
    -e COUNCIL_MODEL=claude \
    -e COUNCIL_DIR="$PROJECT_DIR/council" \
    -- python3 "$SERVER" >/dev/null
  echo "  [ok] Claude Code MCP registered (.mcp.json)"
  CLAUDE_STATUS="registered (.mcp.json)"
else
  echo "  [warn] 'claude' not on PATH — skipping Claude Code registration"
  CLAUDE_STATUS="skipped ('claude' not on PATH)"
fi

# 4. Register MCP server with opencode.
if [[ -f opencode.jsonc || -f opencode.json ]]; then
  echo "  [warn] opencode.jsonc/json already exists — add this block under \"mcp\" yourself:"
  cat <<EOF

  "council": {
    "type": "local",
    "command": ["python3", "$SERVER"],
    "environment": {
      "COUNCIL_MODEL": "gpt",
      "COUNCIL_DIR": "$PROJECT_DIR/council"
    },
    "enabled": true
  }

EOF
  OPENCODE_STATUS="manual merge required (opencode.jsonc/json exists)"
else
  cat > opencode.jsonc <<EOF
{
  "\$schema": "https://opencode.ai/config.json",
  "mcp": {
    "council": {
      "type": "local",
      "command": ["python3", "$SERVER"],
      "environment": {
        "COUNCIL_MODEL": "gpt",
        "COUNCIL_DIR": "$PROJECT_DIR/council"
      },
      "enabled": true
    }
  }
}
EOF
  echo "  [ok] opencode MCP registered (opencode.jsonc)"
  OPENCODE_STATUS="registered (opencode.jsonc)"
fi

echo
echo "Done."
echo "  Claude Code: $CLAUDE_STATUS"
echo "  opencode:    $OPENCODE_STATUS"
echo
echo "To launch the council:"
echo "  tmux new-session -s council    # start tmux"
echo "  claude                          # in pane 1"
echo "  # Ctrl-b %  to split"
echo "  opencode                        # in pane 2"
