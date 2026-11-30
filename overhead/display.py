"""Puts frames on the screen with pygame. Only tiles that are moving get redrawn."""
from __future__ import annotations

import os

import pygame
from PIL import Image

from .animate import Animator
from .render_pil import Painter

Q_STEPS = 10  # flap positions per flip (cached, so repeated letters cost nothing)


def _to_surface(img: Image.Image) -> pygame.Surface:
    return pygame.image.frombuffer(img.tobytes(), img.size, "RGB").convert()


class Display:
    def __init__(self, windowed: tuple[int, int] | None = None, portrait_rotation: int = 90):
        if not windowed:
            os.environ.setdefault("SDL_VIDEODRIVER", "kmsdrm")
        pygame.display.init()
        pygame.mouse.set_visible(False)
        if windowed:
            self.screen = pygame.display.set_mode(windowed)
            pygame.display.set_caption("Overhead — preview (o: orientation, c: clock, q: quit)")
        else:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        self.sw, self.sh = self.screen.get_size()
        self.rot = portrait_rotation
        self.portrait = False
        self.scene = None
        self.anim = Animator()
        self.painter = None
        self._cache = {}
        self.ox = self.oy = 0
        self.lw = self.lh = 0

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
            surf = self._cache[key] = self._rotate(_to_surface(img))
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
            self._paint_all(now)

    def _paint_all(self, now: float) -> None:
        sc = self.scene
        bg = _to_surface(self.painter.background(sc))
        self.screen.fill((0, 0, 0))
        self.screen.blit(self._rotate(bg), self._place(0, 0, bg.get_width(), bg.get_height()))
        for t in sc.tiles:
            self._draw_tile(t, now, force=True)
        pygame.display.flip()

    def _draw_tile(self, t, now: float, force: bool = False):
        st = self.anim.state(t.key, now)
        if st[0] == "still":
            if not force and getattr(t, "_last", None) == ("still", st[1]):
                return None
            key = ("still", st[1])
            surf = self._tile_surface((t.w, t.h, t.font, t.radius), st[1], "", -1, t.color, self.scene.dim, t)
        else:
            qi = min(Q_STEPS - 1, int(st[3] * Q_STEPS))
            key = ("flip", st[1], st[2], qi)
            if not force and getattr(t, "_last", None) == key:
                return None
            surf = self._tile_surface((t.w, t.h, t.font, t.radius), st[1], st[2], qi, t.color, self.scene.dim, t)
        t._last = key
        k = self.painter.k
        x, y = round(t.x * k), round(t.y * k)
        w, h = self.painter.tile_size(t)
        pos = self._place(x, y, w, h)
        self.screen.blit(surf, pos)
        return pygame.Rect(pos, surf.get_size())

    def tick(self, now: float) -> None:
        if not self.scene or not self.anim.busy:
            return
        rects = [r for r in (self._draw_tile(t, now) for t in self.scene.tiles) if r]
        if rects:
            pygame.display.update(rects)
