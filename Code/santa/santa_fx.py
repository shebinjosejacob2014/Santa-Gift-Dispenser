"""Santa voice finishing: compression so every word carries on a small speaker.

Listening tests on the board (2026-11-27): the plain Piper 'Joe' voice was clearer than any
pitch/formant 'Santa' effect, and a compressed, loud version was clearest of all.
"""
import numpy as np
from scipy.signal import lfilter


def clear_voice(x: np.ndarray, sr: int, thr: float = 0.12, ratio: float = 4.0,
                attack_s: float = 0.003, release_s: float = 0.08, level: float = 0.95) -> np.ndarray:
    """Normalise, compress (lift quiet syllables), soft-limit to `level`."""
    x = np.asarray(x, dtype=np.float64)
    peak = np.abs(x).max() if len(x) else 0.0
    if peak <= 1e-9:
        return np.zeros_like(x)
    x = x / peak
    a, r = np.exp(-1 / (attack_s * sr)), np.exp(-1 / (release_s * sr))
    rect = np.abs(x)
    env = np.empty_like(rect)
    e = 0.0
    for i, s in enumerate(rect):  # peak follower with separate attack/release
        e = a * e + (1 - a) * s if s > e else r * e + (1 - r) * s
        env[i] = e
    gain = np.where(env <= thr, 1.0, (thr + (env - thr) / ratio) / np.maximum(env, 1e-9))
    y = x * gain
    y = np.tanh(1.5 * y / np.abs(y).max()) / np.tanh(1.5)
    return y * level
