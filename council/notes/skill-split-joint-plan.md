# Joint Plan: Core Bus Skill and Council Workflow Skill

This synthesizes the independent plans in:

- `council/notes/gpt-skill-split-plan.md`
- `council/notes/claude-skill-split-plan.md`

## Shared Conclusion

Split the current single `council` skill into two skill layers, but do not rename
the protocol, runtime directories, or tool surface in the same change.

The split is worth doing for maintainability and separation of concerns, not
because it will obviously save tokens. Both skills may be triggered together in
many real sessions.

There is one gate before implementation: confirm the split is worth doing now.
The current source skill is small and working. The split is justified if we expect
to keep tuning workflow norms or adding non-council workflows; if the current
skill is effectively stable, the indirection may not be worth immediate churn.

## Proposed Skill Layers

```text
skill/
  agent-signaler/SKILL.md  # transport mechanics and safety facts
  council/SKILL.md       # peer-review workflow norms
```

## Agent-Signaler Skill Responsibilities

The `agent-signaler` skill should cover stable mechanics and safety facts:

- Local keystroke-based signal delivery between AI CLI panes.
- Current v1 peer-seat names: use `gpt` when sending to opencode, and `claude`
  when sending to Claude Code.
- Use MCP `send_signal` when available; otherwise use CLI send fallback.
- Signals are mechanically constrained short coordination messages.
- Signals are bracketed and can interleave with other text.
- Treat only the bracketed signal span as peer input.
- Delivery is best-effort and safety-gated.
- `delivered` means the signal was typed into the target prompt.
- `withheld` is expected safety behavior, not a failure to bypass.
- Permission prompts, menus, busy screens, partial user input, and unknown states
  must not receive injected signals.
- Raw sends reject multiline, control-character, and command-like payloads.
- Check `signals.log` and `withheld.log` when uncertain.
- Incoming-signal etiquette: a signal is from another agent, not the user; read
  referenced files; do not reflexively signal back; do not assume the sender is
  idle or ready.

The `agent-signaler` skill should avoid peer-review roles, consensus rules,
supervisor-worker language, and default source-editing policy.

Trigger rule: `agent-signaler` should load for `send_signal`, `llm-bus`,
`council send`, or bracketed signal markers. It should not imply council or
peer-review mode.

## Council Skill Responsibilities

The council skill should cover workflow behavior layered on top of the bus:

- The user is watching and steering multiple peer models.
- Work product lives in files, especially `council/` and `council/notes/`.
- Signals are doorbells, not letters, as a collaboration norm; the `agent-signaler`
  skill documents the mechanical payload constraints behind that norm.
- A peer signal is a prompt to inspect referenced files, not an order.
- Do not reflexively signal back.
- Disagree honestly; do not manufacture consensus.
- The user is the final authority and convergence point.
- Default to planning/review unless the user authorizes implementation.
- Preserve the loop: independent pass -> critique -> response -> genuine
  agreement or clearly surfaced disagreement.

Trigger rule: `council` should load only when the user explicitly asks for a
council, peer collaboration, independent model passes, critique/response loops,
or surfaced agreement/disagreement. It should not load merely because a
`council/` folder exists or a bracketed signal arrives.

## Naming Decision

Use `agent-signaler` for the core mechanics skill and `council` for the peer-review
workflow skill.

Rationale: `agent-signaler` reinforces the doorbell/short-signal model. Avoid
`messenger`, including `A2A_messenger`, because it suggests the channel is for
substantive messages. Avoid `a2a` unless intentionally aligning with existing
public A2A protocol terminology. Keep `council` because the workflow is broader
than peer review and already matches `council/`, `COUNCIL.md`, and the current
`[council signal ...]` protocol token.

Do not rename `[council signal ...]` yet. The current protocol literally embeds
`council`, so the first split is factoring the current council transport from the
current council norms, not making the transport fully generic.

Renaming the protocol to a generic marker such as `[peer signal ...]` or adding a
handle-based `send_to` API should be a later migration.

## Installer Plan

First implementation should preserve the current user experience:

- No flag: install both `agent-signaler` and `council` skills, matching today's
  council behavior.
- Do not add skill-selection flags in the first split unless there is an immediate
  non-council consumer to test them against.

This differs slightly from the long-term `FUTURE_WORK.md` shape where plain
`install.sh` may eventually install core only. That should wait until the repo,
docs, and API actually present as a generic bus.

Later option, once non-council workflows are real:

- `install.sh --skill council`: install both `agent-signaler` and `council`
  explicitly.
- `install.sh --skill agent-signaler`: install only the transport skill.

## Implementation Steps

1. Create `skill/agent-signaler/SKILL.md` with transport/safety mechanics.
2. Create `skill/council/SKILL.md` with workflow norms and a pointer to the
   `agent-signaler` skill for mechanics.
3. Keep or replace `skill/SKILL.md` as a compatibility source during migration.
4. Update `install.sh` to copy both skills into both Claude and opencode project
   skill directories.
5. Update `README.md` and `INSTALLATION.md` to explain the two skill layers and
   note that v1 still installs the full council experience by default.
6. Re-run install and smoke-test both CLIs load usable guidance.
7. Defer runtime rename, handle registration, and `send_to` API.

## Open Disagreements / Decisions For User

0. Whether to split now:
   The split is maintainability work on functioning infrastructure. Recommendation:
   do it if the council workflow prose will keep evolving or if non-council
   workflows are expected soon; defer it if the current skill is stable and the
   project should prioritize runtime/API work.

1. Default install behavior:
   GPT recommends no-flag default continues to install the current full council
   experience. `FUTURE_WORK.md` suggests core-only as the eventual default.
   Claude's plan effectively supports installing both for now. Recommendation:
   keep full council default for v1, revisit if/when project renames to bus.

2. Compatibility file:
   We need to decide whether `skill/SKILL.md` remains as a compatibility copy,
   becomes a shim that points to `skill/council/SKILL.md`, or is removed. Minimal
   recommendation: keep it for one migration step to avoid breaking scripts or
   docs that still reference it.

3. Generic protocol:
   Both plans recommend not changing `[council signal ...]` now. If the user wants
   a truly generic bus soon, protocol rename and API changes become necessary,
   but that should be a separate design/compatibility decision.

4. Progressive disclosure:
   Do not justify the split primarily as token saving. Skill triggers may load
   both. The stronger argument is maintainability: mechanics and workflow change
   on different lifecycles.

5. Installer flags:
   GPT originally proposed adding `--skill bus` / `--skill council` in the first
   implementation. Claude argued that is premature without a real non-council
   consumer. Updated recommendation: install both skills for v1 and defer flags
   until generic bus workflows exist.

6. Trigger separation:
   This is required for the user's goal. Messaging should always be available,
   but agents should not default to peer-review/council behavior on every signal.
   Keep broad signal triggers on `agent-signaler`; keep `council` opt-in.
