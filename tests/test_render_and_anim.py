import unittest

from quenav.core.anim import Follow, ease_out_back, punch_scale
from quenav.dock.drag import Drag, Press
from quenav.render.blur import box_blur


class BlurTest(unittest.TestCase):
    def test_constant_image_is_unchanged(self):
        buf = bytearray([120] * 30)
        box_blur(buf, 10, 3, 10, 1, radius=2)
        self.assertEqual(set(buf), {120})

    def test_spike_spreads_and_keeps_rough_energy(self):
        buf = bytearray(81)
        buf[40] = 255
        box_blur(buf, 9, 9, 9, 1, radius=1, passes=1)
        self.assertEqual(buf[40], 255 // 9)
        self.assertEqual(buf[30], 255 // 9)
        self.assertEqual(buf[0], 0)


class AnimTest(unittest.TestCase):
    def test_punch_keyframes(self):
        self.assertAlmostEqual(punch_scale(0.0), 1.0)
        self.assertAlmostEqual(punch_scale(0.3), 0.84)
        self.assertAlmostEqual(punch_scale(0.65), 1.16)
        self.assertAlmostEqual(punch_scale(1.0), 1.0)

    def test_ease_out_back_overshoots_then_lands(self):
        self.assertGreater(max(ease_out_back(t / 20) for t in range(21)), 1.0)
        self.assertAlmostEqual(ease_out_back(1.0), 1.0)


class _Item:
    def __init__(self, name, pinned=True):
        self.name, self.pinned, self.float_x = name, pinned, None


class DragTest(unittest.TestCase):
    def test_only_pinned_left_button_drags_past_threshold(self):
        self.assertFalse(Press(_Item("a"), 100, 1).starts_drag(103))
        self.assertTrue(Press(_Item("a"), 100, 1).starts_drag(110))
        self.assertFalse(Press(_Item("a"), 100, 3).starts_drag(110))
        self.assertFalse(Press(_Item("a", pinned=False), 100, 1).starts_drag(110))

    def test_arrange_moves_dragged_item(self):
        a, b, c = _Item("a"), _Item("b"), _Item("c")
        drag = Drag(a, grab_dx=5, index=2)
        self.assertEqual(drag.arrange([a, b, c]), [b, c, a])
        drag.move(100)
        self.assertEqual(a.float_x, 95)
        drag.finish()
        self.assertIsNone(a.float_x)


class _Animator:
    def __init__(self):
        self.started = []

    def start(self, tween):
        self.started.append(tween)


class FollowTest(unittest.TestCase):
    def test_glides_toward_target_and_settles(self):
        follow = Follow(_Animator(), tau_ms=50)
        follow.set(0.0)
        follow.set(100.0)
        follow.step(0.0)
        first = follow.value
        self.assertTrue(0 < first < 100)
        t = 0.0
        while follow.step(t):
            t += 16.7
        self.assertEqual(follow.value, 100.0)
        self.assertLess(t, 1000)

    def test_snap_jumps_immediately(self):
        follow = Follow(_Animator(), tau_ms=50)
        follow.set(10.0)
        follow.set(80.0, snap=True)
        self.assertEqual(follow.value, 80.0)


if __name__ == "__main__":
    unittest.main()
