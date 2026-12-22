#!/usr/bin/env python3
"""Manual servo check: python3 tools/test_servos.py --rest|--fakeout|--dispense [--mock]"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from santa.config import load_config  # noqa: E402
from santa.servos import make_dispenser  # noqa: E402

ap = argparse.ArgumentParser()
g = ap.add_mutually_exclusive_group(required=True)
g.add_argument("--rest", action="store_true")
g.add_argument("--fakeout", action="store_true")
g.add_argument("--dispense", action="store_true")
ap.add_argument("--mock", action="store_true")
a = ap.parse_args()
cfg = load_config(os.path.join(os.path.dirname(__file__), "..", "config.yaml"))["servo"]
with make_dispenser(cfg, mock=a.mock) as d:
    d.rest()
    if a.fakeout:
        print("fake-out..."); d.fake_out()
    if a.dispense:
        print("dispensing..."); d.dispense()
print("done, servos at rest")
