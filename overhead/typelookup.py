"""Fills in the aircraft type when the flight feed doesn't send one.

Asks adsbdb (free) once per aircraft, by its transponder ID (hex), and remembers the answer in
~/.overhead/types.json — an aircraft's type never changes, so each plane is only looked up once.
"Not in their database" is remembered for a day; a network problem is retried after 10 minutes.
"""
from __future__ import annotations

import json
import logging
import time

import requests

from . import config
from .sources import HEADERS

log = logging.getLogger("overhead")

URL = "https://api.adsbdb.com/v0/aircraft/{hex}"
PER_CYCLE = 3            # lookups per feed update, so a busy sky can't flood the service
RETRY_UNKNOWN = 86400    # "not in their database": ask again tomorrow
RETRY_ERROR = 600        # network problem: ask again in 10 minutes
MAX_ENTRIES = 5000


class TypeLookup:
    def __init__(self):
        self.path = config.STATE_DIR / "types.json"
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.pause_until = 0.0
        self.dirty = False
        try:
            self.cache: dict = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.cache = {}

    def fill(self, planes) -> None:
        """Give every plane with no type the one we know (looking up a few new ones)."""
        budget, now = PER_CYCLE, time.time()
        for a in planes:
            if a.type_code or not a.hex:
                continue
            e = self.cache.get(a.hex)
            if e is None or (not e.get("type") and now >= e.get("retry", 0)):
                if budget <= 0 or now < self.pause_until:
                    continue
                budget -= 1
                e = self._ask(a.hex, now)
                if e is None:
                    continue
            if e.get("type"):
                a.type_code = e["type"]
                if not a.registration and e.get("reg"):
                    a.registration = e["reg"]
                if not getattr(a, "desc", "") and e.get("desc"):
                    a.desc = e["desc"]
        if self.dirty:
            self.save()

    def remember(self, hex_: str, code: str) -> None:
        """A type learned elsewhere (FlightAware): keep it for this aircraft."""
        e = self.cache.get(hex_) or {}
        if e.get("type") != code:
            self.cache[hex_] = {"t": time.time(), "type": code, "reg": e.get("reg", ""), "desc": e.get("desc", "")}
            self.dirty = True

    def _ask(self, hex_: str, now: float) -> dict | None:
        try:
            r = self.session.get(URL.format(hex=hex_), timeout=6)
        except Exception as e:
            log.warning("type lookup %s failed: %s", hex_, e)
            self.pause_until = now + 60
            return None
        if r.status_code == 429:
            log.warning("type lookup: too many requests; resting 10 min")
            self.pause_until = now + RETRY_ERROR
            return None
        e: dict = {"t": now}
        if r.status_code == 200:
            try:
                ac = (r.json().get("response") or {}).get("aircraft") or {}
            except Exception:
                ac = {}
            code = str(ac.get("icao_type") or "").strip().upper()
            if code:
                e.update(type=code, reg=str(ac.get("registration") or "").upper(),
                         desc=" ".join(x for x in (ac.get("manufacturer"), ac.get("type")) if x))
                log.info("type lookup %s → %s", hex_, code)
            else:
                e["retry"] = now + RETRY_UNKNOWN
        elif r.status_code == 404:
            e["retry"] = now + RETRY_UNKNOWN
        else:
            log.warning("type lookup %s: HTTP %s", hex_, r.status_code)
            e["retry"] = now + RETRY_ERROR
        self.cache[hex_] = e
        self.dirty = True
        return e

    def save(self) -> None:
        if len(self.cache) > MAX_ENTRIES:   # forget the oldest
            keep = sorted(self.cache.items(), key=lambda kv: kv[1].get("t", 0))[-MAX_ENTRIES:]
            self.cache = dict(keep)
        try:
            config.STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.cache))
            tmp.replace(self.path)
            self.dirty = False
        except OSError as e:
            log.warning("could not save types: %s", e)
