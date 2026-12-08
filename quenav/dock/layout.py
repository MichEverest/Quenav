"""Where everything sits: panel rect, crest, icon slots, hit-testing.

Coordinates are window-relative. The window spans the monitor's width and
TOP_SPACE + panel height + bottom margin in height; the panel is centred.
"""
from ..core.geometry import Rect, bulge, layout_slots

TOP_SPACE = 58  # room above the panel for the crest and the tooltips
CREST_FOLLOW_MS = 55  # how softly the crest trails the pointer


class DockLayout:
    def __init__(self, settings, animator):
        self.s = settings
        self.slide = animator.tween(1.0)   # 0 = shown, 1 = hidden below the screen edge
        self.amp = animator.tween(0.0)     # current crest height
        self.panel_w = animator.tween(0.0)
        self.crest_x = animator.follow(CREST_FOLLOW_MS)
        self.width = 0
        self.height = TOP_SPACE + settings.height + settings.bottom_margin
        self.hide_offset = settings.height + settings.bottom_margin + settings.bulge_amplitude + 4

    # ---- panel

    @property
    def hidden(self):
        return self.panel_rect().y >= self.height

    @property
    def at_rest(self):
        """Shown, not sliding and not resizing: only the crest can change."""
        return self.slide.value == 0 and not self.panel_w.active

    def panel_rect(self, width=None):
        w = self.panel_w.value if width is None else width
        top = TOP_SPACE + self.slide.value * self.hide_offset
        # Whole-pixel left edge: cached layers then composite untransformed.
        return Rect(round((self.width - w) / 2), top, w, self.s.height)

    def rest_panel_rect(self):
        """Where the panel will be once shown and done resizing."""
        w = self.panel_w.target
        return Rect(round((self.width - w) / 2), TOP_SPACE, w, self.s.height)

    def point_at(self, x):
        """Move the crest toward the pointer; snap if the crest is flat, so it
        rises where the pointer enters instead of sliding over from the last exit."""
        self.crest_x.set(x, snap=self.amp.value == 0)

    def lift(self, x):
        return bulge(x, self.crest_x.value, self.amp.value, self.s.bulge_sigma)

    def crest(self):
        """(x, 0..1 strength) of the crest, for the specular highlight."""
        if self.crest_x.value is None or not self.s.bulge_amplitude:
            return None
        return self.crest_x.value, self.amp.value / self.s.bulge_amplitude

    def input_rect(self):
        """Clickable area when shown: the widest the panel will be, plus the crest."""
        r = self.panel_rect(max(self.panel_w.value, self.panel_w.target))
        amp = self.s.bulge_amplitude
        return Rect(int(r.x), int(TOP_SPACE - amp), int(r.w) + 1, int(self.s.height + amp))

    def band(self, margin):
        """Horizontal span worth redrawing or capturing around the panel."""
        w = max(self.panel_w.value, self.panel_w.target)
        return max(0, int((self.width - w) / 2 - margin)), min(self.width, int((self.width + w) / 2 + margin))

    # ---- items

    def slots(self, pinned, rest):
        s = self.s
        return layout_slots(len(pinned), len(rest), s.icon_width, s.gap, s.padding, s.group_gap)

    def item_left(self, item):
        if item.float_x is not None:
            return item.float_x
        return self.panel_rect().x + item.x.value

    def icon_rect(self, item, at_rest=False):
        """The icon's slot, raised by the crest so icons ride the wave.
        `at_rest`: where it sits once the dock is shown and the crest is flat."""
        s = self.s
        if at_rest:
            cx = self.rest_panel_rect().x + item.x.target + s.icon_width / 2
            panel_top, lift = TOP_SPACE, 0.0
        else:
            cx = self.item_left(item) + s.icon_width / 2
            panel_top, lift = self.panel_rect().y, self.lift(cx)
        content_h = s.icon_height + 8  # icon + indicator below it
        top = panel_top + (s.height - content_h) / 2 - lift
        return Rect(cx - s.icon_width / 2, top, s.icon_width, s.icon_height)

    def item_at(self, x, items):
        s, left = self.s, self.panel_rect().x
        return next((it for it in items
                     if left + it.x.target - s.gap / 2 <= x < left + it.x.target + s.icon_width + s.gap / 2),
                    None)

    def drop_index(self, item, n_pinned):
        """Pinned slot under the centre of a dragged icon."""
        s = self.s
        center = item.float_x + s.icon_width / 2 - self.panel_rect().x - s.padding + s.gap / 2
        return max(0, min(n_pinned - 1, int(center // (s.icon_width + s.gap))))
