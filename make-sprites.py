#!/usr/bin/env python3
"""Zeichnet die Sprite-Streifen files/solo.png und files/duo.png (braucht Pillow).

Aendert sich FRAMES, in files/style.css steps() und background-position anpassen.
"""
import math
import random
from pathlib import Path
from PIL import Image

OUT = Path(__file__).resolve().parent / "files"
W, H, SCALE, FRAMES = 75, 16, 2, 184  # 150x32 px pro Frame, 8 fps = 23 s
GROUND = 14

COL = {"o": (217, 119, 87, 255), "k": (25, 20, 20, 255), "b": (74, 144, 200, 255), "g": (88, 176, 104, 255),
       "w": (245, 249, 255, 255), "s": (200, 218, 238, 255)}
HAT = ["......w.....", "....bbbb....", "...wwwwww..."]
BODY = ["..oooooooo..", "..okooooko..", "oooooooooooo", "..oooooooo.."]
BLINK = ["..oooooooo..", "..oooooooo..", "oooooooooooo", "..oooooooo.."]
CHEER = ["o.oooooooo.o", "oookooookooo", "..oooooooo..", "..oooooooo.."]
LEGS = [["..o.o..o.o..", "..o.o..o.o.."], ["..o.o..o.o..", "..o......o.."],
        ["..o.o..o.o..", "....o..o...."]]


def sprite(body=BODY, legs=0, snowcap=False, hat="b"):
    top = ["....wwww....", "...wwwwww...", "...wwwwww..."] if snowcap else HAT
    rows = [r.replace("b", hat) for r in top] + body + LEGS[legs]
    img = Image.new("RGBA", (12, len(rows)))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                img.putpixel((x, y), COL[c])
    return img


def dot(img, x, y, c="w"):
    x, y = round(x), round(y)
    if 0 <= x < W and 0 <= y < H:
        img.putpixel((x, y), COL[c])


def ball(img, cx, r):
    cy = GROUND - r
    for y in range(H):
        for x in range(W):
            dx, dy = x + .5 - cx, y + .5 - cy
            if dx * dx + dy * dy <= r * r:
                dot(img, x, y, "s" if dx + dy > r * .6 else "w")


def burst(img, cx, t):
    for i in range(12):
        a = math.pi * (i + .5) / 12
        dot(img, cx + math.cos(a) * t * 2, GROUND - 2 - math.sin(a) * t * 2.2 + t * t * .3)


def snowfall(f):
    img = Image.new("RGBA", (W, H))
    rnd = random.Random(7)
    for _ in range(16):  # ganze Umlaeufe pro Loop, damit der Schnee nahtlos ist
        x, y, n, p = rnd.randrange(W), rnd.random() * H, rnd.choice((5, 6, 8)), rnd.random() * 6.28
        dot(img, x + math.sin(p + f / FRAMES * math.tau * 4) * 1.5, (y + f / FRAMES * n * H) % H,
            rnd.choice("ws"))
    return img


def ground(img):  # verdeckt auch den eingesunkenen Clawd
    for gx in range(W):
        top = GROUND - (math.sin(gx * .35) + math.sin(gx * .13) > 1.1)
        for y in range(top, H):
            dot(img, gx, y, "w" if y == top else "s")


def put(img, spr, x, up=0):
    layer = Image.new("RGBA", (W, H))
    layer.paste(spr, (round(x + (12 - spr.width) / 2), round(GROUND - spr.height - up)))
    img.alpha_composite(layer)


def solo(f):
    img = snowfall(f)
    walk = 1 + f // 2 % 2
    x, up, spr, rot = 0, 0, sprite(), 0
    if f < 40:                      # Schneeball rollen
        x, spr = -13 + f * .9, sprite(legs=walk)
        ball(img, x + 12 + 1 + f * .07, 1 + f * .07)
    elif f < 48:                    # kurz gucken, blinzeln
        x, spr = 22, sprite(BLINK if f in (43, 44) else BODY)
        ball(img, 38, 3.7)
    elif f < 58:                    # Salto auf den Ball
        t = (f - 48) / 10
        x, up, rot = 22 + 10 * t, 16 * t * (1 - t), int(t * 4) % 4
        ball(img, 38, 3.7)
    elif f < 72:                    # platsch, steckt im Schnee
        x, up, spr = 32, -2, sprite(BLINK if f in (64, 65, 69) else BODY, snowcap=True)
    elif f < 84:                    # raus und abschuetteln
        x, spr = 32 + (f % 2) * 2 - 1, sprite(BLINK, snowcap=f < 78)
        for i in range(4):
            dot(img, x + (-3 if i % 2 else 14) + (f + i) % 3, 4 + (f * 2 + i * 3) % 9)
    elif f < 104:                   # zwei Raeder schlagen
        t = (f - 84) / 20
        x, up, rot = 32 + 22 * t, 4 * abs(math.sin(t * math.tau)), int(t * 8) % 4
    elif f < 120:                   # jubeln
        x, up, spr = 54, (0, 2, 3, 2)[f % 4], sprite(CHEER)
    elif f < 136:                   # Schneeball hochwerfen
        t = (f - 120) / 16
        x, spr = 54, sprite(CHEER if f < 124 else BODY)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            dot(img, 59 + dx, 4 - 24 * t * (1 - t) + dy)
    elif f < 152:                   # landet auf dem Kopf
        x, spr = 54, sprite(BLINK if f < 142 or f in (147, 148) else BODY, snowcap=True)
    else:                           # davonstapfen
        x, spr = 54 + (f - 152), sprite(legs=walk, snowcap=True)

    if rot:
        spr = spr.rotate(-90 * rot, expand=True)
    put(img, spr, x, up)
    ground(img)
    if 58 <= f < 64:
        burst(img, 38, f - 57)
    if 58 <= f < 72:                # aufgeworfener Schneehaufen
        for gx in range(29, 47):
            for y in range(GROUND - (2 if 31 < gx < 44 else 1), GROUND):
                dot(img, gx, y)
    if 136 <= f < 140:
        for s in (-1, 1):
            dot(img, 60 + s * (f - 133) * 2, 3 + (f - 136) * 2)
    return img


def snowman(img, f):
    if f < 100:
        return
    sink = max(0, f - 171)
    parts = [(38, 10.5, 4.2)] + [(38, 4.5, 2.7)] * (f >= 110)
    for cx, cy, r in parts:
        for y in range(H):
            for x in range(W):
                if (x + .5 - cx) ** 2 + (y + .5 - cy) ** 2 <= r * r:
                    dot(img, x, y + sink, "s" if x - cx > r * .4 else "w")
    if f >= 122:
        for x, y in ((36, 4), (39, 4), (37, 9), (37, 11)):
            dot(img, x, y + sink, "k")
        dot(img, 37, 5 + sink, "o")
        dot(img, 38, 5 + sink, "o")


def duo(f):
    img, walk = snowfall(f), 1 + f // 2 % 2
    a, b = [14, 0, {}], [49, 0, {}]  # x, Sprunghoehe, Sprite-Optionen
    hop = (0, 2, 3, 2)
    if f < 27:                      # aufeinander zu laufen
        a, b = [-13 + f, 0, {"legs": walk}], [76 - f, 0, {"legs": walk}]
    elif f < 44:                    # begruessen
        a[1:], b[1:] = [hop[f % 4], {"body": CHEER}], [hop[(f + 2) % 4], {"body": CHEER}]
    elif f < 92:                    # Schneeballschlacht: ich, Bro, beide
        n, t = divmod(f - 44, 16)
        for thrower, target, d, active in ((a, b, 1, n != 1), (b, a, -1, n != 0)):
            if not active:
                continue
            if t < 3:
                thrower[2] = {**thrower[2], "body": CHEER}
            if t < 10:
                x, y = thrower[0] + 6 + d * 3.5 * t, 6 - 20 * (t / 10) * (1 - t / 10) + (n == 2) * d * 1.5
                for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    dot(img, x + dx, y + dy)
            else:
                target[2] = {"body": BLINK, "snowcap": True}
                for s in (-1, 1):
                    dot(img, target[0] + 6 + s * (t - 8) * 2, 2 + (t - 10) * 2)
    elif f < 100:                   # zusammenkommen
        a, b = [14 + f - 92, 0, {"legs": walk}], [49 - f + 92, 0, {"legs": walk}]
    elif f < 148:                   # Schneemann bauen, dann feiern
        body = BLINK if f % 16 < 2 else BODY
        a, b = [21, 0, {"body": body}], [43, 0, {"body": body}]
        if f >= 124 or f % 8 < 4:
            a[2] = b[2] = {"body": CHEER}
        if f >= 124:
            a[1], b[1] = hop[f % 4], hop[(f + 2) % 4]
    else:                           # jeder stapft heim
        a, b = [21 - (f - 148), 0, {"legs": walk}], [43 + f - 148, 0, {"legs": walk}]
    snowman(img, f)
    put(img, sprite(**a[2]), a[0], a[1])
    put(img, sprite(**b[2], hat="g"), b[0], b[1])
    ground(img)
    return img


if __name__ == "__main__":
    for name, frame in (("solo", solo), ("duo", duo)):
        strip = Image.new("RGBA", (W, H * FRAMES))
        for f in range(FRAMES):
            strip.paste(frame(f), (0, f * H))
        strip.resize((W * SCALE, H * FRAMES * SCALE), Image.NEAREST).save(OUT / f"{name}.png", optimize=True)
