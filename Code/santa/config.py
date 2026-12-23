"""Config loading: built-in defaults deep-merged with config.yaml."""
import copy
import os

import yaml

DEFAULTS = {
    "servo": {
        "arm1_pin": 32, "arm2_pin": 33,
        "arm1_pwm": {"chip": 0, "channel": 0},
        "arm2_pwm": {"chip": 0, "channel": 1},
        "arm1_rest": 180, "arm2_rest": 0,
        "min_us": 500, "max_us": 2500,
        "step_deg": 2, "step_ms": 20, "pause_ms": 500, "arm1_hold_ms": 3000, "arm1_out": 20, "arm2_out": 160,
        "fakeout_deg": 90, "fakeout_hold_ms": 800,
    },
    "camera": {"device": 0, "width": 640, "height": 480},
    "game": {
        "wake_face_frac": 0.13, "wake_s": 1.0, "scan_s": 4.0, "leave_s": 2.5, "cooldown_s": 3.0,
        "kid_age": 16, "read_s": 1.5, "max_read_s": 3.0, "win_by_round": 2,
        "beckon_every_s": 60.0, "speech_max_s": 10.0,
    },
    "age": {"nudge_years": 5, "min": 3, "models_dir": "models"},
    "voice": {"model": "voices/en_US-joe-medium.onnx", "cache_dir": "cache"},
    "wake_word": {"enabled": False},
}


def _merge(base: dict, over: dict) -> dict:
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load_config(path: str = "config.yaml") -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    if os.path.exists(path):
        with open(path) as f:
            _merge(cfg, yaml.safe_load(f) or {})
    return cfg
