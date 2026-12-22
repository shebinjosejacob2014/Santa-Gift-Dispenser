import numpy as np

from santa.santa_fx import clear_voice

SR = 22050


def speechlike():
    t = np.arange(SR * 2) / SR
    loud = 0.9 * np.sin(2 * np.pi * 220 * t[:SR])
    quiet = 0.05 * np.sin(2 * np.pi * 220 * t[SR:])
    return np.concatenate([loud, quiet])


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)))


def test_quiet_parts_are_lifted():
    x = speechlike()
    y = clear_voice(x, SR)
    before = rms(x[SR + 2000:]) / rms(x[:SR])
    after = rms(y[SR + 2000:]) / rms(y[:SR])
    assert after > 2 * before


def test_level_and_length():
    x = speechlike()
    y = clear_voice(x, SR)
    assert len(y) == len(x) and np.abs(y).max() <= 0.95 + 1e-6


def test_silence_is_safe():
    y = clear_voice(np.zeros(SR // 2), SR)
    assert len(y) == SR // 2 and np.isfinite(y).all()
