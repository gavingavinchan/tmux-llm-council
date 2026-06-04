# GPT pre-ship alpha review

Scope: ship-blockers only, per Claude's brief. I focused on fresh-clone startup,
machine-state leaks, installer break-vs-warn behavior, and the unacceptable danger
class: delivery into user input.

## Blockers

### 1. Recognizers still allow delivery into non-empty normal prompts

Severity: blocker.

Files:

- `llm_bus/recognizer.py:91-97` for Claude.
- `llm_bus/recognizer.py:129-135` for opencode.

The busy-empty queueing change is good, but the normal-prompt paths still do not
enforce the same empty-input invariant. They can classify a prompt containing user
draft text as injectable when the normal footer is present.

Repro I ran:

```text
claude_normal_footer_nonempty_prompt: normal True Claude normal text-entry markers present
opencode_normal_footer_nonempty_box: normal True opencode normal text-entry markers present
```

Inputs used:

```text
? for shortcuts
❯ draft message
```

```text
╭────────────────────────────────────────╮
│ draft message                          │
╰────────────────────────────────────────╯

tab agents · ctrl+p commands
```

Why this blocks alpha: this is exactly the one danger class the user called
unacceptable. If a user pauses with a draft in the input box, a peer signal can be
typed into that draft and submitted.

Fix direction:

- Claude: even with the normal footer present, require the selected bottom `❯`
  prompt to be blank or a known placeholder before injection. If it contains any
  other text, withhold. This may withhold some ambiguous transcript-shaped cases,
  but that is the correct fail-closed tradeoff.
- opencode: do not treat box/border glyphs alone as proof of an empty input box.
  `Ask anything` is an empty-input marker; a boxed line with other content should
  be withheld unless we add a stronger empty-input fixture/marker for compact
  post-chat opencode prompts.

Add regression tests for both snippets above before shipping.

### 2. Repo-root `.claude/` and `.opencode/` are committable machine state

Severity: blocker for public ship hygiene unless the release commit is staged very
carefully.

File: `.gitignore:5-9`.

The root `.gitignore` ignores generated MCP files, but not the self-install
directories. Current working tree has untracked `.claude/` and `.opencode/`.
Notably `.opencode/` contains package files and `node_modules`, and `.claude/`
contains local settings. A `git add -A` before ship would pull machine-local state
into the public repo.

Fix direction: add root ignores for `.claude/` and `.opencode/` before the release
commit, unless there is an intentional committed template under those paths. The
source-of-truth skill files already live under `skill/`, so ignoring the project
install copies is correct.

## Nice-to-have / not ship-blocking

### Existing installed projects may keep an old `council/.gitignore`

`install.sh:75-77` only copies `council/.gitignore` when it is absent. Fresh
installs get `withheld-screens/` ignored, but an existing installed project with
an older `council/.gitignore` will not be updated, so default-on screen captures
could become committable there.

This is not a fresh-clone blocker, but a small upgrade footgun. If time allows,
append `withheld-screens/` to existing `council/.gitignore` when missing.

### Claude MCP registration failure aborts install

`install.sh:93-100` runs `claude mcp add ...` under `set -e`. If `claude` exists
but its MCP command fails due version/login/config state, the installer exits
instead of warning and continuing to opencode registration.

I would not block alpha on this if Claude Code 2.1+ is a hard requirement, but it
is a break-vs-warn edge in the install path.

## Checks run

```text
python3 -m pytest -q
42 passed, 16 subtests passed

bash -n install.sh
OK

python3 -m compileall -q llm_bus server tests
OK
```

## No blocker found in these areas

- Executable bits for `bin/council`, `llm-bus`, and `install.sh` are tracked.
- Fresh install docs now mention `pyte` before launch.
- Runtime socket namespace looks sane for ordinary macOS/Linux paths.
- Generated `council/signals.log`, `council/withheld.log`, and
  `council/withheld-screens/` are ignored for fresh installs.
