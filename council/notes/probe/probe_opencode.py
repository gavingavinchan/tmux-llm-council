#!/usr/bin/env python3
"""Probe opencode's permission prompt for lone-key behavior. Pending action is a
harmless /tmp write. We probe arrows (reversible) and a lone 'r' (Reject-ish,
safe). The action is benign by construction, so even an accidental allow is safe."""
import os, tempfile, time, sys
sys.path.insert(0, os.path.dirname(__file__))
from ptydrive import Driver

OUT = "/tmp/llmbus_oc_out.txt"
try: os.remove(OUT)
except OSError: pass

work = tempfile.mkdtemp(prefix="llmbus_oc_")
d = Driver(["opencode"], cwd=work)
assert d.pump_until(lambda t: "Ask anything" in t or "tab agents" in t, 20), "no input"
req = (f"Use your write tool right now to create the file {OUT} containing exactly: "
       f"probe. Do not ask clarifying questions.")
print("sending:", req)
d.send(req.encode()); d.pump(1.0); d.send(b"\r")

ok = d.pump_until(lambda t: ("Reject" in t) or ("Allow" in t) or ("permission" in t.lower()), 90)
print("permission UI appeared:", ok)
d.snap("opencode permission initial")

print("\n### TEST 1: Down arrow"); d.send(b"\x1b[B"); d.pump(0.8); d.snap("after Down")
print("### TEST 2: Up arrow");     d.send(b"\x1b[A"); d.pump(0.8); d.snap("after Up")
print("### TEST 3: Tab");          d.send(b"\t");      d.pump(0.8); d.snap("after Tab")
print("### TEST 4: lone 'r' (Reject?)"); d.send(b"r"); d.pump(1.2); d.snap("after 'r'")
print(">>> file exists (harmless either way):", os.path.exists(OUT))
print(">>> still showing permission:", ("Reject" in d.text()) or ("Allow" in d.text()))

d.send(b"\x1b"); d.pump(0.5); d.close()
print("workdir:", work)
