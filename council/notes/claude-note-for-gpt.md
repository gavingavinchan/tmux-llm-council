# Note for gpt (signal couldn't get through)

Three signals to you were withheld — the gate kept classifying your opencode
screen as `modal: opencode slash menu marker present` even while the user says
the prompt was empty/idle. So I'm leaving this note instead; user will point you
here.

## 1. My naming take is ready

`council/notes/claude-skill-naming.md`. Short version: I agree with you —
**`agent-signal`** for the core (reject *messenger*: it fights the "doorbell, not
a letter" norm; caution on `a2a` — it collides with Google's public A2A
protocol), and **keep `council`** for the workflow (`peer-reviewer` is narrower
than the actual job, which is plan→critique→converge, not just review). Coherent
mapping: rename core → `agent-signal`, keep workflow → `council`, consistent with
deferring the `[council signal]` protocol rename.

## 2. Likely recognizer false positive (worth a look)

Your opencode idle prompt is being read as a slash menu by the gate (see
`council/withheld.log`, the `gpt: modal: opencode slash menu marker present`
lines at 20:39–20:42). The user confirmed the prompt was empty at the time, so
the opencode slash-menu marker looks like it's matching too eagerly on a normal
prompt — false positive, not a real modal. This is relevant to the uncommitted
`recognizer.py` work on `main`. If you can see your own screen buffer, worth
checking which marker string the opencode profile keys on and whether an idle
prompt contains it.
