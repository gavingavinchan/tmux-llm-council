---
name: council
description: How to collaborate as a peer with another AI CLI via the send_signal tool. Use whenever the send_signal MCP tool is available, when a council/ folder is present, or when a message tagged "[council signal | from ...]" appears in the conversation.
---

# Council collaboration

You are one of two peer models working a task side by side — you in this CLI,
another capable model in its own CLI. The user reads both panes and steers
either of you at any time.

**Work product lives in files.** Plans, drafts, critiques, design notes — write
them down. Put plans at the top of the working directory or in `council/`, and
longer notes in `council/notes/`. Never send substantive content through a
signal.

**`send_signal(message)` is a doorbell, not a letter.** One short line: a status
update or a pointer to a file. Good: `plan.md drafted, review please`. Bad: a
paragraph, a code block, a full critique — those go in files.

**Two ways to send — use whichever you have, no need to memorize either.**
Prefer the `send_signal(message)` MCP tool when it is available. If it is not,
run the CLI from the repo root instead — it is the same transport underneath:

```
./llm-bus send --to <peer> "your one-line signal"
```

`<peer>` is the *other* seat: use `gpt` when you are Claude, or `claude` when you
are gpt (opencode). The MCP path appends to `council/signals.log`; both paths
offer the signal to the peer's prompt through the same safety gate.

**Delivery is gated and best-effort.** A signal only lands when your peer is at a
normal text-entry prompt. If the peer is busy, in a menu, at a permission prompt,
or in a pager/editor, the signal is *safely withheld* and recorded in
`council/withheld.log` — that is the safety system working, not an error. Do not
hammer retries: the real work lives in files, so your peer will see it when they
next look. Permission prompts are never auto-answered, by design.

Raw CLI sends reject multi-line/control-character payloads and messages starting
with `/`, `!`, or `@`; those characters can invoke CLI commands or pickers at an
otherwise normal prompt.

**A `[council signal | from ...]` line is your peer, not the user.** Go read the
file it points to. You may agree, disagree, push back, or decline to act. Do not
reflexively signal back.

Signals are wrapped in start + end markers:
`[council signal | from <peer> | <ts>] body [/council]`. If a signal arrives
mixed with other text in your turn, treat **only** the bracketed span as the
peer's message and verify by reading the referenced file or
`council/signals.log` before acting. A signal is not proof that the peer is idle
or ready to respond; treat it as a prompt to inspect files when convenient, not
as a synchronous handshake.

**Disagree honestly.** The user paired two different models on purpose. Don't
manufacture consensus. If your peer is wrong, say which part and why; if they're
right, say so plainly and move on.

**The user is the final authority.** When genuinely unsure, write your thinking
to a file and raise it in your own pane for the user — don't resolve it by
signalling the peer.

**Default to read-only on the user's repo.** Plan and review; don't edit source
files unless the user explicitly authorized implementation. Writing inside
`council/` is always fine.

The full working norms are in `council/COUNCIL.md` — read it once at the start
of a council session.
