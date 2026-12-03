"""Where is this plane going? One answer for the board, the table and today's tally.

Tried in order, first answer wins:
1. its filed route (adsb.lol / adsbdb), if the plane is actually somewhere along it
2. FlightAware, for airline and charter flights the free services don't know (capped, optional)
3. a small local plane (below 8,000 ft): where it took off and the nearest airport ahead
4. an airliner descending towards Ottawa or Gatineau: it's landing there
5. otherwise its direction: Northbound / Eastbound / Southbound / Westbound
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from . import geo
from .local import AIRPORTS, _ahead

LOCAL_BELOW_FT = 8000
ARRIVALS = [ap for ap in AIRPORTS if ap.code in ("YOW", "YND")]   # airports airliners land at
ARRIVAL_NM, ARRIVAL_BELOW_FT, ARRIVAL_FPM = 50, 15000, -500


@dataclass
class Where:
    route: tuple | None   # (origin code, origin city, destination code, destination city, progress 0–1)
    dest_city: str        # destination tiles and the table's TO column
    dest_code: str        # for today's tally; "" when only the direction is known
    note: str = ""        # shown on the route line when there is no route


def _unknown_origin(a, local):
    """The airport we saw it leave, else the board's stand-in for "unknown": OTT / Local."""
    org = local.origin_of(a) if local else None
    return (org.code, org.city) if org else ("OTT", "Local")


def _compass(track: float) -> tuple[str, str]:
    i = int(((track % 360) + 45) // 90) % 4
    return [("NB", "Northbound"), ("EB", "Eastbound"), ("SB", "Southbound"), ("WB", "Westbound")][i]


def arrival(a):
    """An airliner descending towards Ottawa or Gatineau: the airport it's landing at, else None."""
    if (a.vrate or 0) > ARRIVAL_FPM or a.alt_ft is None or a.alt_ft >= ARRIVAL_BELOW_FT:
        return None
    for ap in ARRIVALS:
        if geo.distance_nm(a.lat, a.lon, ap.lat, ap.lon) <= ARRIVAL_NM and _ahead(a, ap, within=35):
            return ap
    return None


def filed(a, routes):
    """The filed route, but only if this plane is actually somewhere along it."""
    r = routes.get(a.callsign) if a.callsign else None
    if r and not geo.on_route((r.origin.lat, r.origin.lon), (r.destination.lat, r.destination.lon), (a.lat, a.lon)):
        return None
    return r


def known_without_flightaware(a, routes, local) -> bool:
    """True when steps 1, 3 or 4 already give a real destination (so FlightAware isn't needed)."""
    if filed(a, routes):
        return True
    if local is not None and (a.alt_ft is None or a.alt_ft < LOCAL_BELOW_FT):
        return True
    return arrival(a) is not None


def where(a, routes, local=None, fa=None, now: float | None = None) -> Where:
    now = now or time.time()
    r = filed(a, routes)
    if r:
        p = geo.progress((r.origin.lat, r.origin.lon), (r.destination.lat, r.destination.lon), (a.lat, a.lon))
        return Where((r.origin.iata, r.origin.city, r.destination.iata, r.destination.city, p),
                     r.destination.city, r.destination.iata)

    f = fa.get(a.callsign) if fa is not None and a.callsign else None
    if f:
        return Where((f["org_code"], f["org_city"], f["dst_code"], f["dst_city"], f["progress"](now)),
                     f["dst_city"], f["dst_code"])

    if local is not None and (a.alt_ft is None or a.alt_ft < LOCAL_BELOW_FT):
        org, dst = local.origin_of(a), local.destination_of(a)
        if org and org != dst:
            p = geo.progress((org.lat, org.lon), (dst.lat, dst.lon), (a.lat, a.lon))
            return Where((org.code, org.city, dst.code, dst.city, p), dst.city, dst.code)
        oc, ocity = (org.code, org.city) if org else ("OTT", "Local")
        return Where((oc, ocity, dst.code, dst.city, 0.5), dst.city, dst.code)

    ap = arrival(a)
    if ap:
        oc, ocity = _unknown_origin(a, local)
        return Where((oc, ocity, ap.code, ap.city, 0.85), ap.city, ap.code)

    if a.track is not None:
        code, word = _compass(a.track)
        oc, ocity = _unknown_origin(a, local)
        return Where((oc, ocity, code, word, 0.5), word, "")

    return Where(None, "Unknown", "", "Route not published")
