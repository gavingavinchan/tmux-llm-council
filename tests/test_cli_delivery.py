import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from llm_bus.cli import _classify_after_stability, _should_withhold_for_screen
from llm_bus.recognizer import Classification


ROOT = Path(__file__).resolve().parents[1]
LLM_BUS = ROOT / "llm-bus"
FAKE_CLI = ROOT / "tests" / "fixtures" / "fake_cli.py"


class CliDeliveryTests(unittest.TestCase):
    def run_wrapper(self, tmp, handle, mode, extra_env=None):
        capture = Path(tmp) / f"{handle}.capture"
        runtime = Path(tmp) / "runtime"
        council = Path(tmp) / "council"
        env = os.environ.copy()
        env["LLM_BUS_RUNTIME_DIR"] = str(runtime)
        env["COUNCIL_DIR"] = str(council)
        env["PYTHONPATH"] = str(ROOT)
        if extra_env:
            env.update(extra_env)
        proc = subprocess.Popen(
            [sys.executable, str(LLM_BUS), "run", "--handle", handle, "--profile", "claude", "--", sys.executable, str(FAKE_CLI), str(capture), mode],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        sock = runtime / f"{handle}.sock"
        deadline = time.time() + 5
        while time.time() < deadline and not sock.exists():
            if proc.poll() is not None:
                raise AssertionError(proc.stderr.read().decode("utf-8", "replace"))
            time.sleep(0.05)
        self.assertTrue(sock.exists(), "socket was not created")
        time.sleep(0.5)
        return proc, capture, env

    def stop_wrapper(self, proc):
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream:
                stream.close()

    def send(self, env, handle, message):
        return subprocess.run(
            [sys.executable, str(LLM_BUS), "send", "--to", handle, message],
            text=True,
            capture_output=True,
            timeout=5,
            env=env,
            check=False,
        )

    def test_run_delivers_when_normal(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(tmp, "normal", "normal")
            try:
                result = self.send(env, "normal", "hello from test")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("delivered", result.stdout)
                deadline = time.time() + 3
                data = b""
                while time.time() < deadline:
                    if capture.exists():
                        data = capture.read_bytes()
                    if b"hello from test\n" in data:
                        break
                    time.sleep(0.05)
                self.assertIn(b"hello from test\n", data)
            finally:
                self.stop_wrapper(proc)

    def test_run_withholds_when_modal(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(tmp, "blocked", "permission")
            try:
                result = self.send(env, "blocked", "do not type 123")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("withheld", result.stdout)
                time.sleep(0.2)
                data = capture.read_bytes() if capture.exists() else b""
                self.assertNotIn(b"do not type 123", data)
                withheld = Path(env["COUNCIL_DIR"]) / "withheld.log"
                self.assertFalse(withheld.exists())
                self.assertFalse(Path(env["COUNCIL_DIR"]).exists())
            finally:
                self.stop_wrapper(proc)

    def test_run_delivers_when_screen_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(tmp, "unknown", "unknown")
            try:
                result = self.send(env, "unknown", "permissive hello")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("delivered", result.stdout)
                self.assertIn("permissive", result.stdout)
                deadline = time.time() + 3
                data = b""
                while time.time() < deadline:
                    if capture.exists():
                        data = capture.read_bytes()
                    if b"permissive hello\n" in data:
                        break
                    time.sleep(0.05)
                self.assertIn(b"permissive hello\n", data)
                self.assertFalse(Path(env["COUNCIL_DIR"]).exists())
            finally:
                self.stop_wrapper(proc)

    def test_run_can_enable_withheld_debug_without_screen_text_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(
                tmp,
                "blocked-no-debug",
                "permission",
                {"COUNCIL_DEBUG_WITHHOLD": "1"},
            )
            try:
                result = self.send(env, "blocked-no-debug", "no screen capture")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("withheld", result.stdout)

                council = Path(env["COUNCIL_DIR"])
                log = (council / "withheld.log").read_text(encoding="utf-8")
                self.assertIn("no screen capture", log)
                self.assertNotIn("[screen: withheld-screens/", log)
                self.assertFalse((council / "withheld-screens").exists())
            finally:
                self.stop_wrapper(proc)

    def test_run_captures_withheld_screen_text_when_explicitly_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(
                tmp,
                "blocked-debug",
                "permission",
                {
                    "COUNCIL_DEBUG_WITHHOLD": "1",
                    "COUNCIL_DEBUG_SCREEN_CAPTURE": "1",
                },
            )
            try:
                result = self.send(env, "blocked-debug", "capture this withhold")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("withheld", result.stdout)

                council = Path(env["COUNCIL_DIR"])
                log = (council / "withheld.log").read_text(encoding="utf-8")
                self.assertIn("[screen: withheld-screens/", log)

                screens = list((council / "withheld-screens").glob("*.txt"))
                self.assertEqual(len(screens), 1)
                screen = screens[0].read_text(encoding="utf-8")
                self.assertIn("# handle: blocked-debug", screen)
                self.assertIn("# reason: Claude modal footer present", screen)
                self.assertIn("Do you want to make this edit?", screen)
                self.assertIn("Esc to cancel", screen)
            finally:
                self.stop_wrapper(proc)

    def test_run_can_enable_permissive_delivery_debug(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(
                tmp,
                "unknown-debug",
                "unknown",
                {"COUNCIL_DEBUG_WITHHOLD": "1"},
            )
            try:
                result = self.send(env, "unknown-debug", "logged permissive send")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("delivered", result.stdout)
                self.assertIn("permissive", result.stdout)

                council = Path(env["COUNCIL_DIR"])
                log = (council / "withheld.log").read_text(encoding="utf-8")
                self.assertIn("delivered-permissive", log)
                self.assertIn("logged permissive send", log)
                self.assertFalse((council / "withheld-screens").exists())
            finally:
                self.stop_wrapper(proc)

    def test_run_rejects_unsafe_messages_before_delivery(self):
        cases = [
            ("line one\nline two", b"line one"),
            ("escape \x1b[31mred", b"escape"),
            ("/help", b"/help"),
            (" !bash", b"!bash"),
            ("@file", b"@file"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            proc, capture, env = self.run_wrapper(tmp, "unsafe", "normal")
            try:
                for message, needle in cases:
                    with self.subTest(message=message):
                        result = self.send(env, "unsafe", message)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("withheld", result.stdout)
                        time.sleep(0.1)
                        data = capture.read_bytes() if capture.exists() else b""
                        self.assertNotIn(needle, data)
            finally:
                self.stop_wrapper(proc)


class StabilityDecisionTests(unittest.TestCase):
    def test_continuously_normal_redraws_eventually_injectable(self):
        read_fd, write_fd = os.pipe()
        try:
            class Recognizer:
                def classify(self):
                    return Classification("unstable", False, "redrawing")

                def classify_current(self):
                    return Classification("normal", True, "normal prompt")

            result = _classify_after_stability(read_fd, Recognizer(), max_wait=0.3, semantic_wait=0.05)
            self.assertTrue(result.injectable, result.reason)
        finally:
            os.close(read_fd)
            os.close(write_fd)

    def test_modal_during_redraw_is_not_injectable(self):
        read_fd, write_fd = os.pipe()
        try:
            class Recognizer:
                def classify(self):
                    return Classification("unstable", False, "redrawing")

                def classify_current(self):
                    return Classification("modal", False, "permission prompt")

            result = _classify_after_stability(read_fd, Recognizer(), max_wait=0.3, semantic_wait=0.05)
            self.assertFalse(result.injectable)
            self.assertEqual(result.state, "modal")
        finally:
            os.close(read_fd)
            os.close(write_fd)


class DeliveryPolicyTests(unittest.TestCase):
    def test_only_modal_screen_states_withhold(self):
        cases = [
            (Classification("modal", False, "permission prompt"), True),
            (Classification("unknown", False, "unrecognized"), False),
            (Classification("unstable", False, "redrawing"), False),
            (Classification("busy", False, "non-empty prompt"), False),
            (Classification("normal", True, "normal prompt"), False),
        ]
        for state, expected in cases:
            with self.subTest(state=state.state):
                self.assertEqual(_should_withhold_for_screen(state), expected)


if __name__ == "__main__":
    unittest.main()
