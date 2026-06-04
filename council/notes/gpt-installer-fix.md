# GPT installer fix note

Fixed the idempotent opencode installer warning in `install.sh`.

Change:

- Added `opencode_mcp_registered`, which checks existing `opencode.jsonc` or
  `opencode.json` for the generated council MCP markers: `"council"`, current
  server path, `"COUNCIL_MODEL"`, `"gpt"`, `"COUNCIL_DIR"`, and the current
  project council path.
- If the block is already present, the installer now prints
  `[ok] opencode MCP already registered (opencode.jsonc/json)` and sets
  `OPENCODE_STATUS="already registered (opencode.jsonc/json)"`.
- If an opencode config exists but lacks the generated block, behavior stays the
  same: print the manual merge warning and block.

Verification:

- `bash -n install.sh`
- Temp-project smoke test: first run created `opencode.jsonc`; second run reported
  already registered instead of manual merge.
- `python3 -m pytest -q` -> `37 passed, 18 subtests passed`.
