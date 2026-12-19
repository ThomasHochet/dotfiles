#!/usr/bin/env python3
"""Locks the screen before the laptop sleeps: lid closed, or Suspend in the power menu.
On battery it also locks after LOCK_AFTER seconds without a key or the mouse, and turns the screen off
after OFF_AFTER. Plugged in, neither happens. A playing video (mpv, browsers) holds both back.

It holds a logind "delay" inhibitor, so the sleep waits for us. When sleep is announced the inhibitor is
handed to ./lock and on to xsecurelock, which lets go of it once the screen is really covered.
SIGUSR1 does the same without any sleep, for testing. Ends with the X session."""
import fcntl, os, signal, subprocess, sys
import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib, GLibUnix
from Xlib import display
from Xlib.ext import screensaver

LOCK_AFTER, OFF_AFTER = 8 * 60, 10 * 60

HERE = os.path.dirname(os.path.realpath(__file__))
guard = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "neon-lidd.lock"), "w")
try:
    fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(0)  # already running

bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
LOGIND = ("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager")
held, running = None, []


def start(env, fds):
    running[:] = [p for p in running if p.poll() is None]  # clear away finished ones
    running.append(subprocess.Popen([f"{HERE}/lock"], env=env, pass_fds=fds, start_new_session=True))


def hold():
    global held
    if held is None:
        _, fds = bus.call_with_unix_fd_list_sync(*LOGIND, "Inhibit", GLib.Variant("(ssss)", ("sleep", "neon lock", "Lock the screen first", "delay")),
                                                 GLib.VariantType("(h)"), Gio.DBusCallFlags.NONE, 5000, None)
        held = fds.get(0)


def lock():
    global held
    fd, held = held, None
    env = dict(os.environ, NEON_LOCK_DELAY="0")  # cover the screen at once, the picture may follow
    if fd is None:
        start(env, [])
        return
    os.set_inheritable(fd, True)
    try:
        start(env | {"XSS_SLEEP_LOCK_FD": str(fd)}, [fd])
    finally:
        os.close(fd)


def on_sleep(_bus, _sender, _path, _iface, _signal, args):
    if args.unpack()[0]:
        lock()
    else:
        hold()


def test():
    lock()
    GLib.timeout_add_seconds(3, lambda: hold() or False)
    return True


hold()
bus.signal_subscribe(LOGIND[0], LOGIND[2], "PrepareForSleep", LOGIND[1], None, Gio.DBusSignalFlags.NONE, on_sleep)
loop = GLib.MainLoop()
bus.connect("closed", lambda *_: os._exit(1))                # lost the system bus: start again
GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, test)

power = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE, None, "org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower", None)
was = None


def on_battery():
    v = power.get_cached_property("OnBattery")
    return v is None or v.unpack()  # can't tell: rather lock


def power_changed(*_):
    """The X server counts the idle time; it starts again from zero when the plug is pulled."""
    global was
    now = on_battery()
    if now == was:
        return
    was = now
    subprocess.run(["xset", "s", "reset"])
    subprocess.run(["xset", "s", str(LOCK_AFTER), str(LOCK_AFTER), "s", "noblank", "s", "noexpose", "+dpms", "dpms"] + [str(OFF_AFTER)] * 3
                   if now else ["xset", "s", "off", "-dpms"])


def x_event(*_):
    try:
        while x.pending_events():
            e = x.next_event()
            if e.type == SAVER and e.state == screensaver.StateOn and on_battery():
                start(dict(os.environ, NEON_LOCK_BLANK=str(OFF_AFTER - LOCK_AFTER)), [])  # the picture stops with the screen
    except Exception:  # logged out
        os._exit(0)
    return True


x = display.Display()
SAVER = x.query_extension("MIT-SCREEN-SAVER").first_event
x.screen().root.screensaver_select_input(screensaver.NotifyMask)
x.flush()
GLib.io_add_watch(x.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, x_event)
power.connect("g-properties-changed", power_changed)
power_changed()
loop.run()
