#!/usr/bin/env python3
"""Trim the FluidSynth render to the length of the picture, with a soft fade-in
on the very first breath and a fade-out that follows the picture to black.

    python3 music/master.py <variant> <raw.wav> <out.wav>
"""
import os
import sys

import numpy as np
import scipy.io.wavfile as wav

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compose import VARIANTS  # noqa: E402

variant, src, dst = sys.argv[1:4]
length, fade_out = VARIANTS[variant]["length"], VARIANTS[variant]["fade_out"]
sr, x = wav.read(src)
x = x.astype(np.float64) / 32768.0
x = x[: int(round(length * sr))]
t = np.arange(len(x)) / sr
fade = np.clip((length - t) / fade_out, 0, 1) ** 1.4 * np.clip(t / 0.02, 0, 1)
x *= fade[:, None]
x /= max(1.0, np.abs(x).max() / 0.98)
wav.write(dst, sr, (x * 32767).astype(np.int16))
print(f"{dst}: {len(x)/sr:.2f}s peak {20*np.log10(np.abs(x).max()):.1f} dBFS")
