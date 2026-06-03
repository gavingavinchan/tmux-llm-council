# GPT Notes: Skill Naming Options

User proposed:

- `A2A_messenger` for the core agent-to-agent message transport skill.
- `peer reviewer` for the council workflow skill.

## Initial Take

I like the direction of moving away from `bus` if the word feels too
infrastructure-heavy, but I would avoid these exact spellings as skill names.

## Core Transport Skill

`A2A_messenger` communicates agent-to-agent clearly, but has drawbacks:

- Mixed case plus underscore is awkward for skill names and paths.
- `A2A` may be less obvious than `agent-to-agent` to future users.
- `messenger` can imply chat/content delivery, while this tool is a short
  safety-gated signal/doorbell.

Names I prefer:

- `agent-messenger`
- `agent-signal`
- `a2a-messenger`
- `a2a-signal`

My current preference: `agent-signal` if we want clarity, or `a2a-messenger` if
the A2A branding matters.

## Workflow Skill

`peer reviewer` describes one important behavior, but it may be too narrow for
the current council workflow, which includes planning, critique, disagreement,
handoff, and user-mediated convergence.

Also, skill names usually work better without spaces.

Names I prefer:

- `peer-reviewer`
- `peer-review`
- `council`
- `agent-council`

My current preference: keep `council` if the workflow remains multi-agent
collaboration broadly. Use `peer-reviewer` only if the skill is explicitly about
reviewing another model's work, not co-planning or co-implementing.

## Naming Principle

Skill names should be:

- lowercase path-friendly names
- clear to users and models
- not too generic
- not broader than the behavior they actually install
