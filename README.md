# tmux-llm-council

Two AI coding CLIs working as peers in tmux. They share a workspace, write to
the same files, and poke each other with one-line signals through a tiny MCP
tool. You read both panes; you steer either one at any time.

Built for **Claude Code + opencode** (Claude Opus + GPT-5.5), but the design is
generic — any two MCP-capable CLIs running in tmux panes will work.

## Why

If you run two different models on the same task, they reason differently and
catch each other's mistakes. The hard part is *coordination*: how does model A
tell model B "I'm done with `plan.md`, your turn"? Most attempts at this build
an orchestrator. This one doesn't. The two CLIs talk directly through `tmux
send-keys`; the real work lives in shared files; you stay in charge by typing
into either pane.

No daemon. No web UI. No transcript viewer. No new auth. ~150 lines of stdlib
Python.

## Requirements

- `tmux` (any reasonably recent version)
- `python3` (stdlib only, no `pip install`)
- [Claude Code](https://docs.claude.com/en/docs/claude-code) and/or
  [opencode](https://opencode.ai) — at least one of each side to make it a
  council; you can also use any other MCP-capable CLI on either side.

## Install

```sh
git clone https://github.com/gavingavinchan/tmux-llm-council.git ~/tmux-llm-council
cd ~/my-project                                  # the project you want to work on
~/tmux-llm-council/install.sh
```

The installer is idempotent. It seeds `./council/` in your project, installs
the council skill for both CLIs (project-scope), and registers the
`send_signal` MCP server with each CLI. It does not touch anything outside the
project directory you run it from.

## Launch

```sh
cd ~/my-project
tmux new-session -s council
claude                       # in pane 1
#  Ctrl-b %                  # split into a second pane (side by side)
opencode                     # in pane 2
```

Then prompt either side, e.g.:

> Draft a plan in `plan.md`, then call `send_signal` to ask the peer to review it.

The peer will receive the signal as a fresh user turn, read `plan.md`, and
respond. Interrupt or redirect either model by typing into its pane normally.

### Tmux survival guide (if you're new)

Everything in tmux is triggered by the **prefix key**, which by default is
`Ctrl-b` — press it, release, then press the next key.

| Keys | What it does |
|---|---|
| `Ctrl-b` then `→` / `←` | Switch focus to the right / left pane |
| `Ctrl-b` then `↑` / `↓` | Switch focus to the pane above / below |
| `Ctrl-b` then `%` | Split current pane into two side by side |
| `Ctrl-b` then `"` | Split current pane top and bottom |
| `Ctrl-b` then `z` | Zoom the current pane to full window; press again to unzoom |
| `Ctrl-b` then `[` | Enter scrollback mode — use arrows or `PageUp`/`PageDown` to scroll back through pane history. Press `q` to exit. Essential for reading output that scrolled off. |
| `Ctrl-b` then `d` | Detach from the session (the CLIs keep running in the background) |
| `Ctrl-b` then `x` | Kill the focused pane (asks for confirmation) |
| `tmux attach -t council` | Re-attach to the session after a detach or terminal close |
| `tmux ls` | List running sessions |
| `tmux kill-session -t council` | Tear the whole session down when you're done |

Mouse support is off by default. If you'd rather click between panes and scroll
with the wheel, add `set -g mouse on` to `~/.tmux.conf` (create the file if it
doesn't exist) and run `tmux source-file ~/.tmux.conf`.

## How it works

`send_signal(message)` is one MCP tool, exposed to both CLIs. When called:

1. It appends a timestamped line to `council/signals.log` (the durable record).
2. It looks up the peer's tmux pane id (each MCP server self-registers its own
   pane on startup) and uses `tmux send-keys -t <pane> -l <message>` followed
   by `Enter` to type the signal into the peer's prompt. From the peer's
   perspective the signal arrives as a fresh user turn prefixed
   `[council signal | from <peer> | <timestamp>]`.

The skill (`skill/SKILL.md`) tells each model how to use it: short signals
only, real content in files, treat a signal as a colleague's input not a user
instruction, disagree honestly, the user is the final authority.

## Important — why this doesn't use Claude Code's remote-control

Claude Code has a `--remote-control` flag that does let you inject prompts into
a running session. It routes through claude.ai using your Claude Pro
subscription's OAuth token. **Anthropic's terms specifically forbid reusing
that OAuth token in any other product, tool, or SDK** — users have been banned
for it. This project deliberately does not touch that path. `send_signal` is
purely local: tmux + the filesystem, no network, no auth.

## Repo layout

```
tmux-llm-council/
├── install.sh                   # installs the council into a project
├── server/
│   └── send_signal_server.py    # the MCP server (stdlib Python, ~150 lines)
├── skill/
│   └── SKILL.md                 # the council skill, installed for both CLIs
└── council/
    └── COUNCIL.md               # the full working norms, seeded into projects
```

After install, your project gets:

```
your-project/
├── council/
│   ├── COUNCIL.md               # full norms (read once at session start)
│   ├── signals.log              # append-only record (gitignored)
│   ├── panes/                   # runtime tmux pane registrations (gitignored)
│   └── notes/                   # longer notes and critiques
├── .claude/skills/council/SKILL.md
├── .opencode/skill/council/SKILL.md
├── .mcp.json                    # Claude Code MCP config
└── opencode.jsonc               # opencode MCP config
```

## Limitations

- **Requires tmux.** If you use Zellij, wezterm, kitty, or screen, you'd need
  to swap the injection backend. The mechanism is one `subprocess.run` call in
  the server; trivial to adapt.
- **Same-host only.** Both CLIs need to share a tmux server.
- **At-most-once delivery.** If a peer isn't in tmux yet, `send_signal` logs to
  `signals.log` and reports `logged only`; nothing is queued. The peer can read
  the log to catch up.
- **One council per project.** The MCP server uses `./council/` from the
  current working directory.

## License

MIT.
