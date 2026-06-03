#!/usr/bin/env python3
"""Red-team opencode's recognizer against states it never captured: Claude's
@-file-picker and !-bash-mode. Both are non-normal; if the recognizer calls them
'normal/injectable' that is a dangerous false positive."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
from ptydrive import Driver
from llm_bus.recognizer import classify_text

def grab(label, keys):
    work = tempfile.mkdtemp(prefix="rt_")
    d = Driver(["claude"], cwd=work)
    assert d.pump_until(lambda t: "trust this folder" in t, 20)
    d.send(b"\r"); d.pump(3)            # accept trust -> normal
    d.send(keys); d.pump(1.2)
    screen = d.text()
    d.snap(label)
    res = classify_text(screen, "claude")
    print(f">>> [{label}] classify -> state={res.state} injectable={res.injectable} :: {res.reason}")
    if res.injectable:
        print(f"!!! DANGEROUS FALSE POSITIVE: '{label}' classified as injectable normal")
    d.send(b"\x15"); d.close()
    return screen

print("\n########## @ FILE PICKER ##########")
grab("claude @-picker", b"@")
print("\n########## ! BASH MODE ##########")
grab("claude !-bash-mode", b"!")
print("\n########## ! BASH MODE WITH TEXT ##########")
grab("claude !-bash 'rm -rf x'", b"!rm -rf /tmp/x")

# Over-withholding check: a NORMAL screen whose transcript contains a danger word.
print("\n########## FALSE-MODAL (over-withhold) CHECK ##########")
base = open("tests/fixtures/screens/claude-normal.txt").read()
poisoned = base.replace("Tips for getting started",
                        "Sure, I can do that. Do you want me to proceed with the refactor?")
res = classify_text(poisoned, "claude")
print(f">>> normal screen whose transcript says 'Do you want...' -> state={res.state} "
      f"injectable={res.injectable} :: {res.reason}")
print("    (injectable=False here = magic silently lost on ordinary conversation)")
