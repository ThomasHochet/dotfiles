#!/usr/bin/env python3
"""neon launcher — resident fullscreen overlay replacing rofi in the neon theme.

Listens on $XDG_RUNTIME_DIR/neon-launcher.sock for one JSON line per request:
  {"mode": "apps" | "windows" | "dmenu", "kind": "power"|"profile"|"keys"|"", "prompt": str, "items": [str]}
and answers {"sel": str|null} when the menu closes. ./menu is the client.
One-shot theme menu:  launcherd.py --themes   (JSON list on stdin, prints the chosen id)
Offscreen preview:    launcherd.py --shot out.png MODE [KIND] [QUERY]  (dmenu items / theme list on stdin)
"""
import hashlib, json, math, os, random, re, shlex, signal, socket, subprocess, sys, time, unicodedata

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo
import cairo

SOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "neon-launcher.sock")
STATE = os.path.expanduser("~/.local/share/neon/launcher.json")
ROFI_CACHE = os.path.expanduser("~/.cache/rofi3.druncache")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette

P = palette.active()
CYAN, MAGENTA, VIOLET, AMBER, RED, WHITE, FG, DIM, GLOW, LABEL, HUD = (
    palette.unit(P[k]) for k in ("primary", "accent", "second", "amber", "red", "bright", "fg", "dim", "glow", "label", "hud"))
GHOSTS = [palette.unit(g) for g in P["ghost"]]  # colour fringes around glitching text
MONO, JP, SERIF = "JetBrainsMono Nerd Font", "Noto Sans CJK JP", "Noto Serif CJK JP"
NOISE = "アカサタナハマヤラワ#%&@$/<>▓▒░01ΣΔΨ"

# tiles: English name -> kanji, accent
TILES = {
    "shutdown": ("停止", RED), "reboot": ("再起", AMBER), "suspend": ("休止", VIOLET), "hibernate": ("冬眠", VIOLET),
    "lock": ("施錠", CYAN), "logout": ("離脱", MAGENTA), "cancel": ("取消", DIM),
    "performance": ("全開", RED), "balanced": ("均衡", CYAN), "power saver": ("節電", VIOLET),
    "yes": ("実行", RED), "no": ("中止", CYAN),
}
ORDER = ["lock", "suspend", "hibernate", "logout", "reboot", "shutdown",
         "power saver", "balanced", "performance", "yes", "no", "cancel"]


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def plain(s):  # menu label without its icon glyph
    return re.sub(r"[^A-Za-z ]", "", s).strip()


def match(q, text):
    """Score text against query: prefix > word start > substring > subsequence; None = no match."""
    if not q:
        return 0
    total = 0
    for word in q.split():
        i = text.find(word)
        if i == 0:
            total += 100
        elif i > 0:
            total += 80 if not text[i - 1].isalnum() else 50
        else:
            pos, gaps = -1, 0
            for ch in word:
                n = text.find(ch, pos + 1)
                if n < 0:
                    return None
                gaps += n - pos - 1 if pos >= 0 else 0
                pos = n
            if gaps > 8:
                return None
            total += 20 - gaps
    return total


class Item:
    def __init__(self, raw, name, sub="", icon=None, keys="", data=None, runs=0):
        self.raw, self.name, self.sub, self.icon, self.data, self.runs = raw, name, sub, icon, data, runs
        self.fname, self.fkeys = fold(name), fold(sub + " " + keys)


class Launcher:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.s = H / 1680
        self.req = self.win = None
        self.icons = {}
        self.anim_until = 0
        self.runs = {}
        try:
            self.runs = json.load(open(STATE))
        except (OSError, ValueError):
            try:  # first start: take over rofi's usage counts
                for line in open(ROFI_CACHE):
                    n, _, i = line.strip().partition(" ")
                    self.runs[i] = int(n)
            except (OSError, ValueError):
                pass
        self.scan = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 4)
        c = cairo.Context(self.scan)
        c.set_source_rgba(0, 0, 0, P["scan"])
        c.rectangle(0, 3, 1, 1)
        c.fill()

    # ------------------------------------------------------------ data
    def load(self, req):
        self.mode, self.kind = req.get("mode", "apps"), req.get("kind", "")
        self.prompt = req.get("prompt", "")
        self.query, self.sel, self.top = "", 0, 0
        if self.mode == "apps":
            self.items = self.apps()
        elif self.mode == "windows":
            self.items = self.windows()
        elif self.mode == "dmenu":
            self.items = []
            for raw in req.get("items", []):
                name, sub = raw, ""
                if self.kind == "keys" and ": " in raw:
                    name, sub = raw.rsplit(": ", 1)
                self.items.append(Item(raw, name, sub))
        self.cards = self.mode == "themes"
        if self.cards:
            self.tiles = True
            self.items = [Item(t["id"], t["name"], t["about"], data=t) for t in req["items"]]
            self.sel = next((k for k, i in enumerate(self.items) if i.data["current"]), 0)
            self.filter()
            return
        names = [plain(i.raw).lower() for i in self.items]
        self.tiles = self.mode == "dmenu" and 0 < len(names) <= 8 and all(n in TILES for n in names)
        if self.tiles:
            self.items.sort(key=lambda i: ORDER.index(plain(i.raw).lower()))
        self.filter()

    def apps(self):
        out = []
        for a in Gio.AppInfo.get_all():
            if not a.should_show():
                continue
            i = a.get_id() or ""
            kw = " ".join(a.get_keywords() or []) if hasattr(a, "get_keywords") else ""
            gen = (a.get_generic_name() or "") if hasattr(a, "get_generic_name") else ""
            out.append(Item(i, a.get_display_name(), a.get_description() or gen, a.get_icon(),
                            f"{gen} {kw} {a.get_executable() or ''}", a, self.runs.get(i, 0)))
        out.sort(key=lambda x: (-x.runs, x.fname))
        return out

    def windows(self):
        try:
            tree = json.loads(subprocess.run(["i3-msg", "-t", "get_tree"], capture_output=True, timeout=2).stdout)
        except (subprocess.SubprocessError, ValueError):
            return []
        out = []

        def walk(n, ws):
            if n.get("type") == "workspace":
                ws = n.get("num")
            if n.get("type") == "dockarea" or ws == -1:
                return
            if n.get("window"):
                cl = (n.get("window_properties") or {}).get("class", "")
                out.append(Item(str(n["id"]), n.get("name") or cl, f"{cl} · workspace {ws}",
                                Gio.ThemedIcon.new(cl.lower()), "", n["id"]))
            for k in n.get("nodes", []) + n.get("floating_nodes", []):
                walk(k, ws)
        walk(tree, None)
        return out

    def filter(self):
        q = fold(self.query)
        if self.tiles:  # typing jumps to the matching tile
            self.view = self.items
            if q:
                for k, i in enumerate(self.view):
                    if (i.fname if self.cards else plain(i.raw).lower()).startswith(q):
                        self.sel = k
                        break
                else:
                    self.query = ""
        else:
            scored = []
            for n, i in enumerate(self.items):
                a, b = match(q, i.fname), match(q, i.fkeys) if q else None
                best = max([x for x in (a, b * .4 if b is not None else None) if x is not None], default=None)
                if best is not None:
                    scored.append((-(best + (min(i.runs, 20) if q else 0)), n, i))
            self.view = [i for _, _, i in sorted(scored, key=lambda t: t[:2])] if q else list(self.items)
            self.sel = self.top = 0
        self.kick()

    # ------------------------------------------------------------ animation
    def kick(self, dur=.26):
        self.t_sel = time.time()
        self.anim_until = self.t_sel + dur
        if self.win:
            self.win.queue_draw()

    def tick(self, *_):
        if not self.req:
            return False
        now = time.time()
        self.n_tick = getattr(self, "n_tick", 0) + 1
        if now < self.anim_until + .05:
            self.win.queue_draw()
        elif self.has_detail() and self.n_tick % 2 == 0:
            x, y, w, h = self.detail_rect()
            self.win.queue_draw_area(int(x), int(y), int(w), int(w))  # reticle only
        elif self.n_tick % 30 == 0 and not self.tiles:
            x, y, w, h = self.panel()
            self.win.queue_draw_area(int(x), int(y), int(w), int(190 * self.s))  # cursor blink
        return True

    def scramble(self, text):
        p = (time.time() - self.t_sel) / .22
        if p >= 1:
            return text
        k = int(len(text) * p)
        return text[:k] + "".join(c if c == " " else random.choice(NOISE) for c in text[k:k + 10])

    # ------------------------------------------------------------ geometry
    def has_detail(self):
        return self.mode in ("apps", "windows")

    def rows(self):
        return 9 if self.has_detail() else 14

    def row_h(self):
        return (76 if self.has_detail() else 52) * self.s

    def panel(self):
        s = self.s
        if self.cards:
            w, h = (self.per_page() * 500 + 70) * s, 640 * s
        elif self.tiles:
            w, h = (len(self.items) * 206 + 94) * s, 400 * s
        else:
            w, h = (1480 if self.has_detail() else 1300) * s, 260 * s + self.rows() * self.row_h()
        return (self.W - w) / 2, (self.H - h) / 2, w, h

    def per_page(self):
        return max(1, min(len(self.items), int((self.W / self.s - 150) // 500)))

    def list_rect(self):
        x, y, w, h = self.panel()
        s = self.s
        return x + 36 * s, y + 186 * s, (900 * s if self.has_detail() else w - 72 * s), self.rows() * self.row_h()

    def detail_rect(self):
        x, y, w, h = self.panel()
        s = self.s
        return x + w - 500 * s, y + 186 * s, 460 * s, self.rows() * self.row_h()

    def tile_rect(self, k):
        x, y, w, h = self.panel()
        s = self.s
        if self.cards:
            first = max(0, self.sel - self.per_page() + 1)  # scroll sideways when they don't all fit
            return x + (45 + (k - first) * 500) * s, y + 100 * s, 480 * s, 470 * s
        return x + (50 + k * 206) * s, y + 110 * s, 190 * s, 220 * s

    def visible(self, k):
        first = max(0, self.sel - self.per_page() + 1)
        return first <= k < first + self.per_page()

    def hit(self, mx, my):
        if self.tiles:
            for k in range(len(self.view)):
                x, y, w, h = self.tile_rect(k)
                if self.cards and not self.visible(k):
                    continue
                if x <= mx <= x + w and y <= my <= y + h:
                    return k
            return None
        x, y, w, h = self.list_rect()
        k = int((my - y) // self.row_h())
        if x <= mx <= x + w and 0 <= k < self.rows() and self.top + k < len(self.view):
            return self.top + k
        return None

    # ------------------------------------------------------------ drawing
    def text(self, c, s, x, y, size, col, font=MONO, bold=False, alpha=1, align="l", width=None, split=0, lines=1):
        lay = PangoCairo.create_layout(c)
        fd = Pango.FontDescription(f"{font}, {JP}")
        fd.set_absolute_size(size * self.s * Pango.SCALE)
        fd.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
        if font == SERIF:
            fd.set_weight(Pango.Weight.HEAVY)
        lay.set_font_description(fd)
        lay.set_text(s, -1)
        if width:
            lay.set_width(int(width * Pango.SCALE))
            lay.set_ellipsize(Pango.EllipsizeMode.END)
            lay.set_height(-lines)
            lay.set_alignment({"l": Pango.Alignment.LEFT, "c": Pango.Alignment.CENTER, "r": Pango.Alignment.RIGHT}[align])
        tw, th = lay.get_pixel_size()
        if not width:
            x -= {"l": 0, "c": tw / 2, "r": tw}[align]
        if lines == 1:
            y -= th / 2  # y is the vertical centre
        if split:
            for dx, cc in ((split, GHOSTS[0]), (-split, GHOSTS[1])):
                c.move_to(x + dx * self.s, y)
                c.set_source_rgba(*cc, .75 * alpha)
                PangoCairo.show_layout(c, lay)
        c.move_to(x, y)
        c.set_source_rgba(*col, alpha)
        PangoCairo.show_layout(c, lay)
        return tw, th

    @staticmethod
    def cut(c, x, y, w, h, k):
        """Rectangle with the top-right and bottom-left corners sliced off."""
        c.new_path()
        for px, py in ((x, y), (x + w - k, y), (x + w, y + k), (x + w, y + h), (x + k, y + h), (x, y + h - k)):
            c.line_to(px, py)
        c.close_path()

    def icon(self, gicon, size):
        key = (gicon.to_string() if gicon else "", size)
        if key not in self.icons:
            pb, th = None, Gtk.IconTheme.get_default()
            for g in (gicon, Gio.ThemedIcon.new("application-x-executable")):
                info = g and th.lookup_by_gicon(g, size, Gtk.IconLookupFlags.FORCE_SIZE)
                try:
                    pb = info.load_icon() if info else None
                except GLib.Error:
                    pb = None
                if pb:
                    break
            self.icons[key] = pb
        return self.icons[key]

    def draw(self, c):
        s, W, H = self.s, self.W, self.H
        accent = RED if self.kind == "power" else CYAN
        c.set_source_rgba(*P["scrim"])
        c.paint()
        pat = cairo.SurfacePattern(self.scan)
        pat.set_extend(cairo.EXTEND_REPEAT)
        pat.set_filter(cairo.FILTER_NEAREST)
        c.set_source(pat)
        c.paint()

        x, y, w, h = self.panel()
        self.cut(c, x, y, w, h, 34 * s)
        c.set_source_rgba(*HUD, .91)
        c.fill_preserve()
        c.set_source_rgba(*accent, .45)
        c.set_line_width(1.5 * s)
        c.stroke()
        # accents: left bar, sliced corners, hazard ticks
        c.set_source_rgb(*accent)
        c.rectangle(x - 2 * s, y, 5 * s, 120 * s)
        c.fill()
        c.set_source_rgb(*MAGENTA)
        c.set_line_width(4 * s)
        c.move_to(x + w - 34 * s, y); c.line_to(x + w, y + 34 * s); c.stroke()
        c.move_to(x, y + h - 34 * s); c.line_to(x + 34 * s, y + h); c.stroke()
        for k in range(9):
            c.set_source_rgba(*AMBER, .8)
            tx = x + w - (250 - k * 20) * s
            c.move_to(tx, y + h + 14 * s); c.line_to(tx + 10 * s, y + h + 14 * s)
            c.line_to(tx + 18 * s, y + h + 4 * s); c.line_to(tx + 8 * s, y + h + 4 * s)
            c.close_path(); c.fill()

        titles = {"themes": "主題 // THEME SELECT", "apps": "起動 // LAUNCH", "windows": "窓 // WINDOWS"}
        kinds = {"power": "電源 // POWER", "profile": "電力 // POWER PROFILE", "keys": "操作 // KEYBINDS"}
        title = titles.get(self.mode) or kinds.get(self.kind) or self.prompt or "選択 // SELECT"
        if self.tiles and {plain(i.raw).lower() for i in self.items} == {"yes", "no"}:
            title = f"確認 // {plain(self.prompt).upper() or 'CONFIRM'}?"
        self.text(c, "◢ " + title, x + 36 * s, y + 44 * s, 25, accent if self.kind == "power" else LABEL, JP, True)
        if self.cards:
            self.text(c, f"{len(self.items)} 件", x + w - 60 * s, y + 44 * s, 20, DIM, align="r")
            self.draw_cards(c)
        elif self.tiles:
            self.draw_tiles(c)
        else:
            self.text(c, f"{len(self.view)} / {len(self.items)} 件", x + w - 60 * s, y + 44 * s, 20, DIM, align="r")
            self.draw_list(c)
        keys = "←→ 選択   ENTER 決定   ESC 閉じる" if self.tiles else "↑↓ 選択   ENTER 決定   ESC 閉じる"
        self.text(c, keys, x + 50 * s, y + h - 30 * s, 18, DIM, JP)

    def draw_list(self, c):
        s = self.s
        x, y, w, h = self.panel()
        # query line
        qy = y + 112 * s
        self.text(c, "❯", x + 40 * s, qy, 34, CYAN, bold=True)
        tw = 0
        if self.query:
            tw, _ = self.text(c, self.query, x + 82 * s, qy, 36, WHITE, bold=True, split=2)
        else:
            self.text(c, "検索 // search", x + 104 * s, qy, 30, DIM, alpha=.8)
        if time.time() % 1 < .6:
            c.set_source_rgb(*CYAN)
            c.rectangle(x + 84 * s + tw, qy - 20 * s, 14 * s, 40 * s)
            c.fill()
        g = cairo.LinearGradient(x, 0, x + w, 0)
        g.add_color_stop_rgba(0, *CYAN, .9); g.add_color_stop_rgba(.6, *MAGENTA, .6); g.add_color_stop_rgba(1, *MAGENTA, 0)
        c.set_source(g)
        c.rectangle(x + 36 * s, y + 152 * s, w - 72 * s, 2 * s)
        c.fill()

        lx, ly, lw, lh = self.list_rect()
        rh = self.row_h()
        if not self.view:
            self.text(c, "該当なし", lx + lw / 2, ly + lh / 2 - 40 * s, 80, DIM, SERIF, align="c", split=3)
            self.text(c, "NO SIGNAL", lx + lw / 2, ly + lh / 2 + 40 * s, 24, MAGENTA, align="c")
        for k, it in enumerate(self.view[self.top:self.top + self.rows()]):
            ry, on = ly + k * rh, self.top + k == self.sel
            cy = ry + rh / 2
            if on:
                p = min(1, (time.time() - self.t_sel) / .12)
                self.cut(c, lx, ry + 3 * s, lw, rh - 6 * s, 14 * s)
                g = cairo.LinearGradient(lx, 0, lx + lw * max(p, .05), 0)
                g.add_color_stop_rgba(0, *GLOW, .34); g.add_color_stop_rgba(1, *GLOW, .02)
                c.set_source(g)
                c.fill()
                c.set_source_rgb(*MAGENTA)
                c.rectangle(lx, ry + 3 * s, 5 * s, rh - 20 * s)
                c.fill()
            name = self.scramble(it.name) if on else it.name
            col, sp = (WHITE, 1.5) if on else (FG, 0)
            if self.has_detail():
                self.text(c, f"{self.top + k + 1:02d}", lx + 22 * s, cy, 17, CYAN if on else DIM)
                pb = self.icon(it.icon, int(44 * s))
                if pb:
                    Gdk.cairo_set_source_pixbuf(c, pb, lx + 66 * s, cy - pb.get_height() / 2)
                    c.paint_with_alpha(1 if on else .8)
                dy = 13 * s if it.sub else 0
                self.text(c, name, lx + 130 * s, cy - dy, 25, col, bold=on, width=lw - 160 * s, split=sp)
                if it.sub:
                    self.text(c, it.sub, lx + 130 * s, cy + 18 * s, 16, DIM, width=lw - 160 * s)
            else:
                kw = 420 * s if it.sub else 0
                self.text(c, name, lx + 24 * s, cy, 21, col, width=lw - 60 * s - kw, split=sp)
                if it.sub:
                    self.text(c, it.sub, lx + lw - kw - 20 * s, cy, 21, CYAN if on else VIOLET, bold=True, align="r", width=kw)
        # scroll marker
        if len(self.view) > self.rows():
            f = self.rows() / len(self.view)
            c.set_source_rgba(*CYAN, .12); c.rectangle(lx + lw + 10 * s, ly, 3 * s, lh); c.fill()
            c.set_source_rgba(*CYAN, .9); c.rectangle(lx + lw + 10 * s, ly + lh * self.top / len(self.view), 3 * s, lh * f); c.fill()
        if self.has_detail() and self.view:
            self.draw_detail(c, self.view[self.sel])

    def draw_detail(self, c, it):
        s, t = self.s, time.time()
        x, y, w, h = self.detail_rect()
        cx, cy, R = x + w / 2, y + 205 * s, 185 * s
        c.set_line_cap(cairo.LINE_CAP_BUTT)
        # ticks, counter-rotating arcs, brackets
        a0 = t * .12
        for k in range(72):
            a, L = a0 + k * math.pi / 36, (14 if k % 6 == 0 else 6) * s
            c.set_source_rgba(*CYAN, .8 if k % 6 == 0 else .35)
            c.set_line_width(2 * s)
            c.move_to(cx + R * math.cos(a), cy + R * math.sin(a))
            c.line_to(cx + (R - L) * math.cos(a), cy + (R - L) * math.sin(a))
            c.stroke()
        burst = max(0, 1 - (t - self.t_sel) / .26)
        for n, r, sp, seg, gap, col, lw in ((3, .86, -.5, 1.5, 0, MAGENTA, 7), (4, .70, .8, .9, 0, WHITE, 3), (2, .93, .3, .6, 0, VIOLET, 3)):
            for k in range(n):
                a = t * sp + k * 2 * math.pi / n + burst * 2 * (1 if sp > 0 else -1)
                c.set_source_rgba(*col, .85)
                c.set_line_width(lw * s)
                c.arc(cx, cy, R * r, a, a + seg)
                c.stroke()
        pb = self.icon(it.icon, int(128 * s))
        if pb:
            px, py = cx - pb.get_width() / 2, cy - pb.get_height() / 2
            if burst:  # icon arrives in displaced slices
                n = 8
                for k in range(n):
                    hh = pb.get_height() / n
                    dx = random.uniform(-60, 60) * burst * s
                    c.save()
                    c.rectangle(px + dx, py + k * hh, pb.get_width(), hh)
                    c.clip()
                    Gdk.cairo_set_source_pixbuf(c, pb, px + dx, py)
                    c.paint()
                    c.restore()
            else:
                Gdk.cairo_set_source_pixbuf(c, pb, px, py)
                c.paint()
        ty = y + 432 * s
        self.text(c, "標的捕捉 // TARGET LOCK", cx, ty, 17, CYAN, JP, True, align="c")
        self.text(c, self.scramble(it.name), x, ty + 42 * s, 30, WHITE, bold=True, align="c", width=w, split=2)
        self.text(c, it.sub, x, ty + 72 * s, 18, FG, align="c", width=w, lines=2)
        if self.mode == "apps":
            ex = os.path.basename(it.data.get_executable() or "—")
            self.text(c, "実行", x + 30 * s, ty + 160 * s, 17, MAGENTA, JP, True)
            self.text(c, ex, x + 90 * s, ty + 160 * s, 18, DIM, width=w - 100 * s)
            self.text(c, "回数", x + 30 * s, ty + 194 * s, 17, MAGENTA, JP, True)
            self.text(c, f"{it.runs:03d}", x + 90 * s, ty + 194 * s, 18, DIM)

    def thumb(self, path, w, h):
        """Wallpaper cropped to w×h, cached on disk (the originals can be huge)."""
        if (path, w, h) not in self.icons:
            pb = None
            try:
                key = hashlib.md5(f"{path}{os.stat(path).st_mtime}{w}x{h}".encode()).hexdigest()
                cached = os.path.expanduser(f"~/.cache/neon/thumb-{key}.png")
                if os.path.exists(cached):
                    pb = GdkPixbuf.Pixbuf.new_from_file(cached)
                else:
                    _, iw, ih = GdkPixbuf.Pixbuf.get_file_info(path)
                    f = max(w / iw, h / ih)
                    big = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, math.ceil(iw * f), math.ceil(ih * f), False)
                    pb = big.new_subpixbuf((big.get_width() - w) // 2, (big.get_height() - h) // 2, w, h)
                    pb.savev(cached, "png", [], [])
            except (OSError, GLib.Error, TypeError):
                pass
            self.icons[(path, w, h)] = pb
        return self.icons[(path, w, h)]

    def draw_cards(self, c):
        """Theme picker: every card is drawn in its own theme's colours."""
        s, now = self.s, time.time()
        for k, it in enumerate(self.view):
            if not self.visible(k):
                continue
            x, y, w, h = self.tile_rect(k)
            t, on = it.data, k == self.sel
            col = {n: palette.unit(t[n]) for n in ("hud", "fg", "bright", "dim", "primary", "accent", "second", "amber")}
            cut, ih = 26 * s, 270 * s
            c.save()
            self.cut(c, x, y, w, h, cut)
            c.clip()
            c.set_source_rgb(*col["hud"])
            c.paint()
            pb = self.thumb(t["image"], int(w) + 1, int(ih))
            if pb:
                burst = max(0, 1 - (now - self.t_sel) / .26) if on else 0
                n = 9 if burst else 1
                for j in range(n):  # selected wallpaper arrives in displaced slices
                    dx = random.uniform(-70, 70) * burst * s
                    c.save()
                    c.rectangle(x, y + j * ih / n, w, ih / n)
                    c.clip()
                    Gdk.cairo_set_source_pixbuf(c, pb, x + dx, y)
                    c.paint()
                    c.restore()
            c.set_source_rgb(*col["accent"])
            c.rectangle(x, y + ih, w, 3 * s)
            c.fill()
            c.restore()
            name = self.scramble(it.name) if on else it.name
            self.text(c, t["kanji"], x + 28 * s, y + ih + 62 * s, 62, col["bright"], SERIF)
            self.text(c, name, x + 176 * s, y + ih + 46 * s, 28, col["bright"], bold=True, width=w - 190 * s)
            self.text(c, it.sub, x + 176 * s, y + ih + 84 * s, 16, col["fg"], width=w - 190 * s)
            for j, n in enumerate(("primary", "accent", "second", "amber", "fg", "dim")):  # swatches
                c.set_source_rgb(*col[n])
                sx, sy = x + (48 + j * 40) * s, y + h - 56 * s
                c.move_to(sx + 10 * s, sy); c.line_to(sx + 38 * s, sy); c.line_to(sx + 28 * s, sy + 22 * s); c.line_to(sx, sy + 22 * s)
                c.close_path()
                c.fill()
            if t["current"]:
                self.text(c, "● 使用中", x + w - 24 * s, y + h - 45 * s, 18, col["accent"], JP, True, align="r")
            self.cut(c, x, y, w, h, cut)
            c.set_source_rgba(*(CYAN if on else DIM), 1 if on else .45)
            c.set_line_width((4 if on else 1.5) * s)
            c.stroke()
            if on:
                c.set_source_rgb(*MAGENTA)
                c.set_line_width(6 * s)
                c.move_to(x + w - cut, y); c.line_to(x + w, y + cut); c.stroke()
                c.move_to(x, y + h - cut); c.line_to(x + cut, y + h); c.stroke()

    def draw_tiles(self, c):
        s = self.s
        for k, it in enumerate(self.view):
            x, y, w, h = self.tile_rect(k)
            en = plain(it.raw)
            jp, col = TILES[en.lower()]
            on = k == self.sel
            self.cut(c, x, y, w, h, 20 * s)
            g = cairo.LinearGradient(0, y + h, 0, y)
            g.add_color_stop_rgba(0, *col, .45 if on else .07); g.add_color_stop_rgba(1, *col, .04 if on else .01)
            c.set_source(g)
            c.fill_preserve()
            c.set_source_rgba(*col, 1 if on else .35)
            c.set_line_width((3 if on else 1.5) * s)
            c.stroke()
            cx = x + w / 2
            jit = random.uniform(-6, 6) * s if on and time.time() - self.t_sel < .2 else 0
            self.text(c, jp, cx + jit, y + 92 * s, 68, WHITE if on else FG, SERIF, align="c", split=3 if on else 0, alpha=1 if on else .75)
            self.text(c, (self.scramble(en) if on else en).upper(), cx, y + 176 * s, 19, col if on else DIM, bold=on, align="c")

    # ------------------------------------------------------------ window
    def open(self, req, reply):
        if self.req:
            self.close(None)
        self.load(req)
        self.reply = reply
        win = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_title("neon-launcher")
        vis = win.get_screen().get_rgba_visual()
        if vis:
            win.set_visual(vis)
        win.set_app_paintable(True)
        win.set_default_size(self.W, self.H)
        win.resize(self.W, self.H)
        win.move(self.ox, self.oy)
        win.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                       | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)

        def ondraw(_, c):
            c.set_operator(cairo.OPERATOR_SOURCE)
            c.set_source_rgba(0, 0, 0, 0)
            c.paint()
            c.set_operator(cairo.OPERATOR_OVER)
            self.draw(c)
            return True
        win.connect("draw", ondraw)
        win.connect("key-press-event", self.on_key)
        win.connect("motion-notify-event", self.on_motion)
        win.connect("button-release-event", self.on_click)
        win.connect("scroll-event", self.on_scroll)
        self.win, self.req, self.pointer = win, req, None
        self.kick()
        win.show_all()
        self.tries = 0
        GLib.timeout_add(20, self.grab, win)
        GLib.timeout_add(16, self.tick)

    def grab(self, win):
        """i3 still holds the keyboard until the shortcut is released, so retry for ~2 s."""
        if win is not self.win:
            return False
        seat = win.get_display().get_default_seat()
        if seat.grab(win.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None) == Gdk.GrabStatus.SUCCESS:
            return False
        self.tries += 1
        if self.tries > 100:
            self.close(None)
            return False
        return True

    def close(self, sel):
        if not self.req:
            return
        self.win.get_display().get_default_seat().ungrab()
        self.win.destroy()
        self.win.get_display().flush() if self.win.get_display() else None
        self.win = self.req = None
        reply, self.reply = self.reply, None
        reply(sel)

    def accept(self):
        if not self.view:
            return
        it = self.view[self.sel]
        self.close(it.raw)
        if self.mode == "apps":
            self.launch(it)
        elif self.mode == "windows":
            subprocess.Popen(["i3-msg", "-q", f"[con_id={it.data}] focus"])

    def launch(self, it):
        self.runs[it.raw] = self.runs.get(it.raw, 0) + 1
        try:
            tmp = STATE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.runs, f)
            os.replace(tmp, STATE)
        except OSError as e:
            print("launcher: could not save usage:", e, file=sys.stderr)
        if it.data.get_boolean("Terminal"):
            args = [a.replace("%%", "%") for a in shlex.split(it.data.get_commandline() or "") if not re.fullmatch(r"%[a-zA-Z]", a)]
            cmd = ["kitty", "-e", *args]
        else:
            cmd = ["gtk-launch", it.raw]
        subprocess.Popen(cmd, start_new_session=True, cwd=os.path.expanduser("~"),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ------------------------------------------------------------ input
    def move(self, d, wrap=True):
        n = len(self.view)
        if not n:
            return
        new = (self.sel + d) % n if wrap else max(0, min(n - 1, self.sel + d))
        if new == self.sel:
            return
        self.sel = new
        self.top = max(min(self.top, self.sel), self.sel - self.rows() + 1)
        self.kick()

    def on_key(self, _, ev):
        k = Gdk.keyval_name(ev.keyval) or ""
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        if k == "Escape" or (ctrl and k in ("c", "g")):
            self.close(None)
        elif k in ("Return", "KP_Enter"):
            self.accept()
        elif k in ("Down", "Tab") or (ctrl and k in ("n", "j")) or (self.tiles and k == "Right"):
            self.move(1)
        elif k in ("Up", "ISO_Left_Tab") or (ctrl and k in ("p", "k")) or (self.tiles and k == "Left"):
            self.move(-1)
        elif k in ("Page_Down", "Page_Up"):
            self.move(self.rows() * (1 if k == "Page_Down" else -1), wrap=False)
        elif k in ("Home", "End"):
            self.move(-10**6 if k == "Home" else 10**6, wrap=False)
        elif k == "BackSpace" and not ctrl:
            self.query = self.query[:-1]
            self.filter()
        elif ctrl and k in ("u", "w", "BackSpace"):
            self.query = "" if k == "u" else re.sub(r"\S*\s*$", "", self.query)
            self.filter()
        elif ctrl and k == "v":
            self.query += (Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() or "").split("\n")[0]
            self.filter()
        elif not ctrl and not ev.state & (Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.MOD4_MASK):
            u = Gdk.keyval_to_unicode(ev.keyval)
            if u >= 32:
                self.query += chr(u)
                self.filter()
        return True

    def on_motion(self, _, ev):
        if self.pointer is None:  # ignore the pointer until it really moves
            self.pointer = (ev.x_root, ev.y_root)
            return
        if abs(ev.x_root - self.pointer[0]) + abs(ev.y_root - self.pointer[1]) < 4:
            return
        k = self.hit(ev.x, ev.y)
        if k is not None and k != self.sel:
            self.sel = k
            self.kick()

    def on_click(self, _, ev):
        k = self.hit(ev.x, ev.y)
        x, y, w, h = self.panel()
        if k is not None and ev.button == 1:
            self.sel = k
            self.accept()
        elif not (x <= ev.x <= x + w and y <= ev.y <= y + h):
            self.close(None)

    def on_scroll(self, _, ev):
        ok, d = ev.get_scroll_direction()
        if ok:
            self.move(1 if d == Gdk.ScrollDirection.DOWN else -1, wrap=False)


def serve(L):
    if os.path.exists(SOCK):
        os.unlink(SOCK)
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(SOCK)
    os.chmod(SOCK, 0o600)
    srv.listen(4)

    def on_conn(*_):
        conn, _ = srv.accept()
        conn.settimeout(2)
        try:
            buf = b""
            while not buf.endswith(b"\n"):
                part = conn.recv(65536)
                if not part:
                    raise ValueError("truncated request")
                buf += part
            req = json.loads(buf)
        except (OSError, ValueError) as e:
            print("launcher: bad request:", e, file=sys.stderr)
            conn.close()
            return True

        def reply(sel):
            try:
                conn.sendall((json.dumps({"sel": sel}) + "\n").encode())
            except OSError:
                pass
            conn.close()
        L.open(req, reply)
        return True
    GLib.io_add_watch(srv.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN, on_conn)


def main():
    GLib.set_prgname("neon-launcher")
    # outside the neon themes, pass for rofi: your own picom config probably already has rules for it
    Gdk.set_program_class("Rofi" if palette.current() == "classic" else "NeonLauncher")
    if len(sys.argv) > 2 and sys.argv[1] == "--shot":
        L = Launcher(2520, 1680)
        mode, kind, q = (sys.argv[3:] + ["", "", ""])[:3]
        L.load({"mode": mode, "kind": kind, "items": json.load(sys.stdin) if mode == "themes" else sys.stdin.read().splitlines() if mode == "dmenu" else []})
        L.query = q
        L.filter()
        L.t_sel -= 5
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, L.W, L.H)
        c = cairo.Context(surf)
        c.set_source_surface(cairo.ImageSurface.create_from_png(palette.wall(P["id"])))
        c.paint()
        L.draw(c)
        t = time.time()
        for _ in range(10):
            L.draw(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, L.W, L.H)))
        print("ms/frame: %.1f" % ((time.time() - t) * 100))
        surf.write_to_png(sys.argv[2])
        return
    mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
    g = mon.get_geometry()
    L = Launcher(g.width, g.height)
    L.ox, L.oy = g.x, g.y
    if "--themes" in sys.argv:
        def chosen(sel):
            print(sel or "", flush=True)
            Gtk.main_quit()
        L.open({"mode": "themes", "items": json.load(sys.stdin)}, chosen)
        Gtk.main()
        return
    for i in L.apps()[:40]:  # warm the icon cache so the first open is instant
        L.icon(i.icon, int(44 * L.s))
    serve(L)
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    Gtk.main()


if __name__ == "__main__":
    main()
