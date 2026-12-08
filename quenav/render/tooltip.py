"""App-name tooltips: a small pane of glass with a label, fading in and out.

The glass background is the same for every frame a tooltip is shown, so it
is rendered once per app (and per backdrop capture) and then only moved and
faded. The label is drawn live so it follows the crest with sub-pixel
smoothness and stays crisp.
"""
import cairo
from gi.repository import Pango, PangoCairo

from ..core.geometry import Rect, rounded_shape
from . import style as st
from .glass import Glass

MARGIN = 2           # room around the pane for the rim stroke
SCREEN_INSET = 4


class TooltipRenderer:
    def __init__(self, backdrop):
        self.backdrop = backdrop
        self.use_backdrop = True
        self.glass = Glass(st.TOOLTIP_GLASS)
        self.font = Pango.FontDescription.from_string("Sans")
        self.font.set_absolute_size(st.TOOLTIP_FONT_PX * Pango.SCALE)
        self._layouts = {}
        self._panes = {}
        self._scratch = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))

    def paint(self, cr, key, text, anchor_x, bottom, alpha, max_x):
        """Tooltip centred on anchor_x with its bottom edge at `bottom`."""
        layout, rect = self._place(cr, text, anchor_x, bottom, max_x)
        cr.set_source_surface(self._pane(key, rect), rect.x - MARGIN, rect.y - MARGIN)
        cr.paint_with_alpha(alpha)
        pad_y, pad_x = st.TOOLTIP_PADDING
        cr.move_to(rect.x + pad_x, rect.y + pad_y)
        cr.set_source_rgba(1, 1, 1, alpha)
        PangoCairo.update_layout(cr, layout)
        PangoCairo.show_layout(cr, layout)

    def prepare(self, key, text, anchor_x, bottom, max_x):
        """Build a tooltip's pane ahead of time, so its first appearance
        does not cost a frame."""
        _, rect = self._place(self._scratch, text, anchor_x, bottom, max_x)
        self._pane(key, rect)

    def _place(self, cr, text, anchor_x, bottom, max_x):
        layout = self._layout(cr, text)
        tw, th = layout.get_pixel_size()
        pad_y, pad_x = st.TOOLTIP_PADDING
        w, h = tw + 2 * pad_x, th + 2 * pad_y
        x = max(SCREEN_INSET, min(max_x - w - SCREEN_INSET, anchor_x - w / 2))
        return layout, Rect(x, bottom - h, w, h)

    def _layout(self, cr, text):
        layout = self._layouts.get(text)
        if layout is None:
            layout = PangoCairo.create_layout(cr)
            layout.set_font_description(self.font)
            layout.set_text(text, -1)
            self._layouts[text] = layout
        return layout

    def _pane(self, key, rect):
        """Glass background, rendered where it first appears so the refraction
        samples the backdrop behind it; reused while the size and backdrop
        stay the same."""
        backdrop = self.backdrop if self.use_backdrop else None
        version = backdrop.version if backdrop else None
        cache_key = (round(rect.w), round(rect.h), version)
        cached = self._panes.get(key)
        if cached and cached[0] == cache_key:
            return cached[1]
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(rect.w) + 2 * MARGIN + 1, int(rect.h) + 2 * MARGIN + 1)
        cr = cairo.Context(surf)
        cr.translate(MARGIN - rect.x, MARGIN - rect.y)
        self.glass.paint(cr, rounded_shape(rect, st.TOOLTIP_RADIUS), rect, backdrop)
        self._panes[key] = (cache_key, surf)
        return surf
