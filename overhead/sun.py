"""Sunrise and sunset for the board's location (worked out locally, no internet), and the evening dimming.

Accurate to a minute or two, which is plenty for dimming a screen.
"""
from __future__ import annotations

import datetime as dt
import math


def sun_times(day: dt.date, lat: float, lon: float, tz: dt.tzinfo) -> tuple[dt.datetime, dt.datetime] | None:
    """(sunrise, sunset) on `day` as local times, or None where the sun doesn't rise or set (polar day/night)."""
    doy = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (doy - 1)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)
    x = math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)
    if not -1 <= x <= 1:
        return None
    ha = math.degrees(math.acos(x))
    midnight = dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc)
    rise = midnight + dt.timedelta(minutes=720 - 4 * (lon + ha) - eqtime)
    sset = midnight + dt.timedelta(minutes=720 - 4 * (lon - ha) - eqtime)
    return rise.astimezone(tz), sset.astimezone(tz)


def daylight_level(local: dt.datetime, lat: float, lon: float, evening: float, fade_min: float) -> float:
    """1.0 in daylight; fades down to `evening` over `fade_min` minutes after sunset,
    stays there until sunrise, then fades back up over `fade_min` minutes. Rounded to 0.05 steps
    so the screen redraws only a few times during a fade."""
    if evening >= 1.0:
        return 1.0
    if local.tzinfo is None:
        local = local.astimezone()
    times = sun_times(local.date(), lat, lon, local.tzinfo)
    if times is None:
        return 1.0
    rise, sset = times
    fade = max(1.0, fade_min) * 60
    if local >= sset:
        f = min(1.0, (local - sset).total_seconds() / fade)          # 0 at sunset → 1 when fully dimmed
    elif local >= rise:
        f = 1.0 - min(1.0, (local - rise).total_seconds() / fade)    # 1 at sunrise → 0 when fully bright
    else:
        f = 1.0                                                      # before sunrise
    level = 1.0 - f * (1.0 - evening)
    return round(level * 20) / 20
