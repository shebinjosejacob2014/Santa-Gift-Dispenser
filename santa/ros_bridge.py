"""RDK TROS PerceptionTargets -> Santa's people, using only faces and hands.

The RDK publishes every body, head, face and hand as its own target. Santa ignores bodies:
each face (or head, when no face is found inside it) is one person, and every hand joins
the nearest face.
"""
import numpy as np

from santa.vision.types import Hand, Person

GESTURES = {2: "ThumbUp", 3: "Victory", 4: "Mute", 5: "Palm", 11: "Okay", 12: "ThumbLeft",
            13: "ThumbRight", 14: "Awesome"}


def _box(r):
    x, y, w, h = r.rect.x_offset, r.rect.y_offset, r.rect.width, r.rect.height
    return (float(x), float(y), float(x + w), float(y + h))


def _centre(b):
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def _inside(pt, b):
    return b[0] <= pt[0] <= b[2] and b[1] <= pt[1] <= b[3]


def all_hands(msg) -> list:
    """Every hand in the message, face or no face (a raised hand often hides the face)."""
    out = []
    for t in msg.targets:
        hand_kps = [np.array([[q.x, q.y] for q in p.point], np.float32)
                    for p in t.points if p.type == "hand_kps" and len(p.point) >= 21]
        gestures = [GESTURES.get(int(a.value)) for a in t.attributes if a.type == "gesture" and int(a.value)]
        i = 0
        for r in t.rois:
            if r.type == "hand":
                out.append(Hand(box=_box(r), kps=hand_kps[i] if i < len(hand_kps) else None,
                                gesture=gestures[i] if i < len(gestures) else None))
                i += 1
    return out


def to_people(msg, recent_faces=None) -> list:
    """recent_faces: face boxes seen moments ago, used when a hand in front of the face hides it."""
    faces, heads, hands = [], [], []
    for t in msg.targets:
        hand_kps = [np.array([[q.x, q.y] for q in p.point], np.float32)
                    for p in t.points if p.type == "hand_kps" and len(p.point) >= 21]
        gestures = [GESTURES.get(int(a.value)) for a in t.attributes if a.type == "gesture" and int(a.value)]
        i = 0
        for r in t.rois:
            if r.type == "face":
                faces.append(_box(r))
            elif r.type == "head":
                heads.append(_box(r))
            elif r.type == "hand":
                hands.append(Hand(box=_box(r), kps=hand_kps[i] if i < len(hand_kps) else None,
                                  gesture=gestures[i] if i < len(gestures) else None))
                i += 1
    # a head with a face inside it is the same person: keep the face (tighter crop for age)
    lone_heads = [h for h in heads if not any(_inside(_centre(f), h) for f in faces)]
    boxes = faces + lone_heads
    if not boxes and hands and recent_faces:
        boxes = list(recent_faces)
    people = [Person(box=b, score=1.0, head=b) for b in boxes]
    for h in hands:
        if not people:
            break
        hx, hy = _centre(h.box)
        nearest = min(people, key=lambda p: (_centre(p.box)[0] - hx) ** 2 + (_centre(p.box)[1] - hy) ** 2)
        nearest.hands.append(h)
    return people
