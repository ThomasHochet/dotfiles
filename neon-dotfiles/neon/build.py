#!/usr/bin/env python3
"""build.py ID — generate every config of one theme into ~/.local/share/neon/active."""
import os, shutil, subprocess, sys

import palette

p = palette.load(sys.argv[1])
new, src = palette.ACTIVE + ".new", f"{palette.HERE}/templates"
shutil.rmtree(new, ignore_errors=True)
for d, _, files in os.walk(src):
    out = os.path.join(new, os.path.relpath(d, src))
    os.makedirs(out, exist_ok=True)
    for f in files:
        with open(os.path.join(d, f)) as i, open(os.path.join(out, f), "w") as o:
            o.write(palette.render(i.read(), p))
with open(f"{new}/env", "w") as f:
    f.write(f"THEME_ID={p['id']}\nGTK={p['gtk']}\nICONS={p['gtk']}-Icons\n")
if "--no-apps" not in sys.argv:
    subprocess.run([sys.executable, f"{palette.HERE}/apps/build.py", p["id"], new], check=True)
elif os.path.isdir(palette.ACTIVE):  # keep the generated app theme
    for f in ("gtk-4.0", "kdeglobals.ini", "qt6ct.conf", "qt6ct-colors.conf"):
        if os.path.exists(f"{palette.ACTIVE}/{f}"):
            shutil.move(f"{palette.ACTIVE}/{f}", f"{new}/{f}")
shutil.rmtree(palette.ACTIVE, ignore_errors=True)
os.rename(new, palette.ACTIVE)
