#!/usr/bin/env python3
"""Original score for the Kyoto reel: "Momiji" (紅葉).

Writes a General-MIDI file that is rendered with FluidSynth + FluidR3_GM.
100 BPM, 3/4, F major / D minor, 21 bars = 37.8 s.  One beat = 0.6 s = 18
video frames at 30 fps, one bar = 1.8 s = 54 frames.  The picture is nine slow
shots joined by 0.6 s cross-dissolves centred on bar lines, so every change of
picture falls on a change of harmony.

There is no percussion and the melody has nothing faster than an eighth note:
the piece moves by harmony, register and one swell of the sustained instruments.

  bars   section   harmony         picture                  who plays
  1-2    question  Dm | Csus       title                    koto almost alone over a soft pad
  3-10   A         Bb C Am Dm7     Daigo-ji, Eikan-do       + harp, strings, piano, bass; the
                   (2 bars each)   (pond, roof), Ruriko-in  shakuhachi answers in bars 9-10
  11-12  still     Bb              the koi pond             koto, harp and pad only
  13-14  open      C               Tofuku-ji                strings return, the tune reaches higher
  15-16  climb     Csus | C        the gate                 swell: strings, pad, shakuhachi
  17-18  arrival   F               Kinkaku-ji               the fullest bars, strings sing the tune
  19-21  answer    Csus | F  F     the pavilion alone, then the opening figure again, now resolved;
                                   the thank-you card, fade the last chord rings into the fade
"""
import random
import sys

import mido

BPM = 100
TPB = 480
BEATS = 3  # per bar
BAR = BEATS * TPB
BARS = 21
random.seed(7)

NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def n(name):
    """'Bb3' -> midi number (C4 = 60)."""
    pc = NOTE[name[0]]
    rest = name[1:]
    if rest[0] == "b":
        pc -= 1
        rest = rest[1:]
    elif rest[0] == "#":
        pc += 1
        rest = rest[1:]
    return 12 * (int(rest) + 1) + pc


events = []  # (abs_tick, order, message)


def add(tick, msg, order=1):
    events.append((max(0, int(round(tick))), order, msg))


notes = []  # [channel, pitch, start_tick, end_tick, velocity]


def note(ch, pitch, bar, beat, dur, vel, human=3):
    """bar/beat are 1-based; dur in beats.  human=0 puts the note exactly on the grid."""
    if isinstance(pitch, str):
        pitch = n(pitch)
    start = (bar - 1) * BAR + (beat - 1) * TPB + random.randint(-human, human)
    vel = max(1, min(127, int(vel + random.randint(-2, 2))))
    notes.append([ch, pitch, max(0, int(round(start))), int(round(start + dur * TPB)), vel])


def cc(ch, control, value, bar=1, beat=1.0):
    tick = (bar - 1) * BAR + (beat - 1) * TPB
    add(tick, mido.Message("control_change", channel=ch, control=control, value=int(value)), 1)


def swell(ch, points):
    """Expression (CC11) drawn through (bar, beat, value) corner points, eight steps a beat."""
    for (bar0, beat0, v0), (bar1, beat1, v1) in zip(points, points[1:]):
        t0 = (bar0 - 1) * BEATS + (beat0 - 1)
        t1 = (bar1 - 1) * BEATS + (beat1 - 1)
        steps = max(1, int(round((t1 - t0) * 8)))
        for i in range(steps + 1):
            t = t0 + (t1 - t0) * i / steps
            v = v0 + (v1 - v0) * i / steps
            add(t * TPB, mido.Message("control_change", channel=ch, control=11, value=int(round(v))), 1)


# ---------------------------------------------------------------- instruments
# No channel 10 (index 9): the drum kit is not used at all.
KOTO, HARP, STR, SHAKU, BASS, PIANO, CEL, PAD, SING = 0, 1, 2, 3, 4, 5, 6, 7, 8
SETUP = {
    #        program vol pan reverb
    KOTO:  (107, 118, 56, 70),
    HARP:  (46, 84, 82, 75),
    STR:   (48, 97, 64, 85),
    SHAKU: (77, 100, 72, 95),
    BASS:  (32, 100, 64, 20),
    PIANO: (0, 110, 46, 70),
    CEL:   (8, 88, 88, 95),
    PAD:   (89, 84, 64, 90),
    SING:  (48, 97, 60, 85),   # a second string section, only for the tune in the arrival
}
for ch, (prog, vol, pan, rev) in SETUP.items():
    add(0, mido.Message("program_change", channel=ch, program=prog), 0)
    cc(ch, 7, vol)
    cc(ch, 10, pan)
    cc(ch, 91, rev)
    cc(ch, 11, 127)

# ------------------------------------------------------------------- harmony
# chord: (bass, pad voicing, harp tones from low to high)
CH = {
    "Dm":   ("D3", ["D3", "A3", "D4", "A4"], []),  # open fifths; the koto alone supplies the third and the ninth
    "Dm7":  ("D3", ["D3", "A3", "C4", "F4"], ["D3", "A3", "C4", "D4", "F4", "A4"]),
    "Csus": ("C3", ["C3", "G3", "D4", "F4"], ["C3", "G3", "C4", "D4", "F4", "G4"]),
    "Bb":   ("Bb2", ["Bb2", "F3", "A3", "D4"], ["Bb2", "F3", "A3", "D4", "F4", "A4"]),
    "C":    ("C3", ["C3", "G3", "D4", "E4"], ["C3", "G3", "C4", "D4", "E4", "G4"]),
    "Am":   ("A2", ["A2", "G3", "C4", "E4"], ["A2", "E3", "A3", "C4", "E4", "G4"]),
    "F":    ("F2", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "A3", "C4", "F4", "A4", "C5", "F5"]),
    "Fend": ("F2", ["F3", "A3", "C4", "F4"], ["F3", "C4", "F4", "A4"]),  # the last chord, a plain triad
}
# (first bar, bars, chord, section): one row per harmony.  Every picture
# dissolve is centred on the first bar line of one of these rows.
FORM = [
    (1, 1, "Dm", "question"), (2, 1, "Csus", "question"),
    (3, 2, "Bb", "A"), (5, 2, "C", "A"), (7, 2, "Am", "A"), (9, 2, "Dm7", "A"),
    (11, 2, "Bb", "still"),
    (13, 2, "C", "open"),
    (15, 1, "Csus", "climb"), (16, 1, "C", "climb"),
    (17, 2, "F", "arrival"),
    (19, 1, "Csus", "answer"), (20, 2, "Fend", "answer"),
]
# who plays in which section, and how loud (note velocity, 0 = silent); the
# strings, shakuhachi and celesta have their own tables below.  In the question
# the pad is the only thing sounding between the koto's notes, so it is a little
# stronger there than where the strings share the sustained part with it.
#              pad harp piano bass
LEVEL = {
    "question": (76,  0,  0,  0),
    "A":        (60, 52, 42, 60),
    "still":    (58, 46,  0,  0),
    "open":     (62, 54, 44, 62),
    "climb":    (64, 56, 44, 64),
    "arrival":  (66, 60, 48, 68),
    "answer":   (62, 48,  0, 60),
}
PROG = {bar + i: name for bar, bars, name, _ in FORM for i in range(bars)}
TONES = {name: {n(p) % 12 for p in [bass] + pad + harp} for name, (bass, pad, harp) in CH.items()}


def let_ring(pitch, bar, beat, length):
    """Plucked strings ring on past their written value, but not into a change
    of harmony that brings a note a semitone away from them."""
    if isinstance(pitch, str):
        pitch = n(pitch)
    start = (bar - 1) * BEATS + beat - 1
    for b in range(bar + 1, BARS + 1):
        line = (b - 1) * BEATS
        if line >= start + length:
            break
        if PROG[b] != PROG[bar] and any((pitch - q) % 12 in (1, 11) for q in TONES[PROG[b]]):
            return line - start - 0.03
    return length


# ------------------------------------------------------- pad, piano and bass
for bar, bars, name, sec in FORM:
    bass, voicing, _ = CH[name]
    padv, _, pianov, bassv = LEVEL[sec]
    beats = bars * BEATS + (1 if bar + bars - 1 == BARS else 0)  # the last chord is held into the fade
    for p in voicing:
        note(PAD, p, bar, 1, beats - 0.05, padv, human=0)
    if pianov:
        for j, p in enumerate(voicing):  # gently rolled upwards from the bar line
            note(PIANO, p, bar, 1 + j * 0.03, min(beats - 0.2, 4), pianov, human=0)
    if bassv:
        note(BASS, bass, bar, 1, min(beats - 0.2, 5), bassv, human=0)

# -------------------------------------------------------------------- strings
# (bar, beat, beats, pitches, velocity)
STRINGS = [
    # theme A: two slow voices that climb one step per picture
    (3, 1, 6, ["D4", "F4"], 62), (5, 1, 6, ["E4", "G4"], 58),
    (7, 1, 6, ["E4", "A4"], 58), (9, 1, 6, ["F4", "A4"], 56),
    # silent under the stillest picture; they return with Tofuku-ji.  G and C
    # are held unbroken through the climb into the arrival, so the swell has no
    # seam; only the lowest voice moves, E-F-E, the suspension and its resolution
    (13, 1, 6, ["E4"], 58), (15, 1, 3, ["F4"], 54), (16, 1, 3, ["E4"], 54),
    (13, 1, 12, ["G4"], 56), (13, 1, 12, ["C5"], 52),
    (17, 1, 6, ["F4", "A4", "C5"], 54),
    (19, 1, 3, ["F4", "G4", "C5"], 50), (20, 1, 7, ["F4", "A4", "C5"], 50),
]
for bar, beat, beats, pitches, vel in STRINGS:
    for p in pitches:
        note(STR, p, bar, beat, beats - 0.05, vel, human=0)
# arrival: the tune itself, sustained over the koto's plucks (bar, beat, beats, pitch, velocity)
for bar, beat, beats, p, vel in [(17, 1, 2, "A5", 60), (17, 3, 1, "C6", 58), (18, 1, 3, "A5", 58)]:
    note(SING, p, bar, beat, beats - 0.05, vel, human=0)

# one long arc for the sustained instruments: (bar, beat, CC11).  It stays
# level until the gate and then rises without a break through bars 15-16: that
# swell, not an accent, is what carries the piece into the arrival.
ARC = [(1, 1, 100), (11, 1, 104), (13, 1, 100), (15, 1, 100),
       (17, 1, 118), (18, 3, 114), (19, 1, 104), (21, 1, 96), (22, 1, 90)]
for ch in (STR, PAD, SING):
    swell(ch, ARC)

# ---------------------------------------------------------------------- harp
# One gesture per picture: (beats after the first bar line, index into the
# chord's harp tones).  Eighth notes are the pulse; nothing is faster.
UP = [(i * 0.5, i) for i in range(6)]  # six rising eighths fill one bar
FIGURE = {
    "A":       UP + [(3, 4), (4, 3), (5, 2)],                      # up through bar one, down in quarters
    "still":   [(0, 0), (1, 2), (2, 3), (3, 4), (4, 3), (5, 2)],   # quarters only
    "open":    UP + [(3, 4), (4, 3), (5, 2)],
    "climb":   UP,
    "arrival": UP + [(3, 6), (4, 7), (5, 8)],                      # the one wave that keeps rising
    "answer":  [(0, 0), (1, 1), (2, 3)],                           # three quarters, coming to rest
}
for bar, bars, name, sec in FORM:
    base = LEVEL[sec][1]
    if not base:
        continue
    tones = CH[name][2]
    for off, i in FIGURE[sec]:
        b, beat = bar + int(off // BEATS), 1 + off % BEATS
        vel = base + 2 * min(i, 5)  # the low strings softer, so a wave swells as it rises
        note(HARP, tones[i], b, beat, let_ring(tones[i], b, beat, 3.0), vel, human=0 if off == 0 else 3)

# ------------------------------------------------------------- koto (melody)
# (bar, beat, pitch, duration, velocity).  Mostly a long-short lilt, one or two
# notes a bar; nothing shorter than an eighth, never more than two eighths in a row.
# The melody is placed exactly on the grid, so an eighth is never under 0.3 s.
# The koto patch only gets louder with velocity, not brighter, and the limiter
# catches every pluck: the high points are made by register, not by force.
MEL = [
    # the question: up through D minor, left hanging on the fifth of Csus
    (1, 1.0, "A4", 0.5, 80), (1, 1.5, "D5", 0.5, 82), (1, 2.0, "F5", 2.0, 88),
    (2, 1.0, "C5", 1.5, 82), (2, 2.5, "D5", 0.5, 74), (2, 3.0, "G4", 1.0, 78),
    # theme A
    (3, 1.0, "F5", 2.0, 88), (3, 3.0, "D5", 1.0, 76),
    (4, 1.0, "C5", 2.0, 82), (4, 3.0, "D5", 1.0, 78),
    (5, 1.0, "G5", 2.0, 90), (5, 3.0, "E5", 1.0, 78),
    (6, 1.0, "C5", 3.0, 80),
    (7, 1.0, "E5", 2.0, 84), (7, 3.0, "C5", 1.0, 76),
    (8, 1.0, "A4", 2.0, 80), (8, 3.0, "C5", 1.0, 78),
    (9, 1.0, "D5", 3.0, 86),   # bar 10 is left to the shakuhachi
    # still: theme A again, quieter, and this time it walks on upwards
    (11, 1.0, "F5", 2.0, 78), (11, 3.0, "D5", 1.0, 70),
    (12, 1.0, "C5", 1.0, 72), (12, 2.0, "D5", 1.0, 74), (12, 3.0, "F5", 1.0, 78),
    # open, then the climb: a step higher each bar, F5 -> E5 is the suspension resolving
    (13, 1.0, "G5", 2.0, 86), (13, 3.0, "A5", 1.0, 84),
    (14, 1.0, "G5", 2.0, 88), (14, 3.0, "E5", 1.0, 80),
    (15, 1.0, "D5", 2.0, 86), (15, 3.0, "F5", 1.0, 84),
    (16, 1.0, "E5", 2.0, 90), (16, 3.0, "G5", 1.0, 90),
    # arrival: the highest and warmest bar
    (17, 1.0, "A5", 2.0, 88), (17, 3.0, "C6", 1.0, 84),
    (18, 1.0, "A5", 3.0, 86),
    # the answer: the opening figure again; this time the harmony lets its F rest
    (19, 1.0, "A4", 0.5, 72), (19, 1.5, "D5", 0.5, 74), (19, 2.0, "F5", 2.0, 80),
    (20, 1.0, "F5", 3.0, 76),
    # bar 21: the tonic once more, low and soft, under the thank-you card
    (21, 1.0, "F4", 3.0, 64),
]
RING = 0.6  # beats a plucked string is left to ring over the next note
for (bar, beat, p, dur, vel), nxt in zip(MEL, MEL[1:] + [None]):
    ring = RING
    if nxt and abs(n(nxt[2]) - n(p)) == 1:  # a semitone step would smear
        ring = -0.03
    note(KOTO, p, bar, beat, let_ring(p, bar, beat, dur + ring), vel, human=0)
# an octave below for warmth in the arrival and under the resolving F5 of bar 20
for bar, beat, p, dur, vel in MEL:
    if bar in (17, 18, 20):
        note(KOTO, n(p) - 12, bar, beat, dur + 0.4, vel - 28, human=0)

# ---------------------------------------------------------------- shakuhachi
# A sparse second voice in long tones, always under the melody and never on the
# note the melody is sounding.
SH = [
    # the first breath, in the pause the koto leaves
    (9, 2.0, "A4", 2.0, 72), (10, 1.0, "C5", 2.0, 74), (10, 3.0, "A4", 0.9, 68),
    # the climb, in thirds under the koto from bar 16, and the arrival
    (15, 2.0, "G4", 2.0, 64), (16, 1.0, "C5", 2.0, 66), (16, 3.0, "E5", 1.0, 66),
    (17, 1.0, "F5", 3.0, 66), (18, 1.0, "C5", 2.5, 64),
    # the last breath, under the final chord
    (20, 1.0, "A4", 4.0, 58),
]
for bar, beat, p, dur, vel in SH:
    note(SHAKU, p, bar, beat, dur - 0.03, vel, human=0)
# The patch starts every note with a puff of breath well above its own sustain,
# so the top of each swell is placed inside the long tone, not on its attack.
swell(SHAKU, [(9, 2, 84), (10, 1, 94), (10, 2, 106), (10, 3.9, 80)])
swell(SHAKU, [(15, 2, 84), (17, 1, 96), (17, 2.5, 112), (18, 3.5, 80)])
swell(SHAKU, [(20, 1, 96), (21, 2, 64)])

# -------------------------------------------- celesta: two soft touches only
note(CEL, "A6", 17, 1.0, 3.0, 56, human=0)   # a glint on the Golden Pavilion
note(CEL, "F6", 20, 1.0, 3.0, 52, human=0)   # and on the last chord

# ------------------------------------------------------------------- write
# A note-off releases every voice on that key, so a string that is plucked
# again while still ringing must have its first note ended just before.
notes.sort(key=lambda x: (x[0], x[1], x[2]))
for a, b in zip(notes, notes[1:]):
    if a[0] == b[0] and a[1] == b[1] and a[3] > b[2] - 6:
        a[3] = max(a[2] + 10, b[2] - 6)
for ch, pitch, start, end, vel in notes:
    add(start, mido.Message("note_on", channel=ch, note=pitch, velocity=vel), 2)
    add(end, mido.Message("note_off", channel=ch, note=pitch, velocity=0), 0)

mid = mido.MidiFile(ticks_per_beat=TPB)
track = mido.MidiTrack()
mid.tracks.append(track)
track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
track.append(mido.MetaMessage("time_signature", numerator=BEATS, denominator=4, time=0))
events.sort(key=lambda e: (e[0], e[1]))
last = 0
for tick, _, msg in events:
    track.append(msg.copy(time=tick - last))
    last = tick
end = BARS * BAR + TPB  # a beat of tail for the reverb
track.append(mido.MetaMessage("end_of_track", time=max(0, end - last)))
out = sys.argv[1] if len(sys.argv) > 1 else "momiji.mid"
mid.save(out)
print(f"wrote {out}: {len(notes)} notes, {mid.length:.2f}s")
