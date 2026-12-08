"""Liquid-glass material painted inside any closed outline.

Layers, bottom to top:
  1. the backdrop, nearly clear;
  2. refraction: bands along the inside of the rim sample the backdrop from
     further out, so the scene bends at the edge like a thick lens;
  3. tint with a top sheen and bottom shade, for a sense of volume;
  4. a specular highlight that follows the cursor across the crest;
  5. an inner rim and a bright outer rim with corner glints.

The material is described by a `shape(cr, inset)` callback that appends the
outline shrunk by `inset` px. That lets every layer be a plain fill or a thin
stroke with no clip: combining a curved clip with each layer made cairo build
a panel-sized mask per layer (~0.9 ms each). The refraction bands are nested
inset fills, outermost (strongest lens) first.

Everything that depends only on the shape's size (the rim lighting) is
cached, so a frame costs one stroke per rim instead of three.
"""
import math

import cairo

from ..core.geometry import Rect

RIM_WIDTH = 1.2
INNER_RIM_WIDTH = 2.5


def _over(top, bottom):
    """RGBA of `top` composited over `bottom` (straight alpha)."""
    ta, ba = top[3], bottom[3]
    a = ta + ba * (1 - ta)
    if a == 0:
        return (0, 0, 0, 0)
    rgb = ((top[i] * ta + bottom[i] * ba * (1 - ta)) / a for i in range(3))
    return (*rgb, a)


def _vertical(y0, y1, stops):
    grad = cairo.LinearGradient(0, y0, 0, y1)
    for offset, rgba in stops:
        grad.add_color_stop_rgba(offset, *rgba)
    return grad


def _radial(x, y, radius, stops):
    grad = cairo.RadialGradient(x, y, 0, x, y, radius)
    for offset, rgba in stops:
        grad.add_color_stop_rgba(offset, *rgba)
    return grad


def _lens(bounds, shift):
    """User-space matrix mapping each point outward from the centre so that
    points on the rim sample `shift` px beyond it."""
    kx = (bounds.w / 2 + shift) / (bounds.w / 2)
    ky = (bounds.h / 2 + shift) / (bounds.h / 2)
    return cairo.Matrix(xx=kx, yy=ky, x0=bounds.cx * (1 - kx), y0=bounds.cy * (1 - ky))


class Glass:
    SPECULAR_LEVELS = 16  # the highlight fades through this many cached sprites
    MARGIN = 2

    def __init__(self, style):
        self.style = style
        self._rim = (None, None)     # (key, surface)
        self._layers = (None, None)  # (key, [(inset, surface)])
        self._sprites = {}           # (height, level) -> surface

    def paint(self, cr, shape, bounds: Rect, backdrop=None, highlight=None, headroom=0, static=False):
        """Paint glass in `shape` (see module doc). `bounds` is the flat shape
        the outline is based on; `headroom` is how far above it the outline
        may rise (the crest); `highlight` is (x, 0..1) or None.

        `static` means the bounds are at rest (not sliding or resizing): the
        refraction layers, which only depend on bounds and backdrop, then come
        from cache as plain untransformed images, and only the outline (the
        crest) is new each frame."""
        ready = backdrop is not None and backdrop.ready
        layers = self._cached_layers(bounds, backdrop, headroom) if static and ready else None
        if layers:
            for inset, surface in layers:
                self._fill(cr, shape, inset, self._anchored(surface, bounds, headroom))
        else:
            if ready:
                self._refraction(cr, shape, bounds, backdrop)
            self._fill(cr, shape, 0, self._body(bounds))
        if highlight and self.style.specular:
            self._specular(cr, shape, bounds, *highlight)
        if self.style.inner_rim:
            self._stroke(cr, shape, INNER_RIM_WIDTH / 2, INNER_RIM_WIDTH, self._inner_light(bounds))
        rim = self._anchored(self._rim_light(bounds.w, bounds.h, headroom), bounds, headroom)
        self._stroke(cr, shape, 0, RIM_WIDTH, rim)

    def warmup_jobs(self, bounds, backdrop=None, headroom=0):
        """Small jobs that build every cache a static frame at `bounds` needs."""
        yield lambda: self._rim_light(bounds.w, bounds.h, headroom)
        if backdrop is not None and backdrop.ready:
            yield lambda: self._cached_layers(bounds, backdrop, headroom)
        levels = range(1, self.SPECULAR_LEVELS + 1)
        for chunk in (levels[i:i + 4] for i in range(0, len(levels), 4)):
            yield lambda chunk=chunk: [self._sprite(bounds.h, level) for level in chunk]

    # ---- primitives

    @staticmethod
    def _fill(cr, shape, inset, source):
        shape(cr, inset)
        cr.set_source(source)
        cr.fill()

    @staticmethod
    def _stroke(cr, shape, inset, width, source):
        shape(cr, inset)
        cr.set_line_width(width)
        cr.set_source(source)
        cr.stroke()

    def _anchored(self, surface, bounds, headroom):
        """`surface` laid out with its (MARGIN, MARGIN + headroom) at bounds' corner."""
        pat = cairo.SurfacePattern(surface)
        pat.set_matrix(cairo.Matrix(x0=self.MARGIN - bounds.x, y0=self.MARGIN + headroom - bounds.y))
        return pat

    def _canvas(self, bounds, headroom):
        m = self.MARGIN
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(bounds.w) + 2 * m,
                                     math.ceil(bounds.h + headroom) + 2 * m)
        cr = cairo.Context(surface)
        cr.translate(m - bounds.x, m + headroom - bounds.y)
        return surface, cr

    # ---- refraction and body

    def _bands(self, bounds):
        """(inset, lens shift) per nested fill: at distance d from the edge the
        strongest shift whose band still reaches d wins; the core is unshifted."""
        bands = sorted(self.style.refraction)  # narrowest band first
        insets = [0] + [width for width, _ in bands]
        shifts = [shift for _, shift in bands] + [0]
        return [(i, s) for i, s in zip(insets, shifts) if 2 * i < bounds.h]

    def _refraction(self, cr, shape, bounds, backdrop):
        for inset, shift in self._bands(bounds):
            self._fill(cr, shape, inset, backdrop.pattern(_lens(bounds, shift) if shift else None))

    def _cached_layers(self, bounds, backdrop, headroom):
        """Per band: the lensed backdrop with the body already composited on
        it (the backdrop is opaque, so this equals painting them in turn)."""
        key = (bounds, headroom, backdrop.version)
        if self._layers[0] != key:
            layers = []
            for inset, shift in self._bands(bounds):
                surface, cr = self._canvas(bounds, headroom)
                cr.set_source(backdrop.pattern(_lens(bounds, shift) if shift else None))
                cr.paint()
                cr.set_source(self._body(bounds))
                cr.paint()
                layers.append((inset, surface))
            self._layers = (key, layers)
        return self._layers[1]

    def _body(self, bounds):
        """Tint, sheen and shade pre-composited into a single gradient."""
        st = self.style
        return _vertical(bounds.y, bounds.bottom, (
            (0.0, _over((1, 1, 1, st.sheen), st.tint)),
            (0.45, st.tint),
            (0.6, st.tint),
            (1.0, _over((0, 0, 0, st.shade), st.tint)),
        ))

    # ---- highlights

    def _sprite(self, height, level):
        """The specular ellipse at intensity level/SPECULAR_LEVELS, cached:
        evaluating a radial gradient per pixel every frame is costly."""
        key = (round(height), level)
        sprite = self._sprites.get(key)
        if sprite is None:
            ry = math.ceil(height * 0.75)
            rx = math.ceil(ry * 2.6)
            alpha = self.style.specular * level / self.SPECULAR_LEVELS
            sprite = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2 * rx, 2 * ry)
            cr = cairo.Context(sprite)
            light = _radial(0, 0, ry, ((0, (1, 1, 1, alpha)), (0.5, (1, 1, 1, alpha * 0.35)), (1, (1, 1, 1, 0))))
            # The pattern matrix squashes x into the circle: a flat ellipse.
            light.set_matrix(cairo.Matrix(xx=ry / rx, x0=-ry, y0=-ry))
            cr.set_source(light)
            cr.paint()
            self._sprites[key] = sprite
        return sprite

    def _specular(self, cr, shape, bounds, x, strength):
        """A wide, flat ellipse of light under the crest, like a reflection,
        placed on whole pixels so it composites on pixman's fast path."""
        level = round(strength * self.SPECULAR_LEVELS)
        if level <= 0:
            return
        sprite = self._sprite(bounds.h, level)
        left = round(x) - sprite.get_width() // 2
        top = round(bounds.y) - sprite.get_height() // 2
        cr.save()
        cr.rectangle(left, top, sprite.get_width(), sprite.get_height())
        cr.clip()
        shape(cr, 0)
        cr.set_source_surface(sprite, left, top)
        cr.fill()
        cr.restore()

    def _inner_light(self, bounds):
        a = self.style.inner_rim
        return _vertical(bounds.y, bounds.bottom, ((0, (1, 1, 1, a)), (0.5, (1, 1, 1, 0)), (1, (1, 1, 1, a / 2))))

    def _rim_light(self, w, h, headroom):
        """Cached image of the rim's lighting for a w×h shape: vertical falloff
        plus glints at the top-left and bottom-right corners."""
        key = (round(w), round(h), round(headroom))
        if self._rim[0] != key:
            st = self.style
            surface, cr = self._canvas(Rect(0, 0, w, h), headroom)
            cr.set_operator(cairo.OPERATOR_ADD)
            top, mid, bottom = st.rim
            cr.set_source(_vertical(0, h, ((0, (1, 1, 1, top)), (0.5, (1, 1, 1, mid)), (1, (1, 1, 1, bottom)))))
            cr.paint()
            if st.glint:
                reach = max(h * 1.6, 40)
                for x, y, a in ((h * 0.4, 0, st.glint), (w - h * 0.4, h, st.glint * 0.6)):
                    cr.set_source(_radial(x, y, reach, ((0, (1, 1, 1, a)), (1, (1, 1, 1, 0)))))
                    cr.paint()
            self._rim = (key, surface)
        return self._rim[1]
