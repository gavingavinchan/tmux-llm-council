# PTY Relay Milestone 1 Notes

Implemented the no-tmux PTY transport as `llm-bus`:

- `llm-bus run --handle <name> -- <cmd>` spawns `<cmd>` in a child PTY, relays
  terminal input/output, forwards resize, restores the parent tty on exit, and
  owns `$XDG_RUNTIME_DIR/llm-bus/<handle>.sock` or `$LLM_BUS_RUNTIME_DIR/<handle>.sock`.
- `llm-bus send --to <name> "msg"` sends one JSON request to the handle socket.
- `server/send_signal_server.py` still logs to `council/signals.log` first, then
  sends the bracketed council signal through the peer socket instead of tmux.

Safety decision: injection is positive-allowlist only. The wrapper writes no text
and no Enter unless the live rendered screen is positively recognized as normal
text-entry for the configured CLI profile. Permission prompts, slash menus, busy
states, alt-screen programs, unstable screens, and unknown profiles all withhold
and append to `council/withheld.log`.

Dependency decision: `pyte` is used for the recognizer because the Round 5 probe
harness already used it successfully to maintain a rendered terminal screen model.
The relay and socket transport remain stdlib; only screen recognition depends on
`pyte`.

Busy-state decision: milestone 1 classifies busy screens but does not inject into
them yet. The design allows busy/queue injection later if fixtures prove it safe,
but this first implementation keeps the gate narrower to avoid false-positive
NORMAL detection.
