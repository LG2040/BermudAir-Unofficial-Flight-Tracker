# How the tracker is built and updated

The website is one file, `index.html`, at the top of this repository. It is generated from the files in this folder. Do not edit `index.html` by hand: change the data or the template here, then rebuild.

## Files

| File | What it holds | How it changes |
|---|---|---|
| `data/status_log.txt` | Every flight read from BermudAir's flight status page, one line each | `update.py status` |
| `data/tracked_legs.txt` | Every leg FlightAware tracked for each aircraft | `update.py legs` |
| `data/state.json` | Time of the last check, how complete each day's list is, flights filed at the last check | `update.py` |
| `data/source.py` | Airports, fleet, flight-number notes, headlines | By hand |
| `data/land.json` | Coastline for the map, generated once | Never |
| `template.html` | The page's layout, styles and script. Its head holds the title, description and other tags search engines read | By hand |
| `../img/` | The page's pictures. They are AI-generated illustrations, not photographs of BermudAir aircraft | By hand |
| `build.py` | Works out every figure and writes the page | By hand |
| `update.py` | Merges a new capture into the data files | By hand |

## Daily update

Run these from this folder. Start with `git pull`.

1. Read BermudAir's flight status page, https://flightstatus.flybermudair.com/, with the airport filter on "All airports". It has four date tabs. Go by the date printed on each tab, not by the words Yesterday or Today. Read every flight on every tab.
2. Write what was read to a JSON file (format below) and run `python3 update.py status capture.json`.
3. Read each aircraft's page on FlightAware, `https://www.flightaware.com/live/flight/VQBLA` and so on for every registration in `FLEET`. Write new legs to a JSON file (format below) and run `python3 update.py legs legs.json`.
4. Run `python3 build.py --root`. It prints the totals and rewrites `../index.html` and `../sitemap.xml`.
5. Check the report: no error, the count of logged flights went up or stayed the same, and `index.html` is over 80 KB.
6. Commit the changed files in `build/data/` together with `index.html` and `sitemap.xml`, and push to `main`. The site updates a minute or two later.

If a page will not load, skip that step, keep the rest, and say so. Never guess a status or a leg.

## Status capture format

```json
{
  "updated_ast": "2026-12-31T03:11",
  "flights": [
    {"date": "2026-12-31", "sched": "07:55", "flight": "2T425", "from": "PLS", "to": "BZE", "via": ["FLL"], "status": "Cancelled", "aircraft": "VQ-BKZ"},
    {"date": "2027-01-01", "sched": "07:30", "flight": "2T115", "from": "BDA", "to": "GCM", "via": ["PLS"], "status": "On time", "aircraft": "VQ-BLA, VQ-BLW", "leg_times": ["07:30", "09:50"]}
  ]
}
```

- `updated_ast` is the "Updated" time printed on the page, in Bermuda time. It is kept as the time the list was last read and shown in the "today so far" line under the headline figures.
- `date` is the date on the tab. `sched` is the scheduled departure, local at the origin.
- `from`, `to` and `via` are airport codes, shown in brackets on the page.
- `status` is the label exactly as shown: Cancelled, Arrived, Arrived late, Arriving late, Delayed, Diverted, Check details, On time.
- `aircraft` is the registration shown. Leave it empty if only a type is shown; an empty value keeps any registration already on file. Use `-` when the page named a plane before and now shows none. For a plane change where one leg has no registration, write `not shown` for that leg. If the details show a plane change, give both, in leg order, and add `leg_times` with each leg's scheduled departure.
- Include every flight on every tab each time. A day is marked complete once it has been read after it finished.

## Legs format

```json
{
  "checked_utc": "2026-12-31T06:38:00Z",
  "legs": [
    {"reg": "VQ-BLX", "date": "2026-12-30", "dep": "19:30 CST", "from": "BZE", "arr": "20:17 CST", "to": "GUA"},
    {"reg": "VQ-BLX", "date": "2026-12-30", "dep": "21:54 CST", "from": "GUA", "arr": "22:24 CST", "to": "BZE", "est": true}
  ],
  "planned": {
    "VQ-BLX": [{"flight": "2T307", "frm": "BZE", "to": "BOS", "dep": "2026-12-31T06:16:00Z", "arr": "2026-12-31T10:58:00Z"}]
  }
}
```

- `checked_utc` is when the FlightAware pages were read.
- `date` is the takeoff date, local at the departure airport. `dep` and `arr` are the times with the zone label FlightAware prints.
- Set `est` to true when the landing time is FlightAware's estimate, for a flight still in the air.
- Only list legs that are new or changed since the last check. A leg already on file is updated, not duplicated.
- `planned` lists flights that are in the air or filed for later, with times in UTC. It replaces the previous list. Use `{}` when there are none.

## When something new appears

- A new airport: add it to `AIRPORTS` in `data/source.py` with its city label, latitude, longitude and UTC offset. `update.py` stops and says so when it meets a code it does not know.
- A new aircraft: add it to `FLEET` in `data/source.py`, with a blank name if none is known, and add its FlightAware legs in the same update.
- A new status label: it is kept as written and counted as "no final status" until `build.py` is told how to count it.

## Known limits

- Airport UTC offsets in `data/source.py` are fixed. They need changing when clocks change in North America, next on 14 March 2027.
- A flight still in the air when the page is read keeps a non-final status unless a later read catches it.
- The headlines in `data/source.py` are compiled by hand and carry their own date.
