#!/usr/bin/env python3
"""Animated wallpaper daemon for i3.

Creates a click-through, override-redirect window at the very bottom of the
stack (what xwinwrap does), embeds mpv in it looping the rendered video, and
pauses mpv whenever every visible workspace has at least one window.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

import i3ipc
from Xlib import X, Xatom, display
from Xlib.ext import shape

VIDEO = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/.local/share/neon/wall.mp4")
SOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "neon-wall.sock")


def make_window():
    d = display.Display()
    scr = d.screen()
    root = scr.root
    g = root.get_geometry()
    win = root.create_window(0, 0, g.width, g.height, 0, scr.root_depth,
                             X.InputOutput, X.CopyFromParent,
                             background_pixel=scr.black_pixel,
                             override_redirect=True,
                             event_mask=X.ExposureMask)
    win.set_wm_class("neon-wall", "NeonWall")
    win.set_wm_name("neon-wall")
    win.change_property(d.intern_atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32,
                        [d.intern_atom("_NET_WM_WINDOW_TYPE_DESKTOP")])
    # empty input shape: all clicks fall through to the root window
    win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
    win.map()
    win.configure(stack_mode=X.Below)
    d.sync()
    return d, win


class Player:
    def __init__(self, wid):
        self.wid = wid
        self.proc = None
        self.lock = threading.Lock()
        self.paused = None

    def start(self, paused):
        if os.path.exists(SOCK):
            os.unlink(SOCK)
        self.proc = subprocess.Popen([
            "mpv", f"--wid={self.wid}", "--loop-file=inf", "--no-audio",
            "--no-osc", "--osd-level=0", "--no-input-default-bindings",
            "--input-vo-keyboard=no", "--no-input-cursor", "--cursor-autohide=no",
            "--vo=gpu", "--gpu-api=opengl", "--hwdec=auto-safe", "--panscan=1.0", "--msg-level=all=error",
            f"--pause={'yes' if paused else 'no'}",
            f"--input-ipc-server={SOCK}", VIDEO,
        ], stdin=subprocess.DEVNULL)
        self.paused = paused

    def set_paused(self, paused):
        with self.lock:
            if paused == self.paused:
                return
            try:
                s = socket.socket(socket.AF_UNIX)
                s.settimeout(1)
                s.connect(SOCK)
                s.sendall((json.dumps({"command": ["set_property", "pause", paused]}) + "\n").encode())
                s.recv(4096)
                s.close()
                self.paused = paused
            except OSError:
                pass

    def watchdog(self, should_pause):
        while True:
            if self.proc.wait() is not None:
                time.sleep(1)
                self.start(should_pause())


def main():
    d, win = make_window()
    i3 = i3ipc.Connection()

    def busy():
        tree = i3.get_tree()
        visible = {w.name for w in i3.get_workspaces() if w.visible}
        for ws in tree.workspaces():
            if ws.name in visible and not ws.leaves():
                return False  # at least one visible workspace is empty → show the show
        return True

    player = Player(win.id)
    player.start(busy())
    threading.Thread(target=player.watchdog, args=(busy,), daemon=True).start()

    def update(*_):
        player.set_paused(busy())
        # stay at the bottom of the stack no matter what
        win.configure(stack_mode=X.Below)
        d.flush()

    for ev in ("workspace", "window::new", "window::close", "window::move", "window::floating", "output"):
        i3.on(ev, update)

    def bye(*_):
        if player.proc:
            player.proc.terminate()
        os._exit(0)

    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    try:
        i3.main()
    finally:
        bye()


if __name__ == "__main__":
    main()
