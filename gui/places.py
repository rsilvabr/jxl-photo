"""Where a later edit shows the loss first: dark places with fine detail, for "Show me a hard place".

The verdict's worst parts are those of the photo as it is. Once it is made brighter (push.py) the loss comes out
somewhere else, and at four or six stops most of a photo is only white. So the places are looked for anew, in two steps:

1. A rule over the whole photo, as it is after the push: dark before, neither black nor burnt after, with texture.
   Alone it would go to busy grass, where texture hides the loss.
2. So the best of them are compressed at distance 1, pushed and scored: the lowest comes first.

No verdict and no size hangs on it: it is only a way to go there. Distance 1 for all of them, so that a place stays
the same one while the distances are tried.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import engine, measure, push
from . import imaging as im

SIDE = 256                                           # of a place, in pixels
MOST = 12                                            # places the rule hands on
STRIP = 512                                          # rows at a time
FINE, GOOD = 7.0, 0.15                               # the least texture (steps of the screen after the push), the least mark of the rule
AT = 1.0                                             # the distance they are tried at
SIDES = max(1, min(6, (os.cpu_count() or 1) // 4))   # so many of them side by side


def _after(how):
    """A table from the screen's 16 bits to the same after the push."""
    x = push.curve(push._srgb(np.linspace(0.0, 1.0, 65536)), how)
    return np.round(np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-12) ** (1 / 2.4) - 0.055) * 65535).astype(np.uint16)


def by_rule(s16, how, count=MOST):
    """[(x, y)]: centres of dark places with texture in a photo of 16-bit sRGB, the best first."""
    table, k = _after(how), measure.BLOCK
    h, w = s16.shape[0] // k * k, s16.shape[1] // k * k
    if min(h, w) < SIDE:
        return []
    mean, fine, burnt = (np.empty((h // k, w // k), np.float32) for _ in range(3))

    def one(y0):
        y1 = min(y0 + STRIP, h)
        g, at = table[s16[y0:y1, :w]], slice(y0 // k, y1 // k)
        y = (g[..., 0] * 0.25 + g[..., 1] * 0.65 + g[..., 2] * 0.1).astype(np.float32) / 257
        blocks = lambda a, n: a.reshape(a.shape[0] // n, n, -1, n).mean((1, 3))
        mean[at] = blocks(y, k)
        p = blocks(y, 2)                             # texture by pairs of pixels: the noise of single ones counts half
        fine[at] = blocks(np.abs(np.diff(p, axis=1, append=p[:, -1:])) + np.abs(np.diff(p, axis=0, append=p[-1:])), k // 2)
        burnt[at] = blocks((g.max(-1) > 64500).astype(np.float32), k)
    with ThreadPoolExecutor(SIDES) as pool:
        list(pool.map(one, range(0, h, STRIP)))
    r, small = SIDE // k // 2, s16[k // 2:h:k, k // 2:w:k].astype(np.float32).mean(-1) / 257
    after, texture, white, before = (measure._box(a, r) for a in (mean, np.minimum(fine, 40), burnt, small))
    shape = np.sqrt(np.maximum(measure._box(mean ** 2, r) - after ** 2, 0))      # what is larger than grain
    mark = np.clip((after - 25) / 35, 0, 1) * np.clip((190 - after) / 50, 0, 1) * np.clip((95 - before) / 60, 0, 1) * \
        np.clip(texture / 14, 0, 1.6) * np.clip(shape / 10, 0.25, 1.3) * np.clip(1 - white * 6, 0, 1)
    mark[texture < FINE] = 0
    if min(mark.shape) > 4 * r:                      # not the very edge of the frame
        mark[:r], mark[-r:], mark[:, :r], mark[:, -r:] = 0, 0, 0, 0
    out = []
    for _ in range(count):
        y, x = divmod(int(np.argmax(mark)), mark.shape[1])
        if mark[y, x] < GOOD:
            break
        out.append((x * k + k // 2, y * k + k // 2))
        mark[max(0, y - 2 * r):y + 2 * r + 1, max(0, x - 2 * r):x + 2 * r + 1] = 0
    return out


def hardest(s16, whole, piece, how, holder=None):
    """[[x, y, score]], the hardest first; [] when nothing in the photo is dark and has detail. whole: the photo's own
    pixels as they are shown; piece(rect, holder): the same rect after the compression, in the photo's own profile."""
    w, h, at = s16.shape[1], s16.shape[0], by_rule(s16, how)
    if not at:
        return []

    def one(job, hold):
        x0, y0, x1, y1 = measure.around(*job, w, h, SIDE, measure.BLOCK)
        o = im.Pixels(np.ascontiguousarray(whole.a[y0:y1, x0:x1]), whole.icc)
        a, b = (im.to_srgb16(push.pushed(q, how)) for q in (o, piece((x0, y0, x1, y1), hold)))
        return measure.score(a, b, hold)
    many = engine.Many(len(at))
    if holder is not None:
        holder[0] = many
    try:
        def turn(i):
            if many.killed:
                raise InterruptedError
            return one(at[i], many.holders[i])
        with ThreadPoolExecutor(SIDES) as pool:
            got = list(pool.map(turn, range(len(at))))
    finally:
        if holder is not None:
            holder[0] = None
    return sorted(([x, y, s] for (x, y), s in zip(at, got)), key=lambda p: p[2])
