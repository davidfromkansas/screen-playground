#!/usr/bin/env python3
"""Turns a code-drawn mock app ("Orbit", a fictional project tracker) into a Screen Playground recording,
for README/website visuals. Draws 1920×1080 frames of a short scripted session and writes the cursor path
and clicks the way the recorder logs them; Screen Playground then adds zooms, the cursor and captions.

    python3 scripts/make-mock-recording.py <bundle.screenplayground>

The bundle must already exist (make it with `pgctl make-fixture <bundle> --duration 13`); its video,
events and manifest duration are replaced. Needs Pillow and ffmpeg.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2                      # pixels per point
W, H = 960, 540            # points
FPS, DURATION = 30, 13.0
FONT = "/System/Library/Fonts/SFNS.ttf"

BG = (247, 248, 251)
PANEL = (255, 255, 255)
LINE = (230, 232, 238)
INK = (24, 26, 33)
MUTED = (110, 114, 128)
ACCENT = (79, 70, 229)
ACCENT_SOFT = (238, 237, 253)
GREEN = (22, 163, 74)

_fonts = {}


def f(size, weight="Regular"):
    key = (size, weight)
    if key not in _fonts:
        ft = ImageFont.truetype(FONT, int(size * S))
        try:
            ft.set_variation_by_name(weight)
        except Exception:
            pass
        _fonts[key] = ft
    return _fonts[key]


def R(x, y, w, h):
    return (x * S, y * S, (x + w) * S, (y + h) * S)


def text(d, x, y, s, size=13, weight="Regular", fill=INK, anchor="la"):
    d.text((x * S, y * S), s, font=f(size, weight), fill=fill, anchor=anchor)


def ease(t):
    t = min(max(t, 0), 1)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


# ---- The session ------------------------------------------------------------------------------

NEW_BTN = (836, 34, 96, 30)           # "New project"
FIELD = (330, 216, 300, 34)           # name field in the modal
CREATE_BTN = (508, 330, 122, 32)      # "Create project"
NEW_CARD = (220, 324, 230, 118)       # where the new project card appears
TASK_BOX = (246, 176, 16, 16)         # first task's checkbox on the project page
NAME = "Launch website"

CLICKS = [2.6, 3.5, 6.3, 8.7, 11.2]   # new project · field · create · open card · tick task
TYPING = (3.8, 5.4)


def center(r):
    return (r[0] + r[2] / 2, r[1] + r[3] / 2)


def cursor_path():
    """Cursor waypoints (time, x, y) in points, glided between with easing."""
    return [
        (0.0, 520, 300), (1.2, 610, 230), (2.4, center(NEW_BTN)[0], center(NEW_BTN)[1]),
        (2.9, center(NEW_BTN)[0], center(NEW_BTN)[1]), (3.4, center(FIELD)[0] - 60, center(FIELD)[1]),
        (5.6, center(FIELD)[0] - 40, center(FIELD)[1] + 10), (6.2, center(CREATE_BTN)[0], center(CREATE_BTN)[1]),
        (7.4, 560, 380), (8.6, center(NEW_CARD)[0], center(NEW_CARD)[1] - 10),
        (9.6, 420, 220), (11.1, center(TASK_BOX)[0], center(TASK_BOX)[1]),
        (12.2, 470, 330), (13.0, 500, 340),
    ]


def cursor_at(t, path):
    for (t0, x0, y0), (t1, x1, y1) in zip(path, path[1:]):
        if t0 <= t <= t1:
            e = ease((t - t0) / max(t1 - t0, 1e-6))
            return x0 + (x1 - x0) * e, y0 + (y1 - y0) * e
    return path[-1][1], path[-1][2]


# ---- Drawing ----------------------------------------------------------------------------------

PROJECTS = [
    ("Mobile app redesign", "Design", 0.72, [(236, 72, 153), (59, 130, 246), (234, 179, 8)]),
    ("Q4 analytics", "Data", 0.45, [(16, 185, 129), (99, 102, 241)]),
    ("Billing migration", "Engineering", 0.88, [(249, 115, 22), (59, 130, 246), (168, 85, 247)]),
    ("Customer interviews", "Research", 0.30, [(20, 184, 166), (236, 72, 153)]),
    ("Brand refresh", "Marketing", 0.60, [(234, 179, 8), (99, 102, 241)]),
]
TAG_COLORS = {"Design": (219, 39, 119), "Data": (5, 150, 105), "Engineering": (37, 99, 235),
              "Research": (13, 148, 136), "Marketing": (202, 138, 4), "Launch": ACCENT}


def avatar(d, x, y, color, initials):
    d.ellipse(R(x, y, 22, 22), fill=color, outline=PANEL, width=2 * S)
    text(d, x + 11, y + 11.5, initials, 9, "Semibold", (255, 255, 255), "mm")


COVERS = {"Design": ((255, 122, 182), (255, 196, 120)), "Data": ((52, 211, 153), (59, 130, 246)),
          "Engineering": ((99, 102, 241), (56, 189, 248)), "Research": ((45, 212, 191), (163, 230, 53)),
          "Marketing": ((251, 191, 36), (244, 114, 182)), "Launch": ((124, 58, 237), (236, 72, 153))}
_cover_cache = {}


def cover(tag, w, h):
    key = (tag, w, h)
    if key not in _cover_cache:
        a, b = COVERS.get(tag, COVERS["Launch"])
        g = Image.new("RGB", (w * S, h * S))
        px = g.load()
        for yy in range(h * S):
            for xx in range(0, w * S, 2):
                t = min(max((xx / (w * S)) * 0.7 + (yy / (h * S)) * 0.3, 0), 1)
                c = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
                px[xx, yy] = c
                if xx + 1 < w * S:
                    px[xx + 1, yy] = c
        # soft light blobs
        blob = Image.new("L", g.size, 0)
        bd = ImageDraw.Draw(blob)
        bd.ellipse((int(w * S * 0.55), -h * S // 2, int(w * S * 1.2), int(h * S * 0.9)), fill=70)
        blob = blob.filter(ImageFilter.GaussianBlur(18 * S))
        g = Image.composite(Image.new("RGB", g.size, (255, 255, 255)), g, blob)
        mask = Image.new("L", g.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * S - 1, h * S + 24 * S), 12 * S, fill=255)
        _cover_cache[key] = (g, mask)
    return _cover_cache[key]


def card(img, d, x, y, w, h, title, tag, progress, people, highlight=0.0, lift=0.0):
    y -= lift
    shadow = Image.new("RGBA", (int((w + 40) * S), int((h + 40) * S)), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((20 * S, 26 * S, (w + 20) * S, (h + 20) * S), 14 * S,
                                             fill=(30, 30, 70, int(28 + 50 * highlight)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10 * S))
    img.paste(shadow, (int((x - 20) * S), int((y - 20) * S)), shadow)
    d.rounded_rectangle(R(x, y, w, h), 14 * S, fill=PANEL,
                        outline=tuple(int(LINE[i] + (ACCENT[i] - LINE[i]) * highlight) for i in range(3)),
                        width=int((1 + highlight * 1.5) * S))
    g, mask = cover(tag, w, 44)
    img.paste(g, (int(x * S), int(y * S)), mask)
    tc = TAG_COLORS.get(tag, ACCENT)
    tw = d.textlength(tag, font=f(10, "Semibold")) / S
    d.rounded_rectangle(R(x + 12, y + 12, tw + 16, 20), 10 * S, fill=(255, 255, 255))
    text(d, x + 20, y + 22.5, tag, 10, "Semibold", tc, "lm")
    text(d, x + 16, y + 64, title, 15, "Semibold")
    d.rounded_rectangle(R(x + 16, y + 84, w - 32, 6), 3 * S, fill=(237, 238, 243))
    if progress > 0:
        d.rounded_rectangle(R(x + 16, y + 84, max((w - 32) * progress, 6), 6), 3 * S, fill=tc)
    text(d, x + w - 16, y + 104, f"{int(round(progress * 100))}%", 11, "Medium", MUTED, "rm")
    for k, c in enumerate(people):
        avatar(d, x + 16 + k * 16, y + 94, c, "ABCDEFGH"[k * 3 % 8] + "MKRLT"[k % 5])


def sidebar(d, active):
    d.rectangle(R(0, 0, 190, H), fill=PANEL)
    d.line(R(190, 0, 0, H)[:2] + R(190, H, 0, 0)[:2], fill=LINE, width=S)
    d.ellipse(R(22, 22, 24, 24), fill=ACCENT)
    d.ellipse(R(29, 29, 10, 10), fill=PANEL)
    text(d, 56, 34, "Orbit", 17, "Bold", INK, "lm")
    for k, item in enumerate(["Home", "Projects", "Inbox", "Reports", "Team"]):
        y = 84 + k * 34
        if item == active:
            d.rounded_rectangle(R(12, y - 13, 166, 28), 8 * S, fill=ACCENT_SOFT)
        d.rounded_rectangle(R(26, y - 6, 12, 12), 3 * S, outline=ACCENT if item == active else MUTED, width=int(1.5 * S))
        text(d, 48, y, item, 13, "Semibold" if item == active else "Regular", ACCENT if item == active else INK, "lm")
    d.rounded_rectangle(R(16, H - 56, 158, 40), 10 * S, fill=(244, 245, 248))
    avatar(d, 26, H - 47, (99, 102, 241), "MC")
    text(d, 56, H - 36, "Maya Chen", 12, "Semibold", INK, "lm")


_wash = None


def backdrop():
    global _wash
    if _wash is None:
        img = Image.new("RGB", (W * S, H * S), BG)
        glow = Image.new("L", img.size, 0)
        ImageDraw.Draw(glow).ellipse((int(560 * S), int(-260 * S), int(1100 * S), int(200 * S)), fill=120)
        glow = glow.filter(ImageFilter.GaussianBlur(60 * S))
        img = Image.composite(Image.new("RGB", img.size, (233, 230, 255)), img, glow)
        _wash = img
    return _wash.copy()


def dashboard(t, created_at=None):
    img = backdrop()
    d = ImageDraw.Draw(img)
    sidebar(d, "Projects")
    text(d, 220, 49, "Projects", 24, "Bold", INK, "lm")
    d.rounded_rectangle(R(560, 34, 260, 30), 15 * S, fill=PANEL, outline=LINE, width=S)
    text(d, 580, 49, "Search projects", 12, "Regular", MUTED, "lm")
    d.rounded_rectangle(R(*NEW_BTN), 15 * S, fill=ACCENT)
    text(d, NEW_BTN[0] + NEW_BTN[2] / 2, 49, "+  New project", 12, "Semibold", (255, 255, 255), "mm")
    kpis = [("Active projects", "12" if created_at is None or t < created_at else "13"), ("Due this week", "5"),
            ("Completed this month", "48")]
    for k, (label, value) in enumerate(kpis):
        x = 220 + k * 242
        d.rounded_rectangle(R(x, 84, 226, 74), 12 * S, fill=PANEL, outline=LINE, width=S)
        text(d, x + 18, 106, label, 12, "Medium", MUTED, "lm")
        text(d, x + 18, 136, value, 24, "Bold", INK, "lm")
        # tiny sparkline
        pts = [(x + 140 + i * 9, 142 - 14 * (0.5 + 0.5 * math.sin(i * 0.9 + k))) for i in range(9)]
        d.line([(px * S, py * S) for px, py in pts], fill=ACCENT, width=2 * S, joint="curve")
    text(d, 220, 186, "In progress", 14, "Semibold", INK, "lm")
    items = list(PROJECTS)
    appear = 0.0
    if created_at is not None and t >= created_at:
        appear = ease((t - created_at) / 0.4)
        items = [(NAME, "Launch", 0.0, [(99, 102, 241)])] + items
    positions = [(220 + (k % 3) * 242, 204 + (k // 3) * 132) for k in range(6)]
    for k, (title, tag, progress, people) in enumerate(items[:6]):
        x, y = positions[k]
        hl = 0.0
        if k == 0 and appear > 0:
            hl = max(0.0, 1 - max(t - created_at - 1.2, 0) / 1.2)
        card(img, d, x, y, 226, 118, title, tag, progress, people, hl, lift=hl * 4)
    return img


def modal(img, t, opened_at, typed):
    a = ease((t - opened_at) / 0.25)
    shade = Image.new("RGBA", img.size, (15, 17, 26, int(110 * a)))
    base = img.convert("RGBA")
    base.alpha_composite(shade)
    sheet = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sheet)
    rise = (1 - a) * 12
    x, y, w, h = 300, 150 + rise, 360, 232
    d.rounded_rectangle(R(x, y, w, h), 16 * S, fill=PANEL + (int(255 * a),))
    text(d, x + 30, y + 34, "New project", 19, "Bold", INK + (int(255 * a),), "lm")
    text(d, x + 30, y + 50, "Project name", 12, "Medium", MUTED + (int(255 * a),), "la")
    fy = FIELD[1] + rise
    d.rounded_rectangle(R(FIELD[0], fy, FIELD[2], FIELD[3]), 9 * S, fill=PANEL + (int(255 * a),),
                        outline=(ACCENT if typed is not None else LINE) + (int(255 * a),), width=int(1.5 * S))
    if typed:
        text(d, FIELD[0] + 12, fy + 17, typed, 14, "Regular", INK + (int(255 * a),), "lm")
    if typed is not None and int(t * 2) % 2 == 0:
        cx = FIELD[0] + 12 + (d.textlength(typed, font=f(14)) / S if typed else 0) + 1
        d.line(R(cx, fy + 8, 0, 18)[:2] + R(cx, fy + 26, 0, 0)[:2], fill=ACCENT + (int(255 * a),), width=int(1.5 * S))
    for k, c in enumerate([(99, 102, 241), (236, 72, 153), (16, 185, 129), (234, 179, 8)]):
        d.ellipse(R(x + 30 + k * 26, y + 116 + 10, 16, 16), fill=c + (int(255 * a),))
    d.rounded_rectangle(R(CREATE_BTN[0], CREATE_BTN[1] + rise, CREATE_BTN[2], CREATE_BTN[3]), 16 * S,
                        fill=ACCENT + (int(255 * a),))
    text(d, CREATE_BTN[0] + CREATE_BTN[2] / 2, CREATE_BTN[1] + rise + 16, "Create project", 12, "Semibold",
         (255, 255, 255, int(255 * a)), "mm")
    text(d, CREATE_BTN[0] - 70, CREATE_BTN[1] + rise + 16, "Cancel", 12, "Semibold", MUTED + (int(255 * a),), "mm")
    base.alpha_composite(sheet)
    return base.convert("RGB")


def toast(img, t, at):
    a = ease((t - at) / 0.3) * (1 - ease((t - at - 2.0) / 0.3))
    if a <= 0:
        return img
    base = img.convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = 960 / 2 - 120, H - 60 + (1 - a) * 14
    d.rounded_rectangle(R(x, y, 240, 38), 19 * S, fill=(24, 26, 33, int(235 * a)))
    d.ellipse(R(x + 14, y + 11, 16, 16), fill=GREEN + (int(255 * a),))
    text(d, x + 40, y + 19, f"“{NAME}” created", 12, "Semibold", (255, 255, 255, int(255 * a)), "lm")
    base.alpha_composite(layer)
    return base.convert("RGB")


CONFETTI_COLORS = [(124, 58, 237), (236, 72, 153), (251, 191, 36), (52, 211, 153), (56, 189, 248), (249, 115, 22)]


def confetti(img, t, at, x, y, count=70, life=1.6):
    """A burst of paper confetti from (x, y) points, with gravity and spin."""
    age = t - at
    if age < 0 or age > life:
        return
    rng = random.Random(7)
    d = ImageDraw.Draw(img, "RGBA")
    fade = 1 - max(age - life * 0.6, 0) / (life * 0.4)
    for _ in range(count):
        ang = rng.uniform(-math.pi * 0.95, -math.pi * 0.05)
        speed = rng.uniform(140, 420)
        vx, vy = math.cos(ang) * speed, math.sin(ang) * speed
        px = x + vx * age
        py = y + vy * age + 0.5 * 520 * age * age
        size = rng.uniform(3, 6.5)
        spin = rng.uniform(4, 12) * age + rng.uniform(0, 6)
        c = rng.choice(CONFETTI_COLORS) + (int(255 * fade),)
        hw, hh = size, size * abs(math.cos(spin)) * 0.55 + 0.6
        pts = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        rot = spin * 0.7
        poly = [((px + cx * math.cos(rot) - cy * math.sin(rot)) * S, (py + cx * math.sin(rot) + cy * math.cos(rot)) * S)
                for cx, cy in pts]
        d.polygon(poly, fill=c)


TASKS = [("Write launch announcement", False), ("Finalize pricing page", True),
         ("Record product demo", False), ("QA the signup flow", False)]


def project_page(t, ticked_at):
    img = backdrop()
    d = ImageDraw.Draw(img)
    sidebar(d, "Projects")
    text(d, 220, 36, "Projects  /", 12, "Medium", MUTED, "lm")
    text(d, 220, 64, NAME, 24, "Bold", INK, "lm")
    done = sum(1 for _, v in TASKS if v) + (1 if t >= ticked_at else 0)
    progress = done / len(TASKS)
    if t >= ticked_at:
        progress = (done - 1 + ease((t - ticked_at) / 0.5)) / len(TASKS)
    d.rounded_rectangle(R(220, 92, 500, 8), 4 * S, fill=(237, 238, 243))
    d.rounded_rectangle(R(220, 92, max(500 * progress, 8), 8), 4 * S, fill=ACCENT)
    text(d, 732, 96, f"{int(round(progress * 100))}% complete", 12, "Semibold", MUTED, "lm")
    d.rounded_rectangle(R(220, 124, 500, 236), 12 * S, fill=PANEL, outline=LINE, width=S)
    text(d, 246, 150, "Tasks", 14, "Semibold", INK, "lm")
    for k, (label, checked) in enumerate(TASKS):
        y = 262 - 92 + k * 46 + 92 - 92 * 0
        y = TASK_BOX[1] + k * 46
        now = checked or (k == 0 and t >= ticked_at)
        bx = TASK_BOX[0]
        if now:
            d.rounded_rectangle(R(bx, y, 16, 16), 4 * S, fill=GREEN)
            d.line([((bx + 4) * S, (y + 8) * S), ((bx + 7) * S, (y + 11) * S), ((bx + 12) * S, (y + 5) * S)],
                   fill=(255, 255, 255), width=2 * S)
        else:
            d.rounded_rectangle(R(bx, y, 16, 16), 4 * S, outline=(190, 194, 205), width=int(1.5 * S))
        text(d, bx + 28, y + 8, label, 13, "Regular", MUTED if now else INK, "lm")
        if now:
            tw = d.textlength(label, font=f(13)) / S
            d.line([((bx + 28) * S, (y + 8.5) * S), ((bx + 28 + tw) * S, (y + 8.5) * S)], fill=MUTED, width=S)
        if k < len(TASKS) - 1:
            d.line([((bx) * S, (y + 31) * S), ((bx + 448) * S, (y + 31) * S)], fill=LINE, width=S)
    confetti(img, t, ticked_at, TASK_BOX[0] + 8, TASK_BOX[1] + 8)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(R(740, 124, 200, 236), 12 * S, fill=PANEL, outline=LINE, width=S)
    text(d, 760, 150, "Team", 14, "Semibold", INK, "lm")
    for k, (name, c) in enumerate([("Maya Chen", (99, 102, 241)), ("Sam Ortiz", (236, 72, 153)), ("Lee Park", (16, 185, 129))]):
        avatar(d, 760, 172 + k * 40, c, "".join(p[0] for p in name.split()))
        text(d, 792, 183 + k * 40, name, 12, "Medium", INK, "lm")
    return img


def frame_at(t):
    if t < CLICKS[0] + 0.05:
        return dashboard(t)
    if t < CLICKS[2] + 0.05:
        typed = None
        if t >= CLICKS[1]:
            n = int(len(NAME) * min(max((t - TYPING[0]) / (TYPING[1] - TYPING[0]), 0), 1))
            typed = NAME[:n]
        return modal(dashboard(t), t, CLICKS[0], typed)
    if t < CLICKS[3] + 0.15:
        img = dashboard(t, created_at=CLICKS[2] + 0.15)
        return toast(img, t, CLICKS[2] + 0.2)
    return project_page(t, CLICKS[4] + 0.05)


def main():
    bundle = sys.argv[1]
    rec = os.path.join(bundle, "recording")
    work = tempfile.mkdtemp(prefix="mockrec-")
    n = int(DURATION * FPS)
    for i in range(n):
        frame_at(i / FPS).save(f"{work}/{i:05d}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{work}/%05d.png",
                    "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p",
                    os.path.join(rec, "display.mp4")], check=True)

    path = cursor_path()
    with open(os.path.join(rec, "events", "mouse.jsonl"), "w") as out:
        k = 0
        while k / 60 <= DURATION:
            t = k / 60
            x, y = cursor_at(t, path)
            out.write(json.dumps({"cursor": "arrow", "t": round(t, 4), "x": round(x, 2), "y": round(y, 2)}) + "\n")
            k += 1
    with open(os.path.join(rec, "events", "clicks.jsonl"), "w") as out:
        for c in CLICKS:
            x, y = cursor_at(c, path)
            for phase, dt in (("down", 0), ("up", 0.09)):
                out.write(json.dumps({"button": "left", "modifiers": 0, "phase": phase, "t": round(c + dt, 3),
                                      "x": round(x, 2), "y": round(y, 2)}) + "\n")
    open(os.path.join(rec, "events", "keys.jsonl"), "w").close()

    manifest_path = os.path.join(rec, "manifest.json")
    manifest = json.load(open(manifest_path))
    manifest["duration"] = DURATION
    manifest["targetName"] = "Orbit"
    json.dump(manifest, open(manifest_path, "w"), indent=2)
    print(f"mock recording written into {bundle} ({DURATION:.0f}s, {n} frames)")


if __name__ == "__main__":
    main()
