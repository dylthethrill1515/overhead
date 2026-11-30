"""Made-up data for previewing the board without internet (and for screenshots)."""
from __future__ import annotations

import time

from .sources import Aircraft, Airport, Route, Weather

AIRPORTS = {
    "YOW": Airport("YOW", "Ottawa", 45.3225, -75.6692), "YTZ": Airport("YTZ", "Toronto", 43.6275, -79.3962),
    "YYZ": Airport("YYZ", "Toronto", 43.6777, -79.6248), "YHZ": Airport("YHZ", "Halifax", 44.8808, -63.5086),
    "YVR": Airport("YVR", "Vancouver", 49.1939, -123.1844), "YUL": Airport("YUL", "Montréal", 45.4706, -73.7408),
    "YFC": Airport("YFC", "Fredericton", 45.8689, -66.5372), "YTR": Airport("YTR", "Trenton", 44.1189, -77.5281),
    "YYC": Airport("YYC", "Calgary", 51.1139, -114.0203), "LHR": Airport("LHR", "London", 51.4700, -0.4543),
    "YGK": Airport("YGK", "Kingston", 44.2253, -76.5969),
}


def _ac(hex_, cs, reg, t, d, alt, lat=45.33, lon=-75.9, sq="1200", mil=False, em="none"):
    a = Aircraft(hex_, cs, reg, t, lat, lon, alt, sq, mil, em)
    a.dist_nm = d
    return a


SCENARIOS = {
    "busy": [_ac("c0001", "POE361", "C-GKQA", "DH8D", 2.1, 12400, 45.30, -75.85),
             _ac("c0002", "ACA448", "C-GJYA", "BCS3", 4.6, 8200), _ac("c0003", "WJA659", "C-FWSO", "B38M", 7.9, 31000),
             _ac("c0004", "TSC252", "C-GTSD", "A321", 11, 24500)],
    "one": [_ac("c0010", "POE2131", "C-GKQB", "E295", 1.4, 6800, 45.10, -75.2)],
    "clear": [],
    "emergency": [_ac("c0020", "POE2701", "C-GKQC", "DH8D", 3.4, 9100, 45.5, -74.9, sq="7700"),
                  _ac("c0021", "ACA897", "C-GJYB", "CRJ9", 6.2, 22000), _ac("c0022", "WJA659", "C-FWSO", "B38M", 9.8, 31000)],
    "military": [_ac("c0030", "CFC3341", "130605", "C30J", 3.3, 18000, 45.2, -76.1, mil=True),
                 _ac("c0031", "POE361", "C-GKQA", "DH8D", 5.1, 12400)],
    "local": [_ac("c0040", "CGKWS", "C-GKWS", "C172", 1.8, 2500), _ac("c0041", "POE361", "C-GKQA", "DH8D", 5.1, 12400)],
}
ROUTES = {"POE361": ("YOW", "YTZ"), "ACA448": ("YOW", "YYZ"), "WJA659": ("YOW", "YYC"), "TSC252": ("YOW", "LHR"),
          "POE2131": ("YYZ", "YHZ"), "POE2701": ("YYZ", "YFC"), "ACA897": ("YOW", "YHZ"), "CFC3341": ("YOW", "YTR")}


class DemoRoutes:
    def get(self, cs):
        r = ROUTES.get(cs)
        return Route(AIRPORTS[r[0]], AIRPORTS[r[1]]) if r else None

    lookup = get

    def lookup_many(self, planes):
        pass

    def save(self):
        pass


def weather() -> Weather:
    return Weather(temp_c=-2, wind="W12", wind_kt=12, vis_sm=15, ceiling_ft=9000, altim_inhg=30.06, observed=time.time())


def seed_stats(stats) -> None:
    """Fill today's tally so Clear skies has something to show."""
    now = time.time()
    rows = [("c9001", "PD 361", "YYZ", "DH8D", 0.6, 12400, "Toronto", 3 * 3600),
            ("c9002", "WS 659", "YYC", "B38M", 3.8, 31000, "Calgary", 2900), ("c9003", "AC 448", "YYZ", "BCS3", 1.2, 8200, "Toronto", 1400)]
    for i in range(35):
        rows.append((f"c8{i:03d}", f"AC {100 + i}", "YYZ" if i % 2 else "YUL", "DH8D" if i % 3 else "BCS3", 4.0, 41000 if i == 7 else 20000,
                     "Toronto", 5 * 3600 + i * 120))
    for hex_, fl, dest, t, d, alt, city, ago in rows:
        stats.record(hex_, fl, dest, t, d, alt, city)
        stats.seen[hex_]["first"] = stats.seen[hex_]["last"] = now - ago
