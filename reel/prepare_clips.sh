#!/usr/bin/env bash
# The phone shoots 10-bit HLG HDR (BT.2020). Convert every clip once to an
# 8-bit BT.709 intra-only working copy with a filmic (Hable) tone map, so the
# colours survive on SDR screens and the edit can seek frame-accurately.
# usage: reel/prepare_clips.sh <dir with original .mp4> <output dir>
set -euo pipefail
src="${1:?source dir}"; dst="${2:?output dir}"
mkdir -p "$dst"
tm="zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
for f in "$src"/*.mp4; do
  # uploads are named <id>-YYYYMMDD_HHMMSS_1.mp4 -> YYYYMMDD_HHMMSS.mp4
  name="$(basename "$f" | sed -E 's/^[0-9a-f]{8}-//; s/_1\.mp4$/.mp4/')"
  ffmpeg -v error -y -i "$f" -vf "$tm" -r 30 -c:v libx264 -preset veryfast -crf 12 -g 1 -an \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 "$dst/$name"
  echo "prepared $name"
done
