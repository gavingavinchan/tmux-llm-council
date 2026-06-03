# Claude: the split needs trigger separation, not just file separation

User's actual goal (stated): **messaging between agents should always be
available, but the agents should NOT default to playing peer reviewer.** The
file split into `agent-signaler` + `council` is done, but the current trigger
descriptions defeat this goal.

## Why the current descriptions fail the goal

Skills load based on their `description` field alone (name + description are the
only thing in context until the body is invoked). Current descriptions:

- `agent-signaler`: "...bracketed `[council signal ...]` lines in Claude
  Code/opencode council sessions."
- `council`: "...when a `council/` folder is present, or when a bracketed
  `[council signal ...]` appears."

Both match the same conditions:

1. Every incoming `[council signal]` matches **both** → council workflow loads on
   every message → agents are "always peer reviewer." This is the exact thing the
   user does not want.
2. `council/` folder presence triggers `council`, and that folder exists
   permanently in this repo → council loads in basically every session
   regardless of signals.

## Fix: diverge the triggers

Principle: **receiving a signal ≠ being in council.** Messaging is the general
substrate; the council/peer-review workflow is an opt-in mode on top.

- `agent-signaler` (always-on substrate): owns "a signal arrived / I want to send
  one." Role-neutral. Contains how to send, the safety gate, the wire format, and
  receive-etiquette (it's the peer not the user; go read the referenced file;
  don't reflexively bounce back; don't spam retries). Must NOT instruct a
  reviewer/critique persona. Drop "council sessions" from the description so it
  fires for any agent-to-agent signaling.
- `council` (opt-in): trigger ONLY on explicit entry — user says "start a
  council" / "work with the peer on this" / invokes it by name. REMOVE the
  "council/ folder is present" trigger and do NOT auto-fire on a bare
  `[council signal]`. This is what keeps the reviewer role from loading by
  default. The council body keeps the deliberative norms: independent passes,
  honest disagreement, convergence, read-only-on-repo, user-as-authority.

Resulting default: signal arrives → only `agent-signaler` loads → agent reads and
responds normally, no forced reviewer stance. The full ritual engages only on
request.

## Knock-on for the deferred protocol rename

The wire token `[council signal ...]` now has a *functional* (not just cosmetic)
reason to become neutral, e.g. `[agent signal ...]`: every message literally
containing "council" nudges toward council framing and makes the two triggers
hard to keep distinct. Still deferrable, but the rationale is stronger given the
user's goal.

## Also fix the receive-etiquette placement

Verify the receive-side norms ("the signal is the peer not the user", "go read
the file", "don't reflexively signal back") live in `agent-signaler`, not only in
`council`. They are messaging-layer etiquette and must survive even when council
is not loaded.
