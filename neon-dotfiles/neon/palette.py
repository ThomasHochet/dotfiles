"""Shared by everything here: palettes, paths and the tiny template language.

Templates use {{role}} (#rrggbb), {{role|rgba 0.5}}, {{role|hexa eb}}, {{role|glsl}}
and lines starting with %outline, which are kept only while the window outline is on.
"""
import json, os, re

HERE = os.path.dirname(os.path.realpath(__file__))
DATA = os.path.expanduser("~/.local/share/neon")
ACTIVE = f"{DATA}/active"        # generated config of the running theme
STATE = f"{DATA}/theme"          # id of the running theme
NO_OUTLINE = f"{DATA}/outline.off"


def picked(theme):
    """Name of the wallpaper chosen from your own collection (see ./wallpaper), or "" for the rendered one."""
    try:
        name = open(f"{DATA}/wall/pick/{theme}").read().strip()
    except OSError:
        return ""
    return name if name and os.path.exists(f"{DATA}/wall/library/{name}.mp4") else ""


def wall(theme, ext="png"):
    name = picked(theme)
    return f"{DATA}/wall/" + (f"library/{name}.{ext}" if name else f"{theme}.{ext}")


def ids():
    found = [f[:-5] for f in os.listdir(f"{HERE}/palettes") if f.endswith(".json")]
    return sorted(found, key=lambda i: (load(i).get("order", 99), i))


def load(tid):
    with open(f"{HERE}/palettes/{tid}.json") as f:
        p = json.load(f)
    p["id"], p["static_a"], p["static_b"] = tid, *p["static"]
    p["gtk"] = "Denno-" + "-".join(w.capitalize() for w in tid.split("-"))
    p["kv"] = p["gtk"].replace("-", "")
    return p


def current():
    try:
        return open(STATE).read().strip()
    except OSError:
        return "classic"


def active():
    """Palette of the running theme; the first one while in classic."""
    t = current()
    return load(t if os.path.exists(f"{HERE}/palettes/{t}.json") else ids()[0])


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def unit(h):
    return tuple(v / 255 for v in rgb(h))


def render(text, p):
    values = {**p, "active": ACTIVE, "root": HERE}

    def sub(m):
        key, flt, arg = m.group(1), m.group(2), m.group(3)
        v = values[key]
        if flt == "rgba":
            return "rgba(%d, %d, %d, %s)" % (*rgb(v), arg)
        if flt == "hexa":
            return v + arg
        if flt == "glsl":
            return "vec3(%.3f, %.3f, %.3f)" % unit(v)
        if flt:
            raise ValueError(f"unknown filter {flt}")
        return str(v)
    outline = not os.path.exists(NO_OUTLINE)
    lines = [ln.replace("%outline", "", 1).lstrip(" ") if ln.startswith("%outline") else ln
             for ln in text.splitlines(True) if outline or not ln.startswith("%outline")]
    return re.sub(r"\{\{(\w+)(?:\|(\w+)(?: ([^}]+))?)?\}\}", sub, "".join(lines))
