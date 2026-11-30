#!/usr/bin/env bash
# compose -> FluidSynth -> fader ride -> EQ / glue compression / loudness
# usage: music/render.sh <workdir>   (writes <workdir>/momiji.wav)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:?workdir}"
sf="${SOUNDFONT:-/usr/share/sounds/sf2/FluidR3_GM.sf2}"
mkdir -p "$out"
python3 "$here/compose.py" "$out/momiji.mid"
fluidsynth -ni -q -r 48000 -g 0.7 \
  -o synth.reverb.active=1 -o synth.reverb.room-size=0.82 -o synth.reverb.damp=0.25 \
  -o synth.reverb.level=0.85 -o synth.reverb.width=0.9 -o synth.chorus.active=0 \
  -F "$out/raw.wav" "$sf" "$out/momiji.mid"
python3 "$here/master.py" "$out/raw.wav" "$out/ride.wav"
ffmpeg -v error -y -i "$out/ride.wav" -af "\
highpass=f=35,\
equalizer=f=220:t=q:w=1.0:g=-1.5,\
equalizer=f=3200:t=q:w=0.9:g=1.5,\
highshelf=f=9000:g=2,\
acompressor=threshold=-20dB:ratio=2.2:attack=25:release=300:makeup=2,\
loudnorm=I=-14:TP=-1.5:LRA=9,\
aresample=48000" -c:a pcm_s16le "$out/momiji.wav"
echo "wrote $out/momiji.wav"
