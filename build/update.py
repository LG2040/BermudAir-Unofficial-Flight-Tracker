#!/usr/bin/env python3
"""Merge a new capture into the tracker's data files.

  python3 update.py status capture.json    BermudAir's flight status list
  python3 update.py legs legs.json         FlightAware legs and positions

Both commands only add or update lines. Nothing is ever deleted, and a final
status is never replaced by a non-final one. See README.md for the file formats.
"""
import json, os, sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, "data")
import source as S

FINAL = ("Cancelled", "Arrived", "Arrived late", "Diverted")
KNOWN = FINAL + ("Arriving late", "Delayed", "Check details", "On time", "Not visible")


def die(msg):
    sys.exit("update.py: " + msg)


def city(code):
    if code not in S.AIRPORTS:
        die("unknown airport code %r. Add it to AIRPORTS in data/source.py (city label, latitude, longitude, UTC offset) and run again." % code)
    return S.AIRPORTS[code][0]


def split_file(name):
    text = open(os.path.join("data", name), encoding="utf-8").read().splitlines()
    head = [x for x in text if x.startswith("#")]
    body = [x for x in text if x.strip() and not x.startswith("#")]
    return head, body


def write_file(name, head, body):
    open(os.path.join("data", name), "w", encoding="utf-8").write("\n".join(head + body) + "\n")


def save_state(state):
    json.dump(state, open("data/state.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def load_state():
    return json.load(open("data/state.json", encoding="utf-8"))


def status(path):
    cap = json.load(open(path, encoding="utf-8"))
    cap_date = cap["updated_ast"][:10]
    datetime.strptime(cap_date, "%Y-%m-%d")
    head, body = split_file("status_log.txt")
    rows = {}
    for line in body:
        d, sched, flight, frm, to, st, via, ac = line.split("|")
        rows[(d, flight, frm)] = [d, sched, flight, frm, to, st, via, ac]
    state = load_state()
    state["list_read_ast"] = cap["updated_ast"]    # when the status list was last read, Bermuda time
    added = changed = kept_final = 0
    seen_dates = set()
    for f in cap["flights"]:
        d, flight = f["date"], f["flight"].replace(" ", "")
        datetime.strptime(d, "%Y-%m-%d")
        datetime.strptime(f["sched"], "%H:%M")
        frm, to = city(f["from"]), city(f["to"])
        via = ", ".join(city(v) for v in f.get("via", []))
        st = f["status"].strip()
        if st not in KNOWN:
            print("  note: unfamiliar status label %r on %s %s, kept as written" % (st, d, flight))
        ac = f.get("aircraft", "").strip()
        cleared = ac == "-"          # "-" means the page used to name a plane and no longer does
        if cleared:
            ac = ""
        seen_dates.add(d)
        key = (d, flight, frm)
        new = [d, f["sched"], flight, frm, to, st, via, ac]
        old = rows.get(key)
        if old is None:
            rows[key] = new
            added += 1
        else:
            if old[5] in FINAL and st not in FINAL:
                new[5] = old[5]
                kept_final += 1
            if not ac and not cleared:
                new[7] = old[7]
            if new != old:
                changed += 1
            rows[key] = new
        if f.get("leg_times"):
            state["leg_times"]["|".join(key)] = f["leg_times"]
    for d in seen_dates:
        if d < cap_date:
            state["list_type"][d] = "Full"
        elif d == cap_date:
            state["list_type"][d] = "In progress"
        elif state["list_type"].get(d) not in ("Full", "Partial"):
            state["list_type"][d] = "Schedule only"
    # A past day that was never read after it finished stays marked as partly captured.
    for d, kind in list(state["list_type"].items()):
        if d < cap_date and d not in seen_dates and kind in ("In progress", "Schedule only"):
            state["list_type"][d] = "Partial"
    for key in rows:
        state["list_type"].setdefault(key[0], "Partial")
    state["list_type"] = dict(sorted(state["list_type"].items()))
    body = ["|".join(r) for r in sorted(rows.values(), key=lambda r: (r[0], r[1] or "99:99", r[2]))]
    write_file("status_log.txt", head, body)
    save_state(state)
    print("status: %d flights read for %s; %d added, %d changed, %d final statuses kept; log now has %d flights"
          % (len(cap["flights"]), ", ".join(sorted(seen_dates)), added, changed, kept_final, len(body)))


def to_utc(date, hhmm_zone):
    hhmm, zone = hhmm_zone.split()
    if zone not in S.TZ:
        die("unknown time zone label %r. Add it to TZ in data/source.py and run again." % zone)
    return datetime.strptime(date + " " + hhmm, "%Y-%m-%d %H:%M") - timedelta(hours=S.TZ[zone])


def legs(path):
    cap = json.load(open(path, encoding="utf-8"))
    datetime.strptime(cap["checked_utc"], "%Y-%m-%dT%H:%M:%SZ")
    regs = [f["reg"] for f in S.FLEET]
    head, body = split_file("tracked_legs.txt")
    rows = [line.split("|") for line in body]
    added = replaced = 0
    for leg in cap.get("legs", []):
        reg = leg["reg"]
        if reg not in regs:
            die("aircraft %r is not in FLEET in data/source.py. Add it there (name may be blank) and run again." % reg)
        city(leg["from"]); city(leg["to"])
        new = [reg, leg["date"], leg["dep"], leg["from"], leg["arr"], leg["to"], "est" if leg.get("est") else ""]
        dep = to_utc(leg["date"], leg["dep"]); to_utc(leg["date"], leg["arr"])
        same = [r for r in rows if r[0] == reg and r[3] == leg["from"] and r[5] == leg["to"]
                and abs((to_utc(r[1], r[2]) - dep).total_seconds()) <= 20 * 60]
        if same:
            if same[0] != new:
                rows[rows.index(same[0])] = new
                replaced += 1
        else:
            rows.append(new)
            added += 1
    rows.sort(key=lambda r: (regs.index(r[0]) if r[0] in regs else 99, -to_utc(r[1], r[2]).timestamp()))
    write_file("tracked_legs.txt", head, ["|".join(r) for r in rows])
    state = load_state()
    state["checked_utc"] = cap["checked_utc"]
    planned = cap.get("planned", {})
    for reg, items in planned.items():
        for x in items:
            city(x["frm"]); city(x["to"])
            datetime.strptime(x["dep"], "%Y-%m-%dT%H:%M:%SZ"); datetime.strptime(x["arr"], "%Y-%m-%dT%H:%M:%SZ")
    state["planned"] = planned
    save_state(state)
    print("legs: %d read; %d added, %d updated; %d legs on file; checked %s; planned for %s"
          % (len(cap.get("legs", [])), added, replaced, len(rows), cap["checked_utc"], ", ".join(planned) or "none"))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("status", "legs"):
        die("usage: python3 update.py status capture.json | python3 update.py legs legs.json")
    {"status": status, "legs": legs}[sys.argv[1]](sys.argv[2])
