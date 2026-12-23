import numpy as np

from santa.vision.types import Person

# COCO: 0 nose, 1 l_eye, 2 r_eye, 3 l_ear, 4 r_ear


def person(face_conf=0.9):
    k = np.zeros((17, 3), np.float32)
    k[0] = (100, 100, face_conf)
    k[1] = (110, 90, face_conf)
    k[2] = (90, 90, face_conf)
    k[3] = (120, 95, face_conf)
    k[4] = (80, 95, face_conf)
    return Person(box=(50, 60, 150, 400), score=0.9, kpts=k)


def test_head_box_contains_nose_and_scales_with_ears():
    x1, y1, x2, y2 = person().head_box()
    assert x1 < 100 < x2 and y1 < 100 < y2
    assert abs((x2 - x1) - 2.2 * 40) < 1e-3


def test_head_box_none_when_face_not_visible():
    assert person(face_conf=0.1).head_box() is None


def test_height_frac():
    assert abs(person().height_frac(680) - 0.5) < 1e-6
