#!/usr/bin/env python3
"""Live probe: what Santa's own vision code sees, per frame. python3 tools/probe_hands.py [seconds]"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from santa.hands import classify  # noqa: E402
from santa.ros_vision import RosVision  # noqa: E402

v = RosVision()
v.start()
end = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 40)
out = open("/tmp/probe_hands.txt", "w", buffering=1)
last = None
while time.time() < end:
    people, frame, ts = v.latest()
    key = tuple((p.box, tuple((h.box, h.gesture) for h in p.hands)) for p in people)
    if key != last:
        last = key
        desc = []
        for p in people:
            hs = [f"{h.gesture or '-'}->{classify(h.kps, h.gesture)}" for h in p.hands]
            desc.append(f"face h={int(p.box[3] - p.box[1])} hands[{', '.join(hs)}]")
        out.write(f"{time.time():.2f} {' | '.join(desc) or 'nobody'}\n")
    time.sleep(0.02)
v.stop()
