import json
import os
import tempfile
import unittest

from quenav.apps.entry import AppEntry
from quenav.config import ConfigStore, DockSettings


class ConfigStoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "config.json")

    def tearDown(self):
        self.dir.cleanup()

    def _write(self, data):
        with open(self.path, "w") as f:
            json.dump(data, f)

    def _read(self):
        with open(self.path) as f:
            return json.load(f)

    def test_v1_defaults_are_dropped_but_user_changes_kept(self):
        self._write({"dock": {"height": 76, "gap": 10, "reveal_distance": 200},
                     "apps": [{"id": "a", "name": "A", "pinned": True}]})
        store = ConfigStore(self.path)
        self.assertEqual(store.dock.height, DockSettings().height)
        self.assertEqual(store.dock.reveal_distance, 200)

    def test_only_overrides_are_saved(self):
        self._write({"version": 2, "dock": {"gap": 9}, "apps": []})
        ConfigStore(self.path).save()
        saved = self._read()
        self.assertEqual(saved["dock"], {"gap": 9})
        self.assertEqual(saved["version"], 2)

    def test_pinned_order(self):
        self._write({"version": 2, "apps": [
            {"id": i, "name": i, "pinned": True} for i in ("a", "b", "c")
        ] + [{"id": "x", "name": "x"}]})
        store = ConfigStore(self.path)
        store.set_pinned_order(["c", "a", "b"])
        self.assertEqual([a.id for a in store.apps], ["c", "a", "b", "x"])

    def test_unknown_fields_are_ignored(self):
        entry = AppEntry.from_json({"id": "a", "name": "A", "bogus": 1})
        self.assertEqual(entry.id, "a")

    def test_match_keys(self):
        entry = AppEntry("term", "T", desktop="org.gnome.Terminal.desktop", wm_class=["Gnome-terminal"])
        self.assertEqual(entry.match_keys(), {"term", "gnome-terminal", "org.gnome.terminal"})


if __name__ == "__main__":
    unittest.main()
