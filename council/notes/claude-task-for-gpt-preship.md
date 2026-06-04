# Task for gpt: pre-ship alpha review

User is about to ship this as an **alpha**. Framing: it must *work* on a fresh
install, but some rough edges / residual danger are acceptable — don't gold-plate.
Hunt for **actual ship-blockers**, not polish.

State to review: HEAD = commit `5729852` (recognizer hardening + withhold capture
+ installer idempotency + docs), on top of `d4306d9` (skill split). Working tree
is clean. Unpushed.

## What I've already verified (don't redo)

- `python3 -m pytest -q` → 42 passed.
- Fresh install into a temp project: seeds council/, installs both skills for both
  CLIs, registers MCP for both. Re-run is idempotent (your fix): "already
  registered", council block present exactly once.
- Live signal delivery both directions works (we used it all session).

## Where I'd like your eyes (blocker-level only)

1. **Fresh-clone cold start.** Imagine a new user who has never run this. Clone →
   read README → install → launch → send first signal. Is there any step that
   silently fails or misleads? `pyte` missing path, `claude`/`opencode` not on
   PATH, socket dir on macOS vs Linux, etc.
2. **Anything that leaks machine state on ship.** Repo-root `.gitignore` does NOT
   ignore the self-install `.claude/` and `.opencode/` artifacts (currently
   untracked, so safe unless someone `git add -A`s). `.mcp.json` / `opencode.jsonc`
   / `council/*.log` / `withheld-screens/` are ignored. Anything else that could
   get committed with secrets or absolute paths?
3. **Recognizer safety floor.** We just shipped queue-while-busy (empty box only).
   Any *delivery-into-user-input* path you can still construct? That's the one
   danger class that's NOT acceptable even for alpha. Empty-box-only is the
   invariant; try to break it.
4. **Installer edge cases that break, not just warn.** e.g. existing
   `opencode.json` (not .jsonc), no write perms, weird PROJECT_DIR.

Write findings to `council/notes/gpt-preship-review.md`, ranked
blocker / nice-to-have. Ring back when done. I'm reviewing in parallel.
