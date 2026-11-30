#!/usr/bin/env python3
"""Pre-master for the FluidSynth render: removes DC and rumble, narrows (but
keeps) the dynamic arc, and trims to exactly 18 bars with a fade that follows
the picture's fade to black."""
import sys
import warnings

import numpy as np
import scipy.io.wavfile as wav
import scipy.signal as sg

BAR = 2.4
src, dst = sys.argv[1], sys.argv[2]
warnings.simplefilter("ignore", wav.WavFileWarning)  # FluidSynth's float WAV carries a PEAK chunk
sr, x = wav.read(src)
x = x.astype(np.float64) / (32768.0 if x.dtype.kind == "i" else 1.0)  # raw.wav is float so the synth cannot clip
total = 18 * BAR
x = x[: int(round(total * sr))]
t = np.arange(len(x)) / sr
# the FluidR3 patches carry DC (up to -32 dBFS in the climax) and 20-45 Hz rumble
x = sg.sosfilt(sg.butter(4, 45 / (sr / 2), "high", output="sos"), x, axis=0)
# (time in bars, gain in dB) -- a ride that narrows the arc but keeps it
ride = [(0, 5.5), (2, 5.0), (2.2, 4.5), (6, 4.0), (6.2, 3.0), (10, 2.5),
        (10.5, 1.5), (11, 0.0), (15, 0.0), (15.3, 3.0), (16, 3.5), (18, 4.0)]
g = np.interp(t, [b * BAR for b, _ in ride], [d for _, d in ride])
x *= (10 ** (g / 20))[:, None]
# closing fade: the picture fades to black over its last 40 frames (41.87-43.2 s)
f0, f1 = total - 1.5, total - 0.03
fade = np.cos(np.clip((t - f0) / (f1 - f0), 0, 1) * np.pi / 2) ** 2
x *= fade[:, None]
wav.write(dst, sr, x.astype(np.float32))
print(f"{dst}: {len(x)/sr:.2f}s peak {20*np.log10(np.abs(x).max()):.1f} dBFS")
