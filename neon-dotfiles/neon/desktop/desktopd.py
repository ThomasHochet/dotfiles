#!/usr/bin/env python3
"""What you see on an empty workspace: the eww dashboard and an audio visualizer.

Both are closed as soon as the workspace has a window, and nothing is recorded or drawn then.
The visualizer listens to the monitor of the default output (what you hear), never to a microphone.
Switch them on and off with ./toggle.
"""
import os, signal, subprocess, sys, threading

signal.signal(signal.SIGUSR1, signal.SIG_IGN)  # ./toggle may call before the handler below is ready

import cairo, gi, i3ipc
import numpy as np
from Xlib import X, display

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette  # noqa: E402

RATE, N, BANDS, FPS = 44100, 4096, 44, 30
BAR_H, HEIGHT = 46, 300  # height of the eww bar, of the visualizer
P = palette.load(palette.current())
LOW, HIGH, CAP = (palette.unit(P[k]) for k in ("primary", "accent", "bright"))


def enabled(what):
    return not os.path.exists(f"{palette.DATA}/{what}.off")


def eww(*args):
    subprocess.run(["eww", "-c", f"{palette.ACTIVE}/eww", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


class Audio:
    """Newest N samples of what the speakers play."""
    def __init__(self):
        self.proc, self.buf = None, np.zeros(N, np.float32)

    def source(self):
        if os.environ.get("NEON_VIZ_SOURCE"):
            return os.environ["NEON_VIZ_SOURCE"]
        sink = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True).stdout.strip()
        return f"{sink}.monitor" if sink and not sink.startswith("@") else ""

    def start(self):
        self.stop()
        self.name = self.source()
        if self.name:
            self.proc = subprocess.Popen(["parec", "-d", self.name, "--format=float32le", f"--rate={RATE}", "--channels=1", "--latency-msec=25",
                                          "--client-name=neon visualizer"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threading.Thread(target=self.read, args=(self.proc,), daemon=True).start()

    def read(self, proc):
        while data := proc.stdout.read(2048):
            x = np.frombuffer(data[:len(data) // 4 * 4], np.float32)
            if proc is self.proc:
                self.buf = np.concatenate((self.buf[len(x):], x))

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            p.terminate(); p.wait()
        self.buf = np.zeros(N, np.float32)


class Visualizer(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        s = self.get_screen()
        self.set_visual(s.get_rgba_visual() or s.get_system_visual())
        self.set_app_paintable(True)
        self.set_title("neon-visualizer")
        d = s.get_display()
        g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
        self.w = g.width
        self.move(g.x, g.y + g.height - BAR_H - HEIGHT); self.resize(self.w, HEIGHT); self.set_size_request(self.w, HEIGHT)
        self.connect("draw", self.paint)
        self.realize()
        self.input_shape_combine_region(cairo.Region())  # clicks go through
        self.audio, self.timer = Audio(), 0
        self.val, self.peak = np.zeros(BANDS), np.zeros(BANDS)
        self.gain, self.kick, self.quiet, self.n = .02, 0.0, 99, 0
        edges = np.geomspace(45, 14000, BANDS + 1) * N / RATE
        self.bins = [(int(a), max(int(a) + 1, int(b))) for a, b in zip(edges, edges[1:])]
        self.hann = np.hanning(N)
        self.tilt = np.geomspace(1, 9, BANDS)  # highs carry less energy
        grad = cairo.LinearGradient(0, HEIGHT, 0, 0)
        grad.add_color_stop_rgba(0, *LOW, .95); grad.add_color_stop_rgba(.35, *LOW, .9); grad.add_color_stop_rgba(.85, *HIGH, .95); grad.add_color_stop_rgba(1, *HIGH, 1)
        self.grad = grad

    def on(self):
        if not self.timer:
            self.audio.start(); self.show_all()
            self.timer = GLib.timeout_add(1000 // FPS, self.tick)

    def off(self):
        if self.timer:
            GLib.source_remove(self.timer); self.timer = 0
            self.audio.stop(); self.hide()
            self.val[:] = self.peak[:] = 0

    def tick(self):
        self.n += 1
        if self.n % (FPS * 3) == 0:  # headphones plugged in, other output chosen, server restarted
            threading.Thread(target=self.follow, daemon=True).start()
        if self.quiet > FPS * 2 and self.n % 5:  # silence: just listen now and then
            return True
        buf = self.audio.buf
        if np.abs(buf).max() < 1e-4:
            new = np.zeros(BANDS)
        else:
            spec = np.abs(np.fft.rfft(buf * self.hann)) / N * 4
            new = np.array([spec[a:b].max() for a, b in self.bins]) * self.tilt
            self.gain = max(new.max(), self.gain * .995, .004)  # adapts to quiet and loud music
            new = np.clip(1 + np.log10(np.maximum(new / self.gain, 1e-6)) / 1.7, 0, 1) ** 1.5
        near = np.pad(new, 2)  # a loud band lifts its neighbours, for a continuous skyline
        new = np.maximum(new, np.maximum(.72 * np.maximum(near[1:-3], near[3:-1]), .45 * np.maximum(near[:-4], near[4:])))
        self.kick = max(0, new[:5].mean() - self.val[:5].mean()) if new[:5].mean() > .5 else self.kick * .6
        self.val = np.where(new > self.val, self.val + (new - self.val) * .65, np.maximum(new, self.val - .045))
        self.peak = np.maximum(self.val, self.peak - .012)
        idle = self.peak.max() < .01
        if not idle or self.quiet < 2:
            self.queue_draw()
        self.quiet = self.quiet + 1 if idle else 0
        return True

    def follow(self):
        a = self.audio
        if self.timer and a.proc and (a.proc.poll() is not None or a.source() != a.name):
            GLib.idle_add(lambda: a.start() if self.timer else None)

    def paint(self, _, c):
        c.set_operator(cairo.OPERATOR_SOURCE); c.set_source_rgba(0, 0, 0, 0); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
        step = self.w / (2 * BANDS); w, seg, top = step * .62, 9, HEIGHT - 14
        xs = [(self.w / 2 + s * (i + .5) * step - w / 2, i) for i in range(BANDS) for s in (-1, 1)]  # bass in the middle
        def bars(dx):  # noqa: E306
            for x, i in xs:
                for k in range(int(self.val[i] * top / seg)):
                    c.rectangle(x + dx, HEIGHT - (k + 1) * seg, w, seg - 3)
        if self.kick > .12:  # a beat splits the colours
            for dx, col in ((-7, LOW), (7, HIGH)):
                bars(dx); c.set_source_rgba(*col, .4); c.fill()
        bars(0); c.set_source(self.grad); c.fill()
        for x, i in xs:  # resting row, always there
            c.rectangle(x, HEIGHT - 9, w, 6)
        c.set_source_rgba(*LOW, .55); c.fill()
        for x, i in xs:
            if self.peak[i] > .02:
                c.rectangle(x, HEIGHT - self.peak[i] * top - 8, w, 3)
        c.set_source_rgba(*CAP, .9); c.fill()
        c.rectangle(0, HEIGHT - 1, self.w, 1); c.set_source_rgba(*LOW, .35); c.fill()
        return True


class Desktop:
    def __init__(self):
        self.viz = Visualizer()
        self.i3, self.x = i3ipc.Connection(), display.Display()
        self.dash = False
        self.want, self.wake = None, threading.Event()
        threading.Thread(target=self.dashboard, daemon=True).start()
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: (self.update(), True)[1])
        for sig in (signal.SIGTERM, signal.SIGINT):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, self.quit)
        self.pending = 0
        threading.Thread(target=self.listen, daemon=True).start()
        self.update()

    def listen(self):
        c = i3ipc.Connection()
        for ev in ("workspace::focus", "workspace::empty", "window::new", "window::close", "window::move", "window::floating", "output"):
            c.on(ev, lambda *_: GLib.idle_add(self.soon))
        c.main()
        GLib.idle_add(self.quit)  # i3 is gone

    def soon(self):  # several events arrive for one change
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(60, self.update)

    def empty(self):
        wss = [w for w in self.i3.get_workspaces() if w.visible]
        main = next((o.name for o in self.i3.get_outputs() if o.primary), None)
        name = next((w.name for w in wss if w.output == main), wss[0].name if wss else "")
        return not any(ws.leaves() or ws.floating_nodes for ws in self.i3.get_tree().workspaces() if ws.name == name)

    def update(self):
        self.pending = 0
        free = self.empty()
        if free and enabled("visualizer"):
            self.viz.on()
            self.behind()
        else:
            self.viz.off()
        self.want = free and enabled("dashboard")
        self.wake.set()
        return False

    def dashboard(self):  # eww's command line takes a moment, so not in the main loop
        while True:
            self.wake.wait(); self.wake.clear()
            if self.want != self.dash:
                self.dash = self.want
                try:
                    eww("open" if self.dash else "close", "dashboard")
                except subprocess.TimeoutExpired:
                    self.dash = None
                GLib.idle_add(self.behind)

    def behind(self):
        """Right above the wallpaper, so that menus and new windows are never covered."""
        root = self.x.screen().root
        wall, ours = None, []
        for w in root.query_tree().children:
            try:
                cls, name = w.get_wm_class(), w.get_wm_name()
            except Exception:
                continue
            if cls and cls[1] == "NeonWall":
                wall = w
            elif name in ("neon-visualizer", "Eww - dashboard"):
                ours.append((name != "neon-visualizer", w))
        for _, w in sorted(ours, key=lambda o: -o[0]):  # dashboard first, then the bars under it
            w.configure(sibling=wall, stack_mode=X.Above) if wall else w.configure(stack_mode=X.Below)
        self.x.sync()
        return False

    def quit(self):
        self.viz.off()
        Gtk.main_quit()
        return False


if __name__ == "__main__":
    Gdk.set_program_class("NeonViz")
    Desktop()
    Gtk.main()
