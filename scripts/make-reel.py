#!/usr/bin/env python3
"""Builds the README highlight reel from footage Screen Playground rendered and app screenshots.

    python3 scripts/make-reel.py <assets-dir> <out.mp4>

<assets-dir>: icon.png, raw.mp4 (the plain recording), styled.mp4 (the same recording after
Screen Playground), walls/*.png (looks), editor.png, crop.png. Needs Pillow and ffmpeg.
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
    l1 = text_image("Screen recordings", 92, "Heavy")
    l2 = text_image("that look edited.", 92, "Heavy", gradient=True)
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
    clips = [
        render(os.path.join(work, "1"), 3.3, lambda t: scene_title(t, icon)),
        render(os.path.join(work, "2"), demo_len, lambda t: scene_before_after(t, raw, styled, demo_len)),
        render(os.path.join(work, "3"), 0.62 * len(walls) + 0.25, lambda t: scene_looks(t, walls)),
        render(os.path.join(work, "4"), 3.6, lambda t: scene_screenshot(t, editor, "Fine-tune it on the timeline.", 1.0)),
        render(os.path.join(work, "5"), 3.2, lambda t: scene_screenshot(t, crop, "Crop by dragging.", -1.0)),
        render(os.path.join(work, "6"), 5.2, lambda t: scene_agent(t, result)),
        render(os.path.join(work, "7"), 4.6, lambda t: scene_end(t, icon)),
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
