"""Puts frames on the screen with pygame. Only tiles that are moving get redrawn."""
from __future__ import annotations

import os
import time

import pygame
from PIL import Image

from .animate import Animator
from . import render_pil
from .render_pil import Painter

Q_STEPS = 10  # flap positions per flip (cached, so repeated letters cost nothing)
FADE_SECONDS = 1.0  # cross-fade between photos


def _photo_path(scene) -> str | None:
    from .layout import Picture
    for it in getattr(scene, "items", []):
        if isinstance(it, Picture):
            return it.path
    return None


def _to_surface(img: Image.Image, fmt: pygame.Surface | None = None) -> pygame.Surface:
    surf = pygame.image.frombuffer(img.tobytes(), img.size, "RGB")
    return surf.convert(fmt) if fmt is not None else surf.convert()


class FrameBuffer:
    """Writes straight to /dev/fb0. Used when the Pi's graphics stack (EGL) won't start for pygame."""

    def __init__(self, dev: str = "/dev/fb0"):
        import mmap
        name = os.path.basename(dev)
        sysfs = f"/sys/class/graphics/{name}"
        def read(f):
            with open(f"{sysfs}/{f}") as fh:
                return fh.read().strip()
        self.w, self.h = (int(v) for v in read("virtual_size").split(","))
        self.bpp = int(read("bits_per_pixel"))
        self.stride = int(read("stride"))
        self.fd = os.open(dev, os.O_RDWR)
        self.mm = mmap.mmap(self.fd, self.stride * self.h)

    def surface(self) -> pygame.Surface:
        if self.bpp == 16:
            return pygame.Surface((self.w, self.h), 0, 16, (0xF800, 0x07E0, 0x001F, 0))
        return pygame.Surface((self.w, self.h), 0, 32, (0xFF0000, 0x00FF00, 0x0000FF, 0))

    def push(self, surf: pygame.Surface, rects=None) -> None:
        bpp = surf.get_bytesize()
        pitch = surf.get_pitch()
        buf = memoryview(surf.get_buffer())
        try:
            if rects is None:
                rects = [pygame.Rect(0, 0, self.w, self.h)]
            for r in rects:
                r = r.clip(pygame.Rect(0, 0, self.w, self.h))
                if r.width <= 0 or r.height <= 0:
                    continue
                n = r.width * bpp
                if r.x == 0 and r.width == self.w and pitch == self.stride:
                    a, b = r.y * pitch, (r.y + r.height) * pitch
                    self.mm[a:b] = buf[a:b]
                    continue
                for y in range(r.y, r.y + r.height):
                    s = y * pitch + r.x * bpp
                    f = y * self.stride + r.x * bpp
                    self.mm[f:f + n] = buf[s:s + n]
        finally:
            buf.release()


class Display:
    def __init__(self, windowed: tuple[int, int] | None = None, portrait_rotation: int = 90):
        self.fb = None
        if not windowed:
            os.environ.setdefault("SDL_VIDEODRIVER", "kmsdrm")
        pygame.display.init()
        pygame.mouse.set_visible(False)
        if windowed:
            self.screen = pygame.display.set_mode(windowed)
            pygame.display.set_caption("Overhead — preview (c: next screen, q: quit)")
        else:
            try:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            except pygame.error as err:
                # Raspberry Pi OS Lite sometimes can't start EGL for SDL: draw to the framebuffer instead.
                print(f"Screen via SDL failed ({err}); using /dev/fb0", flush=True)
                pygame.display.quit()
                os.environ["SDL_VIDEODRIVER"] = "dummy"
                pygame.display.init()
                pygame.display.set_mode((1, 1))
                self.fb = FrameBuffer()
                self.screen = self.fb.surface()
                print(f"Framebuffer {self.fb.w}x{self.fb.h} at {self.fb.bpp} bits", flush=True)
        self.sw, self.sh = self.screen.get_size()
        self.rot = portrait_rotation
        self.portrait = False
        self.scene = None
        self.anim = Animator()
        self.painter = None
        self._cache = {}
        self.ox = self.oy = 0
        self.lw = self.lh = 0
        self._last_full = 0.0

    def _surf(self, img: Image.Image) -> pygame.Surface:
        return _to_surface(img, self.screen if self.fb else None)

    def _present(self, rects=None) -> None:
        if self.fb:
            self.fb.push(self.screen, rects)
        elif rects is None:
            pygame.display.flip()
        else:
            pygame.display.update(rects)

    # -- geometry ---------------------------------------------------------------
    def _setup(self, scene) -> None:
        self.portrait = scene.height > scene.width
        lw, lh = (self.sh, self.sw) if self.portrait else (self.sw, self.sh)
        k = min(lw / scene.width, lh / scene.height)
        if self.painter is None or abs(self.painter.k - k) > 1e-6:
            self.painter = Painter(k)
        self._cache = {}   # tiles are stored already rotated, so start afresh on every change
        self.lw, self.lh = lw, lh
        self.ox = round((lw - scene.width * k) / 2)      # bars if the screen shape differs (1080p fallback)
        self.oy = round((lh - scene.height * k) / 2)

    def _place(self, x: int, y: int, w: int, h: int) -> tuple[int, int]:
        """Logical (as drawn) position -> physical screen position."""
        x, y = x + self.ox, y + self.oy
        if not self.portrait:
            return x, y
        if self.rot == 90:          # clockwise
            return self.lh - y - h, x
        return y, self.lw - x - w   # 270

    def _rotate(self, surf: pygame.Surface) -> pygame.Surface:
        if not self.portrait:
            return surf
        return pygame.transform.rotate(surf, -90 if self.rot == 90 else 90)

    def _tile_surface(self, dims, cur: str, nxt: str, qi: int, colour: str, dim: float, tile) -> pygame.Surface:
        key = (dims, cur, nxt, qi, colour, dim)
        surf = self._cache.get(key)
        if surf is None:
            if len(self._cache) > 6000:
                self._cache.clear()
            if qi < 0:
                img = self.painter.tile_still(tile, cur, dim)
            else:
                img = self.painter.flap_frame(tile, cur, nxt, (qi + 0.5) / Q_STEPS, dim)
            surf = self._cache[key] = self._rotate(self._surf(img))
        return surf

    # -- scenes -----------------------------------------------------------------------
    def show(self, scene, now: float) -> None:
        layout_sig = (scene.width, scene.height, tuple((t.key, round(t.x, 1), round(t.y, 1)) for t in scene.tiles))
        static_sig = (repr(scene.items), scene.dim)
        old = self.scene
        fresh = old is None or old._layout_sig != layout_sig
        scene._layout_sig, scene._static_sig = layout_sig, static_sig
        if old is None or (old.width, old.height) != (scene.width, scene.height):
            self._setup(scene)
        self.anim.update(scene.tiles, now, fresh=fresh)
        self.scene = scene
        if fresh or old._static_sig != static_sig:
            a, b = _photo_path(old) if old else None, _photo_path(scene)
            self._paint_all(now, fade=bool(old and b and a != b))   # a photo appears (new photo, or arriving from another screen): fade it in

    def _paint_all(self, now: float, fade: bool = False) -> None:
        sc = self.scene
        before = self.screen.copy() if fade else None
        bg = self._surf(self.painter.background(sc))
        self.screen.fill(render_pil.rgb("#000000", sc.dim))
        self.screen.blit(self._rotate(bg), self._place(0, 0, bg.get_width(), bg.get_height()))
        for t in sc.tiles:
            self._draw_tile(t, now, force=True)
        if before is not None:
            after = self.screen.copy()
            start = time.monotonic()
            while True:                      # as many steps as the Pi can draw in about a second
                f = min(1.0, (time.monotonic() - start) / FADE_SECONDS)
                if f >= 1.0:
                    break
                self.screen.blit(before, (0, 0))
                after.set_alpha(int(255 * f))
                self.screen.blit(after, (0, 0))
                self._present()
            after.set_alpha(None)
            self.screen.blit(after, (0, 0))
        self._present()
        self._last_full = time.time() if before is not None else now

    def _draw_tile(self, t, now: float, force: bool = False):
        st = self.anim.state(t.key, now)
        if st[0] == "still":
            if not force and getattr(t, "_last", None) == ("still", st[1]):
                return None
            key = ("still", st[1])
            surf = self._tile_surface((t.w, t.h, t.font, t.radius, t.bold), st[1], "", -1, t.color, self.scene.dim, t)
        else:
            qi = min(Q_STEPS - 1, int(st[3] * Q_STEPS))
            key = ("flip", st[1], st[2], qi)
            if not force and getattr(t, "_last", None) == key:
                return None
            surf = self._tile_surface((t.w, t.h, t.font, t.radius, t.bold), st[1], st[2], qi, t.color, self.scene.dim, t)
        t._last = key
        k = self.painter.k
        x, y = round(t.x * k), round(t.y * k)
        w, h = self.painter.tile_size(t)
        pos = self._place(x, y, w, h)
        self.screen.blit(surf, pos)
        return pygame.Rect(pos, surf.get_size())

    def tick(self, now: float) -> None:
        if self.fb and self.scene and now - self._last_full > 60:
            self._present()          # repaint everything once a minute, in case console text drew over it
            self._last_full = now
        if not self.scene or not self.anim.busy:
            return
        rects = [r for r in (self._draw_tile(t, now) for t in self.scene.tiles) if r]
        if rects:
            self._present(rects)
