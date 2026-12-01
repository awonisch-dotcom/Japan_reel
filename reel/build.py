#!/usr/bin/env python3
"""Assemble the Kyoto reel.

    python3 reel/build.py --clips <dir with SDR clips> --music <wav> --out <mp4>
                          [--preview] [--only NAME] [--no-text]

Every frame goes through one Python pipeline: decode -> (slow motion on a
steadied camera path) -> push-in -> exposure hold -> grade -> cross-dissolve
-> titles -> encode.  The cut follows the score: 3/4 at 100 BPM, one bar =
1.8 s = 54 frames, and every cross-dissolve is centred on a bar line.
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
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import titles  # noqa: E402

W, H, FPS = 1080, 1920, 30
BAR = 54   # frames: one bar of 3/4 at 100 BPM
MIX = 18   # frames of cross-dissolve between shots, centred on the bar line

# --------------------------------------------------------------------- edit
# bars:  length of the shot.
# start: seconds into the source clip (not below 0.2: the phone holds its first frame).
# speed: 1 = real time.  Below 1 the shot is slow motion: neighbouring source
#        frames are lined up on a smooth camera path and blended, so a pan slows
#        down without stuttering.  Nothing in this cut runs faster than real time.
# reverse: play the shot backwards (only where nothing in the picture gives the
#        direction of time away), so a move that gathers speed becomes one that settles.
# stab:  how strongly to steady a hand-held shot (smoothing of the camera path, in
#        source frames).
# zoom:  (from, to) push-in about `focus` (fractions of the frame), at most about
#        1 % per second.
# label: (number, kanji, name) for the "n / 5" title of a temple's first shot;
#        label_y moves it off the usual height where the picture needs that.
# The temples are counted in the order of the owner's own first version of the
# reel, not in the order of the visit; Kinkaku-ji, the strongest picture, is last.
SHOTS = [
    # the pond below the waterfall at Daigo-ji: the camera rises toward the maples
    # and slows under the main title
    # (the pink maples are pulled to red without the usual saturation boost, which
    # would turn them into a flat scarlet)
    dict(name="pond", clip="20261127_135620", bars=2, start=7.10, speed=0.66, sat=0.82,
         hue_fix=dict(sat=1.0, strength=0.75)),
    # 1/5  Daigo-ji: the Benten-dō mirrored in its pond
    dict(name="benten", clip="20261127_142737", bars=2, start=6.80, speed=0.6,
         zoom=(1.00, 1.03), focus=(0.50, 0.30), label=(1, "醍醐寺", "Daigo-ji")),
    # 2/5  Eikan-dō: the pond with its stone bridge, then maples over the hall roof
    dict(name="eikan_pond", clip="20261128_112904", bars=2, start=0.50, speed=1,
         zoom=(1.00, 1.035), focus=(0.62, 0.36), label=(2, "永観堂", "Eikan-dō")),
    dict(name="eikan_roof", clip="20261128_120249", bars=2, start=0.40, speed=0.8, gain=1.15,
         zoom=(1.00, 1.035), focus=(0.62, 0.22)),
    # 3/5  Rurikō-in: the golden maple on the mirror table, then the koi pond.
    # The pan in the clip starts on the maple and gathers speed; played backwards it
    # arrives and settles there.  (Enlarged a little toward the top left: something
    # white pokes into the lower right corner of the clip.)
    dict(name="ruri", clip="20261128_092625", bars=2, start=0.20, speed=0.33, reverse=True, sat=0.90, hue_fix=dict(),
         zoom=(1.06, 1.06), focus=(0.25, 0.22), label=(3, "瑠璃光院", "Rurikō-in")),
    dict(name="koi", clip="20261128_094258", bars=2, start=0.60, speed=1,
         zoom=(1.00, 1.035), focus=(0.50, 0.66), hue_fix=dict()),
    # 4/5  Tōfuku-ji: the focus settles on Tsūten-kyō (the clip holds it for one
    # second, so it runs at a third of the speed), then the gate of Myōan-ji
    dict(name="tofuku", clip="20261129_115701", bars=2, start=4.10, speed=0.3, stab=5,
         zoom=(1.00, 1.03), focus=(0.50, 0.33), hold_exposure=1.12, sat=1.06, label=(4, "東福寺", "Tōfuku-ji")),
    dict(name="gate", clip="20261129_114532", bars=2, start=0.60, speed=1,
         zoom=(1.00, 1.035), focus=(0.50, 0.42)),
    # 5/5  Kinkaku-ji, held to the end: its title, the pavilion on its own, then the
    # thank-you card (the push-in is centred on the tip of the reflection, so that
    # stays clear of the lettering)
    dict(name="kinkaku", clip="20261128_153619", bars=5, start=0.30, speed=0.5,
         zoom=(1.00, 1.05), focus=(0.52, 0.65), hold_exposure=1.02, label=(5, "金閣寺", "Kinkaku-ji"), label_y=1385),
]
for _i, _s in enumerate(SHOTS):  # the dissolves are centred on the bar lines
    _s["frames"] = _s["bars"] * BAR - (MIX // 2 if _i == 0 else 0) + (MIX // 2 if _i == len(SHOTS) - 1 else 0)
TOTAL = sum(s["frames"] for s in SHOTS)

TITLE_OUT = 2.9     # the main title is up from the first frame
LABEL_IN = 0.15     # seconds after the bar line, as the dissolve clears
LABEL_LEN = 3.0     # gone before the next dissolve starts
END_IN = 5.0        # seconds after the last shot's bar line: the thank-you card

GAMMA_LIFT = 1.00   # no extra lift: the npl=100 tone map already places the mid-tones
SATURATION = 1.03
VIGNETTE = 0.10     # corner darkening
FOCAL = 2200.0      # px: lens model used to line frames up (a turn of the camera, not a slide)
FADE_OUT = 36       # frames to black at the end


def shot_start(i):
    """First frame of shot i (where its dissolve begins)."""
    return sum(s["frames"] for s in SHOTS[:i])


def text_table():
    """(kind, payload, in_s, out_s, fade_in_s, fade_out_s)"""
    items = [("title", None, 0.0, TITLE_OUT, 0.0, 0.6)]
    for i, s in enumerate(SHOTS):
        if s.get("label"):
            t = (shot_start(i) + MIX // 2) / FPS + LABEL_IN
            items.append(("label", s["label"] + (s.get("label_y", titles.LABEL_CY),), t, t + LABEL_LEN, 0.5, 0.5))
    t = (shot_start(len(SHOTS) - 1) + MIX // 2) / FPS + END_IN
    items.append(("end", None, t, TOTAL / FPS + 0.1, 0.8, 0.1))
    return items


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


def half_gray(frame):
    return frame.astype(np.float32).sum(2).reshape(H // 2, 2, W // 2, 2).mean(axis=(1, 3)) / 3.0


def camera_path(frames):
    """Where the picture content sits in each frame, as cumulative (x, y) in pixels."""
    g = [half_gray(f) for f in frames]
    win = np.outer(np.hanning(H // 2), np.hanning(W // 2)).astype(np.float32)
    step = [(0.0, 0.0)] + [phase_shift(g[i], g[i + 1], win) for i in range(len(g) - 1)]
    return np.cumsum(np.array(step) * 2.0, axis=0)


def smooth_path(cam, sigma):
    """Gaussian-smoothed path; the ends are continued as mirror images about the end
    points, so a steady pan stays a steady pan right up to the first and last frame."""
    k = min(len(cam) - 1, int(3 * sigma) + 1)
    ext = np.concatenate([2 * cam[0] - cam[k:0:-1], cam, 2 * cam[-1] - cam[-2:-k - 2:-1]])
    return gaussian_filter1d(ext, sigma, axis=0, mode="nearest")[k:k + len(cam)]


def turn(dx, dy):
    """3x3 map from output to source pixels for a camera turned so that the picture
    centre moves by (dx, dy)."""
    k_mat = np.array([[FOCAL, 0, W / 2], [0, FOCAL, H / 2], [0, 0, 1.0]])
    v = np.array([-dx, -dy, FOCAL])
    v /= np.linalg.norm(v)
    axis = np.array([-v[1], v[0], 0.0])
    s = np.linalg.norm(axis)
    if s < 1e-9:
        return np.eye(3)
    axis /= s
    kx = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    rot = np.eye(3) + s * kx + (1 - v[2]) * kx @ kx
    return k_mat @ rot @ np.linalg.inv(k_mat)


def scale_about(zoom, fx, fy):
    a = 1.0 / zoom
    return np.array([[a, 0, fx - fx * a], [0, a, fy - fy * a], [0, 0, 1.0]])


def warp(frame, m):
    """Resample `frame` through the output->source map `m`."""
    m = m / m[2, 2]
    return np.asarray(Image.fromarray(frame).transform((W, H), Image.PERSPECTIVE, tuple(m.flatten()[:8]), Image.BICUBIC))


def taps(p, last, blend):
    """Source frames and weights for position p.  The weights are a quadratic
    B-spline: its width does not depend on where p falls between two frames, so
    moving water and leaves are blended evenly instead of pulsing in sharpness."""
    i0 = int(round(p))
    if not blend:
        return [(min(max(i0, 0), last), 1.0)]
    out = {}
    for i in (i0 - 1, i0, i0 + 1):
        x = abs(i - p)
        w = 0.75 - x * x if x <= 0.5 else 0.5 * (1.5 - x) ** 2
        j = min(max(i, 0), last)
        out[j] = out.get(j, 0.0) + w
    return sorted(out.items())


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

    `extra` frames are rendered past the out point as a handle for the dissolve
    into the next shot, so the outgoing picture keeps moving under the mix.
    """
    nominal = shot["frames"]
    n = nominal + extra
    speed = shot.get("speed", 1)
    path = os.path.join(clips_dir, shot["clip"] + ".mp4")
    z0, z1 = shot.get("zoom", (1.0, 1.0))
    focus = shot.get("focus", (0.5, 0.5))

    def zoom_at(i):
        u = i / max(1, nominal - 1)
        return z0 + (z1 - z0) * (u * u * (3 - 2 * u) * 0.35 + u * 0.65)  # mostly linear, soft start

    slow = speed < 1
    if slow or shot.get("stab"):
        # One frame of lead and tail so every output frame has a neighbour on both
        # sides.  Output frame j looks at source position 1 + j * speed, from a
        # camera that follows the smoothed path; each source frame it uses is
        # turned onto that camera before the blend.
        count = int(round((n - 1) * speed)) + 3
        src = list(read_frames(path, shot["start"] - 1.0 / FPS, count))
        cam = camera_path(src)
        smooth = smooth_path(cam, max(1.0, float(shot.get("stab", 0))))
        plan = []
        margin = np.zeros(2)
        for j in range(n):
            p = 1 + (n - 1 - j if shot.get("reverse") else j) * speed
            lo = min(int(p), count - 2)
            at = smooth[lo] + (smooth[lo + 1] - smooth[lo]) * (p - lo)
            plan.append([(i, w, at - cam[i]) for i, w in taps(p, count - 1, slow)])
            margin = np.maximum(margin, np.max([np.abs(d) for _, _, d in plan[-1]], axis=0))
        # enlarge just enough that no turned frame shows its edge
        z_fit = max(W / (W - 2 * margin[0] - 2), H / (H - 2 * margin[1] - 2))
        frames = []
        for j, parts in enumerate(plan):
            view = scale_about(z_fit, W / 2, H / 2) @ scale_about(zoom_at(j), focus[0] * W, focus[1] * H)
            acc = np.zeros((H, W, 3), np.float32)
            for i, w, d in parts:
                acc += w * warp(src[i], turn(*d) @ view)
            frames.append((acc + 0.5).astype(np.uint8))
        del src
    else:
        frames = []
        for j, f in enumerate(read_frames(path, shot["start"], n)):
            z = zoom_at(j)
            frames.append(f if abs(z - 1.0) < 1e-6 else warp(f, scale_about(z, focus[0] * W, focus[1] * H)))

    # exposure hold: pin the mean level to where the camera's auto-exposure settled
    # (hold_exposure = that level times a trim), solving per frame for the power
    # curve that lands exactly on it
    gammas = np.ones(n)
    if shot.get("hold_exposure"):
        small = [1.0 - (1.0 - f[::8, ::8].astype(np.float32) / 255.0) ** shot.get("gain", 1.0) for f in frames]
        target = np.median([x.mean() for x in small[-n // 4:]]) * shot["hold_exposure"]
        gammas = gaussian_filter1d([gamma_for_mean(x, target) for x in small], 1.5, mode="nearest")

    for i, f in enumerate(frames):
        yield grade(f, gain=shot.get("gain", 1.0), sat=shot.get("sat", 1.0), hue_fix=shot.get("hue_fix"),
                    gamma=gammas[i])


class TextLayers:
    def __init__(self):
        self.items = []
        for kind, payload, t0, t1, fi, fo in text_table():
            # the glyphs carry their own dark halo; the shade behind them is kept light
            if kind == "title":
                layer, scrim = titles.title_card(), titles.scrim(titles.TITLE_CY, 250, 0.08)
            elif kind == "end":
                layer, scrim = titles.end_card(), titles.scrim(titles.END_CY, 170, 0.14)
            else:
                number, kanji, latin, cy = payload
                layer, scrim = titles.counter_label(number, 5, kanji, latin, cy), titles.scrim(cy, 150, 0.12)
            arr = np.asarray(layer, np.float32) / 255.0
            ys, xs = np.nonzero(arr[..., 3] > 0)
            box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
            self.items.append((arr, scrim, box, t0, t1, fi, fo))

    def active(self, t):
        return any(t0 <= t < t1 for _, _, _, t0, t1, _, _ in self.items)

    def apply(self, frame, t):
        for arr, scrim, box, t0, t1, fi, fo in self.items:
            if not (t0 <= t < t1):
                continue
            a = min(1.0, (t - t0) / fi if fi > 0 else 1.0, (t1 - t) / fo if fo > 0 else 1.0)
            a = a * a * (3 - 2 * a)
            frame *= 1.0 - scrim * a  # a soft shade behind the lettering, only while it is up
            y0, y1, x0, x1 = box
            la = arr[y0:y1, x0:x1, 3:4] * a
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - la) + arr[y0:y1, x0:x1, :3] * la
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
        cmd += ["-preset", "slow", "-crf", "18", "-maxrate", "25M", "-bufsize", "50M", "-g", "60"]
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
    code = "".join(inspect.getsource(f) for f in (read_frames, phase_shift, half_gray, camera_path, smooth_path, turn,
                                                  scale_about, warp, taps, pink_to_red, grade, gamma_for_mean,
                                                  render_shot))
    spec = {k: v for k, v in shot.items() if k not in ("label", "label_y", "bars")}  # these do not change the picture
    key = json.dumps([spec, extra, GAMMA_LIFT, SATURATION, VIGNETTE, FOCAL, st.st_size, int(st.st_mtime), code],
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
        todo.sort(key=lambda j: -j[0]["frames"])  # longest first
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
    ap.add_argument("--jobs", type=int, default=min(3, os.cpu_count() or 1), help="shots rendered in parallel")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    cache_dir = args.cache or os.path.join(os.path.dirname(here), "work", "cache")
    names = [s["name"] for s in SHOTS]
    if args.only and args.only not in names:
        sys.exit(f"no shot named {args.only!r}; shots: {', '.join(names)}")
    first = names.index(args.only) if args.only else 0
    last = first + 1 if args.only else len(SHOTS)

    # every shot but the first dissolves in over the tail of the one before it,
    # which is rendered with a handle of MIX extra frames
    handle = [MIX if i + 1 < len(SHOTS) else 0 for i in range(len(SHOTS))]
    lo = max(0, first - 1)
    frames = cached_shots([(SHOTS[i], handle[i]) for i in range(lo, last)], args.clips, cache_dir, args.jobs)

    text = None if args.no_text else TextLayers()
    enc = encoder(args.out, None if args.only else args.music, args.preview)
    k = shot_start(first)
    for idx in range(first, last):
        shot = SHOTS[idx]
        src = frames[shot["name"]]
        mix = MIX if idx > 0 else 0
        tail = frames[SHOTS[idx - 1]["name"]][SHOTS[idx - 1]["frames"]:] if mix else None
        for i in range(shot["frames"]):
            t = k / FPS
            plain = i >= mix and k < TOTAL - FADE_OUT and (text is None or not text.active(t))
            if plain:  # nothing to composite: pass the rendered frame straight through
                enc.stdin.write(src[i].tobytes())
                k += 1
                continue
            frame = src[i].astype(np.float32) / 255.0
            if i < mix:  # cross-dissolve from the previous shot, which keeps moving
                wgt = (i + 1) / (mix + 1)
                wgt = wgt * wgt * (3 - 2 * wgt)
                frame = tail[i].astype(np.float32) / 255.0 * (1 - wgt) + frame * wgt
            if text is not None:
                frame = text.apply(frame, t)
            if k >= TOTAL - FADE_OUT:  # final fade to black
                frame = frame * max(0.0, (TOTAL - 1 - k) / FADE_OUT) ** 1.3
            enc.stdin.write((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            k += 1
        print(f"  {shot['name']:11s} -> frame {k:4d}  ({k / FPS:5.2f}s)", flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("encoder failed")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
