import cv2
import numpy as np
from types import SimpleNamespace as NS

from santa.ros_vision import RosVision


def test_handles_messages_without_ros():
    v = RosVision(node_factory=None)
    face = NS(type="face", rect=NS(x_offset=10, y_offset=10, width=60, height=70), confidence=1.0)
    v.on_perception(NS(targets=[NS(type="person", track_id=1, rois=[face], points=[], attributes=[])]))
    ok, jpg = cv2.imencode(".jpg", np.full((48, 64, 3), 128, np.uint8))
    v.on_image(NS(data=jpg.tobytes()))
    people, frame, ts = v.latest()
    assert len(people) == 1 and frame.shape == (48, 64, 3) and ts > 0 and v.ok


def test_stale_perception_is_not_ok():
    v = RosVision(node_factory=None, stale_s=0.0)
    assert v.ok is False
    assert v.latest()[0] == []


def test_santa_view_labels_hands_and_faces():
    from santa.ros_vision import santa_view

    def roi(t, x, y, w, h):
        return NS(type=t, rect=NS(x_offset=x, y_offset=y, width=w, height=h), confidence=1.0)

    fist = [[100, 200]] + [[100 + (i % 4) * 2, 190 - (i % 4)] for i in range(1, 21)]
    from tests.test_hands import hand, NONE
    fist = hand(NONE).tolist()
    msg = NS(header=NS(), targets=[
        NS(type="person", track_id=1, rois=[roi("face", 10, 10, 60, 70)], points=[], attributes=[]),
        NS(type="person", track_id=2, rois=[roi("hand", 100, 150, 50, 60)],
           points=[NS(type="hand_kps", point=[NS(x=x, y=y, z=0.0) for x, y in fist], confidence=[1.0] * 21)],
           attributes=[]),
        NS(type="person", track_id=3, rois=[roi("hand", 300, 150, 50, 60)], points=[],
           attributes=[NS(type="gesture", value=5.0)]),
    ])
    out = santa_view(msg, "rps_read")
    types = [r.type for t in out.targets for r in t.rois]
    assert "face | rps_read" in types
    assert "hand: rock" in types and "hand: paper (Palm)" in types
    assert msg.targets[1].rois[0].type == "hand"  # original message untouched


def test_hand_hiding_the_face_still_belongs_to_that_face():
    # real shape from the board: thumb next to the face hides it; message has body + hand(ThumbUp), no face
    v = RosVision(node_factory=None)
    face = NS(type="face", rect=NS(x_offset=470, y_offset=80, width=90, height=110), confidence=1.0)
    v.on_perception(NS(targets=[NS(type="person", track_id=1, rois=[face], points=[], attributes=[])]))
    body = NS(type="body", rect=NS(x_offset=440, y_offset=34, width=198, height=444), confidence=1.0)
    hand = NS(type="hand", rect=NS(x_offset=529, y_offset=99, width=103, height=157), confidence=1.0)
    v.on_perception(NS(targets=[NS(type="person", track_id=1, rois=[body], points=[], attributes=[]),
                                NS(type="person", track_id=2, rois=[hand], points=[],
                                   attributes=[NS(type="gesture", value=2.0)])]))
    people, _, _ = v.latest()
    assert len(people) == 1 and people[0].hands and people[0].hands[0].gesture == "ThumbUp"


def test_remembered_face_expires():
    import time as _t
    v = RosVision(node_factory=None, face_memory_s=0.05)
    face = NS(type="face", rect=NS(x_offset=10, y_offset=10, width=60, height=70), confidence=1.0)
    v.on_perception(NS(targets=[NS(type="person", track_id=1, rois=[face], points=[], attributes=[])]))
    _t.sleep(0.1)
    hand = NS(type="hand", rect=NS(x_offset=20, y_offset=90, width=40, height=40), confidence=1.0)
    v.on_perception(NS(targets=[NS(type="person", track_id=2, rois=[hand], points=[], attributes=[])]))
    assert v.latest()[0] == []
