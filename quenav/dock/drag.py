"""Press / drag-to-reorder state. Only pinned icons can be dragged, and only
among themselves."""
from dataclasses import dataclass

DRAG_THRESHOLD = 6


@dataclass
class Press:
    item: object
    x: float
    button: int

    def starts_drag(self, x):
        return self.button == 1 and self.item.pinned and abs(x - self.x) > DRAG_THRESHOLD


@dataclass
class Drag:
    item: object
    grab_dx: float  # pointer offset from the icon's left edge
    index: int

    def move(self, x):
        self.item.float_x = x - self.grab_dx

    def arrange(self, pinned):
        """`pinned` with the dragged item moved to its current drop slot."""
        order = [it for it in pinned if it is not self.item]
        order.insert(self.index, self.item)
        return order

    def finish(self):
        self.item.float_x = None
