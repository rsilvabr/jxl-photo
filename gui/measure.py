"""How much a result differs from its original, to an eye.

Two programs of libjxl do the measuring, and nothing here has an opinion of
its own. Butteraugli makes a map of where the change shows: that finds the
places. SSIMULACRA 2 gives each place a score on a scale its authors published
(90 and up: not to be told apart even when the two flicker at 100 %): the
lowest of them is the verdict.

Both see what the screen shows: 16-bit sRGB, after the same conversion for the
original and the result.
"""
import math
import os
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import engine, paths

TILE = 1024          # Butteraugli needs 230 bytes a pixel: a whole 45 MP photo would take 10 GB
MARGIN = 64          # with it a tile's map is the whole photo's own, number by number
BLOCK = 8            # the map is kept in blocks of 8 x 8 pixels
SPOT = 512           # a place: the square SSIMULACRA 2 looks at
SMALLEST = 128       # ... and the least it is given


def lanes():
    from .compare import free_memory
    return max(1, min(5, (os.cpu_count() or 2) // 5, int(free_memory() // (1 << 30))))


def _write(path, a):
    """A PPM, 16 bits. O_SHORT_LIVED: Windows keeps it in memory if it can."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0)
                 | getattr(os, "O_SHORT_LIVED", 0))
    with os.fdopen(fd, "wb") as f:
        f.write(b"P6\n%d %d\n65535\n" % (a.shape[1], a.shape[0]))
        f.write(a.astype(">u2").tobytes())


def _read_pfm(path):
    with open(path, "rb") as f:
        kind, size, scale = f.readline(), f.readline().split(), f.readline()
        a = np.frombuffer(f.read(), "<f4" if scale.startswith(b"-") else ">f4")
    if kind.strip() != b"Pf":
        raise RuntimeError("butteraugli wrote another kind of map")
    return a.reshape(int(size[1]), int(size[0]))[::-1]              # it is kept bottom up


class _Folder:
    """Passing files under plain names: the tools run inside, so no path of
    the user's is ever on their command line."""

    def __enter__(self):
        base = paths.cache_dir() / "measure"
        base.mkdir(parents=True, exist_ok=True)
        self.d = tempfile.mkdtemp(dir=base)
        return self

    def __exit__(self, *a):
        shutil.rmtree(self.d, ignore_errors=True)

    def pair(self, name, o, r):
        _write(os.path.join(self.d, name + "o.ppm"), o)
        _write(os.path.join(self.d, name + "r.ppm"), r)
        return [name + "o.ppm", name + "r.ppm"]


def _edges(n):
    k = max(1, round(n / TILE))
    return [n * i // k // BLOCK * BLOCK for i in range(k)] + [n]


def _each(work, jobs, holder):
    """work(job, its own holder), several at a time, stopped as one."""
    many = engine.Many(len(jobs))
    holder[0] = many
    if getattr(holder, "many", None) and holder.many.killed:       # part of a larger work, stopped just now
        many.kill()

    def one(i):
        if many.killed:
            raise InterruptedError
        r = work(jobs[i], many.holders[i])
        if many.killed:
            raise InterruptedError
        return r
    try:
        with ThreadPoolExecutor(lanes()) as pool:
            return list(pool.map(one, range(len(jobs))))
    finally:
        holder[0] = None


def visibility_map(o, r, holder=None):
    """Butteraugli's distance for each block of 8 x 8 pixels (its mean there):
    0 is no difference, 1 about where a good eye in a good light starts."""
    h, w = o.shape[:2]
    ys, xs = _edges(h), _edges(w)
    out = np.zeros((math.ceil(h / BLOCK), math.ceil(w / BLOCK)), np.float32)
    jobs = [(ys[j], ys[j + 1], xs[i], xs[i + 1]) for j in range(len(ys) - 1) for i in range(len(xs) - 1)]

    with _Folder() as f:
        def work(job, hold):
            y0, y1, x0, x1 = job
            a, b, c, d = max(0, y0 - MARGIN), min(h, y1 + MARGIN), max(0, x0 - MARGIN), min(w, x1 + MARGIN)
            if np.array_equal(o[a:b, c:d], r[a:b, c:d]):
                return
            n = f"{y0}_{x0}"
            engine.run_bytes(engine.butteraugli_cmd(*f.pair(n, o[a:b, c:d], r[a:b, c:d]), n + ".pfm"),
                             None, hold, cwd=f.d, low=True)
            m = _read_pfm(os.path.join(f.d, n + ".pfm"))[y0 - a:y1 - a, x0 - c:x1 - c]
            out[y0 // BLOCK:math.ceil(y1 / BLOCK), x0 // BLOCK:math.ceil(x1 / BLOCK)] = _blocks(m)
            for x in ("o.ppm", "r.ppm", ".pfm"):
                os.unlink(os.path.join(f.d, n + x))
        _each(work, jobs, holder if holder is not None else [None])
    return out


def _blocks(m):
    h, w = m.shape
    m = np.pad(m, ((0, -h % BLOCK), (0, -w % BLOCK)), "edge")
    return m.reshape(m.shape[0] // BLOCK, BLOCK, m.shape[1] // BLOCK, BLOCK).mean((1, 3))


def _score(f, name, a, b, hold):
    if np.array_equal(a, b):
        return 100.0
    s = engine.run_bytes(engine.ssimulacra2_cmd(*f.pair(name, a, b)), None, hold, cwd=f.d, low=True)
    return round(float(s.split()[0]), 1)


def score(a, b, holder):
    """SSIMULACRA 2 for one pair of small pictures."""
    with _Folder() as f:
        return _score(f, "", a, b, holder)


def scores(o, r, rects, holder=None):
    """SSIMULACRA 2 for each rect (x0, y0, x1, y1); 100 is the same pixels."""
    with _Folder() as f:
        def work(job, hold):
            i, (x0, y0, x1, y1) = job
            return _score(f, str(i), o[y0:y1, x0:x1], r[y0:y1, x0:x1], hold)
        return _each(work, list(enumerate(rects)), holder if holder is not None else [None])


# --- places -------------------------------------------------------------------------

def _box(a, r):
    """Mean over (2r+1)^2 blocks, edges repeated."""
    for ax in (0, 1):
        n = 2 * r + 1
        p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], "edge")
        c = np.cumsum(p, axis=ax, dtype=np.float64)
        a = ((c[n:] - c[:-n]) if ax == 0 else (c[:, n:] - c[:, :-n])) / n
    return a.astype(np.float32)


def worst_places(vmap, count=8, window=256):
    """[(x, y)]: centres, in pixels, of the windows where the difference shows
    most, one per place, the worst first."""
    r = max(1, window // BLOCK // 2)
    p = _box(vmap ** 3, r)
    if min(vmap.shape) > 4 * r:                       # not the very edge of the frame
        p[:r], p[-r:], p[:, :r], p[:, -r:] = 0, 0, 0, 0
    out, apart = [], int(r * 2.6)
    for _ in range(count):
        y, x = divmod(int(np.argmax(p)), p.shape[1])
        if p[y, x] <= 1e-6:
            break
        out.append((int((x + 0.5) * BLOCK), int((y + 0.5) * BLOCK)))
        p[max(0, y - apart):y + apart + 1, max(0, x - apart):x + apart + 1] = 0
    return out


def kind(o, x, y, size=256):
    """What the original is like at a place, for a word beside it: "dark",
    "smooth", "grain" or "fine" (detail). Not a part of the measure."""
    h, w = o.shape[:2]
    x0, y0, x1, y1 = around(x, y, w, h, size)
    g = o[y0:y1, x0:x1].astype(np.float32).mean(2) / 257
    step = float(np.abs(np.diff(g, axis=1)).mean()) if g.shape[1] > 1 else 0.0
    if float(np.median(g)) < 30:
        return "dark"
    if step < 2 or min(g.shape) < 3 * BLOCK:
        return "smooth"
    b = _blocks(g)                                    # grain is gone in the mean of 8 x 8 pixels, detail is not
    left = np.abs(np.diff(b, 2, axis=1)).mean() + np.abs(np.diff(b, 2, axis=0)).mean()
    return "grain" if left / 4 < 0.6 * step else "fine"


def around(x, y, w, h, size=SPOT, grid=1):
    """The square of `size` around a point, moved to lie inside the photo.
    grid: its corner on a multiple of this. A JPEG cut across its own blocks
    takes more bytes, and other ones, than it does in the whole photo."""
    x0, y0 = max(0, min(w - size, x - size // 2)) // grid * grid, max(0, min(h - size, y - size // 2)) // grid * grid
    return x0, y0, min(w, x0 + size), min(h, y0 + size)


def spread(w, h, count=24):
    """Centres of squares spread evenly over the photo, never over each other."""
    k = math.sqrt(count * w / h)
    nx = max(1, min(w // SPOT, round(k)))
    ny = max(1, min(h // SPOT, round(count / k)))
    return [(int((i + 0.5) * w / nx), int((j + 0.5) * h / ny)) for j in range(ny) for i in range(nx)]


def measure(o, r, holder=None):
    """(map, [[x, y, score], ...]). Butteraugli's worst places, the lowest score
    first: the first place is the one the verdict speaks of. The two tools do
    not always point at the same place, so SSIMULACRA 2 also looks at squares
    spread over the photo; if one of those is its lowest, it is in the list."""
    h, w = o.shape[:2]
    vmap = visibility_map(o, r, holder)
    at = worst_places(vmap)
    if not at:
        return vmap, []
    more = spread(w, h)
    got = scores(o, r, [around(x, y, w, h) for x, y in at + more], holder)
    out = [[x, y, s] for (x, y), s in zip(at, got)]
    low = min(([x, y, s] for (x, y), s in zip(more, got[len(at):])), key=lambda p: p[2])
    if low[2] < min(p[2] for p in out):
        out = [low] + out[:7]
    return vmap, sorted(out, key=lambda p: p[2])


def region_score(o, r, vmap, rect, holder=None):
    """The user's own area: the score of the area itself when it is about as
    small as a place, else the lowest of the worst places in it."""
    h, w = o.shape[:2]
    x0, y0, x1, y1 = max(0, rect[0]), max(0, rect[1]), min(w, rect[2]), min(h, rect[3])
    if x1 <= x0 or y1 <= y0:
        return None
    if max(x1 - x0, y1 - y0) <= SPOT * 1.5:
        if min(x1 - x0, y1 - y0) < SMALLEST:
            x0, y0, x1, y1 = around((x0 + x1) // 2, (y0 + y1) // 2, w, h,
                                    max(SMALLEST, x1 - x0, y1 - y0))
        return scores(o, r, [(x0, y0, x1, y1)], holder)[0]
    part = vmap[y0 // BLOCK:math.ceil(y1 / BLOCK), x0 // BLOCK:math.ceil(x1 / BLOCK)]
    at = worst_places(part, 4)
    if not at:
        return 100.0
    rects = []
    for x, y in at:                                   # a place near the area's edge stays inside it
        a, b, c, d = around(x, y, x1 - x0, y1 - y0)
        rects.append((a + x0, b + y0, c + x0, d + y0))
    return min(scores(o, r, rects, holder))
