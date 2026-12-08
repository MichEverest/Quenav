"""Draws one dock frame: shadow, glass panel, icons, indicators, tooltips."""
import cairo

from ..core.geometry import Rect, panel_shape, rounded_rect
from . import style as st
from .glass import Glass
from .shadow import Shadow
from .tooltip import TooltipRenderer


class DockPainter:
    def __init__(self, settings, layout, backdrop):
        self.s = settings
        self.layout = layout
        self.backdrop = backdrop
        self.glass = Glass(st.DOCK_GLASS)
        self.shadow = Shadow(st.DOCK_SHADOW, settings.height, settings.radius)
        self.tooltips = TooltipRenderer(backdrop)
        self._use_backdrop = True

    @property
    def use_backdrop(self):
        return self._use_backdrop

    @use_backdrop.setter
    def use_backdrop(self, value):
        self._use_backdrop = self.tooltips.use_backdrop = value

    def warmup_jobs(self, items):
        """Small jobs that fill every cache the next reveal will need: run them
        in idle time, one at a time, and no frame ever pays for them."""
        rest = self.layout.rest_panel_rect()
        backdrop = self.backdrop if self._use_backdrop else None
        yield lambda: self.shadow.prepare(rest.w)
        yield from self.glass.warmup_jobs(rest, backdrop, self.s.bulge_amplitude + 1)
        for item in items:
            yield lambda item=item: self._prepare_tooltip(item)

    def _prepare_tooltip(self, item):
        icon = self.layout.icon_rect(item, at_rest=True)
        self.tooltips.prepare(item.key, item.entry.name, icon.cx, icon.y - st.TOOLTIP_GAP, self.layout.width)

    def paint(self, cr, items, tooltips=True):
        if self.layout.hidden:
            return
        rect = self.layout.panel_rect()
        shape = panel_shape(rect, self.s.radius, self.layout.lift, self.s.edge_segments)
        self.shadow.paint(cr, rect)
        self.glass.paint(cr, shape, rect, self.backdrop if self._use_backdrop else None,
                         self.layout.crest(), headroom=self.s.bulge_amplitude + 1,
                         static=self.layout.at_rest)
        # The dragged icon (float_x set) is painted last, above the others.
        for item in sorted(items, key=lambda it: it.float_x is not None):
            self._paint_item(cr, item)
        if tooltips:
            for item in items:
                if item.hover.value > 0.01:
                    self._paint_tooltip(cr, item)
    def _paint_item(self, cr, item):
        icon = self.layout.icon_rect(item)
        self._paint_icon(cr, item, icon)
        self._paint_indicator(cr, item, icon)

    def _paint_icon(self, cr, item, icon):
        scale, size = item.scale, self.s.icon_size
        if item.surface is None or scale <= 0.01:
            return
        cr.save()
        cr.translate(icon.cx, icon.cy)
        cr.scale(scale, scale)
        cr.translate(-size / 2, -size / 2)
        cr.set_source_surface(item.surface, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint_with_alpha(min(1.0, scale))
        if item.hover.value > 0.001:
            # brightness(1.18): adding 18% of the icon onto itself scales each
            # opaque pixel's RGB by 1.18 (the ADD operator clamps).
            cr.set_operator(cairo.OPERATOR_ADD)
            cr.paint_with_alpha(st.HOVER_BRIGHTNESS * item.hover.value)
        cr.restore()

    def _paint_indicator(self, cr, item, icon):
        if item.running.value <= 0.01:
            return
        ind = st.INDICATOR
        w = ind["rest"] + (ind["hover"] - ind["rest"]) * item.hover.value
        rounded_rect(cr, Rect(icon.cx - w / 2, icon.bottom + ind["gap"], w, ind["height"]), ind["height"] / 2)
        cr.set_source_rgba(*item.color, item.running.value)
        cr.fill()

    def _paint_tooltip(self, cr, item):
        icon = self.layout.icon_rect(item)
        self.tooltips.paint(cr, item.key, item.entry.name, icon.cx, icon.y - st.TOOLTIP_GAP,
                            item.hover.value, self.layout.width)
