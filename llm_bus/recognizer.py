"""Terminal screen recognizer for llm-bus delivery decisions.

The recognizer's classification remains conservative: only positively recognized
normal text-entry screens are marked injectable. The CLI delivery policy may
still choose to deliver non-modal, non-injectable states permissively.

Two design notes worth keeping in mind:

* We do NOT veto on the alternate-screen buffer. Full-screen TUIs (opencode, and many
  others) live in the alt-screen for their entire lifetime, so "alt-screen = unsafe"
  would block every signal forever. Recognition instead comes from the CLI's own
  prompt/footer markers; a pager/editor takeover replaces that chrome, so it fails
  the footer gate and classifies as ``unknown``.
* Markers are matched against the bottom region of the screen (the UI "chrome": input
  box + footer), not the whole screen. Matching the whole screen made ordinary
  conversation text ("...do you want me to...", "I reject that") look like a modal and
  silently withhold real signals.
"""

from dataclasses import dataclass
import time

import pyte


STABLE_SECONDS = 0.2
# How many trailing non-empty lines count as the on-screen "chrome" (input + footer).
TAIL_LINES = 8
CLAUDE_CURSOR_CHARS = "\u00a0\u200b\u200c\u200d\ufeff█▌▍▎▏▐▕"


class _Screen(pyte.Screen):
    def report_device_status(self, mode, *args, private=False):
        # Claude emits private DSR queries such as CSI ? 6 n. pyte 0.8.2 routes
        # them here with private=True, but Screen.report_device_status only
        # accepts the non-private form. Private DSR is a terminal query, not
        # rendered screen content, so ignore it for recognition.
        if private:
            return None
        return super().report_device_status(mode)


@dataclass(frozen=True)
class Classification:
    state: str
    injectable: bool
    reason: str


def _tail(lines, n=TAIL_LINES):
    """Lowercased text of the last ``n`` non-empty lines (the UI chrome region)."""
    nonempty = [line for line in lines if line.strip()]
    return "\n".join(nonempty[-n:]).lower()


def classify_text(text, profile, *, stable=True):
    """Classify rendered terminal text for one CLI profile."""
    if not stable:
        return Classification("unstable", False, "screen has not been stable long enough")

    profile = (profile or "").lower()
    lines = [line.rstrip() for line in text.splitlines()]

    if profile == "claude":
        return _classify_claude(lines)
    if profile == "opencode":
        return _classify_opencode(lines)
    if profile == "codex":
        return Classification("unknown", False, "Codex recognizer profile needs real TUI fixtures before injection is enabled")
    return Classification("unknown", False, f"no recognizer profile for {profile or 'unknown'}")


def _classify_claude(lines):
    tail_lines = [line.strip() for line in lines if line.strip()][-TAIL_LINES:]
    tail = "\n".join(tail_lines).lower()
    # Footer phrases that only appear on modal chrome (permission / trust dialogs).
    if "esc to cancel" in tail or "enter to confirm" in tail or "tab to amend" in tail:
        return Classification("modal", False, "Claude modal footer present")

    # The live input is the bottom-most "❯" line. Past conversation turns also
    # render with "❯", so we cannot require exactly one -- we take the last.
    prompt_lines = [line for line in tail_lines if line.startswith("❯")]
    if not prompt_lines:
        return Classification("unknown", False, "no Claude prompt marker present")
    prompt = prompt_lines[-1]
    if prompt.startswith("❯ 1.") or prompt.startswith("❯ /"):
        return Classification("modal", False, "Claude selection/menu prompt marker present")
    if "esc to interrupt" in tail:
        if _is_blank_claude_prompt(prompt):
            return Classification("normal", True, "Claude busy empty queue prompt marker present")
        if _is_claude_placeholder_prompt(prompt):
            return Classification("normal", True, "Claude busy placeholder queue prompt marker present")
        return Classification("busy", False, "busy state with non-empty prompt is not validated for injection")
    if "? for shortcuts" not in tail:
        if _is_blank_claude_prompt(prompt):
            return Classification("normal", True, "Claude empty bottom prompt marker present")
        if _is_claude_placeholder_prompt(prompt):
            return Classification("normal", True, "Claude placeholder bottom prompt marker present")
        return Classification("unknown", False, "Claude normal footer not in bottom region")
    return Classification("normal", True, "Claude normal text-entry markers present")


def _is_blank_claude_prompt(prompt):
    if not prompt.startswith("❯"):
        return False
    rest = prompt[1:]
    return not rest.strip(CLAUDE_CURSOR_CHARS + " \t")


def _is_claude_placeholder_prompt(prompt):
    if not prompt.startswith("❯"):
        return False
    rest = prompt[1:].strip(CLAUDE_CURSOR_CHARS + " \t").lower()
    return rest.startswith('try "') or rest.startswith("try “")


def _classify_opencode(lines):
    tail = _tail(lines)
    busy = "esc interrupt" in tail or "esc to interrupt" in tail
    # Footer phrases that only appear on opencode's permission chrome.
    if "enter confirm" in tail or "permission required" in tail:
        return Classification("modal", False, "opencode permission marker present")
    # Positive gate: the normal footer must be in the bottom region. Only the
    # "ctrl+p commands" half is stable -- the "tab agents" half is replaced by a
    # context-usage meter ("6.5K (2%)") once a conversation is underway.
    if "ctrl+p commands" not in tail:
        return Classification("unknown", False, "opencode normal footer not in bottom region")
    # The slash command menu keeps the normal footer, so guard it structurally: the
    # command list renders one-per-line starting with '/'.
    if any(_is_opencode_slash_command_line(line) for line in lines):
        return Classification("modal", False, "opencode slash menu marker present")
    if busy:
        if "ask anything" in tail:
            return Classification("normal", True, "opencode busy empty queue prompt marker present")
        return Classification("busy", False, "busy state with non-empty prompt is not validated for injection")
    if not any("ask anything" in line.lower() or "│" in line or "┃" in line for line in lines):
        return Classification("unknown", False, "opencode input box marker not present")
    return Classification("normal", True, "opencode normal text-entry markers present")


def _is_opencode_slash_command_line(line):
    stripped = line.strip()
    if not stripped.startswith("/"):
        return False
    parts = stripped.split(None, 1)
    command = parts[0]
    return len(command) > 1 and "/" not in command[1:] and command[1:].replace("-", "").isalpha()


class ScreenRecognizer:
    """Live pyte-backed recognizer fed from child PTY output."""

    def __init__(self, profile, columns=120, rows=40, stable_seconds=STABLE_SECONDS):
        self.profile = profile
        self.stable_seconds = stable_seconds
        self.screen = _Screen(columns, rows)
        self.stream = pyte.ByteStream(self.screen)
        self._fingerprint = self.text()
        self._last_change = time.monotonic()

    def resize(self, columns, rows):
        try:
            self.screen.resize(rows, columns)
        except Exception:
            pass
        self._note_change_if_needed()

    def feed(self, data):
        self.stream.feed(data)
        self._note_change_if_needed()

    def text(self):
        return "\n".join(self.screen.display)

    def classify(self):
        age = time.monotonic() - self._last_change
        if age < self.stable_seconds:
            return Classification(
                "unstable",
                False,
                f"screen has not been stable long enough ({age:.3f}s < {self.stable_seconds:.3f}s)",
            )
        return classify_text(self.text(), self.profile, stable=True)

    def classify_current(self):
        return classify_text(self.text(), self.profile, stable=True)

    def _note_change_if_needed(self):
        current = self.text()
        if current != self._fingerprint:
            self._fingerprint = current
            self._last_change = time.monotonic()


def profile_from_argv(argv):
    if not argv:
        return "unknown"
    name = argv[0].split("/")[-1].lower()
    if "claude" in name:
        return "claude"
    if "opencode" in name:
        return "opencode"
    if "codex" in name:
        return "codex"
    return "unknown"
