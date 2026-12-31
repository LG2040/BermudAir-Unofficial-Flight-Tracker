# Reference data for the BermudAir tracker, kept by hand: airports, fleet, flight-number notes, headlines.
# The flight status log, the tracked legs and the last-check state live in the files beside this one
# and are changed with update.py. Times are local at each airport, exactly as the sources show them.
import json, os

_HERE = os.path.dirname(os.path.abspath(__file__))


def _read(name):
    return open(os.path.join(_HERE, name), encoding="utf-8").read()


_STATE = json.loads(_read("state.json"))
CHECKED_UTC = _STATE["checked_utc"]   # when FlightAware was last read
LIST_TYPE = _STATE["list_type"]       # how complete each day's list was when captured
LEG_TIMES = _STATE["leg_times"]       # later-leg departure times where the website showed them
LIST_READ = _STATE.get("list_read_ast", "")   # when the status list was last read, Bermuda time
PLANNED = _STATE["planned"]           # flights filed or under way at the last check, for an estimated position
LOG = _read("status_log.txt")
TRACKED = _read("tracked_legs.txt")

# iata: (city label, lat, lon, UTC offset in hours; no DST in the logged period)
AIRPORTS = {
    "BDA": ("Bermuda", 32.364, -64.679, -4),
    "BOS": ("Boston", 42.364, -71.005, -5),
    "EWR": ("Newark", 40.693, -74.169, -5),
    "HPN": ("Westchester", 41.067, -73.708, -5),
    "BWI": ("Baltimore", 39.175, -76.668, -5),
    "YYZ": ("Toronto", 43.677, -79.631, -5),
    "YUL": ("Montréal", 45.470, -73.741, -5),
    "YHZ": ("Halifax", 44.881, -63.509, -4),
    "RDU": ("Raleigh/Durham", 35.878, -78.787, -5),
    "PIE": ("St. Pete/Tampa", 27.910, -82.687, -5),
    "SFB": ("Orlando Sanford", 28.778, -81.237, -5),
    "FLL": ("Fort Lauderdale", 26.072, -80.153, -5),
    "PLS": ("Providenciales", 21.774, -72.266, -5),
    "XSC": ("South Caicos", 21.516, -71.529, -5),
    "GCM": ("Grand Cayman", 19.293, -81.358, -5),
    "AXA": ("Anguilla", 18.205, -63.055, -4),
    "BZE": ("Belize", 17.539, -88.308, -6),
    "GUA": ("Guatemala", 14.583, -90.527, -6),
}
# Zone labels as FlightAware prints them.
TZ = {"AST": -4, "ADT": -3, "EST": -5, "EDT": -4, "CST": -6, "CDT": -5}

# Fleet. name_src is where the name comes from.
FLEET = [
    dict(reg="VQ-BLA", name="Sir John Swan", type="Embraer 190", name_src="Royal Gazette, 19 Dec 2026"),
    dict(reg="VQ-BKZ", name="", type="Embraer 190", name_src=""),
    dict(reg="VQ-BLX", name="XBTO", type="Embraer 190", name_src="AirHistory.net photo record (sponsor name on the aircraft)"),
    dict(reg="VQ-BLZ", name="Niel Jones", type="Embraer 190", name_src="Air Data News"),
    dict(reg="VQ-BLU", name="Topsey", type="Embraer 175", name_src="Key.aero"),
    dict(reg="VQ-BLW", name="Willy", type="Embraer 175", name_src="Key.aero"),
]

# Flight numbers Flightradar24 shows for individual legs (reg|date|from|to). BermudAir uses 2T9xx for non-scheduled flights.
FLIGHTNO = {
    "VQ-BLZ|2026-12-18|BDA|PLS": "2T915",
    "VQ-BKZ|2026-12-22|EWR|BDA": "2T901",
    "VQ-BLA|2026-12-24|AXA|PLS": "2T901",
    "VQ-BLA|2026-12-25|PLS|BZE": "2T903",
    "VQ-BKZ|2026-12-26|BDA|PLS": "2T901",
    "VQ-BLU|2026-12-27|PLS|BDA": "2T901",
    "VQ-BLW|2026-12-25|BDA|YYZ": "2T601",
}
LEG_NOTE = {
    "VQ-BLA|2026-12-24|AXA|PLS": "Filed as Anguilla to Newark, landed at Providenciales instead.",
    "VQ-BLA|2026-12-18|BDA|AXA": "First flight after the aircraft was delivered to Bermuda that morning.",
    "VQ-BKZ|2026-12-20|EWR|BDA": "Flightradar24 labels it 2T602, the Toronto flight number.",
}

HEADLINES_COMPILED = "2026-12-31"
# News coverage from the past month, newest first. date | outlet | headline | link | one line in our own words.
HEADLINES = [
    dict(date="2026-12-30", src="The Royal Gazette", title="Tourism ministry lists options after BermudAir disruptions",
         url="https://www.royalgazette.com/transport/news/article/20261230/tourism-ministry-lists-options-after-bermudair-disruptions/",
         note="The acting minister set out where passengers can take complaints after a week of sudden cancellations."),
    dict(date="2026-12-29", src="Bernews", title="Govt Statement On BermudAir Cancellations",
         url="https://bernews.com/2026/12/government-statement-bermudair-cancellations/",
         note="The ministry said it knew of the holiday cancellations and delays and pointed passengers to the airline's support channels."),
    dict(date="2026-12-29", src="Government of Bermuda", title="Government Acknowledges Recent BermudAir Flight Disruptions",
         url="https://www.gov.bm/news/government-acknowledges-recent-bermudair-flight-disruptions",
         note="The ministry's own statement, with the acting minister's comments."),
    dict(date="2026-12-25", src="The Royal Gazette", title="BermudAir cancels Christmas flights",
         url="https://www.royalgazette.com/transport/news/article/20261225/bermudair-cancels-christmas-flights/",
         note="A Christmas Day flight to the island was called off, after other cancellations earlier in the month."),
    dict(date="2026-12-25", src="Bernews", title="Flight Tracker Shows More Flight Cancellations",
         url="https://bernews.com/2026/12/flight-tracker-shows-cancellations/",
         note="The airline's status page showed several cancellations on Christmas Day, including both Grand Cayman flights."),
    dict(date="2026-12-25", src="Cayman Marl Road", title="Passengers disappointed as BermudAir cancels flight just one week after launch",
         url="https://caymanmarlroad.com/2026/12/25/passengers-disappointed-as-bermudair-cancels-flight-just-one-week-after-launch/",
         note="The Christmas Day flight out of Grand Cayman was cancelled a week after the route began."),
    dict(date="2026-12-23", src="The Royal Gazette", title="BermudAir founder issues apology over flight disruptions",
         url="https://www.royalgazette.com/transport/news/article/20261223/bermudair-founder-issues-apology-over-flight-disruptions/",
         note="Chief executive Adam Scott apologised in an open letter for the month's delays and cancellations."),
    dict(date="2026-12-23", src="The Royal Gazette", title="More delays hit BermudAir",
         url="https://www.royalgazette.com/transport/news/article/20261223/more-delays-hit-bermudair/",
         note="A family's flight home from Boston was delayed and then cancelled at the last minute."),
    dict(date="2026-12-19", src="Bernews", title="BermudAir's Inaugural Flight To Caribbean",
         url="https://bernews.com/2026/12/bermudair-inaugural-flight-to-caribbean/",
         note="The first scheduled Caribbean flight left Bermuda on 18 December, and the Sir John Swan joined the fleet."),
    dict(date="2026-12-19", src="The Royal Gazette", title="BermudAir makes maiden flight to Turks and Caicos",
         url="https://www.royalgazette.com/transport/news/article/20261219/bermudair-makes-maiden-flight-to-turks-and-caicos/",
         note="Report on the first service to Turks and Caicos."),
    dict(date="2026-12-16", src="The Royal Gazette", title="More festive plans disrupted as BermudAir faces delays",
         url="https://www.royalgazette.com/transport/news/article/20261216/more-festive-plans-disrupted-as-bermudair-faces-delays/",
         note="Another round of cancellations. The airline said it had less capacity than planned for the holiday schedule."),
    dict(date="2026-12-12", src="The Royal Gazette", title="Uproar after BermudAir cancels festive flights",
         url="https://www.royalgazette.com/transport/news/article/20261212/uproar-after-bermudair-cancels-festive-flights/",
         note="Passengers criticised the airline after the 18 December Toronto flight was scrapped and moved to a smaller aircraft."),
]
