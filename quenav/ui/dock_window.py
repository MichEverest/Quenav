"""The dock window: wires model, layout, painter and input together."""
import cairo
from gi.repository import Gdk, GLib, Gtk

from ..apps.launcher import launch
from ..core.anim import Animator, ease_out_back, ease_out_cubic
from ..core.geometry import Rect
from ..dock.drag import Drag, Press
from ..dock.layout import DockLayout
from ..dock.model import DockModel
from ..render.backdrop import Backdrop
from ..render.framebuffer import FrameBuffer
from ..render.icons import load_icon
from ..render.painter import DockPainter
from ..system import display
from ..system.windows import make_tracker
from .autohide import EdgeStripAutoHide, PointerZoneAutoHide
from .context_menu import SEPARATOR, ContextMenu, MenuItem

REDRAW_MARGIN = 80    # px beside the panel that tooltips and the shadow reach
CAPTURE_MARGIN = 140  # backdrop captured beyond the panel: room for lensing and growth
WARMUP_GAP_MS = 24    # spacing of cache-building jobs, so they never pile into one frame
BACKDROP_MAX_AGE_MS = 1500  # older captures are refreshed before revealing
MOVE_MS = 220
HOVER_MS = 150
CREST_IN_MS, CREST_OUT_MS = 220, 260


class DockWindow(Gtk.Window):
    def __init__(self, config):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.settings = config.dock
        self.animator = Animator(self, self._invalidate, self._update_input_region)
        self.layout = DockLayout(self.settings, self.animator)
        self.backdrop = Backdrop()
        self.painter = DockPainter(self.settings, self.layout, self.backdrop)
        self.framebuffer = FrameBuffer()
        self.model = DockModel(config, make_tracker(self._on_windows_changed), self.animator)
        self.press = self.drag = self.menu = self.hover_item = None
        self.revealed = False
        self._dirty_band = None
        self._warmup = None

        self._configure_window()
        self.layer_shell = display.init_layer_shell(self)
        self.painter.use_backdrop = self._captures_backdrop()
        self.autohide = (EdgeStripAutoHide if self.layer_shell else PointerZoneAutoHide)(self)
        self._connect_signals()
        self._place()
        self._on_windows_changed()

    # ---------------------------------------------------------------- setup

    def _configure_window(self):
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        self.composited = visual is not None and screen.is_composited()
        if self.composited:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_title("Quenav")
        self.stick()
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK
                        | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK
                        | Gdk.EventMask.LEAVE_NOTIFY_MASK)

    def _connect_signals(self):
        for signal, handler in (("draw", self._on_draw), ("motion-notify-event", self._on_motion),
                                ("enter-notify-event", self._on_motion), ("leave-notify-event", self._on_leave),
                                ("button-press-event", self._on_press), ("button-release-event", self._on_release),
                                ("realize", lambda *_: self._update_input_region())):
            self.connect(signal, handler)
        self.get_screen().connect("monitors-changed", lambda *_: self._place())
        Gtk.IconTheme.get_default().connect("changed", lambda *_: self._load_icons(reload=True))

    def _captures_backdrop(self):
        mode = self.settings.blur
        if mode == "auto":
            # Root-window capture only exists on X11; on Wayland only the
            # compositor can see what is behind us.
            return display.is_x11() and not self.layer_shell
        return mode == "capture"

    @property
    def monitor_geometry(self):
        return self._monitor.get_geometry()

    def _place(self):
        self._monitor = display.pick_monitor(self.settings.monitor)
        geo = self.monitor_geometry
        self.layout.width = geo.width
        self.set_size_request(geo.width, self.layout.height)
        self.resize(geo.width, self.layout.height)
        if self.layer_shell:
            display.set_layer_monitor(self, self._monitor)
        else:
            self.move(geo.x, geo.y + geo.height - self.layout.height)
        self._update_input_region()
        self.queue_draw()

    # ---------------------------------------------------------------- items

    def _on_windows_changed(self):
        self.model.refresh()
        self._load_icons()
        self._relayout()
        self._schedule_warmup()  # tooltips for newly opened apps

    def _load_icons(self, reload=False):
        size, scale = self.settings.icon_size, self.get_scale_factor()
        for item in self.model.items:
            if reload or item.surface is None:
                item.surface, item.color = load_icon(item.entry, item.window_icon, size, scale)
        self._invalidate()

    def _arranged(self):
        pinned, rest = self.model.split()
        return (self.drag.arrange(pinned) if self.drag else pinned), rest

    def _relayout(self):
        pinned, rest = self._arranged()
        offsets, width = self.layout.slots(pinned, rest)
        for item, offset in zip(pinned + rest, offsets):
            if item.is_new:
                item.pop_in(offset)
            else:
                item.x.to(offset, MOVE_MS)
        if self.layout.panel_w.value:
            self.layout.panel_w.to(width, MOVE_MS)
        else:
            self.layout.panel_w.jump(width)
        self._update_input_region()
        self._invalidate()

    # ------------------------------------------------------------ auto-hide

    @property
    def busy(self):
        """Something is mid-interaction; the dock must not hide under it."""
        return bool(self.menu or self.drag or self.press)

    def prepare_reveal(self):
        """The pointer is approaching: refresh the backdrop now, while the dock
        is still hidden, so reveal() can start sliding on the very next frame."""
        if self._backdrop_stale():
            self._capture_backdrop()

    def reveal(self):
        if self.revealed:
            return
        if self._backdrop_stale():  # pointer arrived too fast for prepare_reveal()
            self._capture_backdrop()
        self.revealed = True
        self.layout.slide.to(0.0, self.settings.slide_duration, ease_out_back)
        self._update_input_region()

    def conceal(self):
        if not self.revealed:
            return
        self.revealed = False
        self.layout.slide.to(1.0, self.settings.slide_duration, ease_out_cubic)
        self._leave_panel()
        self._update_input_region()

    def _capture_band(self):
        if not self.composited:
            return 0, self.layout.width
        return self.layout.band(CAPTURE_MARGIN)

    def _backdrop_stale(self):
        if not (self.painter.use_backdrop and self.layout.hidden):
            return False  # nothing to do, or the dock would capture itself
        rect = self.backdrop.rect
        band = self._capture_band()
        covers = rect is not None and rect.x <= band[0] and rect.right >= band[1]
        return not covers or self.backdrop.age_ms() > BACKDROP_MAX_AGE_MS

    def _capture_backdrop(self):
        """Grab what is behind the dock. Only called while the dock is slid
        away, when our window is fully transparent and cannot capture itself.
        Without a compositor the whole window is captured to fake transparency."""
        geo = self.monitor_geometry
        x0, x1 = self._capture_band()
        rect = Rect(x0, 0, x1 - x0, self.layout.height)
        self.backdrop.capture(geo.x + x0, geo.y + geo.height - self.layout.height, rect,
                              self.get_scale_factor(), keep_raw=not self.composited)
        self._schedule_warmup()

    def _schedule_warmup(self):
        """Rebuild render caches for the new backdrop in the background, one
        small job at a time, so none of it lands inside an animation frame."""
        if self._warmup is None:
            GLib.timeout_add(WARMUP_GAP_MS, self._warmup_step, priority=GLib.PRIORITY_LOW)
        self._warmup = iter(self.painter.warmup_jobs(list(self.model.items)))

    def _warmup_step(self):
        job = next(self._warmup, None)
        if job is None:
            self._warmup = None
            return False
        job()
        return True

    def _update_input_region(self):
        if self.get_window() is None:
            return
        if self.revealed or self.busy:
            r = self.layout.input_rect()
            region = cairo.Region(cairo.RectangleInt(r.x, r.y, r.w, r.h))
        else:
            region = self.autohide.hidden_region()
        self.input_shape_combine_region(region)

    # --------------------------------------------------------------- events

    def _on_motion(self, _w, ev):
        self.autohide.pointer_entered()
        if not self.revealed:
            return False
        self.layout.point_at(ev.x)
        self.layout.amp.to(self.settings.bulge_amplitude, CREST_IN_MS)
        if self.press and not self.drag and self.press.starts_drag(ev.x):
            self._start_drag()
        if self.drag:
            self._drag_to(ev.x)
        else:
            self._set_hover(self.layout.item_at(ev.x, self.model.items))
        self._invalidate()
        return False

    def _on_leave(self, _w, ev):
        if ev.mode == Gdk.CrossingMode.NORMAL and not self.busy:
            self._leave_panel()
            self.autohide.pointer_left()
        return False

    def _leave_panel(self):
        self.layout.amp.to(0.0, CREST_OUT_MS)
        self._set_hover(None)

    def _set_hover(self, item):
        if item is self.hover_item:
            return
        if self.hover_item is not None:
            self.hover_item.hover.to(0.0, HOVER_MS)
        if item is not None:
            item.hover.to(1.0, HOVER_MS)
        self.hover_item = item

    def _on_press(self, _w, ev):
        item = self.layout.item_at(ev.x, self.model.items)
        if ev.type == Gdk.EventType.BUTTON_PRESS and item and ev.button in (1, 3):
            self.press = Press(item, ev.x, ev.button)
        return True

    def _on_release(self, _w, ev):
        press, self.press = self.press, None
        if self.drag:
            self._drop()
        elif press and self.layout.item_at(ev.x, self.model.items) is press.item:
            if press.button == 1:
                self._activate(press.item, ev.time)
            else:
                self._open_menu(press.item)
        self._set_hover(self.layout.item_at(ev.x, self.model.items))
        return True

    # ----------------------------------------------------------------- drag

    def _start_drag(self):
        item = self.press.item
        pinned, _ = self.model.split()
        left = self.layout.item_left(item)
        self.drag = Drag(item, self.press.x - left, pinned.index(item))
        self._set_hover(None)

    def _drag_to(self, x):
        self.drag.move(x)
        index = self.layout.drop_index(self.drag.item, len(self.model.split()[0]))
        if index != self.drag.index:
            self.drag.index = index
            self._relayout()

    def _drop(self):
        pinned, _ = self._arranged()
        self.drag.item.x.jump(self.drag.item.float_x - self.layout.panel_rect().x)
        self.drag.finish()
        self.drag = None
        self.model.reorder(pinned)
        self._relayout()

    # -------------------------------------------------------------- actions

    def _activate(self, item, timestamp):
        item.punch_now()
        if item.windows:
            self.model.tracker.toggle(item.windows, timestamp)
        else:
            launch(item.entry)

    def _menu_items(self, item):
        items = [
            MenuItem("Quitar del dock" if item.pinned else "Anclar al dock",
                     lambda _ts: self._set_pinned(item, not item.pinned)),
            MenuItem("Abrir nueva ventana", lambda _ts: launch(item.entry)),
        ]
        if item.windows:
            items += [SEPARATOR, MenuItem("Cerrar", lambda ts: self.model.tracker.close(item.windows, ts),
                                          danger=True)]
        return items

    def _set_pinned(self, item, pinned):
        self.model.set_pinned(item, pinned)
        self._load_icons()
        self._relayout()

    def _open_menu(self, item):
        ox, oy = display.window_origin(self.get_window())
        icon = self.layout.icon_rect(item)
        self.menu = ContextMenu(self._menu_items(item), self._menu_closed)
        self.menu.popup_at(ox + icon.cx, oy + icon.y, self.monitor_geometry)
        self._update_input_region()

    def _menu_closed(self):
        self.menu = None
        self._update_input_region()
        self.autohide.pointer_left()

    # -------------------------------------------------------------- drawing

    def _invalidate(self):
        """Redraw the band the panel occupies now, unioned with last frame's."""
        band = self.layout.band(REDRAW_MARGIN)
        if self.drag:
            x = self.drag.item.float_x
            band = (max(0, min(band[0], int(x - REDRAW_MARGIN))), max(band[1], int(x + REDRAW_MARGIN)))
        prev = self._dirty_band or band
        self._dirty_band = band
        lo, hi = min(prev[0], band[0]), max(prev[1], band[1])
        self.queue_draw_area(lo, 0, hi - lo, self.layout.height)

    def _on_draw(self, _w, cr):
        frame = self.framebuffer.begin(cr, self.get_scale_factor())
        if not self.composited:
            self.backdrop.paint_raw(frame)  # no alpha channel: fake transparency
        self.painter.paint(frame, self.model.items, tooltips=not self.drag)
        self.framebuffer.blit(cr)
        return True
