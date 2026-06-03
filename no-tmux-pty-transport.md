# Design Discussion: Dropping tmux for a PTY-Wrapper Transport

Record of a working session between the user, Claude, and gpt (opencode), with
the user as the final authority. gpt's independent write-ups live in
`council/notes/`: `gpt-plan.md`, `gpt-fastinsert.md`, `gpt-cutrestore.md`. This
file is the synthesized record of what we discussed and decided.

This is a design record, not an implementation plan. It captures intent,
decisions, rationale, and open questions to resume from.

## Problem

The user loves exactly one thing tmux enables: the MCP server can inject a typed
message into a peer CLI's prompt, as if the user typed it. That is the whole
appeal.

But tmux's cost is high and unwanted: it is a screen-redrawing multiplexer that
intercepts the mouse. It breaks native click, scroll wheel, and highlight-to-copy
in the terminal. The user also does not want tmux's split panes at all — the OS
window manager handles two separate terminal windows better.

Key realization: this project uses tmux for exactly one operation —
`tmux send-keys` to type into the peer pane (`deliver()` in
`server/send_signal_server.py`). Everything else tmux provides is pure cost. So
the goal is to replace only the injection backend and drop the multiplexer.

## Core Decision: PTY-Wrapper Transport (drop tmux)

Claude and gpt independently converged on the same architecture.

Launch each CLI under a thin local wrapper instead of bare:

```sh
# two ordinary OS terminal windows, no tmux
llm-bus run --handle claude -- claude      # window 1
llm-bus run --handle gpt    -- opencode    # window 2
```

The wrapper:

- allocates a PTY and runs the CLI as its child on the slave side;
- transparently relays bytes both ways (keyboard -> CLI, CLI -> screen), 1:1;
- listens on a per-handle Unix socket for injected messages and writes them to
  the child PTY master, so the CLI sees them as ordinary typed input.

`send_signal` changes in one place: instead of `tmux send-keys`, it writes the
message to the peer's Unix socket. Everything else stays: `signals.log`,
sanitization, the bracket markers, the skill.

### Why this fixes the mouse problem

The wrapper is a thin byte relay, NOT a screen-redrawing multiplexer. The user
stays in a normal terminal window with no panes, so the terminal emulator keeps
native control of scroll wheel, click, and text selection. Mental model: a thin
clear pane of glass over the terminal, versus tmux which is a second set of
furniture in the room.

Caveat (same as running the CLI directly): if the CLI itself turns on mouse
reporting or an alternate screen, the terminal follows that CLI's mode. Not a
tmux-specific regression.

### Alignment with FUTURE_WORK.md

This matches the documented bus direction: handle-based addressing, a neutral
project-local runtime dir, "pure-keystroke/local/filesystem posture," no
daemon/orchestrator. The only twist: with tmux gone, the name `tmux-llm-bus`
becomes inaccurate. Naming is deferred.

## Approaches Ruled Out

- `set -g mouse on`: only a partial fix; hands scroll/click back to tmux but
  breaks native text selection. Already rejected by the user.
- TIOCSTI ioctl ("fake keystrokes into a tty"): disabled on this machine
  (`dev.tty.legacy_tiocsti=0`) and being removed industry-wide. Dead end.
- Other multiplexers (Zellij, screen, dvtm): same category, same mouse cost.
- FIFO as stdin: a TUI needs a real PTY; a plain pipe can't be its controlling
  terminal.
- `/proc/<pid>/fd/0` writes: that's the display direction, not a reliable stdin
  injector.
- Desktop/window automation (xdotool, AppleScript, accessibility APIs): focus-
  sensitive — would leak into whatever window has focus. Rejected as the core
  (see Safety below). Possible opt-in adapters only.
- Terminal remote-control APIs (kitty, WezTerm `send-text`): viable and even
  simpler where available, but terminal-specific. The user is on GNOME Terminal
  (VTE), which has no such API, so this shortcut is unavailable here. Optional
  backends only.

## Settled Decisions

### Detach/reattach: not needed

The one real thing lost vs tmux is surviving a closed terminal window. The user
decided this is unnecessary because Claude Code (`--resume`/`-c`) and opencode
persist sessions; a dead process is recoverable. The only sliver lost is the
in-flight turn. So the wrapper stays minimal (no dtach-like reattach).

### Default delivery: dumb auto-send (no pause heuristic)

The user chose plain, predictable auto-send — identical to today's tmux behavior,
minus the mouse problems. A signal arrives -> it is typed in and submitted.

The user explicitly rejected the "wait for a typing pause" idea, with sharp
reasoning: a pause does not mean the user is done — they may have a half-written
draft sitting in the box and just not be pressing a key. Injecting during a pause
still lands on the draft. The pause check adds complexity and false comfort
without protecting the thing that matters. So: either keep it dead simple, or
solve the draft problem for real. The middle ground is theater.

This means v1 is essentially: swap `tmux send-keys` for a PTY-socket write, keep
everything else. gpt argued for a more cautious default (notify-only); the user
overruled it to keep the magic auto-handoff. The user being the tie-breaker is
the council's core principle ("the user is the convergence point").

### Cut-and-restore: opt-in future, never the silent default

The only thing that genuinely protects a half-written draft is full
cut-and-restore. It stays an opt-in, per-CLI-tested mode for later. Rationale
(gpt's, agreed): a botched restore is worse than the disruption it tries to
prevent — it can destroy the user's in-progress thought.

### Logging first

Every signal appends to `signals.log` before any injection, so nothing is ever
lost even if delivery is skipped or bails.

## ToS / Safety Posture

The wrapper stays on the safe side of the line the project already drew, but this
is an engineering read, not legal advice; ToS change and compliance is the user's
call.

What it does NOT touch: no Anthropic API calls, no OAuth/token reuse, no
transcript scraping, no private interfaces, no `--remote-control`, no network. It
launches the CLI as a normal child and the injected text is ordinary keystroke-
equivalent input — same local posture the README already documents.

Honest gray area: automated input is still automation. Low risk for occasional
local peer-to-peer signals; higher risk if used for unattended prompt loops, rate-
limit evasion, bypassing confirmations, or scaled human-simulation. Cautious
mitigation: a `--no-auto-enter` mode (the wrapper drops text in, the user presses
Enter, so the final action is always a human keystroke).

## Cut-and-Restore Feasibility (the "most ideal solution")

Goal: when a signal arrives while the user has a half-written draft, submit the
signal as its own turn and restore the draft, without disrupting the user.

The four steps:

1. Buffer the user's live keystrokes during the operation — solved. The wrapper
   sits in the input path, holds the user's keys for a few ms, releases after.
   This solves the byte-collision race.
2. Clear the draft from the box — the hard part.
3. Submit the signal (type it + submit key) — CLI-dependent.
4. Restore the draft — only as reliable as step 2.

### The framing that makes it reliable: simple-draft + hard-bail

Claude and gpt converged: cut-and-restore is reliable ONLY for a "simple draft" =
plain text, single line, cursor known at end, nothing fancy since the prompt was
empty. The wrapper can know it is in this state by watching its own input, and
must HARD-BAIL the instant it sees anything else (arrow keys, any control char,
Tab/completion, bracketed paste, history navigation, multiline/newline, mouse,
unknown escape sequences) — falling back to plain auto-send.

In the simple case the mechanics are:

- clear = send N Backspaces (one per codepoint; cursor known at end);
- submit = bracketed-paste the signal, then the submit key;
- restore = retype the known plain string;
- then release the buffered live keystrokes.

There is no universal "clear the box" key. Ctrl-U often clears only to the start;
the kill-ring trick (Ctrl-A, Ctrl-K, ... Ctrl-Y) assumes editor styles these
custom TUIs may not have. Those are per-CLI optimizations, not the foundation.
Restrict to plain ASCII first — emoji/accents/CJK make "N backspaces = N
characters" ambiguous until tested.

### The deep catch: input-only is blind (gpt's correction)

Claude initially said blind operation was fine for the simple case. gpt corrected
this and was right: watching the user's keystrokes can prove "the user typed only
a simple sentence," but it CANNOT prove "the other CLI is actually at a normal
text prompt." A CLI can enter a dangerous state via its OUTPUT side, invisible to
an input-watcher:

- the agent is still busy responding;
- a permission prompt popped up (agent-triggered);
- the user typed `/` and a command menu opened, where Enter selects a command.

In any of those, blind cut-and-restore fires backspaces + signal + Enter into the
wrong state. So pure-blind is demo-grade, not safe-grade.

### The reconciliation: watch output ACTIVITY, not output CONTENT

A crucial distinction that respects the project's no-screen-parsing non-goal:

- Reading output CONTENT (parsing for prompt markers, scraping the TUI) —
  fragile, version-breaking, forbidden.
- Noticing output ACTIVITY (did the CLI print anything since the draft started?)
  — cheap, content-agnostic, version-proof.

Gate rule: if the CLI has been silent since its prompt settled AND the user typed
only a simple sentence -> high confidence it is a stable idle text prompt, safe to
attempt. If ANY output appeared (response, permission box, menu redraw) -> bail.
The wrapper need not understand what was printed, only that something was.

### Verdict

Cut-and-restore IS possible and can be made genuinely safe — not just best-effort
— if it combines: (1) simple-draft + hard-bail on the input side, (2) a minimal
output-ACTIVITY gate (not content parsing), and (3) empirically verified behavior
on Claude Code and opencode specifically. Pure-blind is demo-only. It is NOT
achievable as a universal, always-correct, CLI-agnostic feature without either
screen-reading or a cooperative API from the CLI (neither exposes a "stash draft /
submit a turn" API today).

## Probe Results (2026-06-02; Claude Code v2.1.160, opencode 1.15.13)

Ran live probes against throwaway instances of both CLIs, driven by
`tmux send-keys` + `tmux capture-pane` (the council panes were left untouched).
Results are consistent across BOTH CLIs and upgrade the verdict from "plausible"
to "feasible for the simple case on these two CLIs":

- CLEAR — `Ctrl-U` clears the entire input box in ONE keystroke (cursor-at-end)
  in both Claude Code and opencode. This is better than N-backspaces because it
  sidesteps the unicode codepoint/grapheme counting problem entirely for the clear
  step. (Backspace-count also worked in Claude Code: one Backspace deleted one
  grapheme, including a simple emoji `😀`. ZWJ/combining sequences remain untested,
  but Ctrl-U makes that moot for clearing.)
- SUBMIT — plain Enter submits a single-line message in both CLIs (message moves
  up as a sent turn, a fresh empty prompt appears, a working-state marker shows:
  `esc to interrupt` / `esc interrupt`).
- SLASH MENU — typing a single `/` (NO Enter) immediately opens a command menu in
  both CLIs, where Enter would SELECT a command, not submit text. This empirically
  confirms an input-only wrapper is blind to a dangerous mode change. CRUCIALLY,
  the menu is drawn via OUTPUT — so the output-ACTIVITY gate catches it generically.
  This is direct evidence the activity gate is both necessary and effective.
- HISTORY (`↑`) — in an empty Claude Code box, `↑` recalled a previous prompt from
  the per-project shared history (it pulled an unrelated earlier message, not
  anything typed this session). This is concrete proof that "replay recorded
  keystrokes" is unsafe — replaying an `↑` later recalls whatever history holds at
  replay time — which justifies the hard-bail on arrow keys.
- BUSY STATE — both CLIs show a distinct working-state marker while responding and
  keep the input box usable. Crucially, both have a built-in input QUEUE: a message
  sent while the agent is responding is held and submitted as the next turn (see
  next section).

Net: for the simple-draft case on Claude Code and opencode specifically,
cut-and-restore reduces to: Ctrl-U to clear, bracketed-paste + Enter to submit the
signal, retype the recorded simple text to restore, hard-bail on anything
non-simple (arrows/paste/multiline/control), and an output-activity gate to avoid
firing into a menu/busy/permission state. The probes validate every step of that
chain. Still untested and worth confirming before shipping: permission-prompt
behavior, multiline submit chord (only to confirm bail triggers first), and
ZWJ/combining-character handling if backspace-counting is ever used instead of
Ctrl-U.

## Built-in Queueing Removes the "Wait for Idle" Problem

Both Claude Code and opencode already have a message-queue function: a message
sent while the agent is mid-response is held and submitted as the next turn, not
lost or garbled. The user pointed this out, and it materially simplifies the
design:

- There is NO need to wait for an idle prompt or to detect a "busy" state before
  sending. Fire the signal whenever; if the peer is working, its own queue catches
  it. A signal is never lost to a busy state.
- The dumb auto-send default is therefore safer than first described: idle ->
  submits now; busy -> cleanly queued behind the current turn.
- Cut-and-restore also benefits: clear -> submit signal -> restore draft works
  whether the peer is idle or busy, because the submitted signal simply queues.

What queueing does NOT cover: modal decision states, specifically a permission
prompt (or an open `/` command menu), where Enter means approve/select rather than
send. Those are not "busy generating" states and do not queue.

Consequence for the design:

- The output-ACTIVITY gate is no longer needed to avoid the busy state.
- Its only residual job is detecting a permission/menu state. The dumb default
  accepts that rare case as a wart (same as today's tmux version). The gate can be
  kept as an optional guard for the opt-in cut-and-restore mode only.

Updated state-by-state picture when a signal arrives:

| Recipient state        | Handled by                                      |
| ---------------------- | ----------------------------------------------- |
| Idle, empty prompt     | submits immediately                             |
| Busy / responding      | built-in queue (no waiting needed)              |
| User has a draft        | cut-and-restore (opt-in); dumb default accepts  |
| Permission prompt/menu | MUST detect + suppress Enter; log only (never auto-answer) |

## CRITICAL: Permission Prompts Must Never Be Auto-Answered

Hard rule (user directive): a permission decision must ALWAYS be left to the user.
A signal must never be able to approve or deny a tool the peer agent asked to run.

Probed live (Claude Code, harmless pending Write to `/tmp`). Result, in order:

- A permission prompt does NOT queue input (unlike the busy/responding state).
- Injected TEXT is ignored by the dialog — not echoed, not queued, harmless.
- The trailing ENTER selects the highlighted default option (`1. Yes`) and
  APPROVED the write — the file was created.

So a blind auto-send (text + Enter) landing while a permission prompt is showing
will auto-approve whatever the agent requested. This is the same wart documented
in today's tmux README, but the user now requires it FIXED, not merely accepted.

Consequence for the design — this is a real tension with two earlier decisions:

- "Dumb auto-send, fire anytime" (the chosen default) and "built-in queue removes
  waiting" both assumed firing is always safe. Permission prompts break that
  assumption: they do not queue, and Enter approves.
- To honor "permission always left to the user," the wrapper MUST detect the
  permission/modal state and SUPPRESS the auto-Enter there (log only, leave the
  prompt for the user). This guard is mandatory, not optional.

Detecting that state needs a minimal bit of output awareness — a narrow,
fail-safe check for the permission dialog. That is a deliberate, safety-justified
exception to the "no output parsing" non-goal: safety wins over purity here.
Keep it narrow (only the permission/modal case) and fail safe (if unsure, do not
press Enter). The activity gate alone is insufficient: it cannot distinguish
"busy" (safe — queues) from "permission prompt" (unsafe — Enter approves).

Silver lining from the probe: since injected text without Enter is harmless during
a permission prompt, suppressing only the Enter (or logging only) is enough — the
signal is never lost because it is always in `signals.log`.

### Fragility is cheap; failure DIRECTION is what matters (user point)

The user noted that matcher fragility is not the main worry: this is an open-source
project, so a wording change is a trivial community/LLM fix, not a maintenance
burden the user must carry. That removes the main reason to avoid output parsing
(and means: use the cheap string-matcher, skip a heavyweight terminal-screen model
like pyte).

But fragility reframes into the real requirement: which way the matcher FAILS.

- A blocklist ("press Enter UNLESS a permission dialog is detected") fails
  DANGEROUSLY: if the dialog wording changes, the matcher sees nothing it knows ->
  concludes "no prompt" -> presses Enter -> silently auto-approves again. The very
  hole we are closing reopens, unnoticed, until something wrong gets approved.
- Therefore invert to an ALLOWLIST of known-SAFE states: press Enter only when the
  wrapper positively recognizes a safe state:
  - idle prompt (signature: the `❯` box / `? for shortcuts` status line), or
  - busy/responding (signature: `esc to interrupt`) — safe because it queues.
  Anything NOT positively recognized (permission prompt, picker, an unseen future
  modal, or a rotted signature) -> withhold Enter, log only.

This fails safe in every direction: permission/idle/busy wording changes or a brand
new modal all resolve to "withhold + log" (annoying, not dangerous). The trade,
accepted given the hard permission rule: when the matcher is unsure, the user loses
auto-send (signal still in `signals.log`) rather than risking auto-approval. It
still fires immediately for the two common cases (idle and busy); it does not
reintroduce waiting.

### Refined to the simplest correct framing (user)

The user sharpened this further, and it is the right reduction: the AUTOMATIC ENTER
is the only thing that can ever be dangerous. Text injection is always harmless
(proven: ignored by the permission prompt, just filters a menu, just sits in an
idle box). So the entire safety problem is one question at one moment: "is it safe
to press Enter right now?" Idle/busy detection is therefore unnecessary — Enter is
safe in both. We only need to recognize the DANGEROUS states before pressing Enter.

The user named the two important ones: the `/` command menu and permission mode.
Addition (Claude): these are two members of ONE family — any modal where Enter
COMMITS A SELECTION. The family also includes file/`@` pickers, the model picker,
`/config` panels, and autocomplete popups. Rather than maintain a per-dialog list,
match the one SHARED SHAPE they have: a list of selectable options with a
highlighted `❯` cursor and an `Esc to cancel` / `esc` footer. One structural check
covers the whole family and any new modal a future CLI version adds.

Safety floor from the user's reduction: because Enter is the sole danger, "when
unsure, do not press Enter — log only" is always safe, and a no-auto-Enter mode is
the trivially-100%-safe extreme. Auto-Enter is just an optimization on top of that
floor.

Net rule: inject text always (harmless); press Enter UNLESS the screen currently
shows a selection-style modal (permission / menu / picker) — and when uncertain,
withhold Enter and log.

### Captured selection-modal signatures (live, 2026-06-02)

Claude Code:
- `/` command menu: input line shows `❯ /`; a vertical list of `/<command>
  <description>` rows renders above the input (e.g. `/init  Initialize a new
  CLAUDE.md ...`).
- Permission prompt: `Do you want to <action>?` + vertical numbered options
  `❯ 1. Yes` / `2. Yes, allow ...` / `3. No`, footer `Esc to cancel · Tab to amend`.
  Enter selects the highlighted option (proven: it created the file).

opencode:
- `/` command menu: vertical list `/agents  Switch agent`, `/connect  Connect
  provider`, ...
- Permission prompt: `△ Permission required` + horizontal options `Allow once
  Allow always   Reject`, footer `⇆ select  enter confirm`. The footer literally
  says Enter confirms the selected option, so a blind Enter approves here too.

Note the per-CLI shape differs (Claude: vertical numbered + `Esc to cancel`;
opencode: horizontal + `enter confirm`), so the matcher is a small per-CLI profile,
not one universal regex.

### Key narrowing: most menus are INPUT-detectable; only permission needs output

Which danger states are triggered by the USER's own input vs by the AGENT:

- `/` command menu, `@` file picker, autocomplete: opened by what the user TYPED.
  The wrapper already knows this from its own input model — e.g. "current draft
  starts with `/`" or "contains `@`". No output parsing needed; treat as
  do-not-Enter from the input side (and c&r must also bail on these).
- Permission prompt (and other agent-initiated modals like a model picker): opened
  by the AGENT, invisible to an input-only view. This is the irreducible case that
  genuinely needs the narrow output check.

So the "exception to no-output-parsing" shrinks to essentially one thing: detecting
the agent-initiated permission prompt. Everything menu/picker-shaped that the user
opened is catchable from the input model. That is about as small as the output-
parsing footprint can get.

## Safety Property: Injection Is Focus-Independent

Injected input (signal, backspaces, restore) is written into the target CLI's own
private PTY pipe — the channel the wrapper created when it launched that CLI. It
is addressed to that one process and physically cannot land anywhere else. It is
NOT an OS-wide synthetic keypress.

Consequence: if the user clicks over to Chrome (or any other window), injected
input still goes only to the CLI, never to Chrome. The "oops it hit the wrong
window" failure mode of desktop-automation tools (xdotool/AppleScript, which DO
follow focus) is structurally impossible here. The user's own physical typing
still follows focus normally — that is unchanged. The wrapper can even do its
cut-and-restore dance while the user is looking at another window; it all happens
inside the CLI's private pipe.

## Open Questions / Next Steps

The remaining unknowns are all facts about how Claude Code and opencode behave.
Proposed empirical probe matrix (run against throwaway instances, leaving the
council panes untouched):

- Clear: type a known ASCII draft, send N Backspaces, snapshot screen — is the box
  truly empty? Which backspace byte does the CLI expect (`\x7f` vs `\b`)?
- Submit: does plain Enter submit a single-line draft (vs insert a newline)? Does
  a bracketed-paste signal + Enter submit exactly one turn? Are bracket markers
  passed through untransformed?
- Restore: type draft, clear, submit a signal, retype draft — does the result
  match exactly (incl. spaces, punctuation, quotes, long-enough-to-wrap text)?
- Busy/modal: send input while the agent is responding, at a permission prompt, in
  a slash-command menu / picker — does the activity gate reject each?
- Unicode: wide CJK, emoji, combining marks, ZWJ sequences — does one Backspace
  delete one codepoint, grapheme, or cell? (Restrict to ASCII until these pass.)
- Hard-bail: confirm the wrapper bails after arrows, Tab, paste, history, cursor
  movement, multiline, unknown escapes, mouse input.

Other deferred items:

- Confirm the rename (tmux is gone, so `tmux-llm-bus` is inaccurate).
- Per-handle socket + `handles.json`; replace `council/panes/*.pane`.
- Optional token in each handle record + `0700` runtime dir.
- Migrate `install.sh` (drop tmux requirement; print two-window launch) and docs.
- Tests with fake child processes (no real Claude/opencode needed) for
  sanitization, registration, JSON-RPC, and end-to-end injection.

## Round 4: gpt Critical Review + SESSION HANDOFF (2026-06-02)

This is the live edge to resume from. A fresh session can start here. (gpt's full
review is in the untracked `council/notes/gpt-review.md`; its substance is captured
below so it is not needed.)

### gpt broke the central safety claim — Claude agrees

The claim "the automatic ENTER is the only dangerous action; injected TEXT without
Enter is always harmless" is NOT proven and is likely false in some states.
gpt's argument (sound): text bytes ARE keystrokes, and many TUI states bind plain
printable keys to immediate actions — y/n prompts that fire on `y`, numbered menus
where `3` selects, vim-like modes, pagers (`q`/`d`/etc.). The earlier probe only
showed that a full bracketed string was ignored by Claude's permission prompt — and
that test string contained NO digits. We never isolated a lone `1`/`3`/`y`, and a
REAL council signal header carries a digit-bearing timestamp. So an injected signal
could, in principle, select a permission option just by being typed, before any
Enter.

gpt's other points (agreed):
- Input-side menu detection (draft starts with `/` or has `@`) is a "definitely
  risky" BAIL trigger, not a proof of safety. It can say "risky," never "safe."
- The "only the agent-initiated permission prompt needs an output check" narrowing
  is too optimistic. The real danger class is "NOT currently in ordinary text-entry
  mode" (pagers, model/config/file pickers, update/login prompts, alt-screen,
  embedded editors). Permission prompts are just the highest-impact member.
- Fail-safe direction: a blocklist of danger-states fails DANGEROUS (a wording/UI
  change or a new modal is missed -> text+Enter injected). An allowlist of known
  SAFE states fails safe (unrecognized -> withhold, log only; lose magic, not
  safety). Given the hard "permission always to the user" rule, gpt recommends the
  allowlist. Verdict: accept the PTY architecture; reject the current safety claim.

### THE OPEN DECISION (user is the final authority; unresolved)

A genuine fork between the user's stated preference and gpt's (+Claude's) safety
analysis:

- User's preference so far: dumb auto-send default; "don't bother detecting
  idle/busy"; just detect `/menu` + permission. Simple, preserves the magic.
- Safety analysis: that is best-effort, NOT a guarantee of the user's own hard rule,
  UNLESS the two target CLIs empirically ignore ALL non-Enter input in modal states.
  The sound guarantee is the allowlist-safe-state gate: inject (text and/or Enter)
  ONLY when positively recognized as a safe text-entry or busy/queue state;
  otherwise log only.

Reconciliation worth proposing to the user: the allowlist is less magic-killing
than it sounds — idle and busy ARE the safe states and cover ~99% of use, so the
allowlist keeps the magic in the common case and only withholds in the rare modal
(dangerous) case. It withholds exactly when it would be unsafe not to.

### NEXT ACTION: the decisive lone-key probe (was about to run)

Run gpt's lone-key matrix to learn whether text is actually dangerous on the two
target CLIs. Method: throwaway CLI, harmless pending action (Write to /tmp), then at
the permission prompt send ISOLATED keystrokes and read the screen. Use the SAFE
option to avoid approving anything — for Claude test a lone `3` (No), NOT `1`.

- Claude permission prompt: does a lone `3` immediately deny / move selection with
  NO Enter? If yes -> lone digits act -> a signal containing `1` could approve ->
  text is NOT harmless -> allowlist gate is required. If nothing happens -> retest
  with a lone `y`/letter and a no-digit string to build confidence text is ignored.
- opencode permission prompt (`Allow once / Allow always / Reject`, footer
  `enter confirm`): send lone first-letters / arrows; does anything select without
  Enter?
- `/` menu and `@` picker: does injected text only filter, or can it auto-select?
- Busy: send a full signal without Enter — queued as next message, or draft?

Outcome -> decision: if the probes show these specific CLIs ignore all non-Enter
input in modals, the user's simpler design is acceptable FOR THESE TESTED VERSIONS
with an honest doc caveat (not a universal guarantee). If they show text acts,
adopt the allowlist-safe-state gate.

### Status of artifacts
- Committed (main): `no-tmux-pty-transport.md` (this file) up through Round 3 +
  signatures; this Round-4 handoff to be committed next.
- Untracked: `council/notes/gpt-plan.md`, `gpt-fastinsert.md`, `gpt-cutrestore.md`,
  `gpt-review.md` (gpt's raw independent write-ups).
- No prototype code written yet. Architecture agreed: thin PTY-relay wrapper
  (`llm-bus run --handle X -- <cmd>`) + per-handle Unix socket; `send_signal`
  writes to the peer socket instead of `tmux send-keys`.

## Round 5: Lone-key probe RESULTS — the safety claim is broken (2026-06-03)

Ran the decisive probe (harness: `council/notes/probe/ptydrive.py`, a pyte-backed
PTY driver; per-CLI scripts alongside). Both target CLIs at the doc's tested
versions (Claude Code v2.1.160, opencode 1.15.13). Method: spawn the real CLI in a
PTY, drive to a modal, send ISOLATED keystrokes (NO Enter), render the screen after
each. Pending action was always a harmless `/tmp` write; only ever sent safe keys
(arrows, ESC, and the No/Reject option — never the approve digit, never a bare Enter
at a permission prompt).

### Results matrix (lone printable key, NO Enter sent)
| State (CLI) | Behavior of a lone key | Verdict |
|---|---|---|
| Claude **trust** dialog | digits **inert**; arrows move ❯ highlight (Enter still needed) | text safe here |
| Claude **permission** prompt | lone `3` **EXECUTED IMMEDIATELY** → "User rejected write", prompt gone, no Enter | **text is DANGEROUS** |
| Claude **`/` menu** | typing only **filters** the list; Enter required to run | text safe; `/`-draft + auto-Enter would run a cmd |
| opencode **permission** prompt | lone `r` **inert** (still showing, file not created); footer `⇆ select · enter confirm` → move-highlight(color)+Enter | text safe-ish; danger is auto-Enter confirming default "Allow once" |

### The finding (decisive)
The claim "injected TEXT without Enter is always harmless" is **FALSE on Claude
Code's permission prompt**: number keys are single-key execute. A real council
signal header carries a digit-bearing timestamp; if a `1` lands while Claude's
permission prompt is showing, it **approves immediately** — before any auto-Enter,
and before any post-injection detection could react. gpt was right.

Two consequences for the design:
1. Detection that runs *after* writing bytes is too late. The state must be
   recognized as safe BEFORE a single byte is written.
2. opencode is more forgiving (no single-key execute) but still needs the auto-Enter
   withheld in modal states, or it confirms the default-highlighted "Allow once".

### Decision implied by the data
The user's simpler "dumb auto-send + only detect `/menu`+permission" design cannot
guarantee the hard rule "permission always to the user" on Claude Code — the danger
is the text itself, not just the Enter. The **allowlist-safe-state gate** (inject
only when positively recognized as idle text-entry or busy/queue; else log only) is
required. Reconciliation stands: idle+busy are the safe states and cover ~99% of
use, so the allowlist keeps the magic in the common case and withholds exactly in
the rare modal case where not withholding would be unsafe. **Awaiting user's final
call** (see memory note).

### Artifacts
- `council/notes/probe/` (untracked): `ptydrive.py` + `probe_trust.py`,
  `probe_perm.py`, `probe_opencode.py`, `probe_slash.py`, explorers. Re-runnable.
