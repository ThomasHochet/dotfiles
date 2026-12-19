#!/usr/bin/env python3
"""eww deflisten: glitch-scramble engine for hover labels.
Reads commands from a FIFO:  enter <id> <text>  |  leave <id> <text>
Emits JSON lines: {"hov": id, "txt": shown text, "burst": bool}"""
import json, os, random, select, sys, time

FIFO = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "neon-glitch.fifo")
NOISE = "アカサタナハマヤラワｱｲｳｴｵ#%&@$/\\<>▓▒░▚▞█01ΣΔΨ"
TICK, STEPS, BURST = 0.028, 9, 0.34

if os.path.exists(FIFO):
    os.unlink(FIFO)
os.mkfifo(FIFO)
fd = os.open(FIFO, os.O_RDWR | os.O_NONBLOCK)

hov, shown, target, step, leaving, burst_until = "", "", "", STEPS, False, 0.0
last = None


def emit():
    global last
    out = json.dumps({"hov": hov, "txt": shown, "burst": time.time() < burst_until}, ensure_ascii=False)
    if out != last:
        print(out, flush=True)
        last = out


emit()
buf = b""
while True:
    animating = step < STEPS or time.time() < burst_until
    r, _, _ = select.select([fd], [], [], TICK if animating else None)
    if r:
        buf += os.read(fd, 4096)
        *lines, buf = buf.split(b"\n")
        for raw in lines:
            parts = raw.decode(errors="ignore").split(" ", 2)
            if len(parts) < 2:
                continue
            cmd, cid, text = parts[0], parts[1], parts[2] if len(parts) > 2 else ""
            if cmd == "enter":
                hov, target, step, leaving = cid, text, 0, False
                shown = "".join(random.choice(NOISE) for _ in text)
                burst_until = time.time() + BURST
            elif cmd == "leave" and cid == hov:
                target, step, leaving = text, 0, True
    if step < STEPS:
        step += 1
        if step >= STEPS:
            shown = target
            if leaving:
                hov, shown, leaving = "", "", False
        else:
            reveal = int(len(target) * step / (STEPS - 2))
            n = max(len(target), len(shown))
            shown = "".join(target[k] if k < reveal and k < len(target) else random.choice(NOISE)
                            for k in range(min(n, len(target) + max(0, STEPS - 2 - step))))
    emit()
