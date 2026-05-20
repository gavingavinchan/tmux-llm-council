# tmux-llm-council

Two AI coding CLIs working as peers in tmux. They share a workspace, write to
the same files, and poke each other with one-line signals through a tiny MCP
tool. You read both panes; you steer either one at any time.

Built and tested with **Claude Code 2.1+ and opencode 1.15+**. The server is a
minimal MCP stdio implementation; other MCP-capable CLIs in tmux panes are
likely to work too, but only those two are exercised.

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
- [Claude Code](https://docs.claude.com/en/docs/claude-code) and
  [opencode](https://opencode.ai) for the tested two-model council.

## Install

```sh
git clone https://github.com/gavingavinchan/tmux-llm-council.git ~/tmux-llm-council
cd ~/my-project                                  # the project you want to work on
~/tmux-llm-council/install.sh
```

The installer is idempotent. It seeds `./council/` in your project, installs
the council skill for both CLIs (project-scope), and registers the
`send_signal` MCP server with each CLI when it can. If `opencode.jsonc` or
`opencode.json` already exists, it prints the MCP block for you to merge
manually rather than rewriting your config.

The installed files are project-scoped: `council/`, `.claude/skills/`,
`.opencode/skill/`, `.mcp.json`, and `opencode.jsonc`. The installer invokes
`claude` and may read or write Claude Code's own config or state as a side
effect.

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

When the peer pane is idle at the prompt, the signal lands as a fresh user turn.
If the pane is in another state, the keystrokes land in that state like ordinary
keyboard input. Interrupt or redirect either model by typing into its pane
normally.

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
   by `Enter` to type the signal into the peer pane. The peer's tmux pane
   receives the keystrokes as if the user had typed them. When the pane is idle
   at the prompt, the signal lands as a fresh user turn; when it is not, the
   keystrokes mix with whatever state the pane is in. Markers such as
   `[council signal | from <peer> | <ts>] body [/council]` let the receiving
   model demarcate the signal span if it interleaves with other input.

The skill (`skill/SKILL.md`) tells each model how to use it: short signals
only, real content in files, treat a signal as a colleague's input not a user
instruction, disagree honestly, the user is the final authority.

## Operational limits

`send_signal` is deliberately just tmux keystroke injection: it types the
bracketed signal into the peer pane and presses Enter. It does **not** inspect
the peer CLI's UI state and does **not** call any private API. This keeps the
tool simple, local, and version-portable across CLI updates.

The trade-off: the keystrokes land wherever the peer pane currently is. If the
peer pane is in a permission prompt, picker, shell, editor, or other modal state
when a signal arrives, the trailing `Enter` interacts with that state like
unexpected keyboard input would. The tool is not bypassing permissions — it is
sending ordinary input — but ordinary input can still pick a highlighted option.

Automated typing is **keystroke-equivalent but not attention-equivalent**: a
peer may signal a pane you are not looking at, in a state your own hands would
not have typed into. The tool relies on short, recoverable signals, visible
panes, and the durable `council/signals.log` rather than hidden UI
introspection. Keep both panes visible while using the council; if a signal
seems lost or interleaved, `council/signals.log` is the source of truth.

## A note on Claude Code's remote-control flag

Claude Code has a `--remote-control` mode that routes prompts through claude.ai
using your Pro OAuth token. `send_signal` deliberately doesn't use that path —
it stays purely local (tmux + filesystem, no network, no auth). To my
understanding this complies with Anthropic's terms of service. This is not
legal advice and does not guarantee that any particular CLI vendor permits this
workflow — terms change, and it's on you to check them when you use this.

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
- **One council per project.** The installer configures each MCP server with
  that project's `council/` directory.

## License

MIT.
