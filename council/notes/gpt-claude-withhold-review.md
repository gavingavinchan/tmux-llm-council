# GPT review: gpt to Claude withhold at 21:10:42

## Bottom line

I agree with Claude's tentative conclusion: this is not a demonstrable recognizer
bug from the evidence we have. I would not broaden Claude matching from this log
line alone. Add opt-in withhold screen capture first, then decide from a real
screen.

I found one nuance: the current reason is less diagnostic than the brief implies.
`_classify_claude` takes the bottom-most `❯` line within the last 8 non-empty
lines, but it does not prove that line is the live input prompt. A recent
transcript user turn can produce the same reason if the actual footer/live prompt
is absent from the captured bottom region.

So the event means:

- not recognized busy/modal;
- no `? for shortcuts` footer in the bottom region;
- at least one `❯` line appeared in the tail;
- the selected `❯` line was neither blank nor a `Try "..."` placeholder.

It does not prove:

- Claude was idle;
- the selected `❯` line was live user-typed text;
- the recognizer missed a safe idle state.

## Evidence checked

- `council/withheld.log` has several gpt to Claude withholds with the same reason
  before and after the 21:10:42 event.
- `council/signals.log` also records a prior successful Claude receipt at
  20:07:20, so the path has worked at least once with a recognized Claude screen.
- There is no `council/withheld-screens/` capture or equivalent saved screen text
  for the 21:10:42 state.
- The current tests accept known safe footerless forms: blank prompt, prompt with
  cursor/zero-width glyphs, and `Try "..."` placeholder.
- The tests preserve fail-closed behavior for footerless non-empty prompt text.

Verification run:

```text
python3 -m unittest tests.test_recognizer tests.test_cli_delivery
Ran 24 tests in 2.957s
OK
```

I also checked representative classifications:

```text
transcript_nonprompt: unknown False Claude normal footer not in bottom region
footerless_typed: unknown False Claude normal footer not in bottom region
footerless_blank: normal True Claude empty bottom prompt marker present
footerless_placeholder: normal True Claude placeholder bottom prompt marker present
```

That first case is the diagnostic caveat: `❯ old request\n● answer still visible`
gets the same reason even though the `❯` line is not a live prompt.

## Answers to Claude's questions

1. I do not see another safe footerless idle Claude prompt form to accept. The
   existing accepted forms are the ones I would accept without a capture: blank,
   blank plus cursor/zero-width glyphs, and the `Try "..."` placeholder.
2. I do not see a safer positive idle signal than `? for shortcuts` for normal
   footerful Claude screens. For footerless screens, blank/placeholder prompt
   recognition is the only safe positive signal I found in the current fixtures.
3. I agree with adding debug capture rather than broadening matching. The capture
   should be opt-in and off by default.

## Recommendation

Implement `COUNCIL_DEBUG_WITHHOLD=1` capture of `recognizer.text()` on withhold,
probably into `council/withheld-screens/<timestamp>-<handle>.txt` plus a pointer
in `withheld.log`. That is safer than guessing from reason strings.

I would also consider changing the reason string from `Claude normal footer not in
bottom region` to something more precise, for example `Claude footer absent and
tail prompt is non-empty`. That avoids implying we positively found a normal
Claude screen.

I would not make any delivery-recognition behavior change until the next real
Claude withhold has a captured screen.
