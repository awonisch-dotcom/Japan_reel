#!/usr/bin/env python3
"""Cover image for the reel: one frame of one shot, developed exactly as in the reel, with the
title in place of the shot's caption.

    python3 reel/cover.py --clips <dir with the original phone clips> --out cover.jpg
                          [--cut scenes16] [--shot daigo] [--at 0.7] [--look cinematic] [--plain]

The default is the Daigo-ji hall from the 16-second cut.  A cover is a plain JPEG, so the frame
goes through the look's standard-range grade.
"""
import argparse
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--clips", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--cut", default="scenes16", choices=sorted(build.CUTS))
ap.add_argument("--shot", default="daigo")
ap.add_argument("--at", type=float, default=0.7, help="how far into the shot, 0..1")
ap.add_argument("--look", default="cinematic", choices=sorted(build.LOOKS))
ap.add_argument("--plain", action="store_true", help="no title")
args = ap.parse_args()

build.set_look(args.look)
shots, _, _ = build.timeline(build.CUTS[args.cut])
shot = next((s for s in shots if s["name"] == args.shot), None)
if shot is None:
    sys.exit(f"no shot named {args.shot} in {args.cut}")
index = min(shot["frames"] - 1, int(shot["frames"] * args.at))
for i, frame in enumerate(build.render_shot(shot, args.clips)):
    if i == index:
        break
if not args.plain:
    # the title sits inside the centre 4:5 crop Instagram uses on the profile grid
    frame = build.TextLayers([("title", None, -1.0, 99.0, 0.4, 0.3)]).apply(frame, 0.0, build.SDR_TEXT_WHITE)
W, H = build.W, build.H
vf = (build.ENCODE + ",setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc,"
      + build.SDR_CHAIN)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}",
                "-i", "-", "-vf", vf, "-frames:v", "1", "-q:v", "1", "-update", "1", args.out],
               input=(np.clip(frame, 0, 1) * 65535 + 0.5).astype(np.uint16).tobytes(), check=True)
print("wrote", args.out)
