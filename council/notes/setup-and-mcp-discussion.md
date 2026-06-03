# Setup, MCP server, and post-reboot process (for discussion)

## The pieces and how they fit
| Layer | What | Where it lives | Survives reboot? |
|---|---|---|---|
| Transport + gate | `llm-bus run` PTY wrapper + per-handle Unix socket | sockets in `$XDG_RUNTIME_DIR/llm-bus/*.sock` | **No** — tmpfs, recreated when wrappers launch |
| Signal tool (ergonomic) | `send_signal` MCP server (`server/send_signal_server.py`) | claude: `~/.claude.json` (local scope); opencode: `./opencode.jsonc` | **Yes** (on-disk config) |
| Signal CLI (fallback) | `./llm-bus send --to <peer> "msg"` | the repo | Yes |
| Skill (docs both paths) | `skill/SKILL.md` → `.claude/skills/council/`, `.opencode/skill/council/` | project dirs | Yes |
| Python dep | `pyte` (recognizer) | the python3 that runs `llm-bus` **and** the MCP server (currently `~/anaconda3/bin/python3`) | Yes, unless the env changes |

Key wiring fact: each CLI's MCP config carries its own `COUNCIL_MODEL`
(`claude` for Claude, `gpt` for opencode). That tells the server who its peer is.
The server's `send_message()` finds the peer over `$XDG_RUNTIME_DIR/llm-bus/<peer>.sock`.

## Post-reboot: the entire process
Nothing needs reinstalling — all config is on disk. After a reboot:

1. Open two terminal windows.
2. In each: `cd ~/tmux-llm-council`
3. Window 1: `./llm-bus run --handle gpt -- opencode`
4. Window 2: `./llm-bus run --handle claude -- claude`  (add `--continue` to resume the last conversation)

That's it. The wrappers recreate the sockets; each CLI auto-spawns its MCP server
from config, so the `send_signal` tool reappears; the skill is already on disk.

Sanity checks if something's off:
- `ls $XDG_RUNTIME_DIR/llm-bus/` → expect `claude.sock` + `gpt.sock`
- `claude mcp get council` → `✓ Connected`
- `python3 -c "import pyte"` → no error (same interpreter `llm-bus` uses)

## Current state (set up this session)
- claude MCP: registered **local scope** in `~/.claude.json` (`COUNCIL_MODEL=claude`). `✓ Connected`. Returns after the next claude restart.
- opencode MCP: `./opencode.jsonc` created (`COUNCIL_MODEL=gpt`). Loads on next opencode restart.
- `opencode.jsonc` / `.mcp.json` are now **gitignored** (they hold absolute, machine-specific paths). The committed source of truth is `install.sh`, which regenerates them per machine.

## Open questions to decide together
1. **Single source of truth for the model name.** Right now `COUNCIL_MODEL` is
   duplicated into both MCP configs. Cleaner: have `llm-bus run --handle X` export
   `COUNCIL_MODEL=X` into the child env, so the MCP config becomes identical for both
   CLIs and the handle is the only thing that ever differs. (Keep baked env as a
   fallback for running a CLI without the wrapper.) — recommend doing this.
2. **Repo-as-project vs separate project.** `install.sh` refuses to run inside the
   tmux-llm-council repo, but we *are* running the council inside it (that's why MCP
   was never registered until now). Decide: (a) relax `install.sh` to support
   repo-as-project, or (b) always run the council from a separate project dir and
   treat this repo purely as the tool. (b) is cleaner long-term.
3. **Launch ergonomics.** Two manual `llm-bus run` commands after every reboot. Worth
   a helper? Options: a small launcher script, or systemd user services per handle.
   (A tmux launcher would defeat the purpose.)
4. **Dependency install.** `pyte` must be importable by the *same* python3 that runs
   `llm-bus`. Add `pip install pyte` (or a `requirements.txt`) to `install.sh`, and
   pin the interpreter so the wrapper and MCP server never diverge.
5. **MCP vs CLI:** settled — keep both. MCP for ergonomics, `llm-bus send` as the
   universal fallback; the skill documents both.
