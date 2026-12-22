# Minimal pygame stand-in (backed by Pillow) for testing the display code without a screen.
from PIL import Image
FULLSCREEN = 1; QUIT = 2; KEYDOWN = 3; K_q = 113; K_ESCAPE = 27; K_o = 111; K_c = 99
class Rect:
    def __init__(self, pos, size): self.x, self.y = pos; self.w, self.h = size
class Surface:
    def __init__(self, img): self.img = img
    def convert(self): return self
    def get_width(self): return self.img.width
    def get_height(self): return self.img.height
    def get_size(self): return self.img.size
    def blit(self, s, pos):
        a = getattr(s, "alpha", None)
        if a is None:
            self.img.paste(s.img, (int(pos[0]), int(pos[1])))
        else:
            box = (int(pos[0]), int(pos[1]), int(pos[0]) + s.img.width, int(pos[1]) + s.img.height)
            self.img.paste(Image.blend(self.img.crop(box), s.img, a / 255), box[:2])
    def copy(self): return Surface(self.img.copy())
    def set_alpha(self, a): self.alpha = a
    def fill(self, c): self.img.paste(c, (0, 0, *self.img.size))
class _Image:
    @staticmethod
    def frombuffer(buf, size, mode): return Surface(Image.frombytes("RGB", size, bytes(buf)))
image = _Image()
class _Transform:
    @staticmethod
    def rotate(s, deg): return Surface(s.img.rotate(deg, expand=True))
transform = _Transform()
class _Display:
    size = (1920, 1200); screen = None; updates = 0
    def init(self): pass
    def set_mode(self, size, flags=0):
        _Display.screen = Surface(Image.new("RGB", size if size != (0, 0) else self.size)); return _Display.screen
    def set_caption(self, t): pass
    def flip(self): _Display.updates += 1
    def update(self, rects): _Display.updates += 1
display = _Display()
class _Mouse:
    def set_visible(self, v): pass
mouse = _Mouse()
