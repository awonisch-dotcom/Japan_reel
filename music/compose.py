#!/usr/bin/env python3
"""Original score for the Kyoto reel: "Momiji" (紅葉).

Writes a General-MIDI file that is rendered with FluidSynth + FluidR3_GM.
100 BPM, 4/4, F major / D minor, 18 bars = 43.2 s.  One bar = 2.4 s = 72
video frames at 30 fps, so every picture cut sits exactly on a bar line.

  bars  1-2   intro      Dm7 | Csus          koto alone, pad
  bars  3-6   theme A    Bb  | C | Am | Dm    koto + harp + piano
  bars  7-10  theme B    Bb  | C | Am | Dm    + shakuhachi, taiko, shaker
  bar   11    lift       Csus4 -> C           rising run, taiko roll
  bars 12-15  climax     F   | C | Dm | Bb    full ensemble
  bars 16-18  outro      Gm7 C | F | F        koto resolves, ring out
"""
import random
import sys

import mido

BPM = 100
TPB = 480
BAR = 4 * TPB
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


def note(ch, pitch, bar, beat, dur, vel, human=4):
    """bar/beat are 1-based; dur in beats."""
    if isinstance(pitch, str):
        pitch = n(pitch)
    start = (bar - 1) * BAR + (beat - 1) * TPB + random.randint(-human, human)
    vel = max(1, min(127, int(vel + random.randint(-3, 3))))
    notes.append([ch, pitch, max(0, int(round(start))), int(round(start + dur * TPB)), vel])


def cc(ch, control, value, bar=1, beat=1.0):
    tick = (bar - 1) * BAR + (beat - 1) * TPB
    add(tick, mido.Message("control_change", channel=ch, control=control, value=int(value)), 1)


def swell(ch, bar0, beat0, bar1, beat1, v0, v1, steps=16):
    """Linear CC11 (expression) ramp."""
    t0 = (bar0 - 1) * 4 + (beat0 - 1)
    t1 = (bar1 - 1) * 4 + (beat1 - 1)
    for i in range(steps + 1):
        t = t0 + (t1 - t0) * i / steps
        v = v0 + (v1 - v0) * i / steps
        add(t * TPB, mido.Message("control_change", channel=ch, control=11, value=int(v)), 1)


# ---------------------------------------------------------------- instruments
KOTO, HARP, STR, SHAKU, BASS, TAIKO, PIANO, CEL, PAD, DR = 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
TOM, RISE = 10, 11  # stick/skin layer for the taiko, reverse-cymbal riser
SETUP = {
    #        program vol pan reverb
    KOTO:  (107, 118, 56, 70),
    HARP:  (46, 90, 82, 75),
    STR:   (48, 82, 64, 85),
    SHAKU: (77, 88, 72, 95),
    BASS:  (32, 92, 64, 20),
    TAIKO: (116, 100, 60, 65),
    PIANO: (0, 88, 46, 70),
    CEL:   (8, 88, 88, 95),
    PAD:   (89, 58, 64, 90),
    TOM:   (117, 118, 60, 55),
    RISE:  (119, 74, 64, 60),
}
for ch, (prog, vol, pan, rev) in SETUP.items():
    add(0, mido.Message("program_change", channel=ch, program=prog), 0)
    cc(ch, 7, vol)
    cc(ch, 10, pan)
    cc(ch, 91, rev)
    cc(ch, 11, 127)
cc(DR, 7, 100)
cc(DR, 91, 60)

# ------------------------------------------------------------------- harmony
# bar -> list of (beat, length_in_beats, bass, pad voicing, arpeggio notes)
CH = {
    "Csus": ("C2", ["G3", "C4", "D4", "F4"], ["C3", "G3", "C4", "D4", "G4", "D4", "C4", "G3"]),
    "Bb":   ("Bb1", ["F3", "A3", "C4", "D4"], ["Bb2", "F3", "A3", "D4", "F4", "D4", "A3", "F3"]),
    "C":    ("C2", ["G3", "C4", "D4", "E4"], ["C3", "G3", "C4", "E4", "G4", "E4", "C4", "G3"]),
    "Am":   ("A1", ["G3", "A3", "C4", "E4"], ["A2", "E3", "A3", "C4", "E4", "C4", "A3", "E3"]),
    "Dm":   ("D2", ["F3", "A3", "C4", "D4"], ["D3", "A3", "D4", "F4", "A4", "F4", "D4", "A3"]),
    "F":    ("F1", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "A3", "C4", "A3", "F3", "C3"]),
    "Gm7":  ("G1", ["F3", "Bb3", "D4"], ["G2", "D3", "F3", "Bb3", "D4", "Bb3", "F3", "D3"]),
}
PROG = {
    1: [("Dm", 1, 4)], 2: [("Csus", 1, 4)],
    3: [("Bb", 1, 4)], 4: [("C", 1, 4)], 5: [("Am", 1, 4)], 6: [("Dm", 1, 4)],
    7: [("Bb", 1, 4)], 8: [("C", 1, 4)], 9: [("Am", 1, 4)], 10: [("Dm", 1, 4)],
    11: [("Csus", 1, 2), ("C", 3, 2)],
    12: [("F", 1, 4)], 13: [("C", 1, 4)], 14: [("Dm", 1, 4)], 15: [("Bb", 1, 4)],
    16: [("Gm7", 1, 2), ("C", 3, 2)], 17: [("F", 1, 4)], 18: [("F", 1, 4)],
}


def section(bar):
    if bar <= 2:
        return "intro"
    if bar <= 6:
        return "A"
    if bar <= 10:
        return "B"
    if bar == 11:
        return "lift"
    if bar <= 15:
        return "climax"
    return "outro"


# ----------------------------------------------------------- pad and strings
PADV = {"intro": 52, "A": 64, "B": 70, "lift": 74, "climax": 90, "outro": 58}
for bar, chords in PROG.items():
    sec = section(bar)
    for name, beat, length in chords:
        bass, voicing, _ = CH[name]
        if bar == 18:
            continue  # bar 17 chord is held through 18
        dur = length if bar != 17 else 8
        lift = 12 if bar == 17 else 0  # the final chord has to carry the ring-out
        for p in voicing:
            note(PAD, p, bar, beat, dur - 0.05, PADV[sec] - 6 + lift, human=0)
            if sec != "intro":
                note(STR, p, bar, beat, dur - 0.05, PADV[sec] + lift, human=0)
        if sec == "climax":  # widen the strings an octave up
            for p in voicing[1:3]:
                note(STR, n(p) + 12, bar, beat, dur - 0.05, PADV[sec] - 12, human=0)

# expression shaping for the sustained instruments
for ch in (STR, PAD):
    swell(ch, 1, 1, 2, 4, 50, 92)
    swell(ch, 3, 1, 6, 4, 92, 100)
    swell(ch, 7, 1, 10, 4, 100, 108)
    swell(ch, 11, 1, 11, 4.9, 84, 127, steps=24)
    swell(ch, 12, 1, 15, 4, 127, 118)
    swell(ch, 16, 1, 17, 1, 104, 112)
    swell(ch, 17, 1, 18, 3, 112, 104)            # hold under the end card ...
    swell(ch, 18, 3, 18, 4.9, 104, 72, steps=16)  # ... the master fade does the rest

# ---------------------------------------------------------------------- harp
ARPV = {"A": 58, "B": 64, "climax": 78, "outro": 50}
for bar, chords in PROG.items():
    sec = section(bar)
    if sec in ("intro", "lift") or bar >= 17:
        continue
    for name, beat, length in chords:
        arp = CH[name][2]
        steps = int(length * 2)
        for i in range(steps):
            p = n(arp[i % len(arp)])
            accent = 8 if i % 4 == 0 else 0
            left = length - i * 0.5  # beats until the chord changes
            note(HARP, p, bar, beat + i * 0.5, min(1.4, left + 0.2), ARPV[sec] + accent)
            if sec == "climax" and i % 2 == 1:  # shimmer an octave up
                note(HARP, p + 12, bar, beat + i * 0.5, 1.0, ARPV[sec] - 14)

# --------------------------------------------------------------------- piano
for bar, chords in PROG.items():
    sec = section(bar)
    if sec in ("intro", "lift") or bar >= 18:
        continue
    for name, beat, length in chords:
        bass, voicing, _ = CH[name]
        hits = [beat] if sec in ("A", "outro") else [beat, beat + 2] if length == 4 else [beat]
        if sec == "climax":
            hits = [beat, beat + 2]
        for h in hits:
            vel = {"A": 44, "B": 50, "climax": 62, "outro": 42}[sec] + (6 if h == beat else 0)
            for j, p in enumerate(voicing):  # gently rolled
                note(PIANO, p, bar, h + j * 0.03, 1.8, vel, human=2)

# ---------------------------------------------------------------------- bass
for bar, chords in PROG.items():
    sec = section(bar)
    if sec == "intro" or bar == 18:
        continue
    for name, beat, length in chords:
        root = n(CH[name][0]) + 12
        vel = {"A": 62, "B": 70, "lift": 74, "climax": 86, "outro": 64}[sec]
        if bar == 17:
            note(BASS, root, bar, 1, 6, vel)
            continue
        if length == 4:
            note(BASS, root, bar, beat, 2.4, vel)
            if sec in ("B", "climax"):
                note(BASS, root, bar, beat + 2.5, 0.5, vel - 16)
                note(BASS, root + 7, bar, beat + 3, 0.9, vel - 10)
            else:
                note(BASS, root + 7, bar, beat + 3, 0.9, vel - 14)
        else:
            note(BASS, root, bar, beat, 1.9, vel)

# ------------------------------------------------------------- koto (melody)
# (bar, beat, pitch, duration, velocity)
MEL = [
    # intro: a question, left hanging
    (1, 1.0, "A4", 0.5, 66), (1, 1.5, "D5", 0.5, 70), (1, 2.0, "F5", 1.5, 78),
    (1, 3.5, "E5", 0.5, 66), (1, 4.0, "D5", 1.0, 70),
    (2, 1.0, "C5", 1.5, 74), (2, 2.5, "D5", 0.5, 64), (2, 3.0, "G4", 1.0, 68),
    (2, 4.0, "A4", 0.5, 66), (2, 4.5, "C5", 0.5, 72),
    # theme A
    (3, 1.0, "F5", 1.5, 92), (3, 2.5, "D5", 0.5, 74), (3, 3.0, "C5", 1.0, 80), (3, 4.0, "D5", 1.0, 82),
    (4, 1.0, "G5", 2.0, 94), (4, 3.0, "E5", 1.0, 80), (4, 4.0, "C5", 1.0, 76),
    (5, 1.0, "E5", 1.5, 90), (5, 2.5, "C5", 0.5, 72), (5, 3.0, "A4", 1.0, 78), (5, 4.0, "C5", 1.0, 80),
    (6, 1.0, "D5", 2.5, 90), (6, 4.0, "A4", 0.5, 72), (6, 4.5, "C5", 0.5, 78),
    # theme B: same shape, reaching higher
    (7, 1.0, "F5", 1.5, 96), (7, 2.5, "D5", 0.5, 78), (7, 3.0, "C5", 1.0, 82),
    (7, 4.0, "D5", 0.5, 80), (7, 4.5, "F5", 0.5, 86),
    (8, 1.0, "G5", 1.5, 100), (8, 2.5, "A5", 0.5, 88), (8, 3.0, "G5", 1.0, 90), (8, 4.0, "E5", 1.0, 82),
    (9, 1.0, "E5", 1.5, 96), (9, 2.5, "G5", 0.5, 84), (9, 3.0, "E5", 1.0, 86), (9, 4.0, "C5", 1.0, 82),
    (10, 1.0, "D5", 2.0, 96), (10, 3.0, "F5", 1.0, 86), (10, 4.0, "A5", 1.0, 92),
    # lift: rising run into the climax
    (11, 1.0, "G4", 0.5, 78), (11, 1.5, "A4", 0.5, 82), (11, 2.0, "C5", 0.5, 86), (11, 2.5, "D5", 0.5, 90),
    (11, 3.0, "E5", 0.5, 96), (11, 3.5, "G5", 0.5, 102), (11, 4.0, "E5", 0.5, 106), (11, 4.5, "G5", 0.5, 112),
    # climax
    (12, 1.0, "A5", 2.0, 118), (12, 3.0, "C6", 1.0, 108), (12, 4.0, "A5", 1.0, 104),
    (13, 1.0, "G5", 1.5, 114), (13, 2.5, "A5", 0.5, 100), (13, 3.0, "G5", 1.0, 104), (13, 4.0, "E5", 1.0, 98),
    (14, 1.0, "F5", 2.0, 114), (14, 3.0, "A5", 1.0, 106), (14, 4.0, "F5", 1.0, 100),
    (15, 1.0, "D5", 1.5, 108), (15, 2.5, "F5", 0.5, 96), (15, 3.0, "D5", 1.0, 98), (15, 4.0, "C5", 1.0, 92),
    # outro: the question from the intro, answered
    (16, 1.0, "D5", 1.5, 84), (16, 2.5, "F5", 0.5, 76), (16, 3.0, "E5", 1.0, 78), (16, 4.0, "C5", 1.0, 72),
    (17, 1.0, "F5", 4.0, 86),
]
for bar, beat, p, dur, vel in MEL:
    note(KOTO, p, bar, beat, dur + 0.6, vel)  # let plucked strings ring over
# strings sing the tune in the climax: the koto gives the attack, they give the sustain
for bar, beat, p, dur, vel in MEL:
    if 12 <= bar <= 15 and dur >= 1.0:
        note(STR, p, bar, beat, dur - 0.05, 108, human=0)
# octave doubling in the climax for weight
for bar, beat, p, dur, vel in MEL:
    if 12 <= bar <= 15:
        note(KOTO, n(p) - 12, bar, beat, dur + 0.4, vel - 22)
# grace notes (short lower neighbour, the koto "slide-in" gesture)
for bar, main, grace in [(3, "F5", "D5"), (7, "F5", "D5"), (14, "F5", "D5")]:
    notes.append([KOTO, n(grace), (bar - 1) * BAR - 50, (bar - 1) * BAR + 10, 62])
# final rising flourish over the F chord
for i, p in enumerate(["F3", "C4", "F4", "A4", "C5", "F5", "A5", "C6"]):
    note(KOTO, p, 17, 2.0 + i * 0.25, 3.0, 58 + i * 4, human=2)

# ---------------------------------------------------------------- shakuhachi
SH = [
    (7, 1.0, "A4", 3.8, 70),
    (8, 1.0, "G4", 2.9, 72), (8, 4.0, "C5", 1.0, 74),
    (9, 1.0, "C5", 2.9, 76), (9, 4.0, "A4", 1.0, 72),
    (10, 1.0, "A4", 1.9, 74), (10, 3.0, "D5", 2.0, 80),
    (11, 1.0, "C5", 1.9, 82), (11, 3.0, "E5", 2.0, 92),
    # climax: long tones a third, fifth or sixth under the koto, never on its pitch
    (12, 1.0, "C5", 3.95, 92),
    (13, 1.0, "E5", 2.95, 92), (13, 4.0, "C5", 0.95, 84),
    (14, 1.0, "D5", 3.95, 90),
    (15, 1.0, "A4", 2.95, 88), (15, 4.0, "G4", 0.95, 80),
    (16, 1.0, "Bb4", 1.9, 70), (16, 3.0, "G4", 1.9, 66),
    (17, 1.0, "A4", 5.0, 64),
]
for bar, beat, p, dur, vel in SH:
    note(SHAKU, p, bar, beat, dur, vel, human=6)
swell(SHAKU, 7, 1, 10, 4.9, 84, 112)
swell(SHAKU, 11, 1, 11, 4.9, 96, 127)
swell(SHAKU, 12, 1, 15, 4.9, 118, 108)
swell(SHAKU, 16, 1, 17, 1, 100, 96)
swell(SHAKU, 17, 1, 18, 2, 96, 0, steps=32)

# ------------------------------------------------- celesta sparkle (climax)
for bar, beat, p, dur, vel in MEL:
    if 12 <= bar <= 15 and dur >= 1.0:
        note(CEL, n(p) + 12, bar, beat, dur, vel - 44)
note(CEL, "F6", 18, 1.0, 3.0, 72)
note(CEL, "C7", 18, 2.0, 3.0, 60)
note(KOTO, "C5", 18, 1.0, 3.0, 58, human=2)
note(KOTO, "F5", 18, 1.06, 3.0, 66, human=2)

# --------------------------------------------------------------- percussion
LOW, MID = n("F2"), n("C3")


def taiko(bar, beat, vel, pitch=LOW):
    note(TAIKO, pitch, bar, beat, 1.5, vel, human=3)
    note(TOM, pitch + 7, bar, beat, 1.0, vel - 2, human=3)


def drum(bar, beat, key, vel):
    note(DR, key, bar, beat, 0.25, vel, human=3)


BELLTREE, SHAKER, TRI, RIM = 84, 82, 81, 77  # 77 = low wood block, the taiko rim "ka"
drum(1, 1.0, BELLTREE, 46)
drum(3, 1.0, TRI, 40)
for bar in range(7, 11):
    taiko(bar, 1.0, 78)
    taiko(bar, 3.5, 46, MID)
    for i in range(8):
        drum(bar, 1 + i * 0.5, SHAKER, 44 if i % 2 == 0 else 30)
drum(7, 1.0, TRI, 44)
# lift: accelerating roll
for beat, vel in [(1.0, 62), (2.0, 68), (3.0, 74), (3.5, 78), (4.0, 86), (4.25, 92), (4.5, 100), (4.75, 110)]:
    taiko(11, beat, vel, MID if beat not in (1.0, 2.0) else LOW)
drum(11, 3.0, BELLTREE, 64)
for bar in range(12, 16):
    taiko(bar, 1.0, 116)
    taiko(bar, 2.5, 66, MID)
    taiko(bar, 3.0, 92)
    taiko(bar, 4.0, 58, MID)
    taiko(bar, 4.5, 70, MID)
    for i in range(8):
        drum(bar, 1 + i * 0.5, SHAKER, 58 if i % 2 == 0 else 40)
    drum(bar, 2.5, RIM, 52)
    drum(bar, 4.5, RIM, 58)
drum(12, 1.0, 49, 92)  # cymbal bloom on the arrival (the white flash on Kinkaku-ji)
drum(12, 1.0, 57, 72)
# reverse cymbal: the FluidR3 sample peaks 1.33 s after note-on at key 60 and stops
# at 1.40 s, so start it 1.40 s (1120 ticks) before the bar-12 downbeat
notes.append([RISE, 60, 11 * BAR - 1120, 11 * BAR + 40, 96])
taiko(16, 1.0, 76)
taiko(17, 1.0, 64)
drum(17, 1.0, BELLTREE, 50)
drum(17, 1.0, TRI, 40)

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
track.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
events.sort(key=lambda e: (e[0], e[1]))
last = 0
for tick, _, msg in events:
    track.append(msg.copy(time=tick - last))
    last = tick
end = 18 * BAR + TPB  # a beat of tail for the reverb
track.append(mido.MetaMessage("end_of_track", time=max(0, end - last)))
out = sys.argv[1] if len(sys.argv) > 1 else "momiji.mid"
mid.save(out)
print(f"wrote {out}: {len(notes)} notes, {mid.length:.2f}s")
