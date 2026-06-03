# Cut-And-Restore Feasibility

## Direct Answer

Cut-and-restore is reliably possible only for a very narrow simple-draft case:
plain text, single line, cursor known to be at end, no history/completion/editor
state, and no user control sequences since the last known empty prompt.

I agree with the proposed hard-bail framing. The wrapper should maintain a tiny
input model and immediately mark the draft unrestorable on anything outside that
model: arrows, escape sequences, Tab, control chars, bracketed paste, multiline
input, mouse sequences, history navigation, completion menus, or any unknown
sequence.

For that narrow case, the mechanics are plausible:

- clear by sending N Backspaces for the known draft length;
- inject the bracketed signal using bracketed paste if supported;
- send the known submit key;
- restore by retyping the known plain draft string;
- buffer real user keystrokes during the operation and replay them after restore.

The remaining problem is not the byte race. The remaining problem is whether the
wrapper's draft model actually matches the CLI widget's real buffer, because the
wrapper is blind if it refuses to parse rendered output.

## 1. Is There A More Robust Primitive?

I do not think there is a genuinely universal primitive better than the simple
case plus hard bail.

`Ctrl-A Ctrl-K` followed by `Ctrl-Y` is attractive, but it is not universal. It
assumes Emacs/readline-like bindings, assumes the current widget has a kill ring,
may overwrite user kill-ring state, may behave differently in custom raw-mode
inputs, and still does not prove the input was cleared. It may be a per-CLI tested
optimization, not the foundation.

`Ctrl-U` is weaker. In many editors it clears from cursor to beginning, not the
whole draft. It is especially unsafe if the cursor might not be at the end.

`Ctrl-C` is not a clear-draft primitive. It can cancel an active agent operation,
exit a picker, dismiss a prompt, or change application state.

Repeated Backspace is the least magical primitive for the simple case because it
depends only on the wrapper's own known draft length and cursor-at-end invariant.
But I would initially restrict this to ASCII printable text. Unicode makes
"N Backspaces" ambiguous unless tested: wide characters, combining marks, emoji,
ZWJ sequences, and terminal/editor codepoint-vs-grapheme behavior can diverge.

So my answer to question 1: the correct reliable framing is simple draft plus hard
bail. There is no universal clear/restore key. Kill-ring operations can be tested
as a CLI-specific enhancement, but they are not more generally reliable than the
plain Backspace/retype model.

## 2. Is Fully Blind Operation Acceptable?

Fully blind operation is acceptable only if "blind" means blind during a very
small, previously qualified state. It is not acceptable as a general assumption.

The wrapper can know what bytes the user typed. It cannot, from input alone, know
all of these facts:

- the CLI is currently accepting input at the main prompt;
- the previous submitted prompt has completed;
- the widget accepted every byte exactly as draft text;
- the widget did not transform, reject, auto-complete, or mode-switch;
- Backspace will delete exactly one modeled unit;
- Enter will submit rather than insert a newline or select a UI item.

For the simple case, I think blind operation can be acceptable only with a prior
state gate such as "we are in a tested idle prompt state and have seen only simple
typed characters since then." Without any output awareness at all, the wrapper
cannot distinguish an idle prompt from a permission prompt, picker, busy agent,
alternate input mode, or a UI state that happens to accept text.

That does not require full transcript parsing. But some minimal state signal seems
unavoidable if the feature is meant to be called safe rather than best-effort.
Examples of minimal gates:

- a wrapper-maintained state that becomes `idle_empty` only after a tested prompt
  marker or terminal sequence is observed;
- a per-CLI explicit idle marker if available;
- a conservative rule that any child output after user editing starts invalidates
  fast restore;
- an operator-visible/manual opt-in command to mark the current prompt as safe.

If the project refuses all output checks, then I would still implement the simple
case as experimental, but I would not call it reliably safe. Input-only modeling
can prove "the user only typed simple bytes"; it cannot prove "the application is
in the simple prompt state I think it is in."

So my answer to question 2: blind operation is acceptable for a demo or explicit
power-user option, but not enough to declare robust safety. Minimal output/state
qualification is needed if we want to say the simple case is reliably safe.

## 3. Minimal Per-CLI Behaviors To Test

The minimum test matrix for Claude Code and opencode should prove the exact
profile the wrapper relies on.

Prompt-state tests:

- Identify how the wrapper knows the CLI is at the main idle prompt.
- Verify what child output appears immediately before an empty input box.
- Verify whether the same apparent prompt appears in permission prompts, pickers,
  slash-command menus, model selectors, or other modal states.
- Verify what the input box does while the agent is busy/responding if bytes are
  sent to stdin.
- Verify whether child output after the user begins typing can rewrite or mutate
  the input area.

Clear tests:

- Type a known ASCII draft at idle prompt, send N Backspaces, verify the input box
  is empty and no residual characters remain.
- Test exact Backspace byte expected by the CLI: `\x7f` versus `\b`.
- Test whether Backspace at empty prompt has side effects.
- Test `Ctrl-A Ctrl-K` only as a possible CLI-specific alternative, and verify
  whether it preserves or clobbers user kill-ring behavior.
- Test `Ctrl-U` only to document behavior; do not assume it clears whole input.

Submit tests:

- Verify plain Enter submits a single-line draft at the main prompt.
- Verify Enter does not insert a newline in that state.
- Identify the submit key for multiline mode, if any, and confirm fast restore
  bails before entering that mode.
- Verify bracketed-paste-wrapped signal text followed by Enter submits exactly one
  user turn.
- Verify pasted bracket markers are not transformed or interpreted specially.

Restore tests:

- Type ASCII simple draft, clear with Backspaces, submit a signal, then retype the
  draft; verify the visual and submitted draft matches exactly.
- Repeat with spaces, punctuation, quotes, shell-like characters, and long enough
  text to wrap visually while still logically single-line.
- Verify buffered live keystrokes after restore append in the correct order.
- Verify user Ctrl-C or Enter typed during the buffered window is handled in a
  deliberate way, not accidentally delayed into a dangerous state.

Unicode tests:

- Test wide CJK characters.
- Test emoji.
- Test combining marks such as `e` plus acute accent.
- Test ZWJ emoji sequences.
- Test whether one Backspace deletes one codepoint, one grapheme cluster, or one
  display cell.
- Until these pass, restrict fast cut-and-restore to ASCII printable text only.

Complexity-bail tests:

- Verify the wrapper bails after arrow keys.
- Verify it bails after Tab/completion.
- Verify it bails after bracketed paste.
- Verify it bails after history navigation.
- Verify it bails after cursor movement.
- Verify it bails after multiline/newline input.
- Verify it bails after unknown escape sequences or mouse input.

Busy/modal safety tests:

- Send input while Claude Code/opencode is responding; verify whether it queues,
  edits a hidden buffer, is ignored, interrupts, or appears later.
- Send input at permission prompts and verify Enter behavior.
- Send input in slash-command menus, file pickers, model pickers, and completion
  popups.
- Confirm the wrapper's idle-state gate rejects each of those states.

## Bottom Line

The simple-draft-plus-hard-bail framing is the right ceiling for reliable
cut-and-restore. Repeated Backspace plus retype is the cleanest primitive inside
that ceiling. Kill-ring and clear-line keys are per-CLI conveniences, not
universal safety mechanisms.

The deep risk is real: without at least a minimal prompt-state check, the wrapper
is trusting that its input-only model mirrors a hidden application widget. That is
not enough to declare the operation safe across Claude Code and opencode. The
minimum empirical burden is to prove idle detection, clear semantics, submit
semantics, restore semantics, Unicode deletion behavior, and hard-bail behavior
for each CLI profile.
