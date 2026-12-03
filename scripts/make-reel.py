#!/usr/bin/env python3
"""Builds the README highlight reel (docs/media/highlight-reel.mp4) from app screenshots and footage
rendered by Screen Playground itself. Needs Pillow and ffmpeg.

    python3 scripts/make-reel.py <assets-dir> <out.mp4>

<assets-dir> holds: gallery.png (picker + widget), wall-*.png (renders with different wallpapers),
editor.png, crop.png, welcome.png, agent-caption.png, demo.mp4 (auto-zoom export), icon.png.
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1600, 1000, 30
STAGE = (233, 236, 241)
INK = (28, 28, 30)
MUTED = (94, 94, 102)
ACCENT = (91, 91, 246)
FONT = "/System/Library/Fonts/SFNS.ttf"
MONO = "/System/Library/Fonts/SFNSMono.ttf"
XFADE = 0.45


def font(size, weight="Semibold", path=FONT):
    f = ImageFont.truetype(path, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def ease(t):  # ease-in-out cubic
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def caption_layer(text, alpha):
    """The app's caption style: white text on a dark rounded pill, bottom centre."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if alpha <= 0:
        return layer
    f = font(40)
    d = ImageDraw.Draw(layer)
    tw = d.textlength(text, font=f)
    pw, ph = tw + 72, 76
    x, y = (W - pw) / 2, H - ph - 44
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x, y + 6, x + pw, y + ph + 6), 26, fill=(0, 0, 0, int(70 * alpha)))
    layer = Image.alpha_composite(layer, shadow.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((x, y, x + pw, y + ph), 26, fill=(18, 18, 24, int(220 * alpha)))
    d.text((W / 2, y + ph / 2), text, font=f, fill=(255, 255, 255, int(255 * alpha)), anchor="mm")
    return layer


def fit(img, box_w, box_h):
    img = img.convert("RGBA")
    s = min(box_w / img.width, box_h / img.height)
    return img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)


def still_scene(path, seconds, text, art, zoom=(1.0, 1.06), focus=(0.5, 0.5)):
    """A still with a slow push-in toward `focus`, plus a caption that fades in."""
    frames = int(seconds * FPS)
    base = Image.new("RGBA", (W, H), STAGE + (255,))
    art = fit(art, W - 40, H - 150)
    base.alpha_composite(art, ((W - art.width) // 2, max((H - 130 - art.height) // 2, 0)))
    big = base.resize((W * 2, H * 2), Image.LANCZOS)
    os.makedirs(path, exist_ok=True)
    for i in range(frames):
        t = i / max(frames - 1, 1)
        z = zoom[0] + (zoom[1] - zoom[0]) * ease(t)
        cw, ch = W * 2 / z, H * 2 / z
        cx = min(max(focus[0] * W * 2, cw / 2), W * 2 - cw / 2)
        cy = min(max(focus[1] * H * 2, ch / 2), H * 2 - ch / 2)
        frame = big.crop((cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)).resize((W, H), Image.LANCZOS)
        if text:
            a = min(max((i / FPS - 0.25) / 0.35, 0), 1)
            frame = Image.alpha_composite(frame, caption_layer(text, ease(a)))
        frame.convert("RGB").save(f"{path}/{i:05d}.jpg", quality=92)
    return frames


def card(path, seconds, icon, title, subtitle, foot=None):
    frames = int(seconds * FPS)
    os.makedirs(path, exist_ok=True)
    ic = fit(icon, 180, 180)
    for i in range(frames):
        t = min(i / (0.6 * FPS), 1)
        a, rise = ease(t), (1 - ease(t)) * 18
        img = Image.new("RGBA", (W, H), STAGE + (255,))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        layer.alpha_composite(ic, ((W - ic.width) // 2, int(260 + rise)))
        d = ImageDraw.Draw(layer)
        d.text((W / 2, 520 + rise), title, font=font(84, "Bold"), fill=INK + (255,), anchor="mm")
        d.text((W / 2, 610 + rise), subtitle, font=font(36, "Regular"), fill=MUTED + (255,), anchor="mm")
        if foot:
            d.text((W / 2, 720 + rise), foot, font=font(30, "Semibold"), fill=ACCENT + (255,), anchor="mm")
        alpha = layer.split()[3].point(lambda v: int(v * a))
        layer.putalpha(alpha)
        img.alpha_composite(layer)
        img.convert("RGB").save(f"{path}/{i:05d}.jpg", quality=92)
    return frames


def agent_art(caption_png):
    """A terminal card with the agent command beside the frame it produced."""
    art = Image.new("RGBA", (1460, 760), (0, 0, 0, 0))
    term = Image.new("RGBA", (620, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(term)
    d.rounded_rectangle((0, 0, 619, 419), 22, fill=(24, 24, 30, 255))
    for k, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((22 + k * 24, 20, 36 + k * 24, 34), fill=c)
    mono = font(24, "Regular", MONO)
    lines = [("$ claude", (160, 160, 175)),
             ("> make a 20s demo of", (235, 235, 240)),
             ("  inviting a teammate", (235, 235, 240)),
             ("", None),
             ("$ pgctl run demo.json", (140, 140, 255)),
             ("  recording · clicking · typing…", (160, 160, 175)),
             ("  ✓ exported invite-demo.mp4", (120, 220, 140))]
    for k, (s, c) in enumerate(lines):
        if s:
            d.text((32, 70 + k * 44), s, font=mono, fill=c + (255,))
    shot = fit(Image.open(caption_png), 800, 760)
    framed = Image.new("RGBA", (shot.width + 16, shot.height + 16), (0, 0, 0, 0))
    ImageDraw.Draw(framed).rounded_rectangle((0, 0, framed.width - 1, framed.height - 1), 18, fill=(255, 255, 255, 255))
    framed.alpha_composite(shot, (8, 8))
    art.alpha_composite(term, (0, (760 - 420) // 2))
    art.alpha_composite(framed, (1460 - framed.width, (760 - framed.height) // 2))
    return art


def video_scene(path, src, text, speed=1.45):
    """The real auto-zoom export, sped up a touch, on the stage with a caption."""
    os.makedirs(path, exist_ok=True)
    cap = caption_layer(text, 1.0)
    cap_png = os.path.join(path, "caption.png")
    cap.save(cap_png)
    out = os.path.join(path, "clip.mp4")
    vf = (f"[0:v]setpts=PTS/{speed},fps={FPS},scale={W - 140}:-2:flags=lanczos,"
          f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2-50:color=0xE9ECF1[v];"
          f"[1:v]format=rgba,fade=in:st=0.25:d=0.35:alpha=1[c];[v][c]overlay=0:0:shortest=1,format=yuv420p")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-loop", "1", "-i", cap_png, "-filter_complex", vf,
                    "-an", "-c:v", "libx264", "-crf", "18", "-preset", "medium", out], check=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                               capture_output=True, text=True, check=True).stdout)
    return out, dur


def encode_frames(folder):
    out = os.path.join(folder, "clip.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{folder}/%05d.jpg",
                    "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", out], check=True)
    n = len([f for f in os.listdir(folder) if f.endswith(".jpg")])
    return out, n / FPS


def main():
    assets, out = sys.argv[1], sys.argv[2]
    A = lambda name: os.path.join(assets, name)
    icon = Image.open(A("icon.png"))
    work = tempfile.mkdtemp(prefix="reel-")
    clips = []

    def add_still(name, seconds, text, img, **kw):
        folder = os.path.join(work, name)
        still_scene(folder, seconds, text, img, **kw)
        clips.append(encode_frames(folder))

    def add_card(name, seconds, *args):
        folder = os.path.join(work, name)
        card(folder, seconds, icon, *args)
        clips.append(encode_frames(folder))

    add_card("01-title", 3.0, "Screen Playground", "Polished screen recordings, automatically. Free for Mac.")
    gallery = Image.open(A("gallery.png"))
    gw, gh = gallery.size
    gallery = gallery.crop((int(gw * 0.12), int(gh * 0.22), int(gw * 0.88), int(gh * 0.76)))
    add_still("02-record", 3.6, "Record a display, a window or any area", gallery, zoom=(1.0, 1.05))
    clips.append(video_scene(os.path.join(work, "03-zoom"), A("demo.mp4"), "Zooms follow your clicks, automatically"))

    # Wallpaper montage: quick cuts between looks, one caption throughout.
    folder = os.path.join(work, "04-looks")
    os.makedirs(folder, exist_ok=True)
    walls = sorted(f for f in os.listdir(assets) if f.startswith("wall-"))
    per = int(0.75 * FPS)
    n = 0
    for k, wname in enumerate(walls):
        sub = os.path.join(work, f"wall{k}")
        still_scene(sub, 0.75, None, Image.open(A(wname)), zoom=(1.0 + k * 0.01, 1.01 + k * 0.01))
        for i in range(per):
            frame = Image.open(f"{sub}/{i:05d}.jpg").convert("RGBA")
            a = min(max((n / FPS - 0.25) / 0.35, 0), 1)
            frame = Image.alpha_composite(frame, caption_layer("Pick a look in one click", ease(a)))
            frame.convert("RGB").save(f"{folder}/{n:05d}.jpg", quality=92)
            n += 1
    clips.append(encode_frames(folder))

    add_still("05-editor", 4.0, "Fine-tune everything on the timeline", Image.open(A("editor.png")),
              zoom=(1.0, 1.12), focus=(0.5, 0.78))
    add_still("06-crop", 3.6, "Crop by dragging", Image.open(A("crop.png")), zoom=(1.0, 1.1), focus=(0.42, 0.4))
    add_still("07-agent", 4.6, "Or let an AI agent make the demo for you", agent_art(A("agent-caption.png")),
              zoom=(1.0, 1.04))
    add_still("08-welcome", 3.4, "Free. No account. Your recordings stay on your Mac.", Image.open(A("welcome.png")),
              zoom=(1.0, 1.05), focus=(0.5, 0.4))
    add_card("09-end", 3.0, "Screen Playground", "Download free for macOS 15+",
             "github.com/davidfromkansas/screen-playground")

    # Join with short crossfades.
    inputs, chain, offset = [], "", 0.0
    for path, _ in clips:
        inputs += ["-i", path]
    prev = "[0:v]"
    for k in range(1, len(clips)):
        offset += clips[k - 1][1] - XFADE
        label = f"[x{k}]"
        chain += f"{prev}[{k}:v]xfade=transition=fade:duration={XFADE}:offset={offset:.3f}{label};"
        prev = label
    chain += f"{prev}format=yuv420p[out]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", chain, "-map", "[out]",
                    "-c:v", "libx264", "-crf", "20", "-preset", "slow", "-movflags", "+faststart", "-r", str(FPS), out],
                   check=True)
    total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                 capture_output=True, text=True, check=True).stdout)
    print(f"{out}: {total:.1f}s")


if __name__ == "__main__":
    main()
