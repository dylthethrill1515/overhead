"""Small geography helpers: distances and sunset time."""
from __future__ import annotations

import datetime as dt
import math

EARTH_NM = 3440.065


def distance_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_NM * math.asin(min(1.0, math.sqrt(a)))


def on_route(origin: tuple[float, float], dest: tuple[float, float], here: tuple[float, float],
             slack_nm: float = 150, frac: float = 0.3) -> bool:
    """True if a plane at `here` could plausibly be flying origin -> dest (small detour from the direct path).
    Route databases match by callsign and are sometimes stale or wrong, e.g. a flight number reused elsewhere."""
    direct = distance_nm(*origin, *dest)
    detour = distance_nm(*origin, *here) + distance_nm(*here, *dest) - direct
    return detour <= max(slack_nm, frac * direct)


def bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compass direction from point 1 to point 2, degrees (0 = north, 90 = east)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def progress(origin: tuple[float, float], dest: tuple[float, float], here: tuple[float, float]) -> float:
    """How far along the route the plane is, 0..1 (by distance flown vs distance left)."""
    flown = distance_nm(*origin, *here)
    left = distance_nm(*here, *dest)
    total = flown + left
    return 0.0 if total <= 0 else max(0.0, min(1.0, flown / total))


def sunset(lat: float, lon: float, day: dt.date, tz: dt.tzinfo) -> dt.datetime | None:
    """Sunset time (NOAA approximation), in the given time zone."""
    n = day.timetuple().tm_yday
    lng_hour = lon / 15
    t = n + ((18 - lng_hour) / 24)
    m = (0.9856 * t) - 3.289
    sun_l = (m + 1.916 * math.sin(math.radians(m)) + 0.020 * math.sin(math.radians(2 * m)) + 282.634) % 360
    ra = math.degrees(math.atan(0.91764 * math.tan(math.radians(sun_l)))) % 360
    ra = (ra + (math.floor(sun_l / 90) * 90 - math.floor(ra / 90) * 90)) / 15
    sin_dec = 0.39782 * math.sin(math.radians(sun_l))
    cos_dec = math.cos(math.asin(sin_dec))
    cos_h = (math.cos(math.radians(90.833)) - sin_dec * math.sin(math.radians(lat))) / (cos_dec * math.cos(math.radians(lat)))
    if not -1 <= cos_h <= 1:
        return None
    h = math.degrees(math.acos(cos_h)) / 15
    ut = (h + ra - (0.06571 * t) - 6.622 - lng_hour) % 24
    base = dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc)
    return (base + dt.timedelta(hours=ut)).astimezone(tz)
