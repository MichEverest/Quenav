import math

import cairo


class FrameBuffer:
    def __init__(self):
        self._surface = None
        self._scale = 1
        self._area = (0, 0, 0, 0)

    def _ensure(self, w, h, scale):
        s = self._surface
        if s is None or self._scale != scale or s.get_width() < w * scale or s.get_height() < h * scale:
            self._surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(w * scale) + 64, math.ceil(h * scale))
            self._surface.set_device_scale(scale, scale)
            self._scale = scale
        return self._surface

    def begin(self, window_cr, scale):
        x0, y0, x1, y1 = window_cr.clip_extents()
        x, y = math.floor(x0), math.floor(y0)
        w, h = math.ceil(x1) - x, math.ceil(y1) - y
        self._area = (x, y, w, h)
        cr = cairo.Context(self._ensure(w, h, scale))
        cr.rectangle(0, 0, w, h)
        cr.clip()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.translate(-x, -y)
        return cr

    def blit(self, window_cr):
        x, y, w, h = self._area
        window_cr.rectangle(x, y, w, h)
        window_cr.set_operator(cairo.OPERATOR_SOURCE)
        window_cr.set_source_surface(self._surface, x, y)
        window_cr.fill()
