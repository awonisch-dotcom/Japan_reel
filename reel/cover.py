#!/usr/bin/env python3
"""Cover image for the reel: the Golden Pavilion with the title set over the water.

    python3 reel/cover.py --clips <dir with the original phone clips> --out cover.jpg

A cover is a plain JPEG, so the HDR frame is tone-mapped to standard range.
"""
import argparse
import os
import subprocess
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
import titles  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--clips", required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()

W, H = build.W, build.H
zoom = 1.06  # slight push-in, anchored on the pavilion
vf = (f"{build.TONEMAP},scale={int(W * zoom)}:{int(H * zoom)}:flags=lanczos,"
      f"crop={W}:{H}:{int(0.52 * W * (zoom - 1))}:{int(0.30 * H * (zoom - 1))}")
raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "4.2", "-i", build.source(args.clips, "20261128_153619"),
                      "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                     capture_output=True, check=True).stdout
img = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
# the title sits inside the centre 4:5 crop Instagram uses on the profile grid
img = Image.alpha_composite(img, titles.title_card(cy=1180))
img.convert("RGB").save(args.out, quality=93, subsampling=0)
print("wrote", args.out)
