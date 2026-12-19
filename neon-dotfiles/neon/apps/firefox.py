#!/usr/bin/env python3
"""firefox.py setup|on|off|remove — matching Firefox theme. Firefox reads it when it starts.
  setup   hook the theme into your default Firefox profile (once), then switch it on
  on      use the colours of the running theme
  off     back to your own Firefox look (what "classic" does)
  remove  off, and take the hook out again
Your own chrome/userChrome.css and userContent.css stay as they are, apart from one @import line at the top.
"""
import configparser, os, shutil, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
import palette

SRC = os.path.join(os.path.dirname(os.path.realpath(__file__)), "firefox")
SHEETS = ("userChrome.css", "userContent.css")
PREF = 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);'


def hook(sheet):
    return f'@import "neon/{sheet}"; /* neon-dotfiles */\n'


def read(p):
    return open(p).read() if os.path.exists(p) else ""


def put(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".neon-tmp", "w") as f:
        f.write(text)
    os.replace(p + ".neon-tmp", os.path.realpath(p))  # keeps a linked file linked


def default_profiles():
    """The profile each Firefox install opens."""
    out = []
    for base in ("~/.mozilla/firefox", "~/.config/mozilla/firefox"):
        ini = configparser.ConfigParser(interpolation=None)
        ini.read(os.path.expanduser(f"{base}/profiles.ini"))
        for s in ini.sections():
            if s.startswith("Install") and ini[s].get("Default"):
                out.append(os.path.join(os.path.expanduser(base), ini[s]["Default"]))
    return [p for p in dict.fromkeys(out) if os.path.isdir(p)]


def hooked():
    return [p for p in default_profiles() if hook(SHEETS[0]) in read(f"{p}/chrome/{SHEETS[0]}")]


def on():
    if palette.current() not in palette.ids():
        return off()
    p = palette.active()
    for prof in hooked():
        for s in SHEETS:
            put(f"{prof}/chrome/neon/{s}", palette.render(read(f"{SRC}/{s}"), p))


def off():
    for prof in hooked():
        shutil.rmtree(f"{prof}/chrome/neon", ignore_errors=True)  # only generated files; a missing @import is ignored


def setup():
    found = default_profiles()
    if not found:
        sys.exit("no Firefox profile found: start Firefox once, then run this again")
    for prof in found:
        for s in SHEETS:
            f = f"{prof}/chrome/{s}"
            text = read(f)
            if hook(s) not in text:
                if text and not os.path.exists(f + ".before-neon"):
                    shutil.copy2(f, f + ".before-neon")
                put(f, hook(s) + text)
        if PREF not in read(f"{prof}/user.js"):
            old = read(f"{prof}/user.js")
            put(f"{prof}/user.js", old + ("\n" if old and not old.endswith("\n") else "") + PREF + "\n")
        print(f"hooked into {prof}")
    on()
    print("restart Firefox to see it")


def remove():
    profiles = hooked()
    off()
    for prof in profiles:
        for s in SHEETS:
            f = f"{prof}/chrome/{s}"
            text = read(f).replace(hook(s), "")
            put(f, text) if text.strip() else os.path.exists(f) and os.unlink(f)


{"setup": setup, "on": on, "off": off, "remove": remove}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
