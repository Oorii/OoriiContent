"""Placeholder sound for previews, synthesised locally (no credits, no licences).

Replace with ElevenLabs SFX / licensed music for publishing. Generates:
  bell.wav     church-bell strike (inharmonic partials, long decay)
  whoosh.wav   rising filtered-noise swell (for the forgetting pulse)
  rustle.wav   short paper rustle
  hit.wav      low sub hit for a reveal
  pad.wav      minor-key ambient pad bed of a given length

  python synth_sfx.py OUT_DIR [--pad-seconds 12]
"""
import argparse
import os
import wave

import numpy as np

SR = 48000


def _write(path, x):
    x = np.clip(x / (np.max(np.abs(x)) + 1e-9) * 0.89, -1, 1)
    st = np.stack([x, x], axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


def t(sec):
    return np.arange(int(SR * sec)) / SR


def bell(f0=196.0, sec=6.0):
    tt = t(sec)
    partials = [(0.5, 1.0, 1.4), (1.0, 0.9, 2.6), (1.19, 0.55, 1.8), (1.5, 0.45, 1.3),
                (2.0, 0.40, 1.0), (2.51, 0.25, 0.7), (2.66, 0.22, 0.6), (3.01, 0.15, 0.45), (4.1, 0.08, 0.25)]
    x = sum(a * np.exp(-tt / d) * np.sin(2 * np.pi * f0 * r * tt + r) for r, a, d in partials)
    strike = np.random.default_rng(1).normal(0, 1, len(tt)) * np.exp(-tt / 0.008) * 0.6
    return x + strike


def lowpass(x, alpha):
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def whoosh(sec=2.2):
    tt = t(sec)
    n = np.random.default_rng(2).normal(0, 1, len(tt))
    env = np.sin(np.pi * np.clip(tt / sec, 0, 1)) ** 2
    return lowpass(n, 0.05) * env


def rustle(sec=0.7):
    tt = t(sec)
    rng = np.random.default_rng(3)
    n = rng.normal(0, 1, len(tt))
    bursts = np.zeros_like(tt)
    for c in rng.uniform(0.05, sec - 0.1, 7):
        bursts += np.exp(-((tt - c) / 0.03) ** 2)
    return (n - lowpass(n, 0.15)) * bursts


def hit(sec=3.0):
    tt = t(sec)
    f = 55 * np.exp(-tt / 0.4) + 38
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-tt / 0.9) + 0.3 * np.sin(2 * ph) * np.exp(-tt / 0.4)


def pad(sec=12.0):
    tt = t(sec)
    chord = [110.0, 130.81, 164.81, 220.0, 261.63]           # A minor
    x = sum(np.sin(2 * np.pi * f * tt + i) * (1 + 0.3 * np.sin(2 * np.pi * 0.13 * tt + i))
            for i, f in enumerate(chord))
    x += 0.5 * np.sin(2 * np.pi * 55 * tt)
    fade = np.minimum(1, tt / 1.5) * np.minimum(1, (sec - tt) / 1.0)
    return lowpass(x, 0.08) * fade


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--pad-seconds", type=float, default=12.0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, fn in (("bell", bell), ("whoosh", whoosh), ("rustle", rustle), ("hit", hit)):
        _write(os.path.join(a.out, f"{name}.wav"), fn())
    _write(os.path.join(a.out, "pad.wav"), pad(a.pad_seconds))
    print("wrote", sorted(os.listdir(a.out)))


if __name__ == "__main__":
    main()
