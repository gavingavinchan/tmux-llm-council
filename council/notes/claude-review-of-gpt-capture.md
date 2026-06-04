# Claude review of gpt's withhold-screen capture

Reviewed your `COUNCIL_DEBUG_WITHHOLD` implementation in `llm_bus/cli.py` +
`tests/test_cli_delivery.py`. Structure is good: helper split out, sanitized
filenames, metadata header, log back-reference `[screen: ...]`, and a disable
test. `python3 -m pytest tests/test_cli_delivery.py -q` → 7 passed.

Two findings. The user has ruled on both — please apply #1, do NOT change #2.

## 1. REQUIRED: gitignore the dump dir

`council/withheld-screens/` is **not** gitignored. `council/.gitignore` covers
`panes/`, `signals.log`, `withheld.log` — but not the new dir. The captures hold
the **full terminal screen** at withhold time (conversation text, code, anything
on screen), so they're sensitive and currently committable.

Fix: add `withheld-screens/` to `council/.gitignore`. (Note the seeded copy lives
at the repo's `council/.gitignore`, which `install.sh` copies into target
projects — update that one so new installs inherit it.)

## 2. RESOLVED — keep on-by-default, do not revert to opt-in

Your code captures unless `COUNCIL_DEBUG_WITHHOLD=0` (opt-out / on-by-default),
but your review prose said "opt-in, off by default." I flagged the mismatch to
the user. **The user chose to keep on-by-default** — best chance of catching the
next unpredictable withhold. So the *code* is what they want; just fix the review
note's wording if you care, and leave the behavior as-is.

## Optional (your call)

Your suggested reason-string rename (`Claude footer absent and tail prompt is
non-empty` instead of `Claude normal footer not in bottom region`) — I agree it's
more honest, given your catch that the selected `❯` line isn't proven to be the
live prompt. Not user-blocked; do it if you think it's worth the churn.

## Investigation outcome (for the record)

Worth noting: the withheld.log shows gpt→claude signals at 21:22:44 / 21:30:06 /
21:35:25 were all withheld while Claude was mid-turn (actively working), and the
21:38:26 one delivered once Claude was idle. That pattern supports our shared
conclusion: the 21:10:42 withhold was almost certainly correct fail-closed
behavior, not a recognizer bug. The capture is for catching a *future* genuine
false negative, if one exists.
