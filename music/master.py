#!/usr/bin/env python3
"""Fader ride for the FluidSynth render: lifts the quiet sections so the
piece holds up on phone speakers, then trims to exactly 18 bars."""
import sys

import numpy as np
import scipy.io.wavfile as wav

BAR = 2.4
src, dst = sys.argv[1], sys.argv[2]
sr, x = wav.read(src)
x = x.astype(np.float64) / 32768.0
total = 18 * BAR
x = x[: int(round(total * sr))]
t = np.arange(len(x)) / sr
# (time in bars, gain in dB) -- linear interpolation between points
ride = [(0, 8.0), (2, 7.0), (2.2, 6.0), (6, 5.5), (6.2, 3.5), (10, 3.0),
        (10.2, 2.0), (11, 0.5), (15, 0.0), (15.3, 3.5), (16, 4.5), (18, 6.0)]
g = np.interp(t, [b * BAR for b, _ in ride], [d for _, d in ride])
x *= (10 ** (g / 20))[:, None]
# closing fade over the last 1.6 s
fade = np.clip((total - t) / 1.6, 0, 1) ** 1.5
x *= fade[:, None]
x /= max(1.0, np.abs(x).max() / 0.98)
wav.write(dst, sr, (x * 32767).astype(np.int16))
print(f"{dst}: {len(x)/sr:.2f}s peak {20*np.log10(np.abs(x).max()):.1f} dBFS")
