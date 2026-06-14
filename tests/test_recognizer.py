import unittest
from pathlib import Path

from llm_bus.recognizer import classify_text, profile_from_argv, ScreenRecognizer


FIXTURES = Path(__file__).parent / "fixtures" / "screens"


class RecognizerFixtureTests(unittest.TestCase):
    def fixture(self, name):
        return (FIXTURES / name).read_text(encoding="utf-8")

    def test_claude_normal_is_injectable(self):
        result = classify_text(self.fixture("claude-normal.txt"), "claude")
        self.assertEqual(result.state, "normal")
        self.assertTrue(result.injectable)

    def test_claude_idle_after_chat_is_injectable(self):
        # Conversation history renders past turns with "❯" too; the live input is
        # the bottom-most one. Must still classify as normal.
        result = classify_text(self.fixture("claude-normal-after-chat.txt"), "claude")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_claude_auto_mode_nonempty_prompt_is_not_injectable(self):
        # Without a normal footer, a bottom prompt containing text may be a live
        # user draft. It must stay withheld even if Claude is otherwise idle.
        result = classify_text(self.fixture("claude-auto-mode-idle-after-chat.txt"), "claude")
        self.assertFalse(result.injectable)

    def test_claude_empty_bottom_prompt_without_footer_is_injectable(self):
        screen = (
            "❯ previous question\n"
            "● previous answer\n"
            "────────────────────────────────────────────────────────\n"
            "❯\n"
        )
        result = classify_text(screen, "claude")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_claude_sparse_fresh_idle_prompt_is_injectable(self):
        screen = "Claude Code\n\nTips for getting started\n\n❯\n\n\n\n"
        result = classify_text(screen, "claude")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_claude_footerless_nonempty_prompt_is_not_injectable(self):
        result = classify_text("❯ draft message", "claude")
        self.assertFalse(result.injectable)

    def test_claude_footerless_prompt_with_cursor_glyph_is_injectable(self):
        for cursor in ("\u200b", "█", "▌"):
            with self.subTest(cursor=cursor):
                result = classify_text(f"❯{cursor}", "claude")
                self.assertEqual(result.state, "normal", result.reason)
                self.assertTrue(result.injectable)

    def test_claude_footerless_placeholder_prompt_is_injectable(self):
        result = classify_text('❯\u00a0Try "edit cli.py to..."', "claude")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_claude_non_normal_states_are_not_injectable(self):
        for name in ("permission", "slash-menu"):
            with self.subTest(name=name):
                result = classify_text(self.fixture(f"claude-{name}.txt"), "claude")
                self.assertFalse(result.injectable)

    def test_claude_busy_empty_prompt_is_injectable_for_queueing(self):
        result = classify_text(self.fixture("claude-busy.txt"), "claude")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_claude_busy_nonempty_prompt_is_not_injectable(self):
        result = classify_text("esc to interrupt\n❯ draft message", "claude")
        self.assertFalse(result.injectable)

    def test_opencode_normal_is_injectable(self):
        result = classify_text(self.fixture("opencode-normal.txt"), "opencode")
        self.assertEqual(result.state, "normal")
        self.assertTrue(result.injectable)

    def test_opencode_idle_after_chat_is_injectable(self):
        # Once a conversation starts, the footer's "tab agents" half is replaced by
        # a context-usage meter; only "ctrl+p commands" remains. Must still be normal.
        result = classify_text(self.fixture("opencode-normal-after-chat.txt"), "opencode")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_opencode_non_normal_states_are_not_injectable(self):
        for name in ("permission", "slash-menu"):
            with self.subTest(name=name):
                result = classify_text(self.fixture(f"opencode-{name}.txt"), "opencode")
                self.assertFalse(result.injectable)

    def test_opencode_busy_empty_prompt_is_injectable_for_queueing(self):
        result = classify_text(self.fixture("opencode-busy.txt"), "opencode")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_opencode_busy_without_empty_prompt_is_not_injectable(self):
        screen = (
            "Working on it...\n"
            "esc interrupt\n"
            "╭────────────────────────────────────────╮\n"
            "│ draft message                          │\n"
            "╰────────────────────────────────────────╯\n"
            "tab agents · ctrl+p commands\n"
        )
        result = classify_text(screen, "opencode")
        self.assertFalse(result.injectable)

    def test_opencode_normal_with_absolute_path_is_injectable(self):
        screen = self.fixture("opencode-normal.txt") + "\n/Users/gavin/Documents/tmux-llm-council  1.15.13\n"
        result = classify_text(screen, "opencode")
        self.assertEqual(result.state, "normal", result.reason)
        self.assertTrue(result.injectable)

    def test_codex_profile_is_fail_closed_until_fixtures_exist(self):
        result = classify_text("? for shortcuts\n❯ ", "codex")
        self.assertEqual(result.state, "unknown")
        self.assertFalse(result.injectable)
        self.assertIn("real TUI fixtures", result.reason)

    def test_codex_command_maps_to_codex_profile(self):
        self.assertEqual(profile_from_argv(["codex"]), "codex")

    def test_real_midchat_permission_captures_are_withheld(self):
        # Real screen captures: a permission prompt that appears partway through a
        # conversation must still be withheld (the safety-critical direction).
        for profile in ("claude", "opencode"):
            with self.subTest(profile=profile):
                result = classify_text(self.fixture(f"{profile}-permission-midchat.txt"), profile)
                self.assertFalse(result.injectable, result.reason)

    def test_pager_takeover_is_withheld_by_the_positive_gate(self):
        # An alt-screen pager/editor has no CLI footer, so positive recognition
        # withholds it -- without needing a (broken) alt-screen veto.
        for profile in ("claude", "opencode"):
            with self.subTest(profile=profile):
                result = classify_text(self.fixture(f"{profile}-alt-screen.txt"), profile)
                self.assertFalse(result.injectable)
                self.assertEqual(result.state, "unknown")

    def test_unstable_normal_screen_is_not_injectable(self):
        result = classify_text(self.fixture("claude-normal.txt"), "claude", stable=False)
        self.assertEqual(result.state, "unstable")
        self.assertFalse(result.injectable)

    # --- regression: bug #3, transcript prose must not look like a modal ---

    def test_claude_normal_with_modal_words_in_transcript_still_injectable(self):
        screen = (
            "Sure -- do you want me to proceed? I need permission to merge,\n"
            "and I'd reject the risky option.\n"
            "\n"
            "? for shortcuts\n"
            "❯ "
        )
        result = classify_text(screen, "claude")
        self.assertTrue(result.injectable, result.reason)

    def test_opencode_normal_with_modal_words_in_transcript_still_injectable(self):
        base = self.fixture("opencode-normal.txt")
        screen = "assistant: I reject that; you need permission to allow once.\n" + base
        result = classify_text(screen, "opencode")
        self.assertTrue(result.injectable, result.reason)

    # --- regression: bug #1, opencode lives in the alt-screen buffer ---

    def test_opencode_in_alt_screen_buffer_is_still_injectable(self):
        rec = ScreenRecognizer("opencode", columns=80, rows=12, stable_seconds=0)
        rec.feed(b"\x1b[?1049h")  # opencode enters alt-screen at startup
        rec.feed(self.fixture("opencode-normal.txt").replace("\n", "\r\n").encode())
        result = rec.classify()
        self.assertTrue(result.injectable, result.reason)

    def test_private_device_status_query_does_not_crash(self):
        rec = ScreenRecognizer("claude", columns=80, rows=12, stable_seconds=0)
        rec.feed(b"\x1b[?6n")
        rec.feed("\r\n❯\r\n".encode())
        result = rec.classify()
        self.assertTrue(result.injectable, result.reason)


if __name__ == "__main__":
    unittest.main()
