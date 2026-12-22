"""Offline age estimate: YuNet face detect + Caffe age_net, in a worker process."""
import multiprocessing as mp
import os
import queue
import statistics

import cv2
import numpy as np

BUCKET_MID = [1, 5, 10, 17, 28, 40, 50, 70]  # (0-2) (4-6) (8-12) (15-20) (25-32) (38-43) (48-53) (60-100)
MEAN = (78.4263377603, 87.7689143744, 114.895847746)


def nudge(age: float, years: int = 5, floor: int = 3) -> int:
    """Flattering display age: a few years younger, never below floor."""
    return max(int(round(age)) - years, floor)


def bracket(age: int) -> str:
    if age < 13:
        return "child"
    if age < 20:
        return "teen"
    if age < 35:
        return "young_adult"
    if age < 60:
        return "adult"
    return "elder"


def vote(ages: list):
    return statistics.median(ages) if ages else None


class AgeEstimator:
    def __init__(self, models_dir: str = "models"):
        self.face = cv2.FaceDetectorYN.create(
            os.path.join(models_dir, "face_detection_yunet_2023mar.onnx"), "", (320, 320), 0.6)
        self.net = cv2.dnn.readNetFromCaffe(os.path.join(models_dir, "age_deploy.prototxt"),
                                            os.path.join(models_dir, "age_net.caffemodel"))

    def estimate(self, crop):
        """Expected age (bucket-probability weighted) or None if no face in crop."""
        h, w = crop.shape[:2]
        if h < 24 or w < 24:
            return None
        self.face.setInputSize((w, h))
        _, faces = self.face.detect(crop)
        if faces is None or len(faces) == 0:
            return None
        x, y, fw, fh = faces[0][:4]
        pad = 0.25
        x1, y1 = int(max(x - pad * fw, 0)), int(max(y - pad * fh, 0))
        x2, y2 = int(min(x + (1 + pad) * fw, w)), int(min(y + (1 + pad) * fh, h))
        face = crop[y1:y2, x1:x2]
        if face.size == 0:
            return None
        blob = cv2.dnn.blobFromImage(face, 1.0, (227, 227), MEAN, swapRB=False)
        self.net.setInput(blob)
        p = self.net.forward()[0]
        return float(np.dot(p, BUCKET_MID))


def _serve(factory, inq, outq):
    est = None
    try:
        est = factory()
    except Exception:
        pass
    while True:
        crops = inq.get()
        if crops is None:
            return
        res = []
        for c in crops:
            try:
                res.append(None if est is None else est.estimate(c))
            except Exception:
                res.append(None)
        outq.put(res)


class AgeWorker:
    """Runs face+age on CPU cores away from the UI/BPU loop."""

    def __init__(self, models_dir: str = "models", estimator_factory=None):
        factory = estimator_factory or _Factory(models_dir)
        self.inq, self.outq = mp.Queue(), mp.Queue()
        self.proc = mp.Process(target=_serve, args=(factory, self.inq, self.outq), daemon=True)
        self.proc.start()

    def submit(self, face_crops: list):
        while not self.outq.empty():  # drop stale answers
            try:
                self.outq.get_nowait()
            except queue.Empty:
                break
        self.inq.put([np.ascontiguousarray(c) for c in face_crops])

    def result(self, timeout: float = 0.0):
        """List of age (float) or None per crop; None if not ready yet."""
        try:
            return self.outq.get(timeout=timeout) if timeout > 0 else self.outq.get_nowait()
        except queue.Empty:
            return None

    def close(self):
        try:
            self.inq.put(None)
            self.proc.join(timeout=2)
        finally:
            if self.proc.is_alive():
                self.proc.terminate()


class _Factory:
    def __init__(self, models_dir):
        self.models_dir = models_dir

    def __call__(self):
        return AgeEstimator(self.models_dir)
