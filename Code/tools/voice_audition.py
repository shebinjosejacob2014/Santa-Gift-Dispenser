#!/usr/bin/env python3
"""Play the same Santa line in each candidate voice: python3 tools/voice_audition.py [line]"""
import glob
import io
import os
import subprocess
import sys
import time
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from santa.santa_fx import clear_voice  # noqa: E402
from piper.voice import PiperVoice  # noqa: E402

LINE = sys.argv[1] if len(sys.argv) > 1 else (
    "Ho... ho... ho! Merry Christmas! Have you been nice this year? "
    "Grown-ups play a game with Santa. Rock, paper, scissors!")
OUT = "/tmp/santa_audition"
os.makedirs(OUT, exist_ok=True)


def synth(voice, text, length_scale=1.12):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        voice.synthesize(text, w, length_scale=length_scale, sentence_silence=0.35)
    buf.seek(0)
    with wave.open(buf, "rb") as r:
        sr = r.getframerate()
        x = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(np.float64) / 32768
    return x, sr


def save(path, y, sr):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


models = sorted(glob.glob(os.path.join(ROOT, "voices", "*.onnx")))
for i, m in enumerate(models, 1):
    name = os.path.basename(m).replace(".onnx", "")
    v = PiperVoice.load(m)
    t = time.time()
    x, sr = synth(v, f"Voice number {i}. " + LINE)
    y = clear_voice(x, sr)
    path = f"{OUT}/{i}_{name}.wav"
    save(path, y, sr)
    print(f"Voice {i}: {name}  (render+fx {time.time() - t:.1f}s, {len(y) / sr:.1f}s audio)", flush=True)
    subprocess.run(["aplay", "-q", path])
    time.sleep(1.2)
