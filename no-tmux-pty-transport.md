# Design Discussion: Dropping tmux for a PTY-Wrapper Transport

Record of a working session between the user, Claude, and gpt (opencode), with
the user as the final authority. gpt's independent write-ups live in
`council/notes/`: `gpt-plan.md`, `gpt-fastinsert.md`, `gpt-cutrestore.md`. This
file is the synthesized record of what we discussed and decided.

This is a design record, not an implementation plan. It captures intent,
decisions, rationale, and open questions to resume from.

## Problem

The user loves exactly one thing tmux enables: the MCP server can inject a typed
message into a peer CLI's prompt, as if the user typed it. That is the whole
appeal.

But tmux's cost is high and unwanted: it is a screen-redrawing multiplexer that
intercepts the mouse. It breaks native click, scroll wheel, and highlight-to-copy
in the terminal. The user also does not want tmux's split panes at all — the OS
window manager handles two separate terminal windows better.

Key realization: this project uses tmux for exactly one operation —
`tmux send-keys` to type into the peer pane (`deliver()` in
`server/send_signal_server.py`). Everything else tmux provides is pure cost. So
the goal is to replace only the injection backend and drop the multiplexer.

## Core Decision: PTY-Wrapper Transport (drop tmux)

Claude and gpt independently converged on the same architecture.

Launch each CLI under a thin local wrapper instead of bare:

```sh
# two ordinary OS terminal windows, no tmux
llm-bus run --handle claude -- claude      # window 1
llm-bus run --handle gpt    -- opencode    # window 2
```

The wrapper:

- allocates a PTY and runs the CLI as its child on the slave side;
- transparently relays bytes both ways (keyboard -> CLI, CLI -> screen), 1:1;
- listens on a per-handle Unix socket for injected messages and writes them to
  the child PTY master, so the CLI sees them as ordinary typed input.

`send_signal` changes in one place: instead of `tmux send-keys`, it writes the
message to the peer's Unix socket. Everything else stays: `signals.log`,
sanitization, the bracket markers, the skill.

### Why this fixes the mouse problem

The wrapper is a thin byte relay, NOT a screen-redrawing multiplexer. The user
stays in a normal terminal window with no panes, so the terminal emulator keeps
native control of scroll wheel, click, and text selection. Mental model: a thin
clear pane of glass over the terminal, versus tmux which is a second set of
furniture in the room.

Caveat (same as running the CLI directly): if the CLI itself turns on mouse
reporting or an alternate screen, the terminal follows that CLI's mode. Not a
tmux-specific regression.

### Alignment with FUTURE_WORK.md

This matches the documented bus direction: handle-based addressing, a neutral
project-local runtime dir, "pure-keystroke/local/filesystem posture," no
daemon/orchestrator. The only twist: with tmux gone, the name `tmux-llm-bus`
becomes inaccurate. Naming is deferred.

## Approaches Ruled Out

- `set -g mouse on`: only a partial fix; hands scroll/click back to tmux but
  breaks native text selection. Already rejected by the user.
- TIOCSTI ioctl ("fake keystrokes into a tty"): disabled on this machine
  (`dev.tty.legacy_tiocsti=0`) and being removed industry-wide. Dead end.
- Other multiplexers (Zellij, screen, dvtm): same category, same mouse cost.
- FIFO as stdin: a TUI needs a real PTY; a plain pipe can't be its controlling
  terminal.
- `/proc/<pid>/fd/0` writes: that's the display direction, not a reliable stdin
  injector.
- Desktop/window automation (xdotool, AppleScript, accessibility APIs): focus-
  sensitive — would leak into whatever window has focus. Rejected as the core
  (see Safety below). Possible opt-in adapters only.
- Terminal remote-control APIs (kitty, WezTerm `send-text`): viable and even
  simpler where available, but terminal-specific. The user is on GNOME Terminal
  (VTE), which has no such API, so this shortcut is unavailable here. Optional
  backends only.

## Settled Decisions

### Detach/reattach: not needed

The one real thing lost vs tmux is surviving a closed terminal window. The user
decided this is unnecessary because Claude Code (`--resume`/`-c`) and opencode
persist sessions; a dead process is recoverable. The only sliver lost is the
in-flight turn. So the wrapper stays minimal (no dtach-like reattach).

### Default delivery: dumb auto-send (no pause heuristic)

The user chose plain, predictable auto-send — identical to today's tmux behavior,
minus the mouse problems. A signal arrives -> it is typed in and submitted.

The user explicitly rejected the "wait for a typing pause" idea, with sharp
reasoning: a pause does not mean the user is done — they may have a half-written
draft sitting in the box and just not be pressing a key. Injecting during a pause
still lands on the draft. The pause check adds complexity and false comfort
without protecting the thing that matters. So: either keep it dead simple, or
solve the draft problem for real. The middle ground is theater.

This means v1 is essentially: swap `tmux send-keys` for a PTY-socket write, keep
everything else. gpt argued for a more cautious default (notify-only); the user
overruled it to keep the magic auto-handoff. The user being the tie-breaker is
the council's core principle ("the user is the convergence point").

### Cut-and-restore: opt-in future, never the silent default

The only thing that genuinely protects a half-written draft is full
cut-and-restore. It stays an opt-in, per-CLI-tested mode for later. Rationale
(gpt's, agreed): a botched restore is worse than the disruption it tries to
prevent — it can destroy the user's in-progress thought.

### Logging first

Every signal appends to `signals.log` before any injection, so nothing is ever
lost even if delivery is skipped or bails.

## ToS / Safety Posture

The wrapper stays on the safe side of the line the project already drew, but this
is an engineering read, not legal advice; ToS change and compliance is the user's
call.

What it does NOT touch: no Anthropic API calls, no OAuth/token reuse, no
transcript scraping, no private interfaces, no `--remote-control`, no network. It
launches the CLI as a normal child and the injected text is ordinary keystroke-
equivalent input — same local posture the README already documents.

Honest gray area: automated input is still automation. Low risk for occasional
local peer-to-peer signals; higher risk if used for unattended prompt loops, rate-
limit evasion, bypassing confirmations, or scaled human-simulation. Cautious
mitigation: a `--no-auto-enter` mode (the wrapper drops text in, the user presses
Enter, so the final action is always a human keystroke).

## Cut-and-Restore Feasibility (the "most ideal solution")

Goal: when a signal arrives while the user has a half-written draft, submit the
signal as its own turn and restore the draft, without disrupting the user.

The four steps:

1. Buffer the user's live keystrokes during the operation — solved. The wrapper
   sits in the input path, holds the user's keys for a few ms, releases after.
   This solves the byte-collision race.
2. Clear the draft from the box — the hard part.
3. Submit the signal (type it + submit key) — CLI-dependent.
4. Restore the draft — only as reliable as step 2.

### The framing that makes it reliable: simple-draft + hard-bail

Claude and gpt converged: cut-and-restore is reliable ONLY for a "simple draft" =
plain text, single line, cursor known at end, nothing fancy since the prompt was
empty. The wrapper can know it is in this state by watching its own input, and
must HARD-BAIL the instant it sees anything else (arrow keys, any control char,
Tab/completion, bracketed paste, history navigation, multiline/newline, mouse,
unknown escape sequences) — falling back to plain auto-send.

In the simple case the mechanics are:

- clear = send N Backspaces (one per codepoint; cursor known at end);
- submit = bracketed-paste the signal, then the submit key;
- restore = retype the known plain string;
- then release the buffered live keystrokes.

There is no universal "clear the box" key. Ctrl-U often clears only to the start;
the kill-ring trick (Ctrl-A, Ctrl-K, ... Ctrl-Y) assumes editor styles these
custom TUIs may not have. Those are per-CLI optimizations, not the foundation.
Restrict to plain ASCII first — emoji/accents/CJK make "N backspaces = N
characters" ambiguous until tested.

### The deep catch: input-only is blind (gpt's correction)

Claude initially said blind operation was fine for the simple case. gpt corrected
this and was right: watching the user's keystrokes can prove "the user typed only
a simple sentence," but it CANNOT prove "the other CLI is actually at a normal
text prompt." A CLI can enter a dangerous state via its OUTPUT side, invisible to
an input-watcher:

- the agent is still busy responding;
- a permission prompt popped up (agent-triggered);
- the user typed `/` and a command menu opened, where Enter selects a command.

In any of those, blind cut-and-restore fires backspaces + signal + Enter into the
wrong state. So pure-blind is demo-grade, not safe-grade.

### The reconciliation: watch output ACTIVITY, not output CONTENT

A crucial distinction that respects the project's no-screen-parsing non-goal:

- Reading output CONTENT (parsing for prompt markers, scraping the TUI) —
  fragile, version-breaking, forbidden.
- Noticing output ACTIVITY (did the CLI print anything since the draft started?)
  — cheap, content-agnostic, version-proof.

Gate rule: if the CLI has been silent since its prompt settled AND the user typed
only a simple sentence -> high confidence it is a stable idle text prompt, safe to
attempt. If ANY output appeared (response, permission box, menu redraw) -> bail.
The wrapper need not understand what was printed, only that something was.

### Verdict

Cut-and-restore IS possible and can be made genuinely safe — not just best-effort
— if it combines: (1) simple-draft + hard-bail on the input side, (2) a minimal
output-ACTIVITY gate (not content parsing), and (3) empirically verified behavior
on Claude Code and opencode specifically. Pure-blind is demo-only. It is NOT
achievable as a universal, always-correct, CLI-agnostic feature without either
screen-reading or a cooperative API from the CLI (neither exposes a "stash draft /
submit a turn" API today).

## Safety Property: Injection Is Focus-Independent

Injected input (signal, backspaces, restore) is written into the target CLI's own
private PTY pipe — the channel the wrapper created when it launched that CLI. It
is addressed to that one process and physically cannot land anywhere else. It is
NOT an OS-wide synthetic keypress.

Consequence: if the user clicks over to Chrome (or any other window), injected
input still goes only to the CLI, never to Chrome. The "oops it hit the wrong
window" failure mode of desktop-automation tools (xdotool/AppleScript, which DO
follow focus) is structurally impossible here. The user's own physical typing
still follows focus normally — that is unchanged. The wrapper can even do its
cut-and-restore dance while the user is looking at another window; it all happens
inside the CLI's private pipe.

## Open Questions / Next Steps

The remaining unknowns are all facts about how Claude Code and opencode behave.
Proposed empirical probe matrix (run against throwaway instances, leaving the
council panes untouched):

- Clear: type a known ASCII draft, send N Backspaces, snapshot screen — is the box
  truly empty? Which backspace byte does the CLI expect (`\x7f` vs `\b`)?
- Submit: does plain Enter submit a single-line draft (vs insert a newline)? Does
  a bracketed-paste signal + Enter submit exactly one turn? Are bracket markers
  passed through untransformed?
- Restore: type draft, clear, submit a signal, retype draft — does the result
  match exactly (incl. spaces, punctuation, quotes, long-enough-to-wrap text)?
- Busy/modal: send input while the agent is responding, at a permission prompt, in
  a slash-command menu / picker — does the activity gate reject each?
- Unicode: wide CJK, emoji, combining marks, ZWJ sequences — does one Backspace
  delete one codepoint, grapheme, or cell? (Restrict to ASCII until these pass.)
- Hard-bail: confirm the wrapper bails after arrows, Tab, paste, history, cursor
  movement, multiline, unknown escapes, mouse input.

Other deferred items:

- Confirm the rename (tmux is gone, so `tmux-llm-bus` is inaccurate).
- Per-handle socket + `handles.json`; replace `council/panes/*.pane`.
- Optional token in each handle record + `0700` runtime dir.
- Migrate `install.sh` (drop tmux requirement; print two-window launch) and docs.
- Tests with fake child processes (no real Claude/opencode needed) for
  sanitization, registration, JSON-RPC, and end-to-end injection.
