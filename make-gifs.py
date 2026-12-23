#!/usr/bin/env python3
"""Zeichnet die quadratischen GIFs fuer Discord nach discord/*.gif (braucht Pillow).

Benutzt die Clawds aus make-sprites.py, aber naeher dran und mit Nachthimmel.
"""
import importlib.util
import math
import random
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("sprites", HERE / "make-sprites.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

W, GROUND, FPS, LENGTH, ZOOM = 40, 33, 20, 6, 5   # 40x40 grosse Pixel, 400x400 Bild
ME, BRO, MID = 5, 23, 20
s.W, s.H, s.GROUND, s.LENGTH = W, W, GROUND, LENGTH
s.COL |= {"m": (255, 244, 200, 255), "n": (226, 210, 160, 255), "t": (24, 48, 58, 255), "u": (34, 66, 72, 255),
          "l": (150, 158, 172, 255), "d": (92, 100, 116, 255), "c": (112, 232, 180, 255), "p": (190, 130, 240, 255),
          "y": (255, 206, 96, 255), "r": (240, 110, 60, 255), "x": (96, 60, 40, 255)}
SKY = [(13, 17, 38), (16, 22, 48), (20, 29, 59), (26, 37, 70), (34, 47, 82)]
AURORA = [(70, 176, 140), (40, 112, 108), (84, 74, 140)]


def sky(t):
    img = Image.new("RGBA", (W * s.SCALE, W * s.SCALE))
    for y in range(W):
        for x in range(W):
            c = SKY[min(4, y * 5 // GROUND)]
            turn = t / LENGTH * math.tau              # Nordlicht: heller Saum unten, Strahlen nach oben
            wave = 15 + 2.5 * math.sin(x * .2 + turn) + 1.5 * math.sin(x * .33 - turn)
            ray = 7 + 3 * math.sin(x * .9 + turn) + 2 * math.sin(x * 2.1 - turn * 2)
            p = (wave - y) / ray
            if 0 <= p < 1 and (p < .35 or (x + y) % 2 or p < .6 and x % 2):
                c = AURORA[0 if p < .15 else 1 if p < .55 else 2]
            img.paste((*c, 255), (x * 2, y * 2, x * 2 + 2, y * 2 + 2))
    rnd = random.Random(5)
    for i in range(14):                               # Sterne funkeln
        x, y = rnd.randrange(W), rnd.randrange(16)
        if math.sin(t / LENGTH * math.tau * rnd.choice((2, 3)) + i) > -.6:
            s.dot(img, x, y, rnd.choice("sw"))
    for y in range(-3, 4):                            # Mond
        for x in range(-3, 4):
            if x * x + y * y < 11:
                s.dot(img, 33 + x, 6 + y, "n" if (x, y) in ((-1, 0), (1, 1), (0, -2)) else "m")
    for x0, h in ((1, 13), (37, 15), (10, 8), (30, 9)):  # Tannen
        for y in range(h):
            half = (y % 4 + y // 3) * .7 + .5
            for x in range(-math.floor(half), math.floor(half) + 1):
                s.dot(img, x0 + x, GROUND - h + y, "s" if y % 4 == 0 else "t" if x < 0 else "u")
    return img


def snow(img, t, seed, count, size):
    rnd = random.Random(seed)
    for _ in range(count):
        x, y, n, p = rnd.randrange(W), rnd.random() * W, rnd.choice((1, 2)), rnd.random() * 6.28
        px, py = x + math.sin(p + t / LENGTH * math.tau) * 2, (y + t / LENGTH * n * W) % W
        s.dot(img, px, py, "w" if size else "s")


def laptop(img, x, t):
    """Aufgeklappter Laptop von hinten, darueber steigt bunter Code auf."""
    for dx in range(9):
        for dy in range(4):
            s.dot(img, x + dx, GROUND - 4 + dy, "l" if dy == 0 or dx in (0, 8) else "d")
    s.dot(img, x + 4, GROUND - 3, "o")
    for i in range(5):
        p = (t / LENGTH * 2 + i / 5) % 1
        for dx in range(2 + i % 3):
            if p < .85:
                s.dot(img, x - 1 + (i * 5) % 9 + dx, GROUND - 14 - p * 13, "cypbr"[i])


def fire(img, x, t):
    for dx in range(-3, 4):
        s.dot(img, x + dx, GROUND - 1, "x")
    for dx in range(-2, 3):
        h = 4.5 - abs(dx) * 1.3 + 1.3 * math.sin(t / LENGTH * math.tau * 9 + dx * 2)
        for y in range(max(1, round(h))):
            s.dot(img, x + dx, GROUND - 2 - y, "m" if y < h * .3 else "y" if y < h * .65 else "r")
    for i in range(3):
        p = (t / LENGTH * 4 + i / 3) % 1
        s.dot(img, x + math.sin(p * 7 + i * 2) * 2, GROUND - 6 - p * 9, "yr"[i % 2])


def solo(img, t, me, bro):
    me.x, bro.x = 14, 99
    s.blink(me, t, 1, 1.3, 4)
    if 2 < t < 3.2 or 4.8 < t < 5.6:
        me.body, me.up = s.CHEER, s.hop(t - 2 if t < 4 else t - 4.8, 3, .4)
    return lambda: laptop(img, 15.5, t)


def duo(img, t, me, bro):
    me.x, bro.x = 2, 26
    for c, start in ((me, .3), (bro, 1.8), (me, 3.4), (bro, 4.2)):
        if start < t < start + 1.2:
            c.body, c.up = s.CHEER, s.hop(t - start, 4, .4)
    if 2.2 < t < 3:
        p = (t - 2.2) / .8
        me.up, me.rot = 40 * p * (1 - p), 360 * p
    s.blink(me, t, 1.8, 5)
    s.blink(bro, t, .6, 3.3, 3.6)
    return lambda: fire(img, MID, t)


def knockdown(mine):
    def scene(img, t, me, bro):
        a, b, d = (me, bro, 1) if mine else (bro, me, -1)
        if t < 1:
            a.body, a.up = s.CHEER, s.hop(t, 2, .25)
        if 1 <= t < 1.7:
            p = (t - 1) / .7
            s.ball(img, a.x + 6 + (b.x - a.x) * p, 2.4, GROUND - 9 - 50 * p * (1 - p))
        s.splash(img, b.x + 6, GROUND - 6, t - 1.7, 18)
        if 1.7 <= t < 4.4:
            b.snowcap, b.body = True, s.BLINK
            b.rot = d * s.path(t, (1.7, 0), (1.95, 90), (4.1, 90), (4.4, 0))
            b.x += d * s.path(t, (1.7, 0), (1.95, 2), (4.1, 2), (4.4, 0))
            a.body, a.up = s.CHEER, s.hop(t - 1.7, 4, .45)
        elif 4.4 <= t < 5.2:
            b.x += math.sin(t * 40)
            b.body, b.snowcap = s.BLINK, t < 4.8
        s.blink(b, t, .5, 5.5)
    return scene


def snowman(img, t, me, bro):
    me.x, bro.x = 1, 27
    sink = max(0, t - 5.2) * 24
    if t > .4:
        r = s.path(t, (.4, 1), (1.3, 4.6))
        s.ball(img, MID, r, GROUND - r + 1 + sink)
    if t > 1.6:
        s.ball(img, MID, 3.4, s.path(t, (1.6, 4), (2.1, GROUND - 11)) + sink)
    if t > 2.5:
        for x, y, c in ((-2, 12, "k"), (1, 12, "k"), (-1, 10.5, "r"), (0, 10.5, "r"), (1, 10.5, "r"),
                        (-.5, 5.5, "k"), (-.5, 3, "k")):
            s.dot(img, MID + x, GROUND - y + sink, c)
    if t > 2.8:
        for x, y in [(x, 14) for x in range(-3, 3)] + [(x, y) for x in range(-2, 2) for y in (15, 16)]:
            s.dot(img, MID + x, GROUND - y + sink, "b" if y == 15 else "k")
    if t < 2.5:
        me.body = s.CHEER if t % .5 < .25 else s.BODY
        bro.body = s.CHEER if (t + .2) % .5 < .25 else s.BODY
    elif t < 5.2:
        me.body = bro.body = s.CHEER
        me.up, bro.up = s.hop(t - 2.5, 4, .45), s.hop(t - 2.4, 4, .54)


SCENES = {"solo": solo, "duo": duo, "throw": knockdown(True), "hit": knockdown(False), "snowman": snowman}


def frame(name, t):
    img = sky(t)
    snow(img, t, 1, 16, 0)
    me, bro = s.Clawd(ME), s.Clawd(BRO, "g")
    front = SCENES[name](img, t, me, bro)
    me.draw(img)
    if bro.x < W:
        bro.draw(img)
    if front:
        front()
    s.ground(img)
    snow(img, t, 2, 10, 1)
    return img


if __name__ == "__main__":
    (HERE / "discord").mkdir(exist_ok=True)
    for name in SCENES:
        frames = [frame(name, f / FPS).convert("RGB") for f in range(FPS * LENGTH)]
        palette = Image.new("RGB", (W * 2, W * 2 * 6))   # eine Palette fuer alle Bilder, sonst flackert es
        for i in range(6):
            palette.paste(frames[i * len(frames) // 6 + 5], (0, i * W * 2))
        palette = palette.quantize(48, Image.Quantize.MEDIANCUT)
        frames = [f.quantize(palette=palette, dither=Image.Dither.NONE).resize((W * 2 * ZOOM,) * 2, Image.NEAREST)
                  for f in frames]
        frames[0].save(HERE / "discord" / f"{name}.gif", save_all=True, append_images=frames[1:],
                       duration=1000 // FPS, loop=0, optimize=True)
