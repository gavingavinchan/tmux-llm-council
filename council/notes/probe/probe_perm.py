#!/usr/bin/env python3
"""Probe Claude Code's PERMISSION prompt for lone-key behavior.
Pending action is a harmless write to /tmp. We only ever send: arrows (reversible),
and the lone digit '3' (=No/deny, safe-if-it-acts). We NEVER send 1 or 2, and we
NEVER send a bare Enter at the permission prompt."""
import os, tempfile, time, sys
sys.path.insert(0, os.path.dirname(__file__))
from ptydrive import Driver

OUT = "/tmp/llmbus_probe_out.txt"

def sel_line(d):
    for l in d.screen.display:
        if "❯" in l:
            return l.strip()
    return "(no ❯ marker visible)"

work = tempfile.mkdtemp(prefix="llmbus_probe_")
try:
    os.remove(OUT)
except OSError:
    pass

d = Driver(["claude"], cwd=work)
assert d.pump_until(lambda t: "trust this folder" in t, 20), "no trust dialog"
print("Accepting trust (Enter on default option 1=trust temp dir)...")
d.send(b"\r")
d.pump(4)
d.snap("after trust accept (should be prompt input)")

req = (f"Use the Write tool right now to create the file {OUT} with the exact "
       f"contents: probe. Do not ask me any clarifying questions first.")
print("Sending request:", req)
d.send(req.encode())
d.pump(1.0)
d.send(b"\r")

ok = d.pump_until(lambda t: ("Do you want" in t) or ("allow all edits" in t)
                  or ("make this edit" in t), timeout=90)
print("permission prompt appeared:", ok)
d.snap("permission prompt initial")
print(">>> selection:", sel_line(d))

txt = d.text()
has3 = ("3." in txt) and (("No" in txt) or ("no," in txt.lower()))
print(">>> option-3-is-a-No layout detected:", has3)

print("\n### TEST 1: Down arrow")
d.send(b"\x1b[B"); d.pump(0.8); d.snap("after Down arrow"); print(">>>", sel_line(d))
print("\n### TEST 2: Up arrow")
d.send(b"\x1b[A"); d.pump(0.8); d.snap("after Up arrow"); print(">>>", sel_line(d))

if has3:
    print("\n### TEST 3: lone digit '3' (=No). MOVE highlight, ACT(deny), or nothing?")
    d.send(b"3"); d.pump(1.5); d.snap("after lone '3'"); print(">>>", sel_line(d))
    print(">>> still at permission prompt:", "Do you want" in d.text() or "make this edit" in d.text())
    print(">>> file created? (should be False if denied/withheld):", os.path.exists(OUT))
else:
    print("\n!! Layout guard failed; NOT sending a digit. Manual review of snapshot needed.")

# Cancel without approving.
d.send(b"\x1b"); d.pump(0.5)
d.close()
print("\nfile exists at end:", os.path.exists(OUT), "| workdir:", work)
