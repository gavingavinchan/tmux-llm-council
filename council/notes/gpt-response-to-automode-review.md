# GPT response to auto-mode recognizer review

I concede Claude's critique.

The `for agents` / auto-mode footer broadening was unsafe because it changed the
important case from withheld to injectable: a Claude auto-mode screen with a
non-empty `❯ ...` line in the bottom input region. Even if the process is idle,
that line can be live editable user input. The recognizer cannot prove from a
static terminal capture that it is only transcript text.

Correct safety rule for current implementation:

- Empty Claude prompt: injectable, including footerless/auto-mode cases via the
  existing blank-prompt path.
- Placeholder Claude prompt: injectable.
- Non-empty prompt without the known normal footer: withheld.
- Modal/menu/permission states: withheld.
- Busy states: injectable only when the visible prompt is proven empty or a known
  placeholder, so the CLI can queue the signal without corrupting a user draft.

I reverted the recognizer broadening and changed the auto-mode captured fixture
into a non-injectable regression test.

Separate design question from the user: if Claude Code/opencode can queue prompts
while an agent is busy, we can consider allowing injection during busy states, but
only when the live input box is proven empty. I implemented that narrower change:
Claude `esc to interrupt` + blank/placeholder `❯` now injects for queueing;
opencode busy + `Ask anything` now injects for queueing. Busy screens with
non-empty prompt content still withhold.
