"""Soft drop shadow for a rounded rect of any width.

The blur is computed once, for a narrow panel, and a full-resolution shadow
for the current width is assembled from three slices (left cap, stretched
middle column, right cap). That assembled shadow already has the panel's
shape cut out of it, so each frame is a single untransformed mask, with no
clip to rasterize: the panel is translucent and must not be darkened from
below.
"""
import cairo

from ..core.geometry import Rect, rounded_rect
from .blur import box_blur

DOWNSCALE = 4


def _mask(cr, surface):
    pat = cairo.SurfacePattern(surface)
    pat.set_filter(cairo.FILTER_GOOD)
    pat.set_extend(cairo.EXTEND_PAD)
    cr.mask(pat)


def _paint_slice(cr, surface, clip, origin, scale):
    cr.save()
    cr.rectangle(*clip)
    cr.clip()
    cr.translate(*origin)
    cr.scale(*scale)
    _mask(cr, surface)
    cr.restore()


class Shadow:
    def __init__(self, style, height, radius):
        self.style = style
        self.h = height
        self.radius = radius
        self.pad = int(style.blur)
        self.w0 = 4 * radius
        self.full_w = self.w0 + 2 * self.pad
        self.surf = self._blurred_rect()
        self.col = self._middle_column()
        self._cache = (None, None)  # (width, assembled A8 surface)

    def _blurred_rect(self):
        sw, sh = self.full_w // DOWNSCALE, (self.h + 2 * self.pad) // DOWNSCALE
        surf = cairo.ImageSurface(cairo.FORMAT_A8, sw, sh)
        cr = cairo.Context(surf)
        cr.scale(1 / DOWNSCALE, 1 / DOWNSCALE)
        rounded_rect(cr, Rect(self.pad, self.pad, self.w0, self.h), self.radius)
        cr.fill()
        surf.flush()
        data = bytearray(surf.get_data())
        # A CSS blur of N px is a gaussian of sigma N/2.
        sigma = self.style.blur / 2 / DOWNSCALE
        box_blur(data, sw, sh, surf.get_stride(), 1, radius=max(1, round(sigma)))
        surf.get_data()[:] = data
        surf.mark_dirty()
        return surf

    def _middle_column(self):
        src, sh = self.surf, self.surf.get_height()
        col = cairo.ImageSurface(cairo.FORMAT_A8, 1, sh)
        sdata, cdata, mid = src.get_data(), col.get_data(), src.get_width() // 2
        for y in range(sh):
            cdata[y * col.get_stride()] = sdata[y * src.get_stride() + mid]
        col.mark_dirty()
        return col

    def _assemble(self, w):
        """Full-size shadow for a panel `w` wide, panel shape cut out."""
        pad, ds, half = self.pad, DOWNSCALE, self.full_w / 2
        total_w, total_h = int(w) + 2 * pad, self.h + 2 * pad
        surf = cairo.ImageSurface(cairo.FORMAT_A8, total_w, total_h)
        cr = cairo.Context(surf)
        cap = min(half, total_w / 2)
        _paint_slice(cr, self.surf, (0, 0, cap, total_h), (0, 0), (ds, ds))
        _paint_slice(cr, self.surf, (total_w - cap, 0, cap, total_h), (total_w - self.full_w, 0), (ds, ds))
        mid_w = total_w - 2 * half
        if mid_w > 0:
            _paint_slice(cr, self.col, (half, 0, mid_w, total_h), (half, 0), (mid_w, ds))
        cr.set_operator(cairo.OPERATOR_CLEAR)
        rounded_rect(cr, Rect(pad, pad - self.style.offset_y, w, self.h), self.radius)
        cr.fill()
        return surf

    def prepare(self, width):
        width = int(width)
        if self._cache[0] != width:
            self._cache = (width, self._assemble(width))

    def paint(self, cr, rect):
        self.prepare(rect.w)
        cr.set_source_rgba(0, 0, 0, self.style.alpha)
        # Whole-pixel offsets keep pixman on its untransformed fast path.
        cr.mask_surface(self._cache[1], round(rect.x - self.pad), round(rect.y + self.style.offset_y - self.pad))
