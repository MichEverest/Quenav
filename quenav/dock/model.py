"""Which icons the dock shows, in which order, and pin/reorder persistence."""
from ..apps.desktop import guess_entry
from .item import DockItem

GUEST_PREFIX = "run:"  # key prefix for running apps that are not in the config


class _GroupMatcher:
    """Hands each running window group to at most one dock item."""

    def __init__(self, groups):
        self._free = dict(groups)

    def claim(self, keys):
        hits = [k for k, g in self._free.items() if g.keys & keys]
        return [self._free.pop(k) for k in hits]

    def leftovers(self):
        return list(self._free.values())


class DockModel:
    def __init__(self, config, tracker, animator):
        self.config = config
        self.tracker = tracker
        self.animator = animator
        self.items = []
        self._arrival = []  # keys of unpinned running items, in order of first appearance

    # ---- building the item list

    def refresh(self):
        matcher = _GroupMatcher(self.tracker.groups())
        previous = {it.key: it for it in self.items}
        pinned = [self._configured(e, matcher, previous) for e in self.config.pinned()]
        known = (self._configured(e, matcher, previous) for e in self.config.apps if not e.pinned)
        running = [it for it in known if it.windows]
        running += [self._guest(g, previous) for g in matcher.leftovers()]
        self.items = pinned + self._by_arrival(running)
        return self.items

    def _reuse(self, key, entry, previous):
        item = previous.get(key) or DockItem(key, entry, self.animator)
        item.entry = entry
        return item

    def _configured(self, entry, matcher, previous):
        item = self._reuse(entry.id, entry, previous)
        item.set_windows(matcher.claim(entry.match_keys()))
        return item

    def _guest(self, group, previous):
        key = GUEST_PREFIX + group.key
        entry = previous[key].entry if key in previous else guess_entry(group)
        item = self._reuse(key, entry, previous)
        item.set_windows([group])
        return item

    def _by_arrival(self, running):
        keys = {it.key for it in running}
        self._arrival = [k for k in self._arrival if k in keys]
        self._arrival += [it.key for it in running if it.key not in self._arrival]
        return sorted(running, key=lambda it: self._arrival.index(it.key))

    # ---- user actions

    def split(self):
        return [it for it in self.items if it.pinned], [it for it in self.items if not it.pinned]

    def set_pinned(self, item, pinned):
        entry = self._adopt(item.entry)
        item.entry, item.key = entry, entry.id
        entry.pinned = pinned
        if pinned:  # newly pinned apps go to the end of the pinned group
            self.config.set_pinned_order([a.id for a in self.config.pinned() if a is not entry] + [entry.id])
        self.config.save()
        return self.refresh()

    def _adopt(self, entry):
        """The config's own entry for `entry`, adding it if it is new. A guessed
        entry that collides with a known id teaches that one its window classes."""
        existing = self.config.get(entry.id)
        if existing is None:
            self.config.apps.append(entry)
            return entry
        if existing is not entry:
            existing.wm_class = sorted(set(existing.wm_class) | set(entry.wm_class))
        return existing

    def reorder(self, pinned_items):
        self.config.set_pinned_order([it.entry.id for it in pinned_items])
        self.config.save()
        self.items = list(pinned_items) + [it for it in self.items if not it.pinned]
