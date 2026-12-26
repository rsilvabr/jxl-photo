"""Which photos of a folder say the most about it: a dozen as unlike each other
as they come. Two quick looks and no opinion about quality:

  what the camera noted (ISO, model), from the header alone, for up to 600
  photos spread over the folder;
  how light, how detailed and how colourful the picture is, from a few bands
  of rows of the best 48 candidates.
"""
import math
import re
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import tifffile

from . import imaging as im
from .library import tools

ASKED, POOL, POOL_JXL = 600, 48, 24       # a JXL has to be decoded to be looked at
BLOCK = 16


# --- what the camera noted --------------------------------------------------------

def noted(path, kind):
    """{"iso": 6400 or 0, "camera": "Z 8" or ""}; never an error."""
    iso, make, model = 0, "", ""
    try:
        if kind == "tiff":
            with tifffile.TiffFile(path) as t:
                tags = t.pages[0].tags
                make, model = (tags.valueof(n) or "" for n in (271, 272))
                more = tags.valueof(34665)
                iso = more.get("ISOSpeedRatings") or more.get("PhotographicSensitivity") if isinstance(more, dict) else 0
        else:
            ex = _exif(path, kind)
            make, model = ex.get(271, ""), ex.get(272, "")
            iso = ex.get_ifd(0x8769).get(34855)
        iso = iso[0] if isinstance(iso, (tuple, list)) and iso else iso
        iso = int(iso) if iso and 0 < int(iso) < 1 << 24 else 0
    except Exception:
        iso = 0
    return {"iso": iso, "camera": _short(str(make or ""), str(model or ""))}


def _short(make, model):
    model, make = model.strip(" \0"), make.strip(" \0")
    if not model or re.fullmatch(r"\w+ File", model):           # a name some program made up
        return ""
    first = make.split()[0] if make.split() else ""
    if first and model.lower().startswith(first.lower() + " "):
        model = model[len(first) + 1:]
    return model[:24]


def _exif(path, kind):
    from PIL import Image
    if kind != "jxl":
        with Image.open(path) as i:
            return i.getexif()
    ex = Image.Exif()
    with open(path, "rb") as f:
        if f.read(12) != b"\0\0\0\x0cJXL \r\n\x87\n":
            return ex
        while len(h := f.read(8)) == 8:
            size, name, used = int.from_bytes(h[:4], "big"), h[4:], 8
            if size == 1:
                size, used = int.from_bytes(f.read(8), "big"), 16
            if name in (b"Exif", b"brob"):
                data = f.read(min(size - used, 1 << 24) if size else 1 << 24)
                if name == b"brob":
                    if data[:4] != b"Exif":
                        continue
                    import imagecodecs
                    data = imagecodecs.brotli_decode(data[4:])
                ex.load(b"Exif\0\0" + data[4 + int.from_bytes(data[:4], "big"):])
                return ex
            if size < used:
                break
            f.seek(size - used, 1)
    return ex


# --- how it looks ----------------------------------------------------------------------

def look(path, kind):
    """{"light": 0 to 1, "detail": in powers of two of a screen step from one
    pixel to the next, "colour"}, in the screen's own scale."""
    if kind == "tiff":
        bands, icc = _tiff_bands(path)
    else:
        px = _jxl(path) if kind == "jxl" else im.read_any(path, *tools())
        bands, icc = _cut(px.a), px.icc
    s = [im.to_srgb16(im.Pixels(np.ascontiguousarray(b), icc)).astype(np.float32) / 65535 for b in bands]
    light, step = zip(*(_blocks(b.mean(2)) for b in s))
    light, step = np.concatenate(light), np.concatenate(step)
    return {"light": float(np.median(light)), "detail": float(np.median(np.log2(step * 255 + 0.1))),
            "colour": float(np.mean([(b.max(2) - b.min(2)).mean() for b in s]))}


def _jxl(path):
    import imagecodecs
    with open(path, "rb") as f:
        a = im._plain(np.asarray(imagecodecs.jpegxl_decode(f.read(), numthreads=3)))
    return im.Pixels(a, None)                        # near enough in the file's own numbers


def _blocks(y):
    """Mean light, and mean step between neighbours, of each 16 x 16 block."""
    h, w = y.shape[0] // BLOCK * BLOCK, y.shape[1] // BLOCK * BLOCK
    y = y[:h, :w]
    if not h or not w:
        return np.array([float(y.mean()) if y.size else 0.0]), np.array([0.0])
    d = np.zeros_like(y)
    d[:, 1:] = np.abs(np.diff(y, axis=1))
    m = lambda a: a.reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK).mean((1, 3)).ravel()
    return m(y), m(d)


def _cut(a, n=12):
    h = a.shape[0]
    if h <= n * BLOCK * 2:
        return [a]
    return [a[y:y + BLOCK] for y in (int((i + 0.5) * h / n) for i in range(n))]


def _tiff_bands(path):
    facts = im.tiff_facts(path)
    if not facts["ok"]:
        raise im.Unsupported("err.kind")
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        tag = p.tags.get(34675)
        icc = bytes(tag.value) if tag is not None and tag.value else None
        flip = int(p.photometric) == 0
        rows = int(p.rowsperstrip or 0)
        if int(p.compression) == 1 and int(p.planarconfig) == 1 and p.is_memmappable:
            a = np.memmap(path, dtype=t.byteorder + p.dtype.char, mode="r", offset=p.dataoffsets[0], shape=p.shape)
            bands = [np.array(b) for b in _cut(a)]
            del a
        elif not p.is_tiled and int(p.planarconfig) == 1 and rows and len(p.dataoffsets) > 8:
            # Only a few of its strips are unpacked.
            n, k = len(p.dataoffsets), max(1, math.ceil(BLOCK / rows))
            bands = []
            for i in sorted({min(n - k, int((j + 0.5) * n / 6)) for j in range(6)}):
                part = []
                for s in range(i, i + k):
                    t.filehandle.seek(p.dataoffsets[s])
                    part.append(np.squeeze(p.decode(t.filehandle.read(p.databytecounts[s]), s)[0], 0))
                b = np.concatenate(part)
                bands += _cut(b, 3) if b.shape[0] >= 6 * BLOCK else [b[:BLOCK]]
        else:
            a = p.asarray()
            bands = _cut(np.moveaxis(a, 0, -1) if a.ndim == 3 and int(p.planarconfig) == 2 else a)
    if flip:
        bands = [np.iinfo(b.dtype).max - b for b in bands]
    return [im._plain(b) for b in bands], icc


# --- choosing ------------------------------------------------------------------------------

def _spaced(items, n):
    return list(items) if len(items) <= n else [items[int((k + 0.5) * len(items) / n)] for k in range(n)]


class Chooser:
    """Remembers what it learned, so "others" is quicker than the first time."""

    def __init__(self):
        self.notes, self.looks, self.stopped = {}, {}, False

    def stop(self):
        self.stopped = True

    def _learn(self, items, into, ask):
        def one(i):
            if self.stopped:
                raise InterruptedError
            if i.id not in into:
                try:
                    into[i.id] = ask(i.path, i.kind)
                except Exception:
                    into[i.id] = None                # damaged: never chosen
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(one, items))

    def candidates(self, items):
        """Few enough to look at: both ends of the ISO range, every camera, the
        film scans, and the rest evenly from the whole folder."""
        size = POOL_JXL if sum(i.kind == "jxl" for i in items) * 2 > len(items) else POOL
        some = _spaced(items, ASKED)
        self._learn(some, self.notes, noted)
        if len(some) <= size:
            return some
        out = {}
        iso = sorted((i for i in some if self.notes[i.id]["iso"]), key=lambda i: self.notes[i.id]["iso"])
        cameras = {}
        for i in some:
            cameras.setdefault(self.notes[i.id]["camera"], []).append(i)
        first = _spaced(iso, 4)[-1:] + iso[-3:] + iso[:3] + [i for i in some if i.treat == "scan"][:3]
        for c in sorted(cameras.values(), key=len, reverse=True)[:12]:
            first += _spaced(c, 2)
        for i in first + _spaced(some, size):
            if len(out) < size:
                out[i.id] = i
        return list(out.values())

    def choose(self, items, n=12, used=(), early=lambda item: None):
        """[(item, facts)], the first ones for a reason of their own: facts["why"].
        early() hears of one that is sure to be among them before the rest is
        looked at."""
        fresh = [i for i in items if i.id not in used]
        pool = self.candidates(fresh)
        iso = [i for i in pool if self.notes[i.id]["iso"]]
        top = max(iso, key=lambda i: self.notes[i.id]["iso"], default=None)
        if top and self.notes[top.id]["iso"] >= 2 * min(self.notes[i.id]["iso"] for i in iso):
            early(top)
        self._learn(pool, self.looks, look)
        pool = [i for i in pool if self.looks[i.id]]
        if self.stopped:
            raise InterruptedError
        return pick([(i, {**self.notes[i.id], **self.looks[i.id], "scan": i.treat == "scan", "folder": i.rel})
                     for i in pool], n)


def apart(a, b):
    """How unlike two photos are; 1 is about one end of one scale to the other."""
    if a["iso"] and b["iso"]:
        d = [(math.log2(a["iso"]) - math.log2(b["iso"])) / 6]
    else:
        d = [0.0 if a["iso"] == b["iso"] else 0.3]
    d += [(a["light"] - b["light"]) / 0.6, (a["detail"] - b["detail"]) / 4, (a["colour"] - b["colour"]) / 0.6,
          0.35 * (a["camera"] != b["camera"]), 0.5 * (a["scan"] != b["scan"]), 0.15 * (a["folder"] != b["folder"])]
    return math.sqrt(sum(x * x for x in d))


def pick(pool, n=12):
    """pool: [(item, facts)]. The ends of every scale first, where the folder
    really has such ends; then whatever is furthest from all the chosen ones."""
    if not pool:
        return []
    facts = dict((i.id, f) for i, f in pool)
    items = [i for i, _ in pool]
    get = lambda k: (lambda i: facts[i.id][k])
    mid = lambda k: float(np.median([facts[i.id][k] for i in items]))
    iso = [i for i in items if facts[i.id]["iso"]]
    ends = []
    if iso and max(map(get("iso"), iso)) >= 2 * min(map(get("iso"), iso)):
        ends.append(("iso", max(iso, key=get("iso"))))
    ends += [("dark", min(items, key=get("light")))] if min(map(get("light"), items)) < min(0.3, mid("light") - 0.08) else []
    ends += [("smooth", min(items, key=get("detail")))] if min(map(get("detail"), items)) < mid("detail") - 0.7 else []
    ends += [("fine", max(items, key=get("detail")))] if max(map(get("detail"), items)) > mid("detail") + 0.7 else []
    ends += [("scan", next(i for i in items if facts[i.id]["scan"]))] if 0 < sum(map(get("scan"), items)) < len(items) else []
    ends += [("bright", max(items, key=get("light")))] if max(map(get("light"), items)) > max(0.55, mid("light") + 0.08) else []
    if len(ends) and ends[0][0] == "iso":
        ends.append(("iso", min(iso, key=get("iso"))))
    out = {}
    far = lambda i: min((apart(facts[i.id], facts[j]) for j in out), default=9.0)
    for why, i in ends:
        if len(out) < n and i.id not in out and far(i) > 0.12:       # not the next frame of the same burst
            out[i.id] = (i, why)
    left = [i for i in items if i.id not in out]
    while left and len(out) < n:
        i = max(left, key=far)
        out[i.id] = (i, "")
        left.remove(i)
    return [(i, {**facts[i.id], "why": why}) for i, why in out.values()]
