"""Floating right-click menu, drawn as a pane of liquid glass."""
from dataclasses import dataclass
from typing import Callable, Optional

import cairo
from gi.repository import Gdk, Gtk, Pango, PangoCairo

from ..core.geometry import Rect, rounded_rect, rounded_shape
from ..render import style as st
from ..render.backdrop import Backdrop
from ..render.glass import Glass

ITEM_H = 30
SEP_H = 9
PAD = 6
MIN_W = 170
SCREEN_MARGIN = 8
ANCHOR_GAP = 10


@dataclass
class MenuItem:
    label: Optional[str] = None
    action: Optional[Callable] = None  # called with the event timestamp
    danger: bool = False

    @property
    def separator(self):
        return self.label is None

    @property
    def height(self):
        return SEP_H if self.separator else ITEM_H


SEPARATOR = MenuItem()


class ContextMenu(Gtk.Window):
    def __init__(self, items, on_closed):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.items = items
        self.on_closed = on_closed
        self.hover = -1
        self._closed = False
        self._grabbed = False
        self.backdrop = Backdrop()
        self.glass = Glass(st.MENU_GLASS)
        self.font = Pango.FontDescription.from_string("Sans")
        self.font.set_absolute_size(st.MENU_FONT_PX * Pango.SCALE)
        self.width = self._measure_width()
        self.height = 2 * PAD + sum(i.height for i in items)
        self._setup()

    def _setup(self):
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
        self.set_default_size(self.width, self.height)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK
                        | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.KEY_PRESS_MASK
                        | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        for signal, handler in (("draw", self._draw), ("motion-notify-event", self._motion),
                                ("button-press-event", self._press), ("button-release-event", self._release),
                                ("key-press-event", self._key), ("leave-notify-event", self._leave),
                                ("grab-broken-event", lambda *_: self.close_menu())):
            self.connect(signal, handler)

    def _measure_width(self):
        layout = self.create_pango_layout("")
        layout.set_font_description(self.font)
        widths = [MIN_W]
        for item in self.items:
            if not item.separator:
                layout.set_text(item.label, -1)
                widths.append(layout.get_pixel_size()[0] + 2 * PAD + 28)
        return max(widths)

    # ---- showing and closing

    def popup_at(self, anchor_x, anchor_y, monitor):
        """Centre on anchor_x, just above anchor_y, kept inside `monitor`."""
        lo, hi = monitor.x + SCREEN_MARGIN, monitor.x + monitor.width - self.width - SCREEN_MARGIN
        x = int(max(lo, min(anchor_x - self.width / 2, hi)))
        y = int(anchor_y - self.height - ANCHOR_GAP)
        # Not mapped yet, so the root window shows exactly what we will cover.
        self.backdrop.capture(x, y, Rect(0, 0, self.width, self.height), self.get_scale_factor())
        self.move(x, y)
        self.show_all()
        seat = Gdk.Display.get_default().get_default_seat()
        status = seat.grab(self.get_window(), Gdk.SeatCapabilities.ALL, True, None, None, None)
        self._grabbed = status == Gdk.GrabStatus.SUCCESS

    def close_menu(self):
        if self._closed:
            return
        self._closed = True
        if self._grabbed:
            Gdk.Display.get_default().get_default_seat().ungrab()
        self.destroy()
        self.on_closed()

    # ---- events

    def _inside(self, ev):
        return 0 <= ev.x < self.width and 0 <= ev.y < self.height

    def _item_at(self, ev):
        if not self._inside(ev):
            return None
        y = PAD
        for i, item in enumerate(self.items):
            if y <= ev.y < y + item.height:
                return None if item.separator else i
            y += item.height
        return None

    def _motion(self, _w, ev):
        idx = self._item_at(ev)
        idx = -1 if idx is None else idx
        if idx != self.hover:
            self.hover = idx
            self.queue_draw()

    def _leave(self, _w, _ev):
        if not self._grabbed:  # without a grab we cannot see outside clicks
            self.close_menu()

    def _press(self, _w, ev):
        if not self._inside(ev):
            self.close_menu()
        return True

    def _release(self, _w, ev):
        idx = self._item_at(ev)
        if idx is not None:
            action = self.items[idx].action
            self.close_menu()
            if action:
                action(ev.time)
        return True

    def _key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close_menu()
        return True

    # ---- drawing

    def _draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        bounds = Rect(0.5, 0.5, self.width - 1, self.height - 1)
        self.glass.paint(cr, rounded_shape(bounds, st.MENU_RADIUS), bounds, self.backdrop)
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(self.font)
        y = PAD
        for i, item in enumerate(self.items):
            self._draw_item(cr, layout, item, y, hovered=i == self.hover)
            y += item.height
        return True

    def _draw_item(self, cr, layout, item, y, hovered):
        row = Rect(PAD, y, self.width - 2 * PAD, item.height)
        if item.separator:
            cr.rectangle(row.x + 6, row.cy, row.w - 12, 1)
            cr.set_source_rgba(1, 1, 1, 0.12)
            cr.fill()
            return
        if hovered:
            rounded_rect(cr, row, 8)
            cr.set_source_rgba(*st.MENU_HOVER_RGBA)
            cr.fill()
        layout.set_text(item.label, -1)
        cr.move_to(row.x + 12, row.cy - layout.get_pixel_size()[1] / 2)
        cr.set_source_rgba(*(st.MENU_DANGER_RGB if item.danger else (1, 1, 1)), 0.94)
        PangoCairo.show_layout(cr, layout)
