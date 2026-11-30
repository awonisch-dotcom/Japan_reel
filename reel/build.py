#!/usr/bin/env python3
"""Assemble the Kyoto reel.

    python3 reel/build.py --clips <dir with SDR clips> --music <wav> --out <mp4>
                          [--preview] [--only NAME] [--no-text]

Every frame goes through one Python pipeline: decode -> (2x speed with
matched motion blur) -> stabilise / push-in -> exposure hold -> grade ->
transitions -> titles -> encode.  The cut is locked to the score: 100 BPM,
one bar = 2.4 s = 72 frames, and every picture cut lands on a bar line.
"""
import argparse
import os
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d, uniform_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import titles  # noqa: E402

W, H, FPS = 1080, 1920, 30
BAR = 72  # frames

# --------------------------------------------------------------------- edit
# start: seconds into the source clip.  speed 2 = every second source frame,
# with motion blur matched to the measured camera move.
# zoom: (from, to) push-in about `focus` (fractions of the frame).
SHOTS = [
    # bars 1-2  cold open: rippling reflection tilts up to reveal the maples
    dict(name="open", clip="20261127_135620", start=0.30, speed=2, frames=2 * BAR),
    # bars 3-4  Daigo-ji
    dict(name="daigo_pan", clip="20261127_142737", start=3.40, speed=2, frames=BAR),
    dict(name="daigo_sun", clip="20261127_133641", start=1.20, speed=2, frames=BAR),
    # bars 5-6  Rurikō-in: one continuous pan across the mirror table
    dict(name="ruri", clip="20261128_092625", start=1.80, speed=2, frames=2 * BAR,
         zoom=(1.10, 1.10), focus=(0.5, 0.22), sat=0.90),
    # bars 7-8  moss garden and koi
    dict(name="garden", clip="20261128_094225", start=5.20, speed=2, frames=BAR),
    dict(name="koi", clip="20261128_094258", start=0.60, speed=1, frames=BAR,
         zoom=(1.00, 1.08), focus=(0.50, 0.66)),
    # bars 9-10  Eikan-dō
    dict(name="eikan_moss", clip="20261128_112904", start=1.00, speed=1, frames=BAR,
         zoom=(1.00, 1.07), focus=(0.62, 0.36)),
    dict(name="eikan_pan", clip="20261128_114642", start=3.20, speed=2, frames=BAR),
    # bar 11  the lift: two quick cuts under the taiko roll
    dict(name="eikan_bridge", clip="20261128_115033", start=2.40, speed=1, frames=BAR // 2,
         zoom=(1.02, 1.09), focus=(0.40, 0.36)),
    dict(name="eikan_roof", clip="20261128_120249", start=1.60, speed=1, frames=BAR // 2,
         zoom=(1.04, 1.11), focus=(0.62, 0.22)),
    # bars 12-13  climax: Kinkaku-ji
    dict(name="kinkaku", clip="20261128_153619", start=0.30, speed=1, frames=2 * BAR,
         zoom=(1.00, 1.10), focus=(0.52, 0.30), hold_exposure=1.03, flash=True),
    # bars 14-15  Tōfuku-ji: rack focus from the leaves to Tsūten-kyō, then the gate
    dict(name="tofuku", clip="20261129_115701", start=2.85, speed=1, frames=BAR,
         stab=10, hold_exposure=1.45),
    dict(name="gate", clip="20261129_114532", start=0.90, speed=1, frames=BAR,
         zoom=(1.00, 1.07), focus=(0.50, 0.42)),
    # bars 16-18  Mt. Fuji from the Shinkansen home
    dict(name="fuji", clip="20261129_160937", start=2.30, speed=1, frames=3 * BAR, dissolve=14),
]

# (kind, payload, in_s, out_s, fade_in_s, fade_out_s)
TEXT = [
    ("title", None, 0.20, 3.05, 0.55, 0.55),
    ("label", ("醍醐寺", "Daigo-ji", 600), 5.05, 9.45, 0.35, 0.35),
    ("label", ("瑠璃光院", "Rurikō-in", 560), 9.85, 14.25, 0.35, 0.35),
    ("label", ("永観堂", "Eikan-dō", 600), 19.45, 23.85, 0.35, 0.35),
    ("label", ("金閣寺", "Kinkaku-ji", 1040), 26.75, 31.05, 0.35, 0.35),
    ("label", ("東福寺", "Tōfuku-ji", 600), 31.45, 33.50, 0.35, 0.30),
    ("label", ("富士山", "Mt. Fuji", 640), 36.45, 38.25, 0.40, 0.40),
    ("end", None, 38.75, 43.30, 0.90, 0.10),
]

GAMMA_LIFT = 1.06   # opens the shadows a touch after the filmic tone map
SATURATION = 1.03
VIGNETTE = 0.14     # corner darkening
SHUTTER = 1.3       # motion-blur length on 2x pans, in source-frame displacements


# ------------------------------------------------------------------ helpers
def read_frames(path, start, count):
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", path, "-frames:v", str(count),
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = W * H * 3
    for _ in range(count):
        buf = proc.stdout.read(size)
        if len(buf) < size:
            raise RuntimeError(f"{path}: ran out of frames")
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    proc.stdout.close()
    proc.wait()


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


def small_gray(frame):
    return frame[::4, ::4].astype(np.float32).mean(axis=2)


def affine(frame, zoom, focus, shift=(0.0, 0.0)):
    if abs(zoom - 1.0) < 1e-6 and abs(shift[0]) < 1e-3 and abs(shift[1]) < 1e-3:
        return frame
    fx, fy = focus[0] * W, focus[1] * H
    a = 1.0 / zoom
    data = (a, 0.0, fx - fx * a - shift[0], 0.0, a, fy - fy * a - shift[1])
    img = Image.fromarray(frame).transform((W, H), Image.AFFINE, data, resample=Image.BICUBIC)
    return np.asarray(img)


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
VIG = (1.0 - VIGNETTE * np.clip(_r, 0, 1) ** 2.2)[..., None].astype(np.float32)
del yy, xx, _r


_RAMP = np.arange(256, dtype=np.float32) / 255.0
_LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def grade(frame, gain=1.0, sat=1.0):
    lut = np.clip(_RAMP * gain, 0, 1) ** (1.0 / GAMMA_LIFT)
    x = lut[frame]
    luma = (x @ _LUMA)[..., None]
    x -= luma
    x *= SATURATION * sat
    x += luma
    x *= VIG
    return x


def render_shot(shot, clips_dir):
    """Yield graded float frames (H, W, 3) in 0..1 for one shot."""
    n = shot["frames"]
    speed = shot.get("speed", 1)
    path = os.path.join(clips_dir, shot["clip"] + ".mp4")
    src = read_frames(path, shot["start"], n * speed)
    frames = []
    if speed == 1:
        frames = [next(src) for _ in range(n)]
    else:
        # Sped-up pans: keep every `speed`-th frame and give it the motion blur
        # a slower shutter would have recorded.  The camera move is measured
        # between neighbouring source frames, so the blur follows the pan and
        # eases off as it settles (averaging frames instead leaves a ghost).
        win = None
        move = []
        for _ in range(n):
            group = [next(src) for _ in range(speed)]
            ga, gb = small_gray(group[0]), small_gray(group[1])
            if win is None:
                win = np.outer(np.hanning(ga.shape[0]), np.hanning(ga.shape[1])).astype(np.float32)
            move.append(phase_shift(ga, gb, win))
            frames.append(group[0])
        move = gaussian_filter1d(np.abs(np.array(move)) * 4, 2, axis=0, mode="nearest")
        for i in range(n):
            for axis, length in ((1, move[i, 0] * SHUTTER), (0, move[i, 1] * SHUTTER)):
                if length >= 1.5:
                    frames[i] = uniform_filter1d(frames[i], size=int(round(length)), axis=axis, mode="nearest")

    # stabilisation: follow a smoothed version of the measured camera path
    shifts = np.zeros((n, 2))
    if shot.get("stab"):
        g = [small_gray(f) for f in frames]
        win = np.outer(np.hanning(g[0].shape[0]), np.hanning(g[0].shape[1])).astype(np.float32)
        step = np.array([(0.0, 0.0)] + [phase_shift(g[i], g[i + 1], win) for i in range(n - 1)]) * 4
        cam = np.cumsum(step, axis=0)
        smooth = gaussian_filter1d(cam, shot["stab"], axis=0, mode="nearest")
        shifts = smooth - cam
    margin = np.abs(shifts).max(axis=0)
    z_stab = max(1.0, W / (W - 2 * margin[0] - 2), H / (H - 2 * margin[1] - 2)) if shot.get("stab") else 1.0

    z0, z1 = shot.get("zoom", (1.0, 1.0))
    focus = shot.get("focus", (0.5, 0.5))
    if shot.get("stab"):
        focus = (0.5, 0.5)

    # exposure hold: pin the mean level to where the camera's auto-exposure settled
    gains = np.ones(n)
    if shot.get("hold_exposure"):
        luma = np.array([f[::8, ::8].mean() for f in frames])
        target = np.median(luma[-n // 4:]) * shot["hold_exposure"]
        gains = gaussian_filter1d(target / luma, 1.5, mode="nearest")

    for i, f in enumerate(frames):
        u = i / max(1, n - 1)
        ease = u * u * (3 - 2 * u) * 0.35 + u * 0.65  # mostly linear, soft ends
        z = (z0 + (z1 - z0) * ease) * z_stab
        out = affine(f, z, focus, tuple(shifts[i]))
        yield grade(out, gain=gains[i], sat=shot.get("sat", 1.0))


class TextLayers:
    def __init__(self):
        self.items = []
        for kind, payload, t0, t1, fi, fo in TEXT:
            if kind == "title":
                layer = titles.title_card()
            elif kind == "end":
                layer = titles.end_card()
            else:
                kanji, latin, top = payload
                layer = titles.place_label(kanji, latin, top=top)
            arr = np.asarray(layer, np.float32) / 255.0
            ys, xs = np.nonzero(arr[..., 3] > 0)
            box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
            self.items.append((kind, arr, box, t0, t1, fi, fo))
        self.scrim = np.asarray(titles.bottom_scrim(), np.float32)[..., 3:4] / 255.0

    def apply(self, frame, t):
        for kind, arr, box, t0, t1, fi, fo in self.items:
            if not (t0 <= t < t1):
                continue
            a = min(1.0, (t - t0) / fi, (t1 - t) / fo)
            a = a * a * (3 - 2 * a)
            layer = arr
            if kind == "title":  # slow drift toward the viewer
                z = 1.0 + 0.035 * (t - t0) / (t1 - t0)
                img = Image.fromarray((arr * 255).astype(np.uint8), "RGBA")
                fx, fy, k = W / 2, 760.0, 1.0 / z
                img = img.transform((W, H), Image.AFFINE, (k, 0, fx - fx * k, 0, k, fy - fy * k), Image.BICUBIC)
                layer = np.asarray(img, np.float32) / 255.0
                box = (0, H, 0, W)
            if kind == "end":
                frame *= 1.0 - self.scrim * a
            y0, y1, x0, x1 = box
            la = layer[y0:y1, x0:x1, 3:4] * a
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - la) + layer[y0:y1, x0:x1, :3] * la
        return frame


def encoder(out_path, music, preview):
    size = f"{W}x{H}"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", size,
           "-r", str(FPS), "-i", "-"]
    if music:
        cmd += ["-i", music]
    vf = "scale=540:960:flags=lanczos," if preview else ""
    vf += "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
    cmd += ["-vf", vf, "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    if preview:
        cmd += ["-preset", "veryfast", "-crf", "23"]
    else:
        cmd += ["-preset", "slow", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", "-g", "60"]
    if music:
        cmd += ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest"]
    cmd += ["-movflags", "+faststart", out_path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True, help="directory with the tone-mapped SDR clips")
    ap.add_argument("--music", help="soundtrack wav (omit for a silent master)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", action="store_true", help="fast half-size render")
    ap.add_argument("--only", help="render a single shot by name")
    ap.add_argument("--no-text", action="store_true")
    args = ap.parse_args()

    shots = [s for s in SHOTS if not args.only or s["name"] == args.only]
    total = sum(s["frames"] for s in SHOTS)
    text = None if args.no_text else TextLayers()
    enc = encoder(args.out, None if args.only else args.music, args.preview)

    k = 0 if not args.only else sum(s["frames"] for s in SHOTS[: [s["name"] for s in SHOTS].index(args.only)])
    prev = None
    for shot in shots:
        tail = prev
        for i, frame in enumerate(render_shot(shot, args.clips)):
            if shot.get("flash") and i < 9:  # bloom of light on the downbeat
                wgt = 0.85 * (1 - i / 9) ** 2
                frame = frame + (1.0 - frame) * wgt
            if shot.get("dissolve") and tail is not None and i < shot["dissolve"]:
                wgt = (i + 1) / (shot["dissolve"] + 1)
                wgt = wgt * wgt * (3 - 2 * wgt)
                frame = tail * (1 - wgt) + frame * wgt
            prev = frame.copy()
            t = k / FPS
            if text is not None:
                frame = text.apply(frame, t)
            if k < 10:  # fade up from black
                frame = frame * ((k + 1) / 11) ** 1.5
            if k >= total - 40:  # final fade to black
                frame = frame * max(0.0, (total - 1 - k) / 40) ** 1.3
            enc.stdin.write((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            k += 1
        print(f"  {shot['name']:13s} -> frame {k:4d}  ({k / FPS:5.2f}s)", flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("encoder failed")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
