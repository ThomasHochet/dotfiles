"""Tray icons (nm-applet, blueman) in the colours of the theme: a tiny icon theme on top of the palette's own one."""
import math, os, shutil


def arc(r, col, a=1.0, w=2.1):
    x, y = r * math.sin(math.radians(46)), r * math.cos(math.radians(46))
    return f'<path d="M{11 - x:.2f} {17.5 - y:.2f}A{r} {r} 0 0 1 {11 + x:.2f} {17.5 - y:.2f}" stroke="{col}" stroke-opacity="{a}" stroke-width="{w}"/>'


def wifi(level, fg, dot, extra=""):
    """level 0-3 lit arcs"""
    return "".join(arc(r, fg, 1 if i < level else .28) for i, r in enumerate((4.6, 8.6, 12.6))) + f'<path d="M11 15.2l2 2-2 2-2-2z" fill="{dot}"/>' + extra


def icons(fg, hot, dim):
    lock = f'<path d="M15.2 16.2v-1.1a1.8 1.8 0 0 1 3.6 0v1.1" stroke="{hot}" stroke-width="1.3"/><path d="M14.2 16h5.6v4.4h-5.6z" fill="{hot}"/>'
    cross = f'<path d="M15 15l5 5M20 15l-5 5" stroke="{hot}" stroke-width="1.8"/>'
    rune = lambda c: f'<path d="M6 6.8l10 8.4-5 4.3V2.5l5 4.3-10 8.4" stroke="{c}" stroke-width="1.9"/>'  # noqa: E731
    dots = f'<path d="M3.2 9.6L4.6 11 3.2 12.4 1.8 11zM18.8 9.6l1.4 1.4-1.4 1.4-1.4-1.4z" fill="{hot}"/>'
    wired = lambda c: f'<path d="M7.5 3h7v5h-7zM3 14h6v5H3zM13 14h6v5h-6zM11 8v3M6 14v-3h10v3" stroke="{c}" stroke-width="1.7"/>'  # noqa: E731
    out = {"nm-no-connection": wifi(0, dim, dim, cross), "nm-device-wired": wired(fg), "nm-device-wireless": wifi(3, fg, hot), "nm-adhoc": wifi(3, fg, hot),
           "nm-device-wired-secure": wired(fg) + lock, "nm-secure-lock": lock, "nm-vpn-active-lock": lock, "nm-vpn-standalone-lock": lock}
    for name, n in (("00", 0), ("0", 0), ("25", 1), ("50", 2), ("75", 3), ("100", 3)):
        out[f"nm-signal-{name}"] = out[f"nm-signal-{name}-secure"] = wifi(n, fg, hot)  # nearly every network is secured: no lock
    for stage in (1, 2, 3):
        for k in range(1, 12):  # connecting: the arcs light up one after the other
            out[f"nm-stage{stage:02d}-connecting{k:02d}"] = wifi((k - 1) // 3 % 4, fg, hot)
    for k in range(1, 15):
        out[f"nm-vpn-connecting{k:02d}"] = lock if k % 4 < 2 else ""
    for n in ("blueman-tray", "blueman", "bluetooth"):
        out[n] = rune(fg)
    for n in ("blueman-active", "blueman-tray-active", "bluetooth-active", "bluetooth-paired"):
        out[n] = rune(fg) + dots
    for n in ("blueman-disabled", "blueman-tray-disabled", "bluetooth-disabled"):
        out[n] = rune(dim) + cross
    return out


def build(name, parent, fg, hot, dim):
    root = os.path.expanduser(f"~/.local/share/icons/{name}")
    shutil.rmtree(f"{root}/tray", ignore_errors=True)
    os.makedirs(f"{root}/tray")
    for n, body in icons(fg, hot, dim).items():
        with open(f"{root}/tray/{n}.svg", "w") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 22 22" fill="none" stroke-linecap="square" stroke-linejoin="miter">{body}</svg>\n')
    with open(f"{root}/index.theme", "w") as f:
        f.write(f"[Icon Theme]\nName={name}\nComment=Tray icons for {name}, the rest from {parent}\nInherits={parent},hicolor\nDirectories=tray\n\n"
                "[tray]\nSize=22\nType=Scalable\nMinSize=8\nMaxSize=512\nContext=Status\n")
