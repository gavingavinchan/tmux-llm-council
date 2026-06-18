#!/usr/bin/env python3
"""Tiny PTY child used by llm-bus relay tests."""

import os
import sys
import time


def main():
    capture_path = sys.argv[1]
    mode = sys.argv[2]
    if mode == "normal":
        sys.stdout.write("Claude Code\r\n\r\n? for shortcuts\r\n❯ ")
    elif mode == "permission":
        sys.stdout.write("Do you want to make this edit?\r\n\r\n❯ 1. Yes\r\n  2. No\r\nEsc to cancel\r\n")
    elif mode == "unknown":
        sys.stdout.write("unrecognized terminal state\r\nno known prompt footer\r\n")
    else:
        raise SystemExit(f"unknown mode: {mode}")
    sys.stdout.flush()

    fd = sys.stdin.fileno()
    while True:
        data = os.read(fd, 1024)
        if not data:
            time.sleep(0.05)
            continue
        with open(capture_path, "ab") as f:
            f.write(data)


if __name__ == "__main__":
    main()
