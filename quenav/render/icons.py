"""Icon surfaces and accent colours for dock items."""
import colorsys
import os

import cairo
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo

from ..apps.desktop import app_info
from .style import FALLBACK_ACCENT


def parse_color(text):
    rgba = Gdk.RGBA()
    return (rgba.red, rgba.green, rgba.blue) if text and rgba.parse(text) else None


def _pixel_weights(pb):
    """Yield (r, g, b, weight) for a 16×16 thumbnail; saturated, opaque and
    bright pixels weigh more."""
    small = pb.scale_simple(16, 16, GdkPixbuf.InterpType.BILINEAR)
    if not small.get_has_alpha():
        small = small.add_alpha(False, 0, 0, 0)
    data, stride = small.get_pixels(), small.get_rowstride()
    for y in range(16):
        for x in range(16):
            i = y * stride + x * 4
            r, g, b, a = (v / 255 for v in data[i:i + 4])
            if a >= 0.5:
                _, s, v = colorsys.rgb_to_hsv(r, g, b)
                yield r, g, b, a * s * s * v + 1e-3


def accent_from_pixbuf(pb):
    pixels = list(_pixel_weights(pb)) if pb else []
    total = sum(p[3] for p in pixels)
    if not total:
        return None
    r, g, b = (sum(p[c] * p[3] for p in pixels) / total for c in range(3))
    # Lift dull averages so the running indicator stays visible on glass.
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return colorsys.hsv_to_rgb(h, min(1.0, s * 1.15), max(v, 0.75))


def _from_file(path, px):
    try:
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, px, px, True)
    except GLib.Error:
        return None


def _from_theme(name, size, scale):
    try:
        return Gtk.IconTheme.get_default().load_icon_for_scale(
            name, size, scale, Gtk.IconLookupFlags.FORCE_SIZE)
    except GLib.Error:
        return None


def _from_desktop(desktop_id, size, scale):
    info = app_info(desktop_id)
    gicon = info.get_icon() if info else None
    found = gicon and Gtk.IconTheme.get_default().lookup_by_gicon_for_scale(
        gicon, size, scale, Gtk.IconLookupFlags.FORCE_SIZE)
    try:
        return found.load_icon() if found else None
    except GLib.Error:
        return None


def _entry_pixbuf(entry, size, scale):
    path = os.path.expanduser(entry.icon) if entry.icon else ""
    if path and os.path.isfile(path):
        return _from_file(path, size * scale)
    return ((entry.icon and _from_theme(entry.icon, size, scale))
            or (entry.desktop and _from_desktop(entry.desktop, size, scale))
            or None)


def _glyph_surface(text, size, scale, rgb):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size * scale, size * scale)
    surf.set_device_scale(scale, scale)
    cr = cairo.Context(surf)
    layout = PangoCairo.create_layout(cr)
    font = Pango.FontDescription.from_string("Sans Bold")
    font.set_absolute_size(size * 0.62 * Pango.SCALE)
    layout.set_font_description(font)
    layout.set_text(text or "?", -1)
    _, ext = layout.get_pixel_extents()
    cr.move_to((size - ext.width) / 2 - ext.x, (size - ext.height) / 2 - ext.y)
    cr.set_source_rgb(*rgb)
    PangoCairo.show_layout(cr, layout)
    return surf


def load_icon(entry, fallback_pixbuf, size, scale):
    """(surface, accent rgb) for an entry; falls back to the window's own icon,
    then to a glyph (the entry's 1–2 char icon, or its initial)."""
    pb = _entry_pixbuf(entry, size, scale)
    if pb is None and fallback_pixbuf is not None:
        pb = fallback_pixbuf.scale_simple(size * scale, size * scale, GdkPixbuf.InterpType.BILINEAR)
    color = parse_color(entry.color) or accent_from_pixbuf(pb) or FALLBACK_ACCENT
    if pb is not None:
        return Gdk.cairo_surface_create_from_pixbuf(pb, scale, None), color
    glyph = entry.icon if 0 < len(entry.icon) <= 2 else entry.name[:1]
    return _glyph_surface(glyph, size, scale, color), color
