# Autumn in Kyoto — reel

A 21-second vertical reel (1080×1920, 30 fps, HDR) cut from phone footage of
Kyoto's autumn colours, with an original soundtrack. This repository holds the
edit as code: the score, the shot list and the scripts that render both. The
footage and the rendered video are not stored here.

## The cut

Five temples, numbered, with a four-shot hook in front. The edit is locked to
the music: 150 BPM, one beat = 12 frames, and every picture cut lands on beat 1
or 3 of a bar (every 0.8 s), where the taiko plays.

| Time | Picture | Music |
|---|---|---|
| 0:00 | Hook under the title: maples over a temple roof, tilt up from a pond, koi, moss garden | Koto call with the full groove from the first frame |
| 0:03 | 1 / 5 Daigo-ji — pan to the Benten-dō hall, then the hall in sunlight | Theme |
| 0:06 | 2 / 5 Eikando — pond in the rain, pan through the maples, the bridge | |
| 0:10 | 3 / 5 Rurikoin — the gold window in the mirror table, then the pink one | Theme again, higher; shakuhachi joins |
| 0:13 | 4 / 5 Tofuku-ji — focus pulls from the leaves to Tsūten-kyō on the beat, then a gate | Rising run, taiko roll |
| 0:16 | 5 / 5 Kinkaku-ji — slow push-in, arriving on a bloom of light | Arrival and resolution |

It ends on the Golden Pavilion with no fade, so the reel loops cleanly.

Craft notes:

- The phone records 10-bit HLG HDR and the reel stays in it end to end (HEVC
  Main 10, BT.2020, HLG), the format Instagram's own editor exports. A
  standard-range copy is tone-mapped from the finished HDR master.
- Pans run at 2×. The camera move is measured frame by frame and each kept
  frame gets motion blur of matching length and direction, so the faster pans
  read as smooth rather than stuttering or ghosting.
- Locked-off shots get a slow push-in. Shots where the camera's auto-exposure
  was still settling are levelled frame by frame, in linear light.
- Type is centred, sits on a soft dark band so it holds against HDR
  highlights, and stays inside the Reels safe area.

An earlier 43-second cut, paced one shot per 2.4 s and ending on Mt. Fuji, is
in the history of this branch.

## The music — "Momiji" (紅葉)

An original piece written for this cut in `music/compose.py`: F major / D minor
around the Japanese "royal road" progression (IV–V–iii–vi), melody on koto,
with shakuhachi, harp, strings, piano and taiko. The script writes a MIDI file;
`music/render.sh` renders it with FluidSynth and masters it to −14 LUFS.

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
speeds, push-ins and title timings are the tables at the top of `reel/build.py`.

## Credits

- Soundfont: FluidR3_GM by Frank Wen (MIT licence).
- Fonts: Cormorant Garamond and Shippori Mincho (SIL Open Font License).
