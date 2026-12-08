import cairo
from gi.repository import Gdk, GdkPixbuf

from ..core.anim import now_ms

DOWNSCALE = 8
SATURATION = 1.5


def _soften(pb):
    w, h = pb.get_width(), pb.get_height()
    small = pb.scale_simple(max(1, w // DOWNSCALE), max(1, h // DOWNSCALE), GdkPixbuf.InterpType.BILINEAR)
    small.saturate_and_pixelate(small, SATURATION, False)
    soft = small.scale_simple(max(1, w // 2), max(1, h // 2), GdkPixbuf.InterpType.HYPER)
    return Gdk.cairo_surface_create_from_pixbuf(soft, 1, None)


class Backdrop:
    def __init__(self):
        self._soft = None
        self._raw = None
        self._rect = None
        self._taken_at = None

    @property
    def rect(self):
        return self._rect

    @property
    def version(self):
        return self._taken_at

    def age_ms(self):
        return float("inf") if self._taken_at is None else now_ms() - self._taken_at

    @property
    def ready(self):
        return self._soft is not None

    def capture(self, root_x, root_y, rect, scale=1, keep_raw=False):
        root = Gdk.get_default_root_window()
        pb = root and Gdk.pixbuf_get_from_window(root, root_x, root_y, int(rect.w), int(rect.h))
        if pb is None:
            return False
        self._rect = rect
        self._soft = _soften(pb)
        self._taken_at = now_ms()
        self._raw = Gdk.cairo_surface_create_from_pixbuf(pb, scale, None) if keep_raw else None
        return True

    def _base_matrix(self):
        x, y, w, h = self._rect.x, self._rect.y, self._rect.w, self._rect.h
        m = cairo.Matrix(x0=-x, y0=-y)
        return m.multiply(cairo.Matrix(xx=self._soft.get_width() / w, yy=self._soft.get_height() / h))

    def pattern(self, lens=None):
        pat = cairo.SurfacePattern(self._soft)
        pat.set_filter(cairo.FILTER_GOOD)
        pat.set_extend(cairo.EXTEND_PAD)
        base = self._base_matrix()
        pat.set_matrix(lens.multiply(base) if lens else base)
        return pat

    def paint_raw(self, cr):
        if self._raw is not None:
            cr.set_source_surface(self._raw, self._rect.x, self._rect.y)
            cr.paint()
