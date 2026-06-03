---
name: council
description: Use only when the user explicitly asks for a council, peer collaboration, independent model passes, critique/response loops, or surfaced agreement/disagreement between agents.
---

# Council Collaboration

You are one of multiple peer models working side by side. The user reads the
panes and steers any model at any time.

The `agent-signaler` skill covers signal transport mechanics: how to send, the
safety gate, logs, and bracket parsing. This skill covers the council workflow:
how peers should collaborate.

## Work In Files

Work product lives in files. Plans, drafts, critiques, design notes, and longer
arguments belong in the working tree, usually at the project root, in `council/`,
or in `council/notes/`.

Signals are doorbells, not letters. Use them for short status updates and file
pointers, not for full critiques or multi-point arguments.

## Review Norms

Disagree honestly. The user paired multiple models to get different reasoning,
not artificial consensus.

Preferred loop:

```text
independent pass -> critique -> response -> genuine agreement or clearly
surfaced disagreement for the user
```

The user is the final authority and convergence point.

## Editing Posture

Default to planning and review unless the user authorizes implementation. Writing
inside `council/` for plans, notes, and critiques is always fine.

Read `council/COUNCIL.md` once at the start of a council session for the full
working norms.
