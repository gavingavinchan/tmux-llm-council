"""Shared Unix-socket transport helpers for llm-bus."""

import json
import hashlib
import os
import re
import socket
from pathlib import Path


HANDLE_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def validate_handle(handle):
    if not handle or not HANDLE_RE.match(handle):
        raise ValueError("handle must contain only letters, digits, underscore, dot, or dash")
    return handle


def runtime_dir(create=False):
    configured = os.environ.get("LLM_BUS_RUNTIME_DIR")
    if configured:
        path = Path(configured)
    else:
        base = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/llm-bus-{os.getuid()}"
        path = Path(base) / "llm-bus" if os.environ.get("XDG_RUNTIME_DIR") else Path(base)
        path = path / runtime_namespace()
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            path.chmod(0o700)
        except OSError:
            pass
    return path


def runtime_namespace():
    configured = os.environ.get("LLM_BUS_NAMESPACE")
    if configured:
        return validate_handle(configured)
    project = os.path.abspath(os.environ.get("COUNCIL_PROJECT_DIR") or os.getcwd())
    name = re.sub(r"[^A-Za-z0-9_.-]+", "-", Path(project).name).strip("-.") or "project"
    digest = hashlib.sha256(project.encode()).hexdigest()[:12]
    return f"{name}-{digest}"


def socket_path(handle):
    validate_handle(handle)
    return runtime_dir(create=False) / f"{handle}.sock"


def send_message(handle, message, timeout=5.0):
    """Send one message to a running handle and return its status string."""
    path = socket_path(handle)
    if not path.exists():
        return f"not delivered -- peer '{handle}' has no llm-bus socket at {path}"

    payload = json.dumps({"message": message, "enter": True}, ensure_ascii=False).encode() + b"\n"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(str(path))
            sock.sendall(payload)
            chunks = []
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
                if b"\n" in chunk:
                    break
    except OSError as exc:
        return f"not delivered -- could not reach '{handle}' llm-bus socket ({exc})"

    raw = b"".join(chunks).splitlines()[0] if chunks else b""
    if not raw:
        return f"not delivered -- '{handle}' llm-bus socket returned no status"
    try:
        reply = json.loads(raw.decode())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return f"not delivered -- '{handle}' llm-bus socket returned invalid status"
    return str(reply.get("status") or "delivered")
