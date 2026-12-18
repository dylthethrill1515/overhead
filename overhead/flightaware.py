"""FlightAware AeroAPI as a last resort for airline and charter destinations (optional, capped).

Only used when settings.toml has a key:
    [flightaware]
    key = "…"
    monthly_cap = 900
Each lookup costs US$0.005; FlightAware gives US$5 free a month (1,000 lookups), so the cap keeps it free.
- only callsigns that look like an airline/charter flight (3 letters + number, e.g. RPA3529, HRT878)
- only when no free source knows the destination
- each callsign at most once a day, at most one lookup per feed update
- at the cap, it stops until the 1st of next month
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import re
import time

import requests

from . import config, where as W
from .sources import HEADERS

log = logging.getLogger("overhead")

URL = "https://aeroapi.flightaware.com/aeroapi/flights/{ident}"
AIRLINE = re.compile(r"^[A-Z]{3}\d{1,4}[A-Z]{0,2}$")
# Military and government callsigns: FlightAware never has their routes, so don't spend lookups on them.
NO_ROUTES = {"CFC", "CAF", "RCH", "CNV", "PAT", "SAM", "RRR", "ASY", "GAF", "IAM", "FAF", "BAF", "NAF", "CTM"}
SHOWN = 4   # only the planes the board shows: the one overhead and the nearest few in the table


def _iso(t: str | None) -> float | None:
    if not t:
        return None
    try:
        return dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _airport(ap: dict | None) -> tuple[str, str]:
    ap = ap or {}
    code = ap.get("code_iata") or ap.get("code_lid") or ap.get("code_icao") or ap.get("code") or "---"
    return str(code).upper()[:3], ap.get("city") or ap.get("name") or ""


class FlightAware:
    def __init__(self, s: config.Settings):
        self.key = (s.flightaware_key or "").strip()
        self.cap = int(s.flightaware_monthly_cap)
        self.path = config.STATE_DIR / "flightaware.json"
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.pause_until = 0.0
        try:
            self.state = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.state = {}
        self.state.setdefault("month", "")
        self.state.setdefault("used", 0)
        self.state.setdefault("cache", {})

    @property
    def enabled(self) -> bool:
        return bool(self.key)

    def _month(self) -> None:
        m = dt.date.today().strftime("%Y-%m")
        if self.state["month"] != m:
            self.state["month"], self.state["used"] = m, 0

    # -- reading (never waits on the network) ---------------------------------------
    def get(self, callsign: str) -> dict | None:
        e = self.state["cache"].get(callsign)
        if not e or not e.get("rec") or time.time() > e.get("until", 0):
            return None
        rec = dict(e["rec"])
        off, on = rec.get("off"), rec.get("on")

        def progress(now: float) -> float:
            if off and on and on > off:
                return min(0.95, max(0.05, (now - off) / (on - off)))
            return 0.5
        rec["progress"] = progress
        return rec

    def fill_types(self, planes, types=None) -> None:
        """Give planes with no aircraft type the one FlightAware reported for their flight (no extra lookups).
        `types` (the TypeLookup) remembers it by aircraft, so later sightings have it too."""
        cache = self.state.get("cache", {})
        for a in planes:
            if a.type_code or not a.callsign:
                continue
            t = (cache.get(a.callsign.strip().upper()) or {}).get("type")
            if t:
                a.type_code = t
                if types is not None and a.hex:
                    types.remember(a.hex, t)

    # -- asking (from the background thread) ----------------------------------------
    def lookup_many(self, planes, routes, local) -> None:
        if not self.enabled or time.time() < self.pause_until:
            return
        self._month()
        if self.state["used"] >= self.cap:
            return
        today = dt.date.today().isoformat()
        for a in sorted(planes, key=lambda p: p.dist_nm)[:SHOWN]:
            cs = (a.callsign or "").strip().upper()
            if not AIRLINE.match(cs) or cs[:3] in NO_ROUTES:
                continue
            e = self.state["cache"].get(cs)
            if e and e.get("day") == today:
                continue                                    # asked today already
            if W.known_without_flightaware(a, routes, local):
                continue
            if not routes.answered(cs):
                continue                                    # the free services haven't answered yet
            # Here the free services either don't know the flight, or gave a route the plane isn't on
            # (common for regional flights that fly several legs under one number): ask FlightAware.
            self._ask(cs, today)
            return                                          # one per update: well under the rate limit

    def _ask(self, cs: str, today: str) -> None:
        now = time.time()
        try:
            r = self.session.get(URL.format(ident=cs), headers={"x-apikey": self.key},
                                 params={"max_pages": 1}, timeout=8)
        except Exception as e:
            log.warning("flightaware %s failed: %s", cs, e)
            self.pause_until = now + 120
            return
        if r.status_code == 429:
            log.warning("flightaware: too many requests; resting 5 min")
            self.pause_until = now + 300
            return
        self.state["used"] += 1                               # billed for every answer except 429
        if r.status_code in (401, 403):
            log.warning("flightaware: the API key was refused (HTTP %s); check settings.toml", r.status_code)
            self.pause_until = now + 3600
        rec, actype = None, ""
        if r.status_code == 200:
            try:
                flights = r.json().get("flights") or []
            except ValueError:
                flights = []
            live = [f for f in flights if f.get("actual_off") and not f.get("actual_on")]
            pick = live[0] if live else (flights[0] if flights else None)
            if pick:
                actype = str(pick.get("aircraft_type") or "").strip().upper()   # e.g. "E75L"; free with the answer
            if live:
                f = live[0]
                (oc, ocity), (dc, dcity) = _airport(f.get("origin")), _airport(f.get("destination"))
                if dc != "---":
                    rec = {"org_code": oc, "org_city": ocity, "dst_code": dc, "dst_city": dcity,
                           "off": _iso(f.get("actual_off")),
                           "on": _iso(f.get("estimated_on") or f.get("scheduled_on"))}
        until = (rec["on"] + 1800) if rec and rec.get("on") else now + 6 * 3600
        self.state["cache"][cs] = {"day": today, "rec": rec, "until": until, "type": actype}
        log.info("flightaware %s → %s (%d/%d this month)", cs, rec["dst_code"] if rec else "no route",
                 self.state["used"], self.cap)
        self._prune(now)
        self._save()

    def _prune(self, now: float) -> None:
        c = self.state["cache"]
        for k in [k for k, v in c.items() if now - v.get("until", 0) > 2 * 86400]:
            del c[k]

    def _save(self) -> None:
        try:
            config.STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state))
            tmp.replace(self.path)
        except OSError as e:
            log.warning("could not save flightaware state: %s", e)
