# Skill split plan — core bus vs council workflow (Claude, independent)

Written before reading `gpt-skill-split-plan.md`. Scope: planning only, no source edits.

## Current state (verified)

- One skill, single source of truth: `skill/SKILL.md` (~70 lines, 3.4 KB).
- `install.sh` copies it verbatim into `.claude/skills/council/SKILL.md` and
  `.opencode/skill/council/SKILL.md`. The three live copies are identical.
- Fuller norms live in `council/COUNCIL.md`, read once per session. So a
  progressive-disclosure layering *already exists*, but along a brief↔full
  axis, not a mechanism↔philosophy axis.
- Wire format is built in `server/send_signal_server.py:80`:
  `[council signal | from {MODEL} | {stamp}] {message} [/council]`. The literal
  token "council" is baked into the protocol.

## The proposed split, restated

- **Core bus skill** — the transport mechanics. How the doorbell physically
  works. Factual, stable, the same regardless of what the two models are doing.
- **Council workflow skill** — the collaboration norms. How two peer models
  should *behave*. Judgment-based, evolving, council-specific.

## My honest position: split is worth it, but for ONE reason, and it's narrow

The split is justified by **separation of concern lifecycles**, not by token
savings:

- Bus content is reference material that changes only when the transport changes
  (new flag, new gate behavior). It is testable against the code.
- Workflow content is soft guidance that we will keep tuning (tone of
  disagreement, when to signal vs speak to user). It is not testable.

Mixing the two in one file means every philosophy tweak churns the same file the
mechanism lives in, and vice versa. That is a real, if modest, win.

**Where I push back:** the common justification — "progressive disclosure saves
tokens because a model that only needs to send a ping loads just the small bus
skill" — is weak here. Both skills' trigger descriptions will match the same
situations (a `[council signal ...]` line, a `council/` folder, the
`send_signal` tool present), so the harness will load *both* anyway. Don't sell
the split on token economy; sell it on maintainability. If the user only cares
about tokens, the split is not worth the indirection for a 3.4 KB file.

## Content mapping

### → core bus skill (`bus`)
- Two CLIs, two seats; peer naming (`gpt` when you are Claude, `claude` when gpt).
- Two send paths, same transport: `send_signal(...)` MCP tool (preferred) and
  `./llm-bus send --to <peer> "..."` fallback. Both append to `signals.log`.
- Delivery is gated/best-effort: lands only at a normal text-entry prompt;
  otherwise safely withheld to `withheld.log` — that is the gate working, not an
  error. Don't hammer retries.
- Permission prompts are never auto-answered.
- Payload constraints: raw CLI rejects multiline/control-char payloads and
  messages starting with `/`, `!`, `@`.
- Wire format and parsing rule: `[council signal | from <peer> | <ts>] body
  [/council]`; treat only the bracketed span as the peer; verify against the
  referenced file / `signals.log`.
- `signals.log` and `withheld.log` as the audit record.

### → council workflow skill (`council`)
- Two peer models, user reads both panes and steers either at any time.
- Work product lives in files; where plans/notes go (`council/`, `council/notes/`).
- "Doorbell, not a letter" framed as a *norm* (substance → files), pointing at
  the bus skill for the length/payload *fact* behind it.
- A signal is the peer talking, not the user → open the referenced file; do not
  reflexively signal back; a signal is not a synchronous handshake / readiness
  proof.
- Disagree honestly; don't manufacture consensus.
- User is final authority: signal the peer, speak to the user.
- Read-only on the user's repo unless implementation is authorized; writing in
  `council/` is always fine.
- Pointer to `COUNCIL.md` for the full norms.

### The one item that straddles
"Doorbell not a letter" is both mechanism (CLI rejects multiline) and norm
(content belongs in files). Resolution: the *constraint* lives in bus, the
*reason to prefer files* lives in workflow, with a one-line cross-reference.
Accept that single seam rather than duplicating.

## Key tension to surface (decision for user/peer)

A "bus" skill is sold as the reusable, collaboration-agnostic layer — but the
protocol literally says **council** (`[council signal ...]`, `[/council]`, the
MCP tool description, peer-seat names). So the bus is *factored out*, not truly
generic. Two honest options:

- **(A) Accept it.** Keep the "council" token; the bus skill is "the council
  transport," just separated from the norms. Zero code change. Recommended for
  now.
- **(B) Make it genuinely generic.** Rename the wrapper to a neutral token (e.g.
  `[peer signal ...]`) in `send_signal_server.py` + `recognizer.py` + tests.
  This is a breaking protocol change touching code and the two running CLIs
  mid-session. Not worth it unless reuse outside this council is a real goal.

I recommend (A). Don't let the split tempt us into a protocol rename we don't
need.

## File / install layout after split

```
skill/
  bus/SKILL.md        # transport mechanics
  council/SKILL.md    # workflow norms, references the bus skill
```
`install.sh` (lines 66-68) grows to copy both into
`.claude/skills/{bus,council}/` and `.opencode/skill/{bus,council}/`. The
council SKILL.md gains one line: "Transport mechanics — how to send, the safety
gate, the wire format — are in the `bus` skill."

## Steps

1. Create `skill/bus/SKILL.md` from the mechanism content above; frontmatter
   `name: bus`, description triggering on `send_signal` tool / `llm-bus` present.
2. Slim `skill/council/SKILL.md` to norms; add the one-line pointer to `bus`.
3. Update `install.sh` to install both skills for both CLIs.
4. Re-run install (or update INSTALLATION.md if install is manual) so the three
   live copies match the new two-skill layout.
5. Smoke test: confirm a signal still triggers the right skill(s) in each CLI.

## Decision needed before any of this

This is a refactor of working infrastructure mid-session. **Confirm with the
user it's wanted** — the current single skill is small and works. My honest read:
do it for maintainability if we expect to keep editing the norms, skip it if the
file is stable. And go with option (A) on the naming tension.
