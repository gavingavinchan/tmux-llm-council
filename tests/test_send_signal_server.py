import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "server" / "send_signal_server.py"


class SendSignalServerTests(unittest.TestCase):
    def run_server(self, tmp, extra_env=None):
        council = Path(tmp) / "council"
        env = os.environ.copy()
        env["COUNCIL_MODEL"] = "gpt"
        env["COUNCIL_DIR"] = str(council)
        env["LLM_BUS_RUNTIME_DIR"] = str(Path(tmp) / "runtime")
        env["PYTHONPATH"] = str(ROOT)
        if extra_env:
            env.update(extra_env)
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "test-version"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "send_signal", "arguments": {"message": "plan.md updated\nreview please"}},
            },
        ]
        proc = subprocess.run(
            [sys.executable, str(SERVER)],
            input="\n".join(json.dumps(req) for req in requests) + "\n",
            text=True,
            capture_output=True,
            timeout=5,
            env=env,
            check=False,
        )
        return proc, council

    def test_mcp_tool_call_sanitizes_without_default_logging(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, council = self.run_server(tmp)

            self.assertEqual(proc.returncode, 0, proc.stderr)
            replies = [json.loads(line) for line in proc.stdout.splitlines()]
            self.assertEqual(replies[0]["result"]["protocolVersion"], "test-version")
            self.assertEqual(replies[1]["result"]["tools"][0]["name"], "send_signal")
            text = replies[2]["result"]["content"][0]["text"]
            self.assertIn("signal offered without logging", text)
            self.assertIn("not delivered", text)
            self.assertFalse((council / "signals.log").exists())
            self.assertFalse(council.exists())

    def test_mcp_tool_call_logs_when_history_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, council = self.run_server(tmp, {"COUNCIL_HISTORY": "1"})

            self.assertEqual(proc.returncode, 0, proc.stderr)
            replies = [json.loads(line) for line in proc.stdout.splitlines()]
            text = replies[2]["result"]["content"][0]["text"]
            self.assertIn("signal logged to", text)
            log = (council / "signals.log").read_text(encoding="utf-8")
            self.assertIn("gpt: plan.md updated review please", log)


if __name__ == "__main__":
    unittest.main()
