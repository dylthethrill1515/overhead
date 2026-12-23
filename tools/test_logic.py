"""Checks the screen rules and the drawing code without a real screen: python tools/test_logic.py"""
import sys, time, datetime as dt
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent / "pygame_stub")); sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from overhead import config, brain, demo, animate, app, render_pil
from overhead.stats import Stats
from overhead.display import Display
import pygame

s = config.load()
st = Stats.__new__(Stats); st.day = dt.date.today().isoformat(); st.seen = {}; st.saved_at = time.time(); st.path = config.pathlib.Path("/tmp/_s.json")
routes, wx = demo.DemoRoutes(), demo.weather()
noon = dt.datetime.now().astimezone().replace(hour=12, minute=0)
night = noon.replace(hour=23, minute=30)

# 1. plane selection + 20 s minimum
b = brain.Brain(s, st)
t0 = 1000.0
m = b.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=noon); assert m.flight == "PD 361", m.flight
closer = demo._ac("cX", "ACA1", "C-AAAA", "A320", 0.2, 5000)
m = b.build(demo.SCENARIOS["busy"] + [closer], routes, wx, t0, now=t0 + 5, local=noon); assert m.flight == "PD 361", "held for 20 s"
m = b.build(demo.SCENARIOS["busy"] + [closer], routes, wx, t0, now=t0 + 25, local=noon); assert m.flight == "AC 1", m.flight
# emergency jumps the queue immediately
m = b.build(demo.SCENARIOS["busy"] + [closer] + demo.SCENARIOS["emergency"][:1], routes, wx, t0, now=t0 + 26, local=noon)
assert m.dot == brain.RED and "7700" in m.reason, m.reason
# 2. table refreshes once a minute, altitude rounded to 100 ft
b2 = brain.Brain(s, st)
m = b2.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=noon); first = m.rows
moved = [demo._ac(a.hex, a.callsign, a.registration, a.type_code, a.dist_nm, (a.alt_ft or 0) + 349) for a in demo.SCENARIOS["busy"]]
m = b2.build(moved, routes, wx, t0, now=t0 + 30, local=noon); assert m.rows == first, "table waits a minute"
m = b2.build(moved, routes, wx, t0, now=t0 + 61, local=noon); assert m.rows[0][3] == "8,500", m.rows[0]
# 3. clear skies, then clock after 15 min, night = dim clock, alert wakes it
b3 = brain.Brain(s, st)
m = b3.build([], routes, wx, t0, now=t0, local=noon); assert m.kind == "clear"
b3.last_plane_at = t0 - 16 * 60
m = b3.build([], routes, wx, t0, now=t0, local=noon); assert m.kind == "clock" and m.dim == 1.0 and len(m.clock_stats) == 3
m = b3.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=night); assert m.kind == "night" and m.dim == 0.25
b3.clock_override = False   # remote: regular screen, even at night
m = b3.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=night); assert m.kind == "flight" and m.dim == s.evening_brightness   # after dark: evening level
b3.clock_override = True    # remote: clock mode
m = b3.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=noon); assert m.kind == "clock"
b3.clock_override = None
m = b3.build(demo.SCENARIOS["military"], routes, wx, t0, now=t0, local=night); assert m.kind == "flight" and m.dot == brain.BLUE
# 4. feed health
m = b3.build(demo.SCENARIOS["busy"], routes, wx, t0 - 200, now=t0, local=noon); assert m.footer_colour == brain.YELLOW
m = b3.build(demo.SCENARIOS["busy"], routes, wx, t0 - 900, now=t0, local=noon); assert m.footer_right == "Feed offline"
# 5. animation steps
assert animate.steps("P", "A") == ["P", "Y", "Z", "A"] and animate.steps("3", "8") == ["3", "6", "7", "8"]
print("logic tests passed")

# 6. display path: landscape then portrait, mid-flip snapshot
d = Display(portrait_rotation=90)
b4 = brain.Brain(s, st)
sc = app.make_scene(b4.build(demo.SCENARIOS["busy"], routes, wx, time.time(), now=t0, local=noon), "landscape", s)
d.show(sc, 0.0)
sc2 = app.make_scene(b4.build(demo.SCENARIOS["busy"], routes, wx, time.time(), now=t0 + 2, local=noon.replace(minute=1)), "landscape", s)
d.show(sc2, 5.0)
for t in (5.0, 5.1, 5.3, 5.5):
    d.tick(t)
d.tick(5.55); pygame.display.screen.img.save("/tmp/overhead-test-disp_land_mid.png")
for t in range(56, 140): d.tick(t / 10)
pygame.display.screen.img.save("/tmp/overhead-test-disp_land_end.png")
d.scene = None
sc3 = app.make_scene(b4.build(demo.SCENARIOS["emergency"], routes, wx, time.time(), now=t0 + 3, local=noon), "portrait", s)
d.show(sc3, 20.0)
for t in range(200, 210): d.tick(t / 10)
pygame.display.screen.img.save("/tmp/overhead-test-disp_port_mid.png")
for t in range(210, 300): d.tick(t / 10)
pygame.display.screen.img.save("/tmp/overhead-test-disp_port_end.png")
print("display ok", pygame.display.screen.img.size, "updates", pygame.display.updates)

# Board 2 / Board 3 draw with and without a route, and with no altitude
from overhead import layout, render_pil
from overhead.brain import Model
for bd in ("board2", "board3"):
    for route in (None, ("YOW", "Ottawa", "YTZ", "Billy Bishop", 0.3)):
        mm = Model(flight="AC 123", aircraft="AIRBUS-220", route=route, route_note="Westbound", alt_text="", dist_text="0.4",
                   readout=[("Temp", "-2°C", "#30D158"), ("Wind", "W28G40", "#F5C519"), ("Vis", "15SM", "#30D158")])
        sc = layout.landscape(mm, render_pil.measure, "Kanata", "45.32° N 75.91° W", bd)
        assert sc.tiles and all(0 <= t.x and t.x + t.w <= 800 and t.y + t.h <= 500 for t in sc.tiles), bd
print("board 2/3 ok")

# light theme: night mode switches to the dark night colours, and back
from overhead import app
assert app.night_theme("light", "night") == "light-night" and app.night_theme("light", "clock") == "light"
assert app.night_theme("dark", "night") == "dark"
render_pil.set_theme("light-night"); assert layout.THEME == "light" and render_pil.rgb("#000000") == (0x14, 0x1B, 0x26)
render_pil.set_theme("dark")
print("night theme ok")

# FlightAware is asked when the free route doesn't fit the plane (e.g. a multi-leg regional flight)
from overhead import flightaware as FA
class _R:
    def __init__(s, ans): s.ans = ans
    def answered(s, cs): return s.ans
    def get(s, cs): return None
class _A: callsign = "EDV5056"; dist_nm = 3; alt_ft = 30000; lat = 45.3; lon = -75.9; track = 270; vs = 0; vrate = 0
f = FA.FlightAware.__new__(FA.FlightAware); f.key = "x"; f.cap = 900; f.pause_until = 0
f.state = {"month": __import__("datetime").date.today().strftime("%Y-%m"), "used": 0, "cache": {}}
asked = []; f._ask = lambda cs, day: asked.append(cs); f._month = lambda: None
type(f).enabled = property(lambda s: True)
f.lookup_many([_A()], _R(True), None); assert asked == ["EDV5056"], asked
asked.clear(); f.lookup_many([_A()], _R(False), None); assert asked == []
print("flightaware gate ok")

# evening dimming: full by day, fades after sunset, back up after sunrise (Ottawa, Dec 14: 07:35 / 16:21)
import datetime as _dt, zoneinfo as _zi
from overhead import sun
_tz = _zi.ZoneInfo("America/Toronto")
_lv = lambda h, m: sun.daylight_level(_dt.datetime(2026, 12, 14, h, m, tzinfo=_tz), 45.32, -75.91, 0.7, 30)
assert _lv(12, 0) == 1.0 and _lv(16, 35) == 0.85 and _lv(17, 0) == 0.7 and _lv(6, 30) == 0.7 and _lv(8, 30) == 1.0
assert sun.daylight_level(_dt.datetime(2026, 12, 14, 20, 0, tzinfo=_tz), 45.32, -75.91, 1.0, 30) == 1.0   # turned off
print("evening dimming ok")

# FlightAware's aircraft type fills planes the feed sent with no type, and is remembered by aircraft
class _P: callsign = "BAW9ZY"; type_code = ""; hex = "abc123"
class _T:
    def __init__(s): s.got = {}
    def remember(s, h, t): s.got[h] = t
f.state["cache"]["BAW9ZY"] = {"day": "x", "rec": None, "until": 0, "type": "B789"}
_p, _t = _P(), _T(); f.fill_types([_p], _t)
assert _p.type_code == "B789" and _t.got == {"abc123": "B789"}
print("flightaware types ok")

# smarter FlightAware: military callsigns and planes beyond the few the board shows are skipped
class _M: callsign = "CFC4043"; dist_nm = 2; alt_ft = 20000; lat = 45.3; lon = -75.9; track = 0; vs = 0; vrate = 0
asked.clear(); f.state["cache"] = {}; f.lookup_many([_M()], _R(True), None); assert asked == [], asked
_far = []
for i in range(6):
    class _X: pass
    x = _X(); x.callsign = f"EDV{5000+i}"; x.dist_nm = i; x.alt_ft = 30000; x.lat = 45.3; x.lon = -75.9; x.track = 0; x.vs = 0; x.vrate = 0
    _far.append(x)
asked.clear(); f.state["cache"] = {}
for _ in range(8):
    f.lookup_many(_far, _R(True), None)
    for cs in asked: f.state["cache"][cs] = {"day": __import__("datetime").date.today().isoformat(), "rec": None, "until": 0}
assert asked == ["EDV5000", "EDV5001", "EDV5002", "EDV5003"], asked
print("smarter flightaware ok")

# unknown-types log counts each aircraft once, even past the first 50
from overhead import unknown as U
u = U.UnknownTypes.__new__(U.UnknownTypes); u.types = {}; u.counted = set(); u.dirty = False; u.saved_at = 9e18; u.path = None
class _Q: pass
ps = []
for i in range(60):
    q = _Q(); q.type_code = ""; q.hex = f"h{i}"; q.callsign = ""; q.registration = ""; ps.append(q)
for _ in range(5): u.observe(ps)
assert u.types["(no type)"]["seen"] == 60, u.types["(no type)"]["seen"]
print("unknown count ok")

# unusual flights are featured over closer ordinary ones (emergency > military > medevac > helicopter > others)
import copy as _cp
_base = demo.SCENARIOS["busy"]
def _mk(src, **kw):
    x = _cp.copy(src)
    for k, v in kw.items(): setattr(x, k, v)
    return x
_near = _mk(_base[0], hex="n1", dist_nm=1.0, military=False, squawk="", emergency="none", type_code="A320", category="")
_heli = _mk(_base[0], hex="h1", dist_nm=9.0, military=False, squawk="", emergency="none", type_code="B407", callsign="CGXYZ", category="")
_mil = _mk(_base[0], hex="m1", dist_nm=12.0, military=True, squawk="", emergency="none", type_code="C30J", callsign="CFC123", category="")
_emg = _mk(_base[0], hex="e1", dist_nm=15.0, military=False, squawk="7700", emergency="none", type_code="A320", category="")
bp = brain.Brain(s, st)
assert bp._pick_overhead([_near, _heli], t0).hex == "h1"
assert bp._pick_overhead([_near, _heli, _mil], t0 + 1).hex == "m1"          # more unusual: switches at once
assert bp._pick_overhead([_near, _heli, _mil, _emg], t0 + 2).hex == "e1"
assert bp._pick_overhead([_near, _heli, _mil], t0 + 200).hex == "m1"        # emergency gone: military next
assert bp._pick_overhead([_near], t0 + 400).hex == "n1"
print("featured priority ok")

# photo screen: shown while chosen, dimmed at night like the board, and an alert still takes over
bph = brain.Brain(s, st); bph.photo_on = True
m = bph.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=noon); assert m.kind == "photo" and m.dim == 1.0
m = bph.build([], routes, wx, t0, now=t0, local=night); assert m.kind == "photo" and m.dim == s.night_brightness
m = bph.build(demo.SCENARIOS["military"], routes, wx, t0, now=t0, local=noon); assert m.kind == "flight"
from overhead import app as _app
assert _app.SCREENS == ("photo", "board3", "board2", "busy", "clock")
print("photo screen ok")

# photo slideshow: every photo in ~/.overhead/photos in turn, one a minute; else the single photo.jpg
import pathlib as _pl, tempfile as _tf
from overhead import config as _cfg
_old = _cfg.STATE_DIR
with _tf.TemporaryDirectory() as _d:
    _cfg.STATE_DIR = _pl.Path(_d)
    assert layout.photo_list() == []
    (_cfg.STATE_DIR / "photo.jpg").write_bytes(b"x")
    assert [p.name for p in layout.photo_list()] == ["photo.jpg"]
    (_cfg.STATE_DIR / "photos").mkdir()
    for n in ("b.jpg", "a.JPG", "notes.txt", ".hidden.jpg"):
        (_cfg.STATE_DIR / "photos" / n).write_bytes(b"x")
    assert [p.name for p in layout.photo_list()] == ["a.JPG", "b.jpg"]
    _m = brain.Model(); _m.kind = "photo"
    _p1 = layout._photo(layout.Builder(layout.Scene(800, 500), render_pil.measure, layout.TILES_L), _m, 800, 500, now=0).items[0].path
    _p2 = layout._photo(layout.Builder(layout.Scene(800, 500), render_pil.measure, layout.TILES_L), _m, 800, 500, now=60).items[0].path
    assert _p1.endswith("a.JPG") and _p2.endswith("b.jpg")
_cfg.STATE_DIR = _old
print("photo slideshow ok")

# daily history: a finished day is kept, and old lists are dropped after 14 days
from overhead import stats as _st
with _tf.TemporaryDirectory() as _d:
    _cfg.STATE_DIR = _pl.Path(_d)
    _st.archive("2000-01-01", {"x": {"flight": "OLD"}})                     # far too old: pruned on the next save
    _y = (__import__("datetime").date.today() - __import__("datetime").timedelta(days=1)).isoformat()
    _st.archive(_y, {"h1": {"flight": "AC 1", "dest": "YYZ"}, "h2": {"flight": "CGXYZ", "dest": ""}})
    assert sorted(p.stem for p in (_cfg.STATE_DIR / "history").glob("*.json")) == [_y]
_cfg.STATE_DIR = _old
print("history ok")

# cross-fade happens only between two different photos
from overhead import display as _dsp
_s1 = layout.Scene(800, 500); _s1.items.append(layout.Picture("/a.jpg", 0, 0, 800, 500))
_s2 = layout.Scene(800, 500); _s2.items.append(layout.Picture("/b.jpg", 0, 0, 800, 500))
assert _dsp._photo_path(_s1) == "/a.jpg" and _dsp._photo_path(layout.Scene(800, 500)) is None
print("cross-fade ok")

# Merry Christmas: on while ~/.overhead/christmas-now exists (even with traffic), gone once ended
with _tf.TemporaryDirectory() as _d:
    _cfg.STATE_DIR = _pl.Path(_d)
    bx = brain.Brain(s, st)
    assert bx.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=noon).kind == "flight"
    (_cfg.STATE_DIR / "christmas-now").touch()
    m = bx.build(demo.SCENARIOS["military"], routes, wx, t0, now=t0, local=noon)
    assert m.kind == "christmas"
    _sc = layout.landscape(m, render_pil.measure, "Kanata", "x")
    assert "".join(t.char for t in _sc.tiles) == "MERRYCHRISTMASMOM"
    bx.end_christmas()
    assert bx.build(demo.SCENARIOS["busy"], routes, wx, t0, now=t0, local=noon).kind == "flight"
_cfg.STATE_DIR = _old
print("christmas ok")
