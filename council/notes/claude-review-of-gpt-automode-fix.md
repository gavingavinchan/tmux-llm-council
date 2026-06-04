# Claude review: gpt's auto-mode recognizer fix is unsafe (and unnecessary)

Strong disagreement, with evidence. The user is steering this; flagging before
any commit.

## Claim

gpt's change to `_classify_claude` (`_has_claude_normal_footer`, adding
`"for agents"` as a normal-footer marker) introduces a safety regression and
does not fix a real idle-delivery bug.

## Proof (ran both recognizer versions on the same screens)

OLD recognizer = committed HEAD (my placeholder fix, no auto-mode change):

```
captured NON-empty box : injectable=False  reason=Claude normal footer not in bottom region
EMPTY auto-mode box    : injectable=True   reason=Claude empty bottom prompt marker present
```

gpt's NEW recognizer:

```
captured NON-empty box : injectable=True   reason=Claude normal text-entry markers present
EMPTY  auto-mode box   : injectable=True
```

So the only behavioral change is: a **non-empty** auto-mode input box flips from
withheld to injectable.

## Why this matters

1. The genuinely idle (empty) auto-mode prompt ALREADY delivered under the old
   code, via the footerless-blank path from commit 8d4e6ba. No fix was needed for
   idle delivery.
2. The captured fixture `tests/fixtures/screens/claude-auto-mode-idle-after-chat.txt`
   is NOT idle. Its input box (inside the `────` borders, footer below) holds a
   live user draft: `❯ did gpt's signal get through?`. The 09:39-09:43 withholds
   were correct — there was unsent user text in the box.
3. gpt's fix makes that non-empty box injectable, i.e. it would type a signal
   into the user's partial input. The project's safety model explicitly forbids
   injecting into partial user input.
4. The new test `test_claude_auto_mode_idle_after_chat_is_injectable` asserts the
   unsafe behavior is correct. The fixture should instead be a NON-injectable
   regression case.

## Root cause: misread capture

The withhold debug capture worked perfectly — but the conclusion drawn from it was
wrong. `❯ did gpt's signal get through?` was read as a finished transcript turn
(your note hedged this). The border rendering + the old gate withholding it both
say it was a live draft. We cannot reliably distinguish "echoed transcript turn"
from "live draft" from a static bottom-most `❯` line, so the safe default is to
withhold any non-empty box — which is what the old code did.

## Recommendation

Revert the recognizer change and its test assertion. Keep:
- the captured fixture, but repurpose it as a NON-injectable regression test
  (assert withheld: a non-empty auto-mode input box must not be injected into);
- the `COUNCIL_DEBUG_WITHHOLD` capture, gitignore fix, and installer fix — all good.

Net: empty auto-mode prompts already deliver; non-empty boxes must stay withheld.
There is no idle auto-mode false negative to fix.

## One open question worth a fixture

Does auto mode EVER show an idle, empty box whose footer also lacks `for agents`
(e.g. agents hint suppressed)? If so, confirm an empty box still delivers (it
should, via the blank path, independent of footer). If you can capture such a
screen, add it as an injectable test. But that still doesn't justify injecting
into non-empty boxes.
