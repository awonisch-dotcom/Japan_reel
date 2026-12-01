# Kyoto in autumn — five temples

A 38-second vertical reel (1080×1920, 30 fps) cut from phone footage of Kyoto's
autumn colours, with an original soundtrack. This repository holds the edit as
code: the score, the shot list and the scripts that render both. The footage
and the rendered video are not stored here.

## The cut

Nine slow shots joined by soft cross-dissolves, counted through as five
temples (in the order of the owner's own first version, with Kinkaku-ji
last). The edit follows the music: 3/4 at 100 BPM, one bar = 1.8 s = 54
frames, and every dissolve is centred on a bar line.

| Bars | Time | Picture | Music |
|---|---|---|---|
| 1–2 | 0:00 | The pond below the waterfall at Daigo-ji; the camera rises toward the maples and slows to rest — title | Koto alone, a question left hanging |
| 3–4 | 0:04 | **1/5 Daigo-ji** — the Benten-dō mirrored in its pond | The theme begins: koto over harp and strings |
| 5–6 | 0:07 | **2/5 Eikan-dō** — the pond and its stone bridge | |
| 7–8 | 0:11 | Maples over the hall roof | |
| 9–10 | 0:14 | **3/5 Rurikō-in** — the view settles on the golden maple above the mirror table | The shakuhachi answers |
| 11–12 | 0:18 | The koi pond in the moss garden | The quietest phrase |
| 13–14 | 0:22 | **4/5 Tōfuku-ji** — Tsūten-kyō above a sea of maples | |
| 15–16 | 0:25 | The gate of Myōan-ji | A slow swell |
| 17–21 | 0:29 | **5/5 Kinkaku-ji**, held to the end: its title, the pavilion on its own, the thank-you card, fade out | Arrival; the koto answers the opening question |

Craft notes:

- The phone records 10-bit HLG HDR. `reel/prepare_clips.sh` tone-maps it to
  BT.709 with a filmic curve first; decoding it naively gives dull, wrong colours.
- Nothing runs faster than real time. Camera moves are slowed instead: the
  move is measured frame by frame, neighbouring frames are lined up on a
  smoothed camera path and blended, so a pan becomes a slow glide without the
  stutter of repeated frames. The fastest move in the cut crosses less than a
  tenth of the frame per second, and every move slows before its dissolve.
- The Rurikō-in pan starts on the maple and gathers speed, so it runs
  backwards: it arrives and settles there instead. Nothing in that picture
  gives the direction of time away.
- Still shots get a push-in of about 1 % per second.
- The Tōfuku-ji clip holds the bridge in focus for only a second, so it runs
  at a third of the speed on a steadied camera path. Shots where the camera's
  auto-exposure was still settling are levelled frame by frame with a power
  curve, so a bright sky stays white instead of turning grey.
- Backlit maples at Daigo-ji and Rurikō-in were recorded pink; those shots get
  a hue correction that pulls them back to the red of the others.
- All lettering sits in one place, low in the frame: inside the Instagram
  Reels safe area (clear of the caption area and the right-hand buttons) and
  inside the centre 4:5 crop of the home feed. Each temple's title is up for
  three seconds; a light shade sits behind lettering only while it is on screen.

## The music — "Momiji" (紅葉)

An original piece written for this cut in `music/compose.py`: F major / D minor
around the Japanese "royal road" progression (IV–V–iii–vi), melody on koto,
with harp, strings, a shakuhachi counter-voice and piano. There is no
percussion. The script writes a MIDI file; `music/render.sh` renders it with
FluidSynth and masters it to −14 LUFS.

The balance was set by measurement, including a model of a phone speaker, not
by ear.

Because it is original, the track is free of any third-party music rights. To
use a licensed song from Instagram's library instead, upload the silent master
and add the song in the app; with dissolves instead of cuts, almost any quiet
track will sit well.

## Rebuilding

Requirements: `ffmpeg` (with zscale and libx264), `fluidsynth` with the
FluidR3_GM soundfont, Python 3 with `numpy`, `scipy`, `mido` and `pillow`
(built with libraqm, which the lining figures of the counter need).

```sh
reel/fetch_fonts.sh                               # title fonts -> reel/fonts
reel/prepare_clips.sh <original clips> work/sdr   # HDR -> SDR working copies
music/render.sh work/music                        # score -> work/music/momiji.wav
python3 reel/build.py --clips work/sdr --music work/music/momiji.wav --out output/kyoto_reel.mp4
python3 reel/cover.py --clips work/sdr --out output/cover.jpg
```

`build.py --preview` renders at half size; `--only <shot>` renders one shot;
omitting `--music` writes a silent master. The shot list, speeds, push-ins and
title timings are the tables at the top of `reel/build.py`.

Rendered shots are cached in `work/cache` (about 8 GB of raw frames) and
rendered in parallel (`--jobs`), so changing one shot or a title re-renders
only what changed. The folder can be deleted at any time.

The first cut — 43 seconds, faster, cut on the beat, ending on Mt. Fuji from
the Shinkansen — is in this repository's history.

## Credits

- Soundfont: FluidR3_GM by Frank Wen (MIT licence).
- Fonts: Cormorant Garamond and Shippori Mincho (SIL Open Font License).
