"""Settings: settings.toml in the project folder, falling back to settings.example.toml."""
from __future__ import annotations

import pathlib
try:
    import tomllib
except ImportError:  # Python < 3.11
    import tomli as tomllib
from dataclasses import dataclass, field

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE_DIR = pathlib.Path.home() / ".overhead"


def _hhmm(text: str) -> int:
    h, m = text.split(":")
    return int(h) * 60 + int(m)


@dataclass
class Settings:
    name: str = "Kanata"
    lat: float = 45.32
    lon: float = -75.91
    radius_nm: float = 15
    station: str = "CYOW"
    orientation: str = "landscape"
    theme: str = "dark"
    portrait_rotation: int = 90
    night_start: int = 23 * 60
    night_end: int = 6 * 60
    night_brightness: float = 0.25
    evening_brightness: float = 0.70   # after sunset until sunrise (outside night mode); 1.0 turns it off
    sunset_fade_minutes: float = 30
    clock_after_minutes: float = 15
    min_overhead_seconds: float = 20
    table_refresh_seconds: float = 60
    emergency_squawks: list[str] = field(default_factory=lambda: ["7700", "7600"])
    medevac_prefixes: list[str] = field(default_factory=lambda: ["ORNGE"])
    feed_primary: str = ""
    feed_backup: str = ""
    feed_routes: str = ""
    feed_routeset: str = "https://api.adsb.lol/api/0/routeset"
    feed_metar: str = ""
    poll_seconds: float = 15
    flightaware_key: str = ""
    flightaware_monthly_cap: int = 900


def load(path: pathlib.Path | None = None) -> Settings:
    path = path or (ROOT / "settings.toml")
    if not path.exists():
        path = ROOT / "settings.example.toml"
    raw = tomllib.loads(path.read_text())
    loc, wx, disp = raw.get("location", {}), raw.get("weather", {}), raw.get("display", {})
    beh, feeds = raw.get("behaviour", {}), raw.get("feeds", {})
    s = Settings()
    s.name = loc.get("name", s.name)
    s.lat = float(loc.get("latitude", s.lat))
    s.lon = float(loc.get("longitude", s.lon))
    s.radius_nm = float(loc.get("radius_nm", s.radius_nm))
    s.station = wx.get("station", s.station)
    s.orientation = disp.get("orientation", s.orientation)
    s.theme = str(disp.get("theme", s.theme)).lower()
    s.portrait_rotation = int(disp.get("portrait_rotation", s.portrait_rotation))
    s.night_start = _hhmm(disp.get("night_start", "23:00"))
    s.night_end = _hhmm(disp.get("night_end", "06:00"))
    s.night_brightness = float(disp.get("night_brightness", s.night_brightness))
    s.evening_brightness = float(disp.get("evening_brightness", s.evening_brightness))
    s.sunset_fade_minutes = float(disp.get("sunset_fade_minutes", s.sunset_fade_minutes))
    s.clock_after_minutes = float(disp.get("clock_after_minutes", s.clock_after_minutes))
    s.min_overhead_seconds = float(beh.get("min_overhead_seconds", s.min_overhead_seconds))
    s.table_refresh_seconds = float(beh.get("table_refresh_seconds", s.table_refresh_seconds))
    s.emergency_squawks = [str(x) for x in beh.get("emergency_squawks", s.emergency_squawks)]
    s.medevac_prefixes = [str(x).upper() for x in beh.get("medevac_prefixes", s.medevac_prefixes)]
    s.feed_primary = feeds.get("primary", "")
    s.feed_backup = feeds.get("backup", "")
    s.feed_routes = feeds.get("routes", "")
    s.feed_routeset = feeds.get("routeset", s.feed_routeset)
    s.feed_metar = feeds.get("metar", "")
    s.poll_seconds = float(feeds.get("poll_seconds", s.poll_seconds))
    fa = raw.get("flightaware", {})
    s.flightaware_key = str(fa.get("key", ""))
    s.flightaware_monthly_cap = int(fa.get("monthly_cap", s.flightaware_monthly_cap))
    return s
