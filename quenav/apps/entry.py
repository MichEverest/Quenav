import re
from dataclasses import asdict, dataclass, field, fields


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "app"


@dataclass
class AppEntry:
    """An app the dock knows about: pinned, or remembered from a past run.

    `icon` may be a file path, a theme icon name or a 1–2 character glyph.
    `wm_class` lists extra window classes that belong to this app.
    """

    id: str
    name: str
    command: str = ""
    icon: str = ""
    color: str = ""
    pinned: bool = False
    desktop: str = ""
    wm_class: list = field(default_factory=list)

    @classmethod
    def from_json(cls, raw):
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known})

    def to_json(self):
        return {k: v for k, v in asdict(self).items() if v not in ("", []) or k == "pinned"}

    def match_keys(self):
        keys = {self.id.lower(), *(c.lower() for c in self.wm_class)}
        if self.desktop:
            keys.add(self.desktop.lower().removesuffix(".desktop"))
        return keys
