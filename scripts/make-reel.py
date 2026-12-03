#!/usr/bin/env python3
"""Builds the README highlight reel from footage Screen Playground rendered and app screenshots.

    python3 scripts/make-reel.py <assets-dir> <out.mp4>

<assets-dir>: icon.png, raw.mp4 (the plain recording), styled.mp4 (the same recording after
Screen Playground), shots/*.png (editor states captured from the app: e1-default … e8-export),
walls/*.png, editor.png, crop.png. Needs Pillow, numpy and ffmpeg.
"""
import glob
import math
import os
import random
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1600, 900, 30
FONT = "/System/Library/Fonts/SFNS.ttf"
MONO = "/System/Library/Fonts/SFNSMono.ttf"
XFADE = 0.35
WHITE = (255, 255, 255)
CONFETTI = [(167, 139, 250), (244, 114, 182), (251, 191, 36), (52, 211, 153), (56, 189, 248), (251, 146, 60)]

_fonts = {}


def font(size, weight="Bold", path=FONT):
    key = (size, weight, path)
    if key not in _fonts:
        f = ImageFont.truetype(path, size)
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
        _fonts[key] = f
    return _fonts[key]


def clamp(v, a=0.0, b=1.0):
    return min(max(v, a), b)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def spring(t, k=7.0, w=11.0):
    """0 → 1 with a little overshoot (an Apple-style spring)."""
    if t <= 0:
        return 0.0
    return 1 - math.exp(-k * t) * math.cos(w * t)


# ---- Background: a slowly drifting aurora on deep navy -----------------------------------------

BLOBS = [((79, 70, 229), 0.25, 0.3, 0.55), ((236, 72, 153), 0.78, 0.25, 0.45), ((34, 211, 238), 0.7, 0.85, 0.5),
         ((168, 85, 247), 0.2, 0.85, 0.45), ((251, 146, 60), 0.5, 0.55, 0.28)]


def aurora(t):
    sw, sh = 160, 90
    img = Image.new("RGB", (sw, sh), (10, 8, 32))
    for k, (c, x, y, r) in enumerate(BLOBS):
        cx = (x + 0.08 * math.sin(t * 0.35 + k * 1.7)) * sw
        cy = (y + 0.08 * math.cos(t * 0.3 + k * 2.3)) * sh
        rr = r * sw * (1 + 0.08 * math.sin(t * 0.5 + k))
        layer = Image.new("RGB", (sw, sh), (0, 0, 0))
        ImageDraw.Draw(layer).ellipse((cx - rr, cy - rr * 0.8, cx + rr, cy + rr * 0.8), fill=c)
        layer = layer.filter(ImageFilter.GaussianBlur(16))
        img = ImageChops.add(img, ImageChops.multiply(layer, Image.new("RGB", (sw, sh), (92, 92, 92))))
    return img.resize((W, H), Image.BICUBIC).convert("RGBA")


# ---- Drawing helpers ------------------------------------------------------------------------------

def gradient_fill(size, colors=((255, 168, 214), (255, 224, 150), (150, 232, 255))):
    w, h = size
    g = Image.new("RGB", (w, 1))
    for x in range(w):
        t = x / max(w - 1, 1) * (len(colors) - 1)
        i = min(int(t), len(colors) - 2)
        f = t - i
        g.putpixel((x, 0), tuple(int(colors[i][j] + (colors[i + 1][j] - colors[i][j]) * f) for j in range(3)))
    return g.resize((w, h))


def text_image(s, size, weight="Bold", fill=WHITE, gradient=False, path=FONT):
    f = font(size, weight, path)
    box = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), s, font=f)
    w, h = box[2] - box[0] + 8, box[3] - box[1] + 12
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((4 - box[0], 4 - box[1]), s, font=f, fill=255)
    if gradient:
        img = gradient_fill((w, h)).convert("RGBA")
    else:
        img = Image.new("RGBA", (w, h), fill + (255,))
    img.putalpha(mask)
    # A soft shadow keeps text readable on any part of the aurora.
    pad = max(size // 3, 8)
    out = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    sh = Image.new("L", out.size, 0)
    sh.paste(mask.point(lambda v: int(v * 0.55)), (pad, pad + max(size // 18, 2)))
    sh = sh.filter(ImageFilter.GaussianBlur(max(size // 7, 3)))
    out.paste(Image.new("RGBA", out.size, (16, 8, 48, 255)), (0, 0), sh)
    out.alpha_composite(img, (pad, pad))
    return out


def place(canvas, img, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if abs(scale - 1) > 0.002:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BICUBIC)
    if alpha < 0.999:
        img = img.copy()
        img.putalpha(img.split()[3].point(lambda v: int(v * alpha)))
    canvas.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def rounded(img, radius):
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius, fill=255)
    img.putalpha(ImageChops.multiply(img.split()[3], mask))
    return img


def with_shadow(img, blur=34, offset=22, opacity=150):
    pad = blur * 2 + offset
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("L", out.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + offset, pad + img.width, pad + img.height + offset), 24, fill=opacity)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    out.paste(Image.new("RGBA", out.size, (0, 0, 20, 255)), (0, 0), sh)
    out.alpha_composite(img, (pad, pad))
    return out


def perspective(img, tilt):
    """Fake a 3D turn around the vertical axis: tilt > 0 pushes the right edge back."""
    if abs(tilt) < 0.003:
        return img
    w, h = img.size
    k = tilt * 0.35
    sh = h * k / 2
    if tilt > 0:
        dst = [(0, 0), (w * (1 - k * 0.4), sh), (w * (1 - k * 0.4), h - sh), (0, h)]
    else:
        dst = [(w * k * 0.4, -sh * 0 + sh), (w, 0), (w, h), (w * k * 0.4, h - sh)]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    coeffs = find_coeffs(dst, src)
    return img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)


def find_coeffs(pa, pb):
    import numpy as np
    matrix = []
    for p1, p2 in zip(pa, pb):
        matrix.append([p1[0], p1[1], 1, 0, 0, 0, -p2[0] * p1[0], -p2[0] * p1[1]])
        matrix.append([0, 0, 0, p1[0], p1[1], 1, -p2[1] * p1[0], -p2[1] * p1[1]])
    A = np.array(matrix, dtype=float)
    B = np.array(pb, dtype=float).reshape(8)
    return np.linalg.solve(A, B).tolist()


def confetti(canvas, age, origin, count=160, life=2.4, spread=(-2.6, -0.55), power=(500, 1150), seed=3):
    if age < 0 or age > life:
        return
    rng = random.Random(seed)
    d = ImageDraw.Draw(canvas, "RGBA")
    fade = 1 - clamp((age - life * 0.65) / (life * 0.35))
    for _ in range(count):
        ang = rng.uniform(*spread)
        sp = rng.uniform(*power)
        x = origin[0] + math.cos(ang) * sp * age
        y = origin[1] + math.sin(ang) * sp * age + 0.5 * 980 * age * age
        size = rng.uniform(5, 11)
        spin = rng.uniform(5, 14) * age + rng.uniform(0, 6)
        hw, hh = size, size * abs(math.cos(spin)) * 0.55 + 1
        rot = spin * 0.6
        pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        poly = [(x + px * math.cos(rot) - py * math.sin(rot), y + px * math.sin(rot) + py * math.cos(rot)) for px, py in pts]
        d.polygon(poly, fill=rng.choice(CONFETTI) + (int(255 * fade),))


def headline(canvas, s, t, y=74, start=0.15, size=50):
    """A headline that springs up into place."""
    a = ease_out((t - start) / 0.35)
    if a <= 0:
        return
    img = text_image(s, size, "Bold")
    place(canvas, img, W / 2, y + (1 - spring(t - start)) * 26, 1.0, a)


def chip(s, bg=(255, 255, 255, 36), fg=WHITE, size=22):
    f = font(size, "Semibold")
    tw = ImageDraw.Draw(Image.new("L", (1, 1))).textlength(s, font=f)
    img = Image.new("RGBA", (int(tw + 40), size + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, img.width - 1, img.height - 1), img.height // 2, fill=bg)
    d.text((img.width / 2, img.height / 2), s, font=f, fill=fg, anchor="mm")
    return img


# ---- Footage --------------------------------------------------------------------------------------

def extract(video, folder, width):
    os.makedirs(folder, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"fps={FPS},scale={width}:-2:flags=lanczos",
                    "-q:v", "2", f"{folder}/%05d.jpg"], check=True)
    return sorted(glob.glob(f"{folder}/*.jpg"))


# ---- Scenes ---------------------------------------------------------------------------------------

def scene_title(t, icon):
    c = aurora(t)
    place(c, icon, W / 2, 250, 0.3 + 0.7 * spring(t, 6, 10), ease_out(t / 0.3))
    l1 = text_image("Record your screen.", 92, "Heavy")
    l2 = text_image("Edit it beautifully.", 92, "Heavy", gradient=True)
    place(c, l1, W / 2, 430 + (1 - spring(t - 0.3)) * 40, 1.0, ease_out((t - 0.3) / 0.3))
    place(c, l2, W / 2, 540 + (1 - spring(t - 0.6)) * 40, 1.0, ease_out((t - 0.6) / 0.3))
    place(c, text_image("Free for Mac  ·  No editing skills needed", 30, "Medium", (220, 220, 245)),
          W / 2, 650, 1.0, ease_out((t - 1.2) / 0.4))
    return c


def scene_before_after(t, raw, styled, total):
    c = aurora(t + 3)
    i = min(int(t * FPS), len(raw) - 1, len(styled) - 1)
    win_w = 1240 if t < 6 else 1240 + int(120 * ease_in_out((t - 6) / 1.2))
    a = Image.open(raw[i]).convert("RGBA")
    b = Image.open(styled[i]).convert("RGBA")
    if a.width != win_w:
        a = a.resize((win_w, int(a.height * win_w / a.width)), Image.BICUBIC)
        b = b.resize(a.size, Image.BICUBIC)
    wipe_start, wipe_len = 1.9, 0.9
    p = ease_in_out((t - wipe_start) / wipe_len)
    frame = a.copy()
    if p > 0:
        cut = int(frame.width * p * 1.15)
        mask = Image.new("L", frame.size, 0)
        ImageDraw.Draw(mask).polygon([(0, 0), (cut, 0), (cut - frame.height * 0.15, frame.height), (0, frame.height)], fill=255)
        frame.paste(b, (0, 0), mask)
        if p < 1:  # the glowing wipe edge
            glow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gd.line([(cut, 0), (cut - frame.height * 0.15, frame.height)], fill=(255, 255, 255, 255), width=6)
            glow = glow.filter(ImageFilter.GaussianBlur(6))
            gd = ImageDraw.Draw(glow)
            gd.line([(cut, 0), (cut - frame.height * 0.15, frame.height)], fill=(255, 255, 255, 255), width=3)
            frame.alpha_composite(glow)
    win = with_shadow(rounded(frame, 22))
    cy = 500 + (1 - spring(t, 6, 9)) * 60
    place(c, win, W / 2, cy, 1.0, ease_out(t / 0.35))
    if t < wipe_start + 0.3:
        place(c, chip("Your raw recording"), W / 2, 96, 1.0, ease_out(t / 0.3) * (1 - ease_out((t - wipe_start) / 0.3)))
    else:
        phase = t - wipe_start - 0.3
        words = "Smooth zooms. A cursor that glides." if t < 8.2 else "Captions. And a little celebration."
        start = 0.0 if t < 8.2 else 8.2 - wipe_start - 0.3
        headline(c, words, phase, y=78, start=start, size=48)
    return c


def scene_result(t, styled, start):
    c = aurora(t + 7)
    i = min(int((start + t) * FPS), len(styled) - 1)
    fr = Image.open(styled[i]).convert("RGBA")
    fr = fr.resize((1360, int(fr.height * 1360 / fr.width)), Image.BICUBIC)
    place(c, with_shadow(rounded(fr, 22)), W / 2, 515 + (1 - spring(t, 6, 9)) * 40, 0.96 + 0.04 * ease_out(t / 0.6), ease_out(t / 0.3))
    headline(c, "The result: a video people actually watch.", t, y=58, size=46)
    return c


def scene_looks(t, walls):
    c = aurora(t + 9)
    per = 0.62
    k = min(int(t / per), len(walls) - 1)
    local = t - k * per
    img = walls[k]
    punch = 1.06 - 0.06 * ease_out(local / 0.25)
    place(c, img, W / 2, 500, punch, 1.0)
    if local < 0.07 and k > 0:  # a quick flash on each cut
        flash = Image.new("RGBA", (W, H), (255, 255, 255, int(110 * (1 - local / 0.07))))
        c.alpha_composite(flash)
    headline(c, "Make it yours, in one click.", t, y=78)
    return c


def scene_screenshot(t, shot, words, tilt_from):
    c = aurora(t + 14)
    tilt = tilt_from * (1 - ease_out(t / 1.4))
    img = perspective(shot, tilt)
    place(c, img, W / 2, 505 + (1 - spring(t, 6, 9)) * 50, 0.94 + 0.06 * ease_out(t / 1.8), ease_out(t / 0.3))
    headline(c, words, t, y=70)
    return c


def scene_agent(t, result):
    c = aurora(t + 20)
    headline(c, "Or just ask your AI agent.", t, y=70)
    term = Image.new("RGBA", (660, 470), (0, 0, 0, 0))
    d = ImageDraw.Draw(term)
    d.rounded_rectangle((0, 0, 659, 469), 26, fill=(17, 17, 27, 245))
    for k, col in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((24 + k * 26, 22, 40 + k * 26, 38), fill=col)
    mono = font(25, "Regular", MONO)
    prompt = "demo creating a project, 15s"
    typed = prompt[: int(len(prompt) * clamp((t - 0.4) / 1.3))]
    lines = [("› " + typed + ("▌" if t < 1.9 and int(t * 3) % 2 == 0 else ""), (236, 236, 245))]
    if t > 2.0:
        lines += [("", None), ("$ pgctl run demo.json", (167, 139, 250))]
    if t > 2.5:
        lines.append(("  recording · clicking · typing…", (150, 150, 170)))
    if t > 3.1:
        lines.append(("  ✓ zoomed, captioned, exported", (110, 231, 183)))
    for k, (s, col) in enumerate(lines):
        if s:
            d.text((32, 74 + k * 46), s, font=mono, fill=col)
    place(c, with_shadow(term, 30, 18, 160), 470, 505, 1.0, ease_out(t / 0.3))
    pop = spring(t - 3.0, 6, 10)
    if t > 3.0:
        place(c, with_shadow(rounded(result, 18), 30, 18, 160), 1130, 505, 0.6 + 0.4 * pop, ease_out((t - 3.0) / 0.2))
    return c


def scene_end(t, icon):
    c = aurora(t + 30)
    confetti(c, t - 0.35, (W * 0.25, H + 20), seed=3, spread=(-1.95, -0.9))
    confetti(c, t - 0.35, (W * 0.75, H + 20), seed=5, spread=(-2.25, -1.2))
    place(c, icon, W / 2, 270, 0.3 + 0.7 * spring(t, 6, 10), ease_out(t / 0.3))
    place(c, text_image("Screen Playground", 96, "Heavy", gradient=True), W / 2, 450 + (1 - spring(t - 0.2)) * 40,
          1.0, ease_out((t - 0.2) / 0.3))
    place(c, text_image("Free for Mac  ·  No account  ·  Your videos stay on your Mac", 30, "Medium", (225, 225, 245)),
          W / 2, 555, 1.0, ease_out((t - 0.6) / 0.4))
    place(c, chip("github.com/davidfromkansas/screen-playground", (255, 255, 255, 235), (40, 32, 120), 26),
          W / 2, 660, 0.9 + 0.1 * spring(t - 1.0), ease_out((t - 1.0) / 0.3))
    return c


# ---- The editor flow: real editor states, a gliding cursor and a virtual camera -------------------

# Points in the editor captures (2880 × 1782 px: a 1440 × 891 pt window at 2×).
EW, EH = 2880, 1782
SPOT = {
    "start": (1500, 900), "ocean": (2531, 644), "candy": (2765, 644),
    "zoomlane": (515, 1552), "captionlane": (560, 1692), "ruler54": (1209, 1346), "scissors": (738, 1224),
    "midclip": (1649, 1458), "pill2x": (2563, 493), "play": (1040, 1224),
    "crop": (652, 122), "done169": (2088, 1224), "export": (2736, 122), "exportfile": (1721, 1256),
}
PREVIEW = (306, 191, 1714, 965)          # x, y, w, h of the preview in the capture
TIMELINE_X = (72, 2808)                  # timeline start → end
PLAYHEAD_Y = (1314, 1728)
PLAY_LENGTH = 10.9                       # the edited video's length (middle clip at 2×)
EDIT_LEN = 29.0

# (time, state, cursor target, click?) — a click switches to `state` 0.08 s later.
BEATS = [
    (0.0, "e1-default", "start", False),
    (2.1, "e2-ocean", "ocean", True),
    (3.5, "e3-candy", "candy", True),
    (5.5, "e4-zoom", "zoomlane", True),
    (8.0, "e5-caption", "captionlane", True),
    (9.9, "k1-playhead", "ruler54", True),
    (10.9, "k2-split1", "scissors", True),
    (12.0, "k3-split2", "scissors", True),
    (13.4, "k4-select", "midclip", True),
    (14.9, "k5-fast", "pill2x", True),
    (16.6, "e6-play", "play", True),
    (21.6, "e7-crop", "crop", True),
    (23.8, "k5-fast", "done169", True),
    (25.1, "e8-export", "export", True),
    (26.5, "e8-export", "exportfile", True),
]
HEADLINES = [(0.0, "Your recording opens in the editor."), (1.6, "Pick a background."),
             (4.9, "Add a zoom with one click."), (7.4, "Add captions."),
             (9.3, "Split it into clips."), (13.0, "Edit any clip: speed it up, slow it down."),
             (16.1, "Watch it play back — polished."), (21.1, "Crop by dragging."), (24.6, "Export and share.")]
# Camera keyframes: (time, zoom, focus x, focus y) in capture pixels.
CAMERA = [(0.0, 1.0, EW / 2, EH / 2), (1.4, 1.22, 1900, 760), (4.2, 1.22, 1900, 760), (5.0, 1.5, 1000, 1350),
          (6.2, 1.5, 1000, 1350), (6.9, 1.5, 1000, 1400), (9.2, 1.45, 1100, 1350), (12.6, 1.45, 1300, 1350),
          (13.2, 1.18, 1900, 1050), (15.8, 1.18, 1900, 1050), (16.6, 1.3, 1200, 900), (17.0, 1.45, 1160, 680),
          (20.8, 1.45, 1160, 680), (21.4, 1.0, EW / 2, EH / 2), (24.6, 1.0, EW / 2, EH / 2), (25.4, 1.55, 1440, 880),
          (29.0, 1.62, 1440, 900)]
PLAY_FROM, PLAY_TO = 16.68, 21.5


def keyframes(t, keys):
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t <= b[0]:
            u = ease_in_out((t - a[0]) / max(b[0] - a[0], 1e-6))
            return tuple(a[i] + (b[i] - a[i]) * u for i in range(1, len(a)))
    return tuple(keys[-1][1:])


def cursor_art(scale=2.0):
    s = scale
    pts = [(0, 0), (0, 17), (4.2, 13.2), (7.2, 20), (9.8, 18.9), (6.9, 12.3), (12.2, 12.3)]
    img = Image.new("RGBA", (int(30 * s * 1.6), int(30 * s * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    off = 6 * s
    poly = [(off + x * s * 1.6, off + y * s * 1.6) for x, y in pts]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + 2 * s, y + 3 * s) for x, y in poly], fill=(0, 0, 0, 110))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * s)))
    d = ImageDraw.Draw(img)
    d.polygon(poly, fill=(255, 255, 255, 255))
    inner = [(off + x * s * 1.6 * 0.86 + 2.2 * s, off + y * s * 1.6 * 0.86 + 3.6 * s) for x, y in pts]
    d.polygon(inner, fill=(12, 12, 16, 255))
    return img, (off, off)


def cursor_pos(t):
    """Glide between targets: arrive 0.12 s before each click, linger, then head to the next."""
    prev = SPOT["start"]
    for k, (bt, _, target, click) in enumerate(BEATS):
        dest = SPOT[target]
        start = BEATS[k - 1][0] + 0.25 if k else 0.0
        arrive = bt - 0.12 if click else bt
        if t <= arrive:
            if t <= start:
                return prev
            u = ease_in_out((t - start) / max(arrive - start, 1e-6))
            bow = math.sin(math.pi * u) * 0.08
            dx, dy = dest[0] - prev[0], dest[1] - prev[1]
            return (prev[0] + dx * u - dy * bow, prev[1] + dy * u + dx * bow)
        prev = dest
    return prev


def state_at(t):
    current, previous, switched = BEATS[0][1], None, -9.0
    for bt, state, _, click in BEATS:
        at = bt + (0.08 if click else 0)
        if t >= at and state != current:
            previous, current, switched = current, state, at
    return current, previous, switched


class EditorScene:
    def __init__(self, shots, styled_frames):
        self.shots = {}
        for name in {b[1] for b in BEATS}:
            img = Image.open(os.path.join(shots, name + ".png")).convert("RGBA")
            self.shots[name] = img.resize((EW, EH), Image.LANCZOS) if img.size != (EW, EH) else img
        self.styled = styled_frames
        self.cursor, self.hot = cursor_art(2.0)

    def frame(self, t):
        cur, prev, at = state_at(t)
        base = self.shots[cur].copy()
        if prev and t - at < 0.22:
            base = Image.blend(self.shots[prev], base, ease_out((t - at) / 0.22))
        play_from, play_to = PLAY_FROM, PLAY_TO
        if cur == "e6-play" and play_from <= t <= play_to:
            i = min(int((t - play_from) * FPS), len(self.styled) - 1)
            fr = Image.open(self.styled[i]).convert("RGBA").resize((PREVIEW[2], PREVIEW[3]), Image.BICUBIC)
            base.alpha_composite(rounded(fr, 24), (PREVIEW[0], PREVIEW[1]))
            d = ImageDraw.Draw(base)
            px = TIMELINE_X[0] + (TIMELINE_X[1] - TIMELINE_X[0]) * ((t - play_from) / PLAY_LENGTH)
            d.line([(px, PLAYHEAD_Y[0]), (px, PLAYHEAD_Y[1])], fill=(91, 91, 246, 255), width=4)
            d.ellipse((px - 13, PLAYHEAD_Y[0] - 13, px + 13, PLAYHEAD_Y[0] + 13), fill=(91, 91, 246, 255))
        if cur == "e8-export" and t >= BEATS[-1][0] + 0.1:  # rendering → done, inside the sheet
            p = clamp((t - BEATS[-1][0] - 0.1) / 1.1)
            d = ImageDraw.Draw(base)
            box = (975, 1212, 1905, 1300)
            if p < 1:
                d.rounded_rectangle(box, 30, fill=(255, 255, 255, 250))
                d.rounded_rectangle((box[0] + 30, box[1] + 30, box[2] - 30, box[1] + 42), 6, fill=(230, 230, 240, 255))
                d.rounded_rectangle((box[0] + 30, box[1] + 30, box[0] + 30 + (box[2] - box[0] - 60) * p, box[1] + 42), 6,
                                    fill=(91, 91, 246, 255))
            else:
                d.rounded_rectangle(box, 30, fill=(236, 250, 241, 255))
                d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), "✓  Exported “Orbit demo.mp4”",
                       font=font(30, "Semibold"), fill=(22, 120, 60, 255), anchor="mm")
        # Click ripples.
        for bt, _, target, click in BEATS:
            age = t - bt
            if click and 0 <= age <= 0.45:
                cx, cy = SPOT[target]
                r = 18 + 70 * ease_out(age / 0.45)
                ring = Image.new("RGBA", (int(r * 2 + 12), int(r * 2 + 12)), (0, 0, 0, 0))
                ImageDraw.Draw(ring).ellipse((6, 6, 6 + r * 2, 6 + r * 2), outline=(91, 91, 246, int(220 * (1 - age / 0.45))),
                                             width=7)
                base.alpha_composite(ring, (int(cx - r - 6), int(cy - r - 6)))
        cx, cy = cursor_pos(t)
        press = any(click and 0 <= t - bt <= 0.12 for bt, _, _, click in BEATS)
        cur_img = self.cursor if not press else self.cursor.resize((int(self.cursor.width * 0.9),
                                                                      int(self.cursor.height * 0.9)))
        base.alpha_composite(cur_img, (int(cx - self.hot[0]), int(cy - self.hot[1])))
        return base

    def render(self, t):
        c = aurora(t + 2)
        z, fx, fy = keyframes(t, CAMERA)
        win = rounded(self.frame(t), 40)
        # Fit the window into the stage below the headline, then apply the camera.
        fit_w, fit_h = 1480, 800
        base_scale = min(fit_w / EW, fit_h / EH)
        scale = base_scale * z
        vw, vh = EW * scale, EH * scale
        cx, cy = W / 2, 510
        left = cx - fx * scale
        top = cy - fy * scale
        # Keep the window from drifting off-stage when zoomed out.
        if z <= 1.001:
            left, top = cx - vw / 2, cy - vh / 2
        crop_box = (max(0, -left / scale), max(0, (110 - top) / scale), min(EW, (W - left) / scale), min(EH, (H - top) / scale))
        part = win.crop(tuple(int(v) for v in crop_box))
        part = part.resize((max(1, int(part.width * scale)), max(1, int(part.height * scale))), Image.BICUBIC)
        dest = (int(left + crop_box[0] * scale), int(top + crop_box[1] * scale))
        if z <= 1.001:
            shadow = Image.new("L", (W, H), 0)
            ImageDraw.Draw(shadow).rounded_rectangle((dest[0], dest[1] + 18, dest[0] + part.width, dest[1] + part.height + 18),
                                                     24, fill=150)
            c.paste(Image.new("RGBA", (W, H), (0, 0, 20, 255)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(28)))
        c.alpha_composite(part, dest)
        # Headline strip.
        cur = [h for h in HEADLINES if h[0] <= t][-1]
        headline(c, cur[1], t - cur[0], y=58, size=46)
        return c


# ---- Assembly -------------------------------------------------------------------------------------

def render(folder, seconds, fn):
    os.makedirs(folder, exist_ok=True)
    n = int(seconds * FPS)
    for i in range(n):
        fn(i / FPS).convert("RGB").save(f"{folder}/{i:05d}.jpg", quality=93)
    out = os.path.join(folder, "clip.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{folder}/%05d.jpg", "-c:v", "libx264",
                    "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", out], check=True)
    return out, n / FPS


def main():
    assets, out = sys.argv[1], sys.argv[2]
    A = lambda n: os.path.join(assets, n)
    work = tempfile.mkdtemp(prefix="reel2-")
    icon = Image.open(A("icon.png")).convert("RGBA").resize((210, 210), Image.LANCZOS)
    raw = extract(A("raw.mp4"), os.path.join(work, "raw"), 1240)
    styled = extract(A("styled.mp4"), os.path.join(work, "styled"), 1240)
    walls = [Image.open(p).convert("RGBA").resize((1280, 720), Image.LANCZOS) for p in sorted(glob.glob(A("walls/*.png")))]
    walls = [with_shadow(rounded(w, 22)) for w in walls]
    def prep(name, width):
        img = Image.open(A(name)).convert("RGBA")
        box = img.getbbox()
        img = img.crop(box)
        return img.resize((width, int(img.height * width / img.width)), Image.LANCZOS)
    editor, crop = prep("editor.png", 1240), prep("crop.png", 1240)
    result = Image.open(styled[min(int(11.9 * FPS), len(styled) - 1)]).convert("RGBA").resize((600, 338), Image.LANCZOS)

    demo_len = min(len(raw), len(styled)) / FPS
    preview_frames = extract(A("styled-fast.mp4"), os.path.join(work, "styled-preview"), PREVIEW[2])
    styled = extract(A("styled-fast.mp4"), os.path.join(work, "styled-fast"), 1240)
    editor_scene = EditorScene(A("shots"), preview_frames)
    result_start = 6.6
    result = Image.open(styled[min(int(9.9 * FPS), len(styled) - 1)]).convert("RGBA").resize((600, 338), Image.LANCZOS)
    clips = [
        render(os.path.join(work, "1"), 2.2, lambda t: scene_title(t, icon)),
        render(os.path.join(work, "2"), EDIT_LEN, editor_scene.render),
        render(os.path.join(work, "3"), 4.2, lambda t: scene_result(t, styled, result_start)),
        render(os.path.join(work, "4"), 4.0, lambda t: scene_agent(t, result)),
        render(os.path.join(work, "5"), 3.6, lambda t: scene_end(t, icon)),
    ]
    inputs, chain, offset, prev = [], "", 0.0, "[0:v]"
    for path, _ in clips:
        inputs += ["-i", path]
    for k in range(1, len(clips)):
        offset += clips[k - 1][1] - XFADE
        chain += f"{prev}[{k}:v]xfade=transition=fade:duration={XFADE}:offset={offset:.3f}[x{k}];"
        prev = f"[x{k}]"
    chain += f"{prev}format=yuv420p[out]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", chain, "-map", "[out]", "-c:v", "libx264",
                    "-crf", "19", "-preset", "slow", "-movflags", "+faststart", "-r", str(FPS), out], check=True)
    total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                 capture_output=True, text=True, check=True).stdout)
    print(f"{out}: {total:.1f}s")


if __name__ == "__main__":
    main()
