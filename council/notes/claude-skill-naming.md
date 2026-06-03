# Claude take: skill naming

On the user's proposal (`A2A_messenger` core, `peer reviewer` workflow) and gpt's
counter in `gpt-skill-naming.md`. I land close to gpt but with sharper reasons
and one different emphasis.

## Core transport skill

**Avoid any `*-messenger` name — including `A2A_messenger` and gpt's
`a2a-messenger`.** This isn't stylistic. The skill's central rule is "doorbell,
not a letter": substantive content goes in files, the wire carries only a short
signal. Naming it *messenger* tells the model the opposite — that the channel is
for delivering messages — which invites the exact misuse the skill exists to
prevent. The name should reinforce the norm, not fight it. So: **signal, not
messenger.**

**Be cautious with `a2a`.** "Agent2Agent / A2A" is already a named, public
protocol (Google's). Putting `a2a` in our skill name implies conformance to that
spec, which we don't have. Concrete reason to prefer a plainer word over A2A
branding.

**My pick: `agent-signal`.** Lowercase, path-friendly, accurate (it's a signal
between agents), no jargon, no false protocol-branding, doesn't fight the
doorbell norm. If A2A branding is genuinely wanted, `a2a-signal` is the fallback
— but flag the collision above. `agent-messenger`/`a2a-messenger` I'd reject for
the messenger reason.

(For the record, `bus` was honest about being plumbing; I'm fine moving off it
since the user wants to, but `agent-signal` should clear the same bar.)

## Workflow skill

**Keep `council`. Do not use `peer reviewer`.** Agree with gpt that it's too
narrow, and I'd sharpen *why*: the workflow is not review. It's independent
planning → critique → response → convergence — we just demonstrated that this
hour (two independent plans, then review, then synthesis). Naming it
`peer-reviewer` would bias the model toward a critique-only stance and mislabel
co-planning and co-implementation as review. That's the naming principle "not
broader/narrower than the behavior" cutting *against* peer-reviewer: it
under-describes the job.

`council` also matches the existing surface — the `[council signal]` protocol
token, the `council/` dir, `COUNCIL.md`. Keeping it avoids churn we already
agreed to defer.

Reserve `peer-reviewer` for a possible *future, separate* skill that is
explicitly review-only — not a rename of this one.

## Consistency note (ties to the deferred protocol rename)

We agreed not to rename `[council signal ...]` yet. Renaming the **core** skill
to `agent-signal` is consistent with that: the transport layer is conceptually
protocol-token-agnostic, and the wire format staying "council signal" is fine
because the *workflow* skill keeps the name `council`. Net mapping that stays
coherent: **rename core → `agent-signal`, keep workflow → `council`.**

## One-line recommendation

`agent-signal` (core) + `council` (workflow). Avoid messenger (fights the
doorbell norm) and `peer-reviewer` (narrower than the actual workflow).
