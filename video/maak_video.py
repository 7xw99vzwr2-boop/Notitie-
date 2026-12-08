"""Genereert een korte promotievideo (MP4) over Multi Kozijn Spakenburg.

Gebruik:  python3 video/maak_video.py
Vereist:  Pillow, numpy en ffmpeg.
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 30
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "multikozijn-spakenburg.mp4")
FONT_DIR = "/usr/share/fonts/opentype/inter/"

# Kleuren
NAVY = (18, 38, 66)
NAVY2 = (28, 56, 92)
SEA = (46, 104, 140)
WHITE = (255, 255, 255)
CREAM = (246, 241, 232)
ORANGE = (232, 120, 40)
GREY = (170, 186, 204)
SKY_TOP = (120, 170, 210)
SKY_BOT = (236, 214, 180)


def font(weight, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, f"Inter-{weight}.otf"), size)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_io(t):
    t = clamp(t)
    return 3 * t * t - 2 * t * t * t


def appear(t, start, dur=0.6):
    return ease((t - start) / dur)


def gradient(top, bot):
    y = np.linspace(0, 1, H)[:, None, None]
    a = np.array(top)[None, None, :]
    b = np.array(bot)[None, None, :]
    arr = (a + (b - a) * y) * np.ones((1, W, 1))
    return Image.fromarray(arr.astype(np.uint8), "RGB")


BG_NAVY = gradient(NAVY2, NAVY)
BG_SKY = gradient(SKY_TOP, SKY_BOT)
BG_CREAM = gradient((250, 247, 240), (236, 228, 214))


def text(img, xy, s, f, fill, alpha=1.0, anchor="mm"):
    """Tekst met transparantie op een RGB-afbeelding."""
    if alpha <= 0:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text(xy, s, font=f, fill=fill + (int(255 * clamp(alpha)),), anchor=anchor)
    img.paste(layer, (0, 0), layer)


def overlay(img, draw_fn, alpha=1.0):
    if alpha <= 0:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    if alpha < 1:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
    img.paste(layer, (0, 0), layer)


# ---------- Illustraties ----------

def draw_window(d, cx, cy, w, h, open_amt=0.0, frame=WHITE, glass=(150, 200, 230), lw=None):
    """Kozijn met vier ruiten; rechter vleugel draait open."""
    lw = lw or max(6, int(w * 0.06))
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    d.rectangle([x0, y0, x1, y1], fill=glass)
    # lichtreflectie
    d.polygon([(x0 + w * 0.1, y1 - h * 0.1), (x0 + w * 0.35, y0 + h * 0.1),
               (x0 + w * 0.45, y0 + h * 0.1), (x0 + w * 0.2, y1 - h * 0.1)],
              fill=tuple(min(255, c + 45) for c in glass[:3]))
    d.rectangle([x0, y0, x1, y1], outline=frame, width=lw)
    d.line([(cx, y0), (cx, y1)], fill=frame, width=lw)
    d.line([(x0, cy - h * 0.15), (x1, cy - h * 0.15)], fill=frame, width=lw // 2)
    if open_amt > 0:
        # rechter vleugel in perspectief open
        k = 1 - open_amt * 0.75
        sx = cx + (x1 - cx) * k
        skew = h * 0.08 * open_amt
        poly = [(cx, y0), (sx, y0 - skew), (sx, y1 + skew), (cx, y1)]
        d.polygon(poly, fill=(200, 230, 245, 230), outline=frame)
        d.line(poly + [poly[0]], fill=frame, width=lw)


def draw_door(d, cx, cy, w, h, col=ORANGE, frame=WHITE):
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    lw = max(5, int(w * 0.07))
    d.rectangle([x0, y0, x1, y1], fill=col, outline=frame, width=lw)
    d.rectangle([x0 + w * 0.22, y0 + h * 0.12, x1 - w * 0.22, y0 + h * 0.45],
                fill=(150, 200, 230), outline=frame, width=lw // 2)
    d.ellipse([x1 - w * 0.25, cy + h * 0.05, x1 - w * 0.13, cy + h * 0.05 + w * 0.12], fill=frame)


def draw_dormer(d, cx, cy, s, frame=WHITE):
    # schuin dak met dakkapel
    roof = [(cx - s, cy + s * 0.55), (cx, cy - s * 0.55), (cx + s, cy + s * 0.55)]
    d.polygon(roof, fill=(176, 70, 50))
    bx0, by0, bx1, by1 = cx - s * 0.42, cy - s * 0.12, cx + s * 0.42, cy + s * 0.38
    d.rectangle([bx0, by0 - s * 0.06, bx1, by1], fill=CREAM)
    d.rectangle([bx0 - s * 0.06, by0 - s * 0.12, bx1 + s * 0.06, by0 - s * 0.03], fill=NAVY)
    draw_window(d, cx, (by0 + by1) / 2 + s * 0.02, s * 0.6, s * 0.34, frame=WHITE, lw=int(s * 0.04))


def draw_botter(d, x, y, s, sail=(120, 60, 40)):
    """Silhouet van een traditionele vissersboot (botter)."""
    hull = [(x - s, y), (x + s, y), (x + s * 0.8, y + s * 0.28), (x - s * 0.75, y + s * 0.28)]
    d.polygon(hull, fill=(30, 30, 35))
    d.line([(x, y), (x, y - s * 1.6)], fill=(30, 30, 35), width=max(3, int(s * 0.05)))
    d.polygon([(x + s * 0.04, y - s * 1.5), (x + s * 0.04, y - s * 0.1), (x + s * 0.85, y - s * 0.1),
               (x + s * 0.55, y - s * 1.2)], fill=sail)
    d.polygon([(x - s * 0.04, y - s * 1.2), (x - s * 0.04, y - s * 0.15), (x - s * 0.6, y - s * 0.15)],
              fill=sail)


# ---------- Scènes ----------

def scene_title(t, dur):
    img = BG_NAVY.copy()
    # langzaam inzoomend raam
    op = ease_io((t - 0.6) / 1.6)
    s = 1 + 0.04 * t
    overlay(img, lambda d: draw_window(d, W / 2, 250, 220 * s, 260 * s, open_amt=op,
                                       glass=(70, 130, 175)), appear(t, 0, 0.8))
    a1 = appear(t, 1.2)
    text(img, (W / 2, 500 + 20 * (1 - a1)), "Multi Kozijn Spakenburg", font("ExtraBold", 64), WHITE, a1)
    a2 = appear(t, 1.8)
    text(img, (W / 2, 565), "Kozijnen  ·  Deuren & puien  ·  Dakkapellen", font("Regular", 30), GREY, a2)
    a3 = appear(t, 2.4)
    overlay(img, lambda d: d.rectangle([W / 2 - 60 * a3, 610, W / 2 + 60 * a3, 615], fill=ORANGE), a3)
    return img


def scene_since(t, dur):
    img = BG_CREAM.copy()
    a = appear(t, 0.2, 0.8)
    year = int(1990 + (2003 - 1990) * ease((t - 0.2) / 1.4))
    text(img, (W / 2, 230), "SINDS", font("SemiBold", 34), ORANGE, a)
    text(img, (W / 2, 340), str(year), font("ExtraBold", 170), NAVY, a)
    b = appear(t, 1.8)
    text(img, (W / 2, 490 + 15 * (1 - b)), "Ruim twintig jaar vakmanschap", font("Bold", 44), NAVY, b)
    c = appear(t, 2.4)
    text(img, (W / 2, 550), "gevestigd in Bunschoten-Spakenburg", font("Regular", 32), (90, 100, 115), c)
    return img


def scene_services(t, dur):
    img = BG_NAVY.copy()
    text(img, (W / 2, 110), "Waar we je mee helpen", font("Bold", 48), WHITE, appear(t, 0.1))
    items = [
        ("Kozijnen", "Nieuwe en vervangende\nkozijnen op maat",
         lambda d, cx, cy: draw_window(d, cx, cy, 150, 160, open_amt=0.0, glass=(110, 170, 210))),
        ("Deuren & puien", "Voordeuren, achterdeuren\nen complete puien",
         lambda d, cx, cy: draw_door(d, cx, cy, 100, 175)),
        ("Dakkapellen", "Meer ruimte en licht\nonder het dak",
         lambda d, cx, cy: draw_dormer(d, cx, cy + 10, 120)),
    ]
    for i, (title, sub, icon) in enumerate(items):
        a = appear(t, 0.6 + i * 0.5, 0.7)
        cx = W / 2 + (i - 1) * 380
        dy = 40 * (1 - a)

        def card(d, cx=cx, dy=dy, icon=icon):
            d.rounded_rectangle([cx - 170, 180 + dy, cx + 170, 640 + dy], radius=24,
                                fill=(255, 255, 255, 22), outline=(255, 255, 255, 60), width=2)
            icon(d, cx, 320 + dy)
        overlay(img, card, a)
        text(img, (cx, 470 + dy), title, font("Bold", 36), WHITE, a)
        for j, line in enumerate(sub.split("\n")):
            text(img, (cx, 530 + dy + j * 36), line, font("Regular", 26), GREY, a)
    return img


def scene_village(t, dur):
    img = BG_SKY.copy()
    d = ImageDraw.Draw(img)
    # zon
    d.ellipse([1060, 150, 1170, 260], fill=(255, 226, 170))
    # water
    d.rectangle([0, 470, W, H], fill=SEA)
    for k in range(8):
        y = 490 + k * 28
        off = (t * 40 + k * 37) % 160
        for x in range(-160, W + 160, 160):
            d.line([(x + off, y), (x + off + 60, y)], fill=(90, 150, 185), width=3)
    # huizenrij aan de haven
    roofs = [(60, 140), (230, 170), (400, 150), (560, 180), (730, 150)]
    for i, (x, h) in enumerate(roofs):
        top = 470 - h
        d.rectangle([x, top, x + 150, 470], fill=(150, 60, 45) if i % 2 else (120, 50, 40))
        d.polygon([(x - 8, top), (x + 75, top - 70), (x + 158, top)], fill=(40, 40, 50))
        for wx in (x + 40, x + 110):
            draw_window(d, wx, top + h * 0.45, 46, 56, frame=WHITE, glass=(170, 205, 225), lw=5)
    # botters
    bx = 1000 - 30 * t
    draw_botter(d, bx, 470, 70)
    draw_botter(d, bx + 190, 480, 50, sail=(90, 50, 35))
    a = appear(t, 0.5)
    overlay(img, lambda dd: dd.rounded_rectangle([340, 40, 940, 200], radius=20,
                                                 fill=(18, 38, 66, 215)), a)
    text(img, (W / 2, 100), "Uit het hart van Spakenburg", font("Bold", 44), WHITE, a)
    text(img, (W / 2, 158), "Lokaal, persoonlijk en dichtbij", font("Regular", 30), GREY, appear(t, 1.0))
    return img


def scene_contact(t, dur):
    img = BG_NAVY.copy()
    overlay(img, lambda d: draw_window(d, 270, H / 2, 300, 340, glass=(70, 130, 175)), appear(t, 0, 0.8))
    x = 520
    text(img, (x, 170), "Multi Kozijn Spakenburg", font("ExtraBold", 50), WHITE, appear(t, 0.3), anchor="lm")
    overlay(img, lambda d: d.rectangle([x, 210, x + 120, 215], fill=ORANGE), appear(t, 0.5))
    rows = [
        ("Adres", "Haarbrug 6, 3751 LM Bunschoten-Spakenburg"),
        ("Telefoon", "033 245 5530"),
        ("Open", "Maandag t/m vrijdag, 09:00 – 17:00"),
    ]
    for i, (k, v) in enumerate(rows):
        a = appear(t, 0.9 + i * 0.4)
        y = 290 + i * 90
        text(img, (x + 30 * (1 - a), y), k.upper(), font("SemiBold", 22), ORANGE, a, anchor="lm")
        text(img, (x + 30 * (1 - a), y + 36), v, font("Regular", 31), WHITE, a, anchor="lm")
    text(img, (x, 610), "Kom langs of bel voor advies op maat.", font("Bold", 30), GREY,
         appear(t, 2.4), anchor="lm")
    return img


SCENES = [(scene_title, 5.0), (scene_since, 4.5), (scene_services, 6.0),
          (scene_village, 5.5), (scene_contact, 6.5)]
XFADE = 0.5


def make_music(path, seconds):
    """Rustige synth-pad met akkoordenschema I–V–vi–IV (C–G–Am–F)."""
    sr = 44100
    n = int(seconds * sr)
    tt = np.arange(n) / sr
    chords = [[261.63, 329.63, 392.00], [196.00, 246.94, 392.00],
              [220.00, 261.63, 329.63], [174.61, 220.00, 349.23]]
    bar = 2.5
    out = np.zeros(n)
    for i in range(int(math.ceil(seconds / bar))):
        s, e = int(i * bar * sr), min(n, int((i + 1) * bar * sr + 0.4 * sr))
        seg = tt[s:e] - i * bar
        env = np.minimum(1, seg / 0.6) * np.exp(-seg * 0.35)
        for f in chords[i % 4]:
            out[s:e] += env * (np.sin(2 * np.pi * f * seg) + 0.3 * np.sin(2 * np.pi * 2 * f * seg))
        bass = chords[i % 4][0] / 2
        out[s:e] += 0.8 * env * np.sin(2 * np.pi * bass * seg)
        # klein belletje op elke maat
        bell = np.exp(-seg * 4) * np.sin(2 * np.pi * chords[i % 4][2] * 2 * seg)
        out[s:e] += 0.35 * bell
    fade = np.minimum(1, np.minimum(tt / 1.5, (seconds - tt) / 2.0))
    out = out / np.abs(out).max() * 0.35 * fade
    data = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


def main():
    total = sum(d for _, d in SCENES)
    wav = os.path.join(HERE, "_muziek.wav")
    make_music(wav, total)
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", OUT,
    ], stdin=subprocess.PIPE)
    starts, acc = [], 0.0
    for _, dur in SCENES:
        starts.append(acc)
        acc += dur
    for fi in range(int(total * FPS)):
        t = fi / FPS
        idx = max(i for i, s in enumerate(starts) if s <= t)
        fn, dur = SCENES[idx]
        frame = fn(t - starts[idx], dur)
        # overgang naar volgende scène
        if idx + 1 < len(SCENES) and t > starts[idx] + dur - XFADE:
            nfn, ndur = SCENES[idx + 1]
            k = (t - (starts[idx] + dur - XFADE)) / XFADE
            frame = Image.blend(frame, nfn(0, ndur), ease_io(k))
        # fade in/uit
        if t < 0.5 or t > total - 0.8:
            k = min(t / 0.5, (total - t) / 0.8)
            frame = Image.blend(Image.new("RGB", (W, H)), frame, clamp(k))
        ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    ff.wait()
    os.remove(wav)
    print("Klaar:", OUT, f"({total:.1f} s)")


if __name__ == "__main__":
    main()
