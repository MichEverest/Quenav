"""Running-app detection and window actions.

Wnck is preferred: event-driven (no polling), and it can activate, minimize
and close windows. It only works on X11. Without it we poll `wmctrl` every
couple of seconds, which can activate and close windows but not minimize.
"""
import os
import shutil
import subprocess

import gi
from gi.repository import GLib

try:
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck
except (ValueError, ImportError):
    Wnck = None


class AppWindows:
    """The windows of one running app, grouped by WM class."""

    def __init__(self, key, name=None, icon=None):
        self.key = key
        self.name = name or key
        self.icon = icon  # GdkPixbuf or None
        self.keys = {key}
        self.windows = []
        self.pids = []

    def add(self, window, keys, pid=0):
        self.windows.append(window)
        self.keys |= keys
        if pid:
            self.pids.append(pid)

    def pid(self):
        return self.pids[0] if self.pids else 0


class NullTracker:
    """No window information available (e.g. Wayland without extensions)."""

    def __init__(self, on_change):
        self.on_change = on_change

    def groups(self):
        return {}

    def is_active(self, windows):
        return False

    def toggle(self, windows, timestamp):
        pass

    def close(self, windows, timestamp):
        pass


class WnckTracker(NullTracker):
    SCREEN_SIGNALS = ("window-opened", "window-closed", "active-window-changed",
                      "class-group-opened", "class-group-closed", "active-workspace-changed")

    def __init__(self, on_change):
        super().__init__(on_change)
        Wnck.set_client_type(Wnck.ClientType.PAGER)  # our activate() requests get honoured
        Wnck.set_default_icon_size(96)
        self.screen = Wnck.Screen.get_default()
        if self.screen is None:
            raise RuntimeError("Wnck has no screen (not X11?)")
        self.screen.force_update()
        self._own_pid = os.getpid()
        self._pending = 0
        for sig in self.SCREEN_SIGNALS:
            self.screen.connect(sig, self._changed)
        self.screen.connect("window-opened", lambda _s, w: self._watch(w))
        for w in self.screen.get_windows():
            self._watch(w)

    def _watch(self, window):
        window.connect("class-changed", self._changed)
        window.connect("state-changed", self._changed)

    def _changed(self, *_):
        # Apps map several windows at once; fold the burst into one update.
        if not self._pending:
            self._pending = GLib.timeout_add(60, self._flush)

    def _flush(self):
        self._pending = 0
        self.on_change()
        return False

    def _wants(self, w):
        return (not w.is_skip_tasklist()
                and w.get_pid() != self._own_pid
                and w.get_window_type() in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG))

    @staticmethod
    def _keys(w):
        return {k.lower() for k in (w.get_class_group_name(), w.get_class_instance_name()) if k}

    def groups(self):
        out = {}
        for w in filter(self._wants, self.screen.get_windows_stacked()):
            keys = self._keys(w)
            if not keys:
                continue
            primary = (w.get_class_group_name() or w.get_class_instance_name()).lower()
            if primary not in out:
                cg = w.get_class_group()
                out[primary] = AppWindows(primary, cg and cg.get_name() or w.get_name(),
                                          cg and cg.get_icon() or w.get_icon())
            out[primary].add(w, keys, w.get_pid())
        return out

    def is_active(self, windows):
        return self.screen.get_active_window() in windows

    def toggle(self, windows, timestamp):
        """Minimize if the app is focused, otherwise raise its topmost window."""
        if not windows:
            return
        if self.is_active(windows):
            for w in windows:
                w.minimize()
            return
        top = windows[-1]  # stacked bottom→top
        workspace = top.get_workspace()
        if workspace is not None and workspace != self.screen.get_active_workspace():
            workspace.activate(timestamp)
        top.activate(timestamp)

    def close(self, windows, timestamp):
        for w in windows:
            w.close(timestamp)


class WmctrlTracker(NullTracker):
    POLL_MS = 2000

    def __init__(self, on_change):
        if not shutil.which("wmctrl"):
            raise RuntimeError("wmctrl not found")
        super().__init__(on_change)
        self._last = None
        GLib.timeout_add(self.POLL_MS, self._poll)

    @staticmethod
    def _list():
        """[(window id, pid, WM_CLASS)] from `wmctrl -lpx`, sticky windows skipped."""
        try:
            out = subprocess.run(["wmctrl", "-lpx"], capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.TimeoutExpired):
            return []
        rows = (line.split(None, 4) for line in out.splitlines())
        return [(r[0], int(r[2]), r[3]) for r in rows if len(r) >= 4 and r[1] != "-1"]

    def _poll(self):
        rows = self._list()
        if rows != self._last:
            self._last = rows
            self.on_change()
        return True

    def groups(self):
        out = {}
        for wid, pid, wm_class in self._list():
            inst, _, cls = wm_class.partition(".")
            primary = (cls or inst).lower()
            group = out.setdefault(primary, AppWindows(primary, cls or inst))
            group.add(wid, {inst.lower(), cls.lower()} - {""}, pid)
        return out

    def toggle(self, windows, timestamp):
        if windows:
            subprocess.Popen(["wmctrl", "-ia", windows[-1]])

    def close(self, windows, timestamp):
        for wid in windows:
            subprocess.Popen(["wmctrl", "-ic", wid])


def make_tracker(on_change):
    candidates = ([WnckTracker] if Wnck is not None else []) + [WmctrlTracker]
    for cls in candidates:
        try:
            return cls(on_change)
        except RuntimeError:
            continue
    return NullTracker(on_change)
