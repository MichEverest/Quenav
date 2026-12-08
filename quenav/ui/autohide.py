"""When to reveal and conceal the dock. One strategy per display server."""
import cairo
from gi.repository import GLib

from ..system.display import pointer_position


class PointerZoneAutoHide:
    """X11: reveal while the pointer is within `reveal_distance` of the bottom
    edge, anywhere on the monitor.

    Motion events only arrive over our own input region, which is empty while
    hidden, so the global pointer is sampled. The rate adapts: every frame
    (~60 Hz) while the dock is hidden and the pointer is near the bottom, so
    it reacts at once; 20 Hz while shown; 10 Hz elsewhere. Each sample is one cheap query; nothing is redrawn
    unless the reveal state changes.

    On the way in, the pointer crosses a "warm" band above the reveal zone;
    there the dock is asked to prepare (capture its backdrop) while it is still
    hidden, so revealing never has to stop and capture.
    """

    FAST_MS = 16    # hidden, pointer approaching: reveal latency matters
    SHOWN_MS = 50   # shown: only leaving the zone has to be noticed
    SLOW_MS = 100   # pointer far away
    WARM_BAND = 250  # px above the reveal zone

    def __init__(self, dock):
        self.dock = dock
        self._interval = None
        self._schedule(self.SLOW_MS)

    def hidden_region(self):
        return cairo.Region()  # fully click-through while hidden

    def pointer_entered(self):
        pass

    def pointer_left(self):
        pass

    def _schedule(self, interval):
        self._interval = interval
        GLib.timeout_add(interval, self._poll)

    def _distance(self, x, y):
        """Pixels from the pointer up to the monitor's bottom edge, or None
        when the pointer is on another monitor."""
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
    """Wayland: there is no global pointer position, so while hidden we keep a
    2px input strip at the screen edge and reveal when the pointer touches it;
    we conceal shortly after the pointer leaves the dock."""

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
