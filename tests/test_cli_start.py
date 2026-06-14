import unittest

from llm_bus.cli import start_command


class StartCommandTests(unittest.TestCase):
    def test_start_claude_maps_to_claude_handle_and_profile(self):
        self.assertEqual(
            start_command("claude", ["--", "--continue"]),
            ("claude", "claude", ["claude", "--continue"]),
        )

    def test_start_gpt_maps_to_opencode(self):
        self.assertEqual(
            start_command("gpt"),
            ("gpt", "opencode", ["opencode"]),
        )

    def test_start_opencode_alias_maps_to_gpt_handle(self):
        self.assertEqual(
            start_command("opencode", ["--", "--model", "x"]),
            ("gpt", "opencode", ["opencode", "--model", "x"]),
        )

    def test_start_codex_maps_to_codex_handle_and_profile(self):
        self.assertEqual(
            start_command("codex", ["--", "--model", "gpt-5.5"]),
            ("codex", "codex", ["codex", "--model", "gpt-5.5"]),
        )


if __name__ == "__main__":
    unittest.main()
