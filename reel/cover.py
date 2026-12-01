#!/usr/bin/env python3
"""Cover image for the reel: the Golden Pavilion with the title set over the water.

    python3 reel/cover.py --clips <dir with SDR clips> --out cover.jpg
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import titles  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--clips", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()

src = next(build.read_frames(os.path.join(args.clips, "20261128_153619.mp4"), 4.2, 1))
frame = build.grade(build.warp(src, build.scale_about(1.06, 0.52 * build.W, 0.30 * build.H)), gain=1.04)
img = Image.fromarray((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8)).convert("RGBA")
# the wordmark sits on the water across the tip of the reflection, inside the
# centre 4:5 and 3:4 crops (a square cannot hold pavilion, reflection and wordmark
# together); the small lines are left off, being unreadable at grid size
img = Image.alpha_composite(img, titles.title_card(cy=1335, top_line=False, bottom_line=False))
img.convert("RGB").save(args.out, quality=93, subsampling=0)
print("wrote", args.out)
