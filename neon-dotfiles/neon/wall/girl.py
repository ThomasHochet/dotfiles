"""Kairo (廻路), the original character of the wallpaper: a small 2.5D puppet drawn with cairo.

Every shape is defined on the front view of a head (x right, y down, 1 unit = half a face)
with a depth z, then turned by yaw / pitch / roll, so the parts slide over each other like a
Live2D model. Nothing is loaded from disk. Try it:  girl.py THEME out.png
"""
import math, os, random, sys

import cairo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(a, b, t):
    return tuple(u + (v - u) * t for u, v in zip(a, b))


def curve(pts, closed=False, n=10):
    """Catmull-Rom through the points; a point given twice in a row is a sharp corner."""
    out, m = [], len(pts)
    for i in range(m if closed else m - 1):
        p1, p2 = pts[i], pts[(i + 1) % m]
        if p1 == p2:
            continue
        p0 = pts[(i - 1) % m] if closed or i else p1
        p3 = pts[(i + 2) % m] if closed or i + 2 < m else p2
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


class Girl:
    def __init__(self, colors, cx, cy, unit, loop):
        self.c = {k: palette.unit(v) for k, v in colors.items()}
        self.cx, self.cy, self.u, self.loop = cx, cy, unit, loop

    # ------------------------------------------------------------ acting
    def pose(self, t):
        L, w = self.loop, 2 * math.pi / self.loop
        # 0 = dreaming at the sky, 1 = looking at you
        you = ease((t - 6.0) / .9) - ease((t - 11.6) / 1.5)
        eyes = ease((t - 5.85) / .35) - ease((t - 11.35) / .5)  # eyes lead, the head follows
        blink = 0
        for b in (1.9, 5.95, 8.3, 8.62, 11.45, 14.2):
            d = (t - b) / .13
            blink = max(blink, 1 - abs(d) if abs(d) < 1 else 0)
        breath = math.sin(w * 4 * t)
        self.yaw = -.42 + .54 * you + .025 * math.sin(w * t)
        self.pitch = .34 - .37 * you + .012 * math.sin(w * 2 * t + 1)
        self.roll = -.10 + .17 * you + .01 * math.sin(w * 2 * t)
        self.gx, self.gy = -.35 * (1 - eyes) + .0 * eyes, -.75 * (1 - eyes) + .04 * eyes
        self.gx += .06 * math.sin(w * 3 * t) * (1 - eyes)
        self.open = (1 - ease(blink * 1.25)) * (.98 - .12 * you)
        self.smile = .25 + .75 * ease((t - 7.0) / .8) * (1 - ease((t - 11.4) / 1.0))
        self.breath, self.t, self.w = breath, t, w
        self.grow = 0

    def sway(self, k, amp=1.0):
        """Loop-safe hair movement."""
        return amp * (.6 * math.sin(self.w * 3 * self.t + k * 1.7) + .4 * math.sin(self.w * 5 * self.t + k * 2.9))

    # ------------------------------------------------------------ projection
    @staticmethod
    def bulge(x, y):
        return .95 * math.sqrt(max(0.0, 1 - (x / 1.12) ** 2 - ((y - .1) / 1.5) ** 2))

    def head(self, x, y, z=None, dz=0.0):
        z = (self.bulge(x, y) if z is None else z) + dz
        sy, cy, sp, cp, sr, cr = (f(a) for a in (self.yaw, self.pitch, self.roll) for f in (math.sin, math.cos))
        x, z = x * cy + z * sy, z * cy - x * sy
        y = y * cp - z * sp
        py = 1.05  # tilt around the top of the neck
        x, y = x * cr - (y - py) * sr, x * sr + (y - py) * cr + py
        return self.cx + x * self.u, self.cy + (y + .018 * self.breath) * self.u

    def body(self, x, y):
        s = 1 + .006 * self.breath
        return self.cx + x * self.u * s, self.cy + (y - .022 * self.breath * (1 if y < 2.6 else .6)) * self.u

    # ------------------------------------------------------------ pens
    def path(self, c, pts):
        c.new_path()
        for p in pts:
            c.line_to(*p)

    def fill(self, c, pts, col, a=1):
        self.path(c, pts)
        c.close_path()
        c.set_source_rgba(*(self.c[col] if isinstance(col, str) else col), a)
        c.fill()

    def ink(self, c, pts, width, col="line", a=1, taper=(.15, .15)):
        """Brush stroke whose width swells from and tapers to a point."""
        n = len(pts)
        if n < 2:
            return
        left, right = [], []
        for i, (x, y) in enumerate(pts):
            x0, y0 = pts[max(0, i - 1)]
            x1, y1 = pts[min(n - 1, i + 1)]
            d = math.hypot(x1 - x0, y1 - y0) or 1
            q = i / (n - 1)
            w = width * self.u * .5 * min(1, (q / taper[0]) if taper[0] else 1, ((1 - q) / taper[1]) if taper[1] else 1) ** .7
            nx, ny = -(y1 - y0) / d * w, (x1 - x0) / d * w
            left.append((x + nx, y + ny))
            right.append((x - nx, y - ny))
        self.fill(c, left + right[::-1], col, a)

    def H(self, pts, dz=0.0, closed=False, z=None, n=10):
        return [self.head(p[0], p[1], p[2] if len(p) > 2 else z, dz) for p in curve(pts, closed, n)]

    def lock(self, c, pts, width, col="hair", z=None, dz=.12, sway=0.0, k=0, root=.55, edge=True, shine=0.0):
        """A tapering strand of hair along a centre line."""
        m = len(pts) - 1
        pts = [tuple([p[0] + self.sway(k) * sway * (i / m) ** 2, *p[1:]]) for i, p in enumerate(pts)]
        line = self.H(pts, dz, z=z, n=12)
        n, left, right = len(line), [], []
        for i, (x, y) in enumerate(line):
            x0, y0 = line[max(0, i - 1)]
            x1, y1 = line[min(n - 1, i + 1)]
            d = math.hypot(x1 - x0, y1 - y0) or 1
            q = i / (n - 1)
            prof = (root + (1 - root) * math.sin(min(1, q / .45) * math.pi / 2)) * (1 - max(0, (q - .35) / .65) ** 1.7)
            w = (width * .5 * prof + self.grow * .5) * self.u
            nx, ny = -(y1 - y0) / d * w, (x1 - x0) / d * w
            left.append((x + nx, y + ny))
            right.append((x - nx, y - ny))
        self.fill(c, left + right[::-1], col)
        if shine:
            a, b = int(n * .22), int(n * .55)
            self.ink(c, [mix(l, r, .35) for l, r in zip(left, right)][a:b], width * .16, "hair_light", shine, (.5, .5))
        if edge:
            self.ink(c, left, .016, "hair_line", .9, (.3, .05))
            self.ink(c, right, .016, "hair_line", .9, (.3, .05))

    # ------------------------------------------------------------ drawing
    def draw(self, c, t):
        self.pose(t)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        self.back_hair(c)
        self.torso(c)
        self.face(c)
        self.eyes(c)
        self.front_hair(c)
        self.headset(c)

    def strands(self, c, seed, n, root, tip, spread, width, col="hair", z0=.2, z1=.1, bend=.12, sway=.06, dz=.1):
        """A bundle of fine ink strands between two lines: root / tip = ((x0, y0), (x1, y1))."""
        r = random.Random(seed)
        for i in range(n):
            q = (i + r.random()) / n
            a, b = mix(root[0], root[1], q), mix(tip[0], tip[1], q)
            b = (b[0] + r.uniform(-1, 1) * spread, b[1] + r.uniform(-1, 1) * spread)
            m = mix(a, b, .55)
            m = (m[0] + r.uniform(.3, 1) * bend, m[1])
            self.lock(c, [(*a, z0), (*m, (z0 + z1) / 2), (*b, z1)], width * r.uniform(.35, 1.2), col, dz=dz, sway=sway, k=seed + i * .37, edge=False)

    CAP = [(-.99, .25, .0), (-1.10, -.4, .0), (-.80, -1.1, .15), (-.2, -1.42, .2), (.35, -1.40, .2), (.82, -1.08, .12), (1.02, -.45, .0), (.95, .0, .0), (.80, -.40, .45), (.50, -.82, .6), (.30, -.95, .7), (-.1, -.62, .85), (-.5, -.35, .75), (-.80, -.15, .5)]

    def back_hair(self, c):
        # bob: long on her right side (screen left), short on the other.
        # Two passes: a thin glowing outline around everything, then the ink.
        mass = [(-1.0, -.9, -.2), (-1.16, -.3, -.25), (-1.17, .5, -.3), (-1.1, 1.25, -.3), (-.95, 1.75, -.3), (-.4, 1.55, -.4), (.35, 1.0, -.5), (.82, .75, -.45), (1.0, .2, -.3), (1.0, -.5, -.25), (.75, -1.1, -.2), (0, -1.42, -.15)]
        self.flyaways(c)
        for col, self.grow in (("rim", .03), ("hair", 0)):
            for line in (self.H(mass, closed=True), self.H(self.CAP, .10, True)):
                self.path(c, line); c.close_path()
                c.set_source_rgb(*self.c[col]); c.set_line_width(self.grow * self.u); c.stroke_preserve(); c.fill()
            self.strands(c, 3, 26, ((-1.12, .3), (-.5, .7)), ((-1.28, 1.95), (-.5, 1.72)), .14, .085, col, z0=-.25, z1=-.3, bend=-.1, dz=0)
            self.strands(c, 4, 12, ((.4, .4), (.95, .2)), ((.45, 1.22), (.98, .95)), .09, .07, col, z0=-.4, z1=-.42, bend=.06, dz=0, sway=.03)
            self.side(c, col)

    def side(self, c, col="hair"):
        self.strands(c, 41, 26, ((-.78, -.7), (-1.04, -.4)), ((-.70, 1.12), (-1.16, 1.72)), .10, .13, col, z0=.25, z1=.12, bend=-.10, sway=.08)

    def flyaways(self, c):
        for k, (x, y, dx, dy) in enumerate([(-1.08, -.3, -.22, .62), (-1.12, .1, -.20, .55), (-1.14, .6, -.24, .60), (-1.0, -.7, -.30, .5), (.9, -.8, .26, .42), (-.1, -1.45, -.42, -.10), (.1, -1.45, .34, -.06), (.96, .3, .16, .50)]):
            self.lock(c, [(x, y, -.1), (x + dx * .75, y + dy * .25 - .05, -.1), (x + dx, y + dy, -.1)], .024, "flyaway", sway=.08, k=k, dz=0, edge=False, root=.3)

    def torso(self, c):
        B = lambda pts, closed=False: [self.body(*p) for p in curve(pts, closed)]  # noqa: E731
        nx = (self.head(0, 1.1, .2)[0] - self.cx) / self.u * .35
        neck = [(-.40 + nx, .8), (-.36 + nx * .5, 1.4), (-.42, 1.9), (-.6, 2.4), (-.6, 2.4), (.6, 2.4), (.6, 2.4), (.42, 1.9), (.36 + nx * .5, 1.4), (.42 + nx, .8)]
        self.fill(c, B(neck), "skin")
        c.save()
        self.path(c, B(neck)); c.close_path(); c.clip()
        jaw = [self.head(*p) for p in curve([(-.9, .5, .1), (-.5, 1.1, .35), (0, 1.42, .5), (.5, 1.1, .35), (.9, .5, .1)])]
        self.fill(c, jaw + [(x + .12 * self.u, y + .30 * self.u) for x, y in jaw][::-1], "skin_shade")
        for i in range(12):  # hatching in the shadow of the jaw
            x = .02 + i * .034
            self.ink(c, B([(x + nx, 1.25), (x + .02, 1.50 + .07 * math.sin(i * 2.1)), (x + .06, 1.72 + .14 * math.sin(i * 1.3))]), .010, "line", .7, (.1, .7))
        c.restore()
        self.ink(c, B([(-.38 + nx, 1.1), (-.36 + nx * .5, 1.4), (-.42, 1.9)]), .022, "line")
        self.ink(c, B([(.40 + nx, 1.1), (.36 + nx * .5, 1.4), (.42, 1.9)]), .022, "line")
        # jacket
        coat = [(-.5, 2.0), (-1.1, 2.2), (-1.75, 2.42), (-2.15, 2.85), (-2.35, 3.6), (-2.45, 4.8), (-2.45, 4.8), (2.45, 4.8), (2.45, 4.8), (2.35, 3.6), (2.15, 2.85), (1.75, 2.42), (1.1, 2.2), (.5, 2.0)]
        self.path(c, B(coat)); c.set_source_rgba(*self.c["rim"], .9); c.set_line_width(.035 * self.u); c.stroke()
        self.fill(c, B(coat), "coat")
        # standing collar, higher on one side, open in front
        left = [(-.46, 1.62), (-.46, 1.62), (-.72, 1.78), (-.95, 2.3), (-.95, 2.3), (-.3, 2.95), (.06, 3.1), (.06, 3.1), (-.06, 2.6), (-.34, 2.1)]
        right = [(.47, 1.50), (.47, 1.50), (.76, 1.70), (1.0, 2.3), (1.0, 2.3), (.4, 2.9), (.06, 3.1), (.06, 3.1), (.12, 2.6), (.36, 2.05)]
        for side in (left, right):
            p = B(side, True)
            self.fill(c, p, "coat")
            self.ink(c, p + p[:1], .022, "coat_line", 1, (.02, .02))
        self.ink(c, B([(-.64, 1.80), (-.80, 2.28), (-.22, 2.80)]), .04, "accent", 1, (.1, .3))
        self.ink(c, B([(.06, 3.1), (.10, 3.8), (.04, 4.8)]), .03, "coat_line", 1, (.05, .0))
        self.ink(c, B([(-1.02, 2.42), (-1.3, 3.1), (-1.22, 4.8)]), .035, "accent", 1, (.2, .0))
        r = random.Random(8)
        for i in range(26):  # scratchy folds
            s = r.choice((-1, 1)); x, y = r.uniform(.5, 2.0), r.uniform(2.6, 3.9)
            self.ink(c, B([(x * s, y), ((x + .06) * s, y + .25), ((x - .02) * s, y + r.uniform(.4, .8))]), .014, "coat_line", .7, (.4, .6))

    def face(self, c):
        ear = [(.88, .05, 0), (1.04, -.06, -.12), (1.10, .16, -.14), (1.0, .46, -.08), (.86, .55, 0)]
        self.fill(c, self.H(ear, closed=True), "skin"); self.ink(c, self.H(ear), .022, "line")
        self.ink(c, self.H([(.93, .08, 0), (1.02, .1, -.08), (.95, .36, -.04)]), .014, "line", .8)
        shape = [(0, -1.12, .3), (-.65, -.85, .2), (-.91, -.2, .08), (-.89, .30, .1), (-.76, .76, .2), (-.42, 1.18, .38), (-.10, 1.41, .52), (.10, 1.41, .52), (.42, 1.18, .38), (.76, .76, .2), (.89, .30, .1), (.91, -.2, .08), (.65, -.85, .2)]
        outline = self.H(shape, closed=True)
        self.fill(c, outline, "skin")
        c.save()
        self.path(c, outline); c.close_path(); c.clip()
        x0, y0 = self.head(0, .35); x1, y1 = self.head(0, 1.4)
        g = cairo.LinearGradient(x0, y0, x1, y1)  # warm gradient towards the chin
        g.add_color_stop_rgba(0, *self.c["blush"], 0); g.add_color_stop_rgba(1, *self.c["blush"], .42)
        c.set_source(g); c.paint()
        self.fill(c, self.H([(-1.1, -1.2), (-1.0, .10), (-.7, -.10), (-.3, -.22), (.1, -.36), (.5, -.5), (1.0, -.3), (1.1, -1.2)]), "skin_shade", .8)
        self.fill(c, self.H([(-1.05, -.2), (-.74, .1), (-.72, .6), (-.5, 1.0), (-.9, 1.1)], closed=True), "skin_shade", .6)
        c.restore()
        self.ink(c, self.H(shape[2:-1]), .024, "line", 1, (.12, .12))
        # nose: one long line from the bridge, a nostril
        self.ink(c, self.H([(-.10, .12), (-.055, .34), (-.10, .62), (-.085, .70), (-.02, .72)], .12), .018, "line", .95, (.6, .3))
        self.ink(c, self.H([(.05, .715), (.09, .70)], .08), .022, "line", .9, (.5, .5))
        # mouth
        m = self.smile
        lip = [(-.21, .985 - .03 * m), (-.08, .97), (0, .985), (.08, .97), (.23, .985 - .05 * m)]
        self.fill(c, self.H([(-.15, .965), (-.04, .925), (0, .935), (.04, .925), (.15, .965), (0, .985)], .05, True), "mouth", .45)
        self.ink(c, self.H(lip, .04), .024, "line", 1, (.3, .3))
        self.ink(c, self.H([(-.07, 1.085), (.0, 1.10), (.08, 1.085)], .02), .016, "line", .7, (.5, .5))
        # circuit mark on the cheek
        for pts in ([(.50, .50), (.50, .50), (.50, .66), (.50, .66), (.58, .74)], [(.57, .50), (.57, .50), (.57, .60), (.57, .60), (.65, .68)]):
            self.ink(c, self.H(pts, .01), .018, "accent", 1, (.05, .05))

    def eyes(self, c):
        o = self.open
        for s in (-1, 1):
            ex, ey = .42 * s, .25
            E = lambda pts, dz=.0: self.H([(ex + x * s, ey + y) for x, y in pts], dz)  # noqa: B023,E731
            lo = [(-.20, .06), (-.08, .105), (.06, .115), (.18, .08), (.26, -.02)]
            hi = [(-.20, .045), (-.11, -.045), (.03, -.085), (.17, -.07), (.26, -.025)]
            shut = [.06, .10, .115, .085, -.015]
            hi = [(x, y * o + z * (1 - o)) for (x, y), z in zip(hi, shut)]
            white = E(hi) + E(lo)[::-1]
            if o > .12:
                self.fill(c, white, "eye_white")
                c.save()
                self.path(c, white); c.close_path(); c.clip()
                x, y = self.head(ex + self.gx * .13, ey + .0 + self.gy * .07)
                r = .118 * self.u
                k = math.cos(self.yaw) * .4 + .6
                def disc(f, col, dx=0, dy=0):  # noqa: E306
                    c.save(); c.translate(x + dx * r, y + dy * r); c.scale(r * f * k, r * f * 1.05); c.new_path(); c.arc(0, 0, 1, 0, 7); c.restore()  # noqa: B023
                    c.set_source_rgb(*self.c[col]); c.fill()
                disc(1, "eye_dark"); disc(.86, "eye"); disc(.56, "eye_dark"); disc(.40, "eye_light"); disc(.24, "eye_dark")
                self.fill(c, E(hi) + [(p[0], p[1] + .045 * self.u) for p in E(hi)][::-1], "eye_dark", .55)
                disc(.17, "eye_white", -.42, -.2)
                c.restore()
            self.ink(c, E([(-.225, hi[0][1] + .03)] + hi[1:] + [(.35, hi[4][1] - .045)], .02), .05, "line", 1, (.4, .3))
            for a, b, w in (((.20, -.05), (.33, -.11), .022), ((.12, -.08), (.21, -.145), .016), ((.25, -.01), (.36, -.01), .018)):
                self.ink(c, E([(a[0], a[1] * o + .06 * (1 - o)), (b[0], b[1] * o + .08 * (1 - o))], .02), w, "line", 1, (0, .9))
            self.ink(c, E(lo, .0), .014, "line", .85, (.6, .2))
            for i in range(4):  # lower lashes
                self.ink(c, E([(.06 + i * .05, .115 - i * .012), (.075 + i * .06, .155 - i * .014)]), .010, "line", .8, (0, .8))
            self.ink(c, E([(-.15, -.075), (.0, -.145), (.16, -.135), (.27, -.085)]), .012, "line", .7, (.5, .4))
            self.ink(c, E([(-.12, .165), (.04, .19), (.15, .17)]), .010, "line", .45, (.5, .5))
            self.ink(c, self.H([(ex - .22 * s, -.05), (ex + .02 * s, -.13), (ex + .30 * s, -.08)], .04), .030, "line", 1, (.2, .7))

    def front_hair(self, c):
        # cap, parted high on screen right
        self.fill(c, self.H(self.CAP, .10, True), "hair")
        # fringe sweeping from the parting, long side covering the cheek
        self.strands(c, 40, 30, ((.34, -1.15), (-.70, -.95)), ((.02, -.02), (-.92, .30)), .07, .15, z0=.55, z1=.55, bend=-.10, sway=.03, dz=.12)
        self.side(c)
        self.strands(c, 42, 16, ((.34, -1.15), (.85, -.85)), ((.70, -.18), (1.0, .10)), .05, .12, z0=.5, z1=.1, bend=.12, sway=.02)
        # the neon streak
        for k, (x, w) in enumerate(((-.62, .10), (-.70, .06))):
            self.lock(c, [(.05, -1.15, .5), (-.45, -.85, .6), (x - .18, -.2, .45), (x - .22, .5, .25), (x - .16, 1.28, .2)], w, "accent", dz=.17, sway=.08, k=41 + k * .4, edge=False, root=.02)
        # scratched highlights
        self.strands(c, 50, 20, ((.25, -1.22), (-.85, -.90)), ((-.12, -.50), (-.98, -.10)), .12, .016, "hair_light", .55, .5, -.08, .03, .18)
        self.strands(c, 51, 10, ((.42, -1.22), (.85, -.95)), ((.66, -.6), (.97, -.35)), .08, .016, "hair_light", .4, .15, .08, .02, .16)

    def headset(self, c):
        P = lambda pts, n=1: [self.head(*p) for p in pts]  # noqa: E731
        pod = [(.93, .02, .12), (1.13, -.04, -.12), (1.16, .36, -.12), (1.04, .52, 0), (.92, .40, .12)]
        fin = [(1.0, -.02, -.02), (1.12, -.06, -.12), (1.34, -1.02, -.25), (1.22, -.84, -.2)]
        for pts in (fin, pod):
            p = P(pts)
            self.fill(c, p, "coat")
            self.path(c, p); c.close_path(); c.set_source_rgb(*self.c["metal"]); c.set_line_width(.018 * self.u); c.stroke()
        self.path(c, P([(1.06, -.12, -.07), (1.26, -.86, -.22)])); c.set_source_rgb(*self.c["accent"]); c.set_line_width(.022 * self.u); c.stroke()
        x, y = self.head(1.04, .22, 0)
        c.new_path(); c.arc(x, y, .06 * self.u, 0, 7); c.set_source_rgba(*self.c["accent"], .65 + .35 * math.sin(self.w * 8 * self.t)); c.fill()


def layer(girl, size, t):
    """Premultiplied RGB (0-255) and alpha (0-1) float arrays of the girl alone."""
    import numpy as np
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, *size)
    girl.draw(cairo.Context(s), t)
    s.flush()
    a = np.ndarray((size[1], size[0], 4), np.uint8, s.get_data(), strides=(s.get_stride(), 4, 1)).astype(np.float32)
    return a[..., 2::-1], a[..., 3:] / 255


def main():
    p = palette.load(sys.argv[1])
    W, H = 2400, 1300
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    c.set_source_rgb(*[v / 255 for v in p["wall"]["sky"][1]]); c.paint()
    for k, t in enumerate((3.0, 9.0)):
        Girl(p["wall"]["girl"], 600 + k * 1200, 500, 240, 16).draw(c, t)
    s.write_to_png(sys.argv[2])


if __name__ == "__main__":
    main()
