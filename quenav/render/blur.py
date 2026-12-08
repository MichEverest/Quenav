"""Separable box blur on raw pixel buffers.

Three box passes approximate a gaussian. Each pass is a running sum, so cost
does not grow with the radius; callers keep images tiny (they downscale
first), which is what makes pure Python fast enough.
"""


def _blur_line(line, radius):
    last = len(line) - 1
    win = 2 * radius + 1
    acc = line[0] * (radius + 1) + sum(line[min(i, last)] for i in range(1, radius + 1))
    out = bytearray(len(line))
    for x in range(len(line)):
        out[x] = acc // win
        acc += line[min(x + radius + 1, last)] - line[max(x - radius, 0)]
    return out


def _blur_axis(buf, n_lines, length, line_start, step, radius):
    for n in range(n_lines):
        s = line_start(n)
        sl = slice(s, s + length * step, step)
        buf[sl] = _blur_line(buf[sl], radius)


def box_blur(buf, width, height, stride, channels, radius, passes=3):
    """Blur `buf` (bytearray, row-major, `channels` interleaved) in place."""
    for _ in range(passes):
        for c in range(channels):
            _blur_axis(buf, height, width, lambda y, c=c: y * stride + c, channels, radius)
            _blur_axis(buf, width, height, lambda x, c=c: x * channels + c, stride, radius)
