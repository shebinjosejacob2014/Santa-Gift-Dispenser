#!/usr/bin/env python3
"""Labelled hand recording: Santa calls out shapes; hand boxes + 21 points are saved with the label.
No images are stored. python3 tools/record_gestures.py [rounds] -> logs/gestures_labelled.jsonl"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from santa.config import load_config  # noqa: E402
from santa.ros_vision import RosVision  # noqa: E402
from santa.voice import Voice  # noqa: E402

rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 2
plan = [("rock", "Show me ROCK! Make a fist!"), ("paper", "Now PAPER! Open hand!"),
        ("scissors", "Now SCISSORS! Two fingers!")] * rounds
cfg = load_config()["voice"]
voice = Voice(cfg["model"], cfg["cache_dir"])
voice.prewarm([p for _, p in plan] + ["Hand up near your face, nice and steady. Here we go!", "All done, thank you!"])
vision = RosVision()
vision.start()
out = open("logs/gestures_labelled.jsonl", "w", buffering=1)


def wait_voice():
    while voice.busy:
        time.sleep(0.05)


voice.say("Hand up near your face, nice and steady. Here we go!")
wait_voice()
for label, prompt in plan:
    voice.say(prompt)
    wait_voice()
    end, last = time.time() + 8, None
    while time.time() < end:
        people, _, _ = vision.latest()
        for p in people:
            for h in p.hands:
                rec = (h.box, h.gesture, None if h.kps is None else h.kps.round(1).tolist())
                if rec != last:
                    out.write(json.dumps({"t": time.time(), "label": label, "face": p.box, "hand": h.box,
                                          "gesture": h.gesture, "kps": rec[2]}) + "\n")
                    last = rec
        time.sleep(0.03)
voice.say("All done, thank you!")
wait_voice()
vision.stop()
voice.close()
print("saved", sum(1 for _ in open("logs/gestures_labelled.jsonl")), "hand frames")
