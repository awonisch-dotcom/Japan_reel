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
frame = build.grade(build.affine(src, 1.06, (0.52, 0.30)), gain=1.04)
img = Image.fromarray((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8)).convert("RGBA")
# title sits on the open water below the reflection, inside the centre 4:5 crop of the profile grid
img = Image.alpha_composite(img, titles.title_card(cy=1280, top_line=False))
img.convert("RGB").save(args.out, quality=93, subsampling=0)
print("wrote", args.out)
