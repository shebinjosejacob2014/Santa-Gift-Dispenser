"""Vision result types shared by the RDK bridge, age crops and the game."""
from dataclasses import dataclass, field
from typing import Optional, Tuple

import numpy as np

Box = Tuple[float, float, float, float]  # x1, y1, x2, y2

NOSE, L_EYE, R_EYE, L_EAR, R_EAR = 0, 1, 2, 3, 4
L_SHO, R_SHO, L_ELB, R_ELB, L_WRI, R_WRI = 5, 6, 7, 8, 9, 10
L_HIP, R_HIP, L_KNE, R_KNE, L_ANK, R_ANK = 11, 12, 13, 14, 15, 16
KPT_CONF = 0.3


@dataclass
class Hand:
    box: Box
    kps: Optional[np.ndarray] = field(default=None, repr=False)  # (21, 2) or None
    gesture: Optional[str] = None  # RDK gestureDet name, e.g. "Palm"


@dataclass
class Person:
    box: Box
    score: float
    kpts: Optional[np.ndarray] = field(default=None, repr=False)  # (17, 3) x, y, conf in COCO order
    head: Optional[Box] = None
    hands: list = field(default_factory=list)

    def height_frac(self, frame_h: int) -> float:
        return (self.box[3] - self.box[1]) / float(frame_h)

    def visible(self, i: int) -> bool:
        return self.kpts is not None and float(self.kpts[i, 2]) >= KPT_CONF

    def head_box(self) -> Optional[Box]:
        if self.head is not None:
            return self.head
        if self.kpts is None:
            return None
        face = [i for i in (NOSE, L_EYE, R_EYE, L_EAR, R_EAR) if self.visible(i)]
        if not face:
            return None
        pts = self.kpts[face, :2]
        cx, cy = pts.mean(axis=0)
        if self.visible(L_EAR) and self.visible(R_EAR):
            w = 2.2 * abs(self.kpts[L_EAR, 0] - self.kpts[R_EAR, 0])
        elif self.visible(L_EYE) and self.visible(R_EYE):
            w = 3.5 * abs(self.kpts[L_EYE, 0] - self.kpts[R_EYE, 0])
        else:
            w = 0.6 * (self.box[2] - self.box[0])
        w = max(float(w), 20.0)
        h = 1.25 * w
        return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


@dataclass
class Detection:
    name: str
    score: float
    box: Box
