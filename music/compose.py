#!/usr/bin/env python3
"""Original score for the Kyoto reel: "Momiji" (紅葉), short cut.

Writes a General-MIDI file that is rendered with FluidSynth + FluidR3_GM.
150 BPM, 4/4, F major / D minor, 13 bars = 20.8 s.  One bar = 1.6 s = 48
video frames at 30 fps and every picture cut sits on beat 1 or beat 3, so the
taiko that marks those beats lands on the cuts.

  bars  1-2   hook        Dm | Csus-C     full groove from the first frame
  bars  3-4   1 Daigo-ji  Bb | C          theme
  bars  5-6   2 Eikando   Am | Dm
  bars  7-8   3 Rurikoin  Bb | C          theme, higher, shakuhachi joins
  bars  9-10  4 Tofuku-ji Am | Csus-C     rising run and taiko roll
  bars 11-13  5 Kinkaku   F | Bb-C | F    arrival and resolution
"""
import random
import sys

import mido

BPM = 150
TPB = 480
BAR = 4 * TPB
BARS = 13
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
notes = []   # [channel, pitch, start_tick, end_tick, velocity]


def add(tick, msg, order=1):
    events.append((max(0, int(round(tick))), order, msg))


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
SETUP = {
    #        program vol pan reverb
    KOTO:  (107, 118, 56, 60),
    HARP:  (46, 72, 82, 65),
    STR:   (48, 80, 64, 80),
    SHAKU: (77, 92, 72, 90),
    BASS:  (32, 96, 64, 15),
    TAIKO: (116, 114, 60, 55),
    PIANO: (0, 60, 46, 60),
    CEL:   (8, 70, 88, 90),
    PAD:   (89, 56, 64, 85),
}
for ch, (prog, vol, pan, rev) in SETUP.items():
    add(0, mido.Message("program_change", channel=ch, program=prog), 0)
    cc(ch, 7, vol)
    cc(ch, 10, pan)
    cc(ch, 91, rev)
    cc(ch, 11, 127)
cc(DR, 7, 86)
cc(DR, 91, 50)

# ------------------------------------------------------------------- harmony
# name -> (bass, pad voicing, arpeggio)
CH = {
    "Csus": ("C2", ["G3", "C4", "D4", "F4"], ["C3", "G3", "C4", "D4", "G4", "D4", "C4", "G3"]),
    "Bb":   ("Bb1", ["F3", "A3", "C4", "D4"], ["Bb2", "F3", "A3", "D4", "F4", "D4", "A3", "F3"]),
    "C":    ("C2", ["G3", "C4", "D4", "E4"], ["C3", "G3", "C4", "E4", "G4", "E4", "C4", "G3"]),
    "Am":   ("A1", ["G3", "A3", "C4", "E4"], ["A2", "E3", "A3", "C4", "E4", "C4", "A3", "E3"]),
    "Dm":   ("D2", ["F3", "A3", "C4", "D4"], ["D3", "A3", "D4", "F4", "A4", "F4", "D4", "A3"]),
    "F":    ("F1", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "A3", "C4", "A3", "F3", "C3"]),
}
# bar -> [(chord, first beat, length in beats)]
PROG = {
    1: [("Dm", 1, 4)], 2: [("Csus", 1, 2), ("C", 3, 2)],
    3: [("Bb", 1, 4)], 4: [("C", 1, 4)], 5: [("Am", 1, 4)], 6: [("Dm", 1, 4)],
    7: [("Bb", 1, 4)], 8: [("C", 1, 4)], 9: [("Am", 1, 4)],
    10: [("Csus", 1, 2), ("C", 3, 2)],
    11: [("F", 1, 4)], 12: [("Bb", 1, 2), ("C", 3, 2)], 13: [("F", 1, 4)],
}


def section(bar):
    if bar <= 2:
        return "hook"
    if bar <= 6:
        return "A"
    if bar <= 9:
        return "B"
    if bar == 10:
        return "lift"
    if bar <= 12:
        return "climax"
    return "end"


# ----------------------------------------------------------- pad and strings
PADV = {"hook": 66, "A": 62, "B": 70, "lift": 74, "climax": 88, "end": 84}
for bar, chords in PROG.items():
    sec = section(bar)
    for name, beat, length in chords:
        voicing = CH[name][1]
        for p in voicing:
            note(PAD, p, bar, beat, length - 0.05, PADV[sec] - 6, human=0)
            note(STR, p, bar, beat, length - 0.05, PADV[sec], human=0)
        if sec in ("climax", "end"):  # widen the strings an octave up
            for p in voicing[1:3]:
                note(STR, n(p) + 12, bar, beat, length - 0.05, PADV[sec] - 8, human=0)

for ch in (STR, PAD):
    swell(ch, 1, 1, 2, 4.9, 100, 108)
    swell(ch, 3, 1, 6, 4.9, 98, 106)
    swell(ch, 7, 1, 9, 4.9, 106, 114)
    swell(ch, 10, 1, 10, 4.9, 92, 127, steps=24)
    swell(ch, 11, 1, 12, 4.9, 127, 122)
    swell(ch, 13, 1, 13, 4.9, 122, 70, steps=24)

# ---------------------------------------------------------------------- harp
ARPV = {"hook": 60, "A": 54, "B": 60, "climax": 74}
for bar, chords in PROG.items():
    sec = section(bar)
    if sec in ("lift", "end"):
        continue
    for name, beat, length in chords:
        arp = CH[name][2]
        for i in range(int(length * 2)):
            p = n(arp[i % len(arp)])
            accent = 8 if i % 4 == 0 else 0
            note(HARP, p, bar, beat + i * 0.5, 1.4, ARPV[sec] + accent)
            if sec == "climax" and i % 2 == 1:  # shimmer an octave up
                note(HARP, p + 12, bar, beat + i * 0.5, 1.0, ARPV[sec] - 14)

# --------------------------------------------------------------------- piano
PNOV = {"hook": 56, "A": 48, "B": 54, "climax": 66, "end": 62}
for bar, chords in PROG.items():
    sec = section(bar)
    if sec == "lift":
        continue
    for name, beat, length in chords:
        voicing = CH[name][1]
        hits = [beat] if length == 2 or sec == "end" else [beat, beat + 2]
        if sec == "climax":
            hits = [beat + k for k in range(int(length))]
        for h in hits:
            vel = PNOV[sec] + (6 if h == beat else 0)
            for j, p in enumerate(voicing):  # gently rolled
                note(PIANO, p, bar, h + j * 0.03, 3.6 if sec == "end" else 1.8 if sec != "climax" else 0.95, vel, human=2)

# ---------------------------------------------------------------------- bass
BASSV = {"hook": 78, "A": 70, "B": 76, "lift": 78, "climax": 90, "end": 86}
for bar, chords in PROG.items():
    sec = section(bar)
    for name, beat, length in chords:
        root = n(CH[name][0]) + 12
        vel = BASSV[sec]
        if sec == "end":
            note(BASS, root, bar, 1, 3.9, vel)
        elif length == 4:
            note(BASS, root, bar, beat, 2.4, vel)
            note(BASS, root, bar, beat + 2.5, 0.5, vel - 16)
            note(BASS, root + 7, bar, beat + 3, 0.9, vel - 10)
        else:
            note(BASS, root, bar, beat, 1.9, vel)

# ------------------------------------------------------------- koto (melody)
# (bar, beat, pitch, duration, velocity)
MEL = [
    # hook: the call, straight in
    (1, 1.0, "A4", 0.5, 92), (1, 1.5, "D5", 0.5, 96), (1, 2.0, "F5", 1.5, 106),
    (1, 3.5, "E5", 0.5, 92), (1, 4.0, "D5", 1.0, 96),
    (2, 1.0, "C5", 1.5, 100), (2, 2.5, "D5", 0.5, 88), (2, 3.0, "G4", 1.0, 92),
    (2, 4.0, "A4", 0.5, 90), (2, 4.5, "C5", 0.5, 96),
    # 1 Daigo-ji: theme
    (3, 1.0, "F5", 1.5, 100), (3, 2.5, "D5", 0.5, 82), (3, 3.0, "C5", 1.0, 88), (3, 4.0, "D5", 1.0, 90),
    (4, 1.0, "G5", 2.0, 102), (4, 3.0, "E5", 1.0, 88), (4, 4.0, "C5", 1.0, 84),
    # 2 Eikando
    (5, 1.0, "E5", 1.5, 98), (5, 2.5, "C5", 0.5, 80), (5, 3.0, "A4", 1.0, 86), (5, 4.0, "C5", 1.0, 88),
    (6, 1.0, "D5", 2.5, 98), (6, 4.0, "A4", 0.5, 82), (6, 4.5, "C5", 0.5, 88),
    # 3 Rurikoin: same shape, reaching higher
    (7, 1.0, "F5", 1.5, 104), (7, 2.5, "D5", 0.5, 86), (7, 3.0, "C5", 1.0, 90),
    (7, 4.0, "D5", 0.5, 88), (7, 4.5, "F5", 0.5, 94),
    (8, 1.0, "G5", 1.5, 108), (8, 2.5, "A5", 0.5, 96), (8, 3.0, "G5", 1.0, 98), (8, 4.0, "E5", 1.0, 90),
    # 4 Tofuku-ji, then the run that lifts into the last temple
    (9, 1.0, "E5", 1.5, 104), (9, 2.5, "G5", 0.5, 92), (9, 3.0, "E5", 1.0, 94), (9, 4.0, "C5", 1.0, 90),
    (10, 1.0, "G4", 0.5, 84), (10, 1.5, "A4", 0.5, 88), (10, 2.0, "C5", 0.5, 92), (10, 2.5, "D5", 0.5, 96),
    (10, 3.0, "E5", 0.5, 100), (10, 3.5, "G5", 0.5, 106), (10, 4.0, "E5", 0.5, 110), (10, 4.5, "G5", 0.5, 116),
    # 5 Kinkaku-ji: arrival and answer
    (11, 1.0, "A5", 2.0, 120), (11, 3.0, "C6", 1.0, 110), (11, 4.0, "A5", 1.0, 106),
    (12, 1.0, "G5", 1.5, 114), (12, 2.5, "A5", 0.5, 102), (12, 3.0, "G5", 1.0, 106), (12, 4.0, "E5", 1.0, 100),
    (13, 1.0, "F5", 3.5, 112),
]
for bar, beat, p, dur, vel in MEL:
    note(KOTO, p, bar, beat, dur + 0.6, vel)  # let plucked strings ring over
for bar, beat, p, dur, vel in MEL:  # octave doubling for weight in the hook and the finale
    if bar <= 2 or bar >= 11:
        note(KOTO, n(p) - 12, bar, beat, dur + 0.4, vel - 22)
# grace notes: a short lower neighbour, the koto "slide-in" gesture
for bar, grace in [(3, "D5"), (7, "D5")]:
    notes.append([KOTO, n(grace), (bar - 1) * BAR - 50, (bar - 1) * BAR + 10, 62])
# closing flourish over the last chord
for i, p in enumerate(["F3", "C4", "F4", "A4", "C5", "F5", "A5", "C6"]):
    note(KOTO, p, 13, 1.5 + i * 0.25, 2.0, 62 + i * 5, human=2)

# ---------------------------------------------------------------- shakuhachi
SH = [
    (7, 1.0, "A4", 3.8, 74),
    (8, 1.0, "G4", 2.9, 76), (8, 4.0, "C5", 1.0, 78),
    (9, 1.0, "C5", 2.9, 80), (9, 4.0, "A4", 1.0, 76),
    (10, 1.0, "C5", 1.9, 84), (10, 3.0, "E5", 2.0, 94),
    (11, 1.0, "A5", 1.9, 102), (11, 3.0, "C6", 0.95, 100), (11, 4.0, "A5", 1.0, 96),
    (12, 1.0, "G5", 1.45, 100), (12, 2.5, "A5", 0.5, 94), (12, 3.0, "G5", 0.95, 96), (12, 4.0, "E5", 1.0, 92),
    (13, 1.0, "F5", 3.6, 96),
]
for bar, beat, p, dur, vel in SH:
    note(SHAKU, p, bar, beat, dur, vel, human=6)
swell(SHAKU, 7, 1, 9, 4.9, 88, 112)
swell(SHAKU, 10, 1, 10, 4.9, 98, 127)
swell(SHAKU, 11, 1, 12, 4.9, 127, 118)
swell(SHAKU, 13, 1, 13, 4.9, 118, 50, steps=24)

# ----------------------------------------------------------- celesta sparkle
for bar, beat, p, dur, vel in MEL:
    if bar in (11, 12) and dur >= 1.0:
        note(CEL, n(p) + 12, bar, beat, dur, vel - 46)
note(CEL, "F6", 13, 1.0, 3.0, 66)
note(CEL, "C7", 13, 3.0, 1.8, 52)

# --------------------------------------------------------------- percussion
LOW, MID = n("F2"), n("C3")
BELLTREE, SHAKER, TRI, CYMBAL = 84, 82, 81, 49


def taiko(bar, beat, vel, pitch=LOW):
    note(TAIKO, pitch, bar, beat, 1.5, vel, human=3)


def drum(bar, beat, key, vel):
    note(DR, key, bar, beat, 0.25, vel, human=3)


def shaker(bar, loud, soft):
    for i in range(8):
        drum(bar, 1 + i * 0.5, SHAKER, loud if i % 2 == 0 else soft)


# beats 1 and 3 are where the picture cuts: they always get a drum
for bar in (1, 2):
    taiko(bar, 1.0, 108)
    taiko(bar, 3.0, 98)
    taiko(bar, 4.5, 60, MID)
    shaker(bar, 40, 26)
drum(1, 1.0, CYMBAL, 46)
drum(1, 1.0, BELLTREE, 44)
for bar in range(3, 7):
    taiko(bar, 1.0, 88)
    taiko(bar, 3.0, 66)
    taiko(bar, 4.5, 44, MID)
    shaker(bar, 32, 20)
drum(3, 1.0, TRI, 42)
for bar in range(7, 10):
    taiko(bar, 1.0, 98)
    taiko(bar, 2.5, 52, MID)
    taiko(bar, 3.0, 80)
    taiko(bar, 4.5, 58, MID)
    shaker(bar, 40, 26)
drum(7, 1.0, TRI, 44)
# lift: accelerating roll
for beat, vel in [(1.0, 80), (2.0, 74), (3.0, 86), (3.5, 82), (4.0, 92), (4.25, 96), (4.5, 104), (4.75, 112)]:
    taiko(10, beat, vel, LOW if beat in (1.0, 3.0) else MID)
drum(10, 3.0, BELLTREE, 62)
for bar in (11, 12):
    taiko(bar, 1.0, 120)
    taiko(bar, 2.5, 68, MID)
    taiko(bar, 3.0, 96)
    taiko(bar, 4.0, 60, MID)
    taiko(bar, 4.5, 72, MID)
    shaker(bar, 48, 32)
drum(11, 1.0, CYMBAL, 58)
taiko(13, 1.0, 112)
drum(13, 1.0, CYMBAL, 44)
drum(13, 1.0, BELLTREE, 52)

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
end = BARS * BAR + 2 * TPB  # a little tail for the reverb
track.append(mido.MetaMessage("end_of_track", time=max(0, end - last)))
out = sys.argv[1] if len(sys.argv) > 1 else "momiji.mid"
mid.save(out)
print(f"wrote {out}: {len(notes)} notes, {mid.length:.2f}s")
