#!/usr/bin/env python3
"""Assemble the Kyoto reel (HDR).

    python3 reel/build.py --clips <dir with the original phone clips> --out <mp4>
                          [--music <wav>] [--preview] [--only NAME] [--no-text]

The phone shoots 10-bit HLG HDR and the reel stays in it from decode to
encode (HEVC Main 10, BT.2020, HLG), the same format Instagram's own editor
exports.  Every frame goes through one pipeline: decode -> 2x pans with
matched motion blur -> stabilise / push-in -> exposure hold -> titles ->
encode.  The cut is locked to the score: 150 BPM, one beat = 12 frames, and
every picture cut lands on beat 1 or 3 of a bar (every 0.8 s).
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

W, H, FPS = 1080, 1920, 30
B = 12  # frames per beat

# --------------------------------------------------------------------- edit
# start: seconds into the source clip.  speed 2 = every second source frame,
# with motion blur matched to the measured camera move.
# zoom: (from, to) push-in about `focus` (fractions of the frame).
SHOTS = [
    # bars 1-2  hook: four cuts, one every two beats, under the title
    dict(name="hook_roof", clip="20261128_120249", start=1.60, frames=2 * B,
         zoom=(1.05, 1.12), focus=(0.62, 0.22)),
    dict(name="hook_reveal", clip="20261127_135620", start=4.30, speed=2, frames=2 * B),
    dict(name="hook_koi", clip="20261128_094258", start=1.00, frames=2 * B,
         zoom=(1.03, 1.09), focus=(0.50, 0.66)),
    dict(name="hook_garden", clip="20261128_094225", start=6.00, speed=2, frames=2 * B),
    # bars 3-4  1 Daigo-ji
    dict(name="daigo_pan", clip="20261127_142737", start=4.40, speed=2, frames=4 * B),
    dict(name="daigo_sun", clip="20261127_133641", start=2.40, speed=2, frames=4 * B),
    # bars 5-6  2 Eikando
    dict(name="eikan_moss", clip="20261128_112904", start=1.00, frames=2 * B,
         zoom=(1.02, 1.07), focus=(0.62, 0.36)),
    dict(name="eikan_pan", clip="20261128_114642", start=4.00, speed=2, frames=4 * B),
    dict(name="eikan_bridge", clip="20261128_115033", start=2.40, frames=2 * B,
         zoom=(1.02, 1.08), focus=(0.40, 0.36)),
    # bars 7-8  3 Rurikoin: the gold window, then the pan settling on the pink one
    dict(name="ruri_gold", clip="20261128_092625", start=0.50, frames=4 * B,
         zoom=(1.10, 1.10), focus=(0.50, 0.22)),
    dict(name="ruri_pink", clip="20261128_092625", start=8.40, speed=2, frames=4 * B,
         zoom=(1.10, 1.10), focus=(0.50, 0.22)),
    # bars 9-10  4 Tofuku-ji: focus pulls from the leaves to Tsuten-kyo on the beat
    dict(name="tofuku", clip="20261129_115701", start=3.40, frames=4 * B,
         stab=8, hold_exposure=1.30, hold_strength=0.6),
    dict(name="gate", clip="20261129_114532", start=0.90, frames=4 * B,
         zoom=(1.00, 1.06), focus=(0.50, 0.42)),
    # bars 11-13  5 Kinkaku-ji: the arrival
    dict(name="kinkaku", clip="20261128_153619", start=0.30, frames=12 * B,
         zoom=(1.00, 1.10), focus=(0.52, 0.30), hold_exposure=1.0, flash=True),
]

# (kind, payload, in_s, out_s, fade_in_s, fade_out_s)
TEXT = [
    ("title", None, 0.0, 3.15, 0.0, 0.35),
    ("place", (1, "Daigo-ji", "醍醐寺"), 3.25, 6.38, 0.22, 0.22),
    ("place", (2, "Eikando", "永観堂"), 6.45, 9.58, 0.22, 0.22),
    ("place", (3, "Rurikoin", "瑠璃光院"), 9.65, 12.78, 0.22, 0.22),
    ("place", (4, "Tofuku-ji", "東福寺"), 12.85, 15.98, 0.22, 0.22),
    ("place", (5, "Kinkaku-ji", "金閣寺"), 16.10, 99.0, 0.30, 0.30),
]
PLACES = 5

VIGNETTE = 0.07     # corner darkening, in HLG signal
SHUTTER = 1.3       # motion-blur length on 2x pans, in source-frame displacements
TEXT_WHITE = 0.95   # HLG signal for white type: bright, just under peak
# soft dark band behind the type so it holds against HDR highlights: (centre y, sigma, strength)
SCRIM = {"title": (655, 250, 0.34), "place": (1338, 160, 0.38)}
FLASH_WHITE = 0.80  # the bloom on the Kinkaku-ji cut stops well short of peak

DECODE = "zscale=min=2020_ncl:rin=limited:m=gbr:r=full,format=gbrp16le"
ENCODE = "zscale=min=gbr:rin=full:m=2020_ncl:r=limited,format=yuv420p10le"
TONEMAP = ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
           "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,eq=gamma=1.06:saturation=1.03")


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


# ------------------------------------------------------------------ helpers
def source(clips_dir, clip):
    hits = sorted(glob.glob(os.path.join(clips_dir, f"*{clip}*.mp4")))
    if not hits:
        sys.exit(f"no source clip matching {clip} in {clips_dir}")
    return hits[0]


def read_frames(path, start, count):
    """Yield uint16 RGB frames, still HLG-encoded BT.2020."""
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", path, "-frames:v", str(count),
           "-fps_mode", "passthrough", "-vf", DECODE, "-f", "rawvideo", "-pix_fmt", "gbrp16le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = W * H * 6
    for _ in range(count):
        buf = proc.stdout.read(size)
        if len(buf) < size:
            raise RuntimeError(f"{path}: ran out of frames")
        g, b, r = np.frombuffer(buf, np.uint16).reshape(3, H, W)
        yield np.dstack((r, g, b))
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


def hanning2d(shape):
    return np.outer(np.hanning(shape[0]), np.hanning(shape[1])).astype(np.float32)


def affine(frame, zoom, focus, shift=(0.0, 0.0)):
    if abs(zoom - 1.0) < 1e-6 and abs(shift[0]) < 1e-3 and abs(shift[1]) < 1e-3:
        return frame
    fx, fy = focus[0] * W, focus[1] * H
    m = np.array([[zoom, 0, fx - zoom * fx + shift[0]], [0, zoom, fy - zoom * fy + shift[1]]], np.float32)
    return cv2.warpAffine(frame, m, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
VIG = ((1.0 - VIGNETTE * np.clip(_r, 0, 1) ** 2.2) / 65535.0)[..., None].astype(np.float32)
del yy, xx, _r


def render_shot(shot, clips_dir):
    """Yield float frames (H, W, 3), HLG signal 0..1, for one shot."""
    n = shot["frames"]
    speed = shot.get("speed", 1)
    src = read_frames(source(clips_dir, shot["clip"]), shot["start"], n * speed)
    if speed == 1:
        frames = [next(src) for _ in range(n)]
    else:
        # Sped-up pans: keep every `speed`-th frame and give it the motion blur
        # a slower shutter would have recorded.  The camera move is measured
        # between neighbouring source frames, so the blur follows the pan and
        # eases off as it settles (averaging frames instead leaves a ghost).
        frames, move, win = [], [], None
        for _ in range(n):
            group = [next(src) for _ in range(speed)]
            ga, gb = small_gray(group[0]), small_gray(group[1])
            win = hanning2d(ga.shape) if win is None else win
            move.append(phase_shift(ga, gb, win))
            frames.append(group[0])
        move = gaussian_filter1d(np.abs(np.array(move)) * 4, 2, axis=0, mode="nearest") * SHUTTER * speed / 2
        for i in range(n):
            kx, ky = int(round(move[i, 0])), int(round(move[i, 1]))
            if kx >= 2 or ky >= 2:
                frames[i] = cv2.blur(frames[i], (max(1, kx), max(1, ky)), borderType=cv2.BORDER_REPLICATE)

    # stabilisation: follow a smoothed version of the measured camera path
    shifts = np.zeros((n, 2))
    z_stab = 1.0
    if shot.get("stab"):
        g = [small_gray(f) for f in frames]
        win = hanning2d(g[0].shape)
        step = np.array([(0.0, 0.0)] + [phase_shift(g[i], g[i + 1], win) for i in range(n - 1)]) * 4
        cam = np.cumsum(step, axis=0)
        shifts = gaussian_filter1d(cam, shot["stab"], axis=0, mode="nearest") - cam
        margin = np.abs(shifts).max(axis=0)
        z_stab = max(1.0, W / (W - 2 * margin[0] - 2), H / (H - 2 * margin[1] - 2))

    # exposure hold: pin the mean level to where the camera's auto-exposure settled
    gains = np.ones(n)
    if shot.get("hold_exposure"):
        samples = [f[::8, ::8] for f in frames]
        level = np.array([s.mean() / 65535.0 for s in samples])
        target = np.median(level[-n // 4:]) * shot["hold_exposure"]
        k = shot.get("hold_strength", 1.0)  # below 1, some of the original change is kept
        goals = level + k * (target - level)
        gains = gaussian_filter1d(np.array([solve_gain(s, g) for s, g in zip(samples, goals)]), 1.5, mode="nearest")

    z0, z1 = shot.get("zoom", (1.0, 1.0))
    focus = (0.5, 0.5) if shot.get("stab") else shot.get("focus", (0.5, 0.5))
    for i, f in enumerate(frames):
        u = i / max(1, n - 1)
        z = (z0 + (z1 - z0) * u) * z_stab
        if abs(gains[i] - 1.0) > 0.004:
            f = gain_lut(gains[i])[f]
        f = affine(f, z, focus, tuple(shifts[i]))
        yield f.astype(np.float32) * VIG


class TextLayers:
    def __init__(self):
        self.items = []
        for kind, payload, t0, t1, fi, fo in TEXT:
            layer = titles.title_card() if kind == "title" else titles.place_label(*payload, total=PLACES)
            arr = np.asarray(layer, np.float32) / 255.0
            ys, xs = np.nonzero(arr[..., 3] > 0)
            box = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
            cy, sigma, strength = SCRIM[kind]
            y = np.arange(H, dtype=np.float32)
            scrim = (strength * np.exp(-((y - cy) ** 2) / (2 * sigma ** 2)))[:, None, None]
            self.items.append((arr, box, scrim, t0, t1, fi, fo))

    def apply(self, frame, t):
        for arr, (y0, y1, x0, x1), scrim, t0, t1, fi, fo in self.items:
            if not (t0 <= t < t1):
                continue
            a = min(1.0, (t - t0) / fi if fi else 1.0, (t1 - t) / fo if fo else 1.0)
            a = a * a * (3 - 2 * a)
            frame *= 1.0 - scrim * a
            la = arr[y0:y1, x0:x1, 3:4] * a
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - la) + arr[y0:y1, x0:x1, :3] * (TEXT_WHITE * la)
        return frame


def encoder(out_path, music, preview):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if music:
        cmd += ["-i", music]
    if preview:  # quick SDR proxy at half size
        cmd += ["-vf", ENCODE + "," + "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc,"
                + TONEMAP + ",scale=540:960:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-vf", ENCODE, "-c:v", "libx265", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p10le",
                "-tag:v", "hvc1", "-x265-params",
                "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:"
                "repeat-headers=1:keyint=60:vbv-maxrate=16000:vbv-bufsize=32000:log-level=error",
                "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
                "-color_range", "tv"]
    if music:
        cmd += ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest"]
    cmd += ["-movflags", "+faststart", out_path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True, help="directory with the original HDR phone clips")
    ap.add_argument("--music", help="soundtrack wav (omit for a silent master)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", action="store_true", help="fast half-size SDR proxy")
    ap.add_argument("--only", help="render a single shot by name")
    ap.add_argument("--no-text", action="store_true")
    args = ap.parse_args()

    names = [s["name"] for s in SHOTS]
    shots = [s for s in SHOTS if not args.only or s["name"] == args.only]
    text = None if args.no_text else TextLayers()
    enc = encoder(args.out, None if args.only else args.music, args.preview)

    k = sum(s["frames"] for s in SHOTS[: names.index(args.only)]) if args.only else 0
    for shot in shots:
        for i, frame in enumerate(render_shot(shot, args.clips)):
            if shot.get("flash") and i < 8:  # bloom of light on the downbeat
                wgt = 0.8 * (1 - i / 8) ** 2
                frame = frame + (FLASH_WHITE - frame) * wgt
            if text is not None:
                frame = text.apply(frame, k / FPS)
            enc.stdin.write((np.clip(frame, 0, 1) * 65535 + 0.5).astype(np.uint16).tobytes())
            k += 1
        print(f"  {shot['name']:13s} -> frame {k:4d}  ({k / FPS:5.2f}s)", flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("encoder failed")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
