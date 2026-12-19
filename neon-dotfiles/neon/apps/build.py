#!/usr/bin/env python3
"""Builds the app theme of one palette for every toolkit:  build.py ID OUTDIR
  GTK3          ~/.local/share/themes/Denno-*/gtk-3.0
  GTK4/Adwaita  OUTDIR/gtk-4.0   (linked to ~/.config/gtk-4.0 while active)
  Qt5/Qt6       ~/.config/Kvantum/Denno*
  KDE colours   OUTDIR/kdeglobals.ini  ·  Qt6 settings OUTDIR/qt6ct.conf
Run through ../theme, not by hand.
"""
import math, os, re, subprocess, sys
import cairo

HOME = os.path.expanduser("~")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette
import trayicons
from palette import rgb

P, OUT = palette.load(sys.argv[1]), sys.argv[2]
THEME, KV, ICONS, DARK = P["gtk"], P["kv"], P["icons"], P["scheme"] == "dark"
BG, VIEW, PANEL, RAISED, LINE, DEEP = (P[k] for k in ("bg", "view", "panel", "raised", "line", "deep"))
FG, BRIGHT, DIM, LABEL = P["fg"], P["bright"], P["dim"], P["label"]
CYAN, MAGENTA, VIOLET, AMBER, RED, GREEN = (P[k] for k in ("primary", "accent", "second", "amber", "red", "green"))
GLOW = P["glow"]  # tint of hovered / selected things


def mix(a, b, t):  # t of b over a
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


HOVER, PRESS, ON = mix(PANEL, GLOW, .16), mix(PANEL, GLOW, .34), mix(PANEL, GLOW, .26)
SEL = mix(VIEW, GLOW, .24)
EDGE = mix(PANEL, CYAN, .32)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


# ------------------------------------------------------------------ GTK assets
def frame_png(path, fill, edge, corner, cut=9, size=40, bar=None):
    """Launcher-style panel: top-right + bottom-left corners sliced, optional left bar."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(s)
    a, b = .5, size - .5
    pts = [(a, a), (b - cut, a), (b, a + cut), (b, b), (a + cut, b), (a, b - cut)]
    for p in pts:
        c.line_to(*p)
    c.close_path()
    if fill:
        c.set_source_rgb(*(v / 255 for v in rgb(fill)))
        c.fill_preserve()
    c.set_source_rgb(*(v / 255 for v in rgb(edge)))
    c.set_line_width(1)
    c.stroke()
    c.set_source_rgb(*(v / 255 for v in rgb(corner)))
    c.set_line_width(1.8)
    c.move_to(b - cut, a); c.line_to(b, a + cut); c.stroke()
    c.move_to(a, b - cut); c.line_to(a + cut, b); c.stroke()
    if bar:
        c.set_source_rgb(*(v / 255 for v in rgb(bar)))
        c.rectangle(0, 0, 2, size - cut - .5)
        c.fill()
    s.write_to_png(path)


FILL = {"btn": PANEL, "btn-hover": HOVER, "btn-press": PRESS, "btn-on": ON, "btn-off": BG, "btn-suggest": mix(PANEL, GLOW, .45),
        "btn-danger": mix(PANEL, RED, .30), "entry": VIEW, "entry-focus": VIEW, "popup": BG, "row": SEL}


def assets(d):
    os.makedirs(d, exist_ok=True)
    f = lambda n, *a, **k: frame_png(f"{d}/{n}.png", FILL[n], *a, **k)  # noqa: E731
    f("btn", EDGE, EDGE)
    f("btn-hover", CYAN, MAGENTA)
    f("btn-press", CYAN, MAGENTA)
    f("btn-on", CYAN, MAGENTA)
    f("btn-off", LINE, LINE)
    f("btn-suggest", CYAN, BRIGHT)
    f("btn-danger", RED, RED)
    f("entry", LINE, LINE)
    f("entry-focus", CYAN, MAGENTA)
    f("popup", CYAN, MAGENTA, bar=CYAN)
    f("row", SEL, SEL, cut=7, bar=MAGENTA)


# ------------------------------------------------------------------ GTK css
def gtk_css(v):
    """Shared stylesheet; v is 3 or 4."""
    def img(n):
        """Cut-corner fill (two half-height gradients) + outline (border-image; GTK never paints its middle)."""
        fill = FILL[n]
        g = lambda a: f"linear-gradient({a}deg, transparent 7px, {fill} 7px)"  # noqa: E731
        return (f'background-color: transparent; background-image: {g(45)}, {g(225)}; background-size: 100% 51%; '
                f'background-position: bottom, top; background-repeat: no-repeat; background-clip: border-box; background-origin: border-box; '
                f'border-image: url("assets/{n}.png") 11 / 11px stretch')
    names = dict(
        theme_bg_color=BG, theme_fg_color=FG, theme_base_color=VIEW, theme_text_color=FG,
        theme_selected_bg_color=SEL, theme_selected_fg_color=BRIGHT, insensitive_bg_color=BG, insensitive_fg_color=DIM,
        insensitive_base_color=VIEW, theme_unfocused_bg_color=BG, theme_unfocused_fg_color=FG, theme_unfocused_base_color=VIEW,
        theme_unfocused_text_color=FG, theme_unfocused_selected_bg_color=SEL, theme_unfocused_selected_fg_color=BRIGHT,
        borders=LINE, unfocused_borders=LINE, warning_color=AMBER, error_color=RED, success_color=GREEN,
        # libadwaita
        accent_color=CYAN, accent_bg_color=mix(PANEL, GLOW, .55), accent_fg_color=BRIGHT,
        destructive_color=RED, destructive_bg_color=mix(PANEL, RED, .5), destructive_fg_color=BRIGHT,
        window_bg_color=BG, window_fg_color=FG, view_bg_color=VIEW, view_fg_color=FG,
        headerbar_bg_color=PANEL, headerbar_fg_color=FG, headerbar_backdrop_color=BG, headerbar_border_color=LINE,
        sidebar_bg_color=BG, sidebar_fg_color=FG, sidebar_backdrop_color=BG, sidebar_border_color=LINE,
        secondary_sidebar_bg_color=BG, secondary_sidebar_fg_color=FG, secondary_sidebar_backdrop_color=BG,
        card_bg_color=PANEL, card_fg_color=FG, dialog_bg_color=BG, dialog_fg_color=FG,
        popover_bg_color=BG, popover_fg_color=FG, thumbnail_bg_color=PANEL, thumbnail_fg_color=FG,
        wm_bg=BG, wm_title=BRIGHT, wm_unfocused_title=DIM)
    out = ["/* generated by neon-dotfiles apps/build.py */"]
    if v == 3:
        out.append('@import url("adwaita-base.css");')
    out += [f"@define-color {k} {c};" for k, c in names.items()]
    if v == 4:
        out.append(":root {" + " ".join(f"--{k.replace('_', '-')}: {c};" for k, c in names.items() if k.split('_')[0] in
                   ("accent", "destructive", "window", "view", "headerbar", "sidebar", "secondary", "card", "dialog", "popover", "thumbnail")) + "}")
    win = "window, .background" if v == 4 else ".background, window, dialog"
    item = "menuitem" if v == 3 else "modelbutton"
    menu = "menu, .menu, .context-menu, .csd.popup decoration" if v == 3 else "popover.menu > contents"
    pop = "popover.background" if v == 3 else "popover > contents"
    out.append(f"""
{win} {{ background-color: {BG}; color: {FG}; }}
decoration, window.csd, .csd decoration, decoration:backdrop {{ border-radius: 0; box-shadow: none; background: none; border: 0 none; margin: 0; }}
scale highlight, scale > trough > highlight, progressbar progress, progressbar > trough > progress {{ margin: 0; }}
.view, iconview, textview text, textview > text, treeview.view, list, listview, gridview, columnview {{ background-color: {VIEW}; color: {FG}; }}
paned > separator {{ background-color: {LINE}; background-image: none; min-width: 1px; min-height: 1px; }}
separator {{ background-color: {LINE}; }}
scrolledwindow undershoot, scrolledwindow overshoot {{ background-image: none; box-shadow: none; }}
frame > border, .frame {{ border-color: {LINE}; border-radius: 0; }}
label:disabled, .dim-label {{ color: {DIM}; }}
*:link, link {{ color: {CYAN}; }}
selection, *:selected > selection, entry selection, text selection {{ background-color: {mix(VIEW, GLOW, .4)}; color: {BRIGHT}; }}

/* bars */
headerbar, .titlebar, toolbar, .toolbar, .primary-toolbar, searchbar > revealer > box, actionbar > revealer > box {{
  background-image: none; background-color: {PANEL}; color: {FG}; border-color: {LINE}; box-shadow: none; border-radius: 0; text-shadow: none; }}
headerbar {{ border-bottom: 1px solid {mix(LINE, CYAN, .35)}; box-shadow: inset 3px 0 {CYAN}; }}
headerbar:backdrop {{ background-color: {BG}; border-color: {LINE}; box-shadow: inset 3px 0 {LINE}; }}
headerbar .title {{ color: {BRIGHT}; font-family: "JetBrainsMono Nerd Font", "Noto Sans CJK JP"; font-weight: bold; }}
menubar, .menubar {{ background-color: {PANEL}; color: {FG}; box-shadow: inset 0 -1px {LINE}; }}
menubar > menuitem, menubar > item {{ padding: 5px 9px; }}
menubar > menuitem:hover, menubar > item:selected {{ background-color: {HOVER}; color: {CYAN}; box-shadow: inset 0 -2px {CYAN}; }}
statusbar {{ color: {DIM}; }}

/* buttons */
button, headerbar button, .linked > button, .linked:not(.vertical) > button, spinbutton button, combobox button, button.combo, dropdown > button, menubutton > button {{
  background-image: none; background-color: transparent; border: 1px solid transparent; border-radius: 0;
  box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; color: {FG}; outline-color: alpha({CYAN}, .5);
  {img("btn")}; }}
button:hover, headerbar button:hover, .linked > button:hover, combobox button:hover, dropdown > button:hover, menubutton > button:hover {{ color: {CYAN}; {img("btn-hover")}; }}
button:active, headerbar button:active, .linked > button:active {{ color: {BRIGHT}; {img("btn-press")}; }}
button:checked, headerbar button:checked, .linked > button:checked, menubutton > button:checked {{ color: {CYAN}; {img("btn-on")}; }}
button:disabled, headerbar button:disabled, .linked > button:disabled, button:disabled:checked {{ color: {mix(BG, DIM, .7)}; {img("btn-off")}; }}
button.suggested-action, headerbar button.suggested-action, button.default {{ color: {BRIGHT}; {img("btn-suggest")}; }}
button.destructive-action, headerbar button.destructive-action {{ color: {P['danger_fg']}; {img("btn-danger")}; }}
button.flat, button.titlebutton, windowcontrols > button, headerbar button.titlebutton, toolbar button, button.image-button.flat,
button.sidebar-button, spinbutton button, notebook > header tab button, calendar button, entry button {{ border-image: none; background-image: none; }}
button.flat:hover, button.titlebutton:hover, windowcontrols > button:hover, toolbar button:hover, button.sidebar-button:hover, spinbutton button:hover {{
  border-image: none; background-image: none; background-color: {HOVER}; color: {CYAN}; }}
button.flat:checked, toolbar button:checked {{ border-image: none; background-image: none; background-color: {ON}; color: {CYAN}; box-shadow: inset 0 -2px {CYAN}; }}
button.titlebutton.close:hover, windowcontrols > button.close:hover {{ background-image: none; background-color: {mix(PANEL, RED, .45)}; color: {BRIGHT}; }}

/* entries */
entry, spinbutton, spinbutton:not(.vertical), searchbar entry, headerbar entry {{
  background-image: none; background-color: transparent; border: 1px solid transparent; border-radius: 0; box-shadow: none; outline: none;
  color: {BRIGHT}; caret-color: {CYAN}; {img("entry")}; }}
entry:focus, entry:focus-within, spinbutton:focus, spinbutton:focus-within, headerbar entry:focus {{ {img("entry-focus")}; box-shadow: none; }}
entry:disabled, spinbutton:disabled {{ color: {DIM}; }}
spinbutton > entry, spinbutton > text {{ border-image: none; background: none; box-shadow: none; }}
entry progress, entry > progress {{ border-color: {CYAN}; }}

/* tabs */
notebook, notebook > stack, notebook > stack:not(:only-child) {{ background-color: {BG}; }}
notebook > header {{ background-color: {PANEL}; border-color: {LINE}; }}
notebook > header tab, tabbar tab {{ color: {DIM}; border-radius: 0; }}
notebook > header tab:hover {{ color: {FG}; background-color: {HOVER}; box-shadow: none; }}
notebook > header.top > tabs > tab:checked, notebook > header.top tab:checked {{ color: {CYAN}; background-color: {BG}; box-shadow: inset 0 -3px {CYAN}; }}
notebook > header.bottom > tabs > tab:checked, notebook > header.bottom tab:checked {{ color: {CYAN}; background-color: {BG}; box-shadow: inset 0 3px {CYAN}; }}
notebook > header.left > tabs > tab:checked, notebook > header.left tab:checked {{ color: {CYAN}; background-color: {BG}; box-shadow: inset -3px 0 {CYAN}; }}
notebook > header.right > tabs > tab:checked, notebook > header.right tab:checked {{ color: {CYAN}; background-color: {BG}; box-shadow: inset 3px 0 {CYAN}; }}

/* lists */
treeview.view:hover, row.activatable:hover, listview > row:hover, gridview > child:hover {{ background-color: {mix(VIEW, GLOW, .08)}; }}
.view:selected, iconview:selected, treeview.view:selected, flowboxchild:selected, gridview > child:selected {{
  background-color: {SEL}; color: {BRIGHT}; border-radius: 0; }}
row {{ border-radius: 0; }}
row:selected, list > row:selected, listview > row:selected, .navigation-sidebar > row:selected {{ background-color: {SEL}; color: {BRIGHT}; box-shadow: inset 3px 0 {MAGENTA}; }}
placessidebar, .sidebar, .sidebar list, placessidebar list, .navigation-sidebar {{ background-color: {BG}; border-color: {LINE}; }}
treeview.view header button, columnview > header > button {{ border-image: none; background-image: none; background-color: {PANEL}; color: {DIM}; border: 0 solid {LINE}; border-width: 0 1px 1px 0; box-shadow: none; }}
treeview.view header button:hover, columnview > header > button:hover {{ border-image: none; background-image: none; background-color: {HOVER}; color: {CYAN}; }}

/* menus, popovers, tooltips */
{menu} {{ background-color: {BG}; color: {FG}; border: 1px solid {mix(BG, CYAN, .6)}; border-left: 3px solid {CYAN}; border-radius: 0; padding: 4px; box-shadow: none; }}
{pop} {{ background-color: {BG}; color: {FG}; border: 1px solid {mix(BG, CYAN, .6)}; border-radius: 0; box-shadow: none; }}
{item}, menu menuitem {{ border-radius: 0; padding: 5px 9px; }}
{item}:hover, menu menuitem:hover, {item}:selected {{ background-color: transparent; color: {BRIGHT}; {img("row")}; }}
tooltip, tooltip.background, tooltip > contents {{ background-color: {BG}; color: {FG}; border: 1px solid {MAGENTA}; border-radius: 0; box-shadow: none; }}

/* toggles */
check, radio {{ background-image: none; background-color: {VIEW}; border: 1px solid {mix(LINE, CYAN, .35)}; box-shadow: none; color: {BG}; }}
check {{ border-radius: 0; }}
check:hover, radio:hover {{ border-color: {CYAN}; }}
check:checked, radio:checked, check:indeterminate {{ background-image: none; background-color: {CYAN}; border-color: {CYAN}; color: {BG}; }}
check:disabled, radio:disabled {{ background-color: {BG}; border-color: {LINE}; color: {DIM}; }}
menu menuitem check, menu menuitem radio {{ color: {CYAN}; background-color: {VIEW}; }}
menu menuitem check:checked, menu menuitem radio:checked {{ color: {BG}; background-color: {CYAN}; }}
switch {{ background-image: none; background-color: {VIEW}; border: 1px solid {LINE}; border-radius: 0; box-shadow: none; color: {DIM}; outline-color: transparent; }}
switch:checked {{ background-color: {ON}; border-color: {CYAN}; color: {CYAN}; }}
switch > slider, switch slider {{ background-image: none; background-color: {DIM}; border: 0 none; border-radius: 0; box-shadow: none; }}
switch:checked > slider, switch:checked slider {{ background-color: {CYAN}; }}

/* scales, progress, scrollbars */
scale trough, scale > trough {{ background-image: none; background-color: {RAISED}; border: 0 none; border-radius: 0; box-shadow: none; outline: none; }}
scale highlight, scale > trough > highlight, progressbar progress, progressbar > trough > progress, levelbar block.filled {{
  background-image: linear-gradient(to right, {VIOLET}, {CYAN}); background-color: {CYAN}; border: 0 none; border-radius: 0; box-shadow: none; }}
scale slider, scale > trough > slider {{ background-image: none; background-color: {MAGENTA}; border: 0 none; border-radius: 0; box-shadow: none; min-width: 8px; min-height: 18px; margin: -7px 0; }}
scale.vertical slider, scale.vertical > trough > slider {{ min-width: 18px; min-height: 8px; margin: 0 -7px; }}
scale slider:hover, scale > trough > slider:hover {{ background-color: {mix(MAGENTA, BRIGHT, .35)}; }}
scale:disabled slider, scale:disabled highlight, scale:disabled > trough > slider, scale:disabled > trough > highlight {{ background-image: none; background-color: {LINE}; }}
progressbar trough, progressbar > trough, levelbar trough, levelbar block.empty {{ background-image: none; background-color: {RAISED}; border: 0 none; border-radius: 0; box-shadow: none; }}
scrollbar {{ background-color: transparent; border: 0 none; }}
scrollbar slider {{ background-color: {mix(LINE, CYAN, .25)}; border-radius: 0; }}
scrollbar slider:hover {{ background-color: {CYAN}; }}
scrollbar slider:active {{ background-color: {MAGENTA}; }}

/* misc */
infobar > revealer > box, infobar box {{ background-color: {RAISED}; color: {FG}; }}
calendar {{ background-color: {VIEW}; color: {FG}; border-color: {LINE}; }}
calendar:selected {{ background-color: {SEL}; color: {CYAN}; border-radius: 0; }}
.osd {{ background-color: alpha({BG}, .92); color: {FG}; border-radius: 0; }}
.card, .boxed-list, list.boxed-list, .content {{ border-radius: 0; }}
""")
    return "\n".join(out)


# ------------------------------------------------------------------ Kvantum
class Svg:
    """Lays elements out on a grid; Kvantum looks each one up by id."""

    def __init__(self):
        self.out, self.n = [], 0

    def add(self, name, w, h, body):
        x, y = (self.n % 24) * 50, (self.n // 24) * 50
        self.n += 1
        self.out.append(f'<g id="{name}" transform="translate({x},{y})"><rect width="{w}" height="{h}" fill="#000000" fill-opacity="0"/>{body}</g>')

    def frame(self, name, F, fill, edge, corner=None, cuts=True, sides="tblr", lw=1, fo=1, bar=None):
        """9-slice: interior + 8 border tiles; sliced top-right / bottom-left corners."""
        M, corner = 20, corner or edge
        R = lambda x, y, w, h, c, o=1: f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"' + (f' fill-opacity="{o}"' if o != 1 else "") + "/>"  # noqa: E731
        base = lambda w, h: R(0, 0, w, h, fill, fo) if fill else ""  # noqa: E731
        self.add(name, M, M, base(M, M))
        T = R(0, 0, M, lw, edge) if edge and "t" in sides else ""
        B = R(0, F - lw, M, lw, edge) if edge and "b" in sides else ""
        Lc, Lw = (bar, 3) if bar else (edge, lw)
        L = lambda h: R(0, 0, Lw, h, Lc) if Lc and ("l" in sides or bar) else ""  # noqa: E731
        Rr = lambda h: R(F - lw, 0, lw, h, edge) if edge and "r" in sides else ""  # noqa: E731
        self.add(f"{name}-top", M, F, base(M, F) + T)
        self.add(f"{name}-bottom", M, F, base(M, F) + B)
        self.add(f"{name}-left", F, M, base(F, M) + L(M))
        self.add(f"{name}-right", F, M, base(F, M) + Rr(M))
        self.add(f"{name}-topleft", F, F, base(F, F) + (T.replace(f'width="{M}"', f'width="{F}"')) + L(F))
        self.add(f"{name}-bottomright", F, F, base(F, F) + (B.replace(f'width="{M}"', f'width="{F}"')) + Rr(F))
        if cuts:
            t = 1.6
            op = f' fill-opacity="{fo}"' if fo != 1 else ""
            tri = lambda p: f'<path d="{p}" fill="{fill}"{op}/>' if fill else ""  # noqa: E731
            dia = f'<path d="M0,0 L{t},0 L{F},{F - t} L{F},{F} L{F - t},{F} L0,{t} Z" fill="{corner}"/>' if corner else ""
            self.add(f"{name}-topright", F, F, tri(f"M0,0 L{F},{F} L0,{F} Z") + dia)
            self.add(f"{name}-bottomleft", F, F, tri(f"M0,0 L{F},0 L{F},{F} Z") + dia)
        else:
            self.add(f"{name}-topright", F, F, base(F, F) + (T.replace(f'width="{M}"', f'width="{F}"')) + Rr(F))
            self.add(f"{name}-bottomleft", F, F, base(F, F) + (B.replace(f'width="{M}"', f'width="{F}"')) + L(F))

    def dump(self):
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{(self.n // 24 + 1) * 50}">\n' + "\n".join(self.out) + "\n</svg>\n"


def kvantum_svg():
    s = Svg()
    st = {"normal": (PANEL, EDGE, EDGE), "focused": (HOVER, CYAN, MAGENTA), "pressed": (PRESS, CYAN, MAGENTA), "toggled": (ON, CYAN, MAGENTA)}
    for k, (f, e, c) in st.items():
        s.frame(f"button-{k}", 7, f, e, c)
        s.frame(f"combo-{k}", 7, f, e, c)
        if k != "normal":
            s.frame(f"tbutton-{k}", 5, f, e, c)
    s.frame("tbutton-normal", 5, None, None, None, cuts=False)
    s.add("button-default-indicator", 16, 16, f'<path d="M9,16 L16,16 L16,9 Z" fill="{CYAN}"/>')
    s.frame("lineedit-normal", 6, VIEW, LINE)
    s.frame("lineedit-focused", 6, VIEW, CYAN, MAGENTA)
    s.frame("common-normal", 1, None, LINE, cuts=False)
    s.frame("common-focused", 1, None, mix(LINE, CYAN, .5), cuts=False)
    s.frame("dock-normal", 1, BG, LINE, cuts=False)
    s.frame("group-normal", 7, mix(BG, PANEL, .5), LINE, EDGE)
    s.frame("focus", 2, None, mix(LINE, CYAN, .5), cuts=False)
    s.frame("tabframe-normal", 2, BG, LINE, cuts=False)
    s.frame("tabBarFrame-normal", 2, None, None, None, cuts=False)
    s.frame("tab-normal", 7, PANEL, LINE, cuts=False, sides="tlr")
    s.frame("tab-focused", 7, HOVER, EDGE, cuts=False, sides="tlr")
    s.frame("tab-toggled", 7, BG, CYAN, MAGENTA, cuts=False, sides="t", lw=3)
    for k, f, c in (("normal", PANEL, LINE), ("focused", HOVER, EDGE), ("pressed", PRESS, CYAN), ("toggled", ON, CYAN)):
        s.frame(f"header-{k}", 1, f, c, cuts=False, sides="br")
    s.add("header-separator", 1, 20, f'<rect width="1" height="20" fill="{LINE}"/>')
    s.frame("itemview-focused", 3, GLOW, None, None, cuts=False, fo=.08)
    s.frame("itemview-pressed", 3, SEL, None, None, cuts=False, bar=MAGENTA)
    s.frame("itemview-toggled", 3, SEL, None, None, cuts=False, bar=MAGENTA)
    s.frame("menu-normal", 8, BG, mix(BG, CYAN, .6), MAGENTA, bar=CYAN)
    s.frame("menuitem-focused", 4, SEL, None, None, cuts=False, bar=MAGENTA)
    s.frame("menuitem-toggled", 4, SEL, None, None, cuts=False, bar=MAGENTA)
    s.frame("menuitem-pressed", 4, SEL, None, None, cuts=False, bar=MAGENTA)
    s.add("menuitem-separator", 20, 2, f'<rect y="1" width="20" height="1" fill="{LINE}"/>')
    s.frame("menubar-normal", 1, PANEL, LINE, cuts=False, sides="b")
    for k in ("focused", "pressed", "toggled"):
        s.frame(f"menubaritem-{k}", 3, HOVER, CYAN, cuts=False, sides="b", lw=2)
    s.frame("toolbar-normal", 1, PANEL, LINE, cuts=False, sides="b")
    s.frame("statusbar-normal", 1, BG, LINE, cuts=False, sides="t")
    s.frame("titlebar-normal", 2, BG, LINE, cuts=False)
    s.frame("titlebar-focused", 2, PANEL, CYAN, cuts=False, sides="b")
    s.frame("tooltip-normal", 7, BG, MAGENTA, CYAN)
    s.add("window-normal", 20, 20, f'<rect width="20" height="20" fill="{BG}"/>')
    s.add("dialog-normal", 20, 20, f'<rect width="20" height="20" fill="{BG}"/>')
    s.frame("progress-normal", 1, RAISED, LINE, cuts=False)
    s.frame("progress-pattern-normal", 1, mix(PANEL, GLOW, .6), CYAN, cuts=False)
    s.frame("progress-pattern-disabled", 1, LINE, LINE, cuts=False)
    s.frame("slider-normal", 1, RAISED, None, None, cuts=False)
    s.frame("slider-toggled", 1, CYAN, None, None, cuts=False)
    for k, c in (("normal", MAGENTA), ("focused", mix(MAGENTA, BRIGHT, .35)), ("pressed", BRIGHT), ("disabled", LINE)):
        for n in ("slidercursor", "slidercursor-tickless"):
            s.add(f"{n}-{k}", 18, 18, f'<path d="M5,0 L10,0 L13,3 L13,18 L8,18 L5,15 Z" fill="{c}"/>')
    for k, c in (("normal", mix(LINE, CYAN, .25)), ("focused", CYAN), ("pressed", MAGENTA)):
        s.frame(f"scrollbarslider-{k}", 2, c, None, None, cuts=False)
        s.add(f"grip-{k}", 8, 8, "")
        s.add(f"splitter-grip-{k}", 4, 20, f'<rect x="1.5" width="1" height="20" fill="{c}"/>')
        s.add(f"resize-grip-{k}", 12, 12, f'<path d="M12,3 L12,12 L3,12 Z" fill="{c}"/>')
        s.add(f"tab-close-{k}", 16, 16, f'<path d="M4,4 L12,12 M12,4 L4,12" stroke="{c if k != "normal" else DIM}" stroke-width="1.6"/>')
    s.frame("scrollbargroove-normal", 2, VIEW, None, None, cuts=False)
    s.add("splitter-normal", 4, 20, f'<rect x="1.5" width="1" height="20" fill="{LINE}"/>')
    s.add("toolbar-handle", 8, 20, f'<path d="M2,3 L6,3 M2,8 L6,8 M2,13 L6,13" stroke="{EDGE}" stroke-width="1.5"/>')
    s.add("toolbar-separator", 8, 20, f'<rect x="3.5" y="3" width="1" height="14" fill="{LINE}"/>')
    s.add("tab-tear", 2, 20, f'<rect width="2" height="20" fill="{MAGENTA}"/>')
    # dial
    s.add("dial", 40, 40, f'<circle cx="20" cy="20" r="15" fill="{PANEL}" stroke="{CYAN}" stroke-width="1.5"/>')
    s.add("dial-handle", 10, 10, f'<circle cx="5" cy="5" r="3.5" fill="{MAGENTA}"/>')
    s.add("dial-notches", 40, 40, "".join(
        f'<path d="M{20 + 17 * math.cos(a):.2f},{20 + 17 * math.sin(a):.2f} L{20 + 19.5 * math.cos(a):.2f},{20 + 19.5 * math.sin(a):.2f}" stroke="{DIM}" stroke-width="1"/>'
        for a in (math.radians(d) for d in range(120, 421, 30))))
    # check / radio
    for pre in ("", "menu-"):
        for k, e in (("normal", mix(LINE, CYAN, .4)), ("focused", CYAN)):
            box = f'<path d="M1,1 L12,1 L17,6 L17,17 L6,17 L1,12 Z" fill="{{f}}" stroke="{e}" stroke-width="1.4"/>'
            s.add(f"{pre}checkbox-{k}", 18, 18, box.format(f=VIEW))
            s.add(f"{pre}checkbox-checked-{k}", 18, 18, box.format(f=CYAN) + f'<path d="M4.5,9.5 L8,13 L13.5,5.5" fill="none" stroke="{BG}" stroke-width="2.4"/>')
            s.add(f"{pre}checkbox-tristate-{k}", 18, 18, box.format(f=VIEW) + f'<rect x="5" y="7.6" width="8" height="2.8" fill="{CYAN}"/>')
            ring = f'<circle cx="9" cy="9" r="7.6" fill="{VIEW}" stroke="{e}" stroke-width="1.4"/>'
            s.add(f"{pre}radio-{k}", 18, 18, ring)
            s.add(f"{pre}radio-checked-{k}", 18, 18, ring + f'<circle cx="9" cy="9" r="4" fill="{CYAN}"/>')
    # arrows & glyphs
    G = {"down": "M3,6 L8,11 L13,6", "up": "M3,10 L8,5 L13,10", "left": "M10,3 L5,8 L10,13", "right": "M6,3 L11,8 L6,13",
         "plus": "M8,3 L8,13 M3,8 L13,8", "minus": "M3,8 L13,8"}
    for k, c in (("normal", FG), ("focused", CYAN), ("pressed", BRIGHT), ("toggled", CYAN), ("disabled", LINE)):
        p = lambda d, w=1.8: f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}"/>'  # noqa: B023,E731
        for n, d in G.items():
            for pre in ("arrow", "flat-arrow", "tarrow", "spin"):
                s.add(f"{pre}-{n}-{k}", 16, 16, p(d, 2.2 if pre == "spin" else 1.8))
        s.add(f"carrow-{k}", 16, 16, p(G["down"]))
        s.add(f"tree-plus-{k}", 16, 16, p(G["right"]))
        s.add(f"tree-minus-{k}", 16, 16, p(G["down"]))
        s.add(f"mdi-close-{k}", 16, 16, p("M4,4 L12,12 M12,4 L4,12"))
        s.add(f"mdi-minimize-{k}", 16, 16, p("M4,12 L12,12"))
        s.add(f"mdi-maximize-{k}", 16, 16, p("M4,4 L12,4 L12,12 L4,12 Z"))
        s.add(f"mdi-restore-{k}", 16, 16, p("M6,4 L12,4 L12,10 M4,6 L10,6 L10,12 L4,12 Z"))
    return s.dump()


def kvantum_conf():
    def sec(name, el=None, n=0, base="PanelButtonCommand", **kw):
        o = [f"[{name}]"] + ([f"inherits={base}"] if base else [])
        if el:
            o += [f"frame.element={el}", f"interior.element={el}"]
        if n:
            o += [f"frame.{x}={n}" for x in ("top", "bottom", "left", "right")]
        return "\n".join(o + [f"{k.replace('__', '.')}={v}" for k, v in kw.items()]) + "\n"
    txt = dict(text__normal__color=FG, text__focus__color=BRIGHT, text__press__color=BRIGHT, text__toggle__color=CYAN)
    m = lambda t, b, l, r: dict(text__margin__top=t, text__margin__bottom=b, text__margin__left=l, text__margin__right=r)  # noqa: E731,E741
    return "\n".join([
        f"""[%General]
author=generated by neon-dotfiles
comment=sci-fi HUD
alt_mnemonic=true
attach_active_tab=false
mirror_doc_tabs=false
toolbar_interior_spacing=2
spread_progressbar=true
composite=true
menu_shadow_depth=0
tooltip_shadow_depth=0
spread_menuitems=true
splitter_width=4
scroll_width=10
scroll_arrows=false
scroll_min_extent=50
slider_width=4
slider_handle_width=18
slider_handle_length=18
tickless_slider_handle_size=18
center_toolbar_handle=true
check_size=18
progressbar_thickness=10
textless_progressbar=false
menubar_mouse_tracking=true
toolbutton_style=0
translucent_windows=false
blurring=false
popup_blurring=false
vertical_spin_indicators=false
inline_spin_indicators=true
spin_button_width=22
fill_rubberband=false
merge_menubar_with_toolbar=true
small_icon_size=16
large_icon_size=32
button_icon_size=16
toolbar_icon_size=22
combo_as_lineedit=false
combo_menu=true
hide_combo_checkboxes=true
animate_states=true
groupbox_top_label=true
layout_spacing=6
layout_margin=8
scrollbar_in_view=false
transient_scrollbar=false
submenu_overlap=0
tooltip_delay=-1
tree_branch_line=true
no_window_pattern=true
respect_DE=false
shadowless_popup=true
""",
        "[GeneralColors]\n" + "\n".join(f"{k}={v}" for k, v in {
            "window.color": BG, "base.color": VIEW, "alt.base.color": mix(VIEW, PANEL, .55), "button.color": PANEL,
            "light.color": RAISED, "mid.light.color": RAISED, "dark.color": DEEP, "mid.color": LINE,
            "highlight.color": mix(PANEL, GLOW, .5), "inactive.highlight.color": SEL,
            "text.color": FG, "window.text.color": FG, "button.text.color": FG, "disabled.text.color": mix(BG, DIM, .7),
            "tooltip.text.color": FG, "highlight.text.color": BRIGHT, "link.color": CYAN, "link.visited.color": VIOLET,
            "progress.indicator.text.color": BRIGHT}.items()) + "\n",
        """[Hacks]
transparent_ktitle_label=true
transparent_dolphin_view=false
transparent_menutitle=true
respect_darkness=true
kcapacitybar_as_progressbar=true
force_size_grip=false
iconless_pushbutton=false
iconless_menu=false
disabled_icon_opacity=50
normal_default_pushbutton=true
single_top_toolbar=false
tint_on_mouseover=0
no_selection_tint=true
transparent_arrow_button=true
middle_click_scroll=false
""",
        sec("PanelButtonCommand", "button", 7, None, frame="true", interior="true", indicator__size=9, indicator__element="arrow",
            text__shadow=0, text__iconspacing=6, frame__expansion=0, **m(3, 3, 5, 5), **txt),
        sec("PanelButtonTool", "button", 7, **m(2, 2, 2, 2)),
        sec("ToolbarButton", "tbutton", 5, indicator__element="tarrow", **m(2, 2, 2, 2)),
        sec("Dock", "dock", 1), sec("DockTitle", frame="false", interior="false", text__bold="true", text__normal__color=LABEL, text__focus__color=LABEL),
        sec("IndicatorSpinBox", "lineedit", 4, indicator__element="spin", indicator__size=9, **m(2, 2, 2, 2)),
        sec("RadioButton", frame="false", interior__element="radio", min_width="+0.3font", min_height="+0.3font"),
        sec("CheckBox", frame="false", interior__element="checkbox", min_width="+0.3font", min_height="+0.3font"),
        sec("Focus", "focus", 2), sec("GenericFrame", "common", 1, interior="false"),
        sec("LineEdit", "lineedit", 6, text__focus__color=BRIGHT, **m(2, 2, 3, 3)), sec("ToolbarLineEdit", "lineedit", 6, "LineEdit"),
        sec("DropDownButton", indicator__element="arrow-down"), "[IndicatorArrow]\nindicator.element=arrow\nindicator.size=9\n",
        sec("ToolboxTab", "button", 7, text__press__color=CYAN),
        sec("Tab", "tab", 7, indicator__element="tab", indicator__size=14, text__toggle__color=CYAN, **{**m(3, 3, 8, 8)}).replace(f"text.normal.color={FG}", ""),
        sec("TabFrame", "tabframe", 2), sec("TabBarFrame", "tabBarFrame", 0, frame="false", interior="false"),
        sec("TreeExpander", indicator__element="tree", indicator__size=10),
        sec("HeaderSection", "header", 1, text__normal__color=DIM, text__toggle__color=CYAN, **m(3, 3, 5, 5)),
        "[SizeGrip]\nindicator.element=resize-grip\n",
        sec("Toolbar", "toolbar", 1, indicator__element="toolbar", indicator__size=5),
        sec("Slider", "slider", 1, interior="true"), "[SliderCursor]\nframe=false\ninterior.element=slidercursor\n",
        sec("Progressbar", "progress", 1, text__bold="true", text__press__color=BRIGHT, text__toggle__color=BRIGHT, **m(0, 0, 2, 2)),
        sec("ProgressbarContents", "progress-pattern", 1, frame="true"),
        sec("ItemView", "itemview", 3, text__press__color=BRIGHT, text__toggle__color=BRIGHT, **m(2, 2, 4, 4)),
        "[Splitter]\nindicator.size=20\nframe=false\ninterior.element=splitter\nindicator.element=splitter-grip\n",
        "[Scrollbar]\nindicator.element=arrow\nindicator.size=8\n",
        sec("ScrollbarSlider", "scrollbarslider", 2, indicator__element="grip", indicator__size=0),
        sec("ScrollbarGroove", "scrollbargroove", 2),
        sec("Menu", "menu", 8), sec("MenuItem", "menuitem", 4, indicator__element="menuitem", text__focus__color=BRIGHT, **m(3, 3, 6, 6)),
        sec("MenuBar", "menubar", 1), sec("MenuBarItem", "menubaritem", 3, text__focus__color=CYAN, text__press__color=CYAN, **m(2, 2, 5, 5)),
        sec("TitleBar", "titlebar", 2, indicator__element="mdi", indicator__size=14, text__bold="true"),
        sec("ComboBox", "combo", 7, indicator__element="carrow", **m(2, 2, 4, 4)),
        sec("GroupBox", "group", 7, text__bold="true", text__normal__color=LABEL, **m(2, 2, 2, 2)),
        sec("ToolTip", "tooltip", 7, **m(1, 1, 3, 3)), sec("StatusBar", "statusbar", 1),
        "[Window]\ninterior=true\ninterior.element=window\n", "[Dialog]\ninterior=true\ninterior.element=dialog\n",
    ])


# ------------------------------------------------------------------ KDE / qt6ct
def kde_colors():
    t = lambda h: ",".join(map(str, rgb(h)))  # noqa: E731
    out = []
    for g, (bg, alt, fg) in {"Button": (PANEL, RAISED, FG), "Complementary": (BG, PANEL, FG), "Header": (PANEL, BG, FG), "Header][Inactive": (BG, PANEL, DIM),
                             "Selection": (mix(PANEL, GLOW, .4), SEL, BRIGHT), "Tooltip": (BG, PANEL, FG), "View": (VIEW, mix(VIEW, PANEL, .55), FG), "Window": (BG, PANEL, FG)}.items():
        out += [f"[Colors:{g}]"] + [f"{k}={t(v)}" for k, v in dict(
            BackgroundAlternate=alt, BackgroundNormal=bg, DecorationFocus=CYAN, DecorationHover=CYAN, ForegroundActive=CYAN, ForegroundInactive=DIM,
            ForegroundLink=CYAN, ForegroundNegative=RED, ForegroundNeutral=AMBER, ForegroundNormal=fg, ForegroundPositive=GREEN, ForegroundVisited=VIOLET).items()] + [""]
    out += ["[ColorEffects:Disabled]", f"Color={t(BG)}", "ColorAmount=0.4", "ColorEffect=2", "ContrastAmount=0.5", "ContrastEffect=1", "IntensityAmount=0", "IntensityEffect=0", "",
            "[ColorEffects:Inactive]", "Enable=false", "ChangeSelectionColor=false", "",
            "[WM]", f"activeBackground={t(PANEL)}", f"activeForeground={t(BRIGHT)}", f"inactiveBackground={t(BG)}", f"inactiveForeground={t(DIM)}", "",
            "[Icons]", f"Theme={ICONS}", "", "[UiSettings]", f"ColorScheme={KV}", ""]
    return "\n".join(out)


def adwaita_base():
    """GTK3's built-in Adwaita without its :backdrop rules, which would repaint unfocused windows grey."""
    res = "/org/gtk/libgtk/theme/Adwaita"
    css = subprocess.run(["gresource", "extract", "/usr/lib/libgtk-3.so.0", f"{res}/gtk-contained{'-dark' if DARK else ''}.css"],
                         check=True, capture_output=True, text=True).stdout
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"""url\((["']?)assets/""", rf"url(\1resource://{res}/assets/", css)

    def rule(m):
        keep = [x.strip() for x in m.group(1).split(",") if ":backdrop" not in x]
        return f"\n{', '.join(keep)} {{{m.group(2)}}}" if keep else ""
    return re.sub(r"([^{};]+)\{([^{}]*)\}", rule, css)


def main():
    t = f"{HOME}/.local/share/themes/{THEME}"
    write(f"{t}/index.theme", f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={THEME}\nComment={P['about']}\n\n[X-GNOME-Metatheme]\nGtkTheme={THEME}\nIconTheme={ICONS}\n")
    write(f"{t}/gtk-3.0/gtk.css", gtk_css(3))
    write(f"{t}/gtk-3.0/adwaita-base.css", adwaita_base())
    assets(f"{t}/gtk-3.0/assets")
    write(f"{t}/gtk-4.0/gtk.css", '@import url("resource:///org/gtk/libgtk/theme/Default/Default-%s.css");\n' % P["scheme"])
    write(f"{OUT}/gtk-4.0/gtk.css", gtk_css(4))
    assets(f"{OUT}/gtk-4.0/assets")
    write(f"{HOME}/.config/Kvantum/{KV}/{KV}.svg", kvantum_svg())
    write(f"{HOME}/.config/Kvantum/{KV}/{KV}.kvconfig", kvantum_conf())
    write(f"{OUT}/kdeglobals.ini", kde_colors())
    # kdeglobals names this scheme in [UiSettings]; otherwise KDE apps outside Plasma fall back to Breeze Light
    write(f"{HOME}/.local/share/color-schemes/{KV}.colors", f"[General]\nColorScheme={KV}\nName={P['kanji']} {P['name']}\n\n" + kde_colors().split("[Icons]")[0])
    roles = [FG, PANEL, RAISED, RAISED, DEEP, LINE, FG, BRIGHT, FG, VIEW, BG, "#000000", mix(PANEL, GLOW, .5), BRIGHT, CYAN, VIOLET,
             mix(VIEW, PANEL, .55), FG, BG, FG, DIM, CYAN]
    off = [mix(BG, DIM, .7) if i in (0, 6, 8, 13) else c for i, c in enumerate(roles)]
    pal = lambda cs: ", ".join("#ff" + c[1:] for c in cs)  # noqa: E731
    write(f"{OUT}/qt6ct-colors.conf", f"[ColorScheme]\nactive_colors={pal(roles)}\ndisabled_colors={pal(off)}\ninactive_colors={pal(roles)}\n")
    write(f"{OUT}/qt6ct.conf", f"""[Appearance]
color_scheme_path={palette.ACTIVE}/qt6ct-colors.conf
custom_palette=true
icon_theme={ICONS}
standard_dialogs=default
style=kvantum

[Fonts]
fixed="JetBrainsMono Nerd Font,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
general="Adwaita Sans,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
""")
    trayicons.build(f"{THEME}-Icons", ICONS, P.get("tray_fg", P["primary"]), P["accent"], P["dim"])
    print("built", THEME)


if __name__ == "__main__":
    main()
