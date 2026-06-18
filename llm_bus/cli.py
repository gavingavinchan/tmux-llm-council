"""Command-line entrypoint for the PTY relay wrapper."""

import argparse
import errno
import fcntl
import json
import os
import pty
import select
import selectors
import signal
import socket
import struct
import sys
import termios
import time
import tty
from datetime import datetime

from .privacy import debug_withhold_enabled, history_dir, screen_capture_enabled
from .recognizer import Classification, ScreenRecognizer, profile_from_argv
from .transport import runtime_dir, send_message, validate_handle


POSITIVELY_UNSAFE_STATES = {"modal"}
TERMINAL_PRIVATE_MODE_RESET = (
    b"\x1b[?1000l"  # mouse button events
    b"\x1b[?1002l"  # mouse drag events
    b"\x1b[?1003l"  # all mouse motion events
    b"\x1b[?1005l"  # UTF-8 mouse mode
    b"\x1b[?1006l"  # SGR mouse mode
    b"\x1b[?1015l"  # urxvt mouse mode
    b"\x1b[?1004l"  # focus events
    b"\x1b[?2004l"  # bracketed paste
    b"\x1b[?1049l"  # alternate screen
    b"\x1b[?25h"    # show cursor
)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="llm-bus")
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="run a command behind a PTY relay")
    run_p.add_argument("--handle", required=True)
    run_p.add_argument("--profile", choices=("auto", "claude", "opencode", "codex", "unknown"), default="auto")
    run_p.add_argument("cmd", nargs=argparse.REMAINDER)

    start_p = sub.add_parser("start", help="start a known council CLI with a short command")
    start_p.add_argument("seat", choices=("claude", "gpt", "opencode", "codex"))
    start_p.add_argument("args", nargs=argparse.REMAINDER)

    send_p = sub.add_parser("send", help="send text to a running handle")
    send_p.add_argument("--to", required=True)
    send_p.add_argument("message")

    args = parser.parse_args(argv)
    if args.command == "run":
        cmd = args.cmd
        if cmd and cmd[0] == "--":
            cmd = cmd[1:]
        if not cmd:
            parser.error("llm-bus run requires -- <cmd>")
        return run_command(args.handle, cmd, args.profile)
    if args.command == "start":
        handle, profile, cmd = start_command(args.seat, args.args)
        return run_command(handle, cmd, profile)
    if args.command == "send":
        print(send_message(args.to, args.message))
        return 0
    return 2


def run_command(handle, cmd, profile):
    validate_handle(handle)
    if profile == "auto":
        profile = profile_from_argv(cmd)

    bus_dir = runtime_dir(create=True)
    sock_path = bus_dir / f"{handle}.sock"
    if sock_path.exists():
        if _socket_is_live(sock_path):
            print(f"llm-bus: handle '{handle}' already has a live socket at {sock_path}", file=sys.stderr)
            return 1
        sock_path.unlink()

    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(sock_path))
    os.chmod(sock_path, 0o600)
    listener.listen(20)
    listener.setblocking(False)

    pid, master_fd = pty.fork()
    if pid == 0:
        child_env = os.environ.copy()
        child_env.setdefault("COUNCIL_PROJECT_DIR", os.getcwd())
        child_env.setdefault("LLM_BUS_RUNTIME_DIR", str(bus_dir))
        os.execvpe(cmd[0], cmd, child_env)
        os._exit(127)

    old_tty = None
    stdin_is_tty = sys.stdin.isatty()
    if stdin_is_tty:
        old_tty = termios.tcgetattr(sys.stdin.fileno())
        tty.setraw(sys.stdin.fileno())

    columns, rows = _terminal_size(sys.stdin.fileno() if stdin_is_tty else sys.stdout.fileno())
    _set_winsize(master_fd, columns, rows)
    recognizer = ScreenRecognizer(profile, columns=columns, rows=rows)

    selector = selectors.DefaultSelector()
    selector.register(master_fd, selectors.EVENT_READ, "pty")
    selector.register(listener, selectors.EVENT_READ, "listen")
    if not sys.stdin.closed:
        selector.register(sys.stdin.fileno(), selectors.EVENT_READ, "stdin")
    conns = {}

    def on_winch(signum, frame):
        new_columns, new_rows = _terminal_size(sys.stdin.fileno() if stdin_is_tty else sys.stdout.fileno())
        _set_winsize(master_fd, new_columns, new_rows)
        recognizer.resize(new_columns, new_rows)
        try:
            os.kill(pid, signal.SIGWINCH)
        except OSError:
            pass

    old_winch = signal.getsignal(signal.SIGWINCH)
    signal.signal(signal.SIGWINCH, on_winch)

    try:
        while True:
            try:
                exited, status = os.waitpid(pid, os.WNOHANG)
                if exited:
                    return os.waitstatus_to_exitcode(status)
            except ChildProcessError:
                return 0

            for key, _ in selector.select(0.1):
                kind = key.data
                if kind == "pty":
                    if not _relay_child_output(master_fd, recognizer):
                        _, status = os.waitpid(pid, 0)
                        return os.waitstatus_to_exitcode(status)
                elif kind == "stdin":
                    data = os.read(sys.stdin.fileno(), 65536)
                    if data:
                        os.write(master_fd, data)
                    else:
                        selector.unregister(sys.stdin.fileno())
                elif kind == "listen":
                    conn, _ = listener.accept()
                    conn.setblocking(False)
                    conns[conn.fileno()] = bytearray()
                    selector.register(conn, selectors.EVENT_READ, conn)
                else:
                    conn = kind
                    if not _handle_socket_read(selector, conns, conn, master_fd, recognizer, handle):
                        try:
                            selector.unregister(conn)
                        except Exception:
                            pass
                        conns.pop(conn.fileno(), None)
                        conn.close()
    finally:
        signal.signal(signal.SIGWINCH, old_winch)
        if sys.stdout.isatty():
            _reset_terminal_private_modes(sys.stdout.fileno())
        if old_tty is not None:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_tty)
        for fd in list(conns):
            try:
                os.close(fd)
            except OSError:
                pass
        listener.close()
        try:
            sock_path.unlink()
        except OSError:
            pass


def _relay_child_output(master_fd, recognizer):
    try:
        data = os.read(master_fd, 65536)
    except OSError as exc:
        if exc.errno == errno.EIO:
            return False
        raise
    if not data:
        return False
    recognizer.feed(data)
    os.write(sys.stdout.fileno(), data)
    return True


def _reset_terminal_private_modes(fd):
    try:
        os.write(fd, TERMINAL_PRIVATE_MODE_RESET)
    except OSError:
        pass


def start_command(seat, extra_args=None):
    extra_args = list(extra_args or [])
    if extra_args and extra_args[0] == "--":
        extra_args = extra_args[1:]
    if seat == "claude":
        return "claude", "claude", ["claude", *extra_args]
    if seat in ("gpt", "opencode"):
        return "gpt", "opencode", ["opencode", *extra_args]
    if seat == "codex":
        return "codex", "codex", ["codex", *extra_args]
    raise ValueError(f"unknown council seat: {seat}")


def _handle_socket_read(selector, conns, conn, master_fd, recognizer, handle):
    try:
        data = conn.recv(65536)
    except BlockingIOError:
        return True
    if not data:
        return False
    buf = conns[conn.fileno()]
    buf.extend(data)
    while b"\n" in buf:
        line, _, rest = bytes(buf).partition(b"\n")
        conns[conn.fileno()] = bytearray(rest)
        status = _process_socket_message(line, master_fd, recognizer, handle)
        conn.sendall(json.dumps({"status": status}).encode() + b"\n")
        return False
    return True


def _process_socket_message(line, master_fd, recognizer, handle):
    try:
        request = json.loads(line.decode())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "withheld -- invalid llm-bus request"
    message = str(request.get("message") or "")
    if not message:
        return "withheld -- empty message"
    unsafe_reason = _unsafe_message_reason(message)
    if unsafe_reason:
        state = Classification("unsafe", False, unsafe_reason)
        _append_withheld(handle, state, message)
        return f"withheld for {handle} -- {unsafe_reason}"

    state = _classify_after_stability(master_fd, recognizer)
    if _should_withhold_for_screen(state):
        _append_withheld(handle, state, message, recognizer.text())
        return f"withheld for {handle} -- {state.reason}"

    os.write(master_fd, message.encode())
    if request.get("enter", True):
        time.sleep(0.05)
        os.write(master_fd, b"\r")
    if not state.injectable:
        _append_permissive_delivery(handle, state, message)
        return f"delivered to {handle} via llm-bus (permissive: {state.reason})"
    return f"delivered to {handle} via llm-bus ({state.reason})"


def _should_withhold_for_screen(state):
    return state.state in POSITIVELY_UNSAFE_STATES


def _classify_after_stability(master_fd, recognizer, max_wait=1.0, semantic_wait=0.2):
    deadline = time.monotonic() + max_wait
    normal_since = None
    state = recognizer.classify()
    while state.state == "unstable" and time.monotonic() < deadline:
        now = time.monotonic()
        current = recognizer.classify_current()
        if current.injectable:
            if normal_since is None:
                normal_since = now
            elif now - normal_since >= semantic_wait:
                return current
        else:
            normal_since = None
            if current.state in ("busy", "modal"):
                return current

        timeout = min(0.05, max(0, deadline - time.monotonic()))
        ready, _, _ = select.select([master_fd], [], [], timeout)
        if ready and not _relay_child_output(master_fd, recognizer):
            return Classification("unknown", False, "child exited while waiting for stable screen")
        state = recognizer.classify()
    return state


def _unsafe_message_reason(message):
    if any(c not in " " and not c.isprintable() for c in message):
        return "message contains control characters"
    stripped = message.lstrip()
    if not stripped:
        return "message is blank"
    if stripped[0] in "/!@":
        return "message starts with unsafe command character"
    return None


def _append_withheld(handle, state, message, screen_text=None):
    if not debug_withhold_enabled():
        return
    council_dir = history_dir(create=True)
    now = datetime.now()
    stamp = now.strftime("%Y-%m-%dT%H:%M:%S")
    capture_rel = None
    if screen_text is not None and screen_capture_enabled():
        capture_rel = _write_withheld_screen(str(council_dir), now, handle, state, message, screen_text)

    path = council_dir / "withheld.log"
    suffix = f" [screen: {capture_rel}]" if capture_rel else ""
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {handle}: {state.state}: {state.reason}: {message}{suffix}\n")


def _append_permissive_delivery(handle, state, message):
    if not debug_withhold_enabled():
        return
    council_dir = history_dir(create=True)
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    path = council_dir / "withheld.log"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {handle}: delivered-permissive: {state.state}: {state.reason}: {message}\n")


def _write_withheld_screen(council_dir, stamp, handle, state, message, screen_text):
    screen_dir = os.path.join(council_dir, "withheld-screens")
    os.makedirs(screen_dir, exist_ok=True)
    safe_handle = "".join(c if c.isalnum() or c in "._-" else "_" for c in handle)
    safe_state = "".join(c if c.isalnum() or c in "._-" else "_" for c in state.state)
    filename = f"{stamp.strftime('%Y%m%dT%H%M%S.%f')}-{safe_handle}-{safe_state}.txt"
    path = os.path.join(screen_dir, filename)
    rel = os.path.join("withheld-screens", filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# llm-bus withheld screen capture\n")
        f.write(f"# captured: {stamp.strftime('%Y-%m-%dT%H:%M:%S')}\n")
        f.write(f"# handle: {handle}\n")
        f.write(f"# state: {state.state}\n")
        f.write(f"# reason: {state.reason}\n")
        f.write(f"# message: {message}\n")
        f.write("\n--- screen text ---\n")
        f.write(screen_text)
        if not screen_text.endswith("\n"):
            f.write("\n")
    return rel


def _terminal_size(fd):
    try:
        rows, columns, _, _ = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
    except OSError:
        rows, columns = 40, 120
    return columns or 120, rows or 40


def _set_winsize(fd, columns, rows):
    winsize = struct.pack("HHHH", rows, columns, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)


def _socket_is_live(path):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            sock.connect(str(path))
            return True
    except OSError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
