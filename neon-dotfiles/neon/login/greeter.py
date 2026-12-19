"""Neon login screen for LightDM. Started by ./run, which falls back to slick-greeter when this ends badly.

LightDM itself checks the password and starts the session; this only shows the picture (mpv with
screen.lua), collects the keys and passes the answer on. The picture never learns the password.
Exit codes: 0 session started, 10 the classic login is wanted (F1), anything else is a failure."""
import json, os, shutil, signal, socket, subprocess, sys, tempfile, time
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("LightDM", "1")
from gi.repository import Gdk, GdkX11, GLib, Gtk, LightDM

LIB = os.path.dirname(os.path.realpath(__file__))
DATA = "/var/lib/neon-login"  # the wallpaper, put there by ./sync
tmp = tempfile.mkdtemp(prefix="neon-login-")
SOCK = os.path.join(tmp, "mpv.sock")


def leave(code):
    try:
        mpv.kill()
    except Exception:
        pass
    shutil.rmtree(tmp, ignore_errors=True)
    sys.stdout.flush()
    os._exit(code)


def crash(kind, value, trace):
    sys.__excepthook__(kind, value, trace)
    leave(1)


sys.excepthook = crash  # also for errors inside callbacks: better the classic login than a half-working one
signal.signal(signal.SIGTERM, lambda *_: leave(0))


def ipc(*command, timeout=.3):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(timeout)
        s.connect(SOCK)
        s.sendall(json.dumps({"command": command, "request_id": 7}).encode() + b"\n")
        for line in s.makefile():
            r = json.loads(line)
            if r.get("request_id") == 7:
                return r.get("data")


def tell(*msg):
    try:
        ipc("script-message", *map(str, msg))
    except (OSError, ValueError):
        pass


# --- window and picture
win = Gtk.Window(type=Gtk.WindowType.POPUP)
screen = Gdk.Display.get_default()
area = None


def place():
    """Cover the main monitor, also when monitors come and go."""
    global area
    monitor = screen.get_primary_monitor() or screen.get_monitor(0)
    g = monitor.get_geometry() if monitor else None
    g = g and (g.x, g.y, g.width, g.height)
    if g and g != area:
        area = g
        win.move(*g[:2])
        win.resize(*g[2:])


place()
win.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0, 0, 0, 1))
win.set_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK)
win.realize()
win.show()
gdkwin = win.get_window()
root = Gdk.get_default_root_window()
root.set_cursor(Gdk.Cursor.new_for_display(screen, Gdk.CursorType.LEFT_PTR))
gdkwin.set_cursor(Gdk.Cursor.new_for_display(screen, Gdk.CursorType.BLANK_CURSOR))


def meta():
    try:
        return dict(json.load(open(os.path.join(DATA, "wallpaper.json"))))
    except (OSError, ValueError, TypeError):
        return {}


starts = 0


def picture():
    """Start mpv. With a video that does not play: the still picture, then plain black."""
    global mpv, starts
    starts += 1
    files = [os.path.join(DATA, f) for f in ("wallpaper.mp4", "wallpaper.png")]
    files = [f for f in files if os.access(f, os.R_OK)][starts - 1:]
    if starts > 3:
        sys.exit("the picture keeps crashing")
    palette = os.path.join(DATA, "palette.json")
    opts = f"neon-palette={palette if os.access(palette, os.R_OK) else LIB + '/neon.json'}"
    cache = os.path.join(os.path.expanduser("~"), ".cache", "neon-login-shaders")
    mpv = subprocess.Popen(
        ["mpv", "--no-config", "--title=neon-login-mpv", f"--wid={gdkwin.get_xid()}", "--loop-file=inf", "--image-display-duration=inf", "--no-audio", "--no-osc",
         "--osd-level=0", "--load-scripts=no", "--no-input-default-bindings", "--input-vo-keyboard=no", "--no-input-cursor", "--cursor-autohide=no",
         "--stop-screensaver=no", "--no-terminal", "--ytdl=no", "--vo=gpu", "--gpu-context=x11egl", "--hwdec=vaapi", "--gpu-hwdec-interop=vaapi",
         f"--gpu-shader-cache-dir={cache}", "--panscan=1.0", "--osd-fonts-dir=/dev/null", f"--glsl-shaders={LIB}/glitch.glsl", f"--script={LIB}/screen.lua",
         f"--script-opts={opts}", f"--input-ipc-server={SOCK}", files[0] if files else "av://lavfi:color=c=black:s=1280x800:r=30"],
        stdin=subprocess.DEVNULL)


# --- LightDM
greeter = LightDM.Greeter()
users = [u.get_name() for u in LightDM.UserList.get_instance().get_users()]
sessions = [(s.get_key(), s.get_name()) for s in LightDM.get_sessions()]
LAST = os.path.join(os.path.expanduser("~"), "neon-login.user")
typed, answer, busy, leaving, armed = "", None, False, False, (None, 0)
user = session = None


def choose(name):
    global user, session
    user = name
    u = LightDM.UserList.get_instance().get_user_by_name(name) if name else None
    keys = [k for k, _ in sessions]
    for k in (u and u.get_session(), greeter.get_default_session_hint(), "i3"):
        if k in keys:
            session = k
            break
    else:
        session = keys[0]
    show()


def show():
    tell("login-user", (user or "").upper())
    tell("login-session", dict(sessions).get(session, session))


def submit():
    """Only now does the login attempt start: one that is given up halfway would count as a failed one."""
    global answer, typed, busy
    answer, typed, busy = typed, "", True
    tell("lock-check")
    if greeter.get_in_authentication():  # it had another question (a code, say)
        a, answer = answer, None
        greeter.respond(a)
    else:
        greeter.authenticate(user)


def on_prompt(_g, text, kind):
    global answer, busy
    if answer is not None:
        a, answer = answer, None
        greeter.respond(a)
    else:
        busy = False
        tell("lock-clear")
        tell("lock-info", text)


def on_message(_g, text, _kind):
    tell("lock-info", text)


def on_complete(_g):
    global busy, answer, leaving
    answer = None
    if not greeter.get_is_authenticated():
        busy = False
        tell("lock-fail")
        return
    leaving = True
    tell("lock-open")
    GLib.timeout_add(800, lambda: tell("login-leave"))
    GLib.timeout_add(1300, when_still, time.time() + 2.5)


def when_still(limit):
    """Go on once the picture is clean and stopped; never wait long for it."""
    try:
        still = ipc("get_property", "pause")
    except (OSError, ValueError):
        still = False
    if not still and time.time() < limit:
        GLib.timeout_add(60, when_still, limit)
    else:
        GLib.timeout_add(200 if still else 0, start)
    return False


def keep_last_frame():
    """Leave the frozen wallpaper on the screen, and tell the desktop where the video stopped."""
    from Xlib import X, Xatom, display
    pos = ipc("get_property", "time-pos", timeout=1)
    d = display.Display()
    r = d.screen().root
    g = r.get_geometry()
    pm = r.create_pixmap(g.width, g.height, d.screen().root_depth)
    gc = r.create_gc(subwindow_mode=X.IncludeInferiors)
    pm.copy_area(gc, r, 0, 0, g.width, g.height, 0, 0)
    r.change_attributes(background_pixmap=pm)
    for name in ("_XROOTPMAP_ID", "ESETROOT_PMAP_ID"):
        r.change_property(d.intern_atom(name), Xatom.PIXMAP, 32, [pm.id])
    d.set_close_down_mode(X.RetainPermanent)
    d.sync()
    path = os.path.join(DATA, "position")
    with open(path + ".new", "w") as f:
        json.dump({"source": meta().get("source"), "pos": pos, "at": time.time()}, f)
    os.chmod(path + ".new", 0o644)
    os.replace(path + ".new", path)


def start():
    global leaving, busy
    try:
        keep_last_frame()
    except Exception as e:  # looks only
        print("neon-login: no hand-over:", e)
    try:
        open(LAST, "w").write(user)
    except OSError:
        pass
    try:
        greeter.start_session_sync(session)
    except GLib.Error as e:
        print("neon-login: could not start", session, e.message)
        leaving = busy = False
        tell("login-back")
        tell("lock-info", f"{session}: {e.message}")
        return False
    leave(0)


# --- keys
im = Gtk.IMContextSimple()  # dead keys and Compose, like in any text field
im.set_client_window(gdkwin)


def caps():
    return "1" if Gdk.Keymap.get_for_display(screen).get_caps_lock_state() else "0"


def on_text(_im, text):
    global typed
    if busy or leaving:
        return
    for c in text:
        if c.isprintable() and len(typed) < 512:
            typed += c
            tell("lock-key", caps())


def twice(key, what):
    """Restart and shut down want the key twice within 4 s."""
    global armed
    if armed[0] == key and time.time() - armed[1] < 4:
        return True
    armed = (key, time.time())
    tell("lock-info", what)
    return False


def on_key(_w, e):
    global typed, session
    name = Gdk.keyval_name(e.keyval) or ""
    if leaving:
        return True
    if name in ("Return", "KP_Enter", "ISO_Enter"):
        if not busy and user and (typed or greeter.get_in_authentication()):
            submit()
    elif name == "BackSpace":
        if typed and not busy:
            typed = "" if e.state & Gdk.ModifierType.CONTROL_MASK else typed[:-1]
            tell("lock-back" if typed else "lock-clear")
    elif name == "Escape" or (name in ("u", "U") and e.state & Gdk.ModifierType.CONTROL_MASK):
        im.reset()
        if not busy:
            typed = ""
            tell("lock-clear")
    elif busy:
        pass
    elif name == "F1":
        print("neon-login: F1")
        leave(10)
    elif name == "F2":
        keys = [k for k, _ in sessions]
        session = keys[(keys.index(session) + 1) % len(keys)]
        show()
    elif name in ("Tab", "ISO_Left_Tab"):
        if len(users) > 1 and not greeter.get_in_authentication():
            typed = ""
            tell("lock-clear")
            choose(users[(users.index(user) + 1) % len(users)])
    elif name in ("F11", "F12"):
        do, jp = (LightDM.restart, "再起動 // F11 AGAIN TO RESTART") if name == "F11" else (LightDM.shutdown, "電源断 // F12 AGAIN TO SHUT DOWN")
        if twice(name, jp):
            try:
                do()
            except GLib.Error as err:
                tell("lock-info", err.message)
    else:
        im.filter_keypress(e)
    return True


win.connect("key-press-event", on_key)
win.connect("key-release-event", lambda _w, e: im.filter_keypress(e) or True)
im.connect("commit", on_text)


def grab():
    """There is no window manager: take the keyboard ourselves, and keep it."""
    if not gdkwin.is_visible():
        return True
    place()
    gdkwin.raise_()
    gdkwin.focus(Gdk.CURRENT_TIME)
    screen.get_default_seat().grab(gdkwin, Gdk.SeatCapabilities.KEYBOARD, True, None, None, None)
    return True


silent = 0
is_ready = False


def watch():
    """Every second: the picture must be alive and answering."""
    global silent, is_ready
    try:
        silent = 0 if ipc("get_property", "vo-configured") else silent + 1
    except (OSError, ValueError):
        silent += 1
    if mpv.poll() is not None or silent > 8:
        mpv.kill()
        silent, is_ready = 0, False
        picture()
    elif silent == 0 and not is_ready:
        is_ready = True
        show()
        if os.environ.get("NEON_READY"):
            open(os.environ["NEON_READY"], "w").close()
    return True


picture()
for signal_name, f in (("show-prompt", on_prompt), ("show-message", on_message), ("authentication-complete", on_complete)):
    greeter.connect(signal_name, f)
greeter.connect_to_daemon_sync()
try:
    last = open(LAST).read().strip()
except OSError:
    last = None
hint = greeter.get_select_user_hint()
if not users or not sessions:
    sys.exit("nobody to log in, or nothing to start")
choose(next(u for u in (hint, last, users[0]) if u in users))
grab()
GLib.timeout_add(1000, grab)
GLib.timeout_add(250, watch)
Gtk.main()
leave(1)
