"""Panel shape math. No GTK here, only cairo paths, so it is unit-testable."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    def inset(self, d):
        return Rect(self.x + d, self.y + d, self.w - 2 * d, self.h - 2 * d)


def bulge(x, cursor_x, amplitude, sigma):
    """Upward displacement of the top edge at horizontal position x.

    A gaussian centred on the cursor: `amplitude` is the peak height in px and
    `sigma` its spread. sigma≈44 makes a crest ~100px wide at half height,
    about two icons, so it reads as one drop of water rather than a bump per
    icon.
    """
    if amplitude <= 0.0 or cursor_x is None:
        return 0.0
    d = x - cursor_x
    return amplitude * math.exp(-(d * d) / (2.0 * sigma * sigma))


def top_edge_points(rect, r, lift, segments):
    span = max(rect.w - 2 * r, 0.0)
    xs = (rect.x + r + span * i / segments for i in range(segments + 1))
    return [(x, rect.y - lift(x)) for x in xs]


def _catmull_rom(cr, pts):
    """Smooth curve through pts. With ~28 samples on a wide panel, straight
    segments would show facets on the crest."""
    n = len(pts)
    for i in range(n - 1):
        p0, p1 = pts[max(i - 1, 0)], pts[i]
        p2, p3 = pts[i + 1], pts[min(i + 2, n - 1)]
        cr.curve_to(
            p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6,
            p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6,
            p2[0], p2[1],
        )


def panel_path(cr, rect, r, lift, segments=28):
    """The single closed outline used for clip, fill, rim and shadow.

    The top corner arcs ride up with the bulge at their tangent point so the
    outline stays continuous when the crest reaches a corner.
    """
    x, y, w, h = rect.x, rect.y, rect.w, rect.h
    r = min(r, h / 2, w / 2)
    pts = top_edge_points(rect, r, lift, segments)
    lift_l, lift_r = y - pts[0][1], y - pts[-1][1]

    cr.new_path()
    cr.move_to(x, y + h - r)
    cr.arc(x + r, y + r - lift_l, r, math.pi, 1.5 * math.pi)
    _catmull_rom(cr, pts)
    cr.arc(x + w - r, y + r - lift_r, r, 1.5 * math.pi, 2 * math.pi)
    cr.arc(x + w - r, y + h - r, r, 0, 0.5 * math.pi)
    cr.arc(x + r, y + h - r, r, 0.5 * math.pi, math.pi)
    cr.close_path()


def rounded_rect(cr, rect, r):
    x, y, w, h = rect.x, rect.y, rect.w, rect.h
    r = min(r, h / 2, w / 2)
    cr.new_path()
    cr.arc(x + w - r, y + r, r, -0.5 * math.pi, 0)
    cr.arc(x + w - r, y + h - r, r, 0, 0.5 * math.pi)
    cr.arc(x + r, y + h - r, r, 0.5 * math.pi, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def layout_slots(n_pinned, n_running, icon_w, gap, pad, group_gap):
    """Slot offsets relative to the panel's left edge, and the panel width.

    Running-but-unpinned apps follow the pinned ones after an extra gap.
    """
    offsets, x = [], pad
    for i in range(n_pinned + n_running):
        if i == n_pinned and n_pinned:
            x += group_gap
        offsets.append(x)
        x += icon_w + gap
    width = x - gap + pad if offsets else 2 * pad + icon_w
    return offsets, width


def _reusing_paths(build):
    """Wrap a `build(cr, inset)` so each inset's path is built once and then
    replayed: one frame asks for the same outline several times."""
    paths = {}

    def shape(cr, inset):
        path = paths.get(inset)
        if path is None:
            build(cr, inset)
            paths[inset] = cr.copy_path()
        else:
            cr.new_path()
            cr.append_path(path)
    return shape


def panel_shape(rect, r, lift, segments=28):
    """`shape(cr, inset)` for the panel outline shrunk by `inset`. The crest
    lift stays the same at every inset: for a gentle gaussian that is a close
    match to a true offset curve."""
    # Deeper insets are covered by the layers above them: half the samples do.
    return _reusing_paths(lambda cr, d: panel_path(cr, rect.inset(d), max(r - d, 0), lift,
                                                   segments if d < 2 else max(8, segments // 2)))


def rounded_shape(rect, r):
    """`shape(cr, inset)` for a rounded rect shrunk by `inset`."""
    return _reusing_paths(lambda cr, d: rounded_rect(cr, rect.inset(d), max(r - d, 0)))
