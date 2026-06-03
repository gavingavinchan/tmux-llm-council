#!/usr/bin/env python3
"""Probe Claude Code's TRUST dialog (a numbered-select modal) for lone-key behavior.
Safe keys only: arrows (reversible) and digit '2' (=No, exit). Never Enter."""
import os, tempfile, time, sys
sys.path.insert(0, os.path.dirname(__file__))
from ptydrive import Driver

def sel_line(d):
    for l in d.screen.display:
        if "❯" in l:
            return l.strip()
    return "(no ❯ marker visible)"

work = tempfile.mkdtemp(prefix="llmbus_probe_")
d = Driver(["claude"], cwd=work)
ok = d.pump_until(lambda t: "trust this folder" in t, timeout=20)
print("trust dialog appeared:", ok)
d.snap("trust dialog initial")
print(">>> selection:", sel_line(d))

print("\n### TEST 1: Down arrow (expect: ❯ moves to option 2 if keys act w/o Enter)")
d.send(b"\x1b[B"); d.pump(0.8); d.snap("after Down arrow")
print(">>> selection:", sel_line(d))

print("\n### TEST 2: Up arrow (expect: ❯ back to option 1)")
d.send(b"\x1b[A"); d.pump(0.8); d.snap("after Up arrow")
print(">>> selection:", sel_line(d))

print("\n### TEST 3: lone digit '2' (no Enter) -- does it MOVE highlight, ACT (exit), or nothing?")
alive = d.pump  # noqa
d.send(b"2"); d.pump(1.5); d.snap("after lone '2'")
print(">>> selection:", sel_line(d))
print(">>> still in trust dialog:", "trust this folder" in d.text())

d.close()
print("\nworkdir:", work)
