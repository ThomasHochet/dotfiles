#!/usr/bin/env python3
"""Music and video players over MPRIS.   media.py            one JSON line per change, for eww
                                         media.py toggle|next|prev"""
import json, sys, time

import gi
from gi.repository import Gio, GLib

BUS = Gio.bus_get_sync(Gio.BusType.SESSION)
PATH, I = "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2"


def call(dest, path, iface, method, args=None):
    return BUS.call_sync(dest, path, iface, method, args, None, Gio.DBusCallFlags.NONE, 800, None).unpack()


def player():
    """The playing one, else a paused one."""
    best = None
    for n in call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames")[0]:
        if n.startswith(I + "."):
            try:
                p = call(n, PATH, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (I + ".Player",)))[0]
            except GLib.Error:
                continue
            if p.get("PlaybackStatus") == "Playing":
                return n, p
            if p.get("PlaybackStatus") == "Paused" and not best:
                best = n, p
    return best


def state():
    got = player()
    if not got:
        return {"on": False, "playing": False, "title": "", "artist": "", "app": "", "pos": 0}
    n, p = got
    m = p.get("Metadata", {})
    length, pos = m.get("mpris:length", 0) or 0, p.get("Position", 0) or 0
    who = m.get("xesam:artist", [])
    return {"on": True, "playing": p["PlaybackStatus"] == "Playing", "title": str(m.get("xesam:title", "") or "—"),
            "artist": who if isinstance(who, str) else ", ".join(who), "app": n[len(I) + 1:].split(".")[0], "pos": round(100 * pos / length) if length > 0 else 0}


if len(sys.argv) > 1:
    got = player()
    if got:
        call(got[0], PATH, I + ".Player", {"toggle": "PlayPause", "next": "Next", "prev": "Previous"}[sys.argv[1]])
else:
    last = None
    while True:
        try:
            s = json.dumps(state(), ensure_ascii=False)
        except GLib.Error:
            s = last
        if s != last:
            print(s, flush=True)
            last = s
        time.sleep(1)
