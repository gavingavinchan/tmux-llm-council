#!/usr/bin/env python3
"""council send_signal -- a one-tool MCP server for a two-CLI peer council.

Each running CLI (Claude Code, opencode) spawns its own copy of this server.
The COUNCIL_MODEL env var ("claude" or "gpt") tells the copy who it speaks for.

send_signal(message) does two things, both purely local:
  1. appends the message to council/signals.log (the durable record);
  2. asks the peer's llm-bus PTY wrapper to type the message into its child
     process only when that wrapper's safety gate recognizes a safe prompt.

No network, no Anthropic API, no auth tokens -- it only touches local files
and the local llm-bus Unix socket.
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from llm_bus.privacy import history_dir, history_enabled  # noqa: E402
from llm_bus.transport import send_message  # noqa: E402

MODEL = os.environ.get("COUNCIL_MODEL", "").strip().lower()
PEER = {"claude": "gpt", "gpt": "claude"}.get(MODEL)
PROTOCOL_VERSION = "2025-06-18"
MAX_MESSAGE_CHARS = 500

TOOL = {
    "name": "send_signal",
    "description": (
        "Send a short status signal to your peer model in the council. Use it "
        "for one-line pokes and file pointers, e.g. 'plan.md updated, your "
        "review please' or 'disagreed with your retry logic, see "
        "notes/retries.md'. Real content -- plans, drafts, critiques, code -- "
        "belongs in files, never in this message. The signal is offered to "
        "the peer CLI's llm-bus prompt. Local signal history is off by default "
        "and only written when COUNCIL_HISTORY is enabled."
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


def deliver(text):
    """Offer `text` + Enter to the peer's llm-bus wrapper."""
    return send_message(PEER or "", text)


def send_signal(message):
    message = sanitize(message)
    if not message:
        return "error: empty message"
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    line = f"[council signal | from {MODEL} | {stamp}] {message} [/council]"
    status = deliver(line)
    if history_enabled():
        path = history_dir(create=True) / "signals.log"
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {MODEL}: {message}\n")
        return f"signal logged to {path}; {status}"
    return f"signal offered without logging; {status}"


def respond(msg_id, result=None, error=None):
    out = {"jsonrpc": "2.0", "id": msg_id}
    out["error" if error is not None else "result"] = error if error is not None else result
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


def main():
    history = str(history_dir()) if history_enabled() else "off"
    err(f"started as '{MODEL or '?'}', peer '{PEER or '?'}', history {history}")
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
