#!/usr/bin/env python3
"""Build the BermudAir tracker page from the files in data/ and template.html.

  python3 build.py           writes site/index.html
  python3 build.py --root    also writes ../index.html, the page the website serves
  add -q for no report
"""
import json, os, sys, statistics
from datetime import datetime, timedelta, timezone
from collections import defaultdict, OrderedDict

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "data")
import source as S

UTC = timezone.utc
CITY = {v[0]: k for k, v in S.AIRPORTS.items()}
REGS = [f["reg"] for f in S.FLEET]


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


CHECKED = parse_utc(S.CHECKED_UTC)


def local_to_utc(date, hhmm, offset):
    return datetime.strptime(date + " " + hhmm, "%Y-%m-%d %H:%M").replace(tzinfo=UTC) - timedelta(hours=offset)


# ---------- listed flights (BermudAir's own status list) ----------
def data_lines(text):
    return [x for x in text.splitlines() if x.strip() and not x.startswith("#")]


rows = []
for line in data_lines(S.LOG):
    date, sched, flight, frm, to, status, via, ac = line.split("|")
    r = dict(date=date, sched=sched, flight=flight, frm=frm, to=to, status=status,
             via=[v.strip() for v in via.split(",") if v.strip()], ac=ac, list=S.LIST_TYPE.get(date, "Partial"))
    if frm and to:
        cities = [frm] + r["via"] + [to]
        r["legs"] = [(CITY[a], CITY[b]) for a, b in zip(cities, cities[1:])]
        r["schedUTC"] = local_to_utc(date, sched, S.AIRPORTS[CITY[frm]][3])
    else:
        r["legs"] = []
        r["schedUTC"] = None
    r["matched"] = [None] * len(r["legs"])
    rows.append(r)

# ---------- tracked legs (FlightAware) ----------
tracked = []
for line in data_lines(S.TRACKED):
    reg, date, dep, frm, arr, to, flag = line.split("|")
    dt, dz = dep.split()
    at, az = arr.split()
    dep_utc = local_to_utc(date, dt, S.TZ[dz])
    arr_utc = local_to_utc(date, at, S.TZ[az])
    if arr_utc < dep_utc:
        arr_utc += timedelta(days=1)
    tracked.append(dict(reg=reg, date=date, dep=dt, dz=dz, frm=frm, arr=at, az=az, to=to, est=(flag == "est"),
                        depUTC=dep_utc, arrUTC=arr_utc, row=None, legi=None))
tracked.sort(key=lambda t: t["depUTC"])

# ---------- match tracked legs to listed legs ----------
COMPARE_LISTS = ("Full", "Partial")


def next_day(d):
    return (datetime.strptime(d, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")


for t in tracked:
    cands = []
    for r in rows:
        if r["list"] not in COMPARE_LISTS:
            continue
        for i, leg in enumerate(r["legs"]):
            if r["matched"][i] is not None or leg != (t["frm"], t["to"]):
                continue
            same = t["date"] == r["date"]
            slip = t["date"] == next_day(r["date"]) and (i > 0 or int(t["dep"][:2]) < 6)
            if same or slip:
                cands.append((r, i))
    if not cands:
        continue
    live = [c for c in cands if c[0]["status"] != "Cancelled"] or cands
    before = [c for c in live if c[0]["schedUTC"] <= t["depUTC"] + timedelta(minutes=45)]
    r, i = max(before, key=lambda c: c[0]["schedUTC"]) if before else min(live, key=lambda c: c[0]["schedUTC"])
    r["matched"][i] = t
    t["row"], t["legi"] = r, i


def name(iata):
    return S.AIRPORTS[iata][0]


# ---------- result per listed flight ----------
compare_days = OrderedDict()
for r in rows:
    if r["list"] not in COMPARE_LISTS:
        continue
    L = len(r["legs"])
    m = [x for x in r["matched"] if x]
    if not L:
        result = "unknown"
    elif r["status"] == "Cancelled":
        result = "cancelled" if not m else "cancelled_tracked"
    elif len(m) == L:
        result = "flown"
    elif r["schedUTC"] + timedelta(hours=14) > CHECKED:
        result = "inprogress"
    elif m:
        result = "partly"
    else:
        result = "notrack"
    flew = sorted({x["reg"] for x in m})
    listed_real = r["ac"] if r["ac"].startswith("VQ-") and "," not in r["ac"] else ""
    swap = bool(listed_real and flew and flew != [listed_real])
    delay = None
    if r["matched"] and r["matched"][0]:
        delay = int((r["matched"][0]["depUTC"] - r["schedUTC"]).total_seconds() // 60)
    r.update(result=result, flew=flew, swap=swap, delay=delay)
    d = compare_days.setdefault(r["date"], dict(date=r["date"], list=r["list"], rows=[], extra=[]))
    d["rows"].append(dict(t=r["sched"], f=r["flight"], frm=r["frm"], to=r["to"], via=r["via"], st=r["status"],
                          ac=r["ac"], res=result, flew=flew, swap=swap, delay=delay,
                          took=(r["matched"][0]["dep"] if r["matched"] and r["matched"][0] else "")))

# ---------- tracked legs with no listed flight ----------
by_reg = defaultdict(list)
for t in tracked:
    by_reg[t["reg"]].append(t)
for reg, legs in by_reg.items():
    for n, t in enumerate(legs):
        if t["row"] is not None or t["date"] not in compare_days:
            continue
        prev = next((x for x in reversed(legs[:n]) if x["row"] is not None), None)
        nxt = next((x for x in legs[n + 1:] if x["row"] is not None), None)
        if int(t["dep"][:2]) < 6:
            kind = "overnight"
        elif (prev and nxt and prev["row"]["flight"] == nxt["row"]["flight"]
              and prev["to"] == t["frm"] and nxt["frm"] == t["to"]):
            kind = "connecting"
            t["connects"] = prev["row"]["flight"]
        else:
            kind = "unlisted"
        t["kind"] = kind
        compare_days[t["date"]]["extra"].append(dict(t=t["dep"], reg=reg, frm=name(t["frm"]), to=name(t["to"]),
                                                     kind=kind, flight=t.get("connects", "")))

for d in compare_days.values():
    c = defaultdict(int)
    for x in d["rows"]:
        c[x["res"]] += 1
        c["swap"] += 1 if x["swap"] else 0
    for x in d["extra"]:
        c["x_" + x["kind"]] += 1
    d["counts"] = dict(c)
    d["extra"].sort(key=lambda x: x["t"])

# ---------- statistics from the website's own statuses ----------
LATE = ("Arrived late", "Arriving late", "Delayed")


def bucket(st):
    if st == "Cancelled":
        return "cancelled"
    if st in LATE:
        return "late"
    if st == "Arrived":
        return "ontime"
    return "other"


days = OrderedDict()
for r in rows:
    d = days.setdefault(r["date"], dict(date=r["date"], list=r["list"], n=0, cancelled=0, late=0, ontime=0, other=0, arrlate=0))
    d["n"] += 1
    d[bucket(r["status"])] += 1
    d["arrlate"] += 1 if r["status"] == "Arrived late" else 0

full = [d for d in days.values() if d["list"] == "Full"]
totals = dict(
    logged=len(rows),
    cancelled=sum(1 for r in rows if r["status"] == "Cancelled"),
    full_n=sum(d["n"] for d in full), full_cancelled=sum(d["cancelled"] for d in full), full_days=len(full),
    arrived_ontime=sum(1 for r in rows if r["status"] == "Arrived"),
    arrived_late=sum(1 for r in rows if r["status"] == "Arrived late"),
    days=len(days),
)

routes = {}
for r in rows:
    if r["list"] not in COMPARE_LISTS or not r["legs"]:
        continue
    key = tuple(sorted([r["frm"], r["to"]]))
    x = routes.setdefault(key, dict(a=key[0], b=key[1], n=0, cancelled=0, late=0, ontime=0, other=0))
    x["n"] += 1
    x[bucket(r["status"])] += 1
routes = sorted(routes.values(), key=lambda x: (-x["cancelled"], -x["n"], x["a"]))

delays = sorted(r["delay"] for r in rows if r.get("delay") is not None)
delay_stats = dict(n=len(delays), median=int(statistics.median(delays)),
                   within15=sum(1 for x in delays if x <= 15), over60=sum(1 for x in delays if x > 60),
                   over180=sum(1 for x in delays if x > 180), worst=max(delays))

# ---------- periods: daily, weekly, monthly, inception to date ----------
def agg(label, kind, ds, note=""):
    return dict(label=label, kind=kind, note=note, days=len(ds), n=sum(d["n"] for d in ds),
                cancelled=sum(d["cancelled"] for d in ds), ontime=sum(d["ontime"] for d in ds),
                arrived=sum(d["ontime"] + d["arrlate"] for d in ds))


def monday(d):
    dt = datetime.strptime(d, "%Y-%m-%d")
    return (dt - timedelta(days=dt.weekday())).strftime("%Y-%m-%d")


periods = []
for d in days.values():
    if d["list"] in ("Full", "Partial", "In progress"):
        periods.append(agg(d["date"], "day", [d], {"Partial": "part list", "In progress": "today so far"}.get(d["list"], "")))
weeks = OrderedDict()
months = OrderedDict()
for d in full:
    weeks.setdefault(monday(d["date"]), []).append(d)
    months.setdefault(d["date"][:7], []).append(d)
for w, ds in weeks.items():
    periods.append(agg(w, "week", ds))
for m, ds in months.items():
    periods.append(agg(m, "month", ds))
periods.append(agg(full[0]["date"], "itd", full))

# ---------- delay trend: average takeoff delay per day ----------
by_day = defaultdict(list)
for r in rows:
    if r.get("delay") is not None:
        by_day[r["date"]].append(r["delay"])
trend = [dict(date=d, n=len(v), avg=round(sum(v) / len(v) / 60, 2), median=round(statistics.median(v) / 60, 2),
              worst=round(max(v) / 60, 2), list=S.LIST_TYPE.get(d, "Partial")) for d, v in sorted(by_day.items())]
delay_stats["avg"] = round(sum(delays) / len(delays) / 60, 2)

# ---------- extra flying: legs outside the published list ----------
listed_pairs = {frozenset(leg) for r in rows for leg in r["legs"]}
extra = []
for t in tracked:
    key = "|".join([t["reg"], t["date"], t["frm"], t["to"]])
    fn = S.FLIGHTNO.get(key, "")
    if fn.startswith("2T9"):
        why = "number"
    elif t["row"] is None and S.LIST_TYPE.get(t["date"]) == "Full" and t.get("kind") == "unlisted":
        why = "notlisted"
    elif frozenset((t["frm"], t["to"])) not in listed_pairs:
        why = "route"
    else:
        continue
    extra.append(dict(date=t["date"], t=t["dep"], reg=t["reg"], frm=name(t["frm"]), to=name(t["to"]), f=fn if fn.startswith("2T9") else "",
                      mins=int((t["arrUTC"] - t["depUTC"]).total_seconds() // 60), why=why, est=t["est"],
                      note=S.LEG_NOTE.get(key, ""), onList=S.LIST_TYPE.get(t["date"], "")))

# ---------- fleet ----------
# The fleet figures, the strip of legs per day and the map lines cover the last WINDOW days.
WINDOW = 14
strip_days = []
d0 = max(datetime.strptime(min(t["date"] for t in tracked), "%Y-%m-%d"),
         datetime.strptime(CHECKED.strftime("%Y-%m-%d"), "%Y-%m-%d") - timedelta(days=WINDOW - 1))
while d0.strftime("%Y-%m-%d") <= CHECKED.strftime("%Y-%m-%d"):
    strip_days.append(d0.strftime("%Y-%m-%d"))
    d0 += timedelta(days=1)

fleet = []
for f in S.FLEET:
    reg = f["reg"]
    legs = by_reg[reg]
    assert legs, "No tracked legs for %s. Add at least one leg with update.py before listing a plane in FLEET." % reg
    last = legs[-1]
    recent = [t for t in legs if t["date"] >= strip_days[0]]
    per_day = defaultdict(int)
    for t in recent:
        per_day[t["date"]] += 1
    upcoming = []
    for r in rows:
        if r["list"] in COMPARE_LISTS or not r["legs"]:
            continue
        acs = [a.strip() for a in r["ac"].split(",")]
        if reg not in acs:
            continue
        legi = acs.index(reg) if len(acs) > 1 else 0
        times = S.LEG_TIMES.get("|".join([r["date"], r["flight"], r["frm"]]))
        frm = r["legs"][legi][0]
        hhmm = times[legi] if times else r["sched"]
        to = r["legs"][legi][1] if len(acs) > 1 else CITY[r["to"]]
        note = ("leg %d of 2" % (legi + 1)) if len(acs) > 1 else ("via " + ", ".join(r["via"]) if r["via"] else "")
        upcoming.append(dict(date=r["date"], t=hhmm, f=r["flight"], frm=frm, to=to, st=r["status"], note=note,
                             depUTC=iso(local_to_utc(r["date"], hhmm, S.AIRPORTS[frm][3]))))
    upcoming.sort(key=lambda u: u["depUTC"])
    listed = [r for r in rows if r["ac"] == reg and r["list"] in COMPARE_LISTS]
    fleet.append(dict(
        reg=reg, name=f["name"], type=f["type"], nameSrc=f["name_src"],
        at=last["to"], sinceUTC=iso(last["arrUTC"]), lastFrom=last["frm"], lastEst=last["est"],
        legs=len(recent), strip=[per_day.get(d, 0) for d in strip_days],
        idleDays=sum(1 for d in strip_days[:-1] if not per_day.get(d)), fullDays=len(strip_days) - 1,
        flownMins=sum(int((t["arrUTC"] - t["depUTC"]).total_seconds() // 60) for t in recent),
        planned=S.PLANNED.get(reg, []), upcoming=upcoming,
        listed=len(listed), listedCancelled=sum(1 for r in listed if r["status"] == "Cancelled"),
    ))

network = defaultdict(int)
for t in tracked:
    if t["date"] >= strip_days[0]:
        network[tuple(sorted([t["frm"], t["to"]]))] += 1
network = [dict(a=a, b=b, n=n) for (a, b), n in sorted(network.items())]

# Current score: fully captured days in the seven days up to the latest one.
# Half is flights not cancelled, half is arrivals the website marked on time.
_full = [d for d in days.values() if d["list"] == "Full"]
_last = max(d["date"] for d in _full)
_start = (datetime.strptime(_last, "%Y-%m-%d") - timedelta(days=6)).strftime("%Y-%m-%d")
_win = [d for d in _full if _start <= d["date"] <= _last]
_n = sum(d["n"] for d in _win); _c = sum(d["cancelled"] for d in _win)
_on = sum(d["ontime"] for d in _win); _arr = _on + sum(d["arrlate"] for d in _win)
_pts = round(50 * (1 - _c / _n) + 50 * (_on / _arr if _arr else 0))
_grade = next(g for lim, g in [(90, "A+"), (80, "B"), (70, "C"), (60, "D"), (50, "E"), (-1, "F")] if _pts >= lim)
score = dict(grade=_grade, pts=_pts, frm=min(d["date"] for d in _win), to=_last, days=len(_win), n=_n, cancelled=_c, arrived=_arr, ontime=_on)

land = json.load(open("data/land.json"))
DATA = dict(
    checked=S.CHECKED_UTC, listRead=S.LIST_READ,
    airports={k: dict(city=v[0], lat=v[1], lon=v[2], off=v[3]) for k, v in S.AIRPORTS.items()},
    map=dict(W=land["W"], H=land["H"], k=land["k"], tx=land["tx"], ty=land["ty"]),
    fleet=fleet, stripDays=strip_days, network=network,
    days=list(days.values()), totals=totals, routes=routes, delays=delay_stats,
    periods=periods, trend=trend, extra=extra, score=score, headlines=S.HEADLINES, headlinesCompiled=S.HEADLINES_COMPILED,
    firstTracked=min(t["date"] for t in tracked),
    compare=list(compare_days.values()),
)

html = open("template.html", encoding="utf-8").read()
html = html.replace("__LAND_PATH__", land["d"])
html = html.replace("__MODIFIED__", S.CHECKED_UTC)                 # for search engines: when the data was last checked
html = html.replace("__DATA_JSON__", json.dumps(DATA, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
os.makedirs("site", exist_ok=True)
open("site/index.html", "w", encoding="utf-8").write(html)
if "--root" in sys.argv:
    open("../index.html", "w", encoding="utf-8").write(html)
    # One-page sitemap for search engines, dated with the last data check
    open("../sitemap.xml", "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url><loc>https://lg2040.github.io/BermudAir-Unofficial-Flight-Tracker/</loc><lastmod>%s</lastmod></url>\n</urlset>\n' % S.CHECKED_UTC[:10])

# ---------- report ----------
if "-q" not in sys.argv:
    print("TOTALS", totals)
    print("rate full days %.1f%%" % (100 * totals["full_cancelled"] / totals["full_n"]))
    print("DELAYS", delay_stats)
    for d in days.values():
        print(" day", d)
    for f in fleet:
        print(" fleet", f["reg"], f["name"] or "-", "at", f["at"], "since", f["sinceUTC"], "legs", f["legs"], f["strip"],
              "| next:", [(u["date"][5:], u["t"], u["f"], u["frm"], u["st"]) for u in f["upcoming"][:2]])
    for d in compare_days.values():
        print("COMPARE", d["date"], d["list"], d["counts"])
        for x in d["rows"]:
            if x["res"] not in ("flown", "cancelled") or x["swap"]:
                print("    ", x["t"], x["f"], x["frm"], "->", x["to"], "|", x["st"], "|", x["res"], x["ac"], "flew", x["flew"], "swap" if x["swap"] else "")
        for x in d["extra"]:
            print("     +", x["t"], x["reg"], x["frm"], "->", x["to"], x["kind"], x["flight"])
    for x in periods:
        print(" period", x)
    for x in trend:
        print(" trend", x)
    for x in extra:
        print(" extra", x["date"], x["t"], x["reg"], x["frm"], "->", x["to"], x["f"], x["mins"], x["why"])
    print(" fleet idle", [(f["reg"], f["idleDays"], f["fullDays"], round(f["flownMins"] / 60, 1)) for f in fleet])
    print("routes top", [(r["a"], r["b"], r["n"], r["cancelled"]) for r in routes[:8]])
    print("index.html bytes", len(html.encode()))
