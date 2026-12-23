from types import SimpleNamespace as NS

from santa.ros_bridge import to_people


def roi(t, x, y, w, h):
    return NS(type=t, rect=NS(x_offset=x, y_offset=y, width=w, height=h), confidence=0.9)


def pts(t, xy):
    return NS(type=t, point=[NS(x=x, y=y, z=0.0) for x, y in xy], confidence=[0.9] * len(xy))


def tgt(rois, points=(), attrs=()):
    return NS(type="person", track_id=1, rois=list(rois), points=list(points), attributes=list(attrs))


def msg(*targets):
    return NS(targets=list(targets))


def hand_t(x, y, gesture=None, kps=True):
    attrs = [NS(type="gesture", value=float(gesture))] if gesture else []
    points = [pts("hand_kps", [(x + i, y + i) for i in range(21)])] if kps else []
    return tgt([roi("hand", x, y, 40, 40)], points, attrs)


def test_people_are_faces_only():
    people = to_people(msg(tgt([roi("body", 0, 0, 300, 470)]), tgt([roi("face", 100, 40, 60, 70)])))
    assert len(people) == 1
    p = people[0]
    assert p.box == (100, 40, 160, 110) and p.head_box() == (100, 40, 160, 110)
    assert abs(p.height_frac(480) - 70 / 480) < 1e-6


def test_head_used_when_no_face():
    p = to_people(msg(tgt([roi("head", 90, 30, 80, 90)])))[0]
    assert p.box == (90, 30, 170, 120)


def test_face_and_head_of_same_person_count_once():
    people = to_people(msg(tgt([roi("head", 90, 30, 80, 90)]), tgt([roi("face", 100, 45, 60, 65)])))
    assert len(people) == 1 and people[0].box == (100, 45, 160, 110)


def test_hands_attach_to_nearest_face():
    people = to_people(msg(tgt([roi("face", 100, 40, 60, 70)]), tgt([roi("face", 400, 40, 60, 70)]),
                           hand_t(420, 200, gesture=2)))
    left, right = sorted(people, key=lambda p: p.box[0])
    assert left.hands == [] and len(right.hands) == 1
    h = right.hands[0]
    assert h.gesture == "ThumbUp" and h.kps.shape == (21, 2) and h.box == (420, 200, 460, 240)


def test_hand_without_kps_or_gesture():
    p = to_people(msg(tgt([roi("face", 100, 40, 60, 70)]), hand_t(120, 200, kps=False)))[0]
    assert p.hands[0].kps is None and p.hands[0].gesture is None


def test_no_face_means_nobody():
    assert to_people(msg(tgt([roi("body", 0, 0, 300, 470)]), hand_t(10, 10, gesture=5))) == []


def test_all_hands_without_any_face():
    from santa.ros_bridge import all_hands
    hs = all_hands(msg(tgt([roi("body", 0, 0, 300, 470)]), hand_t(10, 10, gesture=2)))
    assert len(hs) == 1 and hs[0].gesture == "ThumbUp"
