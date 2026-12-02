# Autumn in Kyoto — reel

A vertical reel (1080×1920, 30 fps, HDR) cut from phone footage of Kyoto's
autumn colours, with an original soundtrack. This repository holds the edit as
code: the score, the shot lists and the scripts that render both. The footage
and the rendered videos are not stored here.

## The cuts

Serene rather than fast: unhurried shots, each played in real time and joined
by slow dissolves. The picture fades up from black and back down at the end.
Nothing is sped up and there are no hard cuts. Five temples, numbered, in the
same order in every cut; these cuts are defined in `reel/build.py`:

| Cut | Length | Shape |
|---|---|---|
| `serene30` | 29.5 s | One scene per temple, 4–5 s each (Ruriko-in gets two views of the mirror table) |
| `serene20` | 20 s | The same shape, six shots of 3–4 s |
| `scenes30` | 30 s | Up to two scenes per temple, nine shots of about 3 s |
| `scenes20` | 20 s | The same nine scenes at 2 s each, with 0.4 s dissolves |
| `scenes16` | 16 s | Eight scenes of 1.5–2.5 s, phrased by temple and made to loop: two each for Eikando (pond, maple before the roof) and Ruriko-in (gold window, koi pond), the wide view alone at Tofuku-ji |
| `song16` | 16 s | The same eight scenes, re-timed to the beats of the song the reel is posted with |
| `song16_daigo` | 16 s | `song16` opening on the sunlit side of the Daigo-ji hall instead of the pond |
| `song16_kinkaku` | 16 s | `song16` opening on Kinkaku-ji, where it also ends, so that it loops without a seam |
| `song14_cuts` | 13.7 s | A try-out in the opposite style: hard cuts on the beat, two clips per temple where the footage has two, and more colour |

`serene30`, shot by shot:

| Time | Picture | Music |
|---|---|---|
| 0:00 | A pond at Daigo-ji: the camera tilts up from the reflection to the maples — title | A distant bell; the koto rises with the camera |
| 0:05 | 1 / 5 Daigo-ji — slow pan across the Benten-dō hall, coming to rest | The theme, plainly |
| 0:09 | 2 / 5 Eikando — the pond in the rain | Shakuhachi |
| 0:13 | 3 / 5 Ruriko-in — the gold window in the mirror table, dissolving to the pink one | Koto climbs and comes back down |
| 0:20 | 4 / 5 Tofuku-ji — focus drifts from the leaves to Tsūten-kyō, then time slows | A held breath, then three steps up |
| 0:24 | 5 / 5 Kinkaku-ji — held to the end, fade to black | Home; the bell again |

`scenes30` adds a second scene where the footage has one: the Benten-dō hall
from the front at Daigo-ji, the bridge under a clearing sky at Eikando, the koi
pond at Ruriko-in and a sub-temple gate at Tofuku-ji, which leads into the view
of Tsūten-kyō. Each temple's name stays up through both of its scenes.
`scenes20` is the same sequence, tightened: at that pace the Tofuku-ji focus
pull would flash by, so it goes straight from the gate to the wide view,
already in focus.

Each cut can be rendered in two looks (`--look`):

- `clean` (the default): the phone's own picture, HDR at 30 fps, plus a
  standard-range copy.
- `cinematic`: a standard-range master at 24 fps. Every source frame is kept
  and shown at 24 fps, which plays the footage at 80 % speed (the usual way to
  conform 30p material, so nothing is interpolated or dropped). Camera moves
  get the blur of a 180-degree shutter. Cut points and music stay where they
  are in seconds; each shot simply covers a little less of its clip and ends
  on the same moment. The colour work is done in linear light before the
  grade:
  - The phone records colours well outside sRGB (in the opening pond shot,
    more than 40 % of the frame). Instead of clipping at the sRGB edge, which
    turns foliage neon and flat, they are folded in smoothly from 72 % of the
    way to the edge.
  - Each clip has a saturation trim, and the two clips whose maples sit
    furthest from the rest get their reds turned a few degrees, so reds and
    greens match from shot to shot.
  - In the song-timed cuts the shots are also matched for how much colour
    they carry. Kinkaku-ji (evening light on dark water) and Tofuku-ji (a dark
    foreground under a white sky) measured about two thirds of the others, so
    those two get their shadows and mid-tones opened (`lift`) and more colour,
    and the three most vivid shots a little less. Colourfulness across the
    shots now spans a factor of 1.13, down from 1.68.
  - Then a film grade (a soft toe and shoulder, cool shadows against warm
    highlights), a slightly stronger vignette and light sharpening. No grain.

`scenes16` is built for the loop: it opens at full brightness with the title
already up and the first note on the first frame, and it holds Kinkaku-ji,
bright, to the last frame. There is no fade at either end. The title stays
until the Daigo-ji name replaces it, and the captions are sized like ones made
in the Instagram editor (the temple name is about half the frame wide).

It is phrased by temple rather than by shot, so that it does not tick like a
slideshow. Shot lengths run from 1.5 to 2.5 s, longest on the Daigo-ji hall,
the gold window and Kinkaku-ji. A temple's second scene comes in on a soft cut
(a sixth of a second); a new temple arrives on a half-second dissolve, and
Kinkaku-ji on a slower one. The drift on the still shots alternates between
moving in and easing out. In the score the harmony arrives with each temple,
and inside Eikando and Ruriko-in it moves half a second after or before the
picture cuts, never on it; the piano takes a breath before each new chord.

`song16` is `scenes16` re-timed to a song chosen in the Instagram editor
instead of the original score. The song was measured from its bass line: the
bass enters on a downbeat at 1.29 s, and from there the chords change once a
bar of 2.07 s (116 bpm). Every transition sits on a beat, within a frame: the
pond gives way to the Daigo-ji hall as the bass enters, Tofuku-ji and
Kinkaku-ji arrive on chord changes, Ruriko-in on a bar line, and second scenes
come in on a soft cut: at Eikando one beat after the chord has moved, at
Ruriko-in on the chord change itself, so the window and the koi pond get a bar
each. The title holds
across the first of these, over the hall, for two beats. Render it without
`--music` and add the song in the app, starting at the same point of the song;
the grid is the two constants above the `beat()` helper in `reel/build.py`.

Two variants of `song16` replace the pond, its darkest and least recognisable
image, as the opening shot; everything from the Daigo-ji hall on is shared.
`song16_daigo` opens on the sunlit side of the same hall, still panning.
`song16_kinkaku` is a `loop` cut: its last shot does not stop at the end but
runs on through the loop point and opens the reel. That shot is rendered once
(one stabilisation, one exposure, one continuous push-in) and split across the
two ends of the timeline, so the last frame and the first are consecutive
frames of the same take. Only the type changes there: the Kinkaku-ji name fades
in the last fifth of a second, the title in the first, and the dark bands
behind them cross-fade across the loop point. Its title is the promise in five
words, "5 Kyoto temples for autumn": it names the place, counts what is coming
(which is what the 1 / 5 to 5 / 5 counter then pays off) and gives the season,
with both lines at one size, in the water below the pavilion's reflection.

`song14_cuts` tries the opposite of the serene cuts, on the same song: hard
cuts on the beat, and each temple filling one bar so that it changes with the
chord. Where the footage has two clips of a temple it gets two shots of two
beats, about a second each (the Daigo-ji hall across the pond and the small
waterfalls under the maples; the Eikando pond and a maple before the temple roof; the
Ruriko-in mirror table and the koi; at Tofuku-ji the view of Tsūten-kyō and a
maple over a sub-temple gate). Kinkaku-ji has one good clip, so it gets one
shot of a whole bar. The title, "5 Kyoto temples for autumn", holds over the
pavilion and two teaser shots from Ruriko-in: the red window, then the moss
garden. The red window comes from a second clip of the room, taken further
back, so the maples stand over the railing with their reflection in the
floor, and no clip is used twice. A third of that clip's frame is the dark
room; the shot is enlarged by 1.45 and placed so that the dark sits in the
bottom strip that Instagram's caption covers, and it is cut just before the
pan comes to rest. Being enlarged, it gets no shutter blur and an unsharp
mask on its luminance (`sharpen`), limited so the dark railing gets no halo.

The phone renders the maples in those two shots pink to lilac: in the red
window, 13 % of the warm foliage measured in purple and pink hues, against
under 1 % in the maples of the other temples. `depink` pulls hues between red
and blue back toward red, keeping luminance and strength of colour, and
leaves red, blue and the whole yellow and green side alone. The window's reds
are also paler than the rest, and more colour overall turns that clip's
greens mint, so `red_sat` strengthens the reds alone, and the mid-tones go
darker. Like `song16_kinkaku` it opens
and closes on Kinkaku-ji as one take, and it ends on the bar line where the
song returns to A minor.

This cut also carries more colour than the serene ones. A cut can set
`vibrance`, which adds colour in proportion to the room a pixel still has
before the sRGB edge: muted tones (moss, water, sky, the far hillside) come
up, and the strongest reds, the first to turn neon, stay where they are.
At 0.45, colourfulness rises by 7 to 17 % per shot, while the share of the
picture at the gamut edge grows by less than one percentage point.

Its type is plain (`plain_type`), so that the reel reads as someone sharing a
trip and not as an advert: "5 Kyoto temples for autumn" in a bold sans, in
sentence case, about three quarters of the frame wide, with no kanji line and
no hairlines above it; the place cards keep their layout (1 / 5, name, kanji)
in the same face. The serene cuts keep the serif capitals. `--untitled-out`
writes a second copy without the title in the same pass, place names kept,
for a title added in the Instagram editor.

In the song-timed cuts the Ruriko-in mirror table is cropped to the window and
its reflection, so that they fill the frame with none of the dark room left
around them, and the shot uses the first two seconds of the pan, before a post
swings into view.

Craft notes:

- The phone records 10-bit HLG HDR and the reel stays in it end to end (HEVC
  Main 10, BT.2020, HLG), the format Instagram's own editor exports. A
  standard-range copy is tone-mapped from the finished HDR master.
- Hand-held pans and tilts are stabilised by following a smoothed version of
  the measured camera path, which takes out the shake and softens the starts
  and stops without changing where the camera goes.
- The still shots drift in by about three percent. That is the only zoom.
- After the focus lands at Tōfuku-ji the shot runs at one-third speed, with
  the in-between frames built from optical flow.
- A light bloom lets the highlights breathe, like a diffusion filter.
- White type is set at 75 % HLG signal, the HDR reference white (about
  200 nits), so it does not glare against the scenery; the standard-range copy
  gets brighter type, because tone mapping would turn that level grey. Type is
  centred, sits on a soft dark band, stays readable for at least two seconds
  and stays inside the Reels safe area.

Two earlier cuts are in the history of this branch: a 43-second version ending
on Mt. Fuji, and a 21-second version with a cut every 0.8 s.

## The music — "Momiji" (紅葉)

An original piece in `music/compose.py`: F major at 60 BPM, no percussion —
soft piano figures, a warm pad, and koto and shakuhachi trading unhurried
phrases. The harmony changes where the picture dissolves, so each cut has its
own variant of the piece with the same name. The script writes a MIDI file;
`music/render.sh` renders it with FluidSynth in a large hall and brings it to
−16 LUFS.

Because it is original, the track is free of any third-party music rights. To
use a song from Instagram's library instead, upload a silent master and add
the song in the app.

## Rebuilding

Requirements: `ffmpeg` (with zscale, libx265 and libx264), `fluidsynth` with
the FluidR3_GM soundfont, Python 3 with `numpy`, `scipy`, `pillow`,
`opencv-python-headless` and `mido`.

```sh
cut=serene30                                      # or serene20, scenes30, scenes20, scenes16 (song16: no score)
reel/fetch_fonts.sh                               # title fonts -> reel/fonts
music/render.sh $cut work/music                   # score -> work/music/momiji_$cut.wav
python3 reel/build.py --cut $cut --clips <original clips> --music work/music/momiji_$cut.wav \
        --out output/kyoto_${cut}_hdr.mp4 --sdr-out output/kyoto_${cut}_sdr.mp4
python3 reel/cover.py --clips <original clips> --out output/cover.jpg   # the Daigo-ji hall, with the title
```

`--sdr-out` writes the standard-range copy in the same pass; with `--look
cinematic`, `--out` is itself the standard-range master. `build.py
--preview` renders a half-size standard-range proxy; `--only <shot>` renders
one shot; `--untitled-out <file>` also writes a copy without the title;
omitting `--music` writes a silent master. The shot lists,
dissolve points and title timings are the `CUTS` table at the top of
`reel/build.py`.

## Credits

- Soundfont: FluidR3_GM by Frank Wen (MIT licence).
- Fonts: Cormorant Garamond, Shippori Mincho, Inter and Noto Sans JP (SIL Open Font License).
