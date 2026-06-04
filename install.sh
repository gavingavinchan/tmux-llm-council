#!/usr/bin/env bash
# Install tmux-llm-council into the current project directory.
#
# Run this from the project where you want to run the council, e.g.:
#   cd ~/my-project
#   /path/to/tmux-llm-council/install.sh
#
# It will:
#   - seed ./council/ with COUNCIL.md and .gitignore
#   - install the agent-signaler and council skills for both CLIs
#   - register the send_signal MCP server with Claude Code (.mcp.json)
#   - register the send_signal MCP server with opencode (opencode.jsonc)
#
# Idempotent. Re-run any time the repo moves.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER="$REPO_DIR/server/send_signal_server.py"
PROJECT_DIR="$(pwd)"
ALLOW_REPO_PROJECT=0

for arg in "$@"; do
  case "$arg" in
    --allow-repo-project)
      ALLOW_REPO_PROJECT=1
      ;;
    -h|--help)
      echo "usage: $0 [--allow-repo-project]"
      exit 0
      ;;
    *)
      echo "error: unknown argument: $arg" >&2
      exit 1
      ;;
  esac
done

if [[ ! -f "$SERVER" ]]; then
  echo "error: server not found at $SERVER" >&2
  exit 1
fi
if [[ "$REPO_DIR" == "$PROJECT_DIR" && "$ALLOW_REPO_PROJECT" != "1" ]]; then
  echo "error: run this from your project directory, not from inside the tmux-llm-council repo." >&2
  echo "       if you are dogfooding the tool repo itself, rerun with --allow-repo-project." >&2
  exit 1
fi

opencode_mcp_registered() {
  local file
  for file in opencode.jsonc opencode.json; do
    [[ -f "$file" ]] || continue
    grep -Fq '"council"' "$file" || continue
    grep -Fq "$SERVER" "$file" || continue
    grep -Fq '"COUNCIL_MODEL"' "$file" || continue
    grep -Fq '"gpt"' "$file" || continue
    grep -Fq '"COUNCIL_DIR"' "$file" || continue
    grep -Fq "$PROJECT_DIR/council" "$file" || continue
    return 0
  done
  return 1
}

echo "Installing tmux-llm-council"
echo "  repo:    $REPO_DIR"
echo "  project: $PROJECT_DIR"
echo

command -v python3 >/dev/null 2>&1 || \
  echo "  [warn] python3 not on PATH — required to run the MCP server."
python3 -c 'import pyte' >/dev/null 2>&1 || \
  echo "  [warn] python3 module 'pyte' not importable — required for llm-bus screen recognition."

# 1. Seed council/ working directory.
mkdir -p council/notes
[[ -f council/COUNCIL.md ]] || cp "$REPO_DIR/council/COUNCIL.md" council/COUNCIL.md
[[ -f council/.gitignore ]] || cp "$REPO_DIR/council/.gitignore" council/.gitignore
echo "  [ok] council/ seeded"

# 2. Install the skills for both CLIs (project scope).
mkdir -p \
  .claude/skills/agent-signaler \
  .claude/skills/council \
  .opencode/skill/agent-signaler \
  .opencode/skill/council
cp "$REPO_DIR/skill/agent-signaler/SKILL.md" .claude/skills/agent-signaler/SKILL.md
cp "$REPO_DIR/skill/council/SKILL.md" .claude/skills/council/SKILL.md
cp "$REPO_DIR/skill/agent-signaler/SKILL.md" .opencode/skill/agent-signaler/SKILL.md
cp "$REPO_DIR/skill/council/SKILL.md" .opencode/skill/council/SKILL.md
echo "  [ok] agent-signaler and council skills installed for Claude Code and opencode"

# 3. Register MCP server with Claude Code.
if command -v claude >/dev/null 2>&1; then
  # Remove first so re-runs pick up a moved server path.
  claude mcp remove council --scope project >/dev/null 2>&1 || true
  claude mcp add council --scope project \
    -e COUNCIL_MODEL=claude \
    -e COUNCIL_DIR="$PROJECT_DIR/council" \
    -e COUNCIL_PROJECT_DIR="$PROJECT_DIR" \
    -- python3 "$SERVER" >/dev/null
  echo "  [ok] Claude Code MCP registered (.mcp.json)"
  CLAUDE_STATUS="registered (.mcp.json)"
else
  echo "  [warn] 'claude' not on PATH — skipping Claude Code registration"
  CLAUDE_STATUS="skipped ('claude' not on PATH)"
fi

# 4. Register MCP server with opencode.
if [[ -f opencode.jsonc || -f opencode.json ]]; then
  if opencode_mcp_registered; then
    echo "  [ok] opencode MCP already registered (opencode.jsonc/json)"
    OPENCODE_STATUS="already registered (opencode.jsonc/json)"
  else
    echo "  [warn] opencode.jsonc/json already exists — add this block under \"mcp\" yourself:"
    cat <<EOF

  "council": {
    "type": "local",
    "command": ["python3", "$SERVER"],
    "environment": {
      "COUNCIL_MODEL": "gpt",
      "COUNCIL_DIR": "$PROJECT_DIR/council",
      "COUNCIL_PROJECT_DIR": "$PROJECT_DIR"
    },
    "enabled": true
  }

EOF
    OPENCODE_STATUS="manual merge required (opencode.jsonc/json exists)"
  fi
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
        "COUNCIL_DIR": "$PROJECT_DIR/council",
        "COUNCIL_PROJECT_DIR": "$PROJECT_DIR"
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
echo "  $REPO_DIR/bin/council claude      # terminal window 1"
echo "  $REPO_DIR/bin/council gpt         # terminal window 2"
echo
echo "Optional: add $REPO_DIR/bin to PATH, then use: council claude / council gpt"
