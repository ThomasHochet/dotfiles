#!/usr/bin/env python3
"""電脳空間 — procedural sci-fi anime wallpaper loop renderer.

Renders a seamless loop and pipes it to ffmpeg.
  render.py THEME [--size WxH]     → ~/.local/share/neon/wall/THEME.{mp4,png}
  render.py THEME --still          → only the .png (a second or two)
  render.py THEME --preview X.png [--t SECONDS]
Colours and texts come from ../palettes/THEME.json.
Every motion is periodic over LOOP seconds, so the video loops seamlessly.
"""
import argparse
import math
import multiprocessing
import os
import random
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

LOOP = 16.0
FPS = 30

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette
import girl

P = palette.load(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else palette.active()
WALL = P["wall"]


def color(role, own=None):  # a palette's "wall" section can override any role
    return palette.rgb(WALL.get(own or role) or P[role])


CYAN, MAGENTA, VIOLET = color("primary"), color("accent"), color("second")
AMBER, RED = color("amber"), color("red")
WHITE, DIM = color("bright", "white"), color("dim")

TITLE, RING_TEXT = palette.rgb(WALL["title_color"]), palette.rgb(WALL["ring_text"])


def fc(pattern):
    return subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True, text=True).stdout


F_SERIF_BLACK = fc("Noto Serif CJK JP:weight=210")
F_SANS_BOLD, F_SANS = fc("Noto Sans CJK JP:bold"), fc("Noto Sans CJK JP")
F_MONO, F_MONO_B = fc("JetBrainsMono Nerd Font"), fc("JetBrainsMono Nerd Font:bold")


def font(path, size):
    try:
        return ImageFont.truetype(path, size, index=0)
    except OSError:
        return ImageFont.load_default(size)


def rgba(c, a):
    return (c[0], c[1], c[2], int(max(0, min(255, a))))


def glow(layer, radius, strength=1.0, scale=4):
    """Cheap bloom: blur at reduced resolution, then upscale and add under the layer."""
    w, h = layer.size
    small = layer.resize((max(1, w // scale), max(1, h // scale)), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(radius / scale))
    big = small.resize((w, h), Image.BILINEAR)
    if strength != 1.0:
        a = np.asarray(big).astype(np.float32)
        a[..., 3] = np.clip(a[..., 3] * strength, 0, 255)
        big = Image.fromarray(a.astype(np.uint8), "RGBA")
    out = Image.new("RGBA", (w, h))
    out.alpha_composite(big)
    out.alpha_composite(layer)
    return out


class Scene:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.s = H / 1680.0  # scale factor relative to design resolution
        s = self.s
        self.horizon = int(H * 0.64)
        self.rng = random.Random(7)
        self.f_kanji = font(F_SERIF_BLACK, int(200 * s))
        self.f_jp_b = font(F_SANS_BOLD, int(34 * s))
        self.f_jp_s = font(F_SANS, int(24 * s))
        self.f_jp_tiny = font(F_SANS, int(19 * s))
        self.f_mono = font(F_MONO, int(22 * s))
        self.f_mono_s = font(F_MONO, int(17 * s))
        self.f_mono_b = font(F_MONO_B, int(30 * s))
        self.f_mono_xl = font(F_MONO_B, int(64 * s))
        self.build_base()
        self.build_rings()
        self.build_kanji()
        self.build_hex()
        self.build_marquee()
        self.build_overlay()
        self.build_particles()
        self.build_girl()

    # ------------------------------------------------------------ static
    def build_base(self):
        W, H, hz = self.W, self.H, self.horizon
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        top = np.array(WALL["sky"][0], np.float32)
        mid = np.array(WALL["sky"][1], np.float32)
        img = np.empty((H, W, 3), np.float32)
        t = np.clip(y / (hz / H), 0, 1)
        img[:] = (top * (1 - t[..., None] ** 1.6) + mid * (t[..., None] ** 1.6))
        # below horizon: dark floor
        fl = y > hz / H
        img[fl[:, 0]] = np.array(WALL["floor"], np.float32)
        # horizon glow (magenta core, violet halo)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dx = (xx - W * 0.55) / (W * 0.55)
        dy = (yy - hz) / (H * 0.16)
        g = np.exp(-(dx ** 2 + dy ** 2) * 1.4)
        g2 = np.exp(-(dx ** 2 * 0.35 + (dy * 2.6) ** 2) * 2.0)
        img += g[..., None] * np.array(WALL["haze"][0], np.float32)
        img += g2[..., None] * np.array(WALL["haze"][1], np.float32)
        base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

        # stars (static) + twinkle list
        d = ImageDraw.Draw(base)
        self.twinkles = []
        for _ in range(int(900 * self.s)):
            x, yv = self.rng.randrange(W), self.rng.randrange(int(hz * 0.92))
            b = self.rng.random()
            c = tuple(int(u + (v - u) * b) for u, v in zip(*WALL["star"])) + (255,)
            if self.rng.random() < 0.06:
                self.twinkles.append((x, yv, self.rng.random(), self.rng.choice([1, 2, 3])))
            else:
                d.point((x, yv), fill=c)

        # skyline: far + near layers
        self.windows = []
        sky = Image.new("RGBA", (W, H))
        sd = ImageDraw.Draw(sky)
        for layer, (col, hmin, hmax, wmin, wmax, lit) in enumerate([
            ((*WALL["city"][0], 255), 40, 190, 30, 90, 0.10),
            ((*WALL["city"][1], 255), 60, 330, 45, 140, 0.16),
        ]):
            x = -20
            while x < W:
                bw = int(self.rng.randint(wmin, wmax) * self.s)
                bh = int(self.rng.randint(hmin, hmax) * self.s)
                # leave a valley under the reticle / near center for depth
                if layer == 1 and W * 0.42 < x < W * 0.62:
                    bh = int(bh * 0.45)
                top_y = hz - bh
                sd.rectangle((x, top_y, x + bw, hz), fill=col)
                if self.rng.random() < 0.25 and bh > 120 * self.s:  # antenna
                    ax = x + bw // 2
                    sd.line((ax, top_y, ax, top_y - int(50 * self.s)), fill=col, width=max(1, int(3 * self.s)))
                    self.windows.append(("beacon", ax, top_y - int(50 * self.s), self.rng.random()))
                # windows
                step = max(4, int(11 * self.s))
                for wy in range(top_y + step, hz - step, step):
                    for wx in range(x + step // 2, x + bw - step // 2, step):
                        r = self.rng.random()
                        if r < lit:
                            c = palette.rgb(self.rng.choice(WALL["lights"]))
                            a = 70 + 120 * self.rng.random() * (0.6 + 0.4 * layer)
                            sd.rectangle((wx, wy, wx + max(1, int(3 * self.s)), wy + max(1, int(4 * self.s))), fill=rgba(c, a))
                            if self.rng.random() < 0.05:
                                self.windows.append(("win", wx, wy, self.rng.random(), c))
                x += bw + int(self.rng.randint(-8, 14) * self.s)
        # horizon line
        sd.rectangle((0, hz - 1, W, hz + 1), fill=rgba(MAGENTA, 230))
        base.alpha_composite(glow(sky, 10 * self.s, 0.6))

        # vertical grid lines (static) — perspective lines converging at vanishing point
        floor = Image.new("RGBA", (W, H - hz))
        fd = ImageDraw.Draw(floor)
        vx = W * 0.55
        fh = H - hz
        for i in range(-40, 41):
            xb = vx + i * W * 0.06
            a = 200 - abs(i) * 3
            fd.line((vx + (xb - vx) * 0.02, 0, xb, fh * 1.0), fill=rgba(VIOLET if i % 4 else CYAN, a), width=max(1, int(2 * self.s)))
        # fade lines out toward the horizon
        fa = np.asarray(floor).astype(np.float32)
        fade = np.linspace(0.05, 1.0, fh, dtype=np.float32)[:, None] ** 0.7
        fa[..., 3] *= fade
        floor = Image.fromarray(fa.astype(np.uint8), "RGBA")
        base.alpha_composite(glow(floor, 8 * self.s, 0.9), (0, hz))
        self.base = base

    def build_rings(self):
        s = self.s
        R = int(500 * s)
        size = 2 * R + 20
        c = size / 2
        self.ring_c = (int(self.W * 0.60), int(self.H * 0.41))
        self.ring_size = size

        def blank():
            return Image.new("RGBA", (size, size))

        rings = []
        # 1: fine tick ring, 72-fold symmetry → rotate 10° per loop
        im = blank(); d = ImageDraw.Draw(im)
        r0 = R - 8 * s
        for k in range(360):
            a = math.radians(k)
            L = (28 if k % 10 == 0 else 14 if k % 5 == 0 else 7) * s
            col = rgba(CYAN, 230 if k % 10 == 0 else 120)
            d.line((c + r0 * math.cos(a), c + r0 * math.sin(a), c + (r0 - L) * math.cos(a), c + (r0 - L) * math.sin(a)), fill=col, width=max(1, int(2 * s)))
        d.ellipse((c - R + 2, c - R + 2, c + R - 2, c + R - 2), outline=rgba(CYAN, 90), width=max(1, int(2 * s)))
        rings.append((im, 10.0))
        # 2: dashed arc segments, 6-fold symmetry → rotate -60° per loop
        im = blank(); d = ImageDraw.Draw(im)
        r1 = R * 0.84
        for k in range(6):
            st = k * 60
            d.arc((c - r1, c - r1, c + r1, c + r1), st + 4, st + 38, fill=rgba(MAGENTA, 220), width=int(10 * s))
            d.arc((c - r1, c - r1, c + r1, c + r1), st + 42, st + 50, fill=rgba(MAGENTA, 120), width=int(10 * s))
            d.arc((c - r1 + 18 * s, c - r1 + 18 * s, c + r1 - 18 * s, c + r1 - 18 * s), st + 10, st + 55, fill=rgba(VIOLET, 160), width=max(1, int(2 * s)))
        rings.append((im, -60.0))
        # 3: circular text ring, 4 repeats → rotate 90° per loop
        im = blank()
        r2 = R * 0.70
        phrase = " 標的追跡 // TARGET TRACKING // 同期 SYNC ◆"
        chars = list(phrase * 4)
        n = len(chars)
        f = self.f_jp_tiny
        for k, ch in enumerate(chars):
            ang = 360.0 * k / n
            g = Image.new("RGBA", (int(40 * s), int(40 * s)))
            ImageDraw.Draw(g).text((g.width / 2, g.height / 2), ch, font=f, fill=rgba(RING_TEXT, 210), anchor="mm")
            g = g.rotate(-ang - 90, resample=Image.BICUBIC)
            a = math.radians(ang)
            im.alpha_composite(g, (int(c + r2 * math.cos(a) - g.width / 2), int(c + r2 * math.sin(a) - g.height / 2)))
        d = ImageDraw.Draw(im)
        d.ellipse((c - r2 - 22 * s, c - r2 - 22 * s, c + r2 + 22 * s, c + r2 + 22 * s), outline=rgba(CYAN, 60), width=1)
        d.ellipse((c - r2 + 22 * s, c - r2 + 22 * s, c + r2 - 22 * s, c + r2 - 22 * s), outline=rgba(CYAN, 60), width=1)
        rings.append((im, 90.0))
        # 4: inner bracket ring, 4-fold → rotate -90° per loop
        im = blank(); d = ImageDraw.Draw(im)
        r3 = R * 0.46
        for k in range(4):
            st = k * 90
            d.arc((c - r3, c - r3, c + r3, c + r3), st + 20, st + 70, fill=rgba(WHITE, 200), width=int(4 * s))
            a = math.radians(st + 45)
            d.polygon([(c + (r3 + 14 * s) * math.cos(a), c + (r3 + 14 * s) * math.sin(a)),
                       (c + (r3 + 34 * s) * math.cos(a + 0.05), c + (r3 + 34 * s) * math.sin(a + 0.05)),
                       (c + (r3 + 34 * s) * math.cos(a - 0.05), c + (r3 + 34 * s) * math.sin(a - 0.05))], fill=rgba(AMBER, 230))
        rings.append((im, -90.0))
        self.rings = [(glow(im, 6 * s, 1.1), sp) for im, sp in rings]

        # static center: crosshair + labels
        im = blank(); d = ImageDraw.Draw(im)
        L = R * 0.30
        gap = 26 * s
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            d.line((c + dx * gap, c + dy * gap, c + dx * L, c + dy * L), fill=rgba(CYAN, 200), width=max(1, int(2 * s)))
        d.text((c + 36 * s, c - 64 * s), "標的捕捉", font=self.f_jp_b, fill=rgba(WHITE, 235))
        d.text((c + 38 * s, c - 22 * s), "TARGET LOCK", font=self.f_mono_s, fill=rgba(CYAN, 200))
        d.text((c - R * 0.95, c + R * 0.98), "RETICLE.03 / 照準系統", font=self.f_jp_tiny, fill=rgba(DIM, 230))
        self.ring_center = glow(im, 6 * s, 1.0)

    def build_kanji(self):
        s = self.s
        chars = WALL["title"]
        f = self.f_kanji
        step = int(212 * s)
        w, h = int(270 * s), step * len(chars) + int(40 * s)
        im = Image.new("RGBA", (w, h))
        d = ImageDraw.Draw(im)
        for i, ch in enumerate(chars):
            d.text((w / 2, int(20 * s) + i * step + step / 2), ch, font=f, fill=rgba(TITLE, 245), anchor="mm")
        self.kanji = glow(im, 18 * s, 0.9)
        self.kanji_pos = (int(110 * s), int(200 * s))

        # side caption, vertical katakana + english
        cap = Image.new("RGBA", (int(260 * s), h))
        d = ImageDraw.Draw(cap)
        x0 = int(14 * s)
        d.line((x0, 0, x0, h), fill=rgba(MAGENTA, 220), width=max(1, int(3 * s)))
        y = int(30 * s)
        for ch in "サイバースペース":
            d.text((x0 + int(34 * s), y), ch, font=self.f_jp_s, fill=rgba(MAGENTA, 230), anchor="mt")
            y += int(30 * s)
        y += int(30 * s)
        for line in WALL["caption"]:
            d.text((x0 + int(16 * s), y), line, font=self.f_mono_s if line.isascii() else self.f_jp_tiny, fill=rgba(CYAN if line.isascii() else WHITE, 200))
            y += int(28 * s)
        self.caption = glow(cap, 6 * s, 0.8)
        self.caption_pos = (self.kanji_pos[0] + w - int(10 * s), self.kanji_pos[1] + int(20 * s))

    def build_hex(self):
        s = self.s
        rng = random.Random(3)
        P = 64
        lh = int(24 * s)
        self.hex_lh = lh
        self.hex_period = P
        w = int(420 * s)
        im = Image.new("RGBA", (w, lh * P * 2))
        d = ImageDraw.Draw(im)
        lines = []
        kata = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン"
        for i in range(P):
            if rng.random() < 0.18:
                txt = "".join(rng.choice(kata) for _ in range(6)) + "  " + rng.choice(["OK", "同期", "ERR", "接続", "SYNC"])
                col = MAGENTA if "ERR" in txt else WHITE
            else:
                txt = "%04X  " % (i * 16 + 0x7C00) + " ".join("%02X" % rng.randrange(256) for _ in range(8))
                col = CYAN
            lines.append((txt, col))
        for rep in range(2):
            for i, (txt, col) in enumerate(lines):
                f = self.f_mono_s if txt.isascii() else self.f_jp_tiny
                d.text((0, (rep * P + i) * lh), txt, font=f, fill=rgba(col, 150))
        self.hex = im
        self.hex_view_h = int(H_VIEW * s)
        self.hex_pos = (self.W - w - int(80 * s), int(210 * s))

    def build_marquee(self):
        s = self.s
        txt = "  ◆  接続完了 // NEURAL LINK ESTABLISHED  ◆  全系統正常 // ALL SYSTEMS NOMINAL  ◆  警告：未確認信号 // UNKNOWN SIGNAL DETECTED  ◆  深層へようこそ // WELCOME TO THE DEEP LAYER"
        h = int(44 * s)
        f = self.f_jp_s
        tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(txt, font=f)) + 1
        tile = Image.new("RGBA", (tw * 3, h))
        d = ImageDraw.Draw(tile)
        for k in range(3):
            d.text((k * tw, h / 2), txt, font=f, fill=rgba(WHITE, 220), anchor="lm")
        self.marquee = tile
        self.marquee_tw = tw
        self.marquee_h = h
        self.marquee_y = int(78 * s)
        # static band behind marquee (with hazard stripes at both ends)
        band = Image.new("RGBA", (self.W, h + int(8 * s)))
        d = ImageDraw.Draw(band)
        d.rectangle((0, 0, self.W, band.height), fill=(*WALL["band"], 170))
        d.line((0, 0, self.W, 0), fill=rgba(MAGENTA, 200), width=max(1, int(2 * s)))
        d.line((0, band.height - 1, self.W, band.height - 1), fill=rgba(MAGENTA, 120), width=1)
        sw = int(18 * s)
        for side in (0, 1):
            x0 = 0 if side == 0 else self.W - int(220 * s)
            for k in range(-2, 16):
                x = x0 + k * sw * 2
                d.polygon([(x, band.height), (x + sw, band.height), (x + sw + band.height, 0), (x + band.height, 0)], fill=rgba(AMBER, 220))
        d.rectangle((int(220 * s), 1, self.W - int(220 * s), band.height - 2), fill=(*WALL["band"], 170))
        self.band = band
        self.band_y = self.marquee_y - int(4 * s)
        # label boxes over the stripes
        lab = Image.new("RGBA", (int(170 * s), band.height))
        ImageDraw.Draw(lab).rectangle((0, 0, lab.width, lab.height), fill=(*WALL["band"], 255))
        ImageDraw.Draw(lab).text((lab.width / 2, lab.height / 2), "警告 ALERT", font=self.f_jp_s, fill=rgba(AMBER, 255), anchor="mm")
        self.band.alpha_composite(lab, (int(25 * s), 0))
        self.band.alpha_composite(lab, (self.W - int(195 * s), 0))
        self.marquee_x0 = int(220 * s)
        self.marquee_x1 = self.W - int(220 * s)

    def build_overlay(self):
        W, H = self.W, self.H
        y = np.arange(H)
        scan = np.where((y % 3) == 0, WALL["scan"], 1.0).astype(np.float32)[:, None]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        v = ((xx / W - 0.5) ** 2 * 1.2 + (yy / H - 0.5) ** 2 * 1.6)
        vig = np.clip(1.0 - v * WALL["vignette"], 0.25, 1.0)
        self.overlay = (scan * vig * 256).astype(np.uint16)[..., None]

    def build_particles(self):
        rng = random.Random(11)
        self.particles = []
        for _ in range(int(160 * self.s)):
            self.particles.append(dict(
                x=rng.uniform(0, self.W), y=rng.uniform(self.H * 0.2, self.H * 1.0),
                rise=rng.uniform(120, 420) * self.s, sway=rng.uniform(5, 30) * self.s,
                k=rng.choice([1, 1, 2]), off=rng.random(),
                size=rng.choice([1, 2, 2, 3]) * self.s, col=palette.rgb(rng.choice(WALL["dust"]))))

    def build_girl(self):
        """Optional: a palette without a "girl" section keeps the plain target ring."""
        self.girl = None
        if "girl" not in WALL:
            return
        cx, cy = self.ring_c
        self.girl = girl.Girl(WALL["girl"], cx, cy, 285 * self.s, LOOP)
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (430 * self.s) ** 2))[..., None] * WALL.get("halo_strength", .5)
        a = np.asarray(self.base.convert("RGB")).astype(np.float32)  # light behind her head
        a += (np.array(palette.rgb(WALL["halo"]), np.float32) - a) * g
        self.base = Image.fromarray(a.astype(np.uint8), "RGB").convert("RGBA")

    # ------------------------------------------------------------ dynamic
    def frame(self, t):
        W, H, s, hz = self.W, self.H, self.s, self.horizon
        ph = t / LOOP  # 0..1 loop phase
        img = self.base.copy()
        d = ImageDraw.Draw(img)

        # twinkling stars
        for x, y, o, k in self.twinkles:
            a = 0.5 + 0.5 * math.sin(2 * math.pi * (ph * k + o))
            r = 1 + a * 1.5 * s
            d.ellipse((x - r, y - r, x + r, y + r), fill=rgba(WHITE, 60 + 195 * a))
        # city: blinking beacons / windows
        for w in self.windows:
            if w[0] == "beacon":
                _, x, y, o = w
                on = ((ph * 8 + o) % 1.0) < 0.18
                if on:
                    r = 5 * s
                    d.ellipse((x - r, y - r, x + r, y + r), fill=rgba(RED, 255))
                    d.ellipse((x - 3 * r, y - 3 * r, x + 3 * r, y + 3 * r), outline=rgba(RED, 70))
            else:
                _, x, y, o, c = w
                if ((ph * 3 + o) % 1.0) < 0.5:
                    d.rectangle((x, y, x + max(1, int(3 * s)), y + max(1, int(4 * s))), fill=(*WALL["city_off"], 255))

        # grid floor: horizontal lines rushing toward the viewer (4 spacings per loop)
        fh = H - hz
        gl = Image.new("RGBA", (W, fh))
        gd = ImageDraw.Draw(gl)
        n = 26
        for i in range(n):
            z = (i + (ph * 4) % 1.0)  # 0..n
            zz = n - z
            if zz <= 0.2:
                continue
            yv = fh * (1.0 - (zz / n) ** 0.33) * 1.05
            if 0 <= yv < fh:
                a = 40 + 200 * (yv / fh)
                gd.line((0, yv, W, yv), fill=rgba(CYAN, a), width=max(1, int((1 + 2 * yv / fh) * s)))
        img.alpha_composite(glow(gl, 10 * s, 1.0), (0, hz))

        # particles (rising data dust)
        for p in self.particles:
            q = (ph * p["k"] + p["off"]) % 1.0
            a = math.sin(math.pi * q)
            x = p["x"] + p["sway"] * math.sin(2 * math.pi * (ph * 2 + p["off"]))
            y = p["y"] - p["rise"] * q
            r = p["size"]
            d.rectangle((x, y, x + r, y + r * 2), fill=rgba(p["col"], 200 * a))

        # reticle rings
        cx, cy = self.ring_c
        half = self.ring_size // 2
        for im, deg in self.rings:
            img.alpha_composite(im.rotate(deg * ph, resample=Image.BICUBIC), (cx - half, cy - half))
        if self.girl:
            rgb, alpha = girl.layer(self.girl, (W, H), t)
            arr = np.asarray(img.convert("RGB")).astype(np.float32) * (1 - alpha) + rgb
            img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
            d = ImageDraw.Draw(img)
        else:
            img.alpha_composite(self.ring_center, (cx - half, cy - half))
            # pulsing core
            pulse = 0.5 + 0.5 * math.sin(2 * math.pi * ph * 8)
            r = (10 + 6 * pulse) * s
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=rgba(MAGENTA, 255), width=max(1, int(3 * s)))
            r2 = (60 + 50 * ((ph * 4) % 1.0)) * s
            d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=rgba(CYAN, 160 * (1 - (ph * 4) % 1.0)), width=max(1, int(2 * s)))

        # kanji column + caption
        img.alpha_composite(self.kanji, self.kanji_pos)
        img.alpha_composite(self.caption, self.caption_pos)

        # hex scroller
        off = int((ph * self.hex_period) * self.hex_lh) % (self.hex_period * self.hex_lh)
        view = self.hex.crop((0, off, self.hex.width, off + self.hex_view_h))
        # fade top/bottom of the view
        va = np.asarray(view).astype(np.float32)
        fade = np.ones(self.hex_view_h, np.float32)
        e = int(80 * s)
        fade[:e] = np.linspace(0, 1, e)
        fade[-e:] = np.linspace(1, 0, e)
        va[..., 3] *= fade[:, None]
        img.alpha_composite(Image.fromarray(va.astype(np.uint8), "RGBA"), self.hex_pos)
        hx, hy = self.hex_pos
        d.text((hx, hy - int(44 * s)), "記憶領域 // MEMORY DUMP", font=self.f_jp_s, fill=rgba(MAGENTA, 230))
        d.line((hx, hy - int(10 * s), hx + self.hex.width, hy - int(10 * s)), fill=rgba(MAGENTA, 160), width=1)

        # marquee band
        img.alpha_composite(self.band, (0, self.band_y))
        mx = int(ph * self.marquee_tw) % self.marquee_tw
        strip = self.marquee.crop((mx, 0, mx + (self.marquee_x1 - self.marquee_x0), self.marquee_h))
        img.alpha_composite(strip, (self.marquee_x0, self.marquee_y))

        # HUD readouts (lower-left)
        x0, y0 = int(120 * s), int(H * 0.73)
        frames = int(round(t * FPS))
        tc = "T+%02d:%02d:%02d" % (frames // (FPS * 60), (frames // FPS) % 60, frames % FPS)
        d.text((x0, y0), tc, font=self.f_mono_xl, fill=rgba(WHITE, 235))
        d.text((x0, y0 + int(80 * s)), "同期率 SYNC", font=self.f_jp_s, fill=rgba(CYAN, 220))
        sync = 97.0 + 2.5 * (0.5 + 0.5 * math.sin(2 * math.pi * ph * 2))
        d.text((x0 + int(230 * s), y0 + int(74 * s)), "%5.1f%%" % sync, font=self.f_mono_b, fill=rgba(AMBER, 240))
        bx, by, bw, bh = x0, y0 + int(126 * s), int(460 * s), int(14 * s)
        d.rectangle((bx, by, bx + bw, by + bh), outline=rgba(CYAN, 160), width=1)
        segs = 24
        lit = int(segs * (0.55 + 0.4 * (0.5 + 0.5 * math.sin(2 * math.pi * ph * 2 + 1))))
        for k in range(segs):
            sx = bx + 3 + k * (bw - 6) / segs
            d.rectangle((sx, by + 3, sx + (bw - 6) / segs - 3, by + bh - 3), fill=rgba(CYAN if k < lit else DIM, 230 if k < lit else 70))
        d.text((x0, by + int(28 * s)), "神経接続 :: NEURAL LINK STABLE", font=self.f_jp_tiny, fill=rgba(DIM, 255))

        # top-right corner brackets
        m = int(36 * s); L = int(70 * s); wdt = max(1, int(3 * s))
        for (px, py, sx, sy) in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
            d.line((px, py, px + sx * L, py), fill=rgba(CYAN, 180), width=wdt)
            d.line((px, py, px, py + sy * L), fill=rgba(CYAN, 180), width=wdt)

        arr = np.asarray(img.convert("RGB"))
        arr = (arr.astype(np.uint16) * self.overlay >> 8).astype(np.uint8)
        return self.glitch(arr, t)

    def glitch(self, arr, t):
        # deterministic glitch bursts at fixed moments of the loop
        bursts = [(3.00, 0.30, 1.0), (3.6, 0.08, 0.5), (9.40, 0.18, 0.8), (13.2, 0.06, 0.4)]
        amt = 0.0
        for st, du, a in bursts:
            if st <= t < st + du:
                amt = a
        if amt == 0.0:
            return arr
        H, W = arr.shape[:2]
        rng = np.random.default_rng(int(t * 1000))
        out = arr.copy()
        # RGB split
        sh = int(14 * self.s * amt)
        out[..., 0] = np.roll(arr[..., 0], sh, axis=1)
        out[..., 2] = np.roll(arr[..., 2], -sh, axis=1)
        # slice displacement
        for _ in range(int(14 * amt)):
            y = int(rng.integers(0, H))
            h = int(rng.integers(4, int(80 * self.s)))
            dx = int(rng.integers(-int(160 * self.s * amt), int(160 * self.s * amt) + 1))
            out[y:y + h] = np.roll(out[y:y + h], dx, axis=1)
        # a few solid error blocks
        for _ in range(int(6 * amt)):
            y, x = int(rng.integers(0, H)), int(rng.integers(0, W))
            h, w = int(rng.integers(4, 24)), int(rng.integers(40, 400))
            c = [CYAN, MAGENTA, WHITE][int(rng.integers(0, 3))]
            out[y:y + h, x:x + w] = c
        return out


H_VIEW = 620


SCENE = None  # inherited by the forked workers


def raw_frame(i):
    return SCENE.frame(i / FPS).tobytes()


def screen_size():
    out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True).stdout
    m = re.search(r" connected primary (\d+x\d+)", out) or re.search(r" connected (\d+x\d+)", out)
    return m.group(1) if m else "1920x1080"


def main():
    global SCENE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("theme", choices=palette.ids())
    ap.add_argument("--size", help="default: your primary screen")
    ap.add_argument("--still", action="store_true")
    ap.add_argument("--preview", metavar="PNG")
    ap.add_argument("--t", type=float, default=0.5)
    a = ap.parse_args()
    W, H = map(int, (a.size or screen_size()).split("x"))
    W, H = W & ~1, H & ~1  # yuv420p needs even sizes
    SCENE = Scene(W, H)
    if a.preview:
        Image.fromarray(SCENE.frame(a.t)).save(a.preview)
        return
    base = f"{palette.DATA}/wall/{a.theme}"
    os.makedirs(os.path.dirname(base), exist_ok=True)
    Image.fromarray(SCENE.frame(0.5)).save(base + ".png")
    if a.still:
        return
    n = int(LOOP * FPS)
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
           "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", base + ".tmp.mp4"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with multiprocessing.get_context("fork").Pool(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for i, data in enumerate(pool.imap(raw_frame, range(n))):
            p.stdin.write(data)
            if i % 30 == 0:
                print(f"frame {i}/{n}", file=sys.stderr, flush=True)
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    os.replace(base + ".tmp.mp4", base + ".mp4")
    print("done:", base + ".mp4")


if __name__ == "__main__":
    main()
