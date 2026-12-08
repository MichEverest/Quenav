import unittest

import cairo

from quenav.core.geometry import Rect, bulge, layout_slots, panel_path


class BulgeTest(unittest.TestCase):
    def test_peak_is_amplitude_at_cursor(self):
        self.assertAlmostEqual(bulge(100, 100, 10, 44), 10)

    def test_symmetric_and_decaying(self):
        self.assertAlmostEqual(bulge(60, 100, 10, 44), bulge(140, 100, 10, 44))
        self.assertLess(bulge(300, 100, 10, 44), 0.01)

    def test_flat_without_cursor_or_amplitude(self):
        self.assertEqual(bulge(100, None, 10, 44), 0)
        self.assertEqual(bulge(100, 100, 0, 44), 0)


class LayoutSlotsTest(unittest.TestCase):
    def test_widths_and_group_gap(self):
        offsets, width = layout_slots(2, 1, icon_w=40, gap=6, pad=12, group_gap=6)
        self.assertEqual(offsets, [12, 58, 110])
        self.assertEqual(width, 110 + 40 + 12)

    def test_no_group_gap_without_pinned(self):
        offsets, _ = layout_slots(0, 2, 40, 6, 12, 6)
        self.assertEqual(offsets, [12, 58])

    def test_empty_dock_has_room_for_one_slot(self):
        self.assertEqual(layout_slots(0, 0, 40, 6, 12, 6), ([], 64))


class PanelPathTest(unittest.TestCase):
    def _extents(self, lift):
        cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
        panel_path(cr, Rect(0, 50, 300, 62), 22, lift)
        return cr.fill_extents()

    def test_flat_panel_matches_rect(self):
        x0, y0, x1, y1 = self._extents(lambda x: 0)
        self.assertAlmostEqual(y0, 50, delta=0.5)
        self.assertAlmostEqual(y1, 112, delta=0.5)
        self.assertAlmostEqual(x1 - x0, 300, delta=0.5)

    def test_crest_raises_only_the_top(self):
        x0, y0, x1, y1 = self._extents(lambda x: bulge(x, 150, 10, 44))
        self.assertAlmostEqual(y0, 40, delta=0.6)
        self.assertAlmostEqual(y1, 112, delta=0.5)


if __name__ == "__main__":
    unittest.main()
