"""Decides what the board shows: which screen, which plane is 'overhead', and every value on it."""
from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass, field

from . import config, geo, names, sun
from .where import where
from .sources import Aircraft, Route, Weather

# Status colours. YELLOW here is one step off the yellow accent so a theme can colour them separately.
GREEN, YELLOW, RED, BLUE = "#30D158", "#F5C519", "#FF453A", "#4D8DFF"


@dataclass
class Model:
    kind: str = "flight"            # "flight" | "clear" | "clock" (daytime) | "night" (dimmed)
    label: str = "Now overhead"
    dot: str | None = GREEN
    reason: str = ""
    flight: str = ""
    aircraft: str = ""
    dest: str = ""
    route: tuple | None = None      # (from_code, from_city, to_code, to_city, progress 0..1)
    route_note: str = ""
    readout: list = field(default_factory=list)   # [(title, value, dot colour or None)]
    readout2: list = field(default_factory=list)
    highlight: bool = False         # yellow codes in readouts (clear skies)
    rows: list = field(default_factory=list)      # table rows (tuples of strings)
    seen_table: bool = False
    clock: str = "00:00"
    clock12: str = "12:00"          # Board 3: 12-hour time ("2:55") ...
    ampm: str = "PM"                # ... and AM/PM
    date: str = ""
    date_tiles: str = ""
    temp: str = ""
    stat: str = ""
    footer_left: str = ""
    footer_right: str = ""
    footer_colour: str | None = None
    dim: float = 1.0
    notice: str = ""                # replaces the clock footer (e.g. Wi-Fi setup instructions)
    alt_text: str = ""              # overhead plane: altitude (ft, rounded to 100)
    dist_text: str = ""             # overhead plane: distance from home (nm)
    vs: str = ""                    # "up" | "down" | "" (level)
    bearing: float | None = None    # direction from home to the plane, degrees (0 = north)
    heli: bool = False
    clock_stats: list = field(default_factory=list)   # clock mode: [(title, text, yellow letters)]


def _temp_dot(t):
    if t is None:
        return None
    return RED if t <= -30 or t >= 35 else YELLOW if t <= -20 or t >= 30 else GREEN


def _wind_dot(kt):
    return RED if kt >= 35 else YELLOW if kt >= 20 else GREEN


def _vis_dot(v):
    if v is None:
        return None
    return RED if v < 3 else YELLOW if v < 5 else GREEN


def _ceiling_dot(c):
    if c is None:
        return GREEN
    return RED if c < 1000 else YELLOW if c < 3000 else GREEN


def _temp_text(t):
    return "--°C" if t is None else f"{int(round(t))}°C"


class Brain:
    def __init__(self, s: config.Settings, stats):
        self.s = s
        self.stats = stats
        self.overhead: Aircraft | None = None
        self.photo_on = False      # remote chose the photo screen
        self.overhead_since = 0.0
        self.table: list = []
        self.table_at = 0.0
        self.last_plane_at = time.time()
        self.clock_override: bool | None = None   # remote: True = clock mode, False = regular screen
        self.local = None                          # LocalTracker, for flights with no filed route
        self.fa = None                             # FlightAware, optional last resort for destinations

    # ---- choosing the plane -------------------------------------------------
    def _is_emergency(self, a: Aircraft) -> bool:
        return a.squawk in self.s.emergency_squawks or a.emergency not in ("none", "", "None")

    def _priority(self, a: Aircraft) -> int:
        """Unusual flights are featured before closer ordinary ones: emergency, military, medevac, helicopter."""
        if self._is_emergency(a):
            return 0
        if a.military:
            return 1
        if a.callsign and any(a.callsign.startswith(p) for p in self.s.medevac_prefixes):
            return 2
        if names.is_helicopter(a.type_code, getattr(a, "category", "")):
            return 3
        return 4

    def _pick_overhead(self, planes: list[Aircraft], now: float) -> Aircraft | None:
        if not planes:
            return None
        best = min(planes, key=lambda a: (self._priority(a), a.dist_nm))
        cur = next((a for a in planes if self.overhead and a.hex == self.overhead.hex), None)
        if cur:
            pb, pc = self._priority(best), self._priority(cur)
            if pb > pc or (pb == pc and (now - self.overhead_since < self.s.min_overhead_seconds
                                         or best.dist_nm > cur.dist_nm - 1.5)):
                return cur          # keep the featured plane unless something more unusual (or much closer) appears
        if not self.overhead or best.hex != self.overhead.hex:
            self.overhead_since = now
        return best

    # ---- building the model ---------------------------------------------------
    def build(self, planes: list[Aircraft] | None, routes, wx: Weather, feed_ok_at: float,
              now: float | None = None, local: dt.datetime | None = None) -> Model:
        now = now or time.time()
        local = local or dt.datetime.now().astimezone()
        planes = planes or []
        m = Model()
        m.clock = local.strftime("%H:%M")
        m.clock12 = f"{local.hour % 12 or 12}:{local.minute:02d}"
        m.ampm = "AM" if local.hour < 12 else "PM"
        m.date = local.strftime("%a, %b ") + str(local.day)
        m.date_tiles = local.strftime("%a %b ").upper() + str(local.day)
        m.temp = _temp_text(wx.temp_c)

        # remember everything we see for today's tally
        for a in planes:
            w = where(a, routes, self.local, self.fa, now)
            self.stats.record(a.hex, self._flight_text(a), w.dest_code, a.type_code,
                              a.dist_nm, a.alt_ft, w.dest_city if w.dest_code else "")

        self.overhead = self._pick_overhead(planes, now)
        if planes:
            self.last_plane_at = now

        # footer and feed health
        age = now - feed_ok_at if feed_ok_at else 1e9
        m.footer_right = "Updated " + (dt.datetime.fromtimestamp(feed_ok_at).strftime("%H:%M") if feed_ok_at else "--:--")
        if age > 600:
            m.footer_right, m.footer_colour = "Feed offline", RED
        elif age > 120:
            m.footer_colour = YELLOW

        notice = self._wifi_notice()
        if notice:
            m.kind, m.notice = "night", notice
            return m
        night = self._is_night(local)
        if self.christmas_on():      # turned on from the Terminal; stays until the first remote press
            m.kind = "christmas"
            m.dim = self.s.night_brightness if night else self._daylight(local)
            return m
        alert = self.overhead is not None and (self._is_emergency(self.overhead) or self.overhead.military)
        idle = (now - self.last_plane_at) / 60 >= self.s.clock_after_minutes
        if not alert:
            if self.photo_on:        # the family photo, until the next press (an alert still takes over)
                m.kind = "photo"
                m.dim = self.s.night_brightness if night else self._daylight(local)
                return m
            if self.clock_override is True or (self.clock_override is None and idle and not night):
                m.dim = self.s.night_brightness if night else self._daylight(local)
                return self._clock(m)
            if self.clock_override is None and night:
                m.kind, m.dim = "night", self.s.night_brightness
                return m

        m.dim = self._daylight(local)
        self._weather_readout(m, wx, local)
        if self.overhead is None:
            return self._clear(m, now)
        return self._flight(m, planes, routes, now)

    @staticmethod
    def christmas_on() -> bool:
        return (config.STATE_DIR / "christmas-now").exists()

    @staticmethod
    def end_christmas() -> None:
        try:
            (config.STATE_DIR / "christmas-now").unlink()
        except OSError:
            pass

    @staticmethod
    def _wifi_notice() -> str:
        """Set by the Wi-Fi setup helper while its hotspot is running."""
        try:
            return (config.STATE_DIR / "wifi-setup.txt").read_text().strip()
        except OSError:
            return ""

    def _daylight(self, local: dt.datetime) -> float:
        """Full brightness by day; a gentle fade to evening_brightness after sunset, back up after sunrise."""
        return sun.daylight_level(local, self.s.lat, self.s.lon, self.s.evening_brightness, self.s.sunset_fade_minutes)

    def _is_night(self, local: dt.datetime) -> bool:
        t = local.hour * 60 + local.minute
        a, b = self.s.night_start, self.s.night_end
        return (a <= t or t < b) if a > b else (a <= t < b)

    def _flight_text(self, a: Aircraft) -> str:
        if a.callsign and not a.callsign.replace("-", "").startswith(a.registration.replace("-", "") or "#"):
            return names.flight_label(a.callsign)
        return a.registration or names.flight_label(a.callsign) or a.hex.upper()

    def _weather_readout(self, m: Model, wx: Weather, local: dt.datetime) -> None:
        vis = "--SM" if wx.vis_sm is None else f"{int(wx.vis_sm)}SM"
        m.readout = [("Temp", _temp_text(wx.temp_c), _temp_dot(wx.temp_c)),
                     ("Wind", wx.wind, _wind_dot(wx.wind_kt)),
                     ("Vis", vis, _vis_dot(wx.vis_sm))]
        sun = geo.sunset(self.s.lat, self.s.lon, local.date(), local.tzinfo)
        ceil = "CLEAR" if wx.ceiling_ft is None else f"{wx.ceiling_ft:,}"
        m.readout2 = [("Ceiling", ceil, _ceiling_dot(wx.ceiling_ft)),
                      ("Altimeter", "--.--" if wx.altim_inhg is None else f"{wx.altim_inhg:.2f}", None),
                      ("Sunset", sun.strftime("%H:%M") if sun else "--:--", None)]

    def _clear(self, m: Model, now: float) -> Model:
        sm = self.stats.summary()
        m.kind, m.label, m.dot = "clear", "Clear skies", None
        m.stat = f"{sm['count']} PLANE" + ("" if sm["count"] == 1 else "S")
        m.highlight = True
        td, tt = sm["top_dest"], sm["top_type"]
        m.readout = [("Top destination", f"{td[0]} {td[1]}" if td else "--- 0", None),
                     ("Top aircraft", f"{names.short_type(tt[0])} {tt[1]}" if tt else "---- 0", None)]
        bh = sm["busiest_hour"]
        hi = sm["highest"]
        m.readout2 = [("Busiest hour", f"{bh:02d}:00" if bh is not None else "--:--", None),
                      ("Closest", f"{sm['closest']:.1f}NM" if sm["closest"] is not None else "--NM", None),
                      ("Highest", f"FL{int(hi / 100):03d}" if hi else "FL---", None)]
        m.route_note = f"Nothing within {int(self.s.radius_nm)} nm · Today’s flights below"
        m.seen_table = True
        m.rows = [(r["flight"], r.get("city") or "", names.short_type(r["type"]),
                   dt.datetime.fromtimestamp(r["last"]).strftime("%H:%M"),
                   f"{r['closest']:.1f}" if r["closest"] < 10 else f"{int(round(r['closest']))}")
                  for r in sm["recent"][:4]]
        m.footer_left = "0 in range"
        return m

    def _clock(self, m: Model) -> Model:
        """Clock mode: date, time, and today's tally underneath."""
        sm = self.stats.summary()
        td, tt = sm["top_dest"], sm["top_type"]
        m.kind = "clock"
        m.clock_stats = [("Planes so far", str(sm["count"]), 0),
                         ("Top destination", f"{td[0]} {td[1]}" if td else "--- 0", 3),
                         ("Top aircraft", f"{names.short_type(tt[0])} {tt[1]}" if tt else "---- 0",
                          len(names.short_type(tt[0])) if tt else 4)]
        return m

    def _flight(self, m: Model, planes, routes, now: float) -> Model:
        a = self.overhead
        w = where(a, routes, self.local, self.fa, now)
        m.flight = self._flight_text(a)
        m.aircraft = names.aircraft_name(a.type_code) or "UNKNOWN"
        m.heli = names.is_helicopter(a.type_code, getattr(a, "category", ""))
        m.alt_text = "" if a.alt_ft is None else f"{int(round(a.alt_ft / 100) * 100):,}"
        m.dist_text = f"{a.dist_nm:.1f}" if a.dist_nm < 10 else f"{int(round(a.dist_nm))}"
        vr = getattr(a, "vrate", 0) or 0
        m.vs = "up" if vr >= 300 else "down" if vr <= -300 else ""
        m.bearing = geo.bearing(self.s.lat, self.s.lon, a.lat, a.lon)
        if self._is_emergency(a):
            m.dot, m.reason = RED, f"Emergency · squawk {a.squawk or a.emergency.upper()}"
        elif a.military:
            m.dot, m.reason = BLUE, "Military"
        elif any(a.callsign.startswith(p) for p in self.s.medevac_prefixes):
            m.dot, m.reason = YELLOW, "Medevac"
        m.dest, m.route, m.route_note = w.dest_city, w.route, w.note
        # table: others by distance, refreshed once a minute; altitude rounded to 100 ft
        if now - self.table_at >= self.s.table_refresh_seconds or not self._table_valid(planes):
            others = sorted((p for p in planes if p.hex != a.hex), key=lambda p: p.dist_nm)[:4]
            self.table = []
            for p in others:
                alt = "" if p.alt_ft is None else f"{int(round(p.alt_ft / 100) * 100):,}"
                d = f"{p.dist_nm:.1f}" if p.dist_nm < 10 else f"{int(round(p.dist_nm))}"
                self.table.append((p.hex, self._flight_text(p), where(p, routes, self.local, self.fa, now).dest_city,
                                   names.short_type(p.type_code), alt, d))
            self.table_at = now
        m.rows = [row[1:] for row in self.table if row[0] != a.hex]
        m.footer_left = f"{len(planes)} in range · {self.stats.count} seen today"
        return m

    def _table_valid(self, planes) -> bool:
        live = {p.hex for p in planes}
        return all(row[0] in live for row in self.table)
