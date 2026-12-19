#!/usr/bin/env python3
"""layout.py listen | next | prev
Keyboard layout for the bar: `listen` prints the active one ({"cur":"US"}) at every change, however it was
made (button, shortcut, setxkbmap); next/prev switch between the layouts that setxkbmap has set."""
import json, os, sys
from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_long, c_ubyte, c_uint, c_ulong, c_void_p, create_string_buffer

X = CDLL("libX11.so.6")
X.XOpenDisplay.restype, X.XOpenDisplay.argtypes = c_void_p, [c_char_p]
X.XDefaultRootWindow.restype, X.XDefaultRootWindow.argtypes = c_ulong, [c_void_p]
X.XInternAtom.restype, X.XInternAtom.argtypes = c_ulong, [c_void_p, c_char_p, c_int]
X.XGetWindowProperty.argtypes = [c_void_p, c_ulong, c_ulong, c_long, c_long, c_int, c_ulong, POINTER(c_ulong), POINTER(c_int),
                                 POINTER(c_ulong), POINTER(c_ulong), POINTER(c_void_p)]
X.XFree.argtypes = X.XCloseDisplay.argtypes = [c_void_p]
X.XSelectInput.argtypes = [c_void_p, c_ulong, c_long]
X.XNextEvent.argtypes = [c_void_p, c_void_p]
X.XkbGetState.argtypes = [c_void_p, c_uint, c_void_p]
X.XkbLockGroup.argtypes = [c_void_p, c_uint, c_uint]
X.XkbSelectEventDetails.argtypes = [c_void_p, c_uint, c_uint, c_ulong, c_ulong]
X.XkbQueryExtension.argtypes = [c_void_p] + [c_void_p] * 5
KEYBOARD, STATE_NOTIFY, GROUP, PROPERTY_CHANGE = 0x100, 2, 1 << 4, 1 << 22

d = X.XOpenDisplay(None)
if not d:
    sys.exit("no X display")
X.XkbQueryExtension(d, None, None, None, None, None)
root, rules = X.XDefaultRootWindow(d), X.XInternAtom(d, b"_XKB_RULES_NAMES", 0)


def layouts():
    """rules, model, layouts, variants, options: the root window knows what setxkbmap was told."""
    kind, fmt, n, rest, data = c_ulong(), c_int(), c_ulong(), c_ulong(), c_void_p()
    X.XGetWindowProperty(d, root, rules, 0, 1024, 0, 0, byref(kind), byref(fmt), byref(n), byref(rest), byref(data))
    if not data.value:
        return ["??"]
    names = bytes((c_ubyte * n.value).from_address(data.value)).decode(errors="replace").split("\0")
    X.XFree(data)
    return [x for x in names[2].split(",") if x] or ["??"] if len(names) > 2 else ["??"]


def group():
    state = create_string_buffer(64)
    X.XkbGetState(d, KEYBOARD, state)
    return state.raw[0]


what = sys.argv[1] if len(sys.argv) > 1 else ""
if what in ("next", "prev"):
    X.XkbLockGroup(d, KEYBOARD, (group() + (1 if what == "next" else -1)) % len(layouts()))
    X.XCloseDisplay(d)
elif what == "listen":
    X.XkbSelectEventDetails(d, KEYBOARD, STATE_NOTIFY, GROUP, GROUP)
    X.XSelectInput(d, root, PROPERTY_CHANGE)
    event, last = create_string_buffer(256), None
    while True:
        names, g = layouts(), group()
        now = json.dumps({"cur": names[g % len(names)].upper()})
        if now != last:
            last = now
            print(now, flush=True)
        X.XNextEvent(d, event)
else:
    sys.exit(__doc__)
