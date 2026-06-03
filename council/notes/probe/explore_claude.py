#!/usr/bin/env python3
"""Just spawn claude interactively in a throwaway dir and dump the startup screen
so we can learn the exact UI strings before driving it."""
import os, tempfile, time, sys
sys.path.insert(0, os.path.dirname(__file__))
from ptydrive import Driver

work = tempfile.mkdtemp(prefix="llmbus_probe_")
d = Driver(["claude"], cwd=work)
d.pump(6)
d.snap("startup (t=6s)")
# nudge nothing; just look. If a trust dialog is present we will see it.
d.pump(2)
d.snap("startup (t=8s)")
d.close()
print("workdir:", work)
