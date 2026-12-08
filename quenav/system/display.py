"""Display-server specifics: X11 vs Wayland, layer-shell, monitors, pointer."""
import gi
from gi.repository import Gdk

try:
    gi.require_version("GdkX11", "3.0")
    from gi.repository import GdkX11
except (ValueError, ImportError):
    GdkX11 = None

try:
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell
except (ValueError, ImportError):
    GtkLayerShell = None


def is_x11():
    return GdkX11 is not None and isinstance(Gdk.Display.get_default(), GdkX11.X11Display)


def layer_shell_supported():
    if GtkLayerShell is None:
        return False
    return not hasattr(GtkLayerShell, "is_supported") or GtkLayerShell.is_supported()


def init_layer_shell(window):
    """Make `window` a bottom-anchored layer surface (wlroots/KDE Wayland):
    above normal windows, never focused, on every workspace, reserving no
    space. Must run before the window is realized. Returns False where
    unsupported, e.g. on X11, where the caller falls back to a DOCK-type,
    keep-above, sticky toplevel positioned by hand."""
    if not layer_shell_supported():
        return False
    ls = GtkLayerShell
    ls.init_for_window(window)
    ls.set_namespace(window, "quenav")
    ls.set_layer(window, ls.Layer.TOP)
    for edge in (ls.Edge.BOTTOM, ls.Edge.LEFT, ls.Edge.RIGHT):
        ls.set_anchor(window, edge, True)
    ls.set_exclusive_zone(window, -1)
    if hasattr(ls, "set_keyboard_mode"):
        ls.set_keyboard_mode(window, ls.KeyboardMode.NONE)
    else:
        ls.set_keyboard_interactivity(window, False)
    return True


def set_layer_monitor(window, monitor):
    if GtkLayerShell is not None:
        GtkLayerShell.set_monitor(window, monitor)


def pick_monitor(selection="primary"):
    display = Gdk.Display.get_default()
    if isinstance(selection, int) and 0 <= selection < display.get_n_monitors():
        return display.get_monitor(selection)
    return display.get_primary_monitor() or display.get_monitor(0)


def pointer_position():
    seat = Gdk.Display.get_default().get_default_seat()
    _screen, x, y = seat.get_pointer().get_position()
    return x, y


def window_origin(gdk_window):
    """Root coordinates of a GdkWindow (get_origin's tuple shape varies)."""
    origin = gdk_window.get_origin()
    return origin[-2], origin[-1]
