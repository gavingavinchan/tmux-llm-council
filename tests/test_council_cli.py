import unittest

from llm_bus.council_cli import map_args


class CouncilCliTests(unittest.TestCase):
    def test_maps_claude_shortcut(self):
        self.assertEqual(map_args(["claude", "--", "--continue"]), ["start", "claude", "--", "--continue"])

    def test_maps_gpt_shortcut(self):
        self.assertEqual(map_args(["gpt"]), ["start", "gpt"])

    def test_maps_codex_shortcut(self):
        self.assertEqual(map_args(["codex", "--", "--search"]), ["start", "codex", "--", "--search"])

    def test_passes_send_through(self):
        self.assertEqual(map_args(["send", "--to", "claude", "msg"]), ["send", "--to", "claude", "msg"])

    def test_help_returns_none(self):
        self.assertIsNone(map_args(["--help"]))


if __name__ == "__main__":
    unittest.main()
