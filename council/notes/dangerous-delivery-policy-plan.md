# Dangerous Delivery Policy Plan

## User Intent

Verbatim user prompt that this plan is responding to:

> Okay, so read through the docs about future work on what work, which direction we should change this. Okay, we've written quite a lot of thought and team files about the direction this is going. Okay, read those first, figure out what's going on. Git history might also be a friend. I don't know. Okay, whatever. The main point I want to change is this. Right now, it's not usable because the safety features are way too strict and way too unreliable. So right now, it's trying to fail-safe everything. Like it's, it's just stopping everything. So it's not usable right now. We will change this in a very dangerous way, but we'll just do it. Okay. It's that make it so that if it does not, if it's not able to positively detect that it, that Claude or whatever open code is in it, unsafe mode, if it's inconclusive, it should just write the command. Like, like send the message. Right now it's that if only if we can positively identify that it's safe, then we send the message. We're not able to do this reliably right now, and therefore the tool isn't usable. I want to make this tool usable, even though we might end up in some dangerous situation. It's not that dangerous anyways, but whatever. Okay. We, we should try that first. Plan it accordingly. Don't execute right now. I want to see what you think.

My interpretation:

- The current fail-closed allowlist recognizer is making the tool unusable in practice.
- The user's priority for this next change is usability over the previous safety guarantee.
- The desired policy inversion is:
  - Old rule: send only when the wrapper positively recognizes a known-safe state.
  - New rule: withhold only when the wrapper positively recognizes a known-unsafe state.
  - If the screen state is unknown, inconclusive, unstable, unsupported, or otherwise not positively unsafe, send the signal anyway.
- This is intentionally dangerous. The risk is accepted for now because the current behavior blocks too many real signals.
- This should be tried first as a pragmatic product direction, not overdesigned into a new safety framework.

## Context Read

Relevant docs and history:

- `FUTURE_WORK.md` points toward a simpler local bus: pure keystroke delivery, minimal workflow semantics, clear documentation of risk, and no screen parsing by default.
- `no-tmux-pty-transport.md` records the safety debate. It eventually landed on a fail-closed allowlist because the lone-key probes showed Claude permission prompts can execute printable digits without Enter.
- Git history confirms that sequence:
  - `6534dd0` introduced the no-tmux PTY wrapper and recognizer.
  - `cfdcf9c` recorded lone-key probe results that broke the "text is harmless" claim.
  - `9bb1826` and `5729852` hardened the recognizer and delivery behavior.
- Current `README.md`, `INSTALLATION.md`, `skill/agent-signaler/SKILL.md`, and `.agents/skills/agent-signaler/SKILL.md` all still describe the old fail-closed contract.

## Current Behavior

The key delivery gate is in `llm_bus/cli.py`:

```python
state = _classify_after_stability(master_fd, recognizer)
if not state.injectable:
    _append_withheld(handle, state, message, recognizer.text())
    return f"withheld for {handle} -- {state.reason}"

os.write(master_fd, message.encode())
if request.get("enter", True):
    time.sleep(0.05)
    os.write(master_fd, b"\r")
```

That means any state classified as `unknown`, `unstable`, `busy`, `modal`, `codex unsupported`, or otherwise non-injectable is withheld.

The recognizer currently uses `injectable=True` only for positively recognized safe text-entry or queue states. Everything else is treated as not injectable.

## Proposed New Policy

Change the screen-state policy from an allowlist to a blocklist:

- Still withhold when the wrapper positively detects a modal/selection/permission state.
- Send when the state is unknown or inconclusive.
- Send when the profile is unsupported or uncalibrated, including Codex.
- Send when the screen is unstable after the short wait.
- Send when the recognizer says `busy` or cannot validate an empty queue prompt.
- Keep returning a clear status explaining whether delivery happened under a positive safe classification or a permissive/inconclusive classification.

The practical policy should be:

```text
If message payload is locally invalid, withhold.
Else classify screen briefly.
If screen is positively unsafe/modal, withhold.
Else send message text and Enter.
```

## Positive Unsafe States

For the first implementation, "positively unsafe" should mean states the recognizer can confidently identify as modal or selection-like:

- Claude modal footer markers:
  - `Esc to cancel`
  - `enter to confirm`
  - `Tab to amend`
- Claude selection/menu prompt markers:
  - bottom prompt starts with `❯ 1.`
  - bottom prompt starts with `❯ /`
- opencode permission markers:
  - `enter confirm`
  - `permission required`
- opencode slash menu marker:
  - command list rows like `/agents  Switch agent`

Everything else is not "safe"; it is just "not positively unsafe", and therefore deliverable under the new product decision.

## Implementation Plan

1. Add a small delivery decision helper in `llm_bus/cli.py`.

   Suggested shape:

   ```python
   def _should_withhold_for_screen(state):
       return state.state == "modal"
   ```

   Or, if we want room for future named states:

   ```python
   POSITIVELY_UNSAFE_STATES = {"modal"}

   def _screen_delivery_allowed(state):
       return state.state not in POSITIVELY_UNSAFE_STATES
   ```

2. Change `_process_socket_message`.

   Replace:

   ```python
   if not state.injectable:
   ```

   with:

   ```python
   if _should_withhold_for_screen(state):
   ```

   Then deliver for `unknown`, `unstable`, `busy`, and non-injectable-but-not-modal states.

3. Adjust the delivered status string.

   Keep current positive-safe status when `state.injectable` is true. For permissive delivery, return something explicit like:

   ```text
   delivered to gpt via llm-bus (permissive delivery: opencode normal footer not in bottom region)
   ```

   This makes the new danger visible without blocking the workflow.

4. Keep message payload validation for the first pass.

   Current `_unsafe_message_reason` rejects:

   - multiline messages
   - control characters
   - messages whose first non-space character is `/`, `!`, or `@`

   This plan does not relax that yet because the user's stated request was specifically about inconclusive screen-state safety. If Claude thinks this contradicts the user's intent, call it out. A second, more aggressive change could relax this too.

5. Leave recognizer classification mostly intact.

   Do not rewrite the recognizer into a new safety system. Its useful job becomes narrower:

   - detect known modal/permission/menu states
   - provide explanatory reasons for status/debug logs
   - no longer decide the general "safe to inject" policy by itself

6. Update tests.

   Required test changes:

   - Rename or replace `test_run_withholds_when_not_normal`.
   - Add a fake CLI mode for `unknown` output, such as text with no Claude prompt/footer.
   - Assert that unknown/inconclusive output now receives the message.
   - Keep a permission/modal test asserting no message is written.
   - Add unit tests around the new helper:
     - `Classification("modal", False, "...")` withholds.
     - `Classification("unknown", False, "...")` delivers.
     - `Classification("unstable", False, "...")` delivers.
     - `Classification("busy", False, "...")` delivers.
     - `Classification("normal", True, "...")` delivers.
   - Update `test_codex_profile_is_fail_closed_until_fixtures_exist`, because Codex's `unknown` classification should no longer block delivery at the CLI policy layer. The recognizer can still classify Codex as unknown; delivery policy should send anyway.

7. Update docs and skills.

   Required files:

   - `README.md`
   - `INSTALLATION.md`
   - `skill/agent-signaler/SKILL.md`
   - `.agents/skills/agent-signaler/SKILL.md`
   - Possibly `council/COUNCIL.md`

   Replace the old promise:

   ```text
   Signals are injected only when the wrapper positively recognizes a safe state.
   ```

   With the new promise:

   ```text
   Signals are withheld only when the wrapper positively recognizes a known unsafe modal/selection state. Unknown or inconclusive states are delivered for usability.
   ```

   The docs must be honest that this can type into drafts, pagers, editors, prompts, and future unknown UI states.

8. Add a short historical note.

   In `no-tmux-pty-transport.md` or a new note, record that the project is deliberately relaxing the previous allowlist because the fail-closed recognizer made the tool unusable.

## Risk Statement

This change knowingly weakens the safety property discovered during the lone-key probe.

Known risks:

- Claude permission prompts can execute printable digits without Enter. If the modal detector misses a permission prompt, a signal containing digits could approve or deny something before Enter.
- opencode permission prompts may confirm the default option if Enter is sent and the modal detector misses it.
- Unknown pagers, editors, login prompts, update prompts, model pickers, file pickers, or future TUI states may receive signal text plus Enter.
- A user's parked draft can be combined with a signal and submitted.
- Unsupported profiles such as Codex will receive injected signals without calibrated screen safety.

The user is intentionally accepting these risks for now because the existing fail-closed behavior is too unreliable to use.

## Open Questions For Claude Opus Review

1. Should `busy` with a non-empty prompt count as positively unsafe, or merely inconclusive? My reading of the user's request says inconclusive should deliver.
2. Should the message payload guard for leading `/`, `!`, and `@` remain, or is that also part of the safety system the user wants relaxed?
3. Should the status string say `delivered` for permissive/inconclusive sends, or use a distinct status like `delivered-risky`? I lean `delivered` to preserve tool usability, with the risk in parentheses.
4. Should docs call this the new default outright, or frame it as an alpha-dangerous policy chosen because the old recognizer was unusable?

## Recommended First Patch

Make the smallest possible behavior change:

- Keep recognizer code intact.
- Add a helper in `llm_bus/cli.py` that only withholds `state.state == "modal"`.
- Change `_process_socket_message` to use that helper instead of `not state.injectable`.
- Update tests and docs to match.

This directly implements the user's requested inversion without turning the patch into a broader architecture migration.

---

## Claude Opus Review

I read the plan and verified it against the current code (`llm_bus/cli.py`, `llm_bus/recognizer.py`). The plan's reading is accurate, and the recommended first patch is the right shape. I agree with the inversion. But there is one real correctness gap the plan misses, plus answers to the open questions.

### Verified facts

- `_process_socket_message` gates on `if not state.injectable:` (cli.py:226). Correct.
- All four "positively unsafe" states the plan lists collapse to `state.state == "modal"` in the recognizer: Claude modal footer (recognizer.py:77), Claude selection/menu (86), opencode permission (121), opencode slash menu (130). So `_should_withhold_for_screen(state): return state.state == "modal"` does cover the full list. The single-state helper is sound — no need to enumerate.
- The payload guard (`_unsafe_message_reason`, cli.py:262) rejects control chars and leading `/`, `!`, `@`. Independent of screen state.

### The gap the plan misses: the modal-render race (must fix, not optional)

This is the one thing I'd block on. `_classify_after_stability` (cli.py:237) only spins its wait loop **while `state.state == "unstable"`** (line 241). If the very first `classify()` returns `unknown`, the loop body never runs and we return immediately.

Under the old fail-closed policy that was harmless: `unknown` → withheld. Under the new fail-open policy, `unknown` → **delivered**. But `unknown` is exactly the classification you get during the first paint frame of a modal, before the footer markers land in the bottom region (see recognizer.py:83 "no Claude prompt marker present" and :98 "normal footer not in bottom region"). So the inversion converts the previously-safe transient `unknown` into a live race against the modal's render — precisely the dangerous case (digits hitting a permission prompt) that motivated the allowlist in the first place.

The plan's "send when unstable" / "send when unknown" is therefore too eager as written. Required addition to the smallest patch:

- Before permissively delivering on any **non-positively-safe** state (`unknown`, `busy`, `unstable`), spend a short confirm-wait (~150–250ms, reuse `semantic_wait`) re-sampling the screen, and deliver only if it never resolves to `modal` in that window. Concretely: make the wait loop run for `unknown` too, not just `unstable`, and keep its existing early-return on `modal`.

This keeps the tool usable (a positively-safe `normal` state still delivers immediately via the existing fast path) while closing the worst race. It costs at most a few hundred ms on genuinely-unknown screens, which are now the deliver path anyway.

### Answers to the open questions

1. **`busy` with non-empty prompt → deliver.** Agree, inconclusive. On Claude/opencode a busy non-empty prompt means text gets queued rather than executed, so it's among the safer permissive cases. Deliver (after the confirm-wait above).
2. **Keep the `/!@` + control-char payload guard.** Yes, keep it unchanged. The user's complaint was specifically about *screen-state* inconclusiveness, not payload shape. This guard is deterministic, payload-local, cheap, and blocks the genuinely dangerous injections (slash commands, bash `!`, `@` mentions). Relaxing it is a separate decision and should not ride along with this change.
3. **Status string.** Keep the `delivered` prefix (so existing greps/tests that key on it still pass) but make the permissive path machine-greppable — include the literal token `permissive`, e.g. `delivered to gpt via llm-bus (permissive: <reason>)`. I'd avoid a separate `delivered-risky` verb since it risks breaking status parsing, but the word must be present, not just implied.
4. **Framing.** Frame it explicitly as an alpha/dangerous default chosen because the fail-closed recognizer was unusable — not as a silently-better default. The docs honesty in step 7 is right; keep that tone.

### One addition beyond the plan: audit the permissive sends

The plan logs *withholds* (`_append_withheld`, behind `debug_withhold_enabled()`) but adds no symmetric record of *permissive deliveries*. For an intentionally-dangerous mode, the deliveries are the thing you'll want to inspect after something goes wrong. Add an optional permissive-delivery log behind the same debug flag (or reuse the withheld log with a `delivered-permissive` marker). Low effort, high diagnostic value.

### Escape hatch (recommended, matches recent repo direction)

`a5e8f6f` just made signal persistence opt-in. In the same spirit, gate the *strict* old behavior behind an env toggle (e.g. `LLM_BUS_STRICT=1` restores fail-closed) while making permissive the default. Cheap insurance, lets anyone who hits a bad outcome flip back without a code change, and doesn't compromise the user's "make it usable now" goal.

### Net

Approve the inversion and the minimal-patch approach. Two changes I'd treat as required rather than optional: (1) extend the stability/confirm-wait to cover `unknown` so permissive delivery can't race a rendering modal, and (2) make permissive sends greppable in the status string. The strict-mode env toggle and permissive-delivery logging are strong nice-to-haves. Everything else in the plan I'd ship as written.

### Resolution after review discussion (user decisions)

- **Modal-render race — withdrawn.** The mid-render case is already covered: an actively-repainting screen classifies as `unstable`, and `_classify_after_stability` already waits out `unstable` and early-returns on `modal`. The remaining risk is a *stable* prompt the recognizer doesn't recognize (→ `unknown` → delivered), which no confirm-wait can fix and which the Risk Statement already accepts. No extra screen-wait needed. Do **not** add the `unknown` confirm-wait.
- **Permissive-delivery logging — accepted, opt-in only.** Reuse the existing `debug_withhold_enabled()` flag (off by default, for privacy). When on, log both withholds and permissive sends. No new toggle, no new privacy surface.
- **Strict-mode toggle — declined for now.** Old fail-closed behavior is too broken to keep as a switchable option. Permissive becomes the unconditional default. Revisit later if wanted.
- **Status string (greppable `permissive` token) — still recommended**, unaffected by the above.
