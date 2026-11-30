#!/usr/bin/env python3
"""Assemble the Kyoto reel.

    python3 reel/build.py --clips <dir with SDR clips> --music <wav> --out <mp4>
                          [--preview] [--only NAME] [--no-text]

Every frame goes through one Python pipeline: decode -> (2x speed with
matched motion blur) -> stabilise / push-in -> exposure hold -> grade ->
transitions -> titles -> encode.  The cut is locked to the score: 100 BPM,
one bar = 2.4 s = 72 frames, and every picture cut lands on a bar or half-bar
line.
"""
import argparse
import hashlib
import inspect
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, uniform_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import titles  # noqa: E402

W, H, FPS = 1080, 1920, 30
BAR = 72  # frames

# --------------------------------------------------------------------- edit
# start: seconds into the source clip (not below 0.2: the phone holds its first
# frame; the opening shot needs its whole clip and hides that under the fade-up).
# speed 2 = every second source frame, with motion blur matched to the measured
# camera move.  speed 0.5 = half speed, for locked-off shots only.
# zoom: (from, to) push-in about `focus` (fractions of the frame).
SHOTS = [
    # bars 1-2  cold open: maples over a pond strewn with petals, panning to the
    # vermilion Benten-dō of Daigo-ji as the title clears
    dict(name="open", clip="20261127_142737", start=0.00, speed=2, frames=2 * BAR, shutter=0.5),
    # bars 3-4  Daigo-ji: the pond tilts up into the maples, then the hall in sunlight
    dict(name="daigo_tilt", clip="20261127_135620", start=5.40, speed=2, frames=BAR,
         zoom=(1.16, 1.16), focus=(0.5, 0.0)),
    dict(name="daigo_sun", clip="20261127_133641", start=1.20, speed=2, frames=BAR),
    # bars 5-6  Rurikō-in: one continuous pan across the mirror table
    dict(name="ruri", clip="20261128_092625", start=1.80, speed=2, frames=2 * BAR,
         zoom=(1.10, 1.10), focus=(0.5, 0.22), sat=0.90, hue_fix=dict()),
    # bars 7-8  moss garden and koi
    dict(name="garden", clip="20261128_094225", start=5.20, speed=2, frames=BAR, hue_fix=dict()),
    dict(name="koi", clip="20261128_094258", start=0.60, speed=1, frames=BAR,
         zoom=(1.00, 1.08), focus=(0.50, 0.66), hue_fix=dict()),
    # bars 9-10  Eikan-dō
    dict(name="eikan_moss", clip="20261128_112904", start=1.00, speed=1, frames=BAR,
         zoom=(1.00, 1.07), focus=(0.62, 0.36)),
    dict(name="eikan_pan", clip="20261128_114642", start=0.1333, speed=2, frames=BAR),
    # bar 11  the lift: two quick cuts under the taiko roll
    dict(name="eikan_bridge", clip="20261128_115033", start=2.40, speed=1, frames=BAR // 2,
         zoom=(1.02, 1.09), focus=(0.40, 0.36)),
    dict(name="eikan_roof", clip="20261128_120249", start=1.60, speed=1, frames=BAR // 2,
         zoom=(1.04, 1.11), focus=(0.62, 0.22)),
    # bars 12-13  climax: Kinkaku-ji
    dict(name="kinkaku", clip="20261128_153619", start=0.30, speed=1, frames=2 * BAR,
         zoom=(1.00, 1.10), focus=(0.52, 0.30), hold_exposure=1.02, flash=True),
    # bars 14-15  Tōfuku-ji: maple leaves close up, the focus landing on Tsūten-kyō
    # (half speed), then the gate of Myōan-ji
    dict(name="tofuku_leaf", clip="20261129_115701", start=0.40, speed=1, frames=BAR // 2,
         stab=10, zoom=(1.10, 1.02)),
    dict(name="tofuku", clip="20261129_115701", start=4.10, speed=0.5, frames=BAR,
         stab=14, hold_exposure=1.29, zoom=(1.00, 1.04)),
    dict(name="gate", clip="20261129_114532", start=0.90, speed=1, frames=BAR // 2,
         zoom=(1.00, 1.04), focus=(0.50, 0.42)),
    # bars 16-18  Mt. Fuji from the Shinkansen home
    dict(name="fuji", clip="20261129_160937", start=2.90, speed=1, frames=3 * BAR, dissolve=14, deflash=True),
]

# (kind, payload, in_s, out_s, fade_in_s, fade_out_s)
TEXT = [
    ("title", None, 0.00, 2.60, 0.45, 0.55),
    ("label", ("醍醐寺", "Daigo-ji", 1040), 3.35, 9.45, 0.35, 0.35),
    ("label", ("瑠璃光院", "Rurikō-in", 560), 9.85, 14.25, 0.35, 0.35),
    ("label", ("永観堂", "Eikan-dō", 600), 19.45, 23.85, 0.35, 0.35),
    ("label", ("金閣寺", "Kinkaku-ji", 1040), 26.75, 31.05, 0.35, 0.35),
    ("label", ("東福寺", "Tōfuku-ji", 780), 31.45, 34.45, 0.35, 0.30),
    ("label", ("富士山", "Mt. Fuji", 300), 36.30, 38.60, 0.35, 0.40),
    ("end", None, 38.80, 43.30, 0.90, 0.10),
]

GAMMA_LIFT = 1.00   # no extra lift: the npl=100 tone map already places the mid-tones
SATURATION = 1.03
VIGNETTE = 0.10     # corner darkening
SHUTTER = 0.8       # motion-blur length on 2x pans, in source-frame displacements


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
VIG = (1.0 - VIGNETTE * np.clip(_r, 0, 1) ** 3.0)[..., None].astype(np.float32)
del yy, xx, _r


_RAMP = np.arange(256, dtype=np.float32) / 255.0
_LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def pink_to_red(x, target=8.0, lo=-115.0, full=-80.0, strength=0.9, sat=1.35):
    """Pull magenta-pinks and lilacs (over-exposed maple reds) onto red.

    Hue is measured in degrees from pure red (magenta side negative).  Everything
    between `full` and `target` is compressed toward `target` (a monotonic remap, so
    no pink or lilac flecks are left behind); the pull fades out between `full` and
    `lo` so blue-violet is untouched, and hues past `target` (orange, yellow, green)
    are not moved at all.
    """
    mx, mn = x.max(-1), x.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    h = np.where(mx == r, (g - b) / d, np.where(mx == g, 2.0 + (b - r) / d, 4.0 + (r - g) / d)) * 60.0 % 360.0
    s = (mx - mn) / np.maximum(mx, 1e-6)
    dd = (h + 180.0) % 360.0 - 180.0
    a = np.clip((dd - lo) / (full - lo), 0, 1)
    k = a * a * (3 - 2 * a) * np.clip((s - 0.08) / 0.12, 0, 1)
    h = (dd + k * strength * np.maximum(target - dd, 0.0)) % 360.0 / 60.0
    c = np.clip((target - dd) / 12.0, 0, 1)
    s = np.clip(s * (1 + (sat - 1) * k * c * c * (3 - 2 * c)), 0, 1)
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = mx * (1 - s), mx * (1 - s * f), mx * (1 - s * (1 - f))
    return np.stack([np.choose(i, [mx, q, p, p, t, mx]), np.choose(i, [t, mx, mx, q, p, p]),
                     np.choose(i, [p, p, t, mx, mx, q])], -1)


def grade(frame, gain=1.0, sat=1.0, hue_fix=None, gamma=1.0):
    # gain has a shoulder (slope `gain` at black, white stays white) and the
    # exposure hold is a power curve, so neither can turn a blown sky grey or
    # push a lifted frame into clipping
    lut = (1.0 - (1.0 - _RAMP) ** gain) ** (gamma / GAMMA_LIFT)
    x = lut[frame]
    luma = (x @ _LUMA)[..., None]
    x -= luma
    x *= SATURATION * sat
    x += luma
    if hue_fix is not None:
        x = pink_to_red(np.clip(x, 0, 1), **hue_fix).astype(np.float32)
    x *= VIG
    return x


def gamma_for_mean(x, target):
    """Exponent g for which x ** g (x in 0..1) has the mean `target`."""
    lo, hi = 0.2, 5.0
    for _ in range(24):
        g = (lo * hi) ** 0.5
        lo, hi = (g, hi) if (x ** g).mean() > target else (lo, g)
    return (lo * hi) ** 0.5


def render_shot(shot, clips_dir, extra=0):
    """Yield graded float frames (H, W, 3) in 0..1 for one shot.

    `extra` frames are rendered past the out point as a handle for a dissolve
    into the next shot, so the outgoing picture keeps moving under the mix.
    """
    nominal = shot["frames"]
    n = nominal + extra
    speed = shot.get("speed", 1)
    path = os.path.join(clips_dir, shot["clip"] + ".mp4")
    frames = []
    if speed == 0.5:
        # Half speed for locked-off shots: every output frame is the same 75/25
        # mix of two neighbouring source frames, so sharpness does not pulse.
        raw = [f.astype(np.float32) for f in read_frames(path, shot["start"], n // 2 + 1)]
        for j in range(n):
            a, b = raw[j // 2], raw[min(j // 2 + 1, len(raw) - 1)]
            w = 0.25 if j % 2 == 0 else 0.75
            frames.append((a * (1 - w) + b * w + 0.5).astype(np.uint8))
    elif speed == 1:
        frames = list(read_frames(path, shot["start"], n))
    else:
        src = read_frames(path, shot["start"], n * speed)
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
            shutter = shot.get("shutter", SHUTTER)
            for axis, length in ((1, move[i, 0] * shutter), (0, move[i, 1] * shutter)):
                if length >= 1.5:
                    frames[i] = uniform_filter1d(frames[i], size=int(round(length)), axis=axis, mode="nearest")

    # trackside masts seen from the train: a frame whose sky differs sharply from
    # its neighbours is replaced by a blend of the clean frames either side
    if shot.get("deflash"):
        top = np.array([f[:640:8, ::8].astype(np.float32).mean(2) for f in frames])
        score = np.array([np.abs(top[i] - np.median([top[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < n], axis=0)).mean()
                          for i in range(n)])
        bad = np.flatnonzero(score > 6)
        for run in np.split(bad, np.flatnonzero(np.diff(bad) > 1) + 1):
            if len(run) == 0 or len(run) > 3 or run[0] == 0 or run[-1] == n - 1:
                continue
            a, b = run[0] - 1, run[-1] + 1
            for i in run:
                w = (i - a) / (b - a)
                frames[i] = (frames[a] * (1 - w) + frames[b] * w + 0.5).astype(np.uint8)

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
    # (hold_exposure = that level times a trim), solving per frame for the power
    # curve that lands exactly on it
    gammas = np.ones(n)
    if shot.get("hold_exposure"):
        small = [1.0 - (1.0 - f[::8, ::8].astype(np.float32) / 255.0) ** shot.get("gain", 1.0) for f in frames]
        target = np.median([x.mean() for x in small[-n // 4:]]) * shot["hold_exposure"]
        gammas = gaussian_filter1d([gamma_for_mean(x, target) for x in small], 1.5, mode="nearest")

    for i, f in enumerate(frames):
        u = i / max(1, nominal - 1)
        ease = u * u * (3 - 2 * u) * 0.35 + u * 0.65  # mostly linear, soft ends
        z = (z0 + (z1 - z0) * ease) * z_stab
        out = affine(f, z, focus, tuple(shifts[i]))
        yield grade(out, gain=shot.get("gain", 1.0), sat=shot.get("sat", 1.0), hue_fix=shot.get("hue_fix"),
                    gamma=gammas[i])


def bloom(frame, w):
    """Exposure bloom, w 1 -> 0: the picture arrives over-exposed with glowing
    highlights and settles to the graded frame (instead of a flat white veil)."""
    lin = frame ** 2.2
    glow = np.stack([gaussian_filter(lin[::4, ::4, c], 9) for c in range(3)], -1)
    glow = np.asarray(Image.fromarray((np.clip(glow, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                      np.float32) / 255.0
    e = (lin * (1 + 1.6 * w) + glow * 1.2 * w) * np.array([1.0, 0.97, 0.90], np.float32) ** w
    e = np.where(e < 0.8, e, 0.8 + 0.2 * np.tanh((e - 0.8) / 0.2))
    m = min(1.0, 6 * w)
    return np.clip(lin * (1 - m) + e * m, 0, 1) ** (1 / 2.2)


FLASH = 12    # frames of bloom on the Kinkaku-ji downbeat
FADE_IN = 4   # frames up from black: the reel starts on picture, with the first note
FADE_OUT = 40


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

    def active(self, t):
        return any(t0 <= t < t1 for _, _, _, t0, t1, _, _ in self.items)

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


# ------------------------------------------------------------------ cache
# Each shot is rendered once to a raw RGB file and reused until its entry in
# SHOTS, the grade or the frame pipeline changes, so adjusting one shot or a
# title does not re-render the others.  Shots render in parallel.
def cache_path(shot, extra, clips_dir, cache_dir):
    clip = os.path.join(clips_dir, shot["clip"] + ".mp4")
    st = os.stat(clip)
    code = "".join(inspect.getsource(f) for f in (read_frames, phase_shift, small_gray, affine, pink_to_red, grade, gamma_for_mean,
                                                  render_shot))
    key = json.dumps([shot, extra, GAMMA_LIFT, SATURATION, VIGNETTE, SHUTTER, st.st_size, int(st.st_mtime), code],
                     sort_keys=True, ensure_ascii=False)
    return os.path.join(cache_dir, f"{shot['name']}-{hashlib.sha1(key.encode()).hexdigest()[:12]}.rgb")


def render_to_cache(job):
    shot, extra, clips_dir, path = job
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        for frame in render_shot(shot, clips_dir, extra):
            f.write((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    os.replace(tmp, path)
    return shot["name"]


def cached_shots(wanted, clips_dir, cache_dir, jobs):
    """Render whatever is missing; return {name: memmap of (frames, H, W, 3) uint8}."""
    os.makedirs(cache_dir, exist_ok=True)
    paths, todo = {}, []
    for shot, extra in wanted:
        path = cache_path(shot, extra, clips_dir, cache_dir)
        paths[shot["name"]] = (path, shot["frames"] + extra)
        for old in os.listdir(cache_dir):  # drop superseded renders of this shot
            if old.startswith(shot["name"] + "-") and os.path.join(cache_dir, old) != path:
                os.remove(os.path.join(cache_dir, old))
        if not os.path.exists(path):
            todo.append((shot, extra, clips_dir, path))
    if todo:
        print(f"rendering {len(todo)} shot(s): " + ", ".join(j[0]["name"] for j in todo), flush=True)
        todo.sort(key=lambda j: -j[0]["frames"] * max(1, j[0].get("speed", 1)))  # longest first
        with ProcessPoolExecutor(max_workers=max(1, min(jobs, len(todo)))) as pool:
            for name in pool.map(render_to_cache, todo):
                print(f"  rendered {name}", flush=True)
    return {name: np.memmap(path, np.uint8, "r", shape=(n, H, W, 3)) for name, (path, n) in paths.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True, help="directory with the tone-mapped SDR clips")
    ap.add_argument("--music", help="soundtrack wav (omit for a silent master)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", action="store_true", help="fast half-size render")
    ap.add_argument("--only", help="render a single shot by name")
    ap.add_argument("--no-text", action="store_true")
    ap.add_argument("--cache", help="directory for rendered shots (default: work/cache next to reel/)")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1), help="shots rendered in parallel")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    cache_dir = args.cache or os.path.join(os.path.dirname(here), "work", "cache")
    names = [s["name"] for s in SHOTS]
    if args.only and args.only not in names:
        sys.exit(f"no shot named {args.only!r}; shots: {', '.join(names)}")
    first = names.index(args.only) if args.only else 0
    last = first + 1 if args.only else len(SHOTS)
    total = sum(s["frames"] for s in SHOTS)

    # a shot that dissolves in needs the shot before it, rendered with a handle
    handle = [SHOTS[i + 1].get("dissolve", 0) if i + 1 < len(SHOTS) else 0 for i in range(len(SHOTS))]
    lo = first - 1 if first > 0 and SHOTS[first].get("dissolve") else first
    frames = cached_shots([(SHOTS[i], handle[i]) for i in range(lo, last)], args.clips, cache_dir, args.jobs)

    text = None if args.no_text else TextLayers()
    enc = encoder(args.out, None if args.only else args.music, args.preview)
    k = sum(s["frames"] for s in SHOTS[:first])
    for idx in range(first, last):
        shot = SHOTS[idx]
        src = frames[shot["name"]]
        mix = shot.get("dissolve", 0) if idx > 0 else 0
        tail = frames[SHOTS[idx - 1]["name"]][SHOTS[idx - 1]["frames"]:] if mix else None
        for i in range(shot["frames"]):
            t = k / FPS
            plain = not (shot.get("flash") and i < FLASH) and i >= mix and k >= FADE_IN and k < total - FADE_OUT \
                and (text is None or not text.active(t))
            if plain:  # nothing to composite: pass the rendered frame straight through
                enc.stdin.write(src[i].tobytes())
                k += 1
                continue
            frame = src[i].astype(np.float32) / 255.0
            if shot.get("flash") and i < FLASH:  # bloom of light on the downbeat
                frame = bloom(frame, (1 - i / FLASH) ** 2)
            if i < mix:  # cross-dissolve from the previous shot, which keeps moving
                wgt = (i + 1) / (mix + 1)
                wgt = wgt * wgt * (3 - 2 * wgt)
                frame = tail[i].astype(np.float32) / 255.0 * (1 - wgt) + frame * wgt
            if text is not None:
                frame = text.apply(frame, t)
            if k < FADE_IN:  # fade up from black
                frame = frame * ((k + 1) / (FADE_IN + 1))
            if k >= total - FADE_OUT:  # final fade to black
                frame = frame * max(0.0, (total - 1 - k) / FADE_OUT) ** 1.3
            enc.stdin.write((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            k += 1
        print(f"  {shot['name']:13s} -> frame {k:4d}  ({k / FPS:5.2f}s)", flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("encoder failed")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
