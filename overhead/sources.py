"""Live data: aircraft near home, flight routes and the airport weather report."""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field

import requests

from . import config, geo, names

log = logging.getLogger("overhead.sources")
HEADERS = {"User-Agent": "overhead-board/1.0 (personal split-flap display)"}


@dataclass
class Aircraft:
    hex: str
    callsign: str
    registration: str
    type_code: str
    lat: float
    lon: float
    alt_ft: int | None
    squawk: str
    military: bool
    emergency: str
    dist_nm: float = 0.0


@dataclass
class Airport:
    iata: str
    city: str
    lat: float
    lon: float


@dataclass
class Route:
    origin: Airport
    destination: Airport


@dataclass
class Weather:
    temp_c: float | None = None
    wind: str = "---"
    wind_kt: float = 0
    vis_sm: float | None = None
    ceiling_ft: int | None = None
    altim_inhg: float | None = None
    observed: float = 0.0


class FlightFeed:
    """Polls the aircraft feed; falls back to the backup when the primary fails."""

    def __init__(self, s: config.Settings):
        self.s = s
        self.last_ok = 0.0
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def fetch(self) -> list[Aircraft] | None:
        for url in (self.s.feed_primary, self.s.feed_backup):
            if not url:
                continue
            try:
                r = self.session.get(url.format(lat=self.s.lat, lon=self.s.lon, dist=int(self.s.radius_nm)), timeout=8)
                r.raise_for_status()
                data = r.json()
                rows = data.get("ac") or data.get("aircraft") or []
                self.last_ok = time.time()
                return [a for a in (self._parse(x) for x in rows) if a]
            except Exception as e:  # network or format problem: try the next feed
                log.warning("feed %s failed: %s", url.split("/")[2], e)
        return None

    def _parse(self, x: dict) -> Aircraft | None:
        if x.get("lat") is None or x.get("lon") is None:
            return None
        alt = x.get("alt_baro", x.get("alt_geom"))
        if alt == "ground":
            return None
        try:
            alt = int(alt) if alt is not None else None
        except (TypeError, ValueError):
            alt = None
        a = Aircraft(
            hex=str(x.get("hex", "")).lower(),
            callsign=str(x.get("flight") or "").strip().upper(),
            registration=str(x.get("r") or "").upper(),
            type_code=str(x.get("t") or "").upper(),
            lat=float(x["lat"]), lon=float(x["lon"]), alt_ft=alt,
            squawk=str(x.get("squawk") or ""),
            military=bool(int(x.get("dbFlags") or 0) & 1),
            emergency=str(x.get("emergency") or "none"),
        )
        a.dist_nm = geo.distance_nm(self.s.lat, self.s.lon, a.lat, a.lon)
        return a if a.dist_nm <= self.s.radius_nm else None


class RouteCache:
    """Origin/destination per callsign, cached on disk for a day (few writes)."""

    TTL = 24 * 3600

    def __init__(self, s: config.Settings):
        self.s = s
        self.path = config.STATE_DIR / "routes.json"
        self.cache: dict[str, dict] = {}
        self.dirty = False
        try:
            self.cache = json.loads(self.path.read_text())
        except Exception:
            self.cache = {}
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def get(self, callsign: str) -> Route | None:
        """Cached answer only (never waits on the network)."""
        hit = self.cache.get(callsign)
        return self._route(hit.get("r")) if hit else None

    def lookup(self, callsign: str) -> Route | None:
        """Fetch if not cached (used by the background data thread)."""
        if not callsign or not self.s.feed_routes:
            return None
        hit = self.cache.get(callsign)
        if hit and time.time() - hit.get("t", 0) < self.TTL:
            return self._route(hit.get("r"))
        try:
            r = self.session.get(self.s.feed_routes.format(callsign=callsign), timeout=6)
            fr = r.json().get("response", {}) if r.status_code == 200 else {}
            fr = fr.get("flightroute") if isinstance(fr, dict) else None
            rec = None
            if fr and fr.get("origin") and fr.get("destination"):
                rec = {k: self._airport(fr[k]) for k in ("origin", "destination")}
            self.cache[callsign] = {"t": time.time(), "r": rec}
            self.dirty = True
            return self._route(rec)
        except Exception as e:
            log.warning("route lookup %s failed: %s", callsign, e)
            return None

    @staticmethod
    def _airport(a: dict) -> dict:
        return {"iata": a.get("iata_code") or a.get("icao_code", "")[1:], "city": a.get("municipality") or a.get("name", ""),
                "lat": a.get("latitude", 0.0), "lon": a.get("longitude", 0.0)}

    @staticmethod
    def _route(rec: dict | None) -> Route | None:
        if not rec:
            return None
        return Route(Airport(**rec["origin"]), Airport(**rec["destination"]))

    def save(self) -> None:
        if not self.dirty:
            return
        cutoff = time.time() - self.TTL
        self.cache = {k: v for k, v in self.cache.items() if v.get("t", 0) > cutoff}
        config.STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.cache))
        self.dirty = False


class WeatherFeed:
    def __init__(self, s: config.Settings):
        self.s = s
        self.last: Weather = Weather()

    def fetch(self) -> Weather:
        try:
            r = requests.get(self.s.feed_metar.format(station=self.s.station), headers=HEADERS, timeout=8)
            m = r.json()[0]
            w = Weather(observed=time.time())
            w.temp_c = m.get("temp")
            gust = m.get("wgst")
            w.wind_kt = max(float(m.get("wspd") or 0), float(gust or 0))
            w.wind = names.wind_text(m.get("wdir"), m.get("wspd"), gust)
            vis = str(m.get("visib", "")).replace("+", "")
            w.vis_sm = float(vis) if vis.replace(".", "", 1).isdigit() else None
            bases = [c.get("base") for c in (m.get("clouds") or []) if c.get("cover") in ("BKN", "OVC", "OVX") and c.get("base")]
            w.ceiling_ft = min(bases) if bases else None
            alt = m.get("altim")
            w.altim_inhg = round(alt / 33.8639, 2) if alt else None
            self.last = w
        except Exception as e:
            log.warning("weather failed: %s", e)
        return self.last
