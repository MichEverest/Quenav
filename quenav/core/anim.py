"""Easing curves, tweens, and an animator that only ticks while something moves."""
import math

from gi.repository import GLib


def now_ms():
    return GLib.get_monotonic_time() / 1000.0


def linear(t):
    return t


def ease_out_cubic(t):
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t, s=1.25):
    """Ease-out with a light overshoot (s≈1.25 gives a ~4% bounce)."""
    t -= 1.0
    return t * t * ((s + 1.0) * t + s) + 1.0


_PUNCH_KEYS = ((0.0, 1.0), (0.3, 0.84), (0.65, 1.16), (1.0, 1.0))


def punch_scale(p):
    """Keyframes 1 → 0.84 → 1.16 → 1 over p in [0, 1], cosine-smoothed."""
    for (p0, v0), (p1, v1) in zip(_PUNCH_KEYS, _PUNCH_KEYS[1:]):
        if p <= p1:
            k = 0.5 - 0.5 * math.cos(math.pi * (p - p0) / (p1 - p0))
            return v0 + (v1 - v0) * k
    return 1.0


class Tween:
    __slots__ = ("_animator", "value", "start", "target", "t0", "duration", "ease")

    def __init__(self, animator, value=0.0):
        self._animator = animator
        self.value = self.start = self.target = float(value)
        self.t0 = self.duration = 0.0
        self.ease = ease_out_cubic

    @property
    def active(self):
        return self.value != self.target

    def to(self, target, duration, ease=ease_out_cubic):
        target = float(target)
        if target == self.target:
            return
        self.start, self.target = self.value, target
        self.t0, self.duration, self.ease = now_ms(), duration, ease
        self._animator.start(self)

    def jump(self, value):
        self.value = self.start = self.target = float(value)

    def restart(self, start, target, duration, ease=linear):
        self.jump(start)
        self.to(target, duration, ease)

    def step(self, t):
        """Advance to time t; returns True while still animating."""
        p = (t - self.t0) / self.duration if self.duration > 0 else 1.0
        if p >= 1.0:
            self.value = self.target
            return False
        self.value = self.start + (self.target - self.start) * self.ease(max(p, 0.0))
        return True


class Follow:
    """Chases a moving target with exponential smoothing.

    Pointer motion events arrive at irregular intervals; feeding them straight
    to the crest makes it step. Easing toward the latest position on every
    frame makes it glide, independent of frame rate and without overshoot.
    """

    __slots__ = ("_animator", "value", "target", "tau", "_last")
    SETTLE = 0.05

    def __init__(self, animator, tau_ms):
        self._animator = animator
        self.value = self.target = None
        self.tau = tau_ms
        self._last = None

    def set(self, target, snap=False):
        if snap or self.value is None:
            self.value = target
        self.target = target
        if self.value != target:
            self._animator.start(self)

    def step(self, t):
        dt = 16.7 if self._last is None else t - self._last
        self._last = t
        self.value += (self.target - self.value) * (1.0 - math.exp(-max(dt, 0.0) / self.tau))
        if abs(self.target - self.value) < self.SETTLE:
            self.value = self.target
            self._last = None  # next chase starts from a fresh frame interval
            return False
        return True


class Animator:
    """Steps active tweens from a widget's frame clock.

    The tick callback is only installed while at least one tween is moving,
    so an idle dock costs no CPU.
    """

    def __init__(self, widget, on_frame, on_idle=None):
        self._widget = widget
        self._on_frame = on_frame
        self._on_idle = on_idle
        self._active = set()
        self._ticking = False

    @property
    def running(self):
        return self._ticking

    def tween(self, value=0.0):
        return Tween(self, value)

    def follow(self, tau_ms):
        return Follow(self, tau_ms)

    def start(self, tween):
        self._active.add(tween)
        if not self._ticking:
            self._ticking = True
            self._widget.add_tick_callback(self._tick)

    def _tick(self, _widget, clock):
        # Frame time, not wall time: every tween advances by exactly one
        # presented frame, so motion stays even when a frame runs late.
        t = clock.get_frame_time() / 1000.0
        self._active = {tw for tw in self._active if tw.step(t)}
        self._on_frame()
        if self._active:
            return True
        self._ticking = False
        if self._on_idle:
            self._on_idle()
        return False
