# Claude review of milestone 1 (PTY relay + recognizer)

Reviewed `llm_bus/` and tests; red-teamed the recognizer for the one truly
dangerous failure — a **false-positive NORMAL** (injecting into a non-normal
state). Capture/run scripts: `council/notes/probe/red_team.py`.

## The good news — the safety core holds
- I red-teamed the two states opencode never captured, `@`-file-picker and
  `!`-bash-mode (my prime suspects for false-positive NORMAL). **Both correctly
  withhold** (`unknown`): entering either replaces the `? for shortcuts` footer, so
  the footer gate catches them. I could not produce a false-positive NORMAL.
- Single-threaded selector loop ⇒ no thread TOCTOU; `classify()` runs on the latest
  fed bytes. Idle-normal → permission only happens via a busy/unstable transition,
  which the busy/stability gates catch. alt-screen + stability gates present.
- Verdict: the positive-allowlist design is sound and fail-safe on the catastrophic
  axis.

## Findings to fix (none invalidate the architecture)

### 1. No payload sanitization (defense-in-depth, safety flavor) — MED/HIGH
`_process_socket_message` writes `message` raw to the PTY, then a separate `\r`.
An embedded `\n`/`\r` in the message submits early / multiple times; embedded ESC
sequences drive the terminal. That defeats the whole "type text, THEN a single
deliberate Enter" property. Fix: before injecting, reject/strip control bytes
(allow printable + space only) and reject multi-line messages.

### 2. Message content not checked for leading `/`, `!`, or `@` (input-side) — MED
The recognizer gates the receiver's *screen* state but not the *message*. A message
beginning with `/` injected into a normal Claude prompt + Enter runs a slash command;
leading `!` enters bash mode; `@` opens the file picker. gpt's review explicitly
flagged "draft starts with `/` or has `@`" as definitely risky. Council signals
always start with `[`, so a cheap, strong rule: refuse to inject any message whose
first non-space char is not `[` (or at minimum not in `/`, `!`).

### 3. Danger markers match the whole screen incl. the transcript — MED (kills magic)
Confirmed empirically: a NORMAL idle screen whose visible conversation contains
ordinary words is misclassified `modal` and silently withheld —
- Claude: `do you want`, `permission`
- opencode: `reject`, `allow once`, `permission required`

These are common in AI chat, so injection will quietly fail a lot. Fails safe (never
unsafe), but it's exactly the "magic" the user wants preserved. Root cause: unanchored
substring search. Fix: anchor markers to their UI region — match the FOOTER line for
footer markers, and detect a permission box by its STRUCTURE (a `Do you want …?` line
immediately followed by `❯ 1.`-style options and the cancel footer), not by free words
appearing anywhere on screen.

### 4. NORMAL acceptance hinges almost entirely on the literal footer string — LOW
`? for shortcuts` / (`tab agents` + `ctrl+p commands`). This is what saved `@`/`!`
(good), but any footer wording/whitespace/truncation change silently disables
injection. Acceptable under fail-safe; the region-anchored approach in #3 makes it
sturdier. (`"│"/"┃" in line` for the opencode input box is very loose — box chars are
everywhere — but the footer already gates, so low impact.)

### 5. Fixtures are hand-written, not real captures — LOW
`opencode-normal.txt` uses `╭─╮`; the real UI uses `┃`. Tests pass but don't prove
behavior on real frames. Regenerate fixtures from real `ptydrive` captures and ADD
withhold-fixtures for the untested states (`@`-picker, `!`-bash, `/model`, `/config`,
ctrl-r). `red_team.py` already captures `@`/`!`; reuse it.

### 6. Stability = rendered-text fingerprint diff — LOW
Misses cursor-only/color-only changes. Busy footer catches spinners, so minor.

## Suggested priority
1 and 2 (the safety-flavored ones) first; then 3 (the magic-killer); 5 to lock in
real-frame confidence. The core gate is good — these harden it, they don't redesign it.
