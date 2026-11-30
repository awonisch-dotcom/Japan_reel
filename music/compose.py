#!/usr/bin/env python3
"""Original score for the Kyoto reel: "Momiji" (紅葉), serene version.

Writes a General-MIDI file that is rendered with FluidSynth + FluidR3_GM.
60 BPM, so one beat is one second and positions below are simply seconds.
F major, no percussion: soft piano figures, a warm pad, and koto and
shakuhachi trading unhurried phrases.  The harmony changes where the picture
dissolves from one place to the next.

   0.0  pond           Bbmaj9     a distant bell, the koto rises with the camera
   5.0  1 Daigo-ji     F          the theme, plainly
   9.0  2 Eikando      Dm7        shakuhachi, rain
  13.0  3 Rurikoin     Bbmaj7     koto climbs ...
  16.5                 C6/9       ... and comes back down
  20.0  4 Tofuku-ji    Am7        held breath; Bb - Csus as the focus lands
  24.5  5 Kinkaku-ji   Fadd9      home; the bell again, ring out
"""
import random
import sys

import mido

BPM = 60
TPB = 480
LENGTH = 30.0  # seconds == beats
random.seed(11)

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


def add(t, msg, order=1):
    events.append((max(0, int(round(t * TPB))), order, msg))


def note(ch, pitch, t, dur, vel, human=0.012):
    """t and dur in seconds."""
    if isinstance(pitch, str):
        pitch = n(pitch)
    t = max(0.0, t + random.uniform(-human, human))
    vel = max(1, min(127, int(vel + random.randint(-3, 3))))
    notes.append([ch, pitch, int(round(t * TPB)), int(round((t + dur) * TPB)), vel])


def cc(ch, control, value, t=0.0):
    add(t, mido.Message("control_change", channel=ch, control=control, value=int(value)), 1)


def swell(ch, t0, t1, v0, v1, steps=24):
    """Linear CC11 (expression) ramp."""
    for i in range(steps + 1):
        u = i / steps
        cc(ch, 11, v0 + (v1 - v0) * u, t0 + (t1 - t0) * u)


# ---------------------------------------------------------------- instruments
KOTO, HARP, STR, SHAKU, BASS, BELL, PIANO, CEL, PAD = 0, 1, 2, 3, 4, 5, 6, 7, 8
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
for ch, (prog, vol, pan, rev) in SETUP.items():
    add(0, mido.Message("program_change", channel=ch, program=prog), 0)
    cc(ch, 7, vol)
    cc(ch, 10, pan)
    cc(ch, 91, rev)
    cc(ch, 11, 127)
cc(PIANO, 64, 0)

# ------------------------------------------------------------------- harmony
# (start, end, bass, pad voicing, piano figure)
SECTIONS = [
    (0.0, 5.0, "Bb1", ["F3", "A3", "C4", "D4"], ["Bb2", "F3", "A3", "C4", "D4", "F4", "D4", "C4", "A3", "F3"]),
    (5.0, 9.0, "F2", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "G3", "A3", "C4", "A3", "G3"]),
    (9.0, 13.0, "D2", ["F3", "A3", "C4", "D4"], ["D3", "A3", "C4", "D4", "F4", "D4", "C4", "A3"]),
    (13.0, 16.5, "Bb1", ["F3", "A3", "D4", "F4"], ["Bb2", "F3", "A3", "D4", "F4", "D4", "A3"]),
    (16.5, 20.0, "C2", ["G3", "A3", "D4", "E4"], ["C3", "G3", "A3", "D4", "E4", "D4", "A3"]),
    (20.0, 22.0, "A1", ["G3", "A3", "C4", "E4"], ["A2", "E3", "G3", "C4"]),
    (22.0, 23.25, "Bb1", ["F3", "A3", "D4"], ["Bb2", "F3", "A3"]),
    (23.25, 24.5, "C2", ["G3", "C4", "D4", "F4"], ["C3", "G3", "C4"]),
    (24.5, 30.0, "F1", ["F3", "A3", "C4", "G4"], ["F2", "C3", "F3", "G3", "A3", "C4", "F4", "G4", "A4", "C5", "F5"]),
]

for t0, t1, bass, voicing, figure in SECTIONS:
    last = t1 >= LENGTH
    hold = (t1 - t0) + (0.0 if last else 0.35)  # chords overlap, like the dissolves
    for p in voicing:
        note(PAD, p, t0, hold, 58, human=0)
        note(STR, p, t0, hold, 50, human=0)
    note(BASS, n(bass) + 12, t0, hold, 62, human=0)
    note(BASS, bass, t0, hold, 50, human=0)
    # piano: one soft note every half second, sustained by the pedal
    cc(PIANO, 64, 0, t0 - 0.02)
    cc(PIANO, 64, 127, t0 + 0.04)
    step = 0.5
    for i, p in enumerate(figure):
        t = t0 + i * step
        if t >= t1 - 0.05 and not last:
            break
        note(PIANO, p, t, 1.6, (50 if i == 0 else 40) - (6 if last and i > 6 else 0))

# the pad and strings breathe: in from nothing, a little lift on Rurikoin, home at the end
for ch in (PAD, STR):
    swell(ch, 0.0, 3.0, 20, 96)
    swell(ch, 3.0, 13.0, 96, 104)
    swell(ch, 13.0, 19.0, 104, 118)
    swell(ch, 19.0, 22.0, 118, 100)
    swell(ch, 22.0, 24.5, 100, 124)
    swell(ch, 24.5, 26.5, 124, 118)
    swell(ch, 27.0, 30.0, 118, 70, steps=30)
swell(BASS, 0.0, 3.0, 30, 100)
swell(BASS, 27.0, 30.0, 100, 60, steps=30)

# ---------------------------------------------------------------------- koto
# (time, pitch, duration, velocity)
KOTO_LINE = [
    # pond: rising with the camera
    (1.0, "A4", 0.5, 62), (1.5, "C5", 0.5, 66), (2.0, "D5", 1.5, 74), (3.5, "C5", 0.5, 62), (4.0, "A4", 1.0, 64),
    # 1 Daigo-ji: the theme
    (5.0, "F5", 1.5, 82), (6.5, "D5", 0.5, 66), (7.0, "C5", 1.0, 72), (8.0, "A4", 1.0, 68),
    # 2 Eikando: two quiet answers under the shakuhachi
    (10.0, "F5", 1.0, 58), (12.0, "A5", 1.0, 56),
    # 3 Rurikoin: climbing into the light, and back
    (13.0, "D5", 1.0, 74), (14.0, "F5", 1.0, 78), (15.0, "A5", 1.5, 84),
    (16.5, "G5", 1.5, 82), (18.0, "E5", 0.5, 68), (18.5, "D5", 0.5, 68), (19.0, "C5", 1.0, 70),
    # 4 Tofuku-ji: silence, then three steps up as the focus lands
    (22.0, "D5", 1.0, 72), (23.0, "F5", 0.5, 74), (23.5, "G5", 1.0, 80),
    # 5 Kinkaku-ji: home
    (24.5, "A5", 2.0, 88), (26.5, "F5", 3.0, 78),
]
for t, p, dur, vel in KOTO_LINE:
    note(KOTO, p, t, dur + 1.2, vel)
# a slow rolled chord to close
for i, p in enumerate(["F3", "C4", "F4", "A4", "C5"]):
    note(HARP, p, 26.6 + i * 0.16, 3.0, 54 + i * 3)
# harp marks each arrival with a soft rolled chord
for t, chord in [(5.0, ["F3", "C4", "A4"]), (13.0, ["Bb2", "F3", "D4"]), (24.5, ["F2", "C3", "A3", "F4"])]:
    for i, p in enumerate(chord):
        note(HARP, p, t + i * 0.07, 3.0, 52)

# ---------------------------------------------------------------- shakuhachi
SH = [
    (9.0, "A4", 2.0, 70), (11.0, "D5", 1.5, 76), (12.5, "C5", 0.9, 68),
    (20.0, "E5", 1.9, 70),
    (24.6, "C5", 2.4, 66), (27.0, "A4", 2.6, 60),
]
for t, p, dur, vel in SH:
    note(SHAKU, p, t, dur, vel, human=0.02)
swell(SHAKU, 9.0, 11.0, 70, 112)
swell(SHAKU, 11.0, 13.4, 112, 60)
swell(SHAKU, 20.0, 21.0, 70, 108)
swell(SHAKU, 21.0, 22.0, 108, 50)
swell(SHAKU, 24.6, 26.0, 70, 104)
swell(SHAKU, 26.0, 30.0, 104, 40, steps=40)

# -------------------------------------------------- bell and a little light
note(BELL, "F3", 0.0, 6.0, 58, human=0)
note(BELL, "C4", 0.0, 6.0, 40, human=0)
note(BELL, "F3", 24.5, 5.5, 64, human=0)
note(BELL, "C4", 24.5, 5.5, 44, human=0)
for t, p, vel in [(15.0, "A6", 40), (16.5, "G6", 38), (24.5, "A6", 46), (26.5, "F6", 44), (27.5, "C7", 36)]:
    note(CEL, p, t, 2.5, vel)

# ------------------------------------------------------------------- write
# A note-off releases every voice on that key, so a string that is plucked
# again while still ringing must have its first note ended just before.
notes.sort(key=lambda x: (x[0], x[1], x[2]))
for a, b in zip(notes, notes[1:]):
    if a[0] == b[0] and a[1] == b[1] and a[3] > b[2] - 6:
        a[3] = max(a[2] + 10, b[2] - 6)
for ch, pitch, start, end, vel in notes:
    events.append((start, 2, mido.Message("note_on", channel=ch, note=pitch, velocity=vel)))
    events.append((end, 0, mido.Message("note_off", channel=ch, note=pitch, velocity=0)))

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
end = int((LENGTH + 2.0) * TPB)  # a tail for the reverb
track.append(mido.MetaMessage("end_of_track", time=max(0, end - last)))
out = sys.argv[1] if len(sys.argv) > 1 else "momiji.mid"
mid.save(out)
print(f"wrote {out}: {len(notes)} notes, {mid.length:.2f}s")
