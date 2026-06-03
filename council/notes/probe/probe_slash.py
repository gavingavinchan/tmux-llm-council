#!/usr/bin/env python3
"""Probe Claude's '/' command menu: does typing auto-select/execute a command, or
only filter (requiring Enter)? Local UI, no model call. We never press Enter."""
import os, tempfile, sys
sys.path.insert(0, os.path.dirname(__file__))
from ptydrive import Driver
work = tempfile.mkdtemp(prefix="llmbus_slash_")
d = Driver(["claude"], cwd=work)
assert d.pump_until(lambda t: "trust this folder" in t, 20)
d.send(b"\r"); d.pump(3)
print("### type '/' -> menu opens?")
d.send(b"/"); d.pump(1.0); d.snap("after '/'")
print("### type 'help' -> filters? auto-executes anything?")
d.send(b"help"); d.pump(1.0); d.snap("after '/help'")
print(">>> menu still open (not executed):", "help" in d.text())
# do NOT press Enter. clear the line.
d.send(b"\x15"); d.pump(0.3)  # Ctrl-U clear line
d.close(); print("workdir:", work)
