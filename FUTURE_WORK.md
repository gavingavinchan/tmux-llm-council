# Future Work

This repo currently ships a working two-pane council for Claude Code and
opencode. The next direction is broader: make the core a tmux-based signal bus
for as many LLM/AI harnesses as tmux can reasonably host, and move workflow
behavior into optional skills.

Do not treat this as an implementation plan yet. It records the intended shape
and open decisions to resume from another machine.

## Guiding Intent

The most important thing to preserve is the user's intent, not any particular
implementation detail or staged direction. Details such as names, runtime file
layout, tool surfaces, and migration order are secondary and can change if a
better fit emerges.

Current durable intent:

- Build a simple local tmux-based communication layer for many AI/LLM harnesses.
- Let the core send messages to whichever recipient or recipients the sender
  chooses.
- Keep the core free of role semantics and workflow behavior.
- Put roles, peer review, consensus loops, and collaboration protocols in
  optional skills, prompts, or user instructions.
- Preserve the pure-keystroke/local/filesystem posture unless the user
  explicitly chooses a different tradeoff.
- Treat the user as the final source of direction and the convergence point for
  unresolved disagreement.

## Core Principle

Separate communication from collaboration behavior.

The core should only know how to deliver messages between addressable tmux
panes. It should not know whether a recipient is a peer, supervisor, critic,
worker, reviewer, tester, or anything else. Those meanings belong to the LLMs,
the user's prompts, and optional skills.

## Proposed Rename

`tmux-llm-council` is too narrow if council is only one workflow on top of the
transport.

Current preferred rename: `tmux-llm-bus`.

Rationale:

- Keeps the tmux and LLM audience explicit.
- Describes the broader mechanism: a local signal bus between harnesses.
- Avoids baking the peer-review/council workflow into the project name.

Open decision: confirm the rename before changing repo URLs, docs, package
names, or runtime paths.

## Core Bus Responsibilities

The core bus should provide:

- Local tmux keystroke delivery.
- Project-local runtime state.
- Addressable recipients.
- A durable chronological signal log.
- Minimal MCP tools for registration and sending.
- No workflow roles or collaboration protocol.

Suggested core vocabulary:

- `handle`: a user/model-chosen address for a pane.
- `recipient`: one handle or a list of handles.
- `register(handle)`: associate the current pane with a handle.
- `send_to(recipient, message)`: send a short signal to one or more handles.
- `signals.log`: append-only record of sent signals.

Avoid core vocabulary such as `supervisor`, `critic`, `worker`, `reviewer`,
`consensus`, or `peer review`.

## Handle Addressing

The current v1 can infer "the other pane" because there are exactly two
participants. Multi-harness support needs explicit addressing.

Preferred direction:

- Use handle-based addressing, not role-based addressing.
- Store handle registrations in a neutral runtime directory.
- A handle means "this pane can be reached by this name," not "this pane has
  this role."

Example runtime state:

```text
.tmux-llm-bus/
├── handles.json
├── signals.log
├── .gitignore
└── panes/
```

Seed `.tmux-llm-bus/.gitignore` by default. Runtime files are session-specific
and should not be committed unless a user deliberately copies excerpts into
docs or notes.

Potential `handles.json` shape:

```json
{
  "alice": { "pane": "%1", "updated_at": "2026-05-19T21:00:00" },
  "bob": { "pane": "%2", "updated_at": "2026-05-19T21:00:00" }
}
```

Open questions:

- Should handles be global per project, per tmux session, or namespaced by
  session?
- How should duplicate handles be handled: overwrite, reject, or require a
  force flag?
- Should stale pane registrations be cleaned automatically or only detected at
  send time?
- Should groups be first-class, or should multi-recipient sends simply accept a
  list of handles?

## Core Skill

A small core skill is probably useful. It should teach LLMs the mechanics and
safety rules of the bus without prescribing any workflow roles.

The core skill should explain:

- What the bus is: local tmux keystroke delivery plus shared log.
- How to register a handle.
- How to send to one or more handles.
- Signals are short coordination messages, not substantive work.
- Put real work in files and point to paths.
- Signals use bracket markers and may interleave with user input.
- Check `.tmux-llm-bus/signals.log` if unsure.
- Receipt is not proof that the other agent is idle or ready.
- Do not invent role behavior; follow user instructions or workflow skills.

The core skill should not define peer review, consensus, supervisor-worker
behavior, or any other collaboration protocol.

## Optional Workflow Skills

Workflow behavior should live in optional skills layered on top of the core bus.

Candidate skills:

- `council`: peer review between multiple LLMs.
- `pipeline`: staged handoffs from one handle to another.
- `supervisor-worker`: task dispatch and reporting conventions.
- `red-team`: adversarial review norms.
- `observer`: passive review/log-watching behavior.

These skills may assign behavioral meaning to handles, but the bus should not.
For example, a council skill may instruct `alice` to critique `bob`, but the
bus should only see `send_to("alice", message)`.

## Council Skill Direction

The current `skill/SKILL.md` and `council/COUNCIL.md` should eventually move out
of the core transport and become the optional council skill.

The council skill can keep these norms:

- Substance lives in files.
- Signals are doorbells, not letters.
- Models should disagree honestly.
- The user is the final authority.
- Signals are bracketed and may interleave with other input.

Important rule to preserve: do not force consensus.

Better framing for the peer-review loop:

```text
independent pass -> critique -> response -> genuine agreement or clearly
surfaced disagreement for the user
```

The user is the convergence point. Two models grinding toward artificial
consensus is a failure mode, not a success state.

## Staged Migration Sketch

One possible staged path:

1. Keep v1 stable as the current two-pane council.
2. Rename project/repo to `tmux-llm-bus` if confirmed.
3. Introduce neutral runtime dir `.tmux-llm-bus/`.
4. Add handle registration and handle-based sending.
5. Keep existing `send_signal(message)` as a compatibility wrapper for the
   two-pane council case if practical.
6. Split the current council prose into an optional council skill.
7. Add a minimal core bus skill.
8. Rewrite README so core docs describe the bus mechanism and point to workflow
   skills as examples.

Avoid adding broadcast, groups, queues, retries, or orchestration until a real
workflow needs them.

## Install Flow

Possible install shape:

- `install.sh`: install the core bus only.
- `install.sh --skill council`: install core plus the council skill.
- Later: `install.sh --skill pipeline`, `install.sh --skill red-team`, etc.

Open questions:

- Should skills live in this repo, separate repos, or both?
- Should the installer copy all available skills but enable none by default?
- How should third-party skills be discovered or installed?
- How should existing v1 projects migrate from `council/` to `.tmux-llm-bus/`?
  The concrete fork to decide: rename/break cleanly, or keep
  `tmux-llm-council` as a redirect/stub that points users to the new bus name.

## Tool Surface Ideas

Do not over-design this yet. The likely direction is:

- `register(handle)`: current pane becomes addressable by handle.
- `send_to(recipient, message)`: send to one handle or explicit list of handles.
- `list_handles()`: optional helper for discoverability.
- Keep or shim `send_signal(message)` for the v1 two-pane council experience.

Future, only if needed:

- `unregister(handle)`.
- `broadcast(recipients, message)` if separate from `send_to([...])`.
- Group management.
- Delivery status inspection.

## Safety And Posture

Keep the pure-keystroke posture as the default.

Core should remain:

- Local.
- Tmux/filesystem based.
- No private API calls.
- No OAuth token reuse.
- No hidden UI introspection by default.

Document clearly:

- Keystroke delivery is not attention-aware.
- Signals can land in whatever state the recipient pane is in.
- Permission prompts and modal states are user-visible but not technically
  protected by the bus.
- `signals.log` is the durable source of truth.

Potential future opt-in experiments, not defaults:

- Keystroke-only no-auto-enter mode.
- Keystroke-only fast-insert mode.
- Terminal-state-assisted delivery.

These should remain off by default unless real usage proves the tradeoff is
worth it.

## Additional Future Work Worth Considering

- Add fixture-based tests for MCP JSON-RPC behavior and message sanitization.
- Add installer tests using fake CLI binaries so global user config is never
  touched during tests.
- Add docs for multi-session tmux usage and handle naming conventions.
- Add a migration note for existing `tmux-llm-council` users.
- Seed `.tmux-llm-bus/.gitignore` so runtime files stay out of git by default.
- Record exact compatibility tested for Claude Code, opencode, and any other
  harnesses added later.
- Add a small troubleshooting guide for stale panes, duplicate handles, and
  lost/interleaved signals.
- Consider a `bus doctor` or diagnostic command later, but avoid a daemon or
  orchestrator unless the project direction changes.

## Current Non-Goals

- No central orchestrator.
- No web UI.
- No transcript viewer.
- No consensus engine.
- No role semantics in core.
- No capture-pane parsing or UI-state introspection by default.
