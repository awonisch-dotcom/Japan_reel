#!/usr/bin/env python3
"""Pre-master for the FluidSynth render: removes DC and rumble, rides the
fader a little under the thinnest phrase, and trims to exactly 22 bars with a
fade that leaves together with the picture's fade to black."""
import sys
import warnings

import numpy as np
import scipy.io.wavfile as wav
import scipy.signal as sg

BAR = 1.8
src, dst = sys.argv[1], sys.argv[2]
warnings.simplefilter("ignore", wav.WavFileWarning)  # FluidSynth's float WAV carries a PEAK chunk
sr, x = wav.read(src)
x = x.astype(np.float64) / (32768.0 if x.dtype.kind == "i" else 1.0)  # raw.wav is float so the synth cannot clip
total = 22 * BAR
x = x[: int(round(total * sr))]
t = np.arange(len(x)) / sr
# the FluidR3 patches carry DC and 20-45 Hz rumble
x = sg.sosfilt(sg.butter(4, 45 / (sr / 2), "high", output="sos"), x, axis=0)
# (time in bars, gain in dB) -- the arc towards bar 18 is written into the
# score; the fader only lifts the thinnest phrase (bars 12-13: koto, harp and
# pad) by 1 dB, moving inside the dissolves on either side of it
ride = [(0, 0.0), (10.8, 0.0), (11.2, 1.0), (12.8, 1.0), (13.2, 0.0), (22, 0.0)]
g = np.interp(t, [b * BAR for b, _ in ride], [d for _, d in ride])
x *= (10 ** (g / 20))[:, None]
# closing fade: the picture fades to black from 38.4 s to 39.6 s; the sound
# starts to go a little earlier and is silent just before the last frame
f0, f1 = 38.0, total - 0.03
fade = np.cos(np.clip((t - f0) / (f1 - f0), 0, 1) * np.pi / 2) ** 2
x *= fade[:, None]
wav.write(dst, sr, x.astype(np.float32))
print(f"{dst}: {len(x)/sr:.2f}s peak {20*np.log10(np.abs(x).max()):.1f} dBFS")
