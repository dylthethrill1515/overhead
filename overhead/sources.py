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
    on_ground: bool = False
    vrate: int = 0                 # feet per minute, + climbing
    track: float | None = None     # degrees
    category: str = ""             # ADS-B emitter category ("A7" = helicopter)
    desc: str = ""                 # type description from the feed, e.g. "BEECH 23 SUNDOWNER"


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


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _float(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class FlightFeed:
    """Polls the aircraft feed; falls back to the backup when the primary fails."""

    WATCH_NM = 40   # watched area (wider than the display radius, to see local take-offs)

    def __init__(self, s: config.Settings):
        self.s = s
        self.last_ok = 0.0
        self.all: list[Aircraft] = []    # wider area incl. ground traffic (for local-flight origins)
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.pause_until: dict[str, float] = {}
        self.strikes: dict[str, int] = {}

    def fetch(self) -> list[Aircraft] | None:
        now = time.time()
        for url in (self.s.feed_primary, self.s.feed_backup):
            if not url or now < self.pause_until.get(url, 0):
                continue
            host = url.split("/")[2]
            try:
                dist = int(max(self.s.radius_nm, self.WATCH_NM))
                r = self.session.get(url.format(lat=self.s.lat, lon=self.s.lon, dist=dist), timeout=8)
                if r.status_code == 429:   # "too many requests": rest this feed, use the other meanwhile
                    self._back_off(url, host, r.headers.get("Retry-After"))
                    continue
                r.raise_for_status()
                data = r.json()
                rows = data.get("ac") or data.get("aircraft") or []
                if self.strikes.pop(url, 0):
                    log.info("feed %s is answering again", host)
                self.last_ok = time.time()
                self.all = [a for a in (self._parse(x) for x in rows) if a]
                return [a for a in self.all if not a.on_ground and a.dist_nm <= self.s.radius_nm]
            except Exception as e:  # network or format problem: try the next feed
                log.warning("feed %s failed: %s", host, e)
        return None

    def _back_off(self, url: str, host: str, retry_after: str | None) -> None:
        """Wait 1, 2, 4 … up to 15 minutes before asking a rate-limited feed again."""
        n = self.strikes[url] = self.strikes.get(url, 0) + 1
        wait = min(60 * 2 ** (n - 1), 900)
        try:
            wait = max(wait, min(float(retry_after), 900))
        except (TypeError, ValueError):
            pass
        self.pause_until[url] = time.time() + wait
        log.warning("feed %s says too many requests; resting it %d min (using the other feed)", host, round(wait / 60))

    def _parse(self, x: dict) -> Aircraft | None:
        if x.get("lat") is None or x.get("lon") is None:
            return None
        alt = x.get("alt_baro", x.get("alt_geom"))
        on_ground = alt == "ground"
        if on_ground:
            alt = 0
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
            on_ground=on_ground,
            vrate=_int(x.get("baro_rate", x.get("geom_rate"))),
            track=_float(x.get("track", x.get("true_heading"))),
            category=str(x.get("category") or ""),
            desc=str(x.get("desc") or "").strip(),
        )
        a.dist_nm = geo.distance_nm(self.s.lat, self.s.lon, a.lat, a.lon)
        return a if a.dist_nm <= max(self.s.radius_nm, self.WATCH_NM) else None


class RouteCache:
    """Origin/destination per callsign, cached on disk (few memory-card writes).

    1. adsb.lol routeset (batched, sends each plane's position so it can judge plausibility)
    2. adsbdb, per callsign, for anything adsb.lol didn't answer
    "No route" is only remembered when a service actually says the callsign is unknown;
    timeouts, rate limits and server errors are simply retried a couple of minutes later.
    """

    VERSION = 2
    TTL_OK = 12 * 3600      # a found route
    TTL_MULTI = 3600        # a multi-leg route (the leg was chosen from the plane's position)
    TTL_NONE = 3 * 3600     # both services said "unknown"
    KEEP = 7 * 86400        # a route once found is remembered a week (flights repeat daily)
    RETRY = 120             # wait after a failed request
    BATCH = 50

    def __init__(self, s: config.Settings):
        self.s = s
        self.path = config.STATE_DIR / "routes.json"
        self.cache: dict[str, dict] = {}
        self.retry_at: dict[str, float] = {}
        self.routeset_pause = 0.0
        self.dirty = False
        try:
            raw = json.loads(self.path.read_text())
            # drop entries written by older versions (they cached "no route" for a day after any error)
            self.cache = {k: v for k, v in raw.items() if isinstance(v, dict) and v.get("v") == self.VERSION}
        except Exception:
            self.cache = {}
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    # -- reading (never waits on the network) ---------------------------------------
    def get(self, callsign: str) -> Route | None:
        """The route on file, or the one this callsign flew in the past week (the board checks it fits)."""
        hit = self.cache.get(callsign)
        if not hit:
            return None
        return self._route(hit.get("r") or (hit.get("last") if time.time() - hit.get("last_t", 0) < self.KEEP
                                            else None))

    def answered(self, callsign: str) -> bool:
        """The free services have answered for this flight (known or not), and the answer is still fresh."""
        return self._fresh(callsign, time.time())

    def said_unknown(self, callsign: str) -> bool:
        """Both free services have answered and neither knows this flight."""
        hit = self.cache.get(callsign)
        return bool(hit) and hit.get("r") is None and self._fresh(callsign, time.time())

    def _fresh(self, callsign: str, now: float) -> bool:
        hit = self.cache.get(callsign)
        return bool(hit) and now - hit.get("t", 0) < hit.get("ttl", self.TTL_OK)

    def _store(self, callsign: str, rec: dict | None, ttl: float, now: float) -> None:
        old = self.cache.get(callsign) or {}
        e = {"v": self.VERSION, "t": now, "ttl": ttl, "r": rec}
        if rec:
            e["last"], e["last_t"] = rec, now
        elif old.get("r") or old.get("last"):        # keep what it flew before, for a week
            e["last"] = old.get("r") or old.get("last")
            e["last_t"] = old.get("t", now) if old.get("r") else old.get("last_t", now)
        self.cache[callsign] = e
        self.retry_at.pop(callsign, None)
        self.dirty = True

    # -- fetching (background data thread) --------------------------------------------
    def lookup_many(self, planes: list[Aircraft]) -> None:
        now = time.time()
        need: dict[str, Aircraft] = {}
        for a in planes:
            cs = a.callsign
            if cs and cs not in need and not self._fresh(cs, now) and now >= self.retry_at.get(cs, 0):
                need[cs] = a
        if not need:
            return
        answered = self._routeset(list(need.values()), now)
        for cs, a in need.items():
            if cs in answered:
                continue
            rec, definitive = self._adsbdb(cs)
            if rec:
                self._store(cs, rec, self.TTL_OK, now)
            elif definitive:
                self._store(cs, None, self.TTL_NONE, now)
            else:
                self.retry_at[cs] = now + self.RETRY

    def lookup(self, callsign: str) -> Route | None:   # kept for compatibility
        return self.get(callsign)

    def _routeset(self, planes: list[Aircraft], now: float) -> set[str]:
        """Ask adsb.lol for many callsigns at once. Returns the callsigns it gave a usable route for."""
        url = self.s.feed_routeset
        if not url or now < self.routeset_pause:
            return set()
        got: set[str] = set()
        for i in range(0, len(planes), self.BATCH):
            chunk = planes[i:i + self.BATCH]
            body = {"planes": [{"callsign": a.callsign, "lat": round(a.lat, 4), "lng": round(a.lon, 4)} for a in chunk]}
            try:
                r = self.session.post(url, json=body, timeout=8)
                if r.status_code == 429:
                    log.warning("routeset says too many requests; resting it 10 min")
                    self.routeset_pause = now + 600
                    return got
                if r.status_code not in (200, 201):
                    raise RuntimeError(f"HTTP {r.status_code}")
                items = r.json() if r.content else []
            except Exception as e:
                log.warning("routeset failed: %s", e)
                self.routeset_pause = now + self.RETRY
                return got
            pos = {a.callsign: (a.lat, a.lon) for a in chunk}
            for item in items if isinstance(items, list) else []:
                cs = str(item.get("callsign") or "").strip().upper()
                if cs not in pos:
                    continue
                plausible = item.get("plausible")
                if plausible is not None and not plausible:
                    continue          # adsb.lol itself doubts it: let adsbdb try
                rec, legs = self._pick_leg(item.get("_airports") or [], pos[cs])
                if rec:
                    self._store(cs, rec, self.TTL_OK if legs == 1 else self.TTL_MULTI, now)
                    got.add(cs)
        return got

    @staticmethod
    def _pick_leg(airports: list, here: tuple[float, float]) -> tuple[dict | None, int]:
        aps = []
        for ap in airports:
            try:
                lat, lon = float(ap.get("lat")), float(ap.get("lon"))
            except (TypeError, ValueError):
                continue
            aps.append({"iata": ap.get("iata") or str(ap.get("icao") or "")[1:],
                        "city": ap.get("location") or ap.get("name") or "", "lat": lat, "lon": lon})
        if len(aps) < 2:
            return None, 0
        legs = list(zip(aps, aps[1:]))

        def detour(leg):
            o, d = leg
            return (geo.distance_nm(o["lat"], o["lon"], *here) + geo.distance_nm(*here, d["lat"], d["lon"])
                    - geo.distance_nm(o["lat"], o["lon"], d["lat"], d["lon"]))
        o, d = min(legs, key=detour)
        return {"origin": o, "destination": d}, len(legs)

    def _adsbdb(self, callsign: str) -> tuple[dict | None, bool]:
        """(route or None, definitive). definitive = the service really said "unknown callsign"."""
        if not self.s.feed_routes:
            return None, False
        try:
            r = self.session.get(self.s.feed_routes.format(callsign=callsign), timeout=6)
        except Exception as e:
            log.warning("route lookup %s failed: %s", callsign, e)
            return None, False
        if r.status_code == 404:
            return None, True
        if r.status_code != 200:
            log.warning("route lookup %s: HTTP %s", callsign, r.status_code)
            return None, False
        try:
            fr = (r.json().get("response") or {}).get("flightroute")
        except Exception:
            return None, False
        if fr and fr.get("origin") and fr.get("destination"):
            rec = {k: self._airport(fr[k]) for k in ("origin", "destination")}
            if rec["origin"]["lat"] or rec["origin"]["lon"]:
                return rec, True
        return None, True

    @staticmethod
    def _airport(a: dict) -> dict:
        return {"iata": a.get("iata_code") or str(a.get("icao_code") or "")[1:],
                "city": a.get("municipality") or a.get("name") or "",
                "lat": float(a.get("latitude") or 0.0), "lon": float(a.get("longitude") or 0.0)}

    @staticmethod
    def _route(rec: dict | None) -> Route | None:
        if not rec:
            return None
        return Route(Airport(**rec["origin"]), Airport(**rec["destination"]))

    def save(self) -> None:
        if not self.dirty:
            return
        now = time.time()
        self.cache = {k: v for k, v in self.cache.items()
                      if now - v.get("t", 0) < v.get("ttl", self.TTL_OK) or now - v.get("last_t", 0) < self.KEEP}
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
