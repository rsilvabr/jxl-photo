"""The hardest places of a folder: twelve photos chosen to differ (choose.py),
each at the place where the chosen distance is easiest to see, pixel for pixel.

The verdict of one photo looks at the whole of it and takes ten seconds and
more. Here some 24 to 36 squares spread over each photo are encoded alone and
scored with the same measure (SSIMULACRA 2), the lowest one is the place, and
Butteraugli says where in it the change shows most. That takes two or three
seconds a photo. On 13 photos the lowest score came out 0 to 3 points kinder
than the whole photo's verdict; Compare still has the last word.
"""
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import choose, convert, engine, imaging as im, measure, programs, push
from .calls import Call, Problem
from .compare import CPUS, Photo, free_memory, late

N = 12
SIDE = 1024                        # the most of a place that is shown, in photo pixels
KEPT = 4                           # distances whose pictures stay in memory; the others are made again


class Spot:
    """One photo's place at one distance: both sides with their profiles."""

    def __init__(self, x, y, score, rect, o, r, size, kind):
        self.x, self.y, self.score, self.rect = x, y, score, rect
        self.o, self.r, self.size, self.kind = o, r, size, kind

    def public(self):
        return {"x": self.x, "y": self.y, "score": self.score, "size": self.size, "kind": self.kind}


class Tile:
    def __init__(self, item, facts):
        self.item, self.facts = item, facts
        self.photo, self.spots = Photo(item), {}
        self.busy = self.used = None                 # (d, e) being made; when its pixels were last needed
        self.error = ""

    def public(self, key):
        s = self.spots.get(key)
        return {"id": self.item.id, "name": self.item.name, "folder": self.item.rel, "w": self.item.w, "h": self.item.h,
                "treat": self.item.treat, "guess": self.item.guess, "scan_d": self.item.scan_d, "iso": self.facts.get("iso", 0), "camera": self.facts.get("camera", ""),
                "why": self.facts.get("why", ""), "error": self.error, "busy": self.busy == key,
                "spot": s.public() if s else None}


class Sheet:
    def __init__(self, compare, notify):
        self.c, self.notify = compare, notify
        self.items, self.of, self.tiles = [], None, []
        self.key, self.on = (0.1, 7), False
        self.state, self.used, self.round, self.keys = "", set(), 0, []
        self.chooser = None
        self.closing = False
        self.cond = threading.Condition()
        self.pool = ThreadPoolExecutor(max(2, min(6, CPUS // 4)), thread_name_prefix="square")
        self.lanes = [[None, None] for _ in range(2 if CPUS >= 8 else 1)]        # [its key, what it runs]
        for lane in self.lanes:
            threading.Thread(target=self._lane, args=(lane,), daemon=True, name="sheet").start()

    def public(self):
        with self.cond:
            left = sum(i.id not in self.used for i in self.items)
            return {"state": self.state, "round": self.round, "of": len(self.items), "left": left,
                    "d": self.key[0], "e": self.key[1], "tiles": [t.public(self.key) for t in self.tiles]}

    def _tell(self):
        self.notify({"t": "sheet", **self.public()})

    # -- asking -----------------------------------------------------------------

    def want(self, col, kinds, d, e, others=False):
        """The sheet for the photos of these kinds at this distance. The same
        ones keep their twelve. others: twelve that were not shown yet."""
        of = (col.id, tuple(sorted(kinds)))
        with self.cond:
            self.on = True
            self.key = (d, e)
            self.keys = [k for k in self.keys if k != self.key][1 - KEPT:] + [self.key]
            for t in self.tiles:
                t.spots = {k: s for k, s in t.spots.items() if k in self.keys}
            fresh = of != self.of
            if fresh or others or (self.state == "failed"):
                self._stop()
                if fresh:
                    self.items, self.of, self.used, self.round = [], of, set(), 0
                    self.chooser = choose.Chooser()
                elif all(i.id in self.used for i in self.items):
                    self.used = set()                          # every one was shown: from the beginning
                self.round += 1
                self.tiles, self.state = [], "choosing"
                threading.Thread(target=self._choose, args=(self.round, of, col), daemon=True).start()
            else:
                self._stop(but=self.key)
            self.cond.notify_all()
        return self.public()

    def rest(self):
        """Nobody looks at the sheet: its work waits. What is made stays."""
        with self.cond:
            self.on = False
            self._stop()

    def forget(self):
        with self.cond:
            self.on, self.of, self.items, self.tiles, self.state = False, None, [], [], ""
            if self.chooser:
                self.chooser.stop()
            self._stop()

    def close(self):
        with self.cond:
            self.closing = True
            self.forget()
            self.cond.notify_all()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def _stop(self, but=None):
        for key, many in self.lanes:
            if many and (key != but or but is None):
                many.kill()

    def _choose(self, round_, of, col):
        """In the background: it may still be finding out what the folder holds."""
        same = lambda: self.round == round_ and self.of == of

        def early(item):                                # its place is sure: work on it begins
            with self.cond:
                if same() and not self.tiles:
                    try:
                        self.tiles = [Tile(item, dict(chooser.notes[item.id], why="iso"))]
                    except OSError:                      # taken away in this very moment
                        pass
                    self.cond.notify_all()
            self._tell()
        chooser, end = self.chooser, time.monotonic() + 8
        while same() and not (col.done or (col.scanned and time.monotonic() > end)):
            time.sleep(0.05)
        with self.cond:
            if not same():
                return
            self.items = self.items or [i for i in col.items if i.kind in of[1] and i.ok and not i.unread]
        try:
            got = chooser.choose(self.items, N, self.used, early)
        except InterruptedError:
            return
        except Exception as x:
            with self.cond:
                if same():
                    self.state, self.error = "failed", str(x)[:300]
            return self._tell()
        with self.cond:
            if not same():
                return
            have = {t.item.id: t for t in self.tiles}
            self.tiles = []
            for item, facts in got:
                try:
                    t = have.get(item.id) or Tile(item, facts)
                except OSError:
                    continue
                t.facts = facts
                self.tiles.append(t)
            self.used |= {i.id for i, _ in got} | {k for k, v in chooser.looks.items() if v is None}
            self.state = "ready" if self.tiles else "failed"
            self.cond.notify_all()
        self._tell()

    # -- making -------------------------------------------------------------------

    def _next(self):
        if not self.on or self.closing:
            return None
        return next((t for t in self.tiles if self.key not in t.spots and t.busy is None and not t.error), None)

    def _lane(self, lane):
        while not self.closing:
            with self.cond:
                t = self._next()
                while t is None and not self.closing:
                    self.cond.wait()
                    t = self._next()
                if self.closing:
                    return
                key = t.busy = self.key
                many = engine.Many(2)
                lane[:] = key, many
            try:
                s = self._spot(t, *key, many)
                with self.cond:
                    if key in self.keys:
                        t.spots[key] = s
            except InterruptedError:
                pass
            except Exception as x:
                t.error = str(x)[:300] or type(x).__name__
            finally:
                with self.cond:
                    t.busy, t.used = None, time.monotonic()
                    lane[:] = None, None
                    self._make_room()
                    self.cond.notify_all()
            if t in self.tiles and key == self.key and not many.killed:
                self._tell()

    def _spot(self, t, d, e, many):
        p = t.photo
        open_ = self.c.photos.get(t.item.id)              # it is in memory already
        if p.px is None and open_ is not None and open_.px is not None:
            p.px, p.fine = open_.px, open_.fine
        px = p.read()
        if many.killed:
            raise InterruptedError
        w, h = p.wh
        turned = im.orient(px.a, px.orientation)
        cut = lambda q: im.Pixels(np.ascontiguousarray(turned[q[1]:q[3], q[0]:q[2]]), px.icc)
        at = measure.spread(w, h, 24 if w * h < 16e6 else 36)
        if d == 0:                                      # nothing changes anywhere: the last place, or the middle
            old = next(iter(t.spots.values()), None)
            x, y = (old.x, old.y) if old else at[len(at) // 2]
            rect = measure.around(x, y, w, h, SIDE, 16)
            o = cut(rect)
            return Spot(x, y, 100.0, rect, o, o, 0, measure.kind(im.to_srgb16(o), x - rect[0], y - rect[1]))
        rects = [measure.around(x, y, w, h, grid=16) for x, y in at]
        squares = many.holders[0][0] = engine.Many(len(rects))
        low, lock, made = [None], threading.Lock(), [0, 0]

        def one(i):
            if many.killed or squares.killed:
                raise InterruptedError
            hold = squares.holders[i]
            r, n, area, icc = self.c.encode_piece(p, rects[i], d, e, hold, 4, fine=True)
            a, b = im.to_srgb16(cut(rects[i])), im.to_srgb16(im.Pixels(r, icc))
            s = measure.score(a, b, hold)
            # Nobody looks for faults in the black: such a square only if there is nothing else.
            black = np.percentile(a[::4, ::4].mean(2), 90) < 16 * 257
            with lock:
                made[0] += n
                made[1] += area
                if low[0] is None or (black, s) < low[0][:2]:
                    low[0] = black, s, i, a, b
        jobs = [self.pool.submit(one, i) for i in range(len(rects))]
        trouble = [j.exception() for j in jobs]           # all of them end before anything else is done
        many.holders[0][0] = None
        if many.killed:
            raise InterruptedError
        for x in trouble:
            if x:
                raise x
        _, s, i, a, b = low[0]
        hot = measure.worst_places(measure.visibility_map(a, b, many.holders[1]), 1, 128)
        x, y = hot[0] if hot else ((rects[i][2] - rects[i][0]) // 2, (rects[i][3] - rects[i][1]) // 2)
        kind = measure.kind(a, x, y)
        x, y = x + rects[i][0], y + rects[i][1]
        rect = measure.around(x, y, w, h, SIDE, 16)
        r, _, _, icc = self.c.encode_piece(p, rect, d, e, many.holders[1], 4, fine=True)
        return Spot(x, y, s, rect, cut(rect), im.Pixels(r, icc), int(made[0] / made[1] * w * h), kind)

    def _make_room(self):
        """The photos stay in memory for the next distance while there is room;
        otherwise they are read again. Called with the lock held."""
        limit = min(4 << 30, free_memory() // 4)
        have = sorted((t for t in self.tiles if t.photo.px is not None and t.busy is None), key=lambda t: t.used or 0)
        size = lambda p: p.px.a.nbytes + (p.fine.a.nbytes if p.fine is not None and p.fine is not p.px else 0)
        total = sum(size(t.photo) for t in have)
        for t in have:
            if total <= limit:
                break
            total -= size(t.photo)
            t.photo.px = t.photo.fine = None

    def take(self, item_id):
        """The photo is opened in Compare: what was read of it goes along."""
        with self.cond:
            t = next((t for t in self.tiles if t.item.id == item_id and t.photo.px is not None), None)
            if t is None or t.busy is not None:
                return None
            try:
                p, t.photo = t.photo, Photo(t.item)
            except OSError:
                return None
            return p

    # -- showing ----------------------------------------------------------------------

    def picture(self, item_id, d, e, w, h, how=""):
        """Both sides of a place, the w x h photo pixels around it, 4 bytes
        each: (w, h, the original's, the result's), or None before it is made."""
        with self.cond:
            t = next((t for t in self.tiles if t.item.id == item_id), None)
            s = t and t.spots.get((d, e))
        if not s:
            return None
        x0, y0, x1, y1 = s.rect
        w, h = min(w, x1 - x0), min(h, y1 - y0)
        x, y = max(0, min(s.x - x0 - w // 2, x1 - x0 - w)), max(0, min(s.y - y0 - h // 2, y1 - y0 - h))

        def side(px):
            part = im.Pixels(np.ascontiguousarray(px.a[y:y + h, x:x + w]), px.icc)
            out = np.full((h, w, 4), 255, np.uint8)
            out[..., :3] = im.to8(im.to_srgb16(push.pushed(part, how)))
            return out.tobytes()
        return w, h, side(s.o), side(s.r)


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_sheet(app, b):
    """Twelve photos that differ, each at its hardest place at a distance."""
    if late(app, b):
        return app.sheet.public()
    if b.get("do") == "rest":
        app.sheet.rest()
        return {}
    d, e = convert.asked(b, fine=b.get("kinds") == ["tiff"] and programs.fine())
    if not app.col:
        raise Problem("err.gone")
    if programs.before(app):                         # what was asked for was meant for the copy before
        raise Problem("prog.moved", status=409)
    app.compare.forget()
    return app.sheet.want(app.col, [str(k) for k in b.get("kinds") or ()], d, e, b.get("others") is True)


def call_picture(app, b):
    """Original and result of one place, as the screen shows them: width
    and height (2 bytes each), then 4 bytes a pixel, one after the other."""
    d, e = convert.asked(b, fine=app.item(b.get("id")).kind == "tiff" and programs.fine())
    w, h = (min(SIDE, max(16, int(b[k]))) for k in ("w", "h"))
    got = app.sheet.picture(app.item(b.get("id")).id, d, e, w, h, push.asked(b))
    return b"" if got is None else struct.pack("<HH", *got[:2]) + got[2] + got[3]


CALLS = (Call("sheet", call_sheet), Call("picture", call_picture))
