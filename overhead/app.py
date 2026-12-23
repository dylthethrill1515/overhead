"""Main loop: data thread + screen loop."""
from __future__ import annotations

import argparse
import json
import logging
import threading
import time

from . import brain, config, demo, layout, render_pil
from .sources import FlightFeed, RouteCache, WeatherFeed
from .local import LocalTracker
from .unknown import UnknownTypes
from .typelookup import TypeLookup
from .flightaware import FlightAware
from .stats import Stats

log = logging.getLogger("overhead")


class Data:
    """Fetches flights every few seconds and weather every 10 minutes, in the background."""

    def __init__(self, s: config.Settings, use_demo: bool):
        self.s, self.demo = s, use_demo
        self.lock = threading.Lock()
        self.planes: list = []
        self.ok_at = 0.0
        self.version = 0
        self.local = LocalTracker()
        self.fa = None
        if use_demo:
            self.routes, self.wx = demo.DemoRoutes(), demo.weather()
            self.scenes = list(demo.SCENARIOS)
            self.planes, self.ok_at = demo.SCENARIOS["busy"], time.time()
        else:
            self.feed, self.routes, self.wxfeed = FlightFeed(s), RouteCache(s), WeatherFeed(s)
            self.unknown = UnknownTypes()
            self.types = TypeLookup()
            self.fa = FlightAware(s)
            self.wx = self.wxfeed.last
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        wx_at, i = 0.0, 0
        while True:
            if self.demo:
                time.sleep(12)
                i = (i + 1) % len(self.scenes)
                with self.lock:
                    self.planes, self.ok_at = demo.SCENARIOS[self.scenes[i]], time.time()
                    self.version += 1
                continue
            planes = self.feed.fetch()
            if planes is not None:
                self.local.observe(self.feed.all)
                self.types.fill(self.feed.all)     # look up types the feed left out
                self.fa.fill_types(self.feed.all, self.types)   # ... or that FlightAware already told us
                self.unknown.observe(self.feed.all)
                self.routes.lookup_many(planes)
                self.fa.lookup_many(planes, self.routes, self.local)
                with self.lock:
                    self.planes, self.ok_at = planes, self.feed.last_ok
                    self.version += 1
            if time.time() - wx_at > 600:
                self.wx = self.wxfeed.fetch()
                wx_at = time.time()
            self.routes.save()
            time.sleep(self.s.poll_seconds)


def load_ui_state() -> dict:
    try:
        return json.loads((config.STATE_DIR / "ui.json").read_text())
    except Exception:
        return {}


def save_ui_state(state: dict) -> None:
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    (config.STATE_DIR / "ui.json").write_text(json.dumps(state))


def night_theme(theme: str, kind: str) -> str:
    """The light theme uses its own dark colours for NIGHT MODE; every other case keeps the chosen theme."""
    return "light-night" if (theme or "").lower() == "light" and kind == "night" else theme


# What the remote cycles through, in order. The last one is clock mode.
SCREENS = ("photo", "board3", "board2", "busy", "clock")   # remote order
BOARDS = ("busy", "board2", "board3")


def make_scene(model, orientation: str, s: config.Settings, board: str = "busy"):
    coords = layout.coords_text(s.lat, s.lon)
    if orientation == "portrait":
        return layout.portrait(model, render_pil.measure, s.name, coords)
    return layout.landscape(model, render_pil.measure, s.name, coords, board)


def run(args) -> None:
    import pygame
    from .display import Display
    from .remote import Remote

    s = config.load()
    stats = Stats()
    if args.demo:
        demo.seed_stats(stats)
    data = Data(s, args.demo)
    br = brain.Brain(s, stats)
    br.local = data.local
    br.fa = data.fa
    ui = load_ui_state()
    board = ui.get("board") if ui.get("board") in BOARDS else "busy"
    br.photo_on = bool(ui.get("photo"))
    orientation = "landscape"   # the board is landscape only
    render_pil.set_theme(s.theme)
    theme_now = s.theme
    disp = Display(windowed=(1200, 750) if args.preview else None, portrait_rotation=s.portrait_rotation)
    remote = Remote()
    built_at, seen_version, minute = 0.0, -1, ""
    override_until = 0.0
    clock = pygame.time.Clock()
    while True:
        now = time.time()
        actions = remote.poll()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_q, pygame.K_ESCAPE)):
                stats.maybe_save(force=True)
                return
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_c:
                actions.append("clock")
        for act in actions:
            if act == "clock":   # one press = next screen: photos → Board 3 → Board 2 → busy sky → clock → ...
                showing_clock = disp.scene is not None and any(t.key.startswith("clock/") for t in disp.scene.tiles)
                cur = "photo" if br.photo_on else "clock" if showing_clock else board
                if br.christmas_on():        # the Christmas message: this press ends it for good, then photos
                    br.end_christmas()
                    cur = SCREENS[-1]
                nxt = SCREENS[(SCREENS.index(cur) + 1) % len(SCREENS)]
                br.photo_on = nxt == "photo"
                if nxt == "clock":
                    br.clock_override = True
                elif nxt == "photo":
                    br.clock_override = None
                else:
                    board, br.clock_override = nxt, False
                    ui["board"] = board
                ui["photo"] = br.photo_on
                try:
                    save_ui_state(ui)
                except OSError:
                    pass
                override_until = now + 3600
                built_at = 0
                log.info("remote: %s", nxt)
        if br.clock_override is not None and now > override_until:
            br.clock_override = None
        cur_minute = time.strftime("%H:%M")
        if data.version != seen_version or cur_minute != minute or now - built_at > 10:
            with data.lock:
                planes, ok_at, seen_version = list(data.planes), data.ok_at, data.version
            try:
                model = br.build(planes, data.routes, data.wx, ok_at, now)
                want = night_theme(s.theme, model.kind)
                if want != theme_now:            # light theme: switch to the dark night colours and back
                    render_pil.set_theme(want)
                    disp._cache = {}             # tiles were drawn in the old colours
                    disp.scene = None            # repaint everything
                    theme_now = want
                disp.show(make_scene(model, orientation, s, board), now)
            except Exception:  # one bad frame shouldn't blank the board: keep the last picture, log it
                log.exception("could not draw this update; keeping the previous screen")
            built_at, minute = now, cur_minute
            stats.maybe_save()
        disp.tick(now)
        clock.tick(30 if disp.anim.busy else 5)


def screenshots(out: str) -> None:
    """Saves PNGs of every demo screen in both orientations (no screen needed)."""
    import pathlib
    import datetime as dt
    s = config.load()
    outp = pathlib.Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    stats = Stats.__new__(Stats)
    stats.day, stats.seen, stats.saved_at, stats.path = dt.date.today().isoformat(), {}, time.time(), outp / "_stats.json"
    demo.seed_stats(stats)
    routes, wx = demo.DemoRoutes(), demo.weather()
    local = dt.datetime.now().astimezone().replace(hour=14, minute=55)
    for name, planes in list(demo.SCENARIOS.items()) + [("clock", None), ("night", None)]:
        for orient, (W, H) in (("landscape", (1920, 1200)), ("portrait", (1200, 1920))):
            br = brain.Brain(s, stats)
            br.local = LocalTracker()
            if name == "clock":
                br.clock_override = True
            when = local.replace(hour=23, minute=30) if name == "night" else local
            model = br.build(planes or [], routes, wx, time.time(), local=when)
            boards = ("busy", "board2", "board3") if orient == "landscape" and model.kind == "flight" else ("busy",)
            base = render_pil.CURRENT[0]
            render_pil.set_theme(night_theme(base, model.kind))
            for bd in boards:
                sc = make_scene(model, orient, s, bd)
                p = render_pil.Painter(min(W / sc.width, H / sc.height))
                tag = "" if bd == "busy" else f"-{bd}"
                p.frame(sc).save(outp / f"{orient}-{name}{tag}.png")
            render_pil.set_theme(base)


def main() -> None:
    ap = argparse.ArgumentParser(prog="overhead", description="Overhead split-flap flight board")
    ap.add_argument("--preview", action="store_true", help="run in a window (for a Mac or PC)")
    ap.add_argument("--demo", action="store_true", help="use made-up planes instead of live data")
    ap.add_argument("--screenshots", metavar="FOLDER", help="save pictures of every screen and exit")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.screenshots:
        screenshots(args.screenshots)
    else:
        run(args)
