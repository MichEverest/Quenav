import cairo
from gi.repository import GLib

from ..system.display import pointer_position


class PointerZoneAutoHide:
    FAST_MS = 16
    SHOWN_MS = 50
    SLOW_MS = 100
    WARM_BAND = 250

    def __init__(self, dock):
        self.dock = dock
        self._interval = None
        self._schedule(self.SLOW_MS)

    def hidden_region(self):
        return cairo.Region()

    def pointer_entered(self):
        pass

    def pointer_left(self):
        pass

    def _schedule(self, interval):
        self._interval = interval
        GLib.timeout_add(interval, self._poll)

    def _distance(self, x, y):
        g = self.dock.monitor_geometry
        bottom = g.y + g.height
        return bottom - y if g.x <= x < g.x + g.width and g.y <= y < bottom else None

    def _poll(self):
        dist = self._distance(*pointer_position())
        reveal_at = self.dock.settings.reveal_distance
        near = dist is not None and dist <= reveal_at + self.WARM_BAND
        if near and dist <= reveal_at:
            self.dock.reveal()
        else:
            if not self.dock.busy:
                self.dock.conceal()
            if near:
                self.dock.prepare_reveal()
        interval = self.SLOW_MS if not near else self.SHOWN_MS if self.dock.revealed else self.FAST_MS
        if interval == self._interval:
            return True
        self._schedule(interval)
        return False


class EdgeStripAutoHide:
    STRIP = 2
    LEAVE_DELAY_MS = 450

    def __init__(self, dock):
        self.dock = dock
        self._timer = 0

    def hidden_region(self):
        layout = self.dock.layout
        w = int(max(layout.panel_w.target, 200))
        return cairo.Region(cairo.RectangleInt((layout.width - w) // 2, layout.height - self.STRIP, w, self.STRIP))

    def pointer_entered(self):
        self._cancel()
        self.dock.reveal()

    def pointer_left(self):
        self._cancel()
        self._timer = GLib.timeout_add(self.LEAVE_DELAY_MS, self._fire)

    def _cancel(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _fire(self):
        self._timer = 0
        if not self.dock.busy:
            self.dock.conceal()
        return False
