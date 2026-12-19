#!/usr/bin/env python3
"""eww deflisten: the volume / brightness pop-up.
./keys writes "KIND PERCENT OFF" to a FIFO; this opens the window, scrambles the label from
Japanese into English, and closes the window again when the keys have been quiet for a while."""
import json, os, random, select, subprocess, time

FIFO = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "neon-osd.fifo")
EWW = ["eww", "-c", os.path.expanduser("~/.local/share/neon/active/eww")]
LABEL = {"volume": ("音量", "VOLUME"), "bright": ("輝度", "BRIGHT"), "mic": ("録音", "MIC")}
NOISE = "アカサタナハマヤラワｱｲｳｴｵ#%&@$/<>▓▒░▚▞█01ΣΔΨ"
STAY, TICK, CELLS = 1.6, 0.03, 20

if os.path.exists(FIFO):
    os.unlink(FIFO)
os.mkfifo(FIFO)
fd = os.open(FIFO, os.O_RDWR | os.O_NONBLOCK)


def eww(*args):
    subprocess.Popen(EWW + list(args), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def emit(kind, pct, off, t):
    jp, en = LABEL[kind]
    if off:
        jp, en = "消音", "MUTED"
    if t < .25:
        text = jp
    elif t < .6:  # scramble
        done = int((t - .25) / .35 * len(en))
        text = en[:done] + "".join(random.choice(NOISE) for _ in en[done:])
    else:
        text = en
    n = 0 if off else max(round(pct / 100 * CELLS), 1 if pct else 0)
    print(json.dumps({"kind": kind, "off": off, "txt": text, "val": f"{pct}%", "on": "▰" * n, "rest": "▱" * (CELLS - n), "glitch": t < .6 and t >= .25},
                     ensure_ascii=False), flush=True)


print('{"kind":"volume","off":false,"txt":"","val":"","on":"","rest":"","glitch":false}', flush=True)
state, since, last, buf = None, 0.0, 0.0, b""
while True:
    now = time.monotonic()
    wait = None if state is None else TICK if now - since < .65 else max(last + STAY - now, 0)
    if select.select([fd], [], [], wait)[0]:
        buf += os.read(fd, 4096)
        *lines, buf = buf.split(b"\n")
        for raw in lines:
            p = raw.decode(errors="ignore").split()
            if len(p) != 3 or p[0] not in LABEL or not p[1].isdigit():
                continue
            new, now = (p[0], int(p[1]), p[2] == "1"), time.monotonic()
            if state is None:
                eww("open", "osd")
            if state is None or (new[0], new[2]) != (state[0], state[2]):
                since = now  # new label: play the glitch again
            state, last = new, now
    now = time.monotonic()
    if state is None:
        continue
    if now - last >= STAY:
        eww("close", "osd")
        state = None
    else:
        emit(*state, now - since)
