#!/usr/bin/env bash
# compose -> FluidSynth (large hall) -> trim and fades -> gentle EQ and loudness
# usage: music/render.sh <variant> <workdir>   (writes <workdir>/momiji_<variant>.wav)
#        variants: serene30, serene20, scenes30, scenes20, scenes16
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
variant="${1:?variant}"
out="${2:?workdir}"
sf="${SOUNDFONT:-/usr/share/sounds/sf2/FluidR3_GM.sf2}"
mkdir -p "$out"
python3 "$here/compose.py" "$variant" "$out/$variant.mid"
fluidsynth -ni -q -r 48000 -g 0.8 \
  -o synth.reverb.active=1 -o synth.reverb.room-size=0.93 -o synth.reverb.damp=0.35 \
  -o synth.reverb.level=1.0 -o synth.reverb.width=1.0 -o synth.chorus.active=0 \
  -F "$out/$variant.raw.wav" "$sf" "$out/$variant.mid"
python3 "$here/master.py" "$variant" "$out/$variant.raw.wav" "$out/$variant.trim.wav"
# No compressor: the piece is quiet by design and should keep its swells.
ffmpeg -v error -y -i "$out/$variant.trim.wav" -af "\
highpass=f=35,\
equalizer=f=250:t=q:w=1.0:g=-1.5,\
equalizer=f=3000:t=q:w=0.9:g=1.0,\
highshelf=f=9000:g=1.5,\
loudnorm=I=-16:TP=-2:LRA=11,\
aresample=48000" -c:a pcm_s16le "$out/momiji_$variant.wav"
echo "wrote $out/momiji_$variant.wav"
