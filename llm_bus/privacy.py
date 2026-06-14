"""Privacy and persistence helpers for llm-bus."""

import hashlib
import os
import re
from pathlib import Path


TRUE_VALUES = {"1", "true", "yes", "on", "enabled"}


def env_enabled(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in TRUE_VALUES


def history_enabled():
    return env_enabled("COUNCIL_HISTORY")


def debug_withhold_enabled():
    return env_enabled("COUNCIL_DEBUG_WITHHOLD")


def screen_capture_enabled():
    return env_enabled("COUNCIL_DEBUG_SCREEN_CAPTURE")


def state_dir(create=False):
    configured = os.environ.get("COUNCIL_STATE_DIR")
    if configured:
        path = Path(configured)
    else:
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
        path = base / "llm-council" / "projects" / project_namespace()
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            path.chmod(0o700)
        except OSError:
            pass
    return path


def history_dir(create=False):
    configured = os.environ.get("COUNCIL_DIR")
    if configured:
        path = Path(configured)
        if create:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        return path
    return state_dir(create=create)


def project_namespace():
    project = os.path.abspath(os.environ.get("COUNCIL_PROJECT_DIR") or os.getcwd())
    name = re.sub(r"[^A-Za-z0-9_.-]+", "-", Path(project).name).strip("-.") or "project"
    digest = hashlib.sha256(project.encode()).hexdigest()[:12]
    return f"{name}-{digest}"
