"""Hand shape -> rock / paper / scissors / thumbs_up / thumbs_down.

RDK's gestureDet names Palm, Victory and ThumbUp directly; fist (rock) and thumbs-down are
not in its list, so they are judged from the 21 hand keypoints (MediaPipe order:
0 wrist, thumb 1-4, index 5-8, middle 9-12, ring 13-16, pinky 17-20).
"""
from collections import Counter

import numpy as np

RDK_MAP = {"Palm": "paper", "Victory": "scissors", "ThumbUp": "thumbs_up"}
FINGERS = {"index": (5, 6, 8), "middle": (9, 10, 12), "ring": (13, 14, 16), "pinky": (17, 18, 20)}


def _d(a, b):
    return float(np.linalg.norm(np.asarray(a, np.float32) - np.asarray(b, np.float32)))


def finger_states(k):
    """Which fingers are stretched out, judged by tip distance from the wrist."""
    wrist = k[0]
    out = {}
    for name, (mcp, pip, tip) in FINGERS.items():
        out[name] = _d(wrist, k[tip]) > 1.15 * _d(wrist, k[pip])
    scale = max(_d(wrist, k[9]), 1e-3)  # palm size
    # thresholds tuned on real board frames: a raised thumb measured 0.72-1.24 palm-widths from the index knuckle
    out["thumb"] = _d(k[4], k[5]) > 0.6 * scale and _d(wrist, k[4]) > 1.05 * _d(wrist, k[3])
    return out


def classify(k, rdk_gesture=None):
    if rdk_gesture in RDK_MAP:
        return RDK_MAP[rdk_gesture]
    if k is None or len(k) < 21:
        return None
    k = np.asarray(k, np.float32)[:, :2]
    s = finger_states(k)
    up = [f for f in FINGERS if s[f]]
    if not up:
        if s["thumb"]:
            v = k[4] - k[2]
            n = max(np.linalg.norm(v), 1e-3)
            if v[1] < -0.6 * n:
                return "thumbs_up"
            if v[1] > 0.6 * n:
                return "thumbs_down"
        return "rock"
    if set(up) == {"index", "middle"}:
        return "scissors"
    if len(up) == 4:
        return "paper"
    return None


def vote(labels, need: float = 0.5):
    """Majority label over a read window, or None if no label reaches `need` of all frames."""
    if not labels:
        return None
    counts = Counter(l for l in labels if l)
    if not counts:
        return None
    label, n = counts.most_common(1)[0]
    return label if n / len(labels) >= need else None


def rps_throw(k, rdk_gesture=None):
    """Rock-paper-scissors reading for the raised hand. The RDK names paper (Palm) and scissors (Victory)
    reliably but has no fist, so any other hand counts as rock — unless its points clearly show an open
    hand or two fingers. (Labelled recording: paper 116/116, scissors 10/10, rock rule alone 82/111.)"""
    if rdk_gesture == "Palm":
        return "paper"
    if rdk_gesture == "Victory":
        return "scissors"
    if rdk_gesture:  # ThumbUp, Okay, 666 ... : a sign, not a throw
        return None
    if k is None:
        return None
    judged = classify(k, None)
    if judged in ("thumbs_up", "thumbs_down"):
        return None
    return judged if judged in ("paper", "scissors") else "rock"
