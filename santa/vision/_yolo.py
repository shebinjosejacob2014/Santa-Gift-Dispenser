"""Shared BPU YOLO11 plumbing (adapted from D-Robotics RDK samples, Apache-2.0)."""
import hbm_runtime
import numpy as np

from santa.vision import rdk_post as post
from santa.vision import rdk_pre as pre


class YoloBase:
    strides = [8, 16, 32]
    anchor_sizes = [80, 40, 20]

    def __init__(self, path: str, score: float = 0.4, nms: float = 0.7, bpu_cores=(0,)):
        self.model = hbm_runtime.HB_HBMRuntime(path)
        self.name = self.model.model_names[0]
        self.inputs = self.model.input_names[self.name]
        self.outputs = self.model.output_names[self.name]
        self.quants = self.model.output_quants[self.name]
        shape = self.model.input_shapes[self.name][self.inputs[0]]
        self.H, self.W = shape[2], shape[3]
        self.conf_raw = -np.log(1 / score - 1)
        self.nms = nms
        self.resize_type = 1
        self.dfl = np.arange(16, dtype=np.float32)[np.newaxis, np.newaxis, :]
        try:
            self.model.set_scheduling_params(bpu_cores={self.name: list(bpu_cores)})
        except Exception:
            pass

    def _run(self, bgr):
        img = pre.resized_image(bgr, self.W, self.H, self.resize_type)
        y, uv = pre.bgr_to_nv12_planes(img)
        nv12 = np.concatenate((y.reshape(-1), uv.reshape(-1))).reshape((1, self.H * 3 // 2, self.W, 1))
        out = self.model.run({self.name: {self.inputs[0]: nv12}})[self.name]
        return post.dequantize_outputs(out, self.quants)
