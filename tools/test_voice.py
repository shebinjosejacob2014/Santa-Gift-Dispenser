#!/usr/bin/env python3
"""Speak a line: python3 tools/test_voice.py "Ho ho ho" """
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from santa.config import load_config  # noqa: E402
from santa.voice import Voice  # noqa: E402

cfg = load_config()["voice"]
v = Voice(cfg["model"], cfg["cache_dir"])
v.sfx("jingle")
v.say(sys.argv[1] if len(sys.argv) > 1 else "Ho ho ho! Merry Christmas!")
while v.busy:
    time.sleep(0.1)
print("played")
