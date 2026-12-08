from ..core.anim import ease_out_back, linear, punch_scale
from ..render.style import FALLBACK_ACCENT


class DockItem:
    """One icon on the dock and its animation state."""

    def __init__(self, key, entry, animator):
        self.key = key
        self.entry = entry
        self.windows = []
        self.window_icon = None   # pixbuf from the WM, used when the entry has no icon
        self.surface = None
        self.color = FALLBACK_ACCENT
        self.float_x = None       # absolute x while being dragged
        self.x = animator.tween()         # slot offset from the panel's left edge
        self.hover = animator.tween()
        self.running = animator.tween()
        self.appear = animator.tween()
        self.punch = animator.tween(1.0)

    @property
    def pinned(self):
        return self.entry.pinned

    @property
    def is_new(self):
        return self.appear.target == 0

    @property
    def scale(self):
        return self.appear.value * punch_scale(self.punch.value)

    def pop_in(self, offset):
        self.x.jump(offset)
        self.appear.to(1.0, 260, ease_out_back)

    def punch_now(self):
        self.punch.restart(0.0, 1.0, 300, linear)

    def set_windows(self, groups):
        self.windows = [w for g in groups for w in g.windows]
        self.window_icon = self.window_icon or next((g.icon for g in groups if g.icon), None)
        self.running.to(1.0 if self.windows else 0.0, 200)
