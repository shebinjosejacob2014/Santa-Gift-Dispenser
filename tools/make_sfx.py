#!/usr/bin/env python3
"""Generate festive sfx into assets/sfx (no downloads). Jingle Bells (James Lord Pierpont, 1857) is public domain."""
import os
import wave

import numpy as np

SR = 22050
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sfx")
rng = np.random.default_rng(7)
NOTE = {"C3": 130.8, "F3": 174.6, "G3": 196.0, "A3": 220.0, "C4": 261.6, "D4": 293.7, "E4": 329.6, "F4": 349.2,
        "G4": 392.0, "A4": 440.0, "B4": 493.9, "C5": 523.3, "D5": 587.3, "E5": 659.3, "F5": 698.5, "G5": 784.0}


def glock(f, dur, vel=1.0):
    t = np.arange(int(SR * dur)) / SR
    env = np.exp(-t * 4.5) * np.minimum(t / 0.004, 1)
    return vel * env * (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 9)
                        + 0.15 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t * 14))


def soft(f, dur, vel=1.0):  # warm pad/bass
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(t / 0.02, 1) * np.exp(-t * 2.2)
    return vel * env * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t))


def sleigh(dur=0.18, vel=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for _ in range(6):  # a cluster of tiny jingle bells
        f = rng.uniform(4000, 7500)
        d = rng.uniform(0, 0.02)
        k = (t - d).clip(0)
        x += (t > d) * np.sin(2 * np.pi * f * k) * np.exp(-k * rng.uniform(35, 60))
    x += 0.25 * rng.normal(0, 1, n) * np.exp(-t * 40)
    return vel * x / 6


def mix(track, sound, at):
    i = int(at * SR)
    end = min(i + len(sound), len(track))
    track[i:end] += sound[:end - i]


def save(name, x):
    x = x / max(np.abs(x).max(), 1e-6) * 0.85
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def jingle_bells():
    q = 0.33  # quarter note (~180 bpm, bouncy)
    mel = [("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("E5", 1), ("E5", 2), ("E5", 1), ("G5", 1), ("C5", 1.5),
           ("D5", 0.5), ("E5", 4), ("F5", 1), ("F5", 1), ("F5", 1.5), ("F5", 0.5), ("F5", 1), ("E5", 1), ("E5", 1),
           ("E5", 0.5), ("E5", 0.5), ("G5", 1), ("G5", 1), ("F5", 1), ("D5", 1), ("C5", 4)]
    bass = [("C3", 4), ("C3", 4), ("C3", 2), ("G3", 2), ("C3", 4), ("F3", 4), ("C3", 4), ("G3", 4), ("C3", 4)]
    chords = [("E4", "G4"), ("E4", "G4"), ("E4", "G4"), ("E4", "G4"), ("F4", "A4"), ("E4", "G4"), ("F4", "B4"),
              ("E4", "G4")]
    total = sum(d for _, d in mel) * q + 1.5
    x = np.zeros(int(SR * total))
    t = 0.0
    for n, d in mel:
        mix(x, glock(NOTE[n], d * q + 0.6, 0.9), t)
        mix(x, glock(NOTE[n] / 2, d * q + 0.4, 0.25), t)  # octave double for sparkle
        t += d * q
    t = 0.0
    for n, d in bass:
        mix(x, soft(NOTE[n], d * q, 0.5), t)
        t += d * q
    for i, (a, b) in enumerate(chords):
        for k in range(2):
            at = (i * 4 + 1 + 2 * k) * q
            mix(x, soft(NOTE[a], q * 0.9, 0.18) + soft(NOTE[b], q * 0.9, 0.18), at)
    beat = 0.0
    while beat < total - 1.4:  # sleigh bells on every 8th, accent on beats
        mix(x, sleigh(0.18, 0.55 if (beat / (q / 2)) % 2 else 0.9), beat)
        beat += q / 2
    end = sum(d for _, d in mel) * q
    for k in range(6):  # "hey!" shake flourish
        mix(x, sleigh(0.25, 1.0), end + k * 0.05)
    mix(x, glock(NOTE["C5"] * 2, 1.2, 0.6), end)
    return x


os.makedirs(OUT, exist_ok=True)
save("jingle", jingle_bells())
q = 0.12
save("sleigh", np.concatenate([sleigh(0.12, 1.0) for _ in range(10)]))
t = np.arange(int(SR * 2.0)) / SR
save("drumroll", rng.normal(0, 1, len(t)) * (0.5 + 0.5 * np.sin(2 * np.pi * 18 * t) ** 2) * np.linspace(0.3, 1, len(t)))
d = np.concatenate([glock(NOTE["C5"] * 2, 0.15), glock(NOTE["G5"] * 2, 0.7)])
save("ding", d + np.pad(sleigh(0.2, 0.4), (0, len(d) - int(SR * 0.2))))
coin = np.concatenate([glock(2400 + 300 * (k % 2), 0.06, 0.6) for k in range(14)] + [glock(3200, 0.6)])
save("coin", coin)
print("sfx written:", sorted(os.listdir(OUT)))
