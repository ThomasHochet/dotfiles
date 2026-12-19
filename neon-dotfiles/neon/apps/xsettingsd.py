#!/usr/bin/env python3
"""Minimal XSETTINGS manager: hands GTK apps the neon theme, live, while it runs.
When it exits, they fall back to your own gtk-3.0/settings.ini."""
import struct, sys
from Xlib import X, display
from Xlib.protocol import event

SETTINGS = dict(a.split("=", 1) for a in sys.argv[1:])  # e.g. Net/ThemeName=Denno-Neon
pad = lambda b: b + b"\0" * (-len(b) % 4)  # noqa: E731
blob = struct.pack("<BxxxII", 0, 1, len(SETTINGS))
for k, v in SETTINGS.items():
    k, v = k.encode(), v.encode()
    blob += struct.pack("<BxH", 1, len(k)) + pad(k) + struct.pack("<II", 1, len(v)) + pad(v)

d = display.Display()
root = d.screen().root
sel, prop, mgr = (d.intern_atom(n) for n in (f"_XSETTINGS_S{d.get_default_screen()}", "_XSETTINGS_SETTINGS", "MANAGER"))
if d.get_selection_owner(sel) != X.NONE:
    sys.exit("another XSETTINGS manager is running")
win = root.create_window(-1, -1, 1, 1, 0, X.CopyFromParent)
win.change_property(prop, prop, 8, blob)
win.set_selection_owner(sel, X.CurrentTime)
d.sync()
root.send_event(event.ClientMessage(window=root, client_type=mgr, data=(32, [X.CurrentTime, sel, win.id, 0, 0])),
                event_mask=X.StructureNotifyMask)
d.flush()
while d.next_event().type != X.SelectionClear:
    pass
