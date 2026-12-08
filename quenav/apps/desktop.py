"""Building AppEntry objects from installed .desktop files."""
from gi.repository import Gio, GLib

from .entry import AppEntry, slugify


def app_info(desktop_id):
    try:
        return Gio.DesktopAppInfo.new(desktop_id)
    except TypeError:  # PyGObject raises when the constructor returns NULL
        return None


def _icon_name(gicon):
    if isinstance(gicon, Gio.ThemedIcon):
        return next(iter(gicon.get_names()), "")
    if isinstance(gicon, Gio.FileIcon):
        return gicon.get_file().get_path() or ""
    return ""


def _id_from_desktop(desktop_id):
    base = desktop_id.removesuffix(".desktop")
    # Reverse-DNS ids (org.gnome.Terminal) keep only their last component.
    return slugify(base.rsplit(".", 1)[-1] if base.count(".") >= 2 else base)


def entry_from_desktop(desktop_id, pinned=False):
    info = app_info(desktop_id)
    if info is None:
        return None
    wm = info.get_startup_wm_class()
    return AppEntry(
        id=_id_from_desktop(desktop_id),
        name=info.get_name() or desktop_id,
        icon=_icon_name(info.get_icon()),
        pinned=pinned,
        desktop=desktop_id,
        wm_class=[wm] if wm else [],
    )


def _search_desktop_id(key, window_keys):
    """Top-ranked search hit whose WM class or file name matches the window."""
    hits = Gio.DesktopAppInfo.search(key) or []
    for desktop_id in hits[0] if hits else []:
        info = app_info(desktop_id)
        wm = (info.get_startup_wm_class() or "").lower() if info else ""
        if wm in window_keys or desktop_id.lower().removesuffix(".desktop") == key:
            return desktop_id
    return None


def _cmdline_of(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            args = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return ""
    return " ".join(GLib.shell_quote(a) for a in args)


def guess_entry(group):
    """Best-effort AppEntry for a running app that is not in the config."""
    for key in sorted(group.keys):
        desktop_id = f"{key}.desktop" if app_info(f"{key}.desktop") else _search_desktop_id(key, group.keys)
        entry = entry_from_desktop(desktop_id) if desktop_id else None
        if entry:
            entry.wm_class = sorted(group.keys)
            return entry
    pid = group.pid()
    return AppEntry(
        id=slugify(group.key),
        name=group.name,
        command=_cmdline_of(pid) if pid else "",
        wm_class=sorted(group.keys),
    )
