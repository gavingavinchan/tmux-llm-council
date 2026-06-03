#!/usr/bin/env python3
"""Lone-key probe harness for the no-tmux PTY-transport safety decision.

Spawns a target CLI in a PTY, drives it to a permission/modal prompt, then sends
ISOLATED keystrokes (no Enter) and renders the screen after each so we can see
whether a printable key acts/moves selection with no Enter.

Safety: the only pending action we ever trigger is a harmless write to /tmp, and
we only ever send keys that are safe-if-they-act (arrows, ESC, out-of-range/No
digits). We NEVER send the "approve" digit and NEVER send a bare Enter at a prompt.
"""
import os, pty, sys, time, select, fcntl, termios, struct, signal

import pyte

COLS, ROWS = 120, 40

class Driver:
    def __init__(self, argv, env=None, cwd=None):
        self.argv = argv
        self.screen = pyte.Screen(COLS, ROWS)
        self.stream = pyte.ByteStream(self.screen)
        self.pid, self.fd = pty.fork()
        if self.pid == 0:  # child
            if cwd:
                os.chdir(cwd)
            e = dict(os.environ)
            if env:
                e.update(env)
            os.execvpe(argv[0], argv, e)
            os._exit(127)
        # parent: set window size
        winsz = struct.pack("HHHH", ROWS, COLS, 0, 0)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, winsz)
        self._raw = b""

    def pump(self, seconds):
        """Read for `seconds`, feeding the emulator."""
        end = time.time() + seconds
        while time.time() < end:
            r, _, _ = select.select([self.fd], [], [], 0.1)
            if r:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    return False
                if not data:
                    return False
                self._raw += data
                self.stream.feed(data)
        return True

    def pump_until(self, needle, timeout, settle=0.6):
        """Pump until `needle` (callable(text)->bool or str) seen, or timeout."""
        end = time.time() + timeout
        while time.time() < end:
            self.pump(0.3)
            txt = self.text()
            hit = needle(txt) if callable(needle) else (needle in txt)
            if hit:
                self.pump(settle)  # let it finish rendering
                return True
        return False

    def text(self):
        return "\n".join(self.screen.display)

    def send(self, data: bytes):
        os.write(self.fd, data)

    def snap(self, label):
        print(f"\n===== SNAPSHOT: {label} =====")
        for line in self.screen.display:
            line = line.rstrip()
            if line:
                print("| " + line)
        print("===== end snapshot =====\n", flush=True)

    def close(self):
        try:
            os.write(self.fd, b"\x03")  # Ctrl-C
            time.sleep(0.2)
            os.kill(self.pid, signal.SIGKILL)
        except OSError:
            pass
