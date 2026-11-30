# Autumn in Kyoto — reel

A 30-second vertical reel (1080×1920, 30 fps, HDR) cut from phone footage of
Kyoto's autumn colours, with an original soundtrack. This repository holds the
edit as code: the score, the shot list and the scripts that render both. The
footage and the rendered video are not stored here.

## The cut

Serene rather than fast: seven unhurried shots, each played in real time and
joined by one-second dissolves. The picture fades up from black and back down
at the end. Nothing is sped up and there are no hard cuts.

| Time | Picture | Music |
|---|---|---|
| 0:00 | A pond at Daigo-ji: the camera tilts up from the reflection to the maples — title | A distant bell; the koto rises with the camera |
| 0:05 | 1 / 5 Daigo-ji — slow pan across the Benten-dō hall, coming to rest | The theme, plainly |
| 0:09 | 2 / 5 Eikando — the pond in the rain | Shakuhachi |
| 0:13 | 3 / 5 Rurikoin — the gold window in the mirror table, dissolving to the pink one | Koto climbs and comes back down |
| 0:20 | 4 / 5 Tofuku-ji — focus drifts from the leaves to Tsūten-kyō, then time slows | A held breath, then three steps up |
| 0:24 | 5 / 5 Kinkaku-ji — held to the end, fade to black | Home; the bell again |

Craft notes:

- The phone records 10-bit HLG HDR and the reel stays in it end to end (HEVC
  Main 10, BT.2020, HLG), the format Instagram's own editor exports. A
  standard-range copy is tone-mapped from the finished HDR master.
- Hand-held pans and tilts are stabilised by following a smoothed version of
  the measured camera path, which takes out the shake and softens the starts
  and stops without changing where the camera goes.
- The two still shots drift in by about three percent over five seconds. That
  is the only zoom in the piece.
- After the focus lands at Tōfuku-ji the shot runs at one-third speed, with
  the in-between frames built from optical flow.
- A light bloom lets the highlights breathe, like a diffusion filter.
- Type is centred, fades slowly, sits on a soft dark band so it holds against
  HDR highlights, and stays inside the Reels safe area.

Two earlier cuts are in the history of this branch: a 43-second version ending
on Mt. Fuji, and a 21-second version with a cut every 0.8 s.

## The music — "Momiji" (紅葉)

An original piece written for this cut in `music/compose.py`: F major at
60 BPM, no percussion — soft piano figures, a warm pad, and koto and shakuhachi
trading unhurried phrases. The harmony changes where the picture dissolves.
The script writes a MIDI file; `music/render.sh` renders it with FluidSynth in
a large hall and brings it to −16 LUFS.

Because it is original, the track is free of any third-party music rights. To
use a song from Instagram's library instead, upload the silent master and add
the song in the app.

## Rebuilding

Requirements: `ffmpeg` (with zscale, libx265 and libx264), `fluidsynth` with
the FluidR3_GM soundfont, Python 3 with `numpy`, `scipy`, `pillow`,
`opencv-python-headless` and `mido`.

```sh
reel/fetch_fonts.sh                               # title fonts -> reel/fonts
music/render.sh work/music                        # score -> work/music/momiji.wav
python3 reel/build.py --clips <original clips> --music work/music/momiji.wav --out output/kyoto_reel_hdr.mp4
python3 reel/cover.py --clips <original clips> --out output/cover.jpg
```

`build.py --preview` renders a half-size standard-range proxy; `--only <shot>`
renders one shot; omitting `--music` writes a silent master. The shot list,
dissolve points and title timings are the tables at the top of `reel/build.py`.

## Credits

- Soundfont: FluidR3_GM by Frank Wen (MIT licence).
- Fonts: Cormorant Garamond and Shippori Mincho (SIL Open Font License).
