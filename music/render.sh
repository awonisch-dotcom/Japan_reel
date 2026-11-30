#!/usr/bin/env bash
# compose -> FluidSynth -> pre-master (DC filter, fader ride, fade)
#         -> EQ / light glue -> static gain to -14 LUFS -> peak limiter
# usage: music/render.sh <workdir>   (writes <workdir>/momiji.wav)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:?workdir}"
sf="${SOUNDFONT:-/usr/share/sounds/sf2/FluidR3_GM.sf2}"
target="${LUFS:--14}"
mkdir -p "$out"
python3 "$here/compose.py" "$out/momiji.mid"
fluidsynth -ni -q -r 48000 -g 0.7 -O float \
  -o synth.reverb.active=1 -o synth.reverb.room-size=0.7 -o synth.reverb.damp=0.45 \
  -o synth.reverb.level=0.65 -o synth.reverb.width=1.0 -o synth.chorus.active=0 \
  -F "$out/raw.wav" "$sf" "$out/momiji.mid"
python3 "$here/master.py" "$out/raw.wav" "$out/ride.wav"
eq="equalizer=f=220:t=q:w=1.0:g=-1.5,equalizer=f=3200:t=q:w=0.9:g=1.5,highshelf=f=9000:g=2,\
acompressor=threshold=-18dB:ratio=1.6:attack=30:release=250:makeup=1"
lim="alimiter=limit=0.794:attack=5:release=60:level=false:latency=true"
gain=0
for pass in 1 2 3; do   # the limiter costs a little loudness; converge on the target
  i=$(ffmpeg -hide_banner -nostats -i "$out/ride.wav" -af "$eq,volume=${gain}dB,$lim,ebur128=framelog=quiet" \
      -f null - 2>&1 | awk '$1=="I:"{print $2}')
  gain=$(python3 -c "print(round($gain + ($target) - ($i), 2))")
done
ffmpeg -v error -y -i "$out/ride.wav" -af "$eq,volume=${gain}dB,$lim" -ar 48000 -c:a pcm_s16le "$out/momiji.wav"
echo "wrote $out/momiji.wav (static gain ${gain} dB)"
