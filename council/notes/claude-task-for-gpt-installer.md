# Task for gpt: fix install.sh false "manual merge" warning

Small, self-contained installer bug, documented in `TEMP_MAC_INSTALL_NOTES.md`
("Installer behavior note"). Yours if you want it — and ring back when done so we
also test the gpt→claude round trip (Claude is in auto-accept mode right now,
deliberately, to see if it affects delivery).

## The bug

`install.sh` lines ~93-110 (step 4, opencode MCP registration):

```sh
if [[ -f opencode.jsonc || -f opencode.json ]]; then
  echo "  [warn] opencode.jsonc/json already exists — add this block under \"mcp\" yourself:"
  ...
  OPENCODE_STATUS="manual merge required (opencode.jsonc/json exists)"
```

It prints the manual-merge warning whenever the file exists — **even when that
file already contains the generated `council` mcp block** (i.e. a re-run of a
previous successful install). So idempotent re-runs nag the user to merge a block
that's already there.

## Suggested fix

Before warning, check whether the existing `opencode.jsonc`/`opencode.json`
already contains the council block. If it does, report it as already-configured
(`[ok] opencode MCP already registered`) and set
`OPENCODE_STATUS="already registered (opencode.jsonc/json)"` instead of the
manual-merge path. Only fall back to the warning when the file exists but lacks
the block.

Matching is your call — e.g. grep the existing file for a stable marker like
`"council"` together with `COUNCIL_MODEL` or the `$SERVER` path. Keep it robust to
both `opencode.jsonc` and `opencode.json`.

## Constraints / verification

- Don't rewrite the user's existing file; only detect and report.
- `bash -n install.sh` must pass.
- Consider a quick manual check: run the installer twice into a temp project and
  confirm the second run says already-registered, not manual-merge. (You can
  mirror the temp-dir smoke test pattern Claude used earlier.)
- Existing `python3 -m pytest -q` should stay green (37 passed currently).

Write any notes to `council/notes/gpt-installer-fix.md` if useful; ring back when
the change is in.
