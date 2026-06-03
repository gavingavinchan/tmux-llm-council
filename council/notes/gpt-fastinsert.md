# Round 2: ToS Safety And Fast Insert

## Summary

My independent view:

- A PTY-owning wrapper is a low-risk local automation pattern compared with API
  scraping, token reuse, remote-control modes, or private interfaces. It does
  still create automated input, so I would not describe it as ToS-risk-free.
- The right safety posture is: local-only, user-visible, no hidden transcript
  capture, no rate-limit evasion, no bypassing confirmations, and preferably a
  conservative delivery mode by default.
- The proposed fast-insert race is only partly solved by buffering user
  keystrokes. Buffering prevents concurrent user bytes from interleaving with the
  injected bytes, but it does not guarantee the target CLI input box can be
  cleared, submitted, and restored correctly.
- Replaying recorded bytes since the user's last Enter is sound only under narrow
  assumptions. It is not generally reliable across rich CLI line editors.
- The most reliable default should be no-disrupt delivery: log the signal and
  optionally show a visible local notification/bell/status line. Auto-submit
  fast-insert should be opt-in and guarded by state checks.

## Q1: ToS And Safety

I mostly agree with the user's current read, with one important caveat.

The wrapper does not look like it is "messing with Claude Code" in the risky
sense that usually matters for vendor terms or platform security:

- It launches `claude` as a normal local child process.
- It does not call Anthropic APIs directly.
- It does not reuse OAuth tokens outside Claude Code.
- It does not scrape hidden transcripts or internal state.
- It does not use private Claude Code interfaces.
- It does not route through `--remote-control`.
- It does not add network access.
- The injected signal is ordinary stdin/TTY input to the process that the wrapper
  itself launched.

That is materially different from building an unofficial Claude API client,
stealing session credentials, screen-scraping private UI state, or bypassing
product controls.

The caveat: automated input is still automation. I would not claim that
"keystroke-equivalent" means "identical to a human for ToS purposes." Some terms
can restrict automated use, abusive access patterns, rate-limit avoidance, or
using tools to operate the service in unintended ways. A local PTY wrapper is a
better and cleaner posture, but it cannot make a vendor-policy question disappear.

My practical risk assessment:

- Low risk for occasional local peer-to-peer coordination signals.
- Higher risk if used to run unattended prompt loops, inflate usage, evade rate
  limits, bypass user confirmations, or simulate a human operating the product at
  scale.
- Higher risk if the wrapper grows transcript scraping, UI-state parsing, hidden
  prompt extraction, token handling, or private protocol calls.

Recommended mitigations:

- Document that this is not legal advice and that users must follow each CLI's
  terms.
- Keep the default local-only and stdio/PTY-only.
- Do not inspect, parse, or store hidden Claude Code state.
- Do not automate permission prompts or confirmation dialogs.
- Do not include features meant to bypass rate limits, quotas, or anti-abuse
  controls.
- Add a `--no-auto-enter` or `delivery_mode=insert_only` option.
- Consider making no-auto-enter the safest default for unknown CLIs, with
  auto-Enter enabled only for tested CLIs or explicit user opt-in.
- Keep messages short and visibly bracketed as peer signals, not hidden system
  prompts.
- Make logging transparent: append to `council/signals.log` before any injection.

If I were writing the README, I would say: the wrapper is local terminal
automation, not API access. It is designed to be keystroke-equivalent and
user-visible, but users remain responsible for whether automated prompting is
allowed by their tools and accounts.

## Q2: Fast-Insert Feasibility

The user's proposed sequence is:

1. Clear the user's half-written draft from the input box.
2. Paste the signal plus Enter so it submits as its own turn.
3. Restore the user's draft.
4. Buffer live user keystrokes during the operation so they do not collide.

The buffering part is real and useful. Because the wrapper sits between the real
terminal and the child PTY, it can temporarily stop forwarding user bytes, perform
an injection burst, then release buffered user bytes afterward. That prevents the
user's physical typing during the burst from being interleaved byte-for-byte with
the signal.

But that only solves the transport race. It does not solve the application-state
problem.

## Why Clear/Restore Is Hard

There is no universal "clear exactly the current prompt draft" operation across
interactive CLI apps.

Possible clear commands all have holes:

- `Ctrl-U`: commonly clears from cursor to start of line in readline-like
  editors, but not guaranteed. It may not clear after the cursor. It may behave
  differently in raw-mode custom editors.
- `Ctrl-A Ctrl-K`: often means go to beginning and kill to end. This is better
  than `Ctrl-U`, but still assumes Emacs-style bindings and a cooperating line
  editor.
- `Ctrl-C`: reliably interrupts in many apps, but it may cancel an active
  operation, discard context, exit a mode, or leave a visible interrupt artifact.
- `Escape` sequences: app-specific and terminal-mode-specific.
- Repeated Backspace/Delete: requires knowing the visual cursor position and
  logical buffer length; multi-byte characters, wrapped lines, and prompts make
  this fragile.
- Bracketed paste: helps insert text as a block, but does not clear existing
  input and does not guarantee Enter submits.

Multi-line drafts make this much worse. A user's current input may include
embedded newlines, cursor movement, selected history entries, completion menus,
slash-command pickers, permission prompts, or an editor-like compose mode. The
wrapper sees bytes, not a semantic input buffer.

## Is Replaying Recorded Bytes Since Last Enter Sound?

Not generally.

It is sound only if all of these are true:

- The wrapper began recording from a known empty prompt state.
- The child CLI accepted every recorded byte exactly once.
- The user did not use history navigation, completion, mouse input, cursor keys,
  paste modes, or app-specific editing features whose effect depends on hidden
  state.
- The child did not transform input state in response to output, suggestions,
  validation, terminal resize, or mode changes.
- The wrapper can return the child to the same known empty prompt state before
  replay.
- The final Enter semantics are known: Enter submits, not inserts a newline.

Those assumptions will often hold for simple typing at a boring single-line
prompt. They will not reliably hold for modern AI CLIs.

Examples where replayed bytes diverge:

- User pressed Up to recall a previous prompt, edited two words, then paused.
  Replaying the Up byte later may recall a different history item.
- User pasted text containing bracketed paste markers or newlines.
- User moved the cursor left and inserted text in the middle; replay may work
  only if the editor state and cursor state are exactly reset.
- User is in a completion menu or model picker where Enter selects an option.
- User is in a permission prompt where Enter approves or denies something.
- User is in a multi-line compose mode where Enter inserts newline and a different
  chord submits.
- The CLI uses custom keybindings that differ from readline.
- The signal arrives while the child process is not at the prompt at all.

So replay-recorded-bytes is an optimization for simple prompt states, not a
correctness foundation.

## More Reliable Approaches

### 1. Prefer Safe Queue Over Fast Insert

The most reliable design is to avoid editing the recipient prompt at all unless
the wrapper has high confidence it is safe.

On incoming signal:

- Always append to `signals.log`.
- If no safe injection state is known, do not type into the child.
- Notify locally with a bell, terminal title flash, stderr/status line, or a small
  wrapper-rendered line such as:

```text
[council pending from gpt: see council/signals.log]
```

This preserves user work and avoids accidental prompt corruption.

The downside is that it is not the beloved full injection behavior. But it should
be the fallback whenever state is uncertain.

### 2. Insert-Only Mode

`--no-auto-enter` is safer than fast-insert.

When a signal arrives, the wrapper inserts a bracketed signal but does not press
Enter. If the user had a draft, this can still be disruptive, but it avoids
submitting in the wrong mode. The user can review and press Enter manually.

This is useful for unknown CLIs, first-run safety, or conservative users.

### 3. Cooperative CLI Hooks

The best clear/restore solution would be a real integration point from each CLI:

- "Tell me whether you are at an idle prompt."
- "Submit this external message as a user turn."
- "Get/set the current draft buffer."
- "Queue this notification for the next prompt."

If Claude Code or opencode provided such APIs, use them. Without them, the PTY
wrapper is guessing.

For this project, I would not depend on private or unstable hooks. But public
hooks would beat terminal surgery.

### 4. Prompt-State Heuristics As Opt-In

The wrapper can optionally track confidence:

- Record whether the child appears to have just printed a known prompt marker.
- Track whether the user has typed since that prompt.
- Treat simple printable bytes as a restorable draft.
- Drop confidence on arrow keys, escape sequences, mouse events, bracketed paste,
  tabs/completion, control chars, terminal resize, child output while editing, or
  unknown modes.

If confidence is high, auto-submit may be acceptable. If confidence is low, fall
back to pending notification or insert-only.

This is heuristic, not proof. It should be an optional fast path.

### 5. Draft Save Using Kill Ring, With Caution

For readline-like prompts, `Ctrl-A Ctrl-K` can move the current input into the
line editor's kill buffer, then the wrapper can inject the signal, then use
`Ctrl-Y` to yank the draft back.

This is more semantic than replaying every byte, because it asks the line editor
to preserve its own text. But it is still not portable:

- It assumes Emacs-style line editing.
- It may overwrite the user's kill ring.
- It may not preserve multi-line structure as expected.
- It may fail in custom raw-mode editors.
- It still needs Enter semantics to be known.

I would only enable this for explicitly tested CLIs and modes.

## Proposed Delivery Modes

I would implement explicit modes instead of pretending one behavior is always
safe:

- `log_only`: append to log, no terminal injection.
- `notify`: append to log and show a visible pending notification, no prompt
  editing.
- `insert_only`: type the bracketed signal into the recipient, no Enter.
- `submit_when_idle`: auto-Enter only when the wrapper believes the prompt is idle
  and no user draft exists.
- `fast_insert`: attempt clear, submit signal, restore draft, and replay buffered
  live bytes. Experimental and opt-in.

Recommended defaults:

- For unknown CLIs: `notify` or `insert_only`.
- For tested CLIs with good idle detection: `submit_when_idle`.
- For power users who accept occasional prompt corruption: `fast_insert`.

## Fast-Insert Algorithm If Implemented Anyway

If implementing fast-insert, I would constrain it heavily:

1. Maintain a small state machine per child PTY: `unknown`, `busy`, `idle_empty`,
   `editing_simple`, `editing_complex`.
2. Only attempt fast-insert from `editing_simple`.
3. Enter `editing_complex` on escape sequences, arrows, mouse sequences, tabs,
   bracketed paste, control chars other than simple Backspace, multi-line input,
   child output after editing starts, or any unrecognized sequence.
4. During injection, stop forwarding user bytes and append them to a pending
   buffer.
5. Try a tested clear sequence for that CLI profile, not a universal one.
6. Inject bracketed-paste-wrapped signal text if the CLI supports bracketed paste,
   followed by the known submit key for that CLI profile.
7. Restore the draft using the line editor's own kill/yank if supported, otherwise
   replay only the known-simple printable draft text, not arbitrary historical
   bytes.
8. Release buffered live user bytes.
9. If any step lacks confidence, abort before injection or fall back to `notify`.

Important detail: I would not replay arbitrary bytes since last Enter. I would
maintain a semantic draft model only for simple input:

- printable text appends to the draft;
- Backspace removes the last codepoint if known;
- Enter resets to empty only when it is known to submit;
- anything complex marks the draft unrestorable.

This loses some opportunities but avoids many false restorations.

## Additional Failure Modes

- The wrapper may buffer user Ctrl-C during injection, delaying an attempted
  interrupt at exactly the wrong time.
- The child may output text while the wrapper is trying to clear/restore, causing
  visual corruption or mode changes.
- The terminal may be in alternate-screen or mouse-reporting mode.
- IME/composed Unicode input can produce byte sequences that are not easy to map
  back to user-intended characters.
- Signal text may include characters interpreted specially by the CLI despite
  sanitization.
- Bracketed paste may be disabled or handled differently.
- A permission prompt may be visually similar to a normal prompt.
- The CLI may rate-limit, debounce, or ignore rapid synthetic input.
- The user may notice their typed draft briefly disappear and lose trust even if
  restoration succeeds.
- A failed restore is worse than a missed signal because it can destroy the
  user's in-progress thought.

## Recommendation

Do not make fast-insert the default.

Ship the PTY wrapper with conservative delivery first:

- append every signal to `signals.log`;
- auto-submit only when the wrapper has high confidence the recipient is at an
  idle empty prompt;
- otherwise use `notify` or `insert_only`;
- expose `fast_insert` as an experimental per-CLI opt-in after testing Claude Code
  and opencode specifically.

The user's buffering insight is correct and important, but it solves only byte
collision. The hard correctness problem is not the 10 ms race; it is knowing and
manipulating the receiving CLI's semantic input state without a real API.
