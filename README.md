# tmux-llm-council

Two AI coding CLIs working as peers in ordinary terminal windows. They share a
workspace, write to the same files, and poke each other with one-line signals
through a tiny MCP tool. You read both windows; you steer either one at any
time.

Built and tested with **Claude Code 2.1+ and opencode 1.15+**. The server is a
minimal MCP stdio implementation; the PTY recognizer currently detects known
modal/menu blockers for those two CLIs. `council codex` can launch Codex CLI as
an experimental seat, but it has no calibrated modal recognizer yet and uses the
same permissive fallback as other inconclusive states.

## Why

If you run two different models on the same task, they reason differently and
catch each other's mistakes. The hard part is *coordination*: how does model A
tell model B "I'm done with `plan.md`, your turn"? Most attempts at this build
an orchestrator. This one doesn't. The two CLIs talk through a local PTY wrapper
and per-handle Unix socket; the real work lives in shared files; you stay in
charge by typing into either window.

No daemon. No web UI. No transcript viewer. No new auth.

Signal history and debug logs are off by default. A signal is offered to the
peer's local socket, then disappears unless you explicitly opt into history or
debug capture.

## Requirements

- `python3`
- `pyte` for the terminal-screen recognizer that detects known modal blockers.
  The installer does not install Python packages for you; install it once with
  the same `python3` that will run `llm-bus`:

  ```sh
  python3 -m pip install -r ~/tmux-llm-council/requirements.txt
  ```

- [Claude Code](https://docs.claude.com/en/docs/claude-code) and
  [opencode](https://opencode.ai) for the tested two-model council.

## Install

```sh
git clone https://github.com/gavingavinchan/tmux-llm-council.git ~/tmux-llm-council
cd ~/my-project                                  # the project you want to work on
~/tmux-llm-council/install.sh
```

See `INSTALLATION.md` for a slower step-by-step install and another-machine
test checklist.

The installer is idempotent. It seeds `./council/` in your project, installs
the `agent-signaler` and `council` skills for both CLIs (project-scope), and
registers the `send_signal` MCP server with each CLI when it can. If
`opencode.jsonc` or `opencode.json` already exists, it prints the MCP block for
you to merge manually rather than rewriting your config.

The installed files are project-scoped: `council/`, `.claude/skills/`,
`.opencode/skill/`, `.mcp.json`, and `opencode.jsonc`. The installer invokes
`claude` and may read or write Claude Code's own config or state as a side
effect.

## Launch

```sh
cd ~/my-project
~/tmux-llm-council/bin/council claude      # window 1
~/tmux-llm-council/bin/council gpt         # window 2
# experimental; no calibrated modal recognizer yet:
~/tmux-llm-council/bin/council codex
```

Launch both seats from the same project directory. The project directory is part
of the runtime socket namespace.

Extra CLI arguments can follow `--`, for example
`~/tmux-llm-council/bin/council claude -- --continue`.

If you add `~/tmux-llm-council/bin` to `PATH`, those become `council claude`
and `council gpt`. The lower-level `llm-bus start ...` commands still work.

Then prompt either side, e.g.:

> Draft a plan in `plan.md`, then call `send_signal` to ask the peer to review it.

Signals are withheld only when the wrapper positively recognizes a known
modal/selection state, such as a permission prompt or slash menu. Unknown,
inconclusive, busy, unstable, unsupported, and otherwise unrecognized states are
delivered for usability, and their status includes `permissive` when the
recognizer did not positively classify the state as injectable. By default,
withheld and permissive-debug records are not written to disk.

## How it works

`send_signal(message)` is one MCP tool, exposed to both CLIs. When called:

1. It connects to the peer's per-handle Unix socket, for example
   `$XDG_RUNTIME_DIR/llm-bus/<project-namespace>/gpt.sock`, and offers the
   bracketed signal to that peer's PTY wrapper. The wrapper keeps a live rendered
   screen model and writes text plus Enter unless the current screen is
   positively recognized as a known modal/selection state. Markers such as
   `[council signal | from <peer> | <ts>] body [/council]` let the receiving
   model demarcate the signal span if it interleaves with other input.
2. If `COUNCIL_HISTORY=1` is set, it also appends the sanitized signal to
   `signals.log` in the configured history directory.

The installed skills tell each model how to use it. `agent-signaler` covers
transport mechanics and safety: short signals, bracketed spans, optional
history/debug capture, and withheld delivery. `council` covers workflow norms:
real content in files, signals as peer input rather than user instruction,
honest disagreement, and the user as final authority.

## Safety model

`send_signal` is PTY keystroke injection with a deliberately permissive screen
gate. It does **not** call any private API. The wrapper withholds only when it
positively recognizes a known modal/selection state. If recognition is
inconclusive, it delivers anyway. This is intentionally less safe than the
previous fail-closed allowlist, but keeps the tool usable when prompt recognition
drifts.

The wrapper also rejects unsafe message content before looking at the screen:
multi-line/control-character payloads are withheld, as are messages whose first
non-space character is `/`, `!`, or `@`.

Automated typing is **keystroke-equivalent but not attention-equivalent**: a
peer may signal a window you are not looking at, in a state your own hands would
not have typed into. Unknown pagers, editors, update/login prompts, model/file
pickers, unsupported CLIs, and future TUI states may receive signal text plus
Enter if they are not recognized as modal. The tool relies on short,
recoverable signals, visible windows, and honest status/debug output.

## Optional local history and debug logs

By default, `send_signal` does not create `signals.log`, and withheld or
permissive delivery attempts do not create `withheld.log` or screen captures.
These are local diagnostics you can enable explicitly:

```sh
COUNCIL_HISTORY=1                 # write signals.log
COUNCIL_DEBUG_WITHHOLD=1          # write withheld.log, including permissive sends
COUNCIL_DEBUG_SCREEN_CAPTURE=1    # include rendered screen text captures
```

If `COUNCIL_DIR` is set, opt-in history/debug files are written there. Otherwise
future global-install work will use a user-state directory outside the project.

## Known limitations (alpha)

The delivery policy is intentionally permissive. If you leave an **unsent draft
paused** in a pane's input box, a peer signal can be typed into that draft and
submitted with it. If the screen is unstable or unrecognized, the wrapper may
still deliver after its short stability wait. Until this is tightened with a
real empty-box or draft-preservation invariant, **clear the input box of any
council pane you expect to receive signals** — don't park half-written text
there.

## A note on Claude Code's remote-control flag

Claude Code has a `--remote-control` mode that routes prompts through claude.ai
using your Pro OAuth token. `send_signal` deliberately doesn't use that path —
it stays purely local (PTY + Unix socket + filesystem, no network, no auth). To my
understanding this complies with Anthropic's terms of service. This is not
legal advice and does not guarantee that any particular CLI vendor permits this
workflow — terms change, and it's on you to check them when you use this.

## Repo layout

```
tmux-llm-council/
├── install.sh                   # installs the council into a project
├── server/
│   └── send_signal_server.py    # the MCP server
├── llm_bus/                     # PTY relay, socket transport, recognizer
├── llm-bus                      # command-line wrapper
├── skill/
│   ├── agent-signaler/SKILL.md  # transport mechanics and safety skill
│   ├── council/SKILL.md         # council workflow skill
│   └── SKILL.md                 # temporary compatibility copy
└── council/
    └── COUNCIL.md               # the full working norms, seeded into projects
```

After install, your project gets:

```
your-project/
├── council/
│   ├── COUNCIL.md               # full norms (read once at session start)
│   ├── signals.log              # append-only record (gitignored)
│   ├── withheld.log             # withheld signal attempts (gitignored)
│   └── notes/                   # longer notes and critiques
├── .claude/skills/agent-signaler/SKILL.md
├── .claude/skills/council/SKILL.md
├── .opencode/skill/agent-signaler/SKILL.md
├── .opencode/skill/council/SKILL.md
├── .mcp.json                    # Claude Code MCP config
└── opencode.jsonc               # opencode MCP config
```

## Limitations

- **Same-host only.** Both CLIs need access to the same local Unix-socket runtime
  directory.
- **At-most-once delivery.** If a peer wrapper is not running, `send_signal`
  reports that it was not delivered; nothing is queued or logged unless optional
  history is enabled.
- **One council per project.** The installer configures each MCP server with
  that project's `council/` directory. Runtime sockets are namespaced per project
  by default so separate projects can each have a `claude`, `gpt`, or `codex`
  seat.

## License

Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
