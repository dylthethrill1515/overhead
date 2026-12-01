"""Local (no filed route) flights: where they took off from and where they're likely going.

Small planes flying by sight file no public route, so no database knows them. Instead:
- origin: the airport where the board saw the plane on the ground or climbing out low
  (the feed is watched 40 nm around, wider than the display radius, to catch take-offs nearby)
- destination: the nearest airport, preferring one ahead of the plane when it is descending
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

from . import geo


@dataclass(frozen=True)
class LocalAirport:
    code: str       # shown on the 3 code tiles
    city: str       # shown as the destination / city name
    lat: float
    lon: float
    elev_ft: int


# Airports around Ottawa. Add more here (code, name, lat, lon, elevation in ft).
AIRPORTS = [
    LocalAirport("YOW", "Ottawa", 45.3225, -75.6692, 374),
    LocalAirport("YRO", "Rockcliffe", 45.4603, -75.6461, 188),
    LocalAirport("YND", "Gatineau", 45.5217, -75.5636, 211),
    LocalAirport("YRP", "Carp", 45.3192, -76.0222, 382),
    LocalAirport("NP3", "Arnprior", 45.4136, -76.3658, 358),
    LocalAirport("YSH", "Smiths Falls", 44.9458, -75.9406, 416),
    LocalAirport("NR6", "Carleton Place", 45.1039, -76.1236, 450),
]

NEAR_NM = 3.0          # "at" an airport
LOW_FT = 1500          # above the field
CLIMB_FPM = 200
DESCENT_FPM = -300
FORGET_S = 6 * 3600


def nearest(lat: float, lon: float, airports=AIRPORTS) -> tuple[LocalAirport, float]:
    best = min(airports, key=lambda ap: geo.distance_nm(lat, lon, ap.lat, ap.lon))
    return best, geo.distance_nm(lat, lon, best.lat, best.lon)


def _bearing(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def _ahead(a, ap: LocalAirport, within: float = 60) -> bool:
    if a.track is None:
        return False
    diff = abs((_bearing(a.lat, a.lon, ap.lat, ap.lon) - a.track + 180) % 360 - 180)
    return diff <= within


class LocalTracker:
    def __init__(self):
        self.origin: dict[str, tuple[LocalAirport, float]] = {}

    def observe(self, planes, now: float | None = None) -> None:
        """Call with every plane the feed returned (wider area, ground traffic included)."""
        now = now or time.time()
        for a in planes:
            ap, d = nearest(a.lat, a.lon)
            if d > NEAR_NM:
                continue
            low = a.on_ground or (a.alt_ft is not None and a.alt_ft < ap.elev_ft + LOW_FT)
            if low and (a.on_ground or (a.vrate or 0) >= CLIMB_FPM):
                self.origin[a.hex] = (ap, now)
        for h in [h for h, (_, t) in self.origin.items() if now - t > FORGET_S]:
            del self.origin[h]

    def origin_of(self, a) -> LocalAirport | None:
        hit = self.origin.get(a.hex)
        return hit[0] if hit else None

    def destination_of(self, a) -> LocalAirport:
        org = self.origin_of(a)
        ranked = sorted(AIRPORTS, key=lambda ap: geo.distance_nm(a.lat, a.lon, ap.lat, ap.lon))
        vr = a.vrate or 0
        if vr <= DESCENT_FPM or (org and ranked[0] == org and vr >= CLIMB_FPM):
            # descending: the nearest airport ahead; just took off: not the one it left
            for ap in ranked:
                if _ahead(a, ap) and not (vr >= CLIMB_FPM and ap == org):
                    return ap
        return ranked[0]
