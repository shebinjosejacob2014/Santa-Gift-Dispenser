#!/usr/bin/env python3
"""Speak a generated kid visit and adult game through the speaker: python3 tools/demo_voice.py [seed]"""
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from santa.config import load_config  # noqa: E402
from santa.speech import Speech  # noqa: E402
from santa.voice import Voice  # noqa: E402

seed = int(sys.argv[1]) if len(sys.argv) > 1 else int(time.time())
rng = random.Random(seed)
sp = Speech(rng=rng)
cfg = load_config()["voice"]
v = Voice(cfg["model"], cfg["cache_dir"])
ctx = dict(time_of_day="evening", gifts_today=rng.randint(1, 15), visitors_today=rng.randint(2, 30), streak=0)
throws = ["rock", "paper", "scissors"]
p, s = rng.choice(throws), rng.choice(throws)
beats = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
res = "rps_tie" if p == s else ("rps_win" if beats[p] == s else "rps_lose")

script = [
    ("sfx", "ding"), ("say", "wake", ctx), ("sfx", "drumroll"),
    ("say", "kid_welcome", ctx), ("say", "dispense_kid", ctx), ("sfx", "jingle"), ("say", "bye_kid", ctx),
    ("pause",),
    ("sfx", "ding"), ("say", "wake", ctx), ("say", "roast", dict(ctx, age=rng.randint(28, 60), object=rng.choice([None, "cup", "cell phone"]))),
    ("say", "rps_rules", ctx), ("say", "countdown", ctx),
    ("say", res, dict(ctx, throw=p, santa_throw=s)),
]
if res == "rps_win":
    script += [("say", "fakeout", ctx), ("say", "fakeout_turn", ctx), ("sfx", "jingle"), ("say", "bye_winner", ctx)]
else:
    script += [("say", "rematch", ctx), ("say", "countdown", ctx)]

print(f"seed {seed}: player {p} vs santa {s} -> {res}")
lines = []
for step in script:
    if step[0] == "say":
        lines.append(sp.say(step[1], **step[2]))
print("rendering ahead...", flush=True)
v.prewarm(lines)
it = iter(lines)
for step in script:
    if step[0] == "sfx":
        v.sfx(step[1])
    elif step[0] == "pause":
        while v.busy:
            time.sleep(0.05)
        time.sleep(1.5)
    else:
        line = next(it)
        print("  SANTA:", line, flush=True)
        v.say(line)
while v.busy:
    time.sleep(0.1)
