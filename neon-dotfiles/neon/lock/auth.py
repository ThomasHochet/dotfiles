"""Password go-between for xsecurelock (run through ./auth_neon).

xsecurelock does the locking and sends us the keys; its own authproto_pam asks the system whether the
password is right. This only collects the keys, and tells the picture (screen.lua) *that* something was
typed, never what or how much.

Exit codes: 0 = unlocked (only ever when authproto_pam said so), 3 = not unlocked.
Anything else is a crash, and ./auth_neon then falls back to xsecurelock's own prompt."""
import json, os, select, signal, socket, subprocess, sys, time

DENIED, IDLE = 3, 25
PROTO = os.environ.get("XSECURELOCK_AUTHPROTO") or "/usr/lib/xsecurelock/authproto_pam"
if not PROTO.startswith("/"):
    PROTO = "/usr/lib/xsecurelock/" + PROTO
SOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "neon-lock.sock")


def tell(*msg):
    """Send an event to the picture. It is decoration: whatever goes wrong here must not matter."""
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(.15)
            s.connect(SOCK)
            s.sendall(json.dumps({"command": ["script-message", *msg]}).encode() + b"\n")
    except OSError:
        pass


def caps():
    try:
        from Xlib import display
        d = display.Display()
        on = d.screen().root.query_pointer().mask & 2
        d.close()
        return "1" if on else "0"
    except Exception:
        return "0"


def read_packet(f):
    """<type> <length>\\n<message>\\n  ->  (type, message), or (None, "") at the end."""
    head = f.readline()
    if not head:
        return None, ""
    kind, size = head.split()
    text = f.read(int(size))
    f.read(1)
    return kind.decode(), text.decode(errors="replace")


def ask():
    """Collect one answer from the keyboard; None when given up."""
    buf = bytearray()
    while True:
        if not select.select([0], [], [], IDLE)[0]:
            tell("lock-clear")
            return None
        data = os.read(0, 256)
        if not data:
            return None  # xsecurelock is gone
        for c in data:
            if c in (10, 13):
                if buf:
                    return buf
            elif c in (8, 127):
                while buf and buf[-1] & 0xC0 == 0x80:  # rest of a multi-byte letter
                    buf.pop()
                if buf:
                    buf.pop()
                tell("lock-back" if buf else "lock-clear")
            elif c == 27:
                return None
            elif c == 21:  # ctrl+u
                buf.clear()
                tell("lock-clear")
            elif c >= 32:
                if len(buf) < 1024:
                    buf.append(c)
                if c & 0xC0 != 0x80:
                    tell("lock-key", caps())


def attempt(first):
    """One login attempt. It only starts once there is a password: an attempt that is given up halfway
    counts as a failed one for the system (pam_faillock), and three of those block the account for a while."""
    p = subprocess.Popen([PROTO], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        while True:
            kind, text = read_packet(p.stdout)
            if kind is None:
                return p.wait() == 0
            if kind in "PU":
                answer, first = (first, None) if kind == "P" and first else (ask(), first)
                if answer is None:
                    p.stdin.write(b"x 0\n\n")
                    p.stdin.flush()
                    p.wait()
                    return None
                tell("lock-check")
                p.stdin.write(b"%s %d\n" % (kind.lower().encode(), len(answer)) + answer + b"\n")
                p.stdin.flush()
                answer[:] = bytes(len(answer))
            elif text.strip():
                tell("lock-info", text.strip()[:120])
    finally:
        if p.poll() is None:
            p.kill()


signal.signal(signal.SIGPIPE, signal.SIG_IGN)
while True:
    password = ask()
    result = attempt(password) if password else None
    if result is True:
        tell("lock-open")
        time.sleep(.55)  # the way out
        sys.exit(0)
    if result is None:
        tell("lock-clear")
        sys.exit(DENIED)
    tell("lock-fail")
