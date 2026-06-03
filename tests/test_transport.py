import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from llm_bus.transport import runtime_dir, runtime_namespace


class RuntimeDirTests(unittest.TestCase):
    def test_runtime_dir_is_namespaced_by_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "xdg"
            project_a = Path(tmp) / "alpha"
            project_b = Path(tmp) / "beta"
            env_a = {"XDG_RUNTIME_DIR": str(base), "COUNCIL_PROJECT_DIR": str(project_a)}
            env_b = {"XDG_RUNTIME_DIR": str(base), "COUNCIL_PROJECT_DIR": str(project_b)}

            with patch.dict(os.environ, env_a, clear=True):
                dir_a = runtime_dir()
                namespace_a = runtime_namespace()
            with patch.dict(os.environ, env_b, clear=True):
                dir_b = runtime_dir()

            self.assertEqual(dir_a, base / "llm-bus" / namespace_a)
            self.assertNotEqual(dir_a, dir_b)

    def test_explicit_runtime_dir_still_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            configured = Path(tmp) / "custom-runtime"
            with patch.dict(os.environ, {"LLM_BUS_RUNTIME_DIR": str(configured)}, clear=True):
                self.assertEqual(runtime_dir(), configured)

    def test_explicit_namespace_is_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "xdg"
            env = {"XDG_RUNTIME_DIR": str(base), "LLM_BUS_NAMESPACE": "demo"}
            with patch.dict(os.environ, env, clear=True):
                self.assertEqual(runtime_dir(), base / "llm-bus" / "demo")


if __name__ == "__main__":
    unittest.main()
