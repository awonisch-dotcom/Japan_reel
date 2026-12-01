#!/usr/bin/env python3
"""Original score for the Kyoto reel: "Momiji" (紅葉).

    python3 music/compose.py <variant> <out.mid>

Writes a General-MIDI file that is rendered with FluidSynth + FluidR3_GM.
60 BPM, so one beat is one second and every time below is simply seconds.
F major, no percussion: soft piano figures, a warm pad, and koto and
shakuhachi trading unhurried phrases.  The harmony changes where the picture
dissolves, so each cut of the reel has its own variant of the piece:

  serene30   one scene per temple, 29.5 s
  serene20   the same shape in 20 s
  scenes30   up to two scenes per temple, 30 s, one chord per scene
  scenes20   the same nine scenes in 20 s
  scenes16   eight scenes in 16 s, phrased by temple and made to loop

All three share the outline  IV - I - vi - ... - IV - V - (ii) - IV/V - I:
a distant bell and the koto rising with the camera over the pond, the theme at
Daigo-ji, shakuhachi in the rain at Eikando, the koto climbing into the light
at Ruriko-in, a held breath at Tofuku-ji, and home at Kinkaku-ji.
"""
import random
import sys

import mido

BPM = 60
TPB = 480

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


# ---------------------------------------------------------------- instruments
KOTO, HARP, STR, SHAKU, BASS, BELL, PIANO, CEL, PAD = range(9)
SETUP = {
    #        program vol pan reverb
    KOTO:  (107, 104, 56, 100),
    HARP:  (46, 70, 84, 100),
    STR:   (48, 70, 64, 105),
    SHAKU: (77, 86, 74, 115),
    BASS:  (48, 94, 64, 70),    # low strings rather than a plucked bass
    BELL:  (14, 80, 60, 120),   # tubular bell, far away
    PIANO: (0, 84, 44, 95),
    CEL:   (8, 64, 90, 115),
    PAD:   (89, 70, 64, 105),
}

# name -> (bass, pad voicing, piano figure: one note every half second)
CHORDS = {
    "Bbmaj9": ("Bb1", ["F3", "A3", "C4", "D4"], ["Bb2", "F3", "A3", "C4", "D4", "F4", "D4", "C4", "A3", "F3"]),
    "F":      ("F2", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "G3", "A3", "C4", "A3", "G3"]),
    "Dm7":    ("D2", ["F3", "A3", "C4", "D4"], ["D3", "A3", "C4", "D4", "F4", "D4", "C4", "A3"]),
    "Am7":    ("A1", ["G3", "A3", "C4", "E4"], ["A2", "E3", "G3", "C4", "E4", "C4", "G3"]),
    "Bbmaj7": ("Bb1", ["F3", "A3", "D4", "F4"], ["Bb2", "F3", "A3", "D4", "F4", "D4", "A3"]),
    "C69":    ("C2", ["G3", "A3", "D4", "E4"], ["C3", "G3", "A3", "D4", "E4", "D4", "A3"]),
    "Gm9":    ("G1", ["F3", "Bb3", "D4", "A4"], ["G2", "D3", "F3", "Bb3", "D4", "F4", "A4"]),
    "Bb":     ("Bb1", ["F3", "A3", "D4"], ["Bb2", "F3", "A3", "D4"]),
    "Csus":   ("C2", ["G3", "C4", "D4", "F4"], ["C3", "G3", "C4", "D4"]),
    "Fhome":  ("F1", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "G3", "A3", "C4", "F4", "G4", "A4", "C5", "F5"]),
}

# Per variant:
#   length      picture length in seconds        fade_out   closing fade of the music
#   sections    (start, chord): the harmony, changing where the picture dissolves
#   koto, shaku (time, pitch, duration, velocity)
#   shaku_expr  breath shape of each shakuhachi phrase, as (time, level) points
#   arrivals    soft rolled harp chords          roll_at    the closing harp roll
#   bells       distant bell strokes             celesta    (time, pitch, velocity)
#   pad_expr    how the pad and strings breathe over the whole piece
VARIANTS = {
    "serene30": dict(
        length=29.5, fade_out=2.0,
        sections=[(0.0, "Bbmaj9"), (5.0, "F"), (9.0, "Dm7"), (13.0, "Bbmaj7"), (16.5, "C69"),
                  (20.0, "Am7"), (22.0, "Bb"), (23.25, "Csus"), (24.5, "Fhome")],
        koto=[
            (1.0, "A4", 0.5, 62), (1.5, "C5", 0.5, 66), (2.0, "D5", 1.5, 74), (3.5, "C5", 0.5, 62), (4.0, "A4", 1.0, 64),
            (5.0, "F5", 1.5, 82), (6.5, "D5", 0.5, 66), (7.0, "C5", 1.0, 72), (8.0, "A4", 1.0, 68),
            (10.0, "F5", 1.0, 58), (12.0, "A5", 1.0, 56),
            (13.0, "D5", 1.0, 74), (14.0, "F5", 1.0, 78), (15.0, "A5", 1.5, 84),
            (16.5, "G5", 1.5, 82), (18.0, "E5", 0.5, 68), (18.5, "D5", 0.5, 68), (19.0, "C5", 1.0, 70),
            (22.0, "D5", 1.0, 72), (23.0, "F5", 0.5, 74), (23.5, "G5", 1.0, 80),
            (24.5, "A5", 2.0, 88), (26.5, "F5", 3.0, 78),
        ],
        shaku=[(9.0, "A4", 2.0, 70), (11.0, "D5", 1.5, 76), (12.5, "C5", 0.9, 68),
               (20.0, "E5", 1.9, 70),
               (24.6, "C5", 2.4, 66), (27.0, "A4", 2.6, 60)],
        shaku_expr=[[(9.0, 70), (11.0, 112), (13.4, 60)],
                    [(20.0, 70), (21.0, 108), (22.0, 50)],
                    [(24.6, 70), (26.0, 104), (30.0, 40)]],
        arrivals=[(5.0, ["F3", "C4", "A4"]), (13.0, ["Bb2", "F3", "D4"]), (24.5, ["F2", "C3", "A3", "F4"])],
        roll_at=26.6, bells=[0.0, 24.5],
        celesta=[(15.0, "A6", 40), (16.5, "G6", 38), (24.5, "A6", 46), (26.5, "F6", 44), (27.5, "C7", 36)],
        pad_expr=[(0.0, 20), (3.0, 96), (13.0, 104), (19.0, 118), (22.0, 100), (24.5, 124), (26.5, 118),
                  (27.0, 118), (30.0, 70)],
    ),
    "serene20": dict(
        length=20.0, fade_out=1.8,
        sections=[(0.0, "Bbmaj9"), (3.5, "F"), (6.5, "Dm7"), (9.5, "Bbmaj7"), (11.0, "C69"),
                  (12.5, "Am7"), (14.0, "Bb"), (15.0, "Csus"), (16.0, "Fhome")],
        koto=[
            (0.5, "A4", 0.5, 62), (1.0, "C5", 0.5, 66), (1.5, "D5", 1.0, 74), (2.5, "C5", 0.5, 62), (3.0, "A4", 0.5, 64),
            (3.5, "F5", 1.0, 82), (4.5, "D5", 0.5, 66), (5.0, "C5", 1.0, 72), (6.0, "A4", 0.5, 68),
            (7.5, "F5", 1.0, 58),
            (9.5, "D5", 0.5, 74), (10.0, "F5", 0.5, 78), (10.5, "A5", 1.0, 84), (11.5, "G5", 0.5, 76), (12.0, "E5", 0.5, 70),
            (14.0, "D5", 0.5, 72), (14.5, "F5", 0.5, 74), (15.0, "G5", 1.0, 80),
            (16.0, "A5", 1.5, 88), (17.5, "F5", 2.5, 78),
        ],
        shaku=[(6.5, "A4", 1.5, 70), (8.0, "D5", 1.0, 76), (9.0, "C5", 0.45, 66),
               (12.5, "E5", 1.1, 70),
               (16.1, "C5", 1.8, 66), (18.0, "A4", 2.0, 60)],
        shaku_expr=[[(6.5, 70), (8.0, 112), (9.6, 60)],
                    [(12.5, 70), (13.0, 108), (13.6, 50)],
                    [(16.1, 70), (17.2, 104), (20.5, 40)]],
        arrivals=[(3.5, ["F3", "C4", "A4"]), (9.5, ["Bb2", "F3", "D4"]), (16.0, ["F2", "C3", "A3", "F4"])],
        roll_at=17.6, bells=[0.0, 16.0],
        celesta=[(10.5, "A6", 40), (11.5, "G6", 36), (16.0, "A6", 46), (17.5, "F6", 44), (18.5, "C7", 36)],
        pad_expr=[(0.0, 24), (2.5, 96), (9.5, 104), (12.5, 116), (14.0, 100), (16.0, 124), (17.5, 118), (20.5, 80)],
    ),
    "scenes30": dict(
        length=30.0, fade_out=2.0,
        sections=[(0.0, "Bbmaj9"), (3.5, "F"), (6.5, "Dm7"), (9.5, "Am7"), (12.5, "Bbmaj7"), (16.0, "C69"),
                  (19.0, "Gm9"), (22.0, "Bb"), (24.0, "Csus"), (25.5, "Fhome")],
        koto=[
            (0.5, "A4", 0.5, 62), (1.0, "C5", 0.5, 66), (1.5, "D5", 1.0, 74), (2.5, "C5", 0.5, 62), (3.0, "A4", 0.5, 64),
            (3.5, "F5", 1.0, 82), (4.5, "D5", 0.5, 66), (5.0, "C5", 1.0, 72), (6.0, "A4", 0.5, 68),
            (7.5, "F5", 1.0, 58),
            (10.5, "G5", 1.0, 58), (12.0, "C5", 0.5, 62),
            (12.5, "D5", 1.0, 74), (13.5, "F5", 1.0, 78), (14.5, "A5", 1.5, 84),
            (16.0, "G5", 1.5, 82), (17.5, "E5", 0.5, 68), (18.0, "D5", 0.5, 68), (18.5, "C5", 0.5, 70),
            (20.0, "Bb4", 1.0, 60),
            (22.0, "D5", 1.0, 72), (23.0, "F5", 1.0, 76), (24.0, "G5", 1.5, 80),
            (25.5, "A5", 2.0, 88), (27.5, "F5", 2.5, 78),
        ],
        shaku=[(6.5, "A4", 1.5, 70), (8.0, "D5", 1.0, 76), (9.0, "C5", 0.45, 66),
               (9.5, "E5", 1.5, 72), (11.0, "C5", 1.3, 66),
               (19.0, "D5", 1.5, 70), (20.5, "F5", 1.35, 74),
               (25.6, "C5", 2.3, 66), (28.0, "A4", 2.0, 60)],
        shaku_expr=[[(6.5, 70), (8.0, 110), (9.5, 96), (10.3, 112), (12.4, 56)],
                    [(19.0, 70), (19.8, 104), (20.5, 92), (21.2, 112), (21.9, 50)],
                    [(25.6, 70), (27.0, 104), (30.5, 40)]],
        arrivals=[(3.5, ["F3", "C4", "A4"]), (12.5, ["Bb2", "F3", "D4"]), (25.5, ["F2", "C3", "A3", "F4"])],
        roll_at=27.6, bells=[0.0, 25.5],
        celesta=[(14.5, "A6", 40), (16.0, "G6", 38), (25.5, "A6", 46), (27.5, "F6", 44), (28.5, "C7", 36)],
        pad_expr=[(0.0, 20), (3.0, 96), (12.5, 104), (19.0, 118), (21.5, 100), (25.5, 124), (27.5, 118), (30.5, 74)],
    ),
    "scenes20": dict(
        length=20.0, fade_out=1.6,
        sections=[(0.0, "Bbmaj9"), (2.5, "F"), (5.0, "Dm7"), (7.0, "Am7"), (9.0, "Bbmaj7"), (11.0, "C69"),
                  (13.0, "Gm9"), (15.0, "Bb"), (16.0, "Csus"), (17.0, "Fhome")],
        koto=[
            (0.5, "A4", 0.5, 62), (1.0, "C5", 0.5, 66), (1.5, "D5", 1.0, 74),
            (2.5, "F5", 1.0, 82), (3.5, "D5", 0.5, 66), (4.0, "C5", 0.5, 70), (4.5, "A4", 0.5, 64),
            (6.5, "F5", 0.5, 56),
            (7.5, "G5", 0.75, 58),
            (9.0, "D5", 0.5, 74), (9.5, "F5", 0.5, 78), (10.0, "A5", 1.0, 84),
            (11.0, "G5", 1.0, 82), (12.0, "E5", 0.5, 68), (12.5, "D5", 0.5, 68),
            (14.0, "Bb4", 0.5, 60),
            (15.0, "D5", 0.5, 72), (15.5, "F5", 0.5, 76), (16.0, "G5", 1.0, 80),
            (17.0, "A5", 1.5, 88), (18.5, "F5", 1.5, 78),
        ],
        shaku=[(5.0, "A4", 1.0, 70), (6.0, "D5", 0.95, 76), (7.0, "E5", 1.0, 72), (8.0, "C5", 0.9, 66),
               (13.0, "D5", 1.0, 70), (14.0, "F5", 0.9, 74),
               (17.1, "C5", 1.6, 66), (18.8, "A4", 1.2, 60)],
        shaku_expr=[[(5.0, 70), (6.0, 110), (7.0, 96), (7.6, 112), (8.9, 56)],
                    [(13.0, 70), (13.7, 104), (14.2, 112), (14.9, 50)],
                    [(17.1, 70), (18.0, 104), (20.5, 40)]],
        arrivals=[(2.5, ["F3", "C4", "A4"]), (9.0, ["Bb2", "F3", "D4"]), (17.0, ["F2", "C3", "A3", "F4"])],
        roll_at=18.1, bells=[0.0, 17.0],
        celesta=[(10.0, "A6", 40), (11.0, "G6", 36), (17.0, "A6", 46), (18.5, "F6", 44)],
        pad_expr=[(0.0, 24), (2.5, 96), (9.0, 104), (13.0, 116), (14.5, 100), (17.0, 124), (18.5, 118), (20.5, 80)],
    ),
    # Made to loop: the koto, the bell and a rolled chord all sound on the first frame, and the
    # last chord is still ringing when the picture ends.  Phrased by temple, not by shot: the
    # harmony arrives with each temple, and inside Eikando and Ruriko-in it moves half a second
    # after or before the picture cuts (6.25 and 10.0), never on it, so the music does not tick
    # with the pictures.  The piano takes a breath before each new chord.
    "scenes16": dict(
        length=16.0, fade_out=0.45, bell_vel=(76, 66), pad_open=78, breath=0.3,
        sections=[(0.0, "Bbmaj9"), (2.0, "F"), (4.5, "Dm7"), (6.75, "Am7"), (7.75, "Bbmaj7"), (9.5, "C69"),
                  (11.5, "Gm9"), (12.75, "Csus"), (13.5, "Fhome")],
        koto=[
            (0.0, "A4", 0.5, 80), (0.5, "C5", 0.5, 70), (1.0, "D5", 1.0, 76),
            (2.0, "F5", 1.0, 84), (3.0, "D5", 0.5, 66), (3.5, "C5", 0.5, 70), (4.0, "A4", 0.5, 64),
            (5.25, "F5", 0.5, 56),
            (7.25, "G5", 0.5, 60),
            (7.75, "D5", 0.5, 74), (8.25, "F5", 0.5, 78), (8.75, "A5", 0.75, 84),
            (9.5, "G5", 1.0, 80), (10.5, "E5", 0.5, 68), (11.0, "D5", 0.5, 68),
            (12.0, "Bb4", 0.5, 60),
            (12.75, "D5", 0.22, 72), (13.0, "F5", 0.22, 76), (13.25, "G5", 0.22, 80),
            (13.5, "A5", 1.0, 88), (14.5, "F5", 1.5, 78),
        ],
        # the shakuhachi carries one line through each two-scene temple, across the cut
        shaku=[(4.5, "A4", 1.25, 70), (5.75, "D5", 1.0, 76), (6.75, "E5", 0.95, 72),
               (11.5, "D5", 1.2, 72),
               (13.6, "C5", 1.3, 66), (15.0, "A4", 1.0, 60)],
        shaku_expr=[[(4.5, 70), (5.6, 104), (6.3, 112), (6.9, 100), (7.7, 56)],
                    [(11.5, 70), (12.1, 110), (12.7, 50)],
                    [(13.6, 70), (14.4, 104), (16.5, 70)]],
        arrivals=[(0.0, ["Bb2", "F3", "D4", "A4"]), (2.0, ["F3", "C4", "A4"]), (4.5, ["D3", "A3", "F4"]),
                  (7.75, ["Bb2", "F3", "D4"]), (11.5, ["G2", "D3", "Bb3"]), (13.5, ["F2", "C3", "A3", "F4"])],
        roll_at=14.6, bells=[0.0, 13.5],
        celesta=[(8.75, "A6", 40), (9.5, "G6", 36), (13.5, "A6", 46), (14.5, "F6", 44)],
        pad_expr=[(0.0, 78), (2.0, 96), (7.75, 104), (11.5, 114), (12.75, 104), (13.5, 124), (14.5, 120),
                  (16.5, 112)],
    ),
}


def build(variant):
    """Return a mido.MidiFile for one variant."""
    v = VARIANTS[variant]
    rnd = random.Random(11)
    end = v["length"] + 0.5  # the music runs a little past the picture; master.py trims it
    events = []  # (abs_tick, order, message)
    notes = []   # [channel, pitch, start_tick, end_tick, velocity]

    def add(t, msg, order=1):
        events.append((max(0, int(round(t * TPB))), order, msg))

    def note(ch, pitch, t, dur, vel, human=0.012):
        if isinstance(pitch, str):
            pitch = n(pitch)
        t = max(0.0, t + rnd.uniform(-human, human)) if t > 0 else 0.0  # nothing drifts off the first frame
        vel = max(1, min(127, int(vel + rnd.randint(-3, 3))))
        notes.append([ch, pitch, int(round(t * TPB)), int(round((t + dur) * TPB)), vel])

    def cc(ch, control, value, t=0.0):
        add(t, mido.Message("control_change", channel=ch, control=control, value=int(value)), 1)

    def shape(ch, points):
        """Piecewise-linear CC11 (expression) curve through (time, level) points."""
        for (t0, v0), (t1, v1) in zip(points, points[1:]):
            steps = max(4, int((t1 - t0) * 10))
            for i in range(steps + 1):
                u = i / steps
                cc(ch, 11, v0 + (v1 - v0) * u, t0 + (t1 - t0) * u)

    for ch, (prog, vol, pan, rev) in SETUP.items():
        add(0, mido.Message("program_change", channel=ch, program=prog), 0)
        cc(ch, 7, vol)
        cc(ch, 10, pan)
        cc(ch, 91, rev)
        cc(ch, 11, 127)
    cc(PIANO, 64, 0)

    # ----------------------------------------------- harmony: pad, bass, piano
    starts = [t for t, _ in v["sections"]] + [end]
    for (t0, name), t1 in zip(v["sections"], starts[1:]):
        bass, voicing, figure = CHORDS[name]
        last = t1 >= end
        hold = (t1 - t0) + (0.0 if last else 0.35)  # chords overlap, like the dissolves
        for p in voicing:
            note(PAD, p, t0, hold, 58, human=0)
            note(STR, p, t0, hold, 50, human=0)
        note(BASS, n(bass) + 12, t0, hold, 62, human=0)
        note(BASS, bass, t0, hold, 50, human=0)
        # piano: one soft note every half second, sustained by the pedal
        cc(PIANO, 64, 0, t0 - 0.02)
        cc(PIANO, 64, 127, t0 + 0.04)
        for i, p in enumerate(figure):
            t = t0 + i * 0.5
            if t >= t1 - (0.3 if last else v.get("breath", 0.05)):
                break
            dur = 1.6 if last else min(1.6, t1 - t + 0.3)  # let go as the harmony moves on
            note(PIANO, p, t, dur, (50 if i == 0 else 40) - (6 if last and i > 6 else 0))

    for ch in (PAD, STR):
        shape(ch, v["pad_expr"])
    opening = v.get("pad_open")  # set where the piece must sound from its first frame
    shape(BASS, [(0.0, opening or 30), (3.0, 100), (end - 3.0, 100), (end, 96 if opening else 60)])

    # ------------------------------------------------------- koto and harp
    for t, p, dur, vel in v["koto"]:
        note(KOTO, p, t, dur + 1.2, vel)  # plucked strings ring on
    for i, p in enumerate(["F3", "C4", "F4", "A4", "C5"]):  # a slow rolled chord to close
        note(HARP, p, v["roll_at"] + i * 0.16, 3.0, 54 + i * 3)
    for t, chord in v["arrivals"]:
        for i, p in enumerate(chord):
            note(HARP, p, t + i * 0.07, 3.0, 52)

    # ---------------------------------------------------------- shakuhachi
    for t, p, dur, vel in v["shaku"]:
        note(SHAKU, p, t, dur, vel, human=0.02)
    for phrase in v["shaku_expr"]:
        shape(SHAKU, phrase)

    # ---------------------------------------------- bell and a little light
    first, later = v.get("bell_vel", (58, 64))
    for i, t in enumerate(v["bells"]):
        ring = min(6.0, end - t)
        note(BELL, "F3", t, ring, first if i == 0 else later, human=0)
        note(BELL, "C4", t, ring, (first if i == 0 else later) - 18, human=0)
    for t, p, vel in v["celesta"]:
        note(CEL, p, t, 2.5, vel)

    # A note-off releases every voice on that key, so a string that is plucked
    # again while still ringing must have its first note ended just before.
    notes.sort(key=lambda x: (x[0], x[1], x[2]))
    for a, b in zip(notes, notes[1:]):
        if a[0] == b[0] and a[1] == b[1] and a[3] > b[2] - 6:
            a[3] = max(a[2] + 10, b[2] - 6)
    for ch, pitch, start, stop, vel in notes:
        events.append((start, 2, mido.Message("note_on", channel=ch, note=pitch, velocity=vel)))
        events.append((stop, 0, mido.Message("note_off", channel=ch, note=pitch, velocity=0)))

    mid = mido.MidiFile(ticks_per_beat=TPB)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
    track.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    events.sort(key=lambda e: (e[0], e[1]))
    tick = 0
    for at, _, msg in events:
        track.append(msg.copy(time=at - tick))
        tick = at
    tail = int((end + 2.0) * TPB)  # room for the reverb
    track.append(mido.MetaMessage("end_of_track", time=max(0, tail - tick)))
    return mid, len(notes)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in VARIANTS:
        sys.exit(f"usage: compose.py {{{'|'.join(VARIANTS)}}} <out.mid>")
    midi, count = build(sys.argv[1])
    midi.save(sys.argv[2])
    print(f"wrote {sys.argv[2]}: {sys.argv[1]}, {count} notes, {midi.length:.2f}s")
