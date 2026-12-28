"""Turns a Model into a Scene: positioned text, lines and split-flap tiles, in design pixels.

Design pixels match the canvas boards exactly: landscape 800 x 500, portrait 500 x 800.
The renderer scales them to the screen (2.4x on the 1920 x 1200 UPERFECT).
"""
from __future__ import annotations

from dataclasses import dataclass, field

WHITE, BLACK, TILE_BG, YELLOW = "#FFFFFF", "#000000", "#161616", "#F5C518"

THEME = "dark"   # set by render_pil.set_theme

# tile styles: (width, height, font size, corner radius)
TILES_L = {"fx": (28, 40, 36, 3), "b10": (38, 54, 48, 4), "dx": (24, 40, 35, 3), "clk": (72, 100, 90, 6),
           "ac": (26, 36, 32, 3), "wl": (17, 24, 21, 2), "wx": (16, 22, 19, 2), "tw": (21, 28, 25, 2),
           "ck": (112, 158, 142, 8), "dt": (30, 42, 38, 3)}
TILES_L["dxl"] = (24, 40, 32, 3)
# Board 2 and Board 3 (big centred flight)
TILES_L.update({"hf2": (44, 62, 55, 4), "ha2": (68, 96, 86, 6), "rt2": (56, 78, 63, 5),
                "ha3": (64, 90, 80, 6), "rt3": (46, 64, 52, 5), "wm": (21, 31, 25, 3), "xm": (64, 90, 80, 6)})   # light theme destination: smaller letters so a W clears the tile edges
BOLD_TILES = {"rt2"}   # Board 2 airport codes: bold letters
TILES_P = dict(TILES_L, fx=(34, 48, 43, 3), ac=(30, 42, 37, 3), wl=(22, 31, 28, 3), tw=(14, 20, 18, 2),
               dx=(30, 44, 39, 3), ck=(80, 114, 102, 6))


@dataclass
class Text:
    x: float
    y: float            # baseline
    text: str
    size: float
    weight: str = "medium"      # "medium" | "semibold" | "bold"
    tracking: float = 0.22      # em
    color: str = WHITE
    align: str = "left"         # left | right | center


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float
    color: str = WHITE


@dataclass
class Dashed:
    x1: float
    x2: float
    y: float
    dash: float = 4
    gap: float = 4
    color: str = WHITE
    thick: float = 1


@dataclass
class Dot:
    cx: float
    cy: float
    r: float
    color: str


@dataclass
class Plane:
    cx: float
    cy: float
    size: float = 18
    color: str = YELLOW
    heli: bool = False


@dataclass
class Poly:
    points: list          # [(x, y), ...] in design px
    color: str = WHITE


@dataclass
class Picture:
    path: str
    x: float
    y: float
    w: float
    h: float
    stamp: float = 0.0      # file's modified time, so a new photo is redrawn


@dataclass
class Tile:
    key: str
    x: float
    y: float
    w: float
    h: float
    font: float
    radius: float
    char: str
    color: str = WHITE
    bold: bool = False


@dataclass
class Scene:
    width: int
    height: int
    items: list = field(default_factory=list)
    tiles: list = field(default_factory=list)
    dim: float = 1.0


class Builder:
    """Helpers for placing things; `measure(text, size, weight, tracking)` returns width in design px."""

    def __init__(self, scene: Scene, measure, styles):
        self.s, self.measure, self.st = scene, measure, styles

    def text(self, x, y, text, size, weight="medium", tracking=0.22, color=WHITE, align="left", upper=True):
        t = text.upper() if upper else text
        self.s.items.append(Text(x, y, t, size, weight, tracking, color, align))
        return self.width(t, size, weight, tracking)

    def width(self, text, size, weight="medium", tracking=0.22):
        return self.measure(text, size, weight, tracking)

    def group_w(self, style, n, gap):
        w = self.st[style][0]
        return n * w + max(0, n - 1) * gap

    def tiles(self, key, x, y, text, style, gap, color=WHITE, yellow_to=None, count=None, align="left"):
        w, h, fs, r = self.st[style]
        n = count if count is not None else len(text)
        if align == "center":
            pad = n - len(text)
            text = " " * (pad // 2) + text + " " * (pad - pad // 2)
        elif align == "right":
            text = text.rjust(n)
        else:
            text = text.ljust(n)
        for i, ch in enumerate(text[:n]):
            c = YELLOW if (yellow_to is not None and i < yellow_to) else color
            self.s.tiles.append(Tile(f"{key}/{n}/{i}", x + i * (w + gap), y, w, h, fs, r, ch, c, style in BOLD_TILES))
        return self.group_w(style, n, gap), h


# ----------------------------------------------------------------------------- shared pieces
def _status(b: Builder, m, x, cy, align="left", total_w=None, size=10):
    """Dot + label + reason on one line; returns width."""
    parts = []
    if m.dot:
        parts.append(("dot", 8, m.dot))
    parts.append(("text", m.label, WHITE))
    if m.reason:
        parts.append(("text", "· " + m.reason, m.dot or WHITE))
    widths = [8 if p[0] == "dot" else b.width(p[1].upper(), size) for p in parts]
    total = sum(widths) + 8 * (len(parts) - 1)
    if align == "center":
        x = x - total / 2
    for p, w in zip(parts, widths):
        if p[0] == "dot":
            b.s.items.append(Dot(x + 4, cy, 4, p[2]))
        else:
            b.text(x, cy + size * 0.36, p[1], size, color=p[2])
        x += w + 8
    return total


def _route(b: Builder, m, x0, x1, y, style, city_top, line_dy, row_h, gap=2, city_size=10, city_weight="medium",
           city_track=0.22, readouts=True, tile_top=12, line_w=1, dash=(4, 4), icon=None):
    """Airport codes, city names, the route line and the plane."""
    if not m.route:
        cy = y + row_h / 2
        tw = b.width(m.route_note.upper(), 9, tracking=0.18)
        mid = (x0 + x1) / 2
        b.s.items.append(Dashed(x0, mid - tw / 2 - 14, cy, 2, 2))
        b.s.items.append(Dashed(mid + tw / 2 + 14, x1, cy, 2, 2))
        b.text(mid, cy + 3.2, m.route_note, 9, tracking=0.18, align="center")
        return
    fc, fcity, tc, tcity, p = m.route
    w_from, h = b.tiles("from", x0, y + tile_top, fc[:3], style, gap)
    w_to = b.group_w(style, 3, gap)
    b.tiles("to", x1 - w_to, y + tile_top, tc[:3], style, gap)
    cb = y + city_top + city_size * 0.8
    b.text(x0, cb, fcity, city_size, city_weight, city_track)
    b.text(x1 + city_size * city_track, cb, tcity, city_size, city_weight, city_track, align="right")
    lx0, lx1 = x0 + w_from + 14, x1 - w_to - 14
    ly = y + line_dy
    px = lx0 + (lx1 - lx0) * p
    b.s.items.append(Rect(lx0, ly - line_w / 2, max(0, px - lx0), line_w))
    b.s.items.append(Dashed(px, lx1, ly, dash[0], dash[1], thick=line_w))
    heli = getattr(m, "heli", False)
    big = THEME == "light"
    size = (26 if big else 20) if heli else (24 if big else 18)
    if icon:
        size = icon[1] if heli else icon[0]
    b.s.items.append(Plane(px, ly, size=size, heli=heli))
    if readouts:
        _readouts(b, m, (lx0 + lx1) / 2, y + city_top + 8)


def _arrow_updown(x, base, up):
    """8 px triangle; base = text baseline."""
    top, bot = base - 8, base - 1
    return [(x + 4, top), (x + 8, bot), (x, bot)] if up else [(x, top), (x + 8, top), (x + 4, bot)]


def _arrow_dir(cx, cy, deg, r=4.6):
    """Navigation arrow pointing at compass bearing `deg` (0 = up/north)."""
    import math
    pts = [(0, -1), (0.8, 0.95), (0, 0.5), (-0.8, 0.95)]
    a = math.radians(deg)
    return [(cx + r * (x * math.cos(a) - y * math.sin(a)), cy + r * (x * math.sin(a) + y * math.cos(a))) for x, y in pts]


def _readouts(b: Builder, m, cx, base):
    """ "▲ ALT FT 4,600   ➤ DIST NM 1.2" centred under the route line (plain text, same size as the labels)."""
    if not getattr(m, "alt_text", "") and not getattr(m, "dist_text", ""):
        return
    size, tr, gap_icon, gap_val, gap_cell = 10, 0.18, 7, 9, 34
    cells = []
    if m.alt_text:
        cells.append(("alt", "Alt ft", m.alt_text, 8 + gap_icon if m.vs else 0))
    if m.dist_text:
        cells.append(("dist", "Dist nm", m.dist_text, 9 + gap_icon if m.bearing is not None else 0))
    widths = [icon + b.width(lbl.upper(), size, tracking=tr) + gap_val + b.width(val, size, tracking=tr) for _, lbl, val, icon in cells]
    x = cx - (sum(widths) + gap_cell * (len(cells) - 1)) / 2
    for (kind, lbl, val, icon), w in zip(cells, widths):
        if kind == "alt" and m.vs:
            b.s.items.append(Poly(_arrow_updown(x, base, m.vs == "up")))
        elif kind == "dist" and m.bearing is not None:
            b.s.items.append(Poly(_arrow_dir(x + 4.5, base - 4.5, m.bearing)))
        lx = x + icon
        lx += b.text(lx, base, lbl, size, tracking=tr) + gap_val
        b.text(lx, base, val, size, tracking=tr)
        x += w + gap_cell


def _readout_cell(b: Builder, x, y, title, value, dot, style, label_size, highlight, align="left", dot_r=3.5):
    """Status dot + title above value tiles. Returns (width, height)."""
    tw = b.width(title.upper(), label_size, tracking=0.18)
    lw = tw + (dot_r * 2 + 7 if dot else 0)
    vw = b.group_w(style, len(value), 2)
    w = max(lw, vw)
    lx = x + (w - lw) / 2 if align == "center" else x
    if dot:
        b.s.items.append(Dot(lx + dot_r, y + 6, dot_r, dot))
        lx += dot_r * 2 + 7
    b.text(lx, y + 6 + label_size * 0.36, title, label_size, tracking=0.18)
    vx = x + (w - vw) / 2 if align == "center" else x
    yel = value.find(" ") if (highlight and " " in value) else None
    _, h = b.tiles(f"rd-{title}", vx, y + 12 + (8 if label_size >= 10 else 6), value, style, 2, yellow_to=yel)
    return w, 12 + (8 if label_size >= 10 else 6) + h


def _table(b: Builder, m, x, y, heads, margins, spec, style, rows_n, head_size=8, order=None, city_col=1):
    """Header line, column titles and rows of tiles. Returns height."""
    total_w = sum(w for _, w, _ in heads) + sum(margins)
    b.s.items.append(Rect(x, y, total_w, 1))
    cx = x
    head_y = y + 1 + 9
    for (title, w, al), mg in zip(heads, margins):
        cx += mg
        b.text(cx + (w + 1.8 if al == "right" else 0), head_y + head_size * 0.85, title, head_size,
               align="right" if al == "right" else "left")
        cx += w
    th = b.st[style][1]
    ry = head_y + head_size * 1.25 + 9
    rows = list(m.rows)[:rows_n]
    if order:
        rows = [tuple(r[i] if i < len(r) else "" for i in order) for r in rows]
    while len(rows) < rows_n:
        rows.append(("",) * len(spec))
    for ri, row in enumerate(rows):
        cx = x
        for ci, ((n, right), mg) in enumerate(zip(spec, margins)):
            cx += mg
            txt = str(row[ci] if ci < len(row) else "")
            if ci == 0:
                txt = txt.replace(" ", "")
            if ci == city_col:
                from .names import short_city
                txt = short_city(txt)
            txt = txt[:n]
            b.tiles(f"row{ri}c{ci}", cx, ry, txt, style, 2, color=YELLOW if ci == 0 else WHITE,
                    count=n, align="right" if right else "left")
            cx += b.group_w(style, n, 2)
        ry += th + 9
    return ry - 9 - y


def _header(b: Builder, m, W, pad, settings_name, coords, portrait=False):
    top = 26
    if portrait:
        b.text(pad, top + 10, "OVERHEAD", 13, "semibold", 0.34)
        b.text(pad, top + 27, f"{settings_name} · {coords}", 9)
        if m.kind == "clear":
            b.text(W - pad + 4.4, top + 10, m.temp.replace("-", "−"), 13, "semibold", 0.34, align="right")
        elif m.kind not in ("clock", "night"):
            b.text(W - pad + 4.4, top + 10, m.clock, 13, "semibold", 0.34, align="right")
        if m.kind not in ("clock", "night"):
            b.text(W - pad + 2, top + 27, m.date, 9, align="right")
        return 30
    light = THEME == "light"
    place = coords if light else f"{settings_name} · {coords}"
    b.text(pad, top + 10, "OVERHEAD", 13, "semibold", 0.34)
    ow = b.width("OVERHEAD", 13, "semibold", 0.34)
    if m.kind in ("clock", "night"):
        b.text(W - pad + 2, top + 10, place, 9, align="right")
        return 14
    b.text(pad + ow + 14, top + 10, place, 9)
    x = W - pad
    if m.kind == "clear":
        x -= b.text(x + 2, top + 10, m.date, 9, align="right") + 14
        b.text(x + 4.4, top + 10, m.temp.replace("-", "−"), 13, "semibold", 0.34, align="right")
    elif light:
        x -= b.text(x + 2.4, top + 12, m.clock, 20, "semibold", 0.12, align="right") + 14
        b.text(x + 2, top + 10, m.date, 9, align="right")
    else:
        x -= b.text(x + 4.4, top + 10, m.clock, 13, "semibold", 0.34, align="right") + 14
        b.text(x + 2, top + 10, m.date, 9, align="right")
    return 14


def _footer(b: Builder, m, W, H, pad, center_text=None):
    y = H - 22 - 2
    if center_text:
        b.text(W / 2, y, center_text, 9, tracking=0.3, align="center")
        return
    b.text(pad, y, m.footer_left, 9)
    b.text(W - pad + 2, y, m.footer_right, 9, color=m.footer_colour or WHITE, align="right")


def coords_text(lat, lon):
    return f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'} {abs(lon):.2f}° {'W' if lon < 0 else 'E'}"


# ----------------------------------------------------------------------------- landscape
def landscape(m, measure, name, coords, board="busy") -> Scene:
    W, H, pad = 800, 500, 28
    sc = Scene(W, H, dim=m.dim)
    b = Builder(sc, measure, TILES_L)
    if m.kind == "clock":
        return _clock_mode(b, m, W, H, pad, name, coords)
    if m.kind == "night":
        return _clock(b, m, W, H, pad, name, coords, portrait=False)
    if m.kind == "photo":
        return _photo(b, m, W, H)
    if m.kind == "christmas":
        return _christmas(b, m, W, H, pad)
    if m.kind == "flight" and board == "board2":
        return _board2(b, m, W, H, pad, coords)
    if m.kind == "flight" and board == "board3":
        return _board3(b, m, W, H, pad, coords)
    _header(b, m, W, pad, name, coords)
    raw = m.kind == "clear"
    route_h = 66 if m.route else 56
    table_h = 1 + 9 + 10 + 3 * (9 + 28)
    heights = [14, 122, route_h, table_h, 11]
    gap = (H - 26 - 22 - sum(heights)) / 4
    y_sec = 26 + 14 + gap
    # left column
    _status(b, m, pad, y_sec + 6)
    if raw:
        b.tiles("lead", pad, y_sec + 22, m.clock, "clk", 5)
    else:
        b.tiles("lead", pad, y_sec + 22, m.flight, "fx", 4, color=YELLOW)
        b.tiles("second", pad, y_sec + 68, m.aircraft.upper()[:10], "b10", 4, count=10)
    # right column
    dstyle, dgap = ("dxl", 4) if THEME == "light" else ("dx", 2)
    rx = W - pad - max(262, b.group_w(dstyle, 10, dgap) + 4)
    title = "Today so far" if raw else ("Flight type & conditions" if not m.route else "Destination & flight conditions")
    b.text(rx, y_sec + 9, title, 8.5, "semibold", 0.13)
    if raw:
        b.tiles("dest", rx, y_sec + 22, m.stat, dstyle, dgap, yellow_to=m.stat.find(" "))
    else:
        from .names import short_city
        b.tiles("dest", rx, y_sec + 22, short_city(m.dest), dstyle, dgap)
    style, lsize = ("wx", 9) if raw else ("wl", 10)
    cells = m.readout
    widths = []
    for t, v, d in cells:
        lw = b.width(t.upper(), lsize, tracking=0.18) + (14 if d else 0)
        widths.append(max(lw, b.group_w(style, len(v), 2)))
    space = (262 - sum(widths)) / max(1, len(cells) - 1)
    cell_h = 12 + (8 if lsize >= 10 else 6) + TILES_L[style][1]
    cx = rx
    for (t, v, d), w in zip(cells, widths):
        _readout_cell(b, cx, y_sec + 122 - cell_h, t, v, d, style, lsize, m.highlight)
        cx += w + space
    # route, table, footer
    y_route = y_sec + 122 + gap
    if THEME == "light":
        _route(b, m, pad, W - pad, y_route, "dxl", 58, 32, route_h, gap=4)
    else:
        _route(b, m, pad, W - pad, y_route, "ac", 54, 30, route_h)
    y_tab = y_route + route_h + gap
    if raw:
        heads = [("Flight", 136, "left"), ("Type", 90, "left"), ("To", 228, "left"), ("Seen", 136, "right"), ("Closest nm", 90, "right")]
    else:
        heads = [("Flight", 136, "left"), ("Type", 90, "left"), ("To", 228, "left"), ("Altitude ft", 136, "right"), ("Dist nm", 90, "right")]
    spec = [(6, False), (4, False), (10, False), (6, True), (4, True)]
    _table(b, m, pad, y_tab, heads, [0, 16, 16, 16, 16], spec, "tw", 3, order=(0, 2, 1, 3, 4), city_col=2)
    _footer(b, m, W, H, pad)
    return sc


# ----------------------------------------------------------------------------- portrait
def portrait(m, measure, name, coords) -> Scene:
    W, H, pad = 500, 800, 28
    sc = Scene(W, H, dim=m.dim)
    b = Builder(sc, measure, TILES_P)
    if m.kind in ("clock", "night"):
        return _clock(b, m, W, H, pad, name, coords, portrait=True)
    _header(b, m, W, pad, name, coords, portrait=True)
    raw = m.kind == "clear"
    hero_h = 12 + 10 + 100 + 26 + 12 + 10 + 44 if raw else 12 + 10 + 48 + 10 + 54
    route_h = 80 if m.route else 56
    cell_h = 12 + 8 + 31
    cond_h = 10 + 16 + cell_h * 2 + 22
    table_h = 1 + 9 + 10 + 4 * (9 + 20)
    group_h = cond_h + 26 + table_h
    heights = [30, hero_h, route_h, group_h, 11]
    gap = (H - 26 - 22 - sum(heights)) / 4
    y = 26 + 30 + gap
    cxm = W / 2
    _status(b, m, cxm, y + 6, align="center")
    if raw:
        w = b.group_w("clk", len(m.clock), 5)
        b.tiles("lead", cxm - w / 2, y + 22, m.clock, "clk", 5)
        yy = y + 22 + 100 + 26
        b.text(cxm, yy + 9, "Today so far", 9, tracking=0.18, align="center")
        w = b.group_w("dx", len(m.stat), 3)
        b.tiles("dest", cxm - w / 2, yy + 22, m.stat, "dx", 3, yellow_to=m.stat.find(" "))
    else:
        w = b.group_w("fx", len(m.flight), 4)
        b.tiles("lead", cxm - w / 2, y + 22, m.flight, "fx", 4, color=YELLOW)
        w = b.group_w("b10", 10, 4)
        b.tiles("second", cxm - w / 2, y + 22 + 48 + 10, m.aircraft.upper()[:10], "b10", 4, count=10, align="center")
    y_route = y + hero_h + gap
    _route(b, m, pad, W - pad, y_route, "ac", 62, 33, route_h)
    y_g = y_route + route_h + gap
    b.text(cxm, y_g + 8, "Today’s highlights" if raw else "Flight conditions", 10, tracking=0.22, align="center")
    yc = y_g + 10 + 16
    for row in (m.readout, m.readout2):
        if raw and len(row) == 2 or len(row) != 3:
            widths = [_cell_w(b, t, v, d, "wl", 10) for t, v, d in row]
            total = sum(widths) + 28 * (len(row) - 1)
            cx = cxm - total / 2
            for (t, v, d), w in zip(row, widths):
                _readout_cell(b, cx, yc, t, v, d, "wl", 10, m.highlight, align="center")
                cx += w + 28
        else:
            colw = (420 - 24) / 3
            gx = cxm - 210
            for i, (t, v, d) in enumerate(row):
                w = _cell_w(b, t, v, d, "wl", 10)
                _readout_cell(b, gx + i * (colw + 12) + (colw - w) / 2, yc, t, v, d, "wl", 10, m.highlight, align="center")
        yc += cell_h + 22
    y_tab = y_g + cond_h + 26
    if raw:
        heads = [("Flight", 94, "left"), ("To", 158, "left"), ("Type", 62, "left"), ("Seen", 78, "right")]
        spec = [(6, False), (10, False), (4, False), (5, True)]
    else:
        heads = [("Flight", 94, "left"), ("To", 158, "left"), ("Type", 62, "left"), ("Alt ft", 94, "right")]
        spec = [(6, False), (10, False), (4, False), (6, True)]
    _table(b, m, pad, y_tab, heads, [0, 12, 12, 12], spec, "tw", 4)
    _footer(b, m, W, H, pad)
    return sc


def _cell_w(b, t, v, d, style, size):
    return max(b.width(t.upper(), size, tracking=0.18) + (14 if d else 0), b.group_w(style, len(v), 2))


# ----------------------------------------------------------------------------- clock mode
def _clock(b: Builder, m, W, H, pad, name, coords, portrait):
    _header(b, m, W, pad, name, coords, portrait=portrait)
    cxm = W / 2
    cw = b.group_w("ck", 5, 6 if portrait else 8)
    ch = b.st["ck"][1]
    temp = m.temp.replace("-", "-")
    if portrait:
        block = ch + 44 + 22 + 42 + 44 + 22 + 42
        y = (H - block) / 2
        b.tiles("clock", cxm - cw / 2, y, m.clock, "ck", 6)
        y += ch + 44
        b.text(cxm, y + 9, "Date", 10, align="center")
        w = b.group_w("dt", 10, 3)
        b.tiles("date", cxm - w / 2, y + 22, m.date_tiles, "dt", 3, count=10)
        y += 22 + 42 + 44
        b.text(cxm, y + 9, f"{name} now", 10, align="center")
        w = b.group_w("dt", 5, 3)
        b.tiles("temp", cxm - w / 2, y + 22, temp, "dt", 3, count=5, align="right")
    else:
        block = 22 + 42 + 34 + ch
        y = (H - block) / 2 - 6
        wd, wt = b.group_w("dt", 10, 3), b.group_w("dt", 5, 3)
        x = cxm - (wd + 40 + wt) / 2
        b.text(x + wd / 2, y + 9, "Date", 10, align="center")
        b.tiles("date", x, y + 22, m.date_tiles, "dt", 3, count=10)
        x2 = x + wd + 40
        b.text(x2 + wt / 2, y + 9, f"{name} now", 10, align="center")
        b.tiles("temp", x2, y + 22, temp, "dt", 3, count=5, align="right")
        y += 22 + 42 + 34
        b.tiles("clock", cxm - cw / 2, y, m.clock, "ck", 8)
    _footer(b, m, W, H, pad, center_text=m.notice or "Night mode")
    return b.s


def _clock_mode(b: Builder, m, W, H, pad, name, coords):
    """Daytime clock: date above the time, today's tally below."""
    _header(b, m, W, pad, name, coords)
    cxm = W / 2
    ch = b.st["ck"][1]
    block = 42 + 22 + ch + 34 + 22 + 42
    y = (H - block) / 2 - 2
    dw = b.group_w("dt", len(m.date_tiles), 3)
    b.tiles("date", cxm - dw / 2, y, m.date_tiles, "dt", 3)
    y += 42 + 22
    cw = b.group_w("ck", 5, 8)
    b.tiles("clock", cxm - cw / 2, y, m.clock, "ck", 8)
    y += ch + 34
    cols = [(t, v, yl, max(b.width(t.upper(), 10), b.group_w("dt", len(v), 3))) for t, v, yl in m.clock_stats]
    x = cxm - (sum(c[3] for c in cols) + 40 * (len(cols) - 1)) / 2
    for i, (t, v, yl, w) in enumerate(cols):
        b.text(x + w / 2, y + 9, t, 10, align="center")
        tw = b.group_w("dt", len(v), 3)
        b.tiles(f"stat{i}", x + (w - tw) / 2, y + 22, v, "dt", 3, yellow_to=yl or None)
        x += w + 40
    _footer(b, m, W, H, pad, center_text="Clock mode")
    return b.s


# ----------------------------------------------------------------------------- Board 2 and Board 3
def _big_header(b: Builder, m, W, pad, coords, twelve=False):
    """OVERHEAD + coordinates on the left; date and a 20 px clock on the right."""
    top = 26
    small = 11 if twelve else 9
    b.text(pad, top + 12, "OVERHEAD", 13, "semibold", 0.34)
    b.text(pad + b.width("OVERHEAD", 13, "semibold", 0.34) + 16, top + 12, coords, small)
    x = W - pad
    if twelve:
        x -= b.text(x + 12 * 0.14, top + 13, getattr(m, "ampm", ""), 12, "semibold", 0.14, align="right") + 5
    x -= b.text(x + 2.4, top + 13, getattr(m, "clock12", "") if twelve else m.clock, 20, "semibold", 0.12, align="right") + 16
    b.text(x + 2, top + 12, m.date, small, align="right")
    return 20


def _hero(b: Builder, m, W, y, label_size, aircraft_style):
    """Centred: status line, flight number, aircraft name (always 10 tiles). Returns height."""
    _status(b, m, W / 2, y + 6, align="center", size=label_size)
    y1 = y + 12 + 22
    w = b.group_w("hf2", len(m.flight), 6)
    b.tiles("lead", W / 2 - w / 2, y1, m.flight, "hf2", 6, color=YELLOW)
    y2 = y1 + b.st["hf2"][1] + 12
    w = b.group_w(aircraft_style, 10, 6)
    b.tiles("second", W / 2 - w / 2, y2, m.aircraft.upper()[:10], aircraft_style, 6, count=10)
    return y2 + b.st[aircraft_style][1] - y


def _board2(b: Builder, m, W, H, pad, coords):
    """Board 2: big centred flight and aircraft, big airport codes, no table."""
    heights = [20, 12 + 22 + 62 + 12 + 96, 136, 11]
    gap = (H - 26 - 22 - sum(heights)) / 3
    y = 26 + _big_header(b, m, W, pad, coords) + gap
    y += _hero(b, m, W, y, 12, "ha2") + gap
    _route(b, m, pad, W - pad, y, "rt2", 96, 51, 136, gap=4, city_size=34, city_weight="bold", city_track=0.14,
           readouts=False, line_w=2, dash=(7, 6), icon=(34, 36))
    if m.route:
        _readouts(b, m, W / 2, y + 85)
    _footer(b, m, W, H, pad)
    return b.s


def _board3(b: Builder, m, W, H, pad, coords):
    """Board 3: Board 2 plus a bottom row of altitude, distance and the weather."""
    foot_h = 1 + 14 + 12 + 7 + 31
    heights = [20, 12 + 22 + 62 + 12 + 90, 96, foot_h]
    gap = (H - 26 - 22 - sum(heights)) / 3
    y = 26 + _big_header(b, m, W, pad, coords, twelve=True) + gap
    y += _hero(b, m, W, y, 13, "ha3") + gap
    _route(b, m, pad, W - pad, y, "rt3", 68, 32, 96, gap=4, city_size=26, city_weight="semibold", city_track=0.14,
           readouts=False, tile_top=0, line_w=2, dash=(7, 6), icon=(34, 36))
    y = H - 22 - foot_h
    b.s.items.append(Rect(pad, y, W - 2 * pad, 1))
    _bottom_row(b, m, pad, W - pad, y + 1 + 14)
    return b.s


def _bottom_row(b: Builder, m, x0, x1, y):
    """Five equal columns, each centred: ALT FT, DIST NM, TEMP, WIND, VIS."""
    alt = (m.alt_text or "").replace(",", "") or "----"
    cells = [("alt", "Alt ft", alt, None), ("dist", "Dist nm", m.dist_text or "--", None)]
    cells += [(t.lower(), t, v, d) for t, v, d in m.readout[:3]]
    colw = (x1 - x0) / 5
    size, tr = 11, 0.18
    w_t, h_t = b.st["wm"][0], b.st["wm"][1]
    for i, (kind, title, value, dot) in enumerate(cells):
        cx = x0 + colw * (i + 0.5)
        icon = 0
        if kind == "alt" and m.vs:
            icon = 8 + 6
        elif kind == "dist" and m.bearing is not None:
            icon = 9 + 6
        elif dot:
            icon = 7 + 6
        lw = icon + b.width(title.upper(), size, tracking=tr) - size * tr
        lx = cx - lw / 2
        cy = y + 6
        if kind == "alt" and m.vs:
            b.s.items.append(Poly(_arrow_updown(lx, cy + 4, m.vs == "up")))
        elif kind == "dist" and m.bearing is not None:
            b.s.items.append(Poly(_arrow_dir(lx + 4.5, cy, m.bearing)))
        elif dot:
            b.s.items.append(Dot(lx + 3.5, cy, 3.5, dot))
        b.text(lx + icon, cy + size * 0.36, title, size, tracking=tr)
        # tiles; a decimal point gets a narrow tile
        widths = [11 if (kind == "dist" and ch == ".") else w_t for ch in value]
        tw = sum(widths) + 2 * (len(value) - 1)
        tx = cx - tw / 2
        ty = y + 12 + 7
        for j, (ch, cw) in enumerate(zip(value, widths)):
            b.s.tiles.append(Tile(f"b3-{kind}/{len(value)}/{j}", tx, ty, cw, h_t, b.st["wm"][2], b.st["wm"][3], ch, WHITE))
            tx += cw + 2


# ----------------------------------------------------------------------------- Photo screen
PHOTO_FILE = "photo.jpg"   # lives in ~/.overhead on the Pi (not in GitHub)
PHOTO_DIR = "photos"       # ~/.overhead/photos: several photos, shown in turn
PHOTO_SECONDS = 60         # how long each photo stays up
PHOTO_TYPES = (".jpg", ".jpeg", ".png")


def photo_list() -> list:
    """The photos to show: everything in ~/.overhead/photos (A to Z), else the single ~/.overhead/photo.jpg."""
    from . import config
    folder = config.STATE_DIR / PHOTO_DIR
    try:
        many = sorted(p for p in folder.iterdir() if p.suffix.lower() in PHOTO_TYPES and not p.name.startswith("."))
    except OSError:
        many = []
    if many:
        return many
    one = config.STATE_DIR / PHOTO_FILE
    return [one] if one.exists() else []


def _photo(b: Builder, m, W, H, now: float | None = None):
    """A family photo filling the whole screen (cropped to fit, never stretched); with several, a new one each minute."""
    import os
    import time
    photos = photo_list()
    path = photos[int((time.time() if now is None else now) // PHOTO_SECONDS) % len(photos)] if photos else None
    try:
        stamp = os.path.getmtime(path)
    except (OSError, TypeError):
        b.text(W / 2, H / 2 - 6, "No photo yet", 16, "semibold", 0.2, align="center")
        b.text(W / 2, H / 2 + 18, "See the photo steps in the project brief", 10, align="center")
        return b.s
    b.s.items.append(Picture(str(path), 0, 0, W, H, stamp))
    return b.s


# ----------------------------------------------------------------------------- Merry Christmas (shown once)
def _christmas(b: Builder, m, W, H, pad):
    """MERRY / CHRISTMAS / MOM in big tiles that flip in; MOM in the accent colour."""
    b.text(pad, 26 + 12, "OVERHEAD", 13, "semibold", 0.34)
    b.text(W - pad + 2.4, 26 + 12, m.date.split(", ")[-1].upper() if m.date else "", 11, align="right")
    rows = ("MERRY", "CHRISTMAS", "MOM")
    th, gap, rgap = b.st["xm"][1], 8, 18
    y = (H - (len(rows) * th + (len(rows) - 1) * rgap)) / 2
    for r, word in enumerate(rows):
        w = b.group_w("xm", len(word), gap)
        b.tiles(f"xmas{r}", W / 2 - w / 2, y, word, "xm", gap, color=YELLOW if word == "MOM" else WHITE)
        y += th + rgap
    return b.s
