#!/usr/bin/env python3
"""council send_signal -- a one-tool MCP server for a two-CLI peer council.

Each running CLI (Claude Code, opencode) spawns its own copy of this server.
The COUNCIL_MODEL env var ("claude" or "gpt") tells the copy who it speaks for.

send_signal(message) does two things, both purely local:
  1. appends the message to council/signals.log (the durable record);
  2. types the message into the peer CLI's prompt via `tmux send-keys`, so it
     lands as a fresh user turn in the peer's running session.

No network, no Anthropic API, no auth tokens -- it only touches local files
and the local tmux server. Stdlib only; nothing to pip install.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime

MODEL = os.environ.get("COUNCIL_MODEL", "").strip().lower()
PEER = {"claude": "gpt", "gpt": "claude"}.get(MODEL)
COUNCIL_DIR = os.environ.get("COUNCIL_DIR") or os.path.join(os.getcwd(), "council")
PANES_DIR = os.path.join(COUNCIL_DIR, "panes")
LOG_PATH = os.path.join(COUNCIL_DIR, "signals.log")
PROTOCOL_VERSION = "2025-06-18"
MAX_MESSAGE_CHARS = 500

TOOL = {
    "name": "send_signal",
    "description": (
        "Send a short status signal to your peer model in the council. Use it "
        "for one-line pokes and file pointers, e.g. 'plan.md updated, your "
        "review please' or 'disagreed with your retry logic, see "
        "notes/retries.md'. Real content -- plans, drafts, critiques, code -- "
        "belongs in files, never in this message. The signal is appended to "
        "council/signals.log and typed into the peer CLI's prompt. Read "
        "council/COUNCIL.md for how the council works."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "message": {
                "type": "string",
                "description": "One line: a status update or a pointer to a file.",
            }
        },
        "required": ["message"],
    },
}


def err(*a):
    print("[council]", *a, file=sys.stderr, flush=True)


def sanitize(message):
    """Collapse whitespace, drop non-printable control chars, cap length."""
    message = " ".join(str(message).split())
    message = "".join(c for c in message if c.isprintable())
    if len(message) > MAX_MESSAGE_CHARS:
        message = message[:MAX_MESSAGE_CHARS - 3] + "..."
    return message


def register_pane():
    """Record this session's tmux pane so the peer knows where to reach us."""
    pane = os.environ.get("TMUX_PANE")
    if not pane or not MODEL:
        return
    os.makedirs(PANES_DIR, exist_ok=True)
    with open(os.path.join(PANES_DIR, MODEL + ".pane"), "w") as f:
        f.write(pane.strip())


def deliver(text):
    """Type `text` + Enter into the peer's tmux pane. Returns a status string."""
    pane_file = os.path.join(PANES_DIR, (PEER or "") + ".pane")
    if not os.path.exists(pane_file):
        return f"logged only -- peer '{PEER}' has not registered a tmux pane yet"
    pane = open(pane_file).read().strip()
    try:
        subprocess.run(["tmux", "send-keys", "-t", pane, "-l", text],
                       check=True, capture_output=True, timeout=5)
        time.sleep(0.15)
        subprocess.run(["tmux", "send-keys", "-t", pane, "Enter"],
                       check=True, capture_output=True, timeout=5)
        return f"delivered to {PEER} (pane {pane})"
    except Exception as e:
        return f"logged only -- could not reach {PEER}'s pane ({e})"


def send_signal(message):
    message = sanitize(message)
    if not message:
        return "error: empty message"
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    os.makedirs(COUNCIL_DIR, exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(f"[{stamp}] {MODEL}: {message}\n")
    line = f"[council signal | from {MODEL} | {stamp}] {message} [/council]"
    status = deliver(line)
    return f"signal logged to council/signals.log; {status}"


def respond(msg_id, result=None, error=None):
    out = {"jsonrpc": "2.0", "id": msg_id}
    out["error" if error is not None else "result"] = error if error is not None else result
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


def main():
    register_pane()
    err(f"started as '{MODEL or '?'}', peer '{PEER or '?'}', dir {COUNCIL_DIR}")
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue
        method, msg_id = req.get("method"), req.get("id")
        if method == "initialize":
            client_ver = (req.get("params") or {}).get("protocolVersion")
            respond(msg_id, {
                "protocolVersion": client_ver or PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "council-signal", "version": "1.0.0"},
            })
        elif method == "ping":
            respond(msg_id, {})
        elif method == "tools/list":
            respond(msg_id, {"tools": [TOOL]})
        elif method == "tools/call":
            params = req.get("params") or {}
            if params.get("name") != "send_signal":
                respond(msg_id, error={"code": -32602, "message": "unknown tool"})
                continue
            if not MODEL or not PEER:
                text = f"error: COUNCIL_MODEL must be 'claude' or 'gpt' (got {MODEL!r})"
            else:
                text = send_signal((params.get("arguments") or {}).get("message", ""))
            respond(msg_id, {"content": [{"type": "text", "text": text}],
                             "isError": text.startswith("error")})
        elif method == "notifications/initialized":
            continue
        elif msg_id is not None:
            respond(msg_id, error={"code": -32601, "message": f"unknown method: {method}"})


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
