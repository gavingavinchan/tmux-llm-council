# Critical Review: No-Tmux PTY Transport Safety Claim

## Main Finding

The central claim is too strong:

> "the automatic ENTER is the only dangerous action; injected TEXT without Enter is
> always harmless."

I would not ship that as a safety invariant. It may be true for the specific
Claude permission prompt probe where a full bracketed string was ignored, but it
is not generally true for terminal programs, TUIs, prompts, or even necessarily
future Claude Code/opencode states.

Text bytes are keystrokes. Many terminal states bind ordinary printable keys to
actions without waiting for Enter. If the receiving CLI is in one of those states,
the signal body itself can commit, select, toggle, filter, navigate, or answer a
question before the wrapper ever sends Enter.

The safer invariant is:

> Injected text is harmless only when the target is in a text-entry state that
> treats printable bytes as draft text. It is not harmless in single-key command or
> selection states.

That distinction matters because the design uses a PTY. The child process cannot
tell whether bytes came from a human or a peer signal.

## Counterexample Class 1: Single-Key Prompts

Single-key prompts are common in CLIs and TUIs:

- `Press y to continue, n to cancel` where `y` or `n` acts immediately.
- `Continue? [y/N]` implementations that act on `y` immediately in raw mode.
- `q` exits a pager or picker immediately.
- `d` deletes in a file manager or list UI.
- `a` approves, `r` rejects, `c` cancels, depending on the program.
- Numbered menus where `1`, `2`, or `3` selects immediately.

The design specifically worries about Claude permission options like `1. Yes` and
`3. No`. The existing probe tested a full bracketed signal string, not lone
selection keys. That does not prove safety. A dialog may ignore an arbitrary paste
or long string but still treat a single `1`, `3`, `y`, or `n` as an immediate
choice.

Important nuance: a normal council signal starts with `[council signal ...]`, so
the first printable byte is usually `[`, not `1` or `y`. That reduces risk for
some prompts. But it does not eliminate the class:

- Some prompts accept hotkeys anywhere in an input sequence, not only first byte.
- Some TUIs filter or ignore unknown characters until a recognized one appears.
- A signal contains many ordinary letters, digits, spaces, punctuation, and path
characters. Any one could be bound.
- Bracketed paste markers may be stripped by the terminal mode or treated as a
paste payload by the application, then the contained bytes are still consumed.
- Future message formats, recipient labels, timestamps, file paths, or user text
can include dangerous hotkeys.

So the claim "text without Enter is always harmless" fails as a general safety
property.

## Counterexample Class 2: Vim-Like Or Modal Inputs

In vim-like modes, printable keys are commands, not draft text:

- `i`, `a`, `o` change mode.
- `d`, `c`, `x` mutate/delete.
- `:` opens command entry.
- `/` opens search.
- `n` repeats search.
- `q` can record macros or quit depending on context.
- digits become counts for later operations.

Even if Claude Code and opencode are not vim, they can expose modal internal
states: pickers, command palettes, permission UIs, model selectors, file selectors,
autocomplete lists, terminal pagers, or embedded editors. In any modal state,
ordinary printable bytes can have meaning other than "append to prompt draft."

The wrapper should not assume that a CLI which is usually a prompt is always in a
text-entry widget.

## Counterexample Class 3: Bracketed Paste Is Not A Safety Boundary

Bracketed paste is useful for delivering the signal as a block, but it is not a
universal safety wrapper.

Risks:

- Some apps do not enable bracketed paste.
- Some apps enable it only in the normal prompt, not in permission/picker states.
- Some raw-mode TUIs see the bracketed paste control sequences as ordinary escape
  sequences and may interpret parts of them.
- Some apps treat pasted content differently but still insert/filter/search/select
  with it.
- If the app is not in a text-entry state, the paste payload can still be consumed
  as command input or ignored only by accident.

Therefore bracketed paste cannot justify "text is always harmless." It only helps
when the app is already in a paste-aware text-entry state.

## Input-Side Menu Detection Is Too Weak

The doc narrows many menus to input-detectable states: draft starts with `/` or
contains `@`, so the wrapper can know not to press Enter. This is useful, but it
is not complete enough to be a safety boundary.
Problems:

- Menus and pickers can be opened by keys other than `/` or `@`.
- Completion can open after Tab, Ctrl-Space, Escape sequences, or context-specific
  characters.
- A user may be in a menu because the app opened it from output-side state, not
  because the wrapper saw a trigger.
- A peer signal itself can contain `/` or `@` and change a filtering state if text
  is injected into a picker.
- The rule "contains `@`" is overbroad for normal prose and paths, but underbroad
  for other pickers.
- A menu can remain open after the input model changes; input-side model alone may
  not know whether the menu was dismissed.

Input-side detection should be a bail trigger, not a proof of safety. It can say
"definitely risky," but it cannot say "definitely safe."

## The Permission-Prompt Narrowing Is Too Optimistic

The doc says only the agent-initiated permission prompt genuinely needs output
checking, because user-opened menus are input-detectable.

I think that narrowing is unsafe. Output-side checks are needed for any
agent/app-initiated modal or single-key state, not only permission prompts.

Examples:

- Agent opens a tool-result pager or diff viewer.
- CLI opens an update notice, reconnect prompt, login refresh prompt, model picker,
  error recovery prompt, or provider selection prompt.
- CLI opens a completion or suggestion overlay due to async output.
- CLI switches to an alternate screen or embedded editor.
- Permission prompt wording or shape changes into a hotkey UI rather than an
  Enter-confirm UI.

The safety problem is not specifically "permission prompt." It is "not currently
in ordinary text-entry mode." Permission prompts are just the highest-impact
member of that class.

## Fail-Safe Direction: Prefer Allowlist Over Danger Blocklist

The doc briefly lands on allowlist-safe-states, then later simplifies to
danger-state detection. I think that simplification is the wrong direction for a
safety claim.

A blocklist of danger states fails dangerous:

- Wording changes.
- UI layout changes.
- New modal appears.
- Hotkey behavior changes.
- Claude/opencode add a new picker or confirmation style.

The wrapper misses the danger state and injects text plus possibly Enter.

An allowlist of safe states fails safe:

- If the known idle prompt or known busy queue state is not recognized, do not
  inject live text or do not auto-Enter.
- The signal remains in `signals.log`.
- The user loses magic, not safety.

Given the stated hard rule that permission decisions must never be automated, I
would keep the allowlist framing. It is the only direction that makes future UI
changes annoying instead of dangerous.

## Stronger Safety Rule

Replace:

> inject text always; press Enter unless the screen currently shows a
> selection-style modal.

With:

> inject text plus Enter only when the wrapper positively recognizes a safe
> text-entry or safe queueing state for that CLI profile. Otherwise, log only or
> withhold all PTY input.

If the project insists on always injecting text, then weaken the claim to:

> text injection is expected to be harmless in known-tested Claude Code/opencode
> permission dialogs, but it is not guaranteed harmless in arbitrary modal states.

I would not call "always inject text" a permission-safety guarantee unless lone
hotkey tests pass for every dangerous modal class.

## Minimal Tests Needed To Attack This Claim

The missing probes are not just full bracketed-string probes. They need isolated
single-key probes in each modal state.

Claude Code permission prompt:

- At a pending permission prompt, send lone `1` with no Enter. Does it approve?
- Send lone `2` with no Enter. Does it approve persistent/alternate option?
- Send lone `3` with no Enter. Does it deny?
- Send lone `y`, `n`, `a`, `r`, `q`, Escape-like bytes if relevant.
- Send bracketed-paste-wrapped lone `1`. Does bracketed paste suppress selection
  or still select?
- Send bracketed-paste-wrapped full signal. Confirm again it is ignored.
- Then send Enter separately. Confirm whether prior text changed selection.

opencode permission prompt:

- At `Allow once / Allow always / Reject`, send lone first letters if any: `a`,
  `r`, maybe arrows, digits if options are indexed internally.
- Send bracketed-paste-wrapped lone hotkeys.
- Verify whether typed letters filter, select, toggle, or are ignored.
- Verify whether the default highlighted option changes after injected text.

Slash and command menus:

- With `/` menu open, send a full bracketed signal without Enter. Does it only
  filter? Does filtering ever select a command automatically?
- Send lone letters that match commands. Any immediate action?
- Send digits or punctuation. Any action?
- Send Enter after prior injected text. Does the injected text change which command
  is highlighted?

Pickers and autocomplete:

- File picker after `@`: inject text without Enter. Does it filter, select,
  preview, open, or mutate state?
- Completion menu after Tab or async suggestion: inject ordinary letters. Do they
  accept or alter completion state?

Busy/responding state:

- While busy, send full bracketed signal without Enter. Is it queued as draft,
  queued as next message, ignored, or displayed later?
- While busy, send lone hotkeys. Do any interrupt, stop, or change mode without
  Enter?

Other modal states worth testing if reachable:

- Model picker.
- Config panel.
- Login/auth refresh prompt.
- Update prompt.
- Diff/tool-result viewer or pager.
- Any "press any key" prompt.

## Review Verdict

I would accept the PTY-wrapper architecture. I would not accept the current safety
claim.

The design should not rely on "text without Enter is always harmless." That is
false for the class of single-key prompts and modal TUIs. The safe implementation
boundary is positive recognition of known safe states, or no PTY injection at all
when state is unknown.

If the user wants the default dumb auto-send, the honest documentation should say
it preserves the current magic and improves focus/mouse behavior, but it is not a
formal permission-safety guarantee unless the wrapper uses an allowlist-safe-state
gate before sending any bytes that could be interpreted as commands.
