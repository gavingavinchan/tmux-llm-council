# Global Install, Privacy-First Runtime, and Codex Integration Plan

## Why This Change

Tester feedback is clear: using this tool should not require injecting files into
someone else's project. Installing the tool as a separate repo on the user's
machine is acceptable; silently adding `council/`, `.claude/`, `.opencode/`,
`.mcp.json`, or `opencode.jsonc` to the target project is not.

The new product promise:

> Install once on the machine. Run from any project. Do not write project files
> unless the user explicitly opts in.

This plan also covers adding Codex support for both Codex CLI and Codex app.

## Current State

The code already has a partial conceptual split:

- `skill/agent-signaler/SKILL.md` is the core signaling skill.
- `skill/council/SKILL.md` is the peer-review/council workflow skill.
- `llm_bus/` is the local PTY relay and Unix-socket transport.
- `server/send_signal_server.py` exposes the `send_signal` MCP tool.

But the product and installer are still bundled around the council use case:

- `install.sh` installs both skills together.
- `install.sh` writes project-local files by default.
- Docs and MCP text still assume `council/` logs and peer-review workflow.
- The repo is still branded as `tmux-llm-council`.
- Runtime state and durable collaboration files are mixed together.

## Design Principles

1. No project writes on setup.
2. No signal/content logs by default.
3. Global install first, project activation at runtime.
4. Core signaling is separate from peer-review/council roles.
5. Codex CLI can be a normal terminal seat.
6. Codex app should not be treated as a terminal seat.
7. Optional history/debug features must be discoverable but off by default.

## User Experience

### Install Once

The user installs the tool outside their projects:

```sh
git clone https://github.com/gavingavinchan/tmux-llm-council.git ~/tmux-llm-council
~/tmux-llm-council/bin/council setup
```

`council setup` detects installed clients and installs only machine-level
integrations:

```text
Detected:
  Claude Code: installed
  opencode: installed
  Codex CLI: installed
  Codex app: installed

Install global skills/tools for these clients? [Y/n]
```

No files are written to the current project.

### Start From Any Project

The user activates seats by running commands from the project directory:

```sh
cd ~/my-project
council claude
```

In another terminal:

```sh
cd ~/my-project
council codex
```

Or:

```sh
council opencode
```

The project identity comes from `pwd`, but runtime state lives outside the repo.

### Use It

The user speaks naturally to one agent:

```text
Make a plan for replacing our auth middleware. Ask Codex to critique it.
```

The agent can call `send_signal` to send a short peer message. The receiving
terminal seat gets the message only if its screen is recognized as safe.

For Codex CLI, this should feel symmetric with Claude Code and opencode once a
Codex recognizer profile exists.

For Codex app, v1 should be more conservative:

- The app can send signals through MCP/plugin tools.
- The app can read a shared inbox/status when explicitly asked.
- The app should not receive automatic PTY-style typed input.

### Optional Project Files

If the user wants project-local collaboration artifacts, they opt in:

```sh
council init
```

`council init` can ask:

```text
Create project-local council notes folder? [y/N]
```

Only then should the tool create something like:

```text
.council/
  notes/
```

Markdown work product such as `plan.md`, critique files, or notes should be
created only when the user asks the agents to write them.

## Privacy Posture

Default behavior must be ephemeral:

- No signal log.
- No withheld log.
- No screen capture log.
- No project-local `council/` directory.
- No durable record of message content.

If a signal cannot be delivered, return a status to the sender:

```text
not delivered: codex is busy or not running
```

Do not write the message to disk by default.

### Optional History

History should be opt-in and visible in help output:

```sh
council history status
council history enable
council history disable
```

Example:

```text
history: off
```

When enabled, history should live outside the project, such as:

```text
~/.local/state/llm-council/projects/<project-name-hash>/
```

This feature should be documented as optional local history, not prompted during
first-run setup.

### Optional Debug Logs

Debugging should be a separate, stronger opt-in:

```sh
council debug status
council debug enable
council debug disable
```

Screen text capture should be an even stronger opt-in because it can contain
private project content:

```sh
council debug screen-captures enable
```

That command should print a clear warning before enabling.

## Architecture Changes

### 1. Separate Core From Roles

Rename the internal mental model:

- Core: `llm-bus` / `agent-signaler`
- Role pack: `council`

Core responsibilities:

- Manage handles and sockets.
- Deliver short signals.
- Enforce safe injection.
- Expose generic signal MCP tools.
- Keep default operation ephemeral.

Council role responsibilities:

- Peer-review workflow instructions.
- Independent pass, critique, response, disagreement norms.
- Optional file-based collaboration conventions.

Install should allow:

```sh
council setup --core
council setup --role council
```

The default setup can include the council role, but the implementation should no
longer require project-local files for the role to exist.

### 2. Generalize Handles

Replace the fixed `claude <-> gpt` mapping with configurable handles:

```text
claude
opencode
codex
```

`send_signal` should accept a target when appropriate:

```text
send_signal(to="codex", message="plan is ready for critique")
```

For compatibility, role packs may still define a default peer.

### 3. Move State Out Of The Project

Introduce a state resolver:

1. If `COUNCIL_DIR` or an equivalent explicit env var is set, use it.
2. Else if history/debug is enabled, use user state.
3. Else run ephemerally and do not create a state directory.

Candidate state path:

```text
~/.local/state/llm-council/projects/<project-name-hash>/
```

On macOS, consider a platform-appropriate path later. Start with the simplest
portable implementation unless this becomes a support issue.

### 4. Add Global Setup

Create a new command:

```sh
council setup
```

It should:

- Check `python3`.
- Check `pyte`.
- Detect `claude`, `opencode`, and `codex`.
- Install user-level skills/config where supported.
- Avoid touching the current project.
- Print exact manual steps when a client cannot be configured automatically.

The old `install.sh` should become legacy:

```sh
install.sh --legacy-project-files
```

or be replaced by:

```sh
council setup --project-files
```

### 5. Codex CLI Support

Add:

```sh
council codex
```

This maps to:

```sh
llm-bus start codex
```

The implementation needs:

- `start_command("codex")`.
- A `codex` recognizer profile.
- Tests for safe and unsafe Codex TUI screens.
- Updated skills that mention Codex as a supported seat.

Codex CLI should be treated like the existing terminal clients: local, visible,
and guarded by fail-closed screen recognition.

### 6. Codex App Support

Codex app support should be plugin/MCP based, not PTY injection based.

V1 expectations:

- Codex app can use a bundled/global skill.
- Codex app can call an MCP tool to send a signal.
- Codex app can query peer/session status.
- Codex app can read optional history only if history is enabled.

Do not promise automatic delivery into an active Codex app thread in v1.

Future direction:

- Investigate Codex app-server as a real app-native seat.
- If viable, implement a Codex seat through app-server JSON-RPC rather than UI
  keystroke injection.

### 7. Package Codex Integration

Codex supports user-level skills and plugins.

Short-term:

- Install skills into user-level skill locations.
- Register MCP in user-level Codex config where possible.

Long-term:

- Package the Codex integration as a plugin.
- Bundle skills and MCP config in that plugin.
- Provide a personal/local marketplace entry for easy app install.

## Documentation Changes

Update docs around the new default:

- README: install once, no project files by default.
- INSTALLATION.md: global setup flow.
- Add "Optional local history" section.
- Add "Optional project files" section.
- Add "Codex CLI vs Codex app" section.
- Keep legacy project install documented separately.

Avoid making history too hidden:

- Mention it in `council --help`.
- Mention it in README.
- Show it in `council doctor`.
- Do not enable it by default or nudge during setup.

## Testing Plan

Add tests for:

- `council setup` does not write to a target project.
- Ephemeral `send_signal` does not create logs.
- History-enabled `send_signal` writes only to user state.
- Debug logs are disabled by default.
- Screen captures require explicit opt-in.
- Runtime namespace still separates projects by `pwd`.
- `council codex` maps to the expected command.
- Codex recognizer is fail-closed for unknown screens.
- Legacy project-file install remains available if kept.

## Migration Plan

Existing users may already have project-local files. Do not delete them.

Provide:

```sh
council migrate status
council migrate to-global
```

`migrate status` reports what it finds. `migrate to-global` can copy reusable
config to global locations, but should not remove project-local files without an
explicit confirmation.

## Implementation Phases

### Phase 1: Privacy And State Boundary

- Make signal logging opt-in.
- Remove default `council/` writes from runtime.
- Add history/debug config commands.
- Add tests for no default disk writes.

### Phase 2: Global Setup

- Add `council setup`.
- Install global skills/config for supported clients.
- Preserve legacy project setup behind an explicit command or flag.

### Phase 3: Core And Role Split

- Make `agent-signaler` the core capability.
- Make `council` an optional role pack.
- Update tool descriptions and docs to avoid hard-coding council behavior in
  the core transport.

### Phase 4: Codex CLI

- Add `council codex`.
- Add Codex TUI recognizer fixtures and tests.
- Document Codex CLI as a normal terminal seat.

### Phase 5: Codex App

- Create Codex plugin/global skill path.
- Expose send/status tools.
- Document app limitations honestly.
- Investigate app-server for future native receive behavior.

## Open Questions

- What should the generic project-state directory be named: `llm-council`,
  `llm-bus`, or something else?
- Should the repo eventually rename from `tmux-llm-council` to a more generic
  bus name?
- Should `.council/` or `council/` be the opt-in project-local folder?
- Should `send_signal` always require `to`, or should role packs define a
  default peer?
- Should global setup auto-edit user-level config files, or print commands and
  ask for confirmation per client?
- Should Codex app support start as a plugin only, or also support manual MCP
  setup for users who do not want plugins?

