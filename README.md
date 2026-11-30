# Kyoto in autumn — reel

A 43-second vertical reel (1080×1920, 30 fps) cut from phone footage of Kyoto's
autumn colours, with an original soundtrack. This repository holds the edit as
code: the score, the shot list and the scripts that render both. The footage
and the rendered video are not stored here.

## The cut

The edit is locked to the music: 100 BPM, one bar = 2.4 s = 72 frames, and every
picture cut lands on a bar or half-bar line.

| Bars | Time | Picture | Music |
|---|---|---|---|
| 1–2 | 0:00 | Maples over a pond strewn with petals, panning to the Benten-dō of Daigo-ji — title | Koto alone, a question left hanging |
| 3–4 | 0:05 | Daigo-ji: the pond tilts up into the maples, then the hall in sunlight | Theme A: koto, harp, strings |
| 5–6 | 0:10 | Rurikō-in: one continuous pan across the mirror table | |
| 7–8 | 0:14 | Moss garden with stone lantern, koi pond | Theme B: shakuhachi and taiko join |
| 9–10 | 0:19 | Eikan-dō: pond in the rain, pan through the red maples | |
| 11 | 0:24 | Two quick cuts — bridge, maple over the temple roof | Rising run, taiko roll, cymbal swell |
| 12–13 | 0:26 | Kinkaku-ji, slow push-in, arriving on a bloom of light | Climax, full ensemble |
| 14–15 | 0:31 | Tōfuku-ji: maple leaves close up, the focus landing on Tsūten-kyō, then the gate of Myōan-ji | |
| 16–18 | 0:36 | Mt. Fuji from the Shinkansen — end card, fade out | Koto answers the opening question |

Craft notes:

- The phone records 10-bit HLG HDR. `reel/prepare_clips.sh` tone-maps it to
  BT.709 with a filmic curve first; decoding it naively gives dull, wrong colours.
- Pans run at 2×. The camera move is measured frame by frame and each kept
  frame gets motion blur of matching length and direction, so the faster pans
  read as smooth rather than stuttering or ghosting.
- Locked-off shots get a slow push-in. Shots where the camera's auto-exposure
  was still settling are levelled frame by frame with a power curve, so a
  bright sky stays white instead of turning grey.
- The Tōfuku-ji view runs at half speed: the clip is only long enough to hold
  the bridge in focus for a second, and the camera is still enough to allow it.
- Backlit maples at Rurikō-in were recorded pink and lilac; the three shots
  there get a hue correction that pulls them back to the red of the others.
- In the Mt. Fuji shot, the frames where a trackside mast blacks out the window
  are rebuilt from their neighbours.
- Titles stay inside the Instagram Reels safe area (clear of the top bar, the
  caption area and the right-hand buttons) and inside the centre 4:5 crop of
  the home feed.

## The music — "Momiji" (紅葉)

An original piece written for this cut in `music/compose.py`: F major / D minor
around the Japanese "royal road" progression (IV–V–iii–vi), melody on koto,
with harp, strings, a shakuhachi descant, piano and taiko. The script writes a
MIDI file; `music/render.sh` renders it with FluidSynth and masters it to
−14 LUFS, keeping the build from the solo opening to the climax (about 6 dB).

The balance was set by measurement, including a model of a phone speaker, not
by ear. Three sounds are easy to take out if they do not suit: the cymbal swell
into bar 12 (the `RISE` note), the tom under the taiko (the `TOM` line in
`taiko()`) and the wood block in bars 12–15 (the two `RIM` lines).

Because it is original, the track is free of any third-party music rights. To
use a licensed song from Instagram's library instead, upload the silent master
and add the song in the app; songs near 100 BPM will keep the cuts on the beat.

## Rebuilding

Requirements: `ffmpeg` (with zscale and libx264), `fluidsynth` with the
FluidR3_GM soundfont, Python 3 with `numpy`, `scipy`, `pillow` and `mido`.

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

## Credits

- Soundfont: FluidR3_GM by Frank Wen (MIT licence).
- Fonts: Cormorant Garamond and Shippori Mincho (SIL Open Font License).
