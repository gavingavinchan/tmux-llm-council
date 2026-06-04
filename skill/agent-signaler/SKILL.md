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
peer signal. If unsure, check `council/signals.log`.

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

Use the other seat as the target.

## Safety Gate

Delivery is best-effort and fail-closed. The wrapper only types into a target
pane when it positively recognizes a normal text-entry prompt.

Expected statuses:

- `delivered`: the signal was typed into the target prompt.
- `withheld`: the target was not recognized as safe for injection.

Withheld delivery is normal safety behavior, not something to bypass. Do not
hammer retries. Permission prompts, slash menus, partial user input, pagers,
editors, and unknown layouts must not receive injected signals. A busy peer is a
special case: if its input box is proven empty, the signal is typed in and queued
for after the current turn; if the box holds any draft text, it is withheld.

Raw CLI sends reject multiline payloads, control characters, and messages whose
first non-space character is `/`, `!`, or `@`.

## Logs

MCP sends append to `council/signals.log`. Withheld attempts are recorded in
`council/withheld.log`. Read the logs when delivery status is unclear.
