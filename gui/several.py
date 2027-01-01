"""Several results of one photo at one place, side by side: "Several" in Compare (web/several.js).

Of each picture only the part in view is held, with some room around it, in 16 bits and in the photo's own colours (Cut).
So nine of them take less room than one whole result, and a push (push.py) is a table over a small picture.

Where the pixels of a distance come from:
- the file the script made, when it is there: decoded whole, cut, and let go again;
- until then the same encoder, for this part alone, as Compare itself does it. The file's own take its place later.
Zoomed out so far that a part would be larger than MOST, only files are shown, as small as the screen needs them.

A picture is never another one's: each is held by its key, its effort and its push, says where it lies in the photo, and what
comes after the photo or the place was left is thrown away. Compare's verdict, sizes and files know nothing of all this.
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import imagecodecs
import numpy as np

from . import compare, convert, engine, fits, pace, programs, push, safe, work
from . import imaging as im
from .calls import Call, Problem

GRID = 256                                           # a part begins on this grid; its tiles are that many photo pixels on every level
MOST = 2048 * 2048                                   # photo pixels of a part (web/several.js: MOST)
ROOM = 256                                           # around what is in view, to drag into
PICTURES = 12                                        # distances and JPEGs at the most
JPEGS = {"j100": 100, "j95": 95, "j90": 90}
SETS = ("master", "copy", "jpeg", "lost")            # of which kinds of photos somebody may choose the pictures (web/several.js: FIRST)
SIDE = max(2, min(8, compare.CPUS // 4))             # so many are made side by side
# Bytes a pixel while a whole file is read, measured with libjxl 0.13 at 45 MP: 7 at 0.05 and 0.5, 10 at 2, the 6 of the pixels among them; through
# djxl its own memory and the passing copy come on top.
TAKES = {"tiff": 10, "other": 22}
ABREAST = 1400 << 20                                 # all that are read at once take no more together, however much is free (one always may)
WHITE = 0.1                                          # of a place may be burnt out after the push, no more


class Cut:
    """One picture. rect: where it lies in the photo, or None: the whole of it, from level `least` on, and then only as the
    screen shows it. kind: 2 the file's (or the original's, the JPEG's) own pixels, 1 made for this part alone."""

    def __init__(self, kind, rect, px=None, least=0):
        self.kind, self.rect, self.px, self.least, self.shown = kind, rect, px, least, {}

    @property
    def nbytes(self):
        return (self.px.a.nbytes if self.px is not None else 0) + sum(s.nbytes for s in list(self.shown.values()))

    def good(self, at):
        """Does it hold what is in view now, at this zoom?"""
        if at.rect is None or self.rect is None:
            return at.rect is self.rect and self.least <= at.least
        return _holds(self.rect, at.part)

    def tile(self, how, l, x, y):
        """The bytes of one tile, or None: it is not here. Of a part: GRID photo pixels a side, so GRID >> l of its own."""
        s = self.shown.get(how)
        if s is None or l >= len(s.levels) or l < self.least or min(x, y) < 0:
            return None
        if self.rect is None:
            return s.tile(l, x, y)
        side, (x0, y0, x1, y1) = GRID >> l, self.rect
        if not side or x * GRID < x0 or y * GRID < y0 or x * GRID >= x1 or y * GRID >= y1 or \
                (x + 1) * GRID > x1 and x1 < s.full_w or (y + 1) * GRID > y1 and y1 < s.full_h:
            return None
        a, u, v = s.levels[l], (x * GRID - x0) >> l, (y * GRID - y0) >> l
        u, v = min(u, a.shape[1] - 1), min(v, a.shape[0] - 1)        # a last odd row or column is gone after halving: its neighbour stands for it
        t = a[v:v + side, u:u + side]
        if t.shape[:2] != (side, side):
            t = np.pad(t, ((0, side - t.shape[0]), (0, side - t.shape[1]), (0, 0)), "edge")
        return t.tobytes()


class Look:
    """What is looked at: the photo at an effort, and the part all its pictures are made for."""

    def __init__(self, p, e, rect, least):
        self.p, self.e, self.rect, self.least = p, e, rect, least
        self.part, self.wanted = rect, {}            # what is in view; picture -> the pushes it is shown with
        self.still = False                           # what stands is not replaced by something better (a blind round)
        self.on, self.failed = {}, {}                # picture -> what is at work for it; -> the kind that could not be made
        self.short = set()                           # pictures there is no memory for at this moment

    def kill(self):
        for h in list(self.on.values()):
            h.kill()


def _holds(rect, part):
    return part[0] >= rect[0] and part[1] >= rect[1] and part[2] <= rect[2] and part[3] <= rect[3]


def _is_distance(k):
    return k != "o" and k not in JPEGS


class Several:
    def __init__(self, compare_, notify):
        self.c, self.notify = compare_, notify
        self.cond = threading.Condition()
        self.at, self.cuts, self.threads, self.decoding = None, {}, 0, 0      # cuts: (key, effort) -> Cut; the effort of an original or a JPEG is 0
        self.saved = ""                              # the picture that was saved last (several_save.py)
        self.sizes, self.how, self.before = {}, "", ""      # (photo, key) -> bytes of the JPEG; the push that is on, and the one before it

    # -- asking

    def want(self, p, items, e, view, whole, still=False):
        """items: [(key, push)], the first one first. view: x0, y0, x1, y1 in photo pixels, and the level."""
        w, h = p.wh
        part, l = (int(view[0]), int(view[1]), min(w, int(np.ceil(view[2]))), min(h, int(np.ceil(view[3])))), int(view[4])
        wanted = {}
        for k, how in items:
            hows = wanted.setdefault((k, e if _is_distance(k) else 0), [])
            if how not in hows:
                hows.append(how)
        with self.cond:
            at = self.at
            if at is None or at.p is not p:
                self._leave()
            if not (at and at.p is p and at.e == e and (at.rect is None and at.least <= l if whole else at.rect is not None and _holds(at.rect, part))):
                if at:
                    at.kill()
                at = self.at = Look(p, e, None if whole else _around(part, w, h), l if whole else 0)
            at.part, at.wanted, at.still = part, wanted, still
            at.short.clear()                         # (there may be room by now)
            if items[-1][1] != self.how:
                self.how, self.before = items[-1][1], self.how
            for id_ in [i for i in self.cuts if i not in wanted]:
                del self.cuts[id_]
            p.more = tuple(d for d in (float(k) for k, _ in wanted if _is_distance(k)) if d not in compare.stops_for(p.item))
            self._begin()
        with self.c.cond:                            # the files and sizes of what is no step of the list
            self.c.cond.notify_all()

    def rest(self):
        """Nobody looks any more: what is being made for it ends, and its pictures go."""
        with self.cond:
            if self.at:
                self.at.kill()
            self._leave()

    def apart(self, p, items, e, rect):
        """[(8-bit pixels at their full size, x, y of their corner)]: what the pictures show of this part. Taken as they stand now;
        what lacks is made apart from what is looked at, so that whoever moves on meanwhile stops nothing (several_save.py)."""
        at = Look(p, e, _around(rect, *p.wh), 0)
        with self.cond:
            have = {i: c for i, c in self.cuts.items() if self.at and self.at.p is p and c.rect is not None and _holds(c.rect, rect)}
        ids = [(k, e if _is_distance(k) else 0) for k, _ in items]

        def made(id_):
            if not _is_distance(id_[0]) or self._file(p, id_) is None or not self._enter(at):
                return self._cut(at, id_, engine.Held(), file=False)
            try:
                return self._cut(at, id_, engine.Held())
            finally:
                with self.cond:
                    self.decoding -= 1
        lacks = [i for i in dict.fromkeys(ids) if i not in have]
        with ThreadPoolExecutor(max(1, self._lanes() // 2)) as pool:
            have.update(zip(lacks, pool.map(made, lacks)))
        out = []
        for id_, (_, how) in zip(ids, items):
            c = have[id_]
            s = c.shown.get(how) or im.Shown(im.to_srgb16(push.pushed(c.px, how)))
            out.append((s.levels[0], *c.rect[:2]))
        return out

    def _enter(self, at):
        """Waits for room to read one whole file; False when there is none."""
        end = time.monotonic() + 60
        with self.cond:
            while not self._room(at, self.decoding):
                if not self.decoding or time.monotonic() > end:
                    return False
                self.cond.wait(0.1)
            self.decoding += 1
        return True

    def _leave(self):
        if self.at:
            self.at.p.more = ()
        self.at = None
        self.cuts.clear()

    @property
    def running(self):
        return self.threads

    @property
    def quiet(self):
        with self.cond:
            return not self.threads and self._next(look=True) is None

    def has(self, k, how):
        with self.cond:
            return any(c.good(self.at) and how in c.shown for i, c in self.cuts.items() if i[0] == k) if self.at else False

    # -- making. Called with the lock held, down to _next.

    def _lanes(self):
        return 2 if self.c.paused else SIDE          # a run has the computer

    def _begin(self):
        for _ in range(self._lanes() - self.threads):
            if self._next(look=True) is None:
                return
            self.threads += 1
            threading.Thread(target=self._work, daemon=True, name="several").start()

    def _file(self, p, id_):
        r = p.results.get((float(id_[0]), id_[1]))
        return r if r is not None and r.file and r.size else None

    def _need(self, at, id_):
        """What is to be done for one picture: "show" (its push only), "make", "better" (the file is there now), or ""."""
        c, hows = self.cuts.get(id_), at.wanted[id_]
        file = not _is_distance(id_[0]) or self._file(at.p, id_) is not None
        best = 2 if file else 1
        if at.rect is None and not file or at.failed.get(id_) == best:
            return ""
        if c is None or not c.good(at):
            return "make"
        if any(how not in c.shown for how in hows):
            return "make" if c.px is None else "show"
        return "better" if c.kind < best and not at.still else ""

    def _next(self, look=False):
        at = self.at
        if at is None:
            return None
        need = [(id_, self._need(at, id_)) for id_ in at.wanted if id_ not in at.on and id_ not in at.short]
        for these in (("show", "make"), ("better",)):
            for id_, what in need:
                if what in these:
                    whole = what != "show" and self._heavy(at, id_)
                    if whole and not self._room(at, self.decoding):
                        if self.decoding or what == "better":      # when that one is done; or what stands is good enough
                            continue
                        if at.rect is None:
                            if look:
                                return at, id_, what, whole
                            at.short.add(id_)
                            self.notify({"t": "several", "id": at.p.id, "key": id_[0], "e": id_[1], "kind": 0, "short": True})
                            continue
                        what, whole = "part", False  # the encoder makes this part alone: that takes little
                    return at, id_, what, whole
        if not at.on and not any(what for _, what in need):
            for k, _ in at.wanted:                   # last of all, for the number beside its name
                if k in JPEGS and (at.p.key, k) not in self.sizes and (k, 0) not in at.failed:
                    return at, (k, 0), "size", False
        return None

    def _heavy(self, at, id_):
        """Is a whole file read for it?"""
        return self._file(at.p, id_) is not None if _is_distance(id_[0]) else at.rect is None and id_[0] in JPEGS

    @staticmethod
    def _free():
        """What may be used of the memory: the program's own measure, by RAM and by RAM and paging file, and what Settings say of it."""
        now = fits.free()
        return pace.room(min(compare.free_memory(), now[0] if now else 1 << 60))

    @staticmethod
    def _each(p):
        return p.wh[0] * p.wh[1] * TAKES["tiff" if p.kind == "tiff" else "other"]

    def _room(self, at, n):
        """May one more whole file be read beside these n? They may not have taken their room yet, so it is counted for them; half of what
        is free stays free."""
        if n and (self.c.paused or n >= 4 or (n + 1) * self._each(at.p) > ABREAST):
            return False
        return self._free() // 2 >= (n + 1) * self._each(at.p)

    def _work(self):
        while True:
            with self.cond:
                job = self._next() if self.threads <= self._lanes() else None
                if job is None:
                    self.threads -= 1
                    return
                at, id_, what, whole = job
                hold = at.on[id_] = engine.Held()
                self.decoding += whole
            try:
                self._do(at, id_, what, hold)
            except Exception as x:                   # noqa: BLE001 (whatever it is, it is said under that picture)
                with self.cond:
                    said = self.at is at and not hold.killed and not isinstance(x, InterruptedError)
                    if said:
                        at.failed[id_] = 2 if whole or not _is_distance(id_[0]) else 1
                if said:
                    self.notify({"t": "several", "id": at.p.id, "key": id_[0], "e": id_[1], "kind": 0, "error": str(x)[:300] or type(x).__name__})
            finally:
                with self.cond:
                    del at.on[id_]
                    self.decoding -= whole
                    self.cond.notify_all()

    def _do(self, at, id_, what, hold):
        p, k = at.p, id_[0]
        if what == "size":
            self._weigh(p, k)
            return
        c = self.cuts.get(id_) if what == "show" else self._cut(at, id_, hold, file=what != "part")
        if c is None:
            raise InterruptedError
        if c.px is not None:
            for how in list(at.wanted.get(id_, ())):
                if how not in c.shown:
                    c.shown[how] = im.Shown(im.to_srgb16(push.pushed(c.px, how)), c.rect[0], c.rect[1], (p.shown.full_h, p.shown.full_w))
        with self.cond:
            if self.at is not at or hold.killed or id_ not in at.wanted:
                return
            self.cuts[id_] = c
            for how in [x for x in c.shown if x not in at.wanted[id_] and x != self.before]:
                del c.shown[how]
        self.notify({"t": "several", "id": p.id, "key": k, "e": id_[1], "kind": c.kind, "whole": c.rect is None})

    def _weigh(self, p, k):
        """The JPEG a program would write from this photo in sRGB, without its notes: what it weighs."""
        b = imagecodecs.jpeg8_encode(p.shown.levels[0], level=JPEGS[k], subsampling="444")
        self.sizes[p.key, k] = len(b)
        self.notify({"t": "several", "id": p.id, "key": k, "e": 0, "kind": 2, "size": len(b)})
        return b

    def _cut(self, at, id_, hold, file=True):
        p, (k, e), rect = at.p, id_, at.rect
        if rect is None:
            return self._whole(at, id_)
        x0, y0, x1, y1 = rect
        cut = lambda q: im.Pixels(np.ascontiguousarray(im.orient(q.a, q.orientation)[y0:y1, x0:x1]), q.icc)
        if k == "o":
            return Cut(2, rect, cut(p.px))
        if k in JPEGS:                               # its blocks lie on a grid of 8: a part cut on it is the whole JPEG's, pixel for pixel
            b = imagecodecs.jpeg8_encode(np.ascontiguousarray(p.shown.levels[0][y0:y1, x0:x1]), level=JPEGS[k], subsampling="444")
            return Cut(2, rect, im.Pixels(np.asarray(imagecodecs.jpeg8_decode(b)), None))
        r = self._file(p, id_) if file else None
        if r is not None:
            return Cut(2, rect, cut(self._source(p, r)))
        d = float(k)
        if (x1 - x0) * (y1 - y0) > compare.PIECE * compare.PIECE * 1.5:
            return Cut(1, rect, self.c.encode_part(p, rect, d, e, hold))
        a, _, _, icc = self.c.encode_piece(p, rect, d, e, hold, max(4, compare.CPUS // 8))
        return Cut(1, rect, im.Pixels(a, icc))

    @staticmethod
    def _source(p, r):
        """The whole result, in the photo's own colours, as Compare reads it."""
        if p.kind == "tiff":
            return im.read_result(r.file, p.px)
        return im.read_jxl(r.file, compare.paths.tool("djxl") or "djxl")

    def _whole(self, at, id_):
        """The whole photo as the screen shows it, without the sizes that are larger than the zoom needs."""
        p, k = at.p, id_[0]
        c, q = Cut(2, None, None, at.least), None
        for how in list(at.wanted.get(id_, ())):
            r = self._file(p, id_) if _is_distance(k) else None
            s = None if how else p.shown if k == "o" else r.shown if r is not None else None
            if s is None:
                if q is None:
                    q = p.px if k == "o" else self._source(p, r) if r is not None else \
                        im.Pixels(np.asarray(imagecodecs.jpeg8_decode(self._weigh(p, k))), None)
                s = im.Shown(_screen(q, how, at.least), full=(p.shown.full_h, p.shown.full_w), least=at.least)
            c.shown[how] = s
        return c

    # -- showing

    def tiles(self, p, k, how, e, l, whole, want):
        """[(what it is, bytes)], as Compare's: 0 is none."""
        c = self.cuts.get((k, e if _is_distance(k) else 0)) if self.at and self.at.p is p else None
        if c is None or (c.rect is None) != whole:
            return [(0, None)] * len(want)
        return [(c.kind if t else 0, t) for t in (c.tile(how, l, x, y) for x, y in want)]


def _around(part, w, h):
    """The part in view with some room around it, on the grid; the room gives way first."""
    x0, y0, x1, y1 = part
    for room in (ROOM, ROOM // 2, 0):
        r = max(0, x0 - room) // GRID * GRID, max(0, y0 - room) // GRID * GRID, min(w, -(-(x1 + room) // GRID) * GRID), min(h, -(-(y1 + room) // GRID) * GRID)
        if (r[2] - r[0]) * (r[3] - r[1]) <= MOST:
            break
    return r


def _screen(q, how, least):
    """The whole of it as the screen shows it after the push, halved so many times as the zoom leaves out: strip by strip, so that beside
    the pixels it is made from it takes no room to speak of. The same halving as of a whole one (imaging.Shown), to the last bit."""
    a, out = im.orient(q.a, q.orientation), []       # (a view: nothing is copied)
    rows = max(1, (8 << 20) // a.shape[1] >> least) << least
    for y in range(0, a.shape[0], rows):
        s = im.to8(im.to_srgb16(push.pushed(im.Pixels(np.ascontiguousarray(a[y:y + rows]), q.icc), how)))
        for _ in range(least):
            s = im._half(s)
        out.append(s)
    return np.concatenate(out)


def not_burnt(p, places, how):
    """Those of the places [[x, y]] that are not mostly white after the push: elsewhere there is nothing left to compare."""
    if not how:
        return places
    a, out, (w, h) = im.orient(p.px.a, p.px.orientation), [], p.wh
    for x, y in places:
        x0, y0 = max(0, min(w - GRID, int(x) - GRID // 2)), max(0, min(h - GRID, int(y) - GRID // 2))
        s = im.to_srgb16(push.pushed(im.Pixels(np.ascontiguousarray(a[y0:y0 + GRID, x0:x0 + GRID]), p.px.icc), how))
        if (s.max(-1) > 64500).mean() <= WHITE:
            out.append([x, y])
    return out


def clean_sets(x):
    """The pictures somebody chose, for each kind of photo: distances and JPEGs, in rising order, none twice, PICTURES at the most."""
    out = {}
    for of in SETS:
        keys = x.get(of) if isinstance(x, dict) else None
        if not isinstance(keys, list):
            continue
        d = {convert.clean_distance(k, fine=True) for k in keys if isinstance(k, (int, float)) and not isinstance(k, bool) and 0 < k <= convert.MAX_D}
        out[of] = (sorted(d - {0.0}) + [j for j in JPEGS if j in keys and of in ("master", "copy")])[:PICTURES]
    return out


# --- what the page asks of it (server.py) ------------------------------------------------------

def _asked(app, b, k, how):
    """A picture the page names: (its key, its push)."""
    if k != "o" and k not in JPEGS:
        d, _ = convert.asked({"d": k, "e": 7}, fine=compare._is_tiff(app, b))
        if not d > 0:
            raise ValueError("key")
        k = f"{d:g}"
    return k, push.asked({"how": how})


def call_several(app, b):
    """Asked for by the grid each time what it shows may have changed. {do: "rest"}: it is left."""
    if b.get("do") == "rest":
        app.several.rest()
        return {}
    safe.ask(app)                                    # the guards of compare.call_want
    if not work.there() and app._settle():
        raise Problem("work.lost", status=409)
    if programs.before(app):
        raise Problem("prog.moved", status=409)
    p = app.compare.photos.get(str(b.get("id")))
    if p:
        compare._saved_again(app, p.item, p.stat)
    p = app.compare.photos[compare._photo(app, b)]
    items, e, whole = b["items"], convert.asked({"d": 1, "e": b.get("e", 7)})[1], b.get("whole") is True
    if not isinstance(items, list) or not 0 < len(items) <= PICTURES + 2:
        raise ValueError("items")
    items = [_asked(app, b, k, how) for k, how in items]
    x0, y0, x1, y1, l = (float(x) for x in b["view"])
    w, h = p.wh
    if not (0 <= x0 < x1 <= w + 1 and 0 <= y0 < y1 <= h + 1 and 0 <= l < len(p.shown.levels)) or not whole and (x1 - x0) * (y1 - y0) > 3 * MOST:
        raise ValueError("view")
    if p is app.compare.current and not compare.late(app, b):      # else it was left a moment ago
        app.several.want(p, items, e, (x0, y0, x1, y1, l), whole, b.get("still") is True)
    return {"sizes": {k: n for (of, k), n in list(app.several.sizes.items()) if of == p.key}}


def call_several_tiles(app, b):
    """As compare.call_tiles: one byte for each tile, then the pixels of those there are."""
    k, how = _asked(app, b, b["key"], b.get("how"))
    p = app.compare.photos.get(str(b.get("id")))
    got = app.several.tiles(p, k, how, convert.asked({"d": 1, "e": b.get("e", 7)})[1], max(0, int(b["l"])), b.get("whole") is True, [(int(x), int(y)) for x, y in b["tiles"][:256]])
    return bytes(kind for kind, _ in got) + b"".join(t for _, t in got if t)


def call_several_place(app, b):
    """Which of these places has something left to see after the push?"""
    p = app.compare.photos[compare._photo(app, b)]
    return {"places": not_burnt(p, [[float(x), float(y)] for x, y in b["places"][:12]], push.asked(b))}


CALLS = (Call("several", call_several), Call("several_tiles", call_several_tiles), Call("several_place", call_several_place))
