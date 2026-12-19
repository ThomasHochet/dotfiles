#!/usr/bin/env python3
"""Calendar pop-up of the bar.
  cal.py toggle        open on the current month, or close
  cal.py show YEAR MONTH
Weeks start on Monday; change FIRST to 6 for Sunday."""
import datetime, json, os, subprocess, sys

FIRST = 0
EWW = ["eww", "-c", os.path.expanduser("~/.local/share/neon/active/eww")]
KANJI, EN = "月火水木金土日", ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
MONTHS = "JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER".split()


def kind(weekday):
    return {5: "sat", 6: "sun"}.get(weekday, "")


def month(y, m):
    today = datetime.date.today()
    near = lambda n: "%d %d" % divmod(y * 12 + m - 1 + n, 12)  # month counted from 0
    prev, nxt = ("%s %d" % (a, int(b) + 1) for a, b in (near(-1).split(), near(1).split()))
    first = datetime.date(y, m, 1)
    day = first - datetime.timedelta((first.weekday() - FIRST) % 7)
    weeks = []
    for _ in range(6):  # always six rows, so the pop-up keeps its size
        row = []
        for _ in range(7):
            cls = " ".join(filter(None, [kind(day.weekday()), "out" if day.month != m else "", "today" if day == today else ""]))
            row.append({"d": str(day.day), "c": cls})
            day += datetime.timedelta(1)
        weeks.append(row)
    order = [(FIRST + i) % 7 for i in range(7)]
    return {"jp": f"{y}年 {m}月", "en": f"{MONTHS[m - 1]} {y}", "prev": prev, "next": nxt, "now": (y, m) == (today.year, today.month),
            "head": [{"jp": KANJI[i], "en": EN[i], "c": kind(i)} for i in order], "weeks": weeks}


def show(y, m):
    if 1 < y < 9998:
        subprocess.run(EWW + ["update", "cal=" + json.dumps(month(y, m), ensure_ascii=False)])


arg = sys.argv[1] if len(sys.argv) > 1 else ""
now = datetime.date.today()
if arg == "toggle":
    show(now.year, now.month)
    subprocess.run(EWW + ["open", "--toggle", "calendar"])
elif arg == "show" and len(sys.argv) == 4:
    show(int(sys.argv[2]), int(sys.argv[3]))
elif arg == "today":
    show(now.year, now.month)
else:
    sys.exit(__doc__)
