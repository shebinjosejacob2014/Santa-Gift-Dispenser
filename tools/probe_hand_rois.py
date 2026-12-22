"""Count hand rois per stage (detector, landmarks, gesture) with confidences, for N seconds."""
import collections, sys, time
import rclpy
from ai_msgs.msg import PerceptionTargets

TOPICS = ["/hobot_mono2d_body_detection", "/hobot_hand_lmk_detection", "/hobot_hand_gesture_detection"]


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 20
    rclpy.init()
    node = rclpy.create_node("probe_hand_rois")
    stats = {t: collections.Counter() for t in TOPICS}
    confs = {t: [] for t in TOPICS}

    def cb(topic):
        def f(msg):
            n = 0
            types = collections.Counter()
            for tg in msg.targets:
                for r in tg.rois:
                    types[r.type] += 1
                    if r.type == "hand":
                        n += 1
                        confs[topic].append(round(float(getattr(r, "confidence", -1)), 2))
            stats[topic]["msgs"] += 1
            stats[topic][f"hands={n}"] += 1
            stats[topic]["faces" if types.get("face") else "nofaces"] += 1
            stats[topic]["bodies" if types.get("body") else "nobodies"] += 1
        return f

    view = node.create_publisher(PerceptionTargets, "/santa_view", 10)
    for t in TOPICS:
        node.create_subscription(PerceptionTargets, t, cb(t), 10)
    # mirror detections to the web preview so the player can aim
    node.create_subscription(PerceptionTargets, TOPICS[-1], view.publish, 10)
    last = time.time()
    end = time.time() + secs
    while time.time() < end:
        rclpy.spin_once(node, timeout_sec=0.1)
        if time.time() - last >= 5:
            last = time.time()
            g = stats[TOPICS[0]]
            print(f"[{int(end - last)}s left] frames={g['msgs']} with_hand={g['msgs'] - g['hands=0']}", flush=True)
    for t in TOPICS:
        c = confs[t]
        print(t, dict(stats[t]))
        if c:
            c.sort()
            print("   hand conf min/median/max:", c[0], c[len(c) // 2], c[-1])
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
