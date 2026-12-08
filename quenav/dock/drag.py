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
    grab_dx: float
    index: int

    def move(self, x):
        self.item.float_x = x - self.grab_dx

    def arrange(self, pinned):
        order = [it for it in pinned if it is not self.item]
        order.insert(self.index, self.item)
        return order

    def finish(self):
        self.item.float_x = None
