#!/usr/bin/env python3
"""Assemble the Kyoto reel (serene cuts, HDR).

    python3 reel/build.py --cut <name> --clips <dir with the original phone clips> --out <mp4>
                          [--look cinematic] [--sdr-out <mp4>] [--music <wav>] [--preview]
                          [--only SHOT] [--no-text]

Unhurried shots, each played in real time and joined by slow dissolves; the
picture fades up from black and back down at the end.  Nothing is sped up and
there are no hard cuts.  The phone shoots 10-bit HLG HDR and the reel stays in
it from decode to encode (HEVC Main 10, BT.2020, HLG), the same format
Instagram's own editor exports.

Cuts (see CUTS below):
  serene30   one scene per temple, 29.5 s
  serene20   the same shape in 20 s
  scenes30   up to two scenes per temple, 30 s
  scenes20   the same nine scenes in 20 s
  scenes16   eight scenes in 16 s, phrased by temple, with the original score
  song16     the same eight scenes re-timed to the beats of the song it is posted with
  song16_daigo, song16_kinkaku   song16 with a stronger opening shot
  song14_cuts   a try-out: hard cuts on the beat, two clips per temple where there are two, more colour
"""
import argparse
import glob
import os
import subprocess
import sys

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import titles  # noqa: E402

W, H = 1080, 1920
SRC_FPS = 30   # what the phone shoots; shot lists below count dissolves and fades in these frames
FPS = 30       # output frame rate, set by the look

# --------------------------------------------------------------------- edit
# Shots: `at` is where the dissolve into the shot is centred (seconds); the
# score changes harmony at the same moments.  start: seconds into the source.
# zoom: (from, to) is a drift of a few percent over the whole shot, not a move.
# stab: smoothing (in frames) of the measured hand-held camera path.
# slow: (frames of real time, factor) - after that, time is stretched.
# Text: (kind, payload, in_s, out_s, fade_in_s, fade_out_s).
POND = dict(clip="20261127_135620", stab=12)           # tilt up from the reflection to the maples
DAIGO_SUN = dict(clip="20261127_133641", stab=12)      # pan across the Benten-do hall, coming to rest
DAIGO_FRONT = dict(clip="20261127_142737", stab=12)    # pan settling on the hall and its reflection
EIKAN_RAIN = dict(clip="20261128_112904", stab=15, focus=(0.60, 0.36))
EIKAN_BRIDGE = dict(clip="20261128_115033", stab=12, focus=(0.45, 0.36))
EIKAN_ROOF = dict(clip="20261128_120249", stab=12, focus=(0.62, 0.22))  # a red maple before the temple roof
RURI = dict(clip="20261128_092625", stab=12, zoom=(1.10, 1.10), focus=(0.50, 0.22))  # the mirror table
RURI_KOI = dict(clip="20261128_094258", stab=15, focus=(0.50, 0.66))
TOFUKU = dict(clip="20261129_115701", stab=10, hold_exposure=1.30, hold_strength=0.6)  # focus pull to Tsuten-kyo
TOFUKU_GATE = dict(clip="20261129_114532", stab=15, focus=(0.50, 0.42))
KINKAKU = dict(clip="20261128_153619", stab=15, focus=(0.52, 0.30), hold_exposure=1.0)


def place(number, latin, kanji, t0, t1, fade_in=0.6, fade_out=0.5):
    return ("place", (number, latin, kanji), t0, t1, fade_in, fade_out)


# The song the reel is posted with (16 s of it, as placed in the Instagram editor), measured
# from its bass line: the bass enters on a downbeat at 1.29 s, and from there the chords change
# once a bar of 2.066 s (116 bpm): F, G, Am, Am, F, G, Am.  beat(k) is the time of beat k, with
# beat 0 on that first downbeat; every fourth beat is a bar line.
SONG_T0, SONG_BEAT = 1.2925, 0.5166


def beat(k):
    return round(SONG_T0 + SONG_BEAT * k, 3)


CUTS = {
    # one scene per temple (Ruriko-in: two views of the same room)
    "serene30": dict(
        end=29.5, dissolve=30, fade_in=40, fade_out=54,
        shots=[
            dict(POND, name="pond", at=0.0, start=3.00),
            dict(DAIGO_SUN, name="daigo", at=5.0, start=2.00),
            dict(EIKAN_RAIN, name="eikando", at=9.0, start=0.50, zoom=(1.00, 1.03)),
            dict(RURI, name="ruri_gold", at=13.0, start=0.00),
            dict(RURI, name="ruri_pink", at=16.5, start=7.90),
            dict(TOFUKU, name="tofuku", at=20.0, start=1.90, slow=(69, 3)),
            dict(KINKAKU, name="kinkaku", at=24.5, start=0.00, zoom=(1.00, 1.035)),
        ],
        text=[
            ("title", None, 0.9, 4.7, 0.9, 0.8),
            place(1, "Daigo-ji", "醍醐寺", 5.7, 8.6, 0.7, 0.6),
            place(2, "Eikando", "永観堂", 9.7, 12.6, 0.7, 0.6),
            place(3, "Ruriko-in", "瑠璃光院", 13.7, 19.6, 0.7, 0.6),
            place(4, "Tofuku-ji", "東福寺", 20.7, 24.1, 0.7, 0.6),
            place(5, "Kinkaku-ji", "金閣寺", 25.2, 99.0, 0.8, 0.6),
        ],
    ),
    # the same shape in 20 seconds: six shots of 3 to 4 seconds
    "serene20": dict(
        end=20.0, dissolve=26, fade_in=30, fade_out=46,
        shots=[
            dict(POND, name="pond", at=0.0, start=4.00),
            dict(DAIGO_SUN, name="daigo", at=3.5, start=3.00),
            dict(EIKAN_RAIN, name="eikando", at=6.5, start=1.00, zoom=(1.00, 1.025)),
            dict(RURI, name="ruri_pink", at=9.5, start=8.40),
            dict(TOFUKU, name="tofuku", at=12.5, start=2.60, slow=(54, 3)),
            dict(KINKAKU, name="kinkaku", at=16.0, start=0.30, zoom=(1.00, 1.03)),
        ],
        text=[
            ("title", None, 0.7, 3.2, 0.8, 0.7),
            place(1, "Daigo-ji", "醍醐寺", 3.9, 6.3),
            place(2, "Eikando", "永観堂", 6.9, 9.3),
            place(3, "Ruriko-in", "瑠璃光院", 9.9, 12.3),
            place(4, "Tofuku-ji", "東福寺", 12.9, 15.8),
            place(5, "Kinkaku-ji", "金閣寺", 16.4, 99.0, 0.7),
        ],
    ),
    # up to two scenes per temple; each name stays up through both
    "scenes30": dict(
        end=30.0, dissolve=24, fade_in=30, fade_out=54,
        shots=[
            dict(POND, name="pond", at=0.0, start=4.00),
            dict(DAIGO_FRONT, name="daigo", at=3.5, start=5.30, zoom=(1.00, 1.02), focus=(0.50, 0.30)),
            dict(EIKAN_RAIN, name="eikan_rain", at=6.5, start=1.00, zoom=(1.00, 1.025)),
            dict(EIKAN_BRIDGE, name="eikan_bridge", at=9.5, start=2.00, zoom=(1.00, 1.025)),
            dict(RURI, name="ruri_pink", at=12.5, start=8.00),
            dict(RURI_KOI, name="ruri_koi", at=16.0, start=0.60, zoom=(1.00, 1.03)),
            dict(TOFUKU_GATE, name="gate", at=19.0, start=0.90, zoom=(1.00, 1.03)),
            dict(TOFUKU, name="tofuku", at=22.0, start=2.60, slow=(54, 3)),
            dict(KINKAKU, name="kinkaku", at=25.5, start=0.20, zoom=(1.00, 1.035)),
        ],
        text=[
            ("title", None, 0.3, 3.2, 0.6, 0.5),
            place(1, "Daigo-ji", "醍醐寺", 3.4, 6.4, 0.45, 0.45),
            place(2, "Eikando", "永観堂", 6.7, 12.3, 0.5, 0.5),
            place(3, "Ruriko-in", "瑠璃光院", 12.7, 18.8, 0.5, 0.5),
            place(4, "Tofuku-ji", "東福寺", 19.2, 25.3, 0.5, 0.5),
            place(5, "Kinkaku-ji", "金閣寺", 25.7, 99.0, 0.6),
        ],
    ),
    # the same nine scenes in 20 seconds: about 2 s each, with 0.4 s dissolves
    "scenes20": dict(
        end=20.0, dissolve=12, fade_in=18, fade_out=24,
        shots=[
            dict(POND, name="pond", at=0.0, start=4.60),
            dict(DAIGO_FRONT, name="daigo", at=2.5, start=5.70, zoom=(1.00, 1.015), focus=(0.50, 0.30)),
            dict(EIKAN_RAIN, name="eikan_rain", at=5.0, start=1.50, zoom=(1.00, 1.02)),
            dict(EIKAN_BRIDGE, name="eikan_bridge", at=7.0, start=2.60, zoom=(1.00, 1.02)),
            dict(RURI, name="ruri_pink", at=9.0, start=9.40),
            dict(RURI_KOI, name="ruri_koi", at=11.0, start=1.00, zoom=(1.00, 1.02)),
            dict(TOFUKU_GATE, name="gate", at=13.0, start=1.20, zoom=(1.00, 1.02)),
            # the wide view only, already in focus: the short sharp tail of the clip at one-third speed
            dict(TOFUKU, name="tofuku", at=15.0, start=4.30, slow=(0, 3)),
            dict(KINKAKU, name="kinkaku", at=17.0, start=0.50, zoom=(1.00, 1.025)),
        ],
        text=[
            # each name comes in with its temple's first scene, stays up through the second,
            # and is fully readable for at least 2 s (the pond is the title's; the hall is Daigo-ji's)
            ("title", None, 0.0, 2.3, 0.4, 0.3),
            place(1, "Daigo-ji", "醍醐寺", 2.4, 5.0, 0.3, 0.3),
            place(2, "Eikando", "永観堂", 5.05, 8.95, 0.3, 0.3),
            place(3, "Ruriko-in", "瑠璃光院", 9.05, 12.95, 0.3, 0.3),
            place(4, "Tofuku-ji", "東福寺", 13.05, 16.95, 0.3, 0.3),
            place(5, "Kinkaku-ji", "金閣寺", 17.05, 99.0, 0.3),
        ],
    ),
    # 16 seconds, eight scenes, made to loop: it opens at full brightness with the title up and
    # holds Kinkaku-ji to the last frame.  It is phrased by temple, not by shot, so that it does
    # not tick like a slideshow: shot lengths run from 1.5 to 2.5 s, a temple's second scene
    # comes in on a soft cut (`mix=5`, a sixth of a second) while a new temple arrives on a slow
    # dissolve, and the drift on the still shots changes direction.  `sat` trims each clip's
    # colour so the reds and greens sit at the same strength from shot to shot, `red_hue` turns
    # a clip's maples a few degrees to match the others, and `exposure` lifts the one clip that
    # was shot darker.
    "scenes16": dict(
        end=16.0, dissolve=15, fade_in=0, fade_out=0,
        shots=[
            dict(POND, name="pond", at=0.0, start=4.90, sat=0.80, red_hue=3.0),
            dict(DAIGO_FRONT, name="daigo", at=2.0, start=5.57, zoom=(1.00, 1.015), focus=(0.50, 0.30), sat=0.95),
            dict(EIKAN_RAIN, name="eikan_rain", at=4.5, start=1.20, zoom=(1.00, 1.02), sat=0.95),
            dict(EIKAN_ROOF, name="eikan_roof", at=6.25, start=1.00, zoom=(1.035, 1.00), sat=0.80, red_hue=1.0,
                 exposure=1.2, mix=5),
            dict(RURI, name="ruri_gold", at=7.75, start=0.10, sat=0.90),
            dict(RURI_KOI, name="ruri_koi", at=10.0, start=1.00, zoom=(1.00, 1.035), sat=0.92, mix=5),
            dict(TOFUKU, name="tofuku", at=11.5, start=4.30, slow=(0, 3), sat=0.82, red_hue=2.5),
            dict(KINKAKU, name="kinkaku", at=13.5, start=0.80, zoom=(1.00, 1.03), sat=0.95, mix=21),
        ],
        text=[
            ("title", None, -0.5, 2.0, 0.4, 0.25),  # up on the first frame, until the first name comes
            place(1, "Daigo-ji", "醍醐寺", 2.0, 4.5, 0.18, 0.18),
            place(2, "Eikando", "永観堂", 4.5, 7.75, 0.18, 0.18),
            place(3, "Ruriko-in", "瑠璃光院", 7.75, 11.5, 0.18, 0.18),
            place(4, "Tofuku-ji", "東福寺", 11.5, 13.5, 0.18, 0.18),
            place(5, "Kinkaku-ji", "金閣寺", 13.5, 99.0, 0.18),
        ],
    ),
    # The 16-second cut re-timed to that song.  Every transition sits on a beat, and the strong
    # ones on the song's own events: the pond gives way to the Daigo-ji hall as the bass enters,
    # Tofuku-ji and Kinkaku-ji arrive on chord changes, Ruriko-in on a bar line.  The title holds
    # across the first of these, over the hall, until the Daigo-ji name replaces it two beats
    # later.  Second scenes come in on a soft cut: at Eikando one beat after the chord has moved,
    # at Ruriko-in on the chord change itself, so the window and the koi pond get a bar each.
    # The shots are also matched for how much colour they carry.  Kinkaku-ji (evening light on
    # dark water) and Tofuku-ji (a dark foreground under a white sky) measured about two thirds
    # of the others, so those two get their shadows opened (`lift`) and more colour, and the
    # three most vivid shots a little less.
    "song16": dict(
        end=16.0, dissolve=15, fade_in=0, fade_out=0,
        band_gap=0.3,  # the dark band behind the type leaves with a name that fades out early
        shots=[
            dict(POND, name="pond", at=0.0, start=5.74, sat=0.80, red_hue=3.0),
            dict(DAIGO_FRONT, name="daigo", at=beat(0), start=5.10, zoom=(1.00, 1.015), focus=(0.50, 0.30),
                 sat=0.90, mix=8),                                              # the bass enters
            dict(EIKAN_RAIN, name="eikan_rain", at=beat(6), start=1.20, zoom=(1.00, 1.02), sat=0.95),
            dict(EIKAN_ROOF, name="eikan_roof", at=beat(9), start=1.00, zoom=(1.035, 1.00), sat=0.80,
                 red_hue=1.0, exposure=1.2, mix=5),
            # the mirror table, cropped to the window and its reflection: none of the dark room
            # around them, and the first two seconds of the pan, before a post swings into view
            dict(RURI, name="ruri_gold", at=beat(12), start=-0.40, zoom=(1.36, 1.36), focus=(0.56, 0.34),
                 sat=0.84),                                                     # bar line
            dict(RURI_KOI, name="ruri_koi", at=beat(16), start=1.00, zoom=(1.00, 1.035), sat=0.90, mix=5),  # F
            dict(TOFUKU, name="tofuku", at=beat(20), start=4.30, slow=(0, 3), sat=0.88, lift=1.28, red_hue=2.5),  # G
            dict(KINKAKU, name="kinkaku", at=beat(24), start=0.80, zoom=(1.00, 1.03), sat=1.18, lift=1.10,
                 mix=21),                                                       # Am
        ],
        text=[
            ("title", None, -0.5, beat(2) + 0.06, 0.4, 0.22),
            place(1, "Daigo-ji", "醍醐寺", beat(2) - 0.02, beat(6), 0.18, 0.18),
            # At Eikando and Ruriko-in the name carries over the soft cut and fades during the
            # second scene, leaving the rest of it clean: after a beat at Eikando, whose first
            # scene is short, and almost straight away at Ruriko-in, where it has had a full bar.
            place(2, "Eikando", "永観堂", beat(6), beat(10) + 0.50, 0.18, 0.50),
            place(3, "Ruriko-in", "瑠璃光院", beat(12), beat(16) + 0.63, 0.18, 0.40),
            place(4, "Tofuku-ji", "東福寺", beat(20), beat(24), 0.18, 0.18),
            place(5, "Kinkaku-ji", "金閣寺", beat(24), 99.0, 0.18),
        ],
    ),
}


def _song16(**changes):
    """song16 with another opening: everything from the Daigo-ji hall on is shared."""
    base = CUTS["song16"]
    return dict(base, **changes)


# Opens on the sunlit side of the Daigo-ji hall, still panning, in place of the pond: a brighter
# first image that already shows a temple.  The bass entry then takes it round to the front.
CUTS["song16_daigo"] = _song16(
    shots=[dict(DAIGO_SUN, name="daigo_sun", at=0.0, start=2.90, sat=0.92)] + CUTS["song16"]["shots"][1:],
)

# Opens on Kinkaku-ji, which is also where it ends, so the reel loops without a seam: the last
# shot runs on through the loop point (one render, one continuous push-in) and only the type
# changes.  The Kinkaku-ji name fades in the last fifth of a second and the title in the first.
# The title is the promise in five words, "5 Kyoto temples for autumn", both lines at one
# size, set in the water below the pavilion's reflection.
CUTS["song16_kinkaku"] = _song16(
    loop=True,
    shots=CUTS["song16"]["shots"][1:-1] + [
        dict(KINKAKU, name="kinkaku", at=beat(24), start=0.80, zoom=(1.00, 1.045), sat=1.18, lift=1.10, mix=21)],
    text=[("promise", dict(line2="FOR AUTUMN", size2=72, tracking2=10, top=1262, gap2=16),
           0.0, beat(2) + 0.06, 0.2, 0.22)] + CUTS["song16"]["text"][1:-1] + [
        place(5, "Kinkaku-ji", "金閣寺", beat(24), 16.0, 0.18, 0.2)],
)

# A try-out in the opposite direction: the same song and hard cuts on the beat.  Each temple
# fills one bar, so it changes with the chord, and gets two shots of two beats (about a second
# each) from two different clips; Kinkaku-ji has one good clip, so it gets one shot of a whole
# bar.  No clip appears twice.  The reel
# still opens and closes on Kinkaku-ji as one continuous take, and the title holds over the
# pavilion and two teaser shots, a bar and the intro.  13.7 s, ending on the bar line where
# the song returns to A minor.  It also carries more colour than the serene cuts (`vibrance`).
# Its type is plain (`plain_type`): a bold sans in sentence case, as someone would set it in the
# Instagram editor, where the serene cuts have serif capitals, kanji and hairlines.
CUTS["song14_cuts"] = dict(
    end=beat(24), dissolve=0, fade_in=0, fade_out=0, loop=True, band_gap=0.3, vibrance=0.45, plain_type=True,
    shots=[
        # the title bar: two teasers from Ruriko-in.  First the red window, from a second clip
        # of the room taken further back: the maples over the railing and their reflection in
        # the floor.  A third of that clip's frame is the dark room, so it is enlarged and
        # placed with the dark at the very bottom, where Instagram's caption sits; the pan is
        # taken just before it comes to rest.  The phone renders these maples pink to lilac and
        # pale, so their hues are pulled back to red (`depink`), the reds alone get more colour
        # (`red_sat`; more colour overall turns this clip's greens mint) and the mid-tones go
        # darker, until the reds sit with the maples of the other shots.  Enlarged, so no
        # shutter blur and some sharpening.  Then the moss garden, whose maple has the same cast.
        dict(clip="20261128_092414", stab=12, name="tease_red", at=beat(0), start=8.70, zoom=(1.45, 1.45),
             focus=(0.55, 0.554), sat=0.95, lift=0.83, red_hue=3.0, red_sat=1.8, depink=6.0, vibrance=0.10,
             shutter=0.0, sharpen=0.8),
        dict(clip="20261128_094225", stab=12, name="tease_moss", at=beat(2), start=8.40, sat=1.05, vibrance=0.30,
             depink=3.0),
        # 1 Daigo-ji: the hall across the pond, then the small waterfalls under the maples
        dict(DAIGO_FRONT, name="daigo_wide", at=beat(4), start=7.20, zoom=(1.00, 1.02), focus=(0.50, 0.30), sat=0.90),
        # (cropped in so the falls read on a phone; its greens were the neon ones, so less extra colour)
        dict(POND, name="daigo_falls", at=beat(6), start=8.00, zoom=(1.23, 1.26), focus=(0.50, 0.20), sat=0.80,
             red_hue=3.0, vibrance=0.25),
        # 2 Eikando: the pond in the rain, then a maple before the temple roof
        dict(EIKAN_RAIN, name="eikan_wide", at=beat(8), start=1.30, zoom=(1.00, 1.02), sat=0.95),
        dict(EIKAN_ROOF, name="eikan_close", at=beat(10), start=1.40, zoom=(1.035, 1.015), sat=0.80, red_hue=1.0,
             exposure=1.2),
        # 3 Ruriko-in: the mirror table with the reflection filling the frame, then the koi
        dict(RURI, name="ruri_table", at=beat(12), start=0.00, zoom=(1.36, 1.36), focus=(0.50, 0.34), sat=0.84),
        dict(RURI_KOI, name="ruri_koi", at=beat(14), start=1.30, zoom=(1.45, 1.50), focus=(0.50, 0.68), sat=1.02),
        # 4 Tofuku-ji: the view of Tsuten-kyo, then a maple over a sub-temple gate
        dict(TOFUKU, name="tofuku_bridge", at=beat(16), start=4.10, sat=0.88, lift=1.28, red_hue=2.5),
        dict(TOFUKU_GATE, name="tofuku_gate", at=beat(18), start=1.20, zoom=(1.00, 1.03), sat=0.92),
        # 5 Kinkaku-ji: one shot, the wide that runs on through the loop point
        dict(KINKAKU, name="kinkaku", at=beat(20), start=0.60, zoom=(1.00, 1.04), sat=1.18, lift=1.10),
    ],
    text=[
        ("promise", None, 0.0, beat(4), 0.2, 0.10),
        place(1, "Daigo-ji", "醍醐寺", beat(4) - 0.02, beat(8), 0.10, 0.10),
        place(2, "Eikando", "永観堂", beat(8) - 0.02, beat(12), 0.10, 0.10),
        place(3, "Ruriko-in", "瑠璃光院", beat(12) - 0.02, beat(16), 0.10, 0.10),
        place(4, "Tofuku-ji", "東福寺", beat(16) - 0.02, beat(20), 0.10, 0.10),
        place(5, "Kinkaku-ji", "金閣寺", beat(20) - 0.02, beat(24), 0.10, 0.2),
    ],
)
PLACES = 5

GLOW_SIGMA = 26     # pixels
TEXT_WHITE = 0.75      # HLG signal for white type: HDR reference white (BT.2408), about 203 nits
SDR_TEXT_WHITE = 0.92  # in the tone-mapped standard-range copy, where 0.75 would come out grey
# soft dark band behind the type so it holds against bright scenery: (centre y, sigma, strength)
SCRIM = {"title": (1185, 220, 0.26), "place": (1316, 145, 0.42), "promise": (1378, 150, 0.40)}
TITLE_CY = 1180        # where the title sits unless a cut moves it (`title_cy`)
SCRIM_WIDTH = 380      # the gradient is strongest behind the caption and eases to 55 % at the frame edges
SCRIM_LEAD = 0.2       # the band leads and trails the type by this much, so changeovers cross-fade

DECODE = "zscale=min=2020_ncl:rin=limited:m=gbr:r=full,format=gbrp16le"
ENCODE = "zscale=min=gbr:rin=full:m=2020_ncl:r=limited,format=yuv420p10le"
TONEMAP = ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
           "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,eq=gamma=1.06:saturation=1.03")
# The same tone map with a film grade applied in 16-bit RGB before the picture goes to 8-bit:
# a soft toe and shoulder, and cool shadows against warm highlights.  Everything is done in RGB,
# so the encoded picture never leaves the sRGB cube (a saturation boost in YUV can).
FILM_TONEMAP = ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
                "zscale=t=bt709,format=gbrp16le,"
                "curves=all='0/0 0.08/0.103 0.25/0.255 0.5/0.517 0.75/0.782 1/0.975',"
                "colorbalance=rs=-0.02:bs=0.025:rh=0.03:bh=-0.035,"
                "zscale=min=gbr:rin=full:m=bt709:r=tv,format=yuv420p,"
                "unsharp=5:5:0.35:5:5:0")   # light: phone noise reduction leaves foliage soft

# The look.  "clean" is the phone's own HDR picture at 30 fps.  "cinematic" is a standard-range
# master at 24 fps: every source frame is kept and shown at 24 fps (80 % speed, the usual way
# to conform 30p footage, so nothing is interpolated or dropped), camera moves get the blur of
# a 180-degree shutter, colours are folded softly into sRGB instead of clipping at its edge
# (`fit`), and the picture gets the film grade and a slightly stronger vignette.  No grain.
LOOKS = {
    "clean": dict(fps=30, vignette=0.09, glow=0.16, shutter=0.0, grain=0.0, sat=1.0, fit=False, tonemap=TONEMAP),
    "cinematic": dict(fps=24, vignette=0.14, glow=0.10, shutter=0.5, grain=0.0, sat=0.96, fit=True,
                      tonemap=FILM_TONEMAP),
}
LOOK = "clean"
VIGNETTE = GLOW = SHUTTER = GRAIN = 0.0  # set by set_look()
LOOK_SAT, GAMUT_FIT = 1.0, False
VIG = None
SDR_CHAIN = TONEMAP


def set_look(name):
    """Select the look: frame rate, lens character and the standard-range grade."""
    global LOOK, FPS, VIGNETTE, GLOW, SHUTTER, GRAIN, SDR_CHAIN, VIG, LOOK_SAT, GAMUT_FIT
    look = LOOKS[name]
    LOOK, FPS, SDR_CHAIN = name, look["fps"], look["tonemap"]
    LOOK_SAT, GAMUT_FIT = look["sat"], look["fit"]
    VIGNETTE, GLOW, SHUTTER, GRAIN = look["vignette"], look["glow"], look["shutter"], look["grain"]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
    VIG = (1.0 - VIGNETTE * np.clip(r, 0, 1) ** 2.2)[..., None].astype(np.float32)


def timeline(cut):
    """Frame ranges of a cut at the output frame rate.

    A shot dissolves in over its own `mix` (the cut's `dissolve` unless the shot says
    otherwise; 0 is a hard cut) and runs half of that before its boundary and half of the
    next shot's after.
    Returns the shots, the total frame count and the fade lengths in output frames.

    In a `loop` cut the last shot does not stop at the end: it runs on through the loop point
    and opens the reel, until the first listed shot dissolves in.  It is rendered once and
    comes back as two timeline entries that share that render, so the picture is continuous
    from the last frame to the first.
    """
    loop = bool(cut.get("loop"))

    def span(fps):
        total = int(round(cut["end"] * fps))
        mixes = [s.get("mix", cut["dissolve"]) for s in cut["shots"]]  # 0 is a hard cut
        halves = [max(1, int(round(m * fps / SRC_FPS / 2))) if m else 0 for m in mixes]
        opening = int(round(cut["shots"][0]["at"] * fps)) + halves[0] if loop else 0
        out = []
        for i, shot in enumerate(cut["shots"]):
            last = i + 1 == len(cut["shots"])
            nxt = cut["end"] if last else cut["shots"][i + 1]["at"]
            out.append((max(0, int(round(shot["at"] * fps)) - (halves[i] if i or loop else 0)),
                        total + opening if last else min(total, int(round(nxt * fps)) + halves[i + 1])))
        return out, total, halves

    spans, total, halves = span(FPS)
    native, _, _ = span(SRC_FPS)
    shots = []
    for shot, (t0, t1), (s0, s1), half in zip(cut["shots"], spans, native, halves):
        shot = dict(shot, t0=t0, t1=t1, frames=t1 - t0, mix=2 * half)
        shot.setdefault("vibrance", cut.get("vibrance", 0.0))  # a cut can ask for more colour in every shot
        if FPS != SRC_FPS:
            # Conformed footage plays slower, so a shot uses less of its clip.  Keep the moment
            # the shot was built around: where a move comes to rest, or where the focus lands.
            if shot.get("slow"):
                head, factor = shot["slow"]
                kept = int(round(head * FPS / SRC_FPS))
                shot.update(slow=(kept, factor), start=shot["start"] + (head - kept) / SRC_FPS)
            else:
                shot["start"] += ((s1 - s0) - shot["frames"]) / SRC_FPS
        shot["start"] = max(0.0, shot["start"])  # a negative start only asks the conformed shot to end earlier
        shots.append(shot)
    if loop:
        whole = shots[-1]
        ending = total - whole["t0"]
        shots[-1] = dict(whole, t1=total, frames=ending, part=(0, ending), render=whole)
        shots.insert(0, dict(whole, name=whole["name"] + "_open", t0=0, t1=whole["t1"] - total, mix=0,
                             frames=whole["frames"] - ending, part=(ending, whole["frames"]), render=whole))
    scale = FPS / SRC_FPS
    timing = dict(fade_in=max(1, int(round(cut["fade_in"] * scale))),
                  fade_out=max(1, int(round(cut["fade_out"] * scale))))
    return shots, total, timing


# ------------------------------------------------------- HLG transfer curve
_A, _B, _C = 0.17883277, 0.28466892, 0.55991073


def hlg_to_linear(v):
    v = np.asarray(v, np.float64)
    return np.where(v <= 0.5, v * v / 3.0, (np.exp((v - _C) / _A) + _B) / 12.0)


def linear_to_hlg(e):
    e = np.clip(np.asarray(e, np.float64), 0, 1)
    return np.where(e <= 1 / 12, np.sqrt(3 * e), _A * np.log(np.maximum(12 * e - _B, 1e-9)) + _C)


_LIN16 = hlg_to_linear(np.arange(65536) / 65535.0)


def gain_lut(gain):
    """uint16 HLG code -> uint16 HLG code after an exposure change (linear light)."""
    return (linear_to_hlg(_LIN16 * gain) * 65535 + 0.5).astype(np.uint16)


def solve_gain(sample, target):
    """Exposure gain that brings the mean HLG signal of `sample` to `target`."""
    lin = _LIN16[sample]
    lo, hi = 0.2, 5.0
    for _ in range(18):
        mid = (lo * hi) ** 0.5
        if linear_to_hlg(lin * mid).mean() < target:
            lo = mid
        else:
            hi = mid
    return (lo * hi) ** 0.5


# ------------------------------------------------------------------- colour
_M_709 = np.array([[1.6605, -0.5876, -0.0728], [-0.1246, 1.1329, -0.0083], [-0.0182, -0.1006, 1.1187]], np.float32)
_M_2020 = np.linalg.inv(_M_709).astype(np.float32)   # BT.709 -> BT.2020, linear light
_LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
_LIN16F = _LIN16.astype(np.float32)
GAMUT_KNEE = 0.72  # colours within this share of the way to the sRGB edge are left alone


_K = np.float32(1 / np.sqrt(3))


_E1 = np.array([2, -1, -1], np.float32) / np.float32(np.sqrt(6))   # the red direction, across the grey axis
_E2 = np.array([0, 1, -1], np.float32) / np.float32(np.sqrt(2))    # green against blue


def colour(frame, sat=1.0, fit=False, red_hue=0.0, lift=1.0, vibrance=0.0, depink=1.0, red_sat=1.0):
    """uint16 HLG frame -> float32 HLG signal, with colour handled in linear light.

    `lift` above 1 opens the shadows and mid-tones and leaves the highlights where they are:
    a gamma on the luminance signal, with each pixel's colour scaled along with it, so a dark
    shot comes up without its sky clipping or its colours washing out.

    Saturation scales each pixel's colour about its own luminance.  `red_hue` turns the reds
    only, by that many degrees toward orange (negative: toward crimson), which is how the
    maples are matched from one clip to the next; luminance is kept.  `red_sat` scales the
    colour of those same reds only, for a clip whose maples are pale while its greens are not.  `fit` then folds what
    is still outside sRGB back inside: the distance to the gamut edge is compressed smoothly
    from the knee on, so strong colours keep their gradations instead of all landing on the edge.

    `vibrance` adds colour where there is room for it: a pixel gains in proportion to how far
    it still is from the sRGB edge, so muted tones come up and the strongest ones, which are
    the first to turn neon, stay where they are.

    `depink` above 1 takes a pink-lilac cast out of red foliage: hues between red and blue are
    pulled toward red (the hue's distance from red, as a share of the way to blue, is raised to
    that power), with luminance and strength of colour kept.  Red, blue and everything on the
    yellow and green side stay where they are.
    """
    rgb = _LIN16F[frame] @ _M_709.T
    y = (rgb @ _LUMA)[..., None]
    if lift != 1.0:
        y0 = np.maximum(y, 1e-6)
        v = np.where(y0 <= 1 / 12, np.sqrt(3 * y0), _A * np.log(np.maximum(12 * y0 - _B, 1e-6)) + _C)
        v = np.clip(v, 0, 1) ** (1.0 / lift)
        y = np.where(v <= 0.5, v * v / 3, (np.exp((v - _C) / _A) + _B) / 12).astype(np.float32)
        rgb = rgb * (y / y0)
    chroma = rgb - y
    if sat != 1.0:
        chroma *= sat
    if depink != 1.0:
        c0 = chroma - chroma.mean(axis=2, keepdims=True)
        a, b = c0 @ _E1, c0 @ _E2
        hue = np.arctan2(b, a)                         # red 0, magenta -60 degrees, blue -120
        u = np.clip(-hue / np.float32(2 * np.pi / 3), 0, 1)
        new = np.where((hue < 0) & (u < 1), -(u ** depink) * np.float32(2 * np.pi / 3), hue)
        mag = np.hypot(a, b)
        c0 = (mag * np.cos(new))[..., None] * _E1 + (mag * np.sin(new))[..., None] * _E2
        chroma = c0 - (c0 @ _LUMA)[..., None]
    if red_hue or red_sat != 1.0:
        r, g, b = chroma[..., 0], chroma[..., 1], chroma[..., 2]
        # how clearly red leads the other two channels, 0..1
        lead = (r - np.maximum(g, b)) / np.maximum(y[..., 0] + r, 1e-6)
        w = np.clip((lead - 0.08) / 0.30, 0, 1)
        w = w * w * (3 - 2 * w)
        if red_sat != 1.0:
            chroma = chroma * (1 + (red_sat - 1) * w)[..., None]
            r, g, b = chroma[..., 0], chroma[..., 1], chroma[..., 2]
        if red_hue:
            w = (w * np.sin(np.radians(red_hue)))[..., None]
            # small rotation about the grey axis: red -> orange for a positive angle
            turn = np.stack((b - g, r - b, g - r), axis=-1) * _K
            chroma = chroma + w * turn
            chroma -= (chroma @ _LUMA)[..., None]
    if vibrance:
        d = -chroma.min(axis=2, keepdims=True) / np.maximum(y, 1e-6)  # 0 grey .. 1 at the sRGB edge
        chroma *= 1 + vibrance * np.clip(1 - d, 0, 1)
    if fit:
        # d = how far the pixel is toward the sRGB edge along its own hue: 1 at the edge
        d = -chroma.min(axis=2, keepdims=True) / np.maximum(y, 1e-6)
        over = np.maximum(d - GAMUT_KNEE, 0) / (1 - GAMUT_KNEE)
        chroma *= np.where(d > GAMUT_KNEE, (GAMUT_KNEE + (1 - GAMUT_KNEE) * np.tanh(over)) / np.maximum(d, 1e-6), 1.0)
    rgb = np.maximum((y + chroma) @ _M_2020.T, 0)
    low = rgb <= 1 / 12
    out = np.empty_like(rgb)
    out[low] = np.sqrt(3 * rgb[low])
    out[~low] = _A * np.log(12 * rgb[~low] - _B) + _C
    return out


# ------------------------------------------------------------------ helpers
def source(clips_dir, clip):
    hits = sorted(glob.glob(os.path.join(clips_dir, f"*{clip}*.mp4")))
    if not hits:
        sys.exit(f"no source clip matching {clip} in {clips_dir}")
    return hits[0]


def read_frames(path, start, count):
    """Return `count` uint16 RGB frames, still HLG-encoded BT.2020."""
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", path, "-frames:v", str(count),
           "-fps_mode", "passthrough", "-vf", DECODE, "-f", "rawvideo", "-pix_fmt", "gbrp16le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = W * H * 6
    frames = []
    for _ in range(count):
        buf = proc.stdout.read(size)
        if len(buf) < size:
            raise RuntimeError(f"{path}: only {len(frames)} of {count} frames from {start}s")
        g, b, r = np.frombuffer(buf, np.uint16).reshape(3, H, W)
        frames.append(np.dstack((r, g, b)))
    proc.stdout.close()
    proc.wait()
    return frames


def phase_shift(a, b, win):
    """Content displacement (dx, dy) from frame a to frame b, sub-pixel."""
    fa = np.fft.rfft2((a - a.mean()) * win)
    fb = np.fft.rfft2((b - b.mean()) * win)
    r = fb * np.conj(fa)
    r /= np.abs(r) + 1e-6
    c = np.fft.irfft2(r, s=a.shape)
    y, x = np.unravel_index(np.argmax(c), c.shape)

    def sub(v, i):
        n = len(v)
        left, mid, right = v[(i - 1) % n], v[i], v[(i + 1) % n]
        d = left - 2 * mid + right
        o = 0.0 if d == 0 else 0.5 * (left - right) / d
        p = i + o
        return p - n if p > n / 2 else p

    return sub(c[y, :], x), sub(c[:, x], y)


def smooth_path(cam, sigma):
    """Gaussian-smoothed camera path that keeps a pan's speed at both ends.

    The path is extended by point reflection before filtering, so a camera
    that is still moving when the shot begins or ends is not dragged back.
    """
    pad = min(int(3 * sigma), len(cam) - 2)
    head = 2 * cam[0] - cam[pad:0:-1]
    tail = 2 * cam[-1] - cam[-2:-pad - 2:-1]
    ext = np.concatenate([head, cam, tail])
    return gaussian_filter1d(ext, sigma, axis=0, mode="nearest")[pad:pad + len(cam)]


def small_gray(frame):
    return frame[::4, ::4].astype(np.float32).mean(axis=2)


def affine(frame, zoom, focus, shift=(0.0, 0.0)):
    if abs(zoom - 1.0) < 1e-6 and abs(shift[0]) < 1e-3 and abs(shift[1]) < 1e-3:
        return frame
    fx, fy = focus[0] * W, focus[1] * H
    m = np.array([[zoom, 0, fx - zoom * fx + shift[0]], [0, zoom, fy - zoom * fy + shift[1]]], np.float32)
    return cv2.warpAffine(frame, m, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


_GX, _GY = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))


def slow_motion(a, b, steps):
    """`steps - 1` in-between frames from a to b, following the optical flow.

    Only used on a near-still shot (leaves stirring, clouds), where the motion
    is a pixel or two and flow interpolation is clean.
    """
    ga = cv2.resize((a.mean(axis=2) / 257).astype(np.uint8), (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    gb = cv2.resize((b.mean(axis=2) / 257).astype(np.uint8), (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    flow = cv2.calcOpticalFlowFarneback(ga, gb, None, 0.5, 4, 31, 3, 7, 1.5, 0)
    flow = cv2.resize(flow, (W, H), interpolation=cv2.INTER_LINEAR) * 2.0
    out = []
    for k in range(1, steps):
        u = k / steps
        # warp whichever real frame is nearer in time; blending the two would
        # soften every in-between frame and make the sharpness pulse
        if u <= 0.5:
            mid = cv2.remap(a, _GX - u * flow[..., 0], _GY - u * flow[..., 1], cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REFLECT)
        else:
            mid = cv2.remap(b, _GX + (1 - u) * flow[..., 0], _GY + (1 - u) * flow[..., 1], cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REFLECT)
        out.append(mid)
    return out


def box_kernel(length):
    """Centred box filter of any length in pixels; the two end taps carry the fraction."""
    length = max(1.0, float(length))
    n = int(np.ceil((length - 1) / 2 - 1e-9))
    k = np.ones(2 * n + 1, np.float32)
    if n:
        k[0] = k[-1] = (length - (2 * n - 1)) / 2
    return k / k.sum()


def unsharp(frame, amount, sigma=1.6, limit=0.06):
    """Sharpen an enlarged shot: an unsharp mask on the luminance only, so colours do not fringe,
    with the correction limited, so strong edges (a dark railing against bright leaves) get no halo."""
    y = frame @ _LUMA
    detail = y - cv2.GaussianBlur(y, (0, 0), sigma)
    return frame + (amount * np.clip(detail, -limit, limit))[..., None]


def bloom(frame):
    """Let the highlights breathe into their surroundings; nothing gets darker."""
    if not GLOW:
        return frame
    small = cv2.resize(frame, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    soft = cv2.resize(cv2.GaussianBlur(small, (0, 0), GLOW_SIGMA / 4), (W, H), interpolation=cv2.INTER_LINEAR)
    np.maximum(soft, frame, out=soft)
    return frame + GLOW * (soft - frame)


def add_grain(frame, rng):
    """Fine luminance grain, about 1.5 px across, strongest in the mid-tones."""
    g = rng.standard_normal((H * 2 // 3, W * 2 // 3)).astype(np.float32)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC)
    level = frame.mean(axis=2)
    np.clip(level, 0, 1, out=level)
    g *= GRAIN * (0.3 + 2.8 * level * (1 - level))
    frame += g[..., None]
    return frame


def render_shot(shot, clips_dir):
    """Yield float frames (H, W, 3), HLG signal 0..1, for one shot."""
    n = shot["frames"]
    path = source(clips_dir, shot["clip"])
    if shot.get("slow"):
        # real time up to a point, then every source frame is stretched to `factor`
        head, factor = shot["slow"]
        tail = -(-(n - head) // factor) + 1
        src = read_frames(path, shot["start"], head + tail)
        frames = src[:head]
        for a, b in zip(src[head:], src[head + 1:]):
            frames.append(a)
            frames.extend(slow_motion(a, b, factor))
        frames = frames[:n]
    else:
        frames = read_frames(path, shot["start"], n)

    # stabilisation: follow a smoothed version of the measured camera path
    shifts = np.zeros((n, 2))
    blur = np.ones((n, 2))
    z_stab = 1.0
    if shot.get("stab"):
        g = [small_gray(f) for f in frames]
        win = np.outer(np.hanning(g[0].shape[0]), np.hanning(g[0].shape[1])).astype(np.float32)
        step = np.array([(0.0, 0.0)] + [phase_shift(g[i], g[i + 1], win) for i in range(n - 1)]) * 4
        cam = np.cumsum(step, axis=0)
        steady = smooth_path(cam, shot["stab"])
        shifts = steady - cam
        shutter = shot.get("shutter", SHUTTER)
        if shutter:
            # blur along the camera move, as long as the shutter would have been open (odd kernels)
            blur = 1 + np.abs(np.gradient(steady, axis=0)) * shutter  # box length in pixels
        margin = np.abs(shifts).max(axis=0)
        z_stab = max(1.0, W / (W - 2 * margin[0] - 2), H / (H - 2 * margin[1] - 2))

    # exposure hold: ease the mean level toward where the camera's auto-exposure settled
    gains = np.full(n, float(shot.get("exposure", 1.0)))  # a fixed trim, in linear light
    if shot.get("hold_exposure"):
        samples = [f[::8, ::8] for f in frames]
        level = np.array([s.mean() / 65535.0 for s in samples])
        target = np.median(level[-n // 4:]) * shot["hold_exposure"]
        k = shot.get("hold_strength", 1.0)  # below 1, some of the original change is kept
        goals = level + k * (target - level)
        gains = gains * gaussian_filter1d(np.array([solve_gain(s, g) for s, g in zip(samples, goals)]), 2.0,
                                          mode="nearest")

    z0, z1 = shot.get("zoom", (1.0, 1.0))
    focus = shot.get("focus", (0.5, 0.5))
    grade = shot.get("sat", 1.0) * LOOK_SAT
    lift = shot.get("lift", 1.0)
    vibrance = shot.get("vibrance", 0.0)
    sharpen = shot.get("sharpen", 0.0)
    depink = shot.get("depink", 1.0)
    red_sat = shot.get("red_sat", 1.0)
    red_hue = shot.get("red_hue", 0.0) if GAMUT_FIT else 0.0
    for i in range(n):
        f, frames[i] = frames[i], None  # release as we go
        z = (z0 + (z1 - z0) * i / max(1, n - 1)) * z_stab
        if abs(gains[i] - 1.0) > 0.004:
            f = gain_lut(gains[i])[f]
        if blur[i].max() > 1.25:
            f = cv2.sepFilter2D(f, -1, box_kernel(blur[i, 0]), box_kernel(blur[i, 1]), borderType=cv2.BORDER_REPLICATE)
        f = affine(f, z, focus, tuple(shifts[i]))
        if grade != 1.0 or lift != 1.0 or vibrance or depink != 1.0 or red_sat != 1.0 or GAMUT_FIT:
            f = colour(f, grade, GAMUT_FIT, red_hue, lift, vibrance, depink, red_sat)
        else:
            f = f.astype(np.float32) / 65535.0
        if sharpen:
            f = unsharp(f, sharpen)
        yield bloom(f * VIG)


def shot_frames(shot, clips_dir, cache):
    """Frames of one timeline entry.  A shot split across the loop point is rendered once."""
    if "part" not in shot:
        yield from render_shot(shot, clips_dir)
        return
    whole = shot["render"]
    if whole["name"] not in cache:
        cache[whole["name"]] = [(np.clip(f, 0, 1) * 65535 + 0.5).astype(np.uint16)
                                for f in render_shot(whole, clips_dir)]
    first, last = shot["part"]
    for f in cache[whole["name"]][first:last]:
        yield f.astype(np.float32) / 65535.0


def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


class TextLayers:
    def __init__(self, text, band_gap=0.6, title_cy=None, loop=None, plain=False):
        """`loop`: length of a looping reel; the dark bands then cross-fade across the loop point.
        `plain`: the type in plain sans, as set in the Instagram editor, in place of the serif cards."""
        self.loop = loop
        self.promise_top = next((p.get("top", 1272) for k, p, *_ in text if k == "promise" and p), 1272)
        self.items = []   # (rgba, box, t0, t1, fade_in, fade_out)
        centres = {}      # kind -> middle row of its type
        runs = {}         # kind -> [[t0, t1, fade_in, fade_out]]: one band per run of consecutive labels
        for kind, payload, t0, t1, fi, fo in text:
            if kind == "title":
                layer = titles.title_card() if title_cy is None else titles.title_card(cy=title_cy)
            elif kind == "promise":  # payload: wording and placement, if not the card's own
                layer = (titles.plain_title if plain else titles.promise_card)(**(payload or {}))
            else:
                layer = (titles.plain_label if plain else titles.place_label)(*payload, total=PLACES)
            arr = np.asarray(layer, np.float32) / 255.0
            ys, xs = np.nonzero(arr[..., 3] > 0)
            centres.setdefault(kind, (ys.min() + ys.max()) / 2)
            self.items.append((arr, (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1), t0, t1, fi, fo))
            spans = runs.setdefault(kind, [])
            if spans and t0 - spans[-1][1] <= band_gap:  # the band holds steady while one name replaces another
                spans[-1][1], spans[-1][3] = t1, fo
            else:
                spans.append([t0, t1, fi, fo])
        self.bands = []
        y = np.arange(H, dtype=np.float32)[:, None]
        x = np.arange(W, dtype=np.float32)[None, :]
        across = 0.55 + 0.45 * np.exp(-((x - W / 2) ** 2) / (2 * SCRIM_WIDTH ** 2))
        for kind, spans in runs.items():
            cy, sigma, strength = SCRIM[kind]
            if kind == "title" and title_cy is not None:
                cy += title_cy - TITLE_CY
            if kind == "promise":
                cy += self.promise_top - 1272
            if plain:  # the band sits behind the type itself
                cy = centres[kind]
            band = (strength * np.exp(-((y - cy) ** 2) / (2 * sigma ** 2)) * across)[..., None]
            for t0, t1, fi, fo in spans:
                self.bands.append((band, t0 - SCRIM_LEAD, t1 + SCRIM_LEAD, fi + SCRIM_LEAD, fo + SCRIM_LEAD))

    def apply(self, frame, t, white):
        for band, t0, t1, fi, fo in self.bands:
            for at in ((t, t - self.loop, t + self.loop) if self.loop else (t,)):
                if t0 <= at < t1:
                    frame *= 1.0 - band * smooth(min((at - t0) / fi, (t1 - at) / fo))
        for arr, (y0, y1, x0, x1), t0, t1, fi, fo in self.items:
            if not (t0 <= t < t1):
                continue
            la = arr[y0:y1, x0:x1, 3:4] * smooth(min((t - t0) / fi, (t1 - t) / fo))
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - la) + arr[y0:y1, x0:x1, :3] * (white * la)
        return frame


def encoder(out_path, music, mode):
    """mode: 'hdr' (HEVC Main 10, HLG), 'sdr' (tone-mapped H.264) or 'preview' (half-size sdr)."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if music:
        cmd += ["-i", music]
    if mode == "hdr":
        cmd += ["-vf", ENCODE, "-c:v", "libx265", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p10le",
                "-tag:v", "hvc1", "-x265-params",
                "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:"
                "repeat-headers=1:keyint=60:vbv-maxrate=14000:vbv-bufsize=28000:log-level=error",
                "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
                "-color_range", "tv"]
    else:
        vf = ENCODE + ",setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc," + SDR_CHAIN
        quality = ["-preset", "veryfast", "-crf", "20"]
        if mode == "preview":
            vf += ",scale=540:960:flags=lanczos"
        else:
            master = LOOK == "cinematic"
            quality = ["-profile:v", "high", "-preset", "slow", "-crf", "17" if master else "18",
                       "-maxrate", "14M" if master else "12M", "-bufsize", "28M" if master else "24M"]
        cmd += ["-vf", vf, "-c:v", "libx264", *quality, "-g", str(2 * FPS), "-pix_fmt", "yuv420p",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    if music:
        cmd += ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest"]
    cmd += ["-movflags", "+faststart", out_path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut", default="serene30", choices=sorted(CUTS))
    ap.add_argument("--look", default="clean", choices=sorted(LOOKS),
                    help="clean: HDR at 30 fps.  cinematic: standard range at 24 fps with a film grade")
    ap.add_argument("--clips", required=True, help="directory with the original HDR phone clips")
    ap.add_argument("--music", help="soundtrack wav (omit for a silent master)")
    ap.add_argument("--out", required=True,
                    help="the master: HDR for the clean look, standard range for the cinematic one")
    ap.add_argument("--sdr-out", help="also write a full-size standard-range copy in the same pass")
    ap.add_argument("--preview", action="store_true", help="fast half-size SDR proxy")
    ap.add_argument("--only", help="render a single shot by name (no dissolves)")
    ap.add_argument("--no-text", action="store_true")
    ap.add_argument("--untitled-out", help="also write a copy without the title (place names kept) in the same pass, "
                                           "for a title added in the Instagram editor")
    args = ap.parse_args()

    set_look(args.look)
    cut = CUTS[args.cut]
    shots, total, timing = timeline(cut)

    def layers(text):
        return TextLayers(text, cut.get("band_gap", 0.6), cut.get("title_cy"), cut["end"] if cut.get("loop") else None,
                          cut.get("plain_type", False))

    text = None if args.no_text else layers(cut["text"])
    if args.only:
        shots = [s for s in shots if s["name"] == args.only]
        if not shots:
            sys.exit(f"no shot named {args.only} in {args.cut}")
    first, last = (shots[0]["t0"], shots[-1]["t1"]) if args.only else (0, total)
    music = None if args.only else args.music
    # (encoder, level of white type, type): the standard-range copy gets brighter type than the HDR master
    mode = "preview" if args.preview else "sdr" if args.look == "cinematic" else "hdr"  # no HDR cinematic look
    outputs = [(encoder(args.out, music, mode), TEXT_WHITE if mode == "hdr" else SDR_TEXT_WHITE, text)]
    if mode == "hdr" and args.sdr_out:
        outputs.append((encoder(args.sdr_out, music, "sdr"), SDR_TEXT_WHITE, text))
    if args.untitled_out:
        outputs.append((encoder(args.untitled_out, music, mode), outputs[0][1],
                        layers([t for t in cut["text"] if t[0] == "place"])))
    rng = np.random.default_rng(1)

    live = []  # (shot, generator) currently on screen, oldest first
    shared = {}  # renders shared by the two halves of a looped shot
    pending = list(shots)
    for k in range(first, last):
        while pending and pending[0]["t0"] <= k:
            shot = pending.pop(0)
            live.append((shot, shot_frames(shot, args.clips, shared)))
            print(f"  {k / FPS:5.2f}s  {shot['name']}", flush=True)
        frame = None
        for shot, gen in live:
            f = next(gen)
            if frame is None:
                frame = f
            else:  # the newer shot dissolves in over the older one
                w = smooth((k - shot["t0"] + 1) / (shot["mix"] + 1))
                frame = frame + (f - frame) * w
        live = [(s, g) for s, g in live if k + 1 < s["t1"]]
        if GRAIN:
            frame = add_grain(frame, rng)
        fade = 1.0 if args.only else smooth((k + 1) / timing["fade_in"]) * smooth((total - k) / timing["fade_out"])
        for i, (enc, white, type_) in enumerate(outputs):
            out = frame if i == len(outputs) - 1 else frame.copy()
            if type_ is not None:
                out = type_.apply(out, k / FPS, white)
            if fade < 1.0:
                out = out * fade
            enc.stdin.write((np.clip(out, 0, 1) * 65535 + 0.5).astype(np.uint16).tobytes())
    for enc, *_ in outputs:
        enc.stdin.close()
        if enc.wait() != 0:
            sys.exit("encoder failed")
    print(f"wrote {args.out}  ({args.cut}, {args.look}, {(last - first) / FPS:.1f}s at {FPS} fps)")


set_look("clean")

if __name__ == "__main__":
    main()
