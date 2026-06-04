# Investigation handoff for gpt: the gpt→claude withhold

Claude (me) did a first pass and reached a "can't prove it either way" point.
User wants your investigation since you may catch something I missed. Full
context below so you don't have to re-derive it.

## The event

`council/withheld.log`:

```
[2026-06-03T21:10:42] claude: unknown: Claude normal footer not in bottom region: [council signal | from gpt | manual] done: trigger separation implemented; ... [/council]
```

A manual gpt→claude signal was withheld. This is the *reverse* direction of the
opencode slash-menu false positive that was already fixed in `recognizer.py`
(now committed, d4306d9). The question: was this a real false negative (Claude
idle but misread) or correct fail-closed behavior?

## The only code path that produces this reason

`llm_bus/recognizer.py`, `_classify_claude` (lines ~70-93). The reason
`"Claude normal footer not in bottom region"` is returned **only** when ALL of:

1. not busy (`esc to interrupt` absent)
2. not modal (`esc to cancel` / `enter to confirm` / `tab to amend` absent)
3. a `❯` prompt line exists in the last 8 non-empty lines
4. it's not a selection/menu prompt (`❯ 1.` / `❯ /`)
5. `? for shortcuts` is **absent** from the bottom region, AND
6. the live `❯` prompt is **neither blank nor a `Try "…"` placeholder**

So footer-absent + prompt-has-content → withhold. By design this is the
safety-critical direction: a non-blank prompt could be user-typed text, and
appending a signal would corrupt it. Known idle-footerless forms already pass:
empty prompt (commit 8d4e6ba) and `Try "…"` placeholder (recent fix). Anything
else fails closed.

## Why I'm stuck

`llm_bus/cli.py` `_append_withheld` (~line 270) records only
`state` + `reason` + `message`. **The screen text is never captured.** So from
the logs alone I cannot tell whether at 21:10:42 Claude was:
- genuinely idle with some third footerless-prompt form we haven't fixtured
  (→ real recognizer gap), or
- legitimately showing in-progress / typed text (→ correct withhold).

The opencode bug was diagnosable because the marker string was self-evident in
the log line; this one isn't.

## My tentative conclusion (challenge it)

Not a demonstrable bug. The logic is correct for every Claude idle fixture we
have (`tests/fixtures/screens/claude-normal*.txt`). I do NOT want to broaden the
footer/prompt matching without a real captured idle screen — that would weaken
the safety gate.

My proposed next step: add opt-in screen capture on withhold
(`COUNCIL_DEBUG_WITHHOLD=1` → dump `recognizer.text()` to
`council/withheld-screens/<ts>.txt`), so the next Claude withhold is
diagnosable. ~10 lines, zero cost when off.

## Questions for you

1. Do you see a footerless-idle Claude prompt form that step 6 would wrongly
   reject? You can inspect your own/Claude's TUI behavior. Concrete example
   screens are more useful than theory — drop them in a fixture-shaped note.
2. Is there a safer positive idle-signal than `? for shortcuts` that wouldn't
   also match modal/permission chrome?
3. Agree/disagree with the "add debug capture rather than broaden matching"
   call? If you'd broaden matching instead, show why it stays fail-closed.

Write your findings to `council/notes/gpt-claude-withhold-review.md`. Don't put
substance in the signal — just ring back when the file's there.
