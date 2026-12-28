"""Drawing with Pillow: fonts, the static board, tile faces and flap frames.

Pillow does all the detailed drawing (it's exact and works the same on a Mac and the Pi).
The Pi's display code only copies these small pictures to the screen, which keeps it fast.
"""
from __future__ import annotations

import functools
import pathlib

from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import config
from .layout import BLACK as BG, Dashed, Dot, Picture, Plane, Poly, Rect, Scene, Text, Tile, TILE_BG

FONT_DIR = config.ROOT / "fonts"
FONT_FILES = {
    "tile": ["BarlowCondensed-SemiBold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"],
    "tile-bold": ["BarlowCondensed-Bold.ttf", "BarlowCondensed-SemiBold.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"],
    "medium": ["Inter-Medium.ttf", "Inter-Medium.otf", "/usr/share/fonts/opentype/inter/Inter-Medium.otf"],
    "semibold": ["Inter-SemiBold.ttf", "Inter-SemiBold.otf", "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"],
    "bold": ["Inter-Bold.otf", "/usr/share/fonts/opentype/inter/Inter-Bold.otf", "Inter-SemiBold.otf"],
}
# plane icon (Material 'flight', turned to point right), 24 x 24 units
PLANE = [(21, 16), (21, 14), (13, 9), (13, 3.5), (12.5, 2.2), (11.5, 2), (10.5, 2.2), (10, 3.5), (10, 9), (2, 14),
         (2, 16), (10, 13.5), (10, 19), (8, 20.5), (8, 22), (11.5, 21), (15, 22), (15, 20.5), (13, 19), (13, 13.5)]
PLANE = [(24 - y, x) for x, y in PLANE]


def _font_path(kind: str) -> str:
    for name in FONT_FILES[kind]:
        p = pathlib.Path(name) if name.startswith("/") else FONT_DIR / name
        if p.exists():
            return str(p)
    raise FileNotFoundError(f"No font for {kind}: run fonts/get-fonts.sh")


@functools.lru_cache(maxsize=256)
def font(kind: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(_font_path(kind), max(1, px))


# Colour themes. The layout is written in the original dark colours; a theme swaps them as they are drawn.
THEMES = {
    "dark": {},
    "light": {"#FFFFFF": "#1F2E45",   # text and lines -> deep navy
              "#000000": "#D5DDE7",   # background -> soft blue-grey
              "#161616": "#E1E7EE",   # tiles -> a little lighter than the background
              "#F5C518": "#3F5F87",   # yellow accent -> deep blue
              # status dots, darkened so they stand out on the light background
              "#30D158": "#1A7F37",   # green
              "#F5C519": "#A3650F",   # amber (warnings, medevac)
              "#FF453A": "#C62828",   # red
              "#4D8DFF": "#1F5FD1"},  # blue (military)
    # light theme at night (NIGHT MODE): deep night-blue, so the screen isn't a bright panel in the dark
    "light-night": {"#FFFFFF": "#9FB0C6",   # text -> soft blue-grey
                    "#000000": "#141B26",   # background -> deep navy
                    "#161616": "#1D2634",   # tiles -> a little lighter navy
                    "#F5C518": "#6E8DB6"},  # accent -> muted blue
}
PALETTE: dict[str, str] = {}
SEAM = {"dark": 1.0, "light": 0.0, "light-night": 0.0}   # line between a tile's top and bottom half, in design px (0 = none)
_seam = [1.0]


CURRENT = ["dark"]   # the theme in use


def set_theme(name: str) -> None:
    CURRENT[0] = (name or "dark").lower()
    PALETTE.clear()
    PALETTE.update(THEMES.get((name or "dark").lower(), {}))
    _seam[0] = SEAM.get((name or "dark").lower(), 1.0)
    from . import layout
    layout.THEME = (name or "dark").lower().split("-")[0]   # "light-night" lays out like "light"
    _face_cache_clear()


def rgb(hex_colour: str, dim: float = 1.0) -> tuple[int, int, int]:
    h = PALETTE.get(hex_colour.upper(), hex_colour).lstrip("#")
    return tuple(int(int(h[i:i + 2], 16) * dim) for i in (0, 2, 4))


def measure(text: str, size: float, weight: str = "medium", tracking: float = 0.22) -> float:
    """Width in design px (measured at 10x for accuracy)."""
    f = font(weight, int(round(size * 10)))
    return (sum(f.getlength(ch) for ch in text) / 10) + len(text) * tracking * size


SS = 4  # supersampling for smooth round edges (PIL draws circles and shapes without anti-aliasing)


@functools.lru_cache(maxsize=256)
def _round_mask(w: int, h: int, radius: int) -> Image.Image:
    big = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(big).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=radius * SS, fill=255)
    return big.reduce(SS)


def _rect(d, x0, y0, x1, y1, fill) -> None:
    """Rectangle that is skipped (instead of crashing) when it is less than a pixel wide or tall."""
    if x1 >= x0 and y1 >= y0:
        d.rectangle([x0, y0, x1, y1], fill=fill)


def _smooth(img: Image.Image, box: tuple, colour: tuple, draw) -> None:
    """Draw a shape anti-aliased: draw(d, ox, oy, s) paints white on a 4x mask; the result is pasted in colour."""
    x0, y0 = int(box[0]) - 1, int(box[1]) - 1
    x1, y1 = int(box[2]) + 2, int(box[3]) + 2
    w, h = x1 - x0, y1 - y0
    big = Image.new("L", (w * SS, h * SS), 0)
    draw(ImageDraw.Draw(big), x0, y0, SS)
    mask = big.reduce(SS)
    img.paste(Image.new("RGB", (w, h), colour), (x0, y0), mask)


class Painter:
    def __init__(self, scale: float):
        self.k = scale

    # --- photos -----------------------------------------------------------
    _pics: dict = {}

    def _picture(self, img, it, dim: float) -> None:
        """Fill the box with the photo: scaled to cover it and centred (no stretching), dimmed like the board."""
        k = self.k
        w, h = max(1, round(it.w * k)), max(1, round(it.h * k))
        key = (it.path, it.stamp, w, h)
        pic = Painter._pics.get(key)
        if pic is None:
            try:
                raw = Image.open(it.path)
                raw.draft("RGB", (w, h))            # big camera photos: decode at a smaller size (fast on the Pi)
                src = ImageOps.exif_transpose(raw).convert("RGB")
            except (OSError, ValueError):
                return
            pic = ImageOps.fit(src, (w, h), Image.LANCZOS)
            Painter._pics.clear()            # keep only the current photo in memory
            Painter._pics[key] = pic
        if dim < 0.999:
            pic = pic.point(lambda v: int(v * dim))
        img.paste(pic, (round(it.x * k), round(it.y * k)))

    # --- static layer -----------------------------------------------------
    def background(self, sc: Scene) -> Image.Image:
        k = self.k
        img = Image.new("RGB", (round(sc.width * k), round(sc.height * k)), rgb(BG, sc.dim))
        d = ImageDraw.Draw(img)
        for it in sc.items:
            if isinstance(it, Picture):
                self._picture(img, it, sc.dim)
                d = ImageDraw.Draw(img)
                continue
            if isinstance(it, Text):
                self._text(d, it, sc.dim)
            elif isinstance(it, Rect):
                _rect(d, it.x * k, it.y * k, (it.x + it.w) * k - 1, (it.y + it.h) * k - 1, rgb(it.color, sc.dim))
            elif isinstance(it, Dashed):
                x, y = it.x1, it.y
                while x < it.x2:
                    x2 = min(it.x2, x + it.dash)
                    th = getattr(it, "thick", 1) / 2
                    _rect(d, x * k, (y - th) * k, x2 * k - 1, (y + th) * k - 1, rgb(it.color, sc.dim))
                    x += it.dash + it.gap
            elif isinstance(it, Dot):
                box = ((it.cx - it.r) * k, (it.cy - it.r) * k, (it.cx + it.r) * k, (it.cy + it.r) * k)
                _smooth(img, box, rgb(it.color, sc.dim),
                        lambda dd, ox, oy, s, b=box: dd.ellipse([(b[0] - ox) * s, (b[1] - oy) * s, (b[2] - ox) * s, (b[3] - oy) * s], fill=255))
            elif isinstance(it, Poly):
                pts = [(x * k, y * k) for x, y in it.points]
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                _smooth(img, (min(xs), min(ys), max(xs), max(ys)), rgb(it.color, sc.dim),
                        lambda dd, ox, oy, ss, p=pts: dd.polygon([((x - ox) * ss, (y - oy) * ss) for x, y in p], fill=255))
            elif isinstance(it, Plane) and it.heli:
                r = it.size / 2
                box = ((it.cx - r) * k, (it.cy - r) * k, (it.cx + r) * k, (it.cy + r) * k)
                d.rectangle([int(box[0]), int(box[1]), int(box[2]) + 1, int(box[3]) + 1], fill=rgb(BG, sc.dim))
                s = it.size / 24
                X = lambda v: (it.cx - r + v * s) * k
                Y = lambda v: (it.cy - r + v * s) * k

                def heli(dd, ox, oy, ss):
                    q = lambda x0, y0, x1, y1: [(X(x0) - ox) * ss, (Y(y0) - oy) * ss, (X(x1) - ox) * ss, (Y(y1) - oy) * ss]

                    def bar(x0, y0, x1, y1):   # a part with fully rounded ends
                        b = q(x0, y0, x1, y1)
                        dd.rounded_rectangle(b, radius=min(b[2] - b[0], b[3] - b[1]) / 2, fill=255)
                    bar(3, 4, 20, 5.6)           # rotor
                    bar(11, 5, 12.4, 8.5)        # mast
                    dd.ellipse(q(6.8, 8, 19.2, 15.6), fill=255)     # cabin
                    bar(1.5, 10.6, 9, 12.4)      # tail boom
                    bar(1, 8, 2.8, 13)           # tail fin
                    bar(9.5, 15, 10.7, 17.6)     # skid struts
                    bar(15, 15, 16.2, 17.6)
                    bar(7.5, 17.2, 19, 18.6)     # skid
                _smooth(img, box, rgb(it.color, sc.dim), heli)
            elif isinstance(it, Plane):
                r = it.size / 2
                box = ((it.cx - r) * k, (it.cy - r) * k, (it.cx + r) * k, (it.cy + r) * k)
                d.rectangle([int(box[0]), int(box[1]), int(box[2]) + 1, int(box[3]) + 1], fill=rgb(BG, sc.dim))
                s = it.size / 24
                pts = [((it.cx - r + x * s) * k, (it.cy - r + y * s) * k) for x, y in PLANE]
                _smooth(img, box, rgb(it.color, sc.dim),
                        lambda dd, ox, oy, ss, p=pts: dd.polygon([((x - ox) * ss, (y - oy) * ss) for x, y in p], fill=255))
        return img

    def _text(self, d: ImageDraw.ImageDraw, t: Text, dim: float) -> None:
        k = self.k
        f = font(t.weight, int(round(t.size * k)))
        track = t.tracking * t.size * k
        width = sum(f.getlength(ch) for ch in t.text) + track * len(t.text)
        x = t.x * k
        if t.align == "right":
            x -= width
        elif t.align == "center":
            x -= width / 2 - track / 2
        y = t.y * k
        col = rgb(t.color, dim)
        for ch in t.text:
            d.text((x, y), ch, font=f, fill=col, anchor="ls")
            x += f.getlength(ch) + track

    # --- tiles ---------------------------------------------------------------
    def tile_size(self, t: Tile) -> tuple[int, int]:
        return round(t.w * self.k), round(t.h * self.k)

    @functools.lru_cache(maxsize=2048)
    def _face(self, w: int, h: int, radius: int, font_px: int, ch: str, colour: tuple, bg: tuple, tile: tuple, kind: str = "tile") -> Image.Image:
        img = Image.new("RGB", (w, h), bg)
        img.paste(Image.new("RGB", (w, h), tile), (0, 0), _round_mask(w, h, radius))
        d = ImageDraw.Draw(img)
        if ch.strip():
            d.text((w / 2, h / 2), ch, font=font(kind, font_px), fill=colour, anchor="mm")
        return img

    def face(self, t: Tile, ch: str | None = None, dim: float = 1.0) -> Image.Image:
        w, h = self.tile_size(t)
        return self._face(w, h, max(1, round(t.radius * self.k)), round(t.font * self.k), ch if ch is not None else t.char,
                          rgb(t.color, dim), rgb(BG, dim), rgb(TILE_BG, dim),
                          "tile-bold" if getattr(t, "bold", False) else "tile")

    def flap_frame(self, t: Tile, cur: str, nxt: str, q: float, dim: float = 1.0) -> Image.Image:
        """One animation frame of a flap turning from `cur` to `nxt`; q runs 0..1."""
        a, b = self.face(t, cur, dim), self.face(t, nxt, dim)
        w, h = a.size
        mid = h // 2
        out = Image.new("RGB", (w, h))
        out.paste(b.crop((0, 0, w, mid)), (0, 0))              # new top, revealed behind the falling flap
        out.paste(a.crop((0, mid, w, h)), (0, mid))            # old bottom, until the new flap lands
        if q < 0.5:                                            # old top half folds down to the hinge
            fh = max(1, round(mid * (1 - (q / 0.5) ** 2)))
            out.paste(a.crop((0, 0, w, mid)).resize((w, fh)), (0, mid - fh))
        else:                                                  # new bottom half swings down from the hinge
            fh = max(1, round((h - mid) * (1 - (1 - (q - 0.5) / 0.5) ** 2)))
            out.paste(b.crop((0, mid, w, h)).resize((w, fh)), (0, mid))
        self.hinge(out, dim)
        return out

    def hinge(self, img: Image.Image, dim: float = 1.0) -> None:
        if _seam[0] <= 0:
            return
        w, h = img.size
        th = max(1, round(self.k * _seam[0]))
        ImageDraw.Draw(img).rectangle([0, h // 2 - th // 2, w - 1, h // 2 - th // 2 + th - 1], fill=rgb(BG, dim))

    def tile_still(self, t: Tile, ch: str | None = None, dim: float = 1.0) -> Image.Image:
        img = self.face(t, ch, dim).copy()
        self.hinge(img, dim)
        return img

    # --- whole frame (screenshots and tests) ---------------------------------------
    def frame(self, sc: Scene, chars: dict | None = None) -> Image.Image:
        img = self.background(sc)
        for t in sc.tiles:
            ch = (chars or {}).get(t.key, t.char)
            img.paste(self.tile_still(t, ch, sc.dim), (round(t.x * self.k), round(t.y * self.k)))
        return img




def _face_cache_clear() -> None:
    try:
        Painter._face.cache_clear()
    except NameError:   # called before the class exists
        pass
