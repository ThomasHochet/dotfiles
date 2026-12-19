#!/usr/bin/env python3
"""Extra animated wallpapers, drawn in code. They go into the collection of ../wallpaper.
  scenes.py NAME... | all            render to ~/.local/share/neon/wall/library/NAME.{mp4,png}
  scenes.py NAME --preview X.png [--t SECONDS]
  scenes.py list
Every motion repeats a whole number of times in LOOP seconds, so the videos loop seamlessly.
"""
import argparse, math, multiprocessing, os, random, re, subprocess, sys

import cairo
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette
from girl import Girl, curve, ease

LOOP, FPS, W, H = 16, 30, 2520, 1680  # design size; scaled to cover the real screen
TAU = 2 * math.pi


def col(h):
    return palette.unit(h)


def osc(t, k, ph=0.0):
    return math.sin(TAU * (k * t / LOOP + ph))


def trace(c, pts, close=True):
    c.new_path()
    for p in pts:
        c.line_to(*p)
    if close:
        c.close_path()


def fill(c, pts, h, a=1.0):
    trace(c, pts)
    c.set_source_rgba(*col(h), a)
    c.fill()


def line(c, pts, h, w=2.0, a=1.0, glow=0):
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for k in range(glow, 0, -1):
        trace(c, pts, False); c.set_source_rgba(*col(h), a * .10); c.set_line_width(w + k * 7); c.stroke()
    trace(c, pts, False); c.set_source_rgba(*col(h), a); c.set_line_width(w); c.stroke()


def vertical(c, stops, y0=0, y1=H):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for q, h in stops:
        g.add_color_stop_rgb(q, *col(h))
    c.set_source(g); c.rectangle(-W, y0, 3 * W, y1 - y0); c.fill()


def light(c, x, y, r, h, a=1.0, sx=1.0, add=True):
    """Soft round light."""
    c.save(); c.translate(x, y); c.scale(sx, 1)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, r)
    for q in range(9):
        g.add_color_stop_rgba(q / 8, *col(h), a * (1 - q / 8) ** 2.2)
    if add:
        c.set_operator(cairo.OPERATOR_ADD)
    c.set_source(g); c.arc(0, 0, r, 0, 7); c.fill(); c.restore()


def dot(c, x, y, r, h, a=1.0):
    c.new_path(); c.arc(x, y, r, 0, 7); c.set_source_rgba(*col(h), a); c.fill()


def text(c, s, x, y, size, h, a=1.0, bold=True, vertical_=False, font="Noto Sans CJK JP"):
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size); c.set_source_rgba(*col(h), a)
    for i, part in enumerate(s if vertical_ else [s]):
        c.move_to(x, y + i * size * 1.12); c.show_text(part)


def city(c, r, y, lo, hi, body, lights, lit=.2, wmin=50, wmax=150, x0=0, x1=W, step=17):
    """Row of blocks with lit windows; stays inside x0..x1 so that it can be tiled."""
    x = x0
    while x < x1:
        w = min(r.randint(wmin, wmax), x1 - x)
        h = r.randint(lo, hi)
        c.rectangle(x, y - h, w + 1, h + H); c.set_source_rgb(*col(body)); c.fill()
        if r.random() < .3 and w > 40:
            c.rectangle(x + w / 2, y - h - 50, 3, 50); c.fill()
        for wy in range(int(y - h + 14), int(y), step):
            for wx in range(int(x + 10), int(x + w - 10), step - 3):
                if r.random() < lit:
                    c.rectangle(wx, wy, 6, 8); c.set_source_rgba(*col(r.choice(lights)), r.uniform(.35, .95)); c.fill()
        x += w


def title(c, kanji, name, sub, x, y, h, accent):
    text(c, kanji, x, y, 74, h, .95, True, True, "Noto Serif CJK JP")
    n = len(kanji) * 74 * 1.12
    line(c, [(x + 96, y - 66), (x + 96, y - 66 + n)], accent, 3)
    text(c, name, x + 116, y - 40, 22, accent, 1, True, font="JetBrainsMono Nerd Font")
    text(c, sub, x + 116, y - 8, 18, h, .75, False)


class Scene:
    def __init__(self):
        self.r = random.Random(self.seed)
        self.base = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        self.still(cairo.Context(self.base))

    def frame(self, c, t):
        c.set_source_surface(self.base); c.paint()
        self.move(c, t)


# ---------------------------------------------------------------- 星鯨
class StarWhale(Scene):
    """A whale made of constellations passes over the sleeping city."""
    seed = 5

    def still(self, c):
        r = self.r
        vertical(c, [(0, "#02040f"), (.45, "#07183a"), (.75, "#14406a"), (.92, "#3a7f98"), (1, "#3a7f98")])
        for _ in range(60):  # milky way
            q = r.random()
            light(c, q * W * 1.1 - 100, 900 - q * 800 + r.gauss(0, 90), r.uniform(120, 330), r.choice(["#1c3f7a", "#3a2a78", "#14607a"]), .16)
        for _ in range(1500):
            y = r.random() ** 1.5 * 1250
            dot(c, r.random() * W, y, r.choice([.8, 1, 1.3, 2]), r.choice(["#ffffff", "#bfe6ff", "#ffd9f0"]), r.uniform(.25, .9) * (1 - y / 1500))
        self.tw = [(r.random() * W, r.random() * 900, r.random(), r.choice([1, 2, 3])) for _ in range(70)]
        city(c, r, 1480, 60, 250, "#0d2c4a", ["#7fd8ff", "#ffe2a8"], .06, 50, 130)
        light(c, W / 2, 1500, 900, "#2c8aa8", .35, 2)
        city(c, r, 1600, 60, 300, "#071a31", ["#ffd08a", "#8fe9ff", "#ff8fc0"], .13, 70, 170)
        self.stars = []  # constellation on the body: (u along it, v across it)
        while len(self.stars) < 64:
            p = (r.uniform(.04, .93), r.uniform(-.85, .75))
            if all(math.hypot((p[0] - q[0]) * 5, p[1] - q[1]) > .24 for q in self.stars):
                self.stars.append(p)
        self.links = [(i, j) for i, p in enumerate(self.stars) for j in sorted(range(len(self.stars)), key=lambda j: math.hypot((p[0] - self.stars[j][0]) * 5, p[1] - self.stars[j][1]))[1:3] if i < j]
        self.motes = [(r.random(), r.random(), r.random(), r.uniform(1.5, 4)) for _ in range(150)]
        self.fish = [(r.uniform(-.15, 1.15), r.uniform(-1, 1), r.random()) for _ in range(46)]

    @staticmethod
    def half(u, top):
        """Half thickness of the body: round head, long taper to the tail."""
        u, big = min(1, max(0, u)), 196 if top else 202
        if u < .3:
            return big * (1 - (1 - u / .3) ** 2.4) ** .6
        return 18 + (big - 18) * math.cos(math.pi / 2 * (u - .3) / .7) ** (1.15 if top else 1.6)

    def at(self, u, v, t):
        """Point of the body: u 0 nose .. 1 tail, v -1 back .. 1 belly."""
        bend = (10 + 120 * u ** 2) * math.sin(TAU * (2 * t / LOOP - u * .55)) - 90 * u
        x = 480 + 1480 * u + 45 * osc(t, 1)
        return x, 690 + bend + 34 * osc(t, 2, .2) + v * self.half(u, v < 0)

    def move(self, c, t):
        for x, y, p, k in self.tw:
            a = .5 + .5 * osc(t, k, p)
            light(c, x, y, 14, "#cfeaff", a); dot(c, x, y, 1.8, "#ffffff", a)
        for k in range(4):  # beams of light falling through the body
            x = 680 + k * 230 + 60 * osc(t, 1, k * .21)
            g = cairo.LinearGradient(0, 780, 0, 1600)
            g.add_color_stop_rgba(0, *col("#6fe8ff"), 0); g.add_color_stop_rgba(.22, *col("#6fe8ff"), .13 + .05 * osc(t, 2, k * .3)); g.add_color_stop_rgba(1, *col("#6fe8ff"), 0)
            trace(c, [(x, 780), (x + 90, 780), (x + 10 - 80, 1600), (x - 290, 1600)]); c.set_source(g); c.fill()
        light(c, 1150, 700, 900, "#2a8fd0", .42, 1.35)
        n = 150
        back = [self.at(i / n, -1, t) for i in range(n + 1)]
        belly = [self.at(i / n, 1, t) for i in range(n + 1)]
        # flukes
        (x, y), (px, py) = self.at(1, 0, t), self.at(.94, 0, t)
        a = math.atan2(y - py, x - px); flap = osc(t, 2, -.62)
        for s, dark in ((1, "#0d3263"), (-1, "#14508c")):
            tip = (300, s * (150 + 45 * flap) - 40 * flap)
            f = curve([(-40, -14), (60, s * 20), (170, s * 70), tip, tip, (235, s * 62), (170, s * 8), (170, 0), (-40, 14)], True)
            f = [(x + p * math.cos(a) - q * math.sin(a), y + p * math.sin(a) + q * math.cos(a)) for p, q in f]
            fill(c, f, dark); line(c, f, "#7fe9ff", 2.5, .8, 2)
        self.fin(c, t, .30, .55, "#0a2850", .35, .06)  # far fin
        body = back + belly[::-1]
        g = cairo.LinearGradient(0, 480, 0, 920)
        for q, h in ((0, "#0a2350"), (.5, "#16528f"), (.8, "#4aa6cf"), (1, "#b5f0f5")):
            g.add_color_stop_rgb(q, *col(h))
        trace(c, body); c.set_source(g); c.fill()
        c.save(); trace(c, body); c.clip()
        for k in range(9):  # throat grooves
            v = .34 + k * .075
            line(c, [self.at(.03 + i * .02 + k * .004, v + .02 * math.sin(i * .4), t) for i in range(21)], "#0c3a68", 3, .55)
        for k in range(3):  # nebula inside
            x, y = self.at(.2 + k * .24, -.25, t)
            light(c, x, y, 210, ["#8a4dff", "#ff5fb8", "#39d0ff"][k], .30 + .08 * osc(t, 1, k * .3), 1.5)
        c.restore()
        pulse = lambda u: max(0, math.sin(TAU * (3 * t / LOOP - u * 1.3))) ** 3  # noqa: E731
        P = [self.at(u, v, t) for u, v in self.stars]
        for i, j in self.links:
            q = pulse(self.stars[i][0])
            line(c, [P[i], P[j]], "#9ff0ff", 1.6 + q, .30 + .6 * q)
        for (u, v), (x, y) in zip(self.stars, P):
            q = pulse(u)
            light(c, x, y, 16 + 22 * q, "#b8f4ff", .6 + .4 * q); dot(c, x, y, 2.6 + 1.6 * q, "#ffffff")
        line(c, back, "#8ff0ff", 3.5, .95, 3); line(c, belly, "#8ff0ff", 2, .5)
        x, y = self.at(.135, .22, t)  # eye and mouth
        shut = max(0, 1 - abs(t - 10) / .22)
        line(c, [self.at(.012 + i * .0125, .10 + .012 * i + .10 * math.sin(i / 8 * 3), t) for i in range(9)], "#072042", 5, .9)
        c.save(); c.translate(x, y); c.scale(1, 1 - .92 * shut); dot(c, 0, 0, 17, "#041430"); dot(c, -2, -1, 11, "#ffd98a"); dot(c, -3, -1, 5, "#041430"); dot(c, -6, -5, 3, "#ffffff"); c.restore()
        self.fin(c, t, .27, .62, "#14508c", 0, 0)
        for u, v, p in self.fish:  # a shoal of light around it
            x, y = self.at(min(1, max(0, u)), 0, t)
            x += (u - min(1, max(0, u))) * 1500 + 50 * osc(t, 1, p); y += v * 330 + (70 if v > 0 else -70) + 24 * osc(t, 2, p)
            w = 5 * osc(t, 12, p)
            light(c, x, y, 22, "#7fe9ff", .5); fill(c, [(x - 15, y), (x, y - 5), (x + 10, y), (x + 20, y - 6 + w), (x + 20, y + 6 + w), (x + 10, y), (x, y + 5)], "#dffaff", .95)
        for a, b, p, s in self.motes:
            q = (t / LOOP + p) % 1
            light(c, a * W + 30 * osc(t, 2, p), 1500 - (b * 700 + q * 500), s * 4, "#8feaff", math.sin(math.pi * q) * .8)
        # somebody on the roof with a lantern
        fill(c, [(0, H), (0, 1500), (560, 1500), (560, 1530), (600, 1530), (600, H)], "#030b18")
        line(c, [(90, 1500), (90, 1300)], "#030b18", 8); line(c, [(50, 1330), (130, 1330)], "#030b18", 5); line(c, [(62, 1360), (118, 1360)], "#030b18", 5)
        lx, ly = 452 + 5 * osc(t, 3), 1424
        light(c, lx, ly, 190, "#ffb85c", .62 + .06 * osc(t, 5))
        person(c, 400, 1502, 1.15, "#030b18", t); line(c, [(408, 1418), (440, 1402), (lx, ly - 12)], "#030b18", 6)
        fill(c, [(lx - 9, ly - 12), (lx + 9, ly - 12), (lx + 12, ly + 12), (lx - 12, ly + 12)], "#ffdf9c")
        title(c, "星鯨", "STAR WHALE", "都市の上を泳ぐ夢", 130, 230, "#dff6ff", "#6fe8ff")

    def fin(self, c, t, u, v, h, ph, dx):
        x, y = self.at(u + dx, v, t); a = math.radians(62 + 20 * osc(t, 2, .1 + ph))
        f = curve([(-10, -62), (150, -50), (330, 10), (400, 60), (400, 60), (270, 64), (120, 56), (-10, 60)], True)
        f = [(x + p * math.cos(a) - q * math.sin(a), y + p * math.sin(a) + q * math.cos(a)) for p, q in f]
        fill(c, f, h); line(c, f, "#7fe9ff", 2.5, .75, 2)


def person(c, x, y, k, h, t, skirt=True):
    """Tiny standing figure seen from behind; y is the ground."""
    P = lambda pts: [(x + p * k, y + q * k) for p, q in pts]  # noqa: E731
    w = 5 * osc(t, 3)
    fill(c, P([(-10, 0), (-9, -38), (-1, -38), (-3, 0)]), h); fill(c, P([(3, 0), (1, -38), (9, -38), (10, 0)]), h)
    fill(c, P(curve([(-11, -84), (11, -84), (15, -60), (21 + w, -30), (21 + w, -30), (-19 + w, -30), (-19 + w, -30), (-15, -60)], True)), h)
    dot(c, x, y - 98 * k, 13 * k, h)
    fill(c, P(curve([(-14, -104), (0, -114), (14, -104), (16, -88), (20 + w, -74), (4, -80), (-13, -82)], True)), h)


# ---------------------------------------------------------------- 終電
class LastTrain(Scene):
    """Kairo on the last train home, rain on the window."""
    seed = 12
    WIN = (250, 250, 2020, 900)

    def still(self, c):
        r = self.r
        self.layers = []
        signs = 2 * ["電脳街", "薬局", "拉麺", "酒場", "夢", "宿泊", "占い", "二四時", "雨宿り", "修理", "深夜喫茶"]
        r.shuffle(signs)
        for n, (lo, hi, body, lit, y, speed, wmax) in enumerate([(160, 420, "#1d1440", .16, 1000, 1, 130), (220, 620, "#120b2c", .22, 1080, 2, 210), (120, 560, "#08051a", .20, 1180, 5, 320)]):
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); k = cairo.Context(s)
            if n < 2:
                city(k, r, y, lo, hi, body, ["#ff5fb0", "#59e6ff", "#ffc36b", "#b58cff"], lit, 80, wmax)
            else:  # close blocks with gaps between them
                x = 0
                while x < W - 330:
                    w = r.randint(190, 320)
                    city(k, r, y, lo, hi, body, ["#ff5fb0", "#59e6ff", "#ffc36b"], .12, w, w, x, x + w, 26); x += w + r.randint(160, 420)
            for i in range((0, 7, 5)[n]):
                x, yy = 80 + i * (W - 240) / (7, 7, 5)[n] + r.randint(0, 100), r.randint(480, 700)
                word, h, size = signs.pop(), r.choice(["#ff2e88", "#29f0ff", "#ffb347", "#b07bff"]), (0, 44, 72)[n]
                hh = len(word) * size * 1.12 + size * .5
                light(k, x + size / 2, yy + hh / 2, hh * .95, h, .5, .8)
                k.rectangle(x - size * .25, yy, size * 1.5, hh); k.set_source_rgba(*col("#0a0618"), .95); k.fill_preserve(); k.set_source_rgb(*col(h)); k.set_line_width(3 + n); k.stroke()
                text(k, word, x, yy + size * 1.05, size, "#fff2fa" if i % 2 else h, 1, True, True)
            self.layers.append((s, speed))
        self.drops = [(r.random(), r.random(), r.random(), r.choice([1, 2, 2, 3])) for _ in range(46)]
        self.beads = [(r.random(), r.random(), r.uniform(1.5, 5)) for _ in range(520)]
        self.rain = [(r.random(), r.random(), r.choice([14, 17, 20])) for _ in range(170)]
        self.girl = Girl(palette.load("neon")["wall"]["girl"], 1640, 860, 232, LOOP)
        # carriage, with a hole where the window is
        self.room = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); k = cairo.Context(self.room)
        vertical(k, [(0, "#0d0a1c"), (.12, "#1b1534"), (.7, "#151029"), (1, "#080612")])
        x, y, w, h = self.WIN
        for xx in (110, 2410):
            line(k, [(xx, 170), (xx, H)], "#2c2350", 3)
        k.rectangle(0, 0, W, 165); k.set_source_rgb(*col("#0a0817")); k.fill()
        for d, hh in ((34, "#2a2150"), (16, "#0a0817")):
            rounded(k, x - d, y - d, w + 2 * d, h + 2 * d, 70 + d); k.set_source_rgb(*col(hh)); k.fill()
        rounded(k, x, y, w, h, 60); k.set_operator(cairo.OPERATOR_CLEAR); k.fill(); k.set_operator(cairo.OPERATOR_OVER)
        rounded(k, x, y, w, h, 60); k.set_source_rgb(*col("#5a4a92")); k.set_line_width(4); k.stroke()
        for i in range(6):  # seat backs
            xx = -60 + i * 450
            rounded(k, xx, 1325, 430, 500, 60); k.set_source_rgb(*col("#4a1440")); k.fill()
            rounded(k, xx + 12, 1337, 406, 480, 50); k.set_source_rgb(*col("#2d0d2c")); k.fill()
            line(k, [(xx + 60, 1400), (xx + 370, 1400)], "#6e2259", 3, .6)
        rounded(k, 760, 44, 1000, 84, 14); k.set_source_rgb(*col("#04030a")); k.fill_preserve(); k.set_source_rgb(*col("#3b3064")); k.set_line_width(4); k.stroke()

    def move(self, c, t):
        x, y, w, h = self.WIN
        shake = 2.2 * osc(t, 24) * (.6 + .4 * osc(t, 3))
        c.save(); rounded(c, x, y, w, h, 60); c.clip()
        vertical(c, [(0, "#0a0724"), (.5, "#2a1152"), (.72, "#7a2470"), (1, "#7a2470")])
        light(c, 1500, 900, 900, "#ff4fa0", .30, 1.6)
        for n, (s, speed) in enumerate(self.layers):
            p = cairo.SurfacePattern(s); p.set_extend(cairo.EXTEND_REPEAT)
            p.set_matrix(cairo.Matrix(1, 0, 0, 1, speed * W * t / LOOP, -shake * .3 * n))
            c.set_source(p); c.rectangle(0, 0, W, H); c.fill()
        for a, b, k in self.rain:
            q = (b + k * t / LOOP) % 1; xx = x - 100 + a * (w + 400) - q * 200; yy = y - 80 + q * (h + 160)
            line(c, [(xx, yy), (xx - 16, yy + 70)], "#c6d8ff", 1.6, .28)
        # cables outside dip past
        for k in range(3):
            line(c, [(xx, 380 + k * 34 + 70 * abs(math.sin(math.pi * (xx / 1260 + 4 * t / LOOP)))) for xx in range(x, x + w + 30, 30)], "#05030f", 5, .9)
        # faint mirror image in the glass
        c.save(); c.push_group(); c.translate(-620, 40); c.scale(.93, .93); self.girl.draw(c, t); c.pop_group_to_source(); c.paint_with_alpha(.16); c.restore()
        for a, b, r in self.beads:
            xx, yy = x + a * w, y + b * h
            dot(c, xx, yy, r, "#cfe2ff", .22); dot(c, xx - r * .3, yy - r * .3, r * .35, "#ffffff", .7)
        for a, b, p, k in self.drops:  # trails blown back by the speed
            q = (p + k * t / LOOP) % 1; pts = []
            for i in range(14):
                z = max(0, q - i * .012); pts.append((x + a * w * 1.3 - z * 620 + 10 * math.sin(z * 40 + p * 9), y - 60 + b * 500 + z * 760))
            line(c, pts, "#d8e6ff", 3, .33); dot(c, *pts[0], 5.5, "#eef5ff", .75)
        c.restore()
        c.set_source_surface(self.room); c.paint()
        # LED line above the window
        c.save(); rounded(c, 768, 50, 984, 72, 10); c.clip()
        msg = "次は 深層駅   NEXT: DEEP LAYER   ◆   終電です   LAST TRAIN TONIGHT   ◆   "
        c.select_font_face("Noto Sans CJK JP", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(44)
        adv = c.text_extents(msg).x_advance
        for k in range(3):
            text(c, msg, 768 - adv * t / LOOP + k * adv, 102, 44, "#ffb347")
        c.set_source_rgba(0, 0, 0, .45)
        for k in range(0, 984, 5):
            c.rectangle(768 + k, 50, 1.5, 72)
        for k in range(0, 72, 5):
            c.rectangle(768, 50 + k, 984, 1.5)
        c.fill(); c.restore(); light(c, 1260, 86, 420, "#ff9a30", .14, 1.6)
        line(c, [(0, 196), (W, 196)], "#8d84b8", 12); line(c, [(0, 192), (W, 192)], "#d9d2ff", 3, .6)
        for k in range(7):  # straps
            a = .10 * osc(t, 3, k * .03) + .035 * osc(t, 8, k * .07); xx = 330 + k * 310
            c.save(); c.translate(xx, 196); c.rotate(a)
            line(c, [(0, 0), (0, 120)], "#3c3168", 15); c.new_path(); c.arc(0, 158, 37, 0, 7); c.set_source_rgb(*col("#d9d2ff")); c.set_line_width(11); c.stroke(); c.restore()
        c.save(); c.translate(0, shake); self.girl.draw(c, t); c.restore()
        # street lights sweep through the carriage
        for k, h in enumerate(("#ff4fa0", "#29d8ff", "#ffb060")):
            q = (4 * t / LOOP + k / 3) % 1
            light(c, W + 700 - q * (W + 1400), 900, 620, h, .17, .7)
        title(c, "終電", "LAST TRAIN", "雨の帰り道", 372, 470, "#fff0f8", "#ff5fa8")


def rounded(c, x, y, w, h, r):
    c.new_path()
    for cx, cy, a in ((x + w - r, y + r, -.5), (x + w - r, y + h - r, 0), (x + r, y + h - r, .5), (x + r, y + r, 1)):
        c.arc(cx, cy, r, a * math.pi, (a + .5) * math.pi)
    c.close_path()


# ---------------------------------------------------------------- 守護機
class SleepingGiant(Scene):
    """An old guardian machine in the grass wakes up for its visitor."""
    seed = 21

    def part(self, c, pts, smooth=False, body=("#4a2c58", "#1c1230"), rim="#ffb27a", d=9):
        """Armour plate, lit from the sun behind it on the left."""
        p = curve(pts, True) if smooth else pts
        ys = [q[1] for q in p]
        fill(c, p, rim)
        c.save(); trace(c, p); c.clip()
        g = cairo.LinearGradient(0, min(ys), 0, max(ys)); g.add_color_stop_rgb(0, *col(body[0])); g.add_color_stop_rgb(1, *col(body[1]))
        c.translate(d, d * .8); trace(c, p); c.set_source(g); c.fill(); c.restore()
        line(c, p + p[:1], "#120a20", 3)

    def still(self, c):
        r = self.r
        vertical(c, [(0, "#2b1a55"), (.3, "#7c3173"), (.55, "#e8636f"), (.75, "#ffb36b"), (1, "#ffd99a")], 0, 1420)
        for _ in range(260):
            y = r.random() ** 2 * 560; dot(c, r.random() * W, y, r.choice([1, 1.4, 2]), "#ffe9f4", .8 * (1 - y / 560))
        light(c, 930, 900, 1000, "#ff9a5a", .55); dot(c, 930, 900, 250, "#fff0c9"); light(c, 930, 900, 420, "#ffd58a", .6)
        self.sky = [(r.uniform(0, W), r.uniform(260, 1040), r.uniform(160, 420), r.uniform(12, 34), r.random(), [r.uniform(.4, 1) for _ in range(7)]) for _ in range(17)]
        for y, amp, h, sd in ((1180, 130, "#b04a72", 1), (1260, 100, "#7a3368", 2), (1330, 60, "#4b2355", 3)):
            rr = random.Random(sd); ph = [rr.uniform(0, 6) for _ in range(4)]
            fill(c, [(0, H)] + [(x, y - amp * (.5 * math.sin(x * .0021 + ph[0]) + .3 * math.sin(x * .0057 + ph[1]) + .12 * math.sin(x * .017 + ph[2]))) for x in range(0, W + 20, 20)] + [(W, H)], h)
        self.giant = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        self.build(cairo.Context(self.giant))
        self.grass = [(r.uniform(-40, W + 40), q, r.uniform(60, 190) * (.5 + q), r.random(), r.choice([0, 0, 1])) for q in sorted(r.random() for _ in range(1500))]
        self.flies = [(r.random() * W, r.uniform(980, 1560), r.random(), r.random()) for _ in range(60)]
        self.birds = [(r.uniform(0, 260), r.uniform(-90, 90), r.random()) for _ in range(11)]

    def build(self, c):
        r, P = self.r, self.part
        m = lambda pts: [(3000 - x, y) for x, y in pts][::-1]  # mirror around x = 1500  # noqa: E731
        line(c, [(1592, 560), (1700, 420), (1744, 250)], "#1c1230", 13); line(c, [(1586, 556), (1694, 416), (1738, 250)], "#ffb27a", 3)
        line(c, [(1408, 556), (1350, 478)], "#1c1230", 13); line(c, [(1350, 478), (1372, 462)], "#1c1230", 6)
        P(c, [(1430, 700), (1570, 700), (1590, 800), (1410, 800)], body=("#2c1a3e", "#150d24"))
        P(c, m([(1010, 900), (1150, 870), (1180, 1090), (1110, 1190), (1000, 1120)])); P(c, [(1010, 900), (1150, 870), (1180, 1090), (1110, 1190), (1000, 1120)])
        P(c, [(1260, 1360), (1210, 1000), (1290, 800), (1420, 750), (1580, 750), (1710, 800), (1790, 1000), (1740, 1360)])
        P(c, [(1300, 830), (1420, 770), (1480, 1010), (1440, 1090), (1290, 1010)], body=("#5c3768", "#2c1a42")); P(c, m([(1300, 830), (1420, 770), (1480, 1010), (1440, 1090), (1290, 1010)]), body=("#5c3768", "#2c1a42"))
        for k in range(4):
            line(c, [(1360, 1130 + k * 45), (1640, 1130 + k * 45)], "#120a20", 5)
        dot(c, 1500, 985, 62, "#120a20"); c.arc(1500, 985, 62, 0, 7); c.set_source_rgb(*col("#8d5a78")); c.set_line_width(7); c.stroke()
        for f in (lambda p: p, m):  # shoulders, knees
            P(c, f([(930, 930), (950, 790), (1080, 700), (1250, 720), (1310, 830), (1240, 930), (1080, 960)]), True, ("#6b4070", "#2a1840"))
            line(c, f([(1000, 860), (1120, 790), (1250, 800)]), "#120a20", 4, .8); line(c, f([(1040, 900), (1150, 850), (1240, 860)]), "#120a20", 3, .6)
            P(c, f([(960, 1460), (990, 1300), (1130, 1200), (1330, 1230), (1470, 1370), (1470, 1480)]), True, ("#55335f", "#1c1230"))
            line(c, f([(1060, 1330), (1180, 1270), (1320, 1310)]), "#120a20", 4, .8)
        # hood, dark face inside it
        P(c, [(1362, 770), (1336, 640), (1384, 530), (1500, 470), (1616, 530), (1664, 640), (1638, 770), (1570, 800), (1430, 800)], body=("#74467a", "#33204a"), d=11)
        fill(c, [(1404, 740), (1392, 640), (1430, 585), (1570, 585), (1608, 640), (1596, 740), (1545, 770), (1455, 770)], "#0d0718")
        line(c, [(1500, 474), (1500, 585)], "#120a20", 4); line(c, [(1384, 560), (1430, 585)], "#120a20", 4); line(c, [(1616, 560), (1570, 585)], "#120a20", 4)
        # forearm and open hand held out to the visitor; the other one rests on the knee
        P(c, [(1000, 1090), (1120, 1100), (1130, 1200), (960, 1290), (850, 1290), (830, 1230)], body=("#5c3768", "#24153a"))
        P(c, curve([(640, 1262), (760, 1240), (900, 1238), (960, 1262), (930, 1320), (780, 1330), (660, 1300)], True), body=("#6b4070", "#2a1840"))
        for k in range(4):
            x = 640 + k * 34; P(c, curve([(x - 40, 1262 + k * 5), (x - 56, 1222 + k * 6), (x - 34, 1216 + k * 6), (x - 8, 1268 + k * 5), (x + 10, 1300 + k * 4), (x - 20, 1300 + k * 4)], True), body=("#7a4a7c", "#33204a"), d=5)
        P(c, [(1890, 1120), (2000, 1110), (1960, 1260), (1850, 1290), (1800, 1250)], body=("#5c3768", "#24153a"))
        P(c, curve([(1760, 1230), (1860, 1220), (1910, 1270), (1860, 1330), (1760, 1320), (1720, 1270)], True), body=("#6b4070", "#2a1840"))
        for x0, x1, y, n in ((960, 1250, 735, 70), (1760, 2020, 730, 60), (1040, 1360, 1225, 60), (1400, 1600, 500, 22)):  # moss and flowers on it
            for _ in range(n):
                x = r.uniform(x0, x1); yy = y + abs(x - (x0 + x1) / 2) ** 2 / ((x1 - x0) * 1.5) + r.uniform(-4, 16)
                line(c, [(x, yy + 16), (x + r.uniform(-12, 12), yy - r.uniform(4, 30))], r.choice(["#5c7a4a", "#88a052", "#3c5a44"]), 4)
                if r.random() < .12:
                    dot(c, x, yy - 18, 6, "#ffd1e2")
        for x, y, n in ((1290, 850, 6), (1700, 840, 8), (1120, 950, 5), (1650, 1010, 4)):  # vines
            for k in range(n):
                yy = y + k * 34; line(c, [(x + 9 * math.sin(k), yy), (x + 9 * math.sin(k + 1), yy + 34)], "#3c5a44", 5)
                fill(c, [(x, yy + 10), (x + 22 * (-1) ** k, yy + 2), (x + 10 * (-1) ** k, yy + 24)], "#6d8c4c")

    def move(self, c, t):
        for x, y, w, h, p, bumps in self.sky:  # clouds drift round once per loop, fading at the turn
            q = (p + t / LOOP) % 1; xx = x + (q - .5) * 420; a = .5 * math.sin(math.pi * q)
            for i, b in enumerate(bumps):
                light(c, xx + (i - 3) * w * .3, y, h * 3 * b, "#ffc6a8", a, w * .28 / h, False)
        q = t / LOOP  # birds cross the sun
        for a, b, p in self.birds:
            x, y = -350 + q * (W + 900) - a, 640 - q * 260 + b; f = 13 * osc(t, 22, p)
            line(c, [(x - 20, y - f), (x - 7, y - 3), (x, y), (x + 7, y - 3), (x + 20, y - f)], "#3a1a44", 4)
        wake = ease((t - 4.5) / 2.2) - ease((t - 12.2) / 1.8)
        breath = 4 * osc(t, 2)
        light(c, 1500, 800, 900, "#ff8a70", .16)
        c.set_source_surface(self.giant, 0, 0); c.paint()
        # eye: one ring, opens like a shutter, then looks down at the visitor
        look = ease((t - 6.6) / .9) - ease((t - 11.6) / .8)
        ex, ey = 1500 - 42 * look, 678 + 16 * look
        if wake > .01:
            light(c, ex, ey, 300, "#5ff5d8", .55 * wake)
            c.save(); c.rectangle(1392, 678 - 92 * wake, 216, 184 * wake); c.clip()
            for rad, wd in ((40, 10), (18, 5)):
                c.new_path(); c.arc(ex, ey, rad, 0, 7); c.set_source_rgb(*col("#b8fff0")); c.set_line_width(wd); c.stroke()
            dot(c, ex, ey, 7, "#ffffff"); c.restore()
        else:
            line(c, [(1450, 682), (1550, 682)], "#2d6a66", 4, .6)
        g = .25 + .12 * osc(t, 4) + .55 * wake
        light(c, 1500, 985, 190, "#5ff5d8", g); dot(c, 1500, 985, 34, "#9dffea", min(1, .25 + g))
        for k, (x, y) in enumerate(((1330, 900), (1670, 900), (1150, 1120), (1850, 1120))):
            line(c, [(x, y), (x, y + 60)], "#8dffe6", 5, wake * (.7 + .3 * osc(t, 6, k * .25)), 3)
        dot(c, 1744, 250, 9, "#ff5a6a", .3 + .7 * (osc(t, 8) > .3)); light(c, 1744, 250, 70, "#ff5a6a", .6 * (osc(t, 8) > .3))
        light(c, 790, 1190, 130, "#5ff5d8", .25 * wake); person(c, 790, 1246 + breath * .0, 1.1, "#1a0e26", t)
        line(c, [(798, 1160), (826, 1150 - 26 * wake), (838, 1136 - 60 * wake)], "#1a0e26", 6)  # waves back
        for x, q, h, p, flower in self.grass:
            y = 1400 + q * 330; w = h * (.20 * osc(t, 2, x / W * 1.1) + .07 * osc(t, 5, p)); k = 3 + 5 * q
            shade = ["#7a3a58", "#58294e", "#3a1c42", "#210f2e"][min(3, int(q * 4))]
            fill(c, [(x - k, y), (x + w * .35 - k * .6, y - h * .55), (x + w, y - h), (x + w * .35 + k * .6, y - h * .55), (x + k, y)], shade)
            if flower and p > .72:
                dot(c, x + w, y - h, 4 + 5 * q, "#ffb3cf" if p > .86 else "#ffe3b0")
        for x, y, p, z in self.flies:
            a = max(0, osc(t, 3, p)); xx, yy = x + 60 * osc(t, 1, z), y + 36 * osc(t, 2, p)
            light(c, xx, yy, 30, "#fff0a0", a * .9); dot(c, xx, yy, 3, "#fffbe0", a)
        title(c, "守護機", "SLEEPING GIANT", "まだ君を覚えている", 130, 230, "#fff1e4", "#ffc27a")


# ---------------------------------------------------------------- 屋上
class RooftopNoon(Scene):
    """White sky, pink planet, a girl and her cat on the ledge. Made for Neon White."""
    seed = 33
    INK, PINK = "#0d0a10", "#ff1f8f"

    def still(self, c):
        r = self.r
        vertical(c, [(0, "#ffffff"), (.45, "#fff6fa"), (.8, "#ffd3e6"), (1, "#ffb3d3")])
        self.planet = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); k = cairo.Context(self.planet)
        x, y, R = 1600, 700, 470
        k.save(); k.arc(x, y, R, 0, 7); k.clip()
        g = cairo.LinearGradient(x - R, y - R, x + R, y + R)
        for q, h in ((0, "#fff3f8"), (.45, "#ff9cc8"), (1, "#f0287f")):
            g.add_color_stop_rgb(q, *col(h))
        k.set_source(g); k.paint()
        k.translate(x, y); k.rotate(-.32)
        for i in range(15):
            yy = -R + i * 66 + r.uniform(-14, 14)
            k.save(); k.scale(1, 1); k.rectangle(-R, yy, 2 * R, r.uniform(5, 30)); k.set_source_rgba(*col(r.choice(["#ffffff", "#ff5aa5", "#d81b74"])), .20); k.fill(); k.restore()
        k.restore()
        k.save(); k.arc(x, y, R, 0, 7); k.clip()
        for i in range(80):
            for j in range(80):
                px, py = x - R + i * 12 + (j % 2) * 6, y - R + j * 12
                d = ((px - x) + (py - y)) / (2 * R) + .12
                if d > .1:
                    dot(k, px, py, min(5.5, d * 8), "#b80f5f", .55)
        k.restore()
        k.arc(x, y, R, 0, 7); k.set_source_rgb(*col(self.INK)); k.set_line_width(5); k.stroke()
        self.rocks = [(r.random(), r.uniform(1.30, 1.95), r.uniform(2, 8), r.choice([1, 1, 2])) for _ in range(620)]
        self.far = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); k = cairo.Context(self.far)
        city(k, r, 1330, 60, 330, "#ffc4dc", ["#ffffff"], .16, 60, 150)
        city(k, r, 1400, 40, 260, "#f58fb9", ["#ffffff", "#ffe0ec"], .16, 70, 190)
        self.near = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); self.roof(cairo.Context(self.near))
        self.petals = [(r.random(), r.random(), r.random(), r.choice([1, 1, 2]), r.uniform(8, 19)) for _ in range(90)]
        self.cars = [(r.random(), r.uniform(1000, 1230), r.choice([1, 2]), r.choice([1, -1])) for _ in range(9)]

    def roof(self, c):
        I = self.INK
        fill(c, [(0, H), (0, 1395), (1500, 1395), (1500, 1425), (1470, 1425), (1470, H)], I)
        line(c, [(0, 1402), (1490, 1402)], self.PINK, 4)
        for x in range(60, 1470, 94):
            c.rectangle(x, 1470, 56, 8); c.set_source_rgb(*col("#3a2b34")); c.fill()
        text(c, "立入禁止", 820, 1600, 66, "#ffffff", .95); text(c, "NO ENTRY // ROOF 88", 822, 1636, 22, self.PINK, font="JetBrainsMono Nerd Font")
        for k in range(14):
            x = 1110 + k * 22; fill(c, [(x, 1580), (x + 11, 1580), (x - 9, 1640), (x - 20, 1640)], "#ffffff", .9)
        # water tank and aerials
        for x in (170, 250, 400, 480):
            line(c, [(x, 1400), (x + (325 - x) * .12, 1180)], I, 12)
        line(c, [(180, 1390), (470, 1200)], I, 6); line(c, [(470, 1390), (180, 1200)], I, 6)
        c.rectangle(160, 930, 330, 260); c.set_source_rgb(*col(I)); c.fill(); fill(c, [(140, 935), (325, 850), (510, 935)], I)
        for y in (985, 1060, 1135):
            line(c, [(160, y), (490, y)], "#4a3943", 3)
        text(c, "水", 275, 1110, 100, self.PINK)
        line(c, [(640, 1400), (640, 960)], I, 9)
        for k, w in enumerate((120, 96, 72, 50)):
            line(c, [(640 - w, 985 + k * 44), (640 + w, 985 + k * 44)], I, 6)
        for k in range(3):  # power lines
            line(c, [(x, 620 + k * 46 + 190 * (1 - ((x - 1260) / 1260) ** 2) + (x / W) * 90) for x in range(0, W + 40, 40)], I, 3.5, .9)

    def ring(self, c, t, front):
        x, y, R = 1600, 700, 470
        c.save(); c.translate(x, y); c.rotate(-.32); c.scale(1, .23)
        for rad, w, h, a in ((1.36, 26, "#ff8fc1", .6), (1.52, 70, "#ff5aa5", .45), (1.74, 40, "#ffb9d7", .7), (1.88, 12, self.INK, .8)):
            c.new_path(); c.arc(0, 0, R * rad, 0 if front else math.pi, math.pi if front else TAU); c.set_source_rgba(*col(h), a); c.set_line_width(w); c.stroke()
        c.restore()
        for p, d, s, k in self.rocks:
            a = TAU * (p + k * t / LOOP)
            if (math.sin(a) > 0) == front:
                u, v = R * d * math.cos(a), R * d * math.sin(a) * .23
                dot(c, x + u * math.cos(-.32) - v * math.sin(-.32), y + u * math.sin(-.32) + v * math.cos(-.32), s * (.75 + .3 * math.sin(a)), self.INK if s < 6.4 else self.PINK, .85)

    def move(self, c, t):
        I, PINK = self.INK, self.PINK
        self.ring(c, t, False)
        c.set_source_surface(self.planet); c.paint()
        self.ring(c, t, True)
        c.set_source_surface(self.far); c.paint()
        for p, y, k, s in self.cars:  # flying cars with a trail
            q = (p + k * t / LOOP) % 1; x = -300 + (q if s > 0 else 1 - q) * (W + 600)
            line(c, [(x - s * 170, y), (x, y)], PINK, 4, .45); rounded(c, x - 22, y - 8, 44, 15, 7); c.set_source_rgb(*col(I)); c.fill()
        c.set_source_surface(self.near); c.paint()
        # scarf in the wind
        x, y = 1160, 1400
        for n, (lag, L) in enumerate(((.12, 430), (0, 520))):
            up, low = [], []
            for i in range(41):
                q = i / 40; a = (12 + 62 * q) * math.sin(TAU * (4 * t / LOOP - q * 1.25 + lag)) + 16 * osc(t, 1) * q
                w = 15 + 15 * q; xx, yy = x - 12 - L * q, y - 218 - 80 * q + a + n * 10; up.append((xx, yy - w)); low.append((xx, yy + w))
            fill(c, up + low[::-1], "#c4106a" if n == 0 else PINK); line(c, up, I, 3); line(c, low, I, 3); line(c, [up[-1], low[-1]], I, 3)
        P = lambda pts, cl=True: [(x + a, y + b) for a, b in curve(pts, cl)]  # noqa: E731
        hb = 2.5 * osc(t, 4)
        tilt = 5 * osc(t, 1) + 8 * (ease((t - 7) / .8) - ease((t - 10.5) / .8))
        fill(c, P([(-62, 4), (-58, -60), (-64, -150), (-50, -200), (0, -216), (50, -200), (64, -150), (58, -60), (62, 4)]), "#ffffff"); line(c, P([(-62, 4), (-58, -60), (-64, -150), (-50, -200), (0, -216), (50, -200), (64, -150), (58, -60), (62, 4)]), I, 5)
        line(c, P([(0, -190), (4, -100), (0, -10)], False), I, 2.5, .5)
        for s in (-1, 1):  # arms leaning back on the ledge
            a = P([(50 * s, -192), (84 * s, -120), (92 * s, -30), (104 * s, 2), (78 * s, 4), (70 * s, -40), (58 * s, -110)]); fill(c, a, "#ffffff"); line(c, a, I, 5)
        fill(c, P([(-80, 4), (-70, -34), (0, -44), (70, -34), (80, 4)]), I)
        fill(c, [(x - 34, y - 226), (x + 34, y - 226), (x + 42, y - 192), (x - 42, y - 192)], PINK); line(c, [(x - 42, y - 192), (x + 42, y - 192)], I, 4)
        sw = 8 * osc(t, 4, .1)  # hair, blown to the left
        hair = [(0 + tilt, -356 + hb), (58 + tilt, -330 + hb), (70 + tilt, -276), (56 + tilt, -222), (20, -206), (-30 + sw, -200), (-92 + sw * 2, -206), (-66 + sw, -232), (-118 + sw * 2, -244), (-72 + tilt, -280), (-58 + tilt, -332 + hb)]
        fill(c, P(hair), I)
        line(c, P([(-34 + tilt, -322 + hb), (4 + tilt, -336 + hb), (36 + tilt, -318 + hb)], False), "#ffffff", 4, .9); line(c, P([(22 + tilt, -350 + hb), (40 + tilt, -290), (30, -220)], False), PINK, 7)
        # cat: tail, body, ears that twitch
        cx = 1345; tail = [(cx + 34, y - 10)] + [(cx + 48 + 34 * q + 26 * q * osc(t, 3, -q * .3), y - 16 - 118 * q) for q in (.2, .4, .6, .8, 1)]
        line(c, curve(tail), I, 15)
        fill(c, [(cx + a, y + b) for a, b in curve([(-40, 4), (-44, -50), (-24, -100), (20, -100), (42, -50), (42, 4)], True)], I)
        look = -10 * (ease((t - 7.4) / .6) - ease((t - 10.2) / .6)); hx = cx - 2 + look
        dot(c, hx, y - 122, 35, I); tw = 8 * max(0, 1 - abs(t - 3) / .15) + 8 * max(0, 1 - abs(t - 3.5) / .15)
        fill(c, [(hx - 34, y - 130), (hx - 30 - tw, y - 178 + tw), (hx - 6, y - 152)], I); fill(c, [(hx + 34, y - 130), (hx + 30, y - 178), (hx + 6, y - 152)], I)
        c.rectangle(hx - 27, y - 96, 54, 8); c.set_source_rgb(*col(PINK)); c.fill()
        dot(c, 640, 952, 9, PINK, .3 + .7 * (osc(t, 8) > 0))
        for a, b, p, k, s in self.petals:
            q = (p + k * t / LOOP) % 1
            xx, yy = W + 100 - q * (W + 300) , -200 + b * 1500 + q * 560 + 46 * osc(t, 3, p); z = TAU * (p + 4 * t / LOOP)
            c.save(); c.translate(xx, yy); c.rotate(z); c.scale(1, .35 + .6 * abs(math.sin(z * .5 + a * 3)))
            fill(c, curve([(-s, 0), (-s * .2, -s * .55), (s, -s * .2), (s * .7, 0), (s, s * .2), (-s * .2, s * .55)], True, 5), PINK if a > .55 else "#ff9cc8"); c.restore()
        title(c, "屋上", "ROOFTOP NOON", "猫と惑星と昼休み", 130, 230, I, PINK)


SCENES = {"star-whale": StarWhale, "last-train": LastTrain, "sleeping-giant": SleepingGiant, "rooftop-noon": RooftopNoon}
SCENE = SIZE = NOISE = None  # inherited by the forked workers


def image(t):
    w, h = SIZE
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h); c = cairo.Context(s)
    k = max(w / W, h / H)
    c.translate((w - W * k) / 2, (h - H * k) / 2); c.scale(k, k)
    SCENE.frame(c, t); s.flush()
    a = np.ndarray((h, w, 4), np.uint8, s.get_data(), strides=(s.get_stride(), 4, 1))[..., 2::-1]
    return np.clip(a.astype(np.int16) + NOISE, 0, 255).astype(np.uint8)  # static grain hides banding


def raw(i):
    return image(i / FPS).tobytes()


def main():
    global SCENE, SIZE, NOISE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="+", choices=[*SCENES, "all", "list"])
    ap.add_argument("--size"); ap.add_argument("--preview", metavar="PNG"); ap.add_argument("--t", type=float, default=8.0)
    a = ap.parse_args()
    if "list" in a.names:
        for n, s in SCENES.items():
            print(f"{n:<16}{s.__doc__.splitlines()[0]}")
        return
    size = a.size
    if not size:
        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True).stdout
        m = re.search(r" connected primary (\d+x\d+)", out) or re.search(r" connected (\d+x\d+)", out)
        size = m[1] if m else "1920x1080"
    w, h = (int(v) & ~1 for v in size.split("x")); SIZE = (w, h)
    NOISE = np.random.default_rng(1).integers(-1, 2, (h, w, 1), np.int16)
    from PIL import Image
    for name in SCENES if "all" in a.names else a.names:
        SCENE = SCENES[name]()
        if a.preview:
            Image.fromarray(image(a.t)).save(a.preview); continue
        base = f"{palette.DATA}/wall/library/{name}"
        os.makedirs(os.path.dirname(base), exist_ok=True)
        p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", base + ".tmp.mp4"], stdin=subprocess.PIPE)
        with multiprocessing.get_context("fork").Pool(max(1, (os.cpu_count() or 2) // 2)) as pool:
            for data in pool.imap(raw, range(LOOP * FPS)):
                p.stdin.write(data)
        p.stdin.close()
        if p.wait():
            sys.exit("ffmpeg failed")
        Image.fromarray(image(8.0)).save(base + ".png")
        os.replace(base + ".tmp.mp4", base + ".mp4")
        print("done:", name, flush=True)


if __name__ == "__main__":
    main()
