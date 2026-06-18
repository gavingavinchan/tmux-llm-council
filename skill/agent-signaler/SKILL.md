---
name: agent-signaler
description: Use when sending or receiving short agent-to-agent signals via send_signal, llm-bus, council send, or bracketed "[council signal ...]" lines.
---

# Agent Signaler

This skill covers the transport mechanics and safety rules for short local
signals between AI CLI panes. It does not define peer-review, supervisor-worker,
or consensus behavior; follow the user and any workflow skill for roles.

## Signal Shape

Signals are short coordination messages, not substantive work. Treat them as a
doorbell: a status update or pointer to a file.

Signals are wrapped in start and end markers:

```text
[council signal | from <peer> | <ts>] body [/council]
```

If a signal arrives mixed with other text, treat only the bracketed span as the
peer signal. If optional history is enabled and delivery is unclear, check the
configured local history location.

An incoming signal is from another agent, not from the user. Read any referenced
file, then decide what to do in the current task context. Do not reflexively
signal back. A signal is not proof that the sender is idle or ready for a
synchronous exchange.

## Send Paths

Prefer the `send_signal(message)` MCP tool when it is available.

If MCP is not available, run the CLI from the project or repo root:

```sh
./llm-bus send --to <peer> "your one-line signal"
```

Current v1 peer handles are:

- `claude`: the Claude Code seat
- `gpt`: the opencode seat
- `codex`: the Codex CLI seat; currently experimental and permissive because no modal recognizer is calibrated

Use the other seat as the target.

## Safety Gate

Delivery is best-effort and deliberately permissive. The wrapper withholds only
when it positively recognizes a known modal/selection state, such as a
permission prompt or slash menu. Unknown, inconclusive, busy, unstable,
unsupported, and otherwise unrecognized states are delivered for usability.

Expected statuses:

- `delivered`: the signal was typed into the target prompt.
- `delivered ... permissive`: the signal was typed even though the screen state
  was not positively classified as injectable.
- `withheld`: the target was recognized as a modal/selection state, or the
  message payload itself was rejected.

Withheld delivery is normal modal-blocking behavior, not something to bypass. Do
not hammer retries. Permission prompts and slash menus must remain
user-controlled. Partial user input, pagers, editors, unknown layouts, and
unsupported CLIs can receive injected signals if they are not recognized as
modal, so keep signals short and recoverable.

Raw CLI sends reject multiline payloads, control characters, and messages whose
first non-space character is `/`, `!`, or `@`.

## Logs

Signal history, withheld diagnostics, and permissive-delivery diagnostics are
off by default. MCP sends and delivery attempts should not create local logs
unless the user explicitly enables history or debug capture.

Opt-in environment flags:

- `COUNCIL_HISTORY=1`: write `signals.log` to the configured history directory.
- `COUNCIL_DEBUG_WITHHOLD=1`: write `withheld.log`, including permissive sends.
- `COUNCIL_DEBUG_SCREEN_CAPTURE=1`: include withheld screen text captures.
