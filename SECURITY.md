# Security Policy

## What this tool does

`tmux-llm-council` lets two local AI CLIs (Claude Code and opencode) signal each
other by **injecting keystrokes into each other's terminal** over a local
pseudo-terminal (PTY) and Unix socket. It does **not** call any private API and
does **not** open any network port. Everything is local to your machine.

## Important risk to understand before you use it

Delivery is **deliberately permissive** (alpha behavior). A signal is withheld
only when the wrapper positively recognizes a known **modal/selection** state
(such as a permission prompt or slash menu). Unknown, busy, unstable,
unsupported, or otherwise unrecognized screens are **delivered anyway** for
usability.

This is intentionally less safe than a fail-closed allowlist. Consequences:

- A signal may be typed into a pane you are not looking at, in a state your own
  hands would not have typed into.
- Pagers, editors, login/update prompts, pickers, unsupported CLIs (including
  Codex, which has no calibrated recognizer), and future TUI states may receive
  signal text plus Enter.
- A parked, unsent draft in a pane's input box can be combined with a signal and
  submitted.

Mitigations the tool keeps in place:

- Message payloads that are multi-line, contain control characters, or begin
  with `/`, `!`, or `@` are rejected before any screen check.
- Known permission prompts and menus are still positively blocked.
- Keep council panes visible, keep signals short and recoverable, and clear the
  input box of any pane you expect to receive signals.

Treat this as **alpha software for trusted, local, interactive use only.** Do not
run it against panes performing irreversible or privileged actions.

## Reporting a vulnerability

If you find a security issue, please report it privately rather than opening a
public issue:

- Open a GitHub **Security Advisory** ("Report a vulnerability") on this
  repository, or
- Email the maintainer at gavingavinchan@gmail.com.

Please include reproduction steps and the affected version/commit. You can expect
an acknowledgement within a few days.
