#!/usr/bin/env python3
import os, tempfile, time, sys
sys.path.insert(0, os.path.dirname(__file__))
from ptydrive import Driver
work = tempfile.mkdtemp(prefix="llmbus_oc_")
d = Driver(["opencode"], cwd=work)
d.pump(7); d.snap("opencode startup t=7s")
d.pump(3); d.snap("opencode startup t=10s")
d.close(); print("workdir:", work)
