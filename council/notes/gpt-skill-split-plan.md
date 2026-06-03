# GPT Independent Plan: Core Bus Skill vs Council Workflow Skill

## Position

Split the current skill into two layers, but do it conservatively. The transport
is now real and safety-sensitive, so the first split should separate language and
installation shape without trying to rename the whole project or redesign the
tool surface in the same step.

The useful distinction is:

- Core bus skill: how to safely send short signals between addressable local AI
  panes.
- Council workflow skill: how two or more models should review, critique,
  disagree, write notes, and involve the user.

## Why Split

The current `skill/SKILL.md` mixes three concerns:

- Transport mechanics: `send_signal`, bracketed messages, peer handles, logs.
- Safety rules: short messages only, no command characters, withheld delivery.
- Workflow norms: disagree honestly, critique, user is final authority, default
  read-only posture.

Those have different audiences. A future `pipeline` or `supervisor-worker` skill
needs the same transport/safety mechanics, but not the council peer-review norms.

## Proposed Files

Keep this minimal at first:

```text
skill/
├── bus/SKILL.md
└── council/SKILL.md
```

Do not rename runtime dirs yet. Do not introduce handle registration yet. Those
are larger migration steps.

## Core Bus Skill Content

The bus skill should explain only mechanics and safety:

- This is a local keystroke-based signal bus between AI CLI panes.
- Signals are short coordination messages, not substantive content.
- Put plans, reviews, decisions, and drafts in files; signal only file pointers.
- Use the available MCP tool if present; otherwise use the CLI send command.
- Signals are bracketed and can interleave with user or peer input.
- Delivery is best-effort and gated by screen safety recognition.
- `delivered` means typed into the target prompt; `withheld` is expected safety
  behavior, not failure.
- Never retry aggressively or bypass a withheld signal.
- Raw sends reject multi-line/control-character or command-like messages.
- Read logs if unsure.

The bus skill should avoid:

- peer review language
- consensus language
- role assumptions
- `claude`/`gpt` as conceptual roles, except as v1 examples
- default implementation/read-only policy beyond signal safety

## Council Skill Content

The council skill should layer on top of the bus skill:

- You are one of multiple peer models.
- Work product lives in files.
- Disagree honestly; do not manufacture consensus.
- The user is the final authority and convergence point.
- Default to plan/review unless the user authorizes edits.
- A signal from the peer is a prompt to inspect files, not an order.
- Substantive critiques go in `council/notes/`, not in signals.
- Preferred loop: independent pass -> critique -> response -> agreement or
  clearly surfaced disagreement.

The council skill can refer to the bus skill for mechanics instead of repeating
all transport details. Some duplication is acceptable because Claude/opencode
skills may be loaded independently, but the source of truth should be clear.

## Installer Migration

Recommended first implementation:

- Continue installing the current council experience by default to avoid breaking
  users.
- Add flags but keep defaults stable:
  - `install.sh --skill council` installs bus + council.
  - `install.sh --skill bus` installs only bus.
  - no flag initially behaves like `--skill council` for v1 compatibility.

Later, if the repo is renamed to `tmux-llm-bus`, make core-only the default.

## Naming

Use `bus` for the core skill, not `core`.

Reasons:

- `core` is relative and vague.
- `bus` names the mechanism.
- Workflow skills can say they are layered on `bus`.

Keep `council` as the peer-review workflow skill name.

## Open Questions

- Should both skills be installed into both CLIs, or should `council` depend on
  `bus` and require separate loading?
- Should project docs mention both skills now, or wait until the installer can
  install them separately?
- Should `council/COUNCIL.md` be renamed or copied into a future workflow-specific
  directory?
- Should `send_signal(message)` remain council-specific, while a future bus tool
  becomes `send_to(handle, message)`?

## Suggested Implementation Phases

1. Split prose only:
   - Add `skill/bus/SKILL.md`.
   - Move current `skill/SKILL.md` to `skill/council/SKILL.md` and trim transport
     details where practical.
   - Keep a compatibility copy or installer mapping so existing install behavior
     still works.

2. Installer support:
   - Add `--skill bus` and `--skill council`.
   - Keep no-flag default as current council behavior.
   - Update `INSTALLATION.md` and `README.md`.

3. Tool surface later:
   - Introduce neutral handle-based APIs only after the skill split lands.
   - Keep `send_signal` as the v1 two-pane council compatibility tool.

4. Rename later:
   - Do not combine the skill split with repo/runtime rename.
   - Rename only after the bus abstraction is visible and useful.

## Disagreement I Expect From Claude/Opus

Claude may prefer a cleaner break now: core-only default, explicit
`--skill council`, and maybe immediate rename to bus vocabulary. I think that is
architecturally cleaner but higher migration risk. My preference is to split the
content first and preserve the default user experience until the bus API exists.
