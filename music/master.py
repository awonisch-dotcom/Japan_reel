#!/usr/bin/env python3
"""Fader ride for the FluidSynth render: evens out the sections so the piece
holds up on phone speakers, then trims to exactly 13 bars with a short
closing fade (the reel loops, so there is no long ring-out)."""
import sys

import numpy as np
import scipy.io.wavfile as wav

BAR = 1.6
BARS = 13
src, dst = sys.argv[1], sys.argv[2]
sr, x = wav.read(src)
x = x.astype(np.float64) / 32768.0
total = BARS * BAR
x = x[: int(round(total * sr))]
t = np.arange(len(x)) / sr
# (time in bars, gain in dB) -- linear interpolation between points
ride = [(0, 3.0), (2, 3.0), (2.2, 4.0), (6, 3.5), (6.2, 2.0), (9, 1.5),
        (9.2, 1.0), (10, 0.0), (12, 0.0), (12.2, 0.5), (13, 1.0)]
g = np.interp(t, [b * BAR for b, _ in ride], [d for _, d in ride])
x *= (10 ** (g / 20))[:, None]
fade = np.clip((total - t) / 0.45, 0, 1) ** 1.5
x *= fade[:, None]
x /= max(1.0, np.abs(x).max() / 0.98)
wav.write(dst, sr, (x * 32767).astype(np.int16))
print(f"{dst}: {len(x)/sr:.2f}s peak {20*np.log10(np.abs(x).max()):.1f} dBFS")
