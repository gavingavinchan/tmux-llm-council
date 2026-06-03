# Plan: Keep Message Injection Without Tmux

## Position

Drop tmux by moving the injection point from "tmux pane" to "PTY owner".

The best replacement is a small local wrapper that launches each AI CLI under a
pseudoterminal, proxies bytes between the real OS terminal and the child CLI,
and listens on a per-session Unix socket for injected council messages. When a
peer sends a signal, the sender's MCP server connects to the recipient wrapper's
socket; the wrapper writes the bracketed signal plus Enter to the child PTY
master. The receiving CLI sees the same kind of input it would have seen from a
keyboard, but the user is in normal terminal windows, not tmux panes.

This preserves the feature the user likes: one CLI can make a short typed message
appear at another CLI's prompt as a fresh turn when that CLI is idle.

## Hard Constraint

There is no portable, generic way to inject keystrokes into an arbitrary already
running terminal window once `TIOCSTI` is disabled.

Rejected generic approaches:

- `TIOCSTI`: unavailable here because `dev.tty.legacy_tiocsti=0`.
- Writing to `/proc/<pid>/fd/0`: for a terminal-backed process this usually means
  writing to the PTY slave side, which is output/display direction, not input
  from the terminal emulator to the process. It is not a reliable stdin injector.
- Named pipes: only work if the CLI was originally started with that pipe as
  stdin; they cannot replace stdin for an already running interactive CLI.
- MCP-only inbox: safe and local, but MCP is request/response from the client. It
  does not provide an unsolicited "new user turn" in the receiving CLI.
- Clipboard tricks: still need a way to invoke paste/Enter in the target window.
- Window automation (`xdotool`, `wtype`, AppleScript, accessibility APIs): useful
  as optional adapters, but not the core. They are focus-sensitive,
  desktop-specific, security-policy-specific, and can interact with the user's
  active window.
- Terminal remote-control APIs: viable for specific terminals like kitty or
  WezTerm, but require terminal-specific setup and should be optional backends,
  not the default transport.

So the core design decision is: if we want portable injection without tmux, the
project must own the input side from process start. A PTY wrapper is the cleanest
way to do that.

## Proposed User Flow

The user opens two normal terminal windows themselves.

Window 1:

```sh
cd ~/my-project
llm-bus run --handle claude -- claude
```

Window 2:

```sh
cd ~/my-project
llm-bus run --handle gpt -- opencode
```

The two terminals are ordinary OS terminal windows. Native terminal selection,
scroll wheel behavior, window management, font settings, tabs, and mouse handling
belong to the user's terminal emulator, not tmux.

The MCP tool remains conceptually the same:

```text
send_signal(message)
```

For v1 compatibility, `claude` sends to `gpt` and `gpt` sends to `claude`. Later,
this can become handle-addressed `send_to(recipient, message)`.

## Runtime Model

Use project-local runtime state, initially under the existing `council/` tree to
minimize churn:

```text
council/
├── signals.log
├── handles.json
├── sockets/
│   ├── claude.sock
│   └── gpt.sock
└── notes/
```

`handles.json` example:

```json
{
  "claude": {
    "socket": "/home/gavin/project/council/sockets/claude.sock",
    "pid": 12345,
    "command": ["claude"],
    "updated_at": "2026-06-01T12:00:00"
  },
  "gpt": {
    "socket": "/home/gavin/project/council/sockets/gpt.sock",
    "pid": 12346,
    "command": ["opencode"],
    "updated_at": "2026-06-01T12:00:10"
  }
}
```

The wrapper owns the socket for its handle. The MCP server never needs tmux pane
ids. It only needs the sender handle, recipient handle, and `COUNCIL_DIR`.

## Delivery Path

1. AI CLI calls `send_signal({"message": "plan updated, review please"})`.
2. MCP server sanitizes and truncates the message exactly as today.
3. MCP server appends to `council/signals.log` before attempting live delivery.
4. MCP server looks up the recipient handle in `handles.json`.
5. MCP server connects to the recipient's Unix socket.
6. Recipient wrapper validates the local request and writes this to its child PTY
   master:

```text
[council signal | from claude | 2026-06-01T12:00:00] plan updated, review please [/council]\r
```

7. Receiving CLI sees normal terminal input. If it is idle at a prompt, this is a
   new submitted turn. If it is in a modal state, it has the same limitations as
   the current tmux version.

The delivery semantics should remain at-most-once. If the wrapper socket is
missing or stale, the message is still logged and the tool reports `logged only`.

## PTY Wrapper Design

Add a small command, for example `llm-bus run`, implemented in Python stdlib.

Responsibilities:

- Allocate a PTY with `pty.fork()` or equivalent.
- Exec the requested CLI in the child process.
- Put the user's real terminal into raw mode while the child runs.
- Forward bytes from real terminal stdin to the child PTY master.
- Forward bytes from child PTY master to real terminal stdout.
- Listen on a Unix domain socket for injection requests.
- On injection, write sanitized UTF-8 bytes plus `\r` to the child PTY master.
- Forward terminal resize events with `SIGWINCH` and `TIOCSWINSZ`.
- Clean up socket and handle registration on exit.

This is not `TIOCSTI`. The wrapper is not trying to push bytes into some other
process's controlling terminal from the outside. It is the legitimate PTY master
for the child it launched.

## Why This Preserves Native Terminal Behavior

Tmux sits between the user and terminal as a terminal multiplexer. It changes
scrollback, pane selection, mouse handling, copy mode, and key interpretation.

The PTY wrapper is much thinner. The user is still in their normal terminal
window, and there are no panes. The wrapper forwards terminal input/output bytes
to one child CLI. Mouse escape sequences, bracketed paste, color, alternate
screen, and resize events can pass through transparently. Text selection and
scroll wheel behavior are governed by the terminal emulator rather than tmux.

There is still one caveat: if the child CLI itself enables mouse reporting or an
alternate screen, the terminal may behave according to that CLI's mode. But that
is true when running the CLI directly too; it is not a tmux-specific degradation.

## Security Posture

Keep the existing local-only posture.

- Unix sockets only; no TCP listener.
- Runtime directory mode `0700` where possible.
- Socket files owned by the current user.
- Message sanitization remains: one line, printable chars only, max length.
- Append to `signals.log` before delivery.
- No OAuth reuse, no private CLI APIs, no transcript scraping.
- Do not try to inspect or bypass permission prompts.

An optional random per-session token can be stored in each handle record and
required in socket requests. File permissions are probably enough for a local
single-user tool, but a token is cheap defense against accidental writes by other
same-user tools that discover the socket path.

## Compatibility With Current Repo

Minimal migration path:

- Keep `send_signal(message)` and the current bracketed signal format.
- Keep `council/signals.log` and `council/notes/`.
- Replace `council/panes/*.pane` with `council/handles.json` plus
  `council/sockets/*.sock`.
- Keep `COUNCIL_MODEL=claude|gpt` for the first implementation.
- Add `COUNCIL_TRANSPORT=pty` or infer the PTY backend from the presence of a
  handle socket.
- Remove the install-time tmux requirement.
- Change launch docs from `tmux new-session` to two ordinary terminal windows
  running `llm-bus run`.

Later, if the project still wants the broader bus direction from `FUTURE_WORK.md`,
rename the vocabulary from model pair to handles:

- `register(handle)` becomes the wrapper registration step.
- `send_to(recipient, message)` sends to one or more handle sockets.
- `send_signal(message)` remains a compatibility wrapper for the two-model
  council case.

## Files To Add Or Change

Suggested implementation shape:

- `server/send_signal_server.py`: keep MCP JSON-RPC handling, sanitization, and
  log writing; replace tmux delivery with backend dispatch.
- `server/pty_runner.py`: new PTY wrapper executable used as
  `llm-bus run --handle <handle> -- <command...>`.
- `server/runtime.py`: small shared helpers for paths, handle registration,
  atomic JSON writes, stale socket detection, and signal log appends.
- `install.sh`: stop warning about missing tmux; install/register the same MCP
  server; print the new two-window launch instructions.
- `README.md`: document the PTY-wrapper model and explicitly state that already
  running arbitrary terminals cannot be injected into portably.
- `council/COUNCIL.md` and `skill/SKILL.md`: replace tmux/pane wording with
  terminal/session/handle wording.

Keep dependencies at stdlib-only for the first version.

## Optional Backends

After the PTY wrapper works, add backend abstraction only if useful.

Possible optional delivery adapters:

- `pty-wrapper`: default and recommended; portable because the project owns the
  PTY master from launch.
- `tmux`: legacy backend for users who still want panes.
- `kitty`: use kitty remote control to send text to a registered window.
- `wezterm`: use WezTerm CLI/mux primitives to send text to a registered pane.
- `xdotool`: X11-only fallback, probably opt-in and clearly marked unsafe around
  focus.
- `macos-accessibility`: AppleScript or Accessibility API backend, opt-in.

Do not make desktop automation the default. It is more magical and less reliable
than owning the PTY.

## Tests

Useful tests can avoid real Claude/opencode processes.

- Unit test message sanitization and max length.
- Unit test handle registration and stale socket cleanup.
- Unit test MCP JSON-RPC initialize, tools/list, and tools/call responses.
- Integration test with a fake child process that reads stdin and writes received
  lines to a temp file.
- Start two PTY wrappers around fake children, call `send_signal`, and assert the
  recipient child received exactly one bracketed line.
- Test missing recipient socket returns `logged only` while still appending to
  `signals.log`.
- Test wrapper cleanup removes socket files on normal exit.

## Main Risks

- PTY proxy correctness is subtle: raw mode restoration, resize handling,
  subprocess exit, and Ctrl-C behavior must be solid or the tool will feel worse
  than tmux.
- Some AI CLIs may use terminal features that expose bugs in the proxy. The first
  implementation should be tested with Claude Code and opencode specifically.
- Injection is still not attention-aware. A signal can still land in a permission
  prompt or picker if the recipient is not idle.
- This cannot attach to an already running CLI that was not launched under the
  wrapper. That limitation should be stated plainly in the README.

## Recommendation

Implement the PTY wrapper first and treat it as the new default transport. It is
the only approach that is local, generic across terminal emulators, independent
of `TIOCSTI`, compatible with normal OS terminal windows, and close to the
current mental model of "type this short signal into the peer CLI".

Keep tmux as a legacy optional backend only if there is demand. Treat kitty,
WezTerm, and OS automation as later convenience adapters, not as the foundation.
