#!/usr/bin/env python3
"""Trim the FluidSynth render to the length of the reel, with a soft fade-in on
the very first breath and a long fade-out that follows the picture to black."""
import sys

import numpy as np
import scipy.io.wavfile as wav

LENGTH = 29.5   # seconds: 885 frames at 30 fps
FADE_OUT = 2.0
src, dst = sys.argv[1], sys.argv[2]
sr, x = wav.read(src)
x = x.astype(np.float64) / 32768.0
x = x[: int(round(LENGTH * sr))]
t = np.arange(len(x)) / sr
fade = np.clip((LENGTH - t) / FADE_OUT, 0, 1) ** 1.4 * np.clip(t / 0.02, 0, 1)
x *= fade[:, None]
x /= max(1.0, np.abs(x).max() / 0.98)
wav.write(dst, sr, (x * 32767).astype(np.int16))
print(f"{dst}: {len(x)/sr:.2f}s peak {20*np.log10(np.abs(x).max()):.1f} dBFS")
