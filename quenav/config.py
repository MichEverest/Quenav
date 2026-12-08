"""User settings and the persisted app list (~/.config/quenav/config.json).

Only settings that differ from the defaults are written, so improving a
default in a new version reaches users who never touched that setting.
"""
import json
import os
from dataclasses import asdict, dataclass, fields

from .apps.entry import AppEntry

CONFIG_VERSION = 2
DEFAULT_PATH = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "quenav", "config.json",
)

# Seed for the very first run only: whichever of these are installed get pinned.
FIRST_RUN_APPS = (
    "firefox.desktop", "google-chrome.desktop", "chromium.desktop",
    "nemo.desktop", "org.gnome.Nautilus.desktop",
    "org.gnome.Terminal.desktop", "xfce4-terminal.desktop",
    "code.desktop", "xed.desktop", "org.gnome.TextEditor.desktop",
    "thunderbird.desktop", "libreoffice-writer.desktop",
)

# Version 1 wrote every setting, defaults included. Values still equal to
# these were never chosen by the user and are dropped on load.
_V1_DEFAULTS = {
    "icon_width": 44, "icon_height": 40, "icon_size": 34, "gap": 10,
    "padding": 20, "group_gap": 7, "height": 76, "radius": 18,
    "bulge_amplitude": 13, "bulge_sigma": 52, "edge_segments": 28,
    "bottom_margin": 12, "reveal_distance": 150, "slide_duration": 340,
    "blur": "auto", "monitor": "primary",
}


@dataclass
class DockSettings:
    icon_width: int = 40       # slot size; the icon image itself is icon_size
    icon_height: int = 38
    icon_size: int = 32
    gap: int = 6
    padding: int = 12
    group_gap: int = 6         # extra gap before running-but-unpinned apps
    height: int = 62
    radius: int = 22
    bulge_amplitude: float = 10
    bulge_sigma: float = 44
    edge_segments: int = 28
    bottom_margin: int = 10
    reveal_distance: int = 150
    slide_duration: int = 340
    # "auto": capture + blur the desktop on X11, trust the compositor on Wayland.
    # "compositor": the compositor blurs (picom/KWin rules); we only draw glass.
    # "capture": always capture the desktop and blur it ourselves.
    blur: str = "auto"
    monitor: object = "primary"  # "primary" or a monitor index

    @classmethod
    def from_json(cls, raw):
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known})

    def overrides(self):
        defaults = asdict(DockSettings())
        return {k: v for k, v in asdict(self).items() if v != defaults[k]}


class ConfigStore:
    def __init__(self, path=DEFAULT_PATH):
        self.path = path
        self.dock = DockSettings()
        self.apps = []
        if os.path.exists(path):
            self._load()
        else:
            self._seed()
            self.save()

    # ---- persistence

    def _load(self):
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        dock = data.get("dock", {})
        legacy = data.get("version", 1) < CONFIG_VERSION
        if legacy:
            dock = {k: v for k, v in dock.items() if _V1_DEFAULTS.get(k) != v}
        self.dock = DockSettings.from_json(dock)
        self.apps = [AppEntry.from_json(a) for a in data.get("apps", []) if "id" in a and "name" in a]
        if legacy:
            self.save()

    def _seed(self):
        from .apps.desktop import entry_from_desktop

        unique = {}
        for entry in filter(None, (entry_from_desktop(d, pinned=True) for d in FIRST_RUN_APPS)):
            unique.setdefault(entry.id, entry)
        self.apps = list(unique.values())

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        data = {
            "version": CONFIG_VERSION,
            "dock": self.dock.overrides(),
            "apps": [a.to_json() for a in self.apps],
        }
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    # ---- app list

    def get(self, app_id):
        return next((a for a in self.apps if a.id == app_id), None)

    def pinned(self):
        return [a for a in self.apps if a.pinned]

    def set_pinned_order(self, ids):
        """Pinned entries in `ids` order first, everything else after."""
        rank = {app_id: i for i, app_id in enumerate(ids)}
        self.apps.sort(key=lambda a: rank.get(a.id, len(rank)))
