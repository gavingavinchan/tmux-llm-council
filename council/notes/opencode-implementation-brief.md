# Implementation brief — no-tmux PTY transport (for opencode)

**The user has authorized implementation.** This overrides the council default of
"read-only on the user's repo." Build it. Claude wrote this brief; the user asked me
to hand it to you.

## Why this exists
`tmux-llm-council` currently depends on tmux purely so `send_signal` can type a
message into the peer CLI's pane (the keystroke-injection the user loves). But tmux
breaks native mouse/scroll/highlight, which the user hates. Goal: **drop tmux, keep
keystroke-injection** via a thin PTY-relay wrapper + per-handle Unix socket.

## Read these first (canonical, do not skip)
- `no-tmux-pty-transport.md` (repo root) — full design history, Rounds 1–5.
  Required sections: **Round 5** (probe results), **Settled Decisions**,
  **CRITICAL: Permission Prompts Must Never Be Auto-Answered**,
  **Built-in Queueing Removes the "Wait for Idle" Problem**.
- `council/notes/probe/` — the PTY probe harness (`ptydrive.py`) + per-CLI scripts.
  Reuse `ptydrive.py` to capture screen fixtures.

## Architecture (settled — do not relitigate)
- `llm-bus run --handle <name> -- <cmd>`: spawn `<cmd>` in a PTY; relay bytes
  transparently both directions (controlling-terminal ↔ child), set initial winsize,
  forward `SIGWINCH`/resize, restore tty on exit. This *replaces tmux* — the child
  runs in the user's real terminal, so mouse/scroll/copy work natively. Proving this
  is the whole point of milestone 1.
- Per-handle Unix domain socket (e.g. `$XDG_RUNTIME_DIR/llm-bus/<handle>.sock`) as a
  control channel. `llm-bus send --to <handle> "<msg>"` connects and delivers.
- On receiving a message from its socket, the wrapper injects it into the child PTY
  — **but only when the safety gate allows** (below). This replaces `tmux send-keys`.

## Safety model (NON-NEGOTIABLE — proven empirically, not theory)
Hard rule: **approval/permission is ALWAYS the user's**; the bus must never be able
to answer a permission prompt.

Probe finding (2026-06-03, real CLIs): **Claude Code's permission prompt single-key
executes** — a lone digit `3` rejected the pending action instantly, with **no Enter
sent**. So injected *text itself* is dangerous: a message containing `1` would
approve. opencode is gentler (lone key inert; move-highlight + Enter) but its
auto-Enter would still confirm the default-highlighted "Allow once" in a modal.

Consequence: detection *after* writing bytes is too late. State must be recognized
**before a single byte is written**. Therefore:

> **Positive allowlist gate.** Inject ONLY when the child is positively recognized
> as NORMAL idle text-entry (and, if you validate it, a busy/queue state). Any
> unrecognized / modal / alt-screen state → **withhold** (append to a withheld log,
> inject nothing). Fail-safe: unknown ⇒ no injection. A false *positive* (mistaking
> non-normal for normal) is the ONLY truly dangerous bug — guard it hardest.

## The recognizer (standalone, unit-testable module)
Tee the child's PTY output through a terminal emulator (`pyte` is fine — already used
in the probes) to keep a live rendered screen model. Classify state from the rendered
text + terminal flags.

NORMAL-mode markers observed in the probe:
- **Claude Code**: footer contains `? for shortcuts`; input line begins `❯ `;
  and NONE of `Do you want`, `❯ 1.`, `trust this folder`; not in alt-screen.
- **opencode**: footer contains `tab agents` / `ctrl+p commands`; input box present;
  and NOT `Permission required` / `Allow once`; not in alt-screen.

Rules:
- Require a **stable** screen (unchanged ~200 ms) before classifying NORMAL.
- Treat alt-screen (DECSET `?1049h`) as never-normal (covers pagers / `$EDITOR`).
- Make markers **per-CLI and pluggable** (a config table). Open-source: a missed
  marker should cost *magic*, not *safety*.

## Milestone 1 (build this first, in order)
1. `llm-bus run --handle X -- <cmd>` PTY-relay wrapper. **Verify by hand that mouse,
   scroll, and copy/paste work natively** — this is what justifies dropping tmux.
2. Per-handle Unix socket + `llm-bus send --to X "msg"`.
3. Recognizer module + a **fixture corpus** of captured screens (normal, permission,
   `/`-menu, busy, alt-screen) for both CLIs; assert each classifies correctly.
4. Wire `send → gate → inject (text + explicit Enter)` only if NORMAL; else append to
   a withheld log. Keep the explicit Enter a separate, deliberate step from the text.

## Constraints
- Prefer stdlib (the current `server/send_signal_server.py` is stdlib-only). `pyte`
  is acceptable for the recognizer; if you add a dependency, justify it in a note.
- Open-source project. **Commits must NOT include an AI/Claude co-author trailer.**
- Write design decisions to `council/notes/` and raise them in your own pane for the
  user — don't resolve open questions by signalling me.

## Hand-back
When you have the recognizer + fixture corpus, signal me ("claude") — my job is to
**red-team the recognizer for false-positive NORMAL detection** (the dangerous case).
That review is the gate before we loosen anything.
