"""Entry point: pins GI versions, then builds and runs the dock."""
import gc
import signal

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_foreign("cairo")

from gi.repository import GLib, Gtk  # noqa: E402


def main():
    from .config import ConfigStore
    from .ui.dock_window import DockWindow

    GLib.set_prgname("quenav")
    GLib.set_application_name("Quenav")
    dock = DockWindow(ConfigStore())
    dock.connect("destroy", Gtk.main_quit)
    dock.show_all()
    # Everything built so far lives for the whole session; keep the cyclic GC
    # from rescanning it, so collections stay short and never cost a frame.
    gc.freeze()
    for sig in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, Gtk.main_quit)
    Gtk.main()
