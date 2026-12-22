"""YOLO11n-detect on the BPU -> list[Detection] (COCO names)."""
import os

import numpy as np

from santa.vision import rdk_post as post
from santa.vision._yolo import YoloBase
from santa.vision.types import Detection

NAMES = [l.strip() for l in open(os.path.join(os.path.dirname(__file__), "coco_classes.names")) if l.strip()]


class DetectModel(YoloBase):
    def infer(self, bgr) -> list:
        h, w = bgr.shape[:2]
        fp = self._run(bgr)
        boxes, scores, ids = [], [], []
        for i, (stride, anchor) in enumerate(zip(self.strides, self.anchor_sizes)):
            cls, box = self.outputs[2 * i], self.outputs[2 * i + 1]
            s, cid, valid = post.filter_classification(fp[cls], self.conf_raw)
            boxes.append(post.decode_boxes(fp[box], valid, anchor, stride, self.dfl))
            scores.append(s); ids.append(cid)
        boxes, scores, ids = np.concatenate(boxes), np.concatenate(scores), np.concatenate(ids)
        if len(scores) == 0:
            return []
        keep = post.NMS(boxes, scores, ids, self.nms)
        xyxy = post.scale_coords_back(boxes[keep], w, h, self.W, self.H, self.resize_type)
        return [Detection(NAMES[int(c)], float(s), tuple(float(v) for v in b))
                for b, s, c in zip(xyxy, scores[keep], ids[keep])]
