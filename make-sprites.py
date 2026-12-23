#!/usr/bin/env python3
"""Zeichnet alle Szenen als Sprite-Streifen files/*.png und dazu files/style.css (braucht Pillow).

Jede Szene dauert LENGTH Sekunden und faengt und hoert in derselben Grundstellung auf.
Deshalb kann vibe.py sie in beliebiger Reihenfolge abspielen. Danach folgt noch TAIL
Sekunden Stillstand, falls der Wechsel etwas spaeter kommt.
Neue Szene: Funktion schreiben, unten in SCENES eintragen, Script starten.
"""
import math
import random
from pathlib import Path
from PIL import Image

OUT = Path(__file__).resolve().parent / "files"
W, H, SCALE = 100, 16, 2         # 100x16 grosse Pixel, aber auf halbe Pixel genau bewegt
FPS, LENGTH, TAIL = 24, 8, 1     # LENGTH steht auch in vibe.py
FRAMES = FPS * (LENGTH + TAIL)
GROUND = 14
ALONE, ME, BRO, MID = 44, 22, 66, 50      # Grundstellungen (linker Rand vom Clawd)

COL = {"o": (217, 119, 87, 255), "k": (25, 20, 20, 255), "b": (74, 144, 200, 255), "g": (88, 176, 104, 255),
       "w": (245, 249, 255, 255), "s": (200, 218, 238, 255)}
HAT = ["......w.....", "....bbbb....", "...wwwwww..."]
SNOWCAP = ["....wwww....", "...wwwwww...", "...wwwwww..."]
BODY = ["..oooooooo..", "..okooooko..", "oooooooooooo", "..oooooooo.."]
BLINK = ["..oooooooo..", "..oooooooo..", "oooooooooooo", "..oooooooo.."]
CHEER = ["o.oooooooo.o", "oookooookooo", "..oooooooo..", "..oooooooo.."]
LEGS = [["..o.o..o.o..", "..o.o..o.o.."], ["..o.o..o.o..", "..o......o.."],
        ["..o.o..o.o..", "....o..o...."]]


# --- Zeichnen ---

def dot(img, x, y, c="w"):
    img.paste(COL[c], (round(x * SCALE), round(y * SCALE), round(x * SCALE) + SCALE, round(y * SCALE) + SCALE))


def ball(img, cx, r, cy=None):
    cy = GROUND - r if cy is None else cy
    n = math.ceil(r)
    for y in range(-n, n):
        for x in range(-n, n):
            if (x + .5) ** 2 + (y + .5) ** 2 <= r * r:
                dot(img, cx + x, cy + y, "s" if x + y + 1 > r * .6 else "w")


def splash(img, cx, cy, t, n=10):
    """Schnee spritzt weg, t = Sekunden seit dem Aufprall."""
    if 0 <= t < .7:
        for i in range(n):
            a = math.tau * (i + .5) / n
            dot(img, cx + math.cos(a) * t * 16, cy + math.sin(a) * t * 11 + t * t * 12)


def snowfall(t):
    img = Image.new("RGBA", (W * SCALE, H * SCALE))
    rnd = random.Random(7)
    for _ in range(21):          # ganze Umlaeufe pro Szene, damit es beim Wechsel nicht springt
        x, y, n, p = rnd.randrange(W), rnd.random() * H, rnd.choice((2, 2, 3)), rnd.random() * 6.28
        dot(img, x + math.sin(p + t / LENGTH * math.tau * 2) * 1.5, (y + t / LENGTH * n * H) % H, rnd.choice("ws"))
    return img


def ground(img):                 # verdeckt auch den eingesunkenen Clawd
    for gx in range(W):
        top = GROUND - (math.sin(gx * .35) + math.sin(gx * .13) > 1.1)
        for y in range(top, H):
            dot(img, gx, y, "w" if y == top else "s")


class Clawd:
    def __init__(self, x, hat="b"):
        self.x, self.hat = x, hat
        self.up, self.rot, self.legs, self.body, self.snowcap = 0, 0, 0, BODY, False

    def draw(self, img):
        top = SNOWCAP if self.snowcap else HAT
        rows = [r.replace("b", self.hat) for r in top] + self.body + LEGS[self.legs]
        spr = Image.new("RGBA", (12, len(rows)))
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c != ".":
                    spr.putpixel((x, y), COL[c])
        spr = spr.resize((spr.width * SCALE, spr.height * SCALE), Image.NEAREST)
        if self.rot % 360:
            spr = spr.rotate(-self.rot, expand=True)
        layer = Image.new("RGBA", img.size)
        layer.paste(spr, (round((self.x + 6) * SCALE - spr.width / 2),
                          round((GROUND - self.up) * SCALE - spr.height)))
        img.alpha_composite(layer)


# --- Bewegen ---

def path(t, *points):
    """Position zur Zeit t auf einem Weg aus (Zeit, Wert)."""
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t < t1:
            return v0 + (v1 - v0) * max(0, t - t0) / (t1 - t0)
    return points[-1][1]


def walk(c, t, *points):
    dx = path(t, *points)
    if abs(path(t + .02, *points) - dx) > .01:
        c.legs = 1 + int(t * 7) % 2
    c.x += dx


def hop(t, height=3, every=.5):
    return height * abs(math.sin(math.pi * t / every))


def blink(c, t, *times):
    if any(x <= t < x + .15 for x in times):
        c.body = BLINK


def shake(c, img, t):
    c.x += math.sin(t * 40)
    c.body = BLINK
    for i in range(4):
        dot(img, c.x + (-3 if i % 2 else 14) + (t * 9 + i) % 3, 4 + (t * 14 + i * 3) % 9)


# --- Was ein Clawd fuer sich allein macht. d = Richtung, r = wie weit er darf ---

def stroll(c, img, t, d, r):
    walk(c, t, (.3, 0), (1.9, d * r), (3, d * r), (5.2, -d * r * .7), (6, -d * r * .7), (7.3, 0))
    blink(c, t, 2.3, 2.6, 5.5)


def snowball_jump(c, img, t, d, r):
    """Rollt einen Ball, springt drauf und steckt im Schnee."""
    far, size = d * (r - 7), path(t, (.2, 1), (2.2, 3.4))
    bx = c.x + 6 + far + d * 9.5
    if t < 2.8:
        walk(c, t, (.2, 0), (2.2, far))
        ball(img, c.x + 6 + d * (6 + size), size)
        blink(c, t, 2.4)
    elif t < 3.5:
        p = (t - 2.8) / .7
        c.x, c.up, c.rot = c.x + far + d * 9.5 * p, 18 * p * (1 - p), d * 360 * p
        ball(img, bx, 3.4)
    elif t < 5:
        c.x, c.up, c.snowcap = bx - 6, -2, True
        blink(c, t, 4, 4.3)
        splash(img, bx, 10, t - 3.5)
    elif t < 5.7:
        c.x = bx - 6
        shake(c, img, t)
    else:
        walk(c, t, (5.7, far + d * 9.5), (7.4, 0))


def salto(c, img, t, d, r):
    for start, spin in ((1, d), (2.4, -d), (4.6, d * 2)):
        if start <= t < start + .9:
            p = (t - start) / .9
            c.up, c.rot = 9 * p * (1 - p), spin * 360 * p
    if 3.4 < t < 4.4 or 5.6 < t < 6.6:
        c.body, c.up = CHEER, hop(t) if t < 6.5 else 0
    blink(c, t, .5, 7.2)


def burrow(c, img, t, d, r):
    """Taucht im Schnee unter und kommt woanders wieder raus."""
    c.x += path(t, (1.6, 0), (3, d * r), (4.8, d * r), (6.2, 0))
    c.up = path(t, (.8, 0), (1.4, -12), (3.2, -12), (3.5, 3), (3.8, 0), (4.3, 0), (4.8, -12), (6.4, -12), (6.7, 3), (7, 0))
    if 1.4 < t < 3.2 or 4.8 < t < 6.4:       # wandernder Schneehuegel
        for x in range(-3, 4):
            for y in range(2 - (abs(x) > 1)):
                dot(img, c.x + 6 + x, GROUND - 2 - y + math.sin(t * 20) * .5)
    c.snowcap = 3.2 <= t < 4.3 or 6.4 <= t < 7.2
    for start in (1.2, 3.2, 4.6, 6.4):
        splash(img, c.x + 6, 11, t - start, 8)
    blink(c, t, .4, 3.9)


def cartwheel(c, img, t, d, r):
    c.x += path(t, (.6, 0), (2.2, d * r), (3.8, d * r), (5.4, 0))
    if .6 < t < 2.2 or 3.8 < t < 5.4:
        p = (t - .6) / 1.6 if t < 3 else 1 - (t - 3.8) / 1.6
        c.rot, c.up = d * 360 * p, 2 * abs(math.sin(p * math.tau))
    elif 2.3 < t < 3.3 or 5.5 < t < 6.5:
        c.body = CHEER
    blink(c, t, 3.5, 7)


def nap(c, img, t, d, r):
    """Schlaeft ein und wird eingeschneit."""
    if 1 < t < 5.6:
        c.body, c.up, c.snowcap = BLINK, -1, t > 3.2
        for i in range(2):
            p = (t * .5 + i / 2) % 1
            x, y = c.x + 12 + p * 4, 6 - p * 6
            for dx, dy in ((0, 0), (1, 0), (2, 0), (1, 1), (0, 2), (1, 2), (2, 2)) if p > .4 else ((0, 0),):
                dot(img, x + dx, y + dy, "s")
    elif 5.6 <= t < 5.9:
        c.up, c.snowcap = hop(t - 5.6, 3, .3), True
    elif 5.9 <= t < 6.6:
        shake(c, img, t)
    blink(c, t, .4, .75)


def dance(c, img, t, d, r):
    if .5 < t < 6.5:
        c.x += d * 3 * math.sin((t - .5) * math.pi)
        c.up, c.legs = hop(t - .5, 1.5), 1 + int(t * 4) % 2
        c.body = CHEER if int(t * 2) % 4 < 2 else BODY
        c.rot = 8 * math.sin((t - .5) * math.tau)


def catch(c, img, t, d, r):
    """Springt nach einer dicken Schneeflocke."""
    walk(c, t, (.3, 0), (1, d * r * .4), (2.2, d * r * .4), (3.2, d * r), (6, d * r), (7.4, 0))
    fx, fy = c.x + 6 + math.sin(t * 3), path(t, (0, -2), (4.2, 2))
    for start in (1.3, 3.5, 4.2):
        if start <= t < start + .5:
            c.up, c.body = hop(t - start, 4), CHEER
    if t < 4.45:
        for dx, dy in ((0, -1), (-1, 0), (0, 0), (1, 0), (0, 1)):
            dot(img, fx + dx, fy + dy, "w" if dx or dy else "s")
    elif t < 5.6:
        c.body, c.up = CHEER, hop(t - 4.7, 2) if 4.7 < t < 5.2 else c.up
    splash(img, fx, 2, t - 4.45, 6)


ACTS = [stroll, snowball_jump, salto, burrow, cartwheel, nap, dance, catch]


# --- Szenen: zeichnen in img und bewegen me und bro ---

def alone(act, d):
    return lambda img, t, me, bro: act(me, img, t, d, 24)


def both(mine, d1, other, d2, delay):
    """Jeder macht sein eigenes Ding, der Bro etwas versetzt."""
    def scene(img, t, me, bro):
        mine(me, img, t, d1, 14)
        other(bro, img, max(0, t - delay), d2, 14)
    return scene


def lob(img, a, b, t, r=1.5, height=20):
    """Schneeball fliegt in 0,9 s von a nach b."""
    if 0 <= t < .9:
        p = t / .9
        ball(img, a.x + 6 + (b.x - a.x) * p, r, 6 - height * p * (1 - p))


def leapfrog(img, t, me, bro):
    """Bockspringen: erst springt einer, dann der andere."""
    walk(me, t, (.2, 0), (1.2, 12), (1.4, 12), (2.3, 38), (3.6, 38), (3.7, 38), (4.9, 38), (7.2, 0))
    walk(bro, t, (.4, 0), (1.4, -13), (3.6, -13), (4.5, -40), (5.2, -40), (7.4, 0))
    if 1.4 < t < 2.3:
        me.up, me.legs = 32 * (p := (t - 1.4) / .9) * (1 - p), 0
        bro.up, bro.body = -3, BLINK
    if 2.5 < t < 3.3:
        me.body = CHEER
    if 3.6 < t < 4.5:
        bro.up, bro.legs = 9 * (p := (t - 3.6) / .9) * (1 - p), 0
        bro.rot = -360 * p
    if 4.6 < t < 5.2:
        bro.body = CHEER


def chase(img, t, me, bro):
    """Fangen: links raus, und jeder kommt von seiner Seite zurueck."""
    if t < 3.4:
        walk(me, t, (.9, 0), (2.2, -36))
        walk(bro, t, (.4, 0), (3.2, -80))
    else:
        walk(me, t, (3.6, -36), (5, 0))
        walk(bro, t, (4.2, 36), (6, 0))
    if .5 < t < .9:
        me.body, me.up = CHEER, hop(t - .5, 3, .4)
    if 6.2 < t < 7.2:
        bro.body, bro.up = CHEER, hop(t - 6.2, 2)
    blink(me, t, 6.4, 6.7)


def snowman(img, t, me, bro):
    walk(me, t, (.2, 0), (1.3, 11), (6.5, 11), (7.7, 0))
    walk(bro, t, (.4, 0), (1.4, -11), (6.3, -11), (7.5, 0))
    sink = max(0, t - 6.3) * 12
    if t > 1.4:
        ball(img, MID, path(t, (1.4, 1), (2.2, 4)), 10.5 + sink)
    if t > 2.5:
        ball(img, MID, 2.7, path(t, (2.5, -3), (3, 4.5)) + sink)
    if t > 3.4:
        for x, y, c in ((-2, 3.5, "k"), (1, 3.5, "k"), (-.5, 9, "k"), (-.5, 11, "k"), (-1, 5, "o"), (0, 5, "o")):
            dot(img, MID + x, y + sink, c)
    if 1.3 < t < 3.4:
        for c, shift in ((me, 0), (bro, .25)):
            c.body = CHEER if (t + shift) % .5 < .25 else BODY
    elif 3.7 < t < 6:
        me.body = bro.body = CHEER
        me.up, bro.up = hop(t), hop(t + .2, 3, .4)


def high_five(img, t, me, bro):
    walk(me, t, (.3, 0), (1.8, 15), (5, 15), (6.8, 0))
    walk(bro, t, (.8, 0), (2.1, -16), (4.6, -16), (7, 0))
    if 2.3 < t < 2.9:
        me.up = bro.up = hop(t - 2.3, 5, .6)
    if 2.2 < t < 3.2:
        me.body = bro.body = CHEER
    splash(img, MID, 3, t - 2.6, 8)
    if 3.4 < t < 4.2:
        me.up, me.rot = 9 * (p := (t - 3.4) / .8) * (1 - p), -360 * p
        bro.body = CHEER
    blink(bro, t, 3.3, 7.4)


def arrive(img, t, me, bro):
    me.x = ALONE
    walk(me, t, (.8, 0), (2.8, ME - ALONE))
    walk(bro, t, (.2, 36), (3.5, 0))
    if 3.6 < t < 6:
        me.body = bro.body = CHEER
        me.up, bro.up = hop(t), hop(t + .2, 3, .4)


def leave(img, t, me, bro):
    if .3 < t < 1.6:
        me.body = CHEER if t % .5 < .25 else BODY
        bro.body = CHEER if t % .4 < .2 else BODY
    walk(bro, t, (1.8, 0), (5.3, 36))
    walk(me, t, (4.4, 0), (6.6, ALONE - ME))


def knockdown(mine):
    """Gezielter Wurf: mine = ich werfe, sonst trifft es mich."""
    def scene(img, t, me, bro):
        a, b, d = (me, bro, 1) if mine else (bro, me, -1)
        if t < 1:
            a.body, a.up = CHEER, hop(t, 1.5, .25)
            blink(b, t, .4)
        lob(img, a, b, t - 1, 2.4, 16)
        splash(img, b.x + 6, 7, t - 1.9, 16)
        if 1.9 <= t < 4.6:                               # liegt flach
            b.snowcap, b.body, b.rot = True, BLINK, d * path(t, (1.9, 0), (2.15, 90), (4.3, 90), (4.6, 0))
            b.x += d * path(t, (1.9, 0), (2.15, 4), (4.3, 4), (4.6, 0))
            a.body, a.up = CHEER, hop(t)
        elif 4.6 <= t < 5.6:
            b.snowcap = t < 5
            shake(b, img, t)
        blink(b, t, 6, 6.3)
    return scene


SCENES = {f"solo{i or ''}": alone(act, 1 if i % 2 else -1) for i, act in enumerate(ACTS)}
DUOS = [leapfrog, chase, snowman, high_five]
_rnd = random.Random(3)
for _i, _act in enumerate(ACTS):     # jeder kommt bei beiden dran, aber nie gleichzeitig dasselbe
    DUOS.append(both(_act, _rnd.choice((1, -1)), ACTS[(_i + 3) % len(ACTS)], _rnd.choice((1, -1)), _rnd.choice((0, .3, .6))))
SCENES |= {f"duo{i or ''}": scene for i, scene in enumerate(DUOS)}
SCENES |= {"arrive": arrive, "leave": leave, "throw": knockdown(True), "hit": knockdown(False), "snowman": snowman}


def frame(name, t):
    img = snowfall(t)
    single = name.startswith("solo")
    me, bro = Clawd(ALONE if single else ME), Clawd(BRO, "g")
    SCENES[name](img, t, me, bro)
    me.draw(img)
    if not single:
        bro.draw(img)
    ground(img)
    return img


CSS = """/* Erzeugt von make-sprites.py, nicht von Hand aendern.
   Jede Szene hat {frames} Bilder a {w}x{h}, {fps} pro Sekunde. */
#custom-vibebro {{
  min-width: {w}px;
  min-height: 24px;
  margin: 0 4px;
  padding: 0;
  border-radius: 8px;
  background-color: #1a1a1a;
  background-image: url("solo.png");
  background-repeat: no-repeat;
}}
"""
# Eigener Animationsname pro Szene, damit jede beim Umschalten von vorne beginnt
RULE = """@keyframes vibebro-{name} {{ from {{ background-position: 0 0; }} to {{ background-position: 0 -{end}px; }} }}
#custom-vibebro.{name} {{
  background-image: url("{name}.png");
  animation: vibebro-{name} {time}s steps({steps}) 1 forwards;
}}
"""


if __name__ == "__main__":
    w, h, css = W * SCALE, H * SCALE, []
    for name in SCENES:
        strip = Image.new("RGBA", (w, h * FRAMES))
        for f in range(FRAMES):
            strip.paste(frame(name, f / FPS), (0, f * h))
        strip.quantize(16, Image.Quantize.FASTOCTREE).save(OUT / f"{name}.png", optimize=True)
        css.append(RULE.format(name=name, end=(FRAMES - 1) * h, steps=FRAMES - 1, time=round((FRAMES - 1) / FPS, 4)))
    (OUT / "style.css").write_text(CSS.format(w=w, h=h, frames=FRAMES, fps=FPS) + "".join(css))
