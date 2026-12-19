#!/usr/bin/env python3
"""eww deflisten: i3 workspaces + focused window title as JSON."""
import json, re, i3ipc

KANJI = ["零", "壱", "弐", "参", "肆", "伍", "陸", "漆", "捌", "玖", "拾"]
i3 = i3ipc.Connection()
last = None


def dump(*_):
    global last
    try:
        wss, tree = i3.get_workspaces(), i3.get_tree()
    except Exception:
        return
    out = []
    for w in wss:
        num = w.num if w.num is not None and w.num >= 0 else None
        m = re.match(r"^\s*\d+\s*:?\s*(.*)$", w.name)
        icon = (m.group(1) if m else w.name).strip()
        jp = KANJI[num] if num is not None and num <= 10 else (str(num) if num is not None else w.name)
        en = "%02d" % num if num is not None else w.name
        out.append({"num": num if num is not None else -1, "name": w.name, "jp": jp, "en": en, "icon": icon,
                    "focused": w.focused, "visible": w.visible and not w.focused, "urgent": w.urgent})
    f = tree.find_focused()
    title = f.name if f and f.type == "con" and f.name else ""
    s = json.dumps({"ws": out, "title": title}, ensure_ascii=False)
    if s != last:
        print(s, flush=True)
        last = s


dump()
for e in ("workspace", "window::focus", "window::title", "window::close", "window::new", "window::move", "window::urgent"):
    i3.on(e, dump)
i3.main()
