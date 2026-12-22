"""Live vision from the RDK TROS pipeline: people/hands/gestures + JPEG frames, via ROS 2 topics."""
import copy
import os
import threading
import time

import cv2
import numpy as np

from santa.hands import classify
from santa.ros_bridge import GESTURES, all_hands, to_people

PERCEPTION_TOPIC = "/hobot_hand_gesture_detection"
IMAGE_TOPIC = "/image"
VIEW_TOPIC = "/santa_view"  # the web preview (port 8000) shows this: Santa's own reading of each frame


def santa_view(msg, status: str):
    """Copy of an RDK perception message relabelled with what Santa reads (hands) and his game step (faces)."""
    out = copy.deepcopy(msg)
    for t in out.targets:
        kps = [[[q.x, q.y] for q in p.point] for p in t.points if p.type == "hand_kps" and len(p.point) >= 21]
        names = [GESTURES.get(int(a.value)) for a in t.attributes if a.type == "gesture" and int(a.value)]
        i = 0
        for r in t.rois:
            if r.type == "hand":
                name = names[i] if i < len(names) else None
                label = classify(kps[i] if i < len(kps) else None, name) or "?"
                r.type = f"hand: {label}" + (f" ({name})" if name else "")
                i += 1
            elif r.type in ("face", "head"):
                r.type = f"{r.type} | {status}"
    return out


def _make_node(vision):
    import rclpy
    from ai_msgs.msg import PerceptionTargets
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import CompressedImage

    rclpy.init()
    node = rclpy.create_node("santa")
    node.create_subscription(PerceptionTargets, PERCEPTION_TOPIC, vision.on_perception, 10)
    node.create_subscription(CompressedImage, IMAGE_TOPIC, vision.on_image, qos_profile_sensor_data)
    vision.view_pub = node.create_publisher(PerceptionTargets, VIEW_TOPIC, 10)
    return node


class RosVision:
    def __init__(self, node_factory=_make_node, stale_s: float = 2.0, face_memory_s: float = 2.0):
        self.node_factory, self.stale_s, self.face_memory_s = node_factory, stale_s, face_memory_s
        self._faces, self._faces_t = [], 0.0
        self._lock = threading.Lock()
        self._people, self._hands, self._p_ts = [], [], 0.0
        self._jpeg, self._frame, self._f_ts = None, None, 0.0
        self._stop = threading.Event()
        self._thread = None
        self.node = None
        self.view_pub = None
        self.status = "starting"  # set by the app each tick: Santa's current game step
        self._last_view = 0.0
        self.stats = {"msgs": 0, "msgs_with_hands": 0, "lag_ms": None}
        self._dropped = 0

    # --- callbacks (also called directly in tests) ---
    def on_perception(self, msg):
        self.stats["msgs"] += 1
        try:
            st = msg.header.stamp
            self.stats["lag_ms"] = int((time.time() - (st.sec + st.nanosec / 1e9)) * 1000)
        except AttributeError:
            pass
        recent = self._faces if time.time() - self._faces_t <= self.face_memory_s else None
        people = to_people(msg, recent_faces=recent)
        faces_here = [r for t in msg.targets for r in t.rois if r.type in ("face", "head")]
        if faces_here and people:
            self._faces, self._faces_t = [p.box for p in people], time.time()
        self.stats["msgs_with_hands"] += any(p.hands for p in people)
        raw_hands = sum(r.type == "hand" for t in msg.targets for r in t.rois)
        if raw_hands and not any(p.hands for p in people) and self._dropped < 40:
            self._dropped += 1
            import json
            os.makedirs("logs", exist_ok=True)  # git ignores logs/, so a fresh copy has none
            with open("logs/dropped_hands.jsonl", "a") as f:
                f.write(json.dumps({"t": time.time(), "targets": [
                    {"type": t.type, "rois": [[r.type, r.rect.x_offset, r.rect.y_offset, r.rect.width, r.rect.height]
                                              for r in t.rois],
                     "points": [[p.type, len(p.point)] for p in t.points],
                     "attrs": [[a.type, float(a.value)] for a in t.attributes]} for t in msg.targets],
                    "parsed": [[list(p.box), len(p.hands)] for p in people]}) + "\n")
        now = time.time()
        if self.view_pub is not None and now - self._last_view >= 0.1:  # preview at 10 fps keeps Santa light
            self._last_view = now
            try:
                self.view_pub.publish(santa_view(msg, self.status))
            except Exception as e:
                print(f"[santa] view publish failed: {e}", flush=True)
        hands = all_hands(msg)
        with self._lock:
            self._people, self._hands, self._p_ts = people, hands, time.time()

    def on_image(self, msg):
        with self._lock:
            self._jpeg, self._frame, self._f_ts = bytes(msg.data), None, time.time()

    @property
    def ok(self) -> bool:
        return self._p_ts > 0 and time.time() - self._p_ts <= self.stale_s

    def latest(self):
        """(people, BGR frame or None, frame timestamp). Frames are decoded lazily."""
        with self._lock:
            if not self.ok:
                return [], None, 0.0
            if self._frame is None and self._jpeg is not None:
                self._frame = cv2.imdecode(np.frombuffer(self._jpeg, np.uint8), cv2.IMREAD_COLOR)
            return list(self._people), self._frame, self._f_ts

    def hands(self) -> list:
        """All hands in the latest message, attached to a face or not."""
        with self._lock:
            return list(self._hands) if self.ok else []

    def start(self):
        if self.node_factory is None:
            return
        self.node = self.node_factory(self)

        def spin():
            import rclpy
            from rclpy.executors import ExternalShutdownException
            try:
                while not self._stop.is_set() and rclpy.ok():
                    rclpy.spin_once(self.node, timeout_sec=0.1)
            except ExternalShutdownException:
                pass  # normal when the service is stopped

        self._thread = threading.Thread(target=spin, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        if self.node is not None:
            import rclpy
            self.node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()
