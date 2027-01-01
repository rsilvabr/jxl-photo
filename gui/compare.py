"""The comparison: one open photo, its results at each distance, and the work
that makes them.

A result comes in two steps. The part in view is encoded alone, with the same
cjxl, distance and effort, and shows in a fraction of a second. Meanwhile the
real script converts the whole photo in the background; when it is done its
pixels take the place of the part's and the size is known. The verdict comes
last: it takes some seconds (measure.py), and only for the result looked at.
"""
import ctypes
import hashlib
import itertools
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import ahead, colours, convert, engine, fits, guess, imaging as im, measure, pace, paths, places, push, work
from .calls import Call, Problem
from . import programs, safe  # noqa: E402 (the copy that runs; may a script be started?)
from .library import tools

STOPS = (0.1, 0.5, 0.7, 1.0, 0.3, 0.05, 2.0, 5.0, 0.0)      # in the order they are made ahead
REDUCED = (0.5, 0.7, 1.0, 0.3, 2.0, 5.0, 10.0, 15.0, 0.0)          # of a file that has lost already (compare.js: hasLost)
OF_JPEG = (0.5, 1.0, 2.0, 5.0, 10.0, 15.0, 0.0)              # of a JPEG, also one inside a JXL
CPUS = os.cpu_count() or 1
MAX_PART = 120_000_000 if CPUS >= 16 else 18_000_000   # pixels; beyond, only the whole is made
PIECE = 2048                          # a large part is made in pieces, side by side
PAD = 64
BARE = "n"                            # in the place of a push: hold shows the copy without sharpening
ROUNDS = 8                            # of the blind test (web/blind.js)
COPIES = 8                            # small copies of one photo that stay in memory, while there is room
SIDE = 8                              # results made beforehand side by side, with 32 threads: 45 MP at 8 distances took 58 s one at a time, 37 at 2, 23 at 4, 19 at 8


def free_memory():
    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_uint32), ("load", ctypes.c_uint32)] + \
                   [(x, ctypes.c_uint64) for x in ("tp", "ap", "tf", "af", "tv", "av", "e")]
    try:
        s = S(n=ctypes.sizeof(S))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        return s.ap
    except (AttributeError, OSError):
        return 8 << 30


class Result:
    def __init__(self, d, e):
        self.d, self.e = d, e
        self.file, self.size = None, 0
        self.shown, self.parts, self.pushed = None, [], []
        self.vmap, self.worst, self.score = None, [], None      # score: of the worst place, 0 to 100
        self.measuring, self.unmeasured = False, ""
        self.areas = {}
        self.identical = False
        self.kept = ""                           # why Convert would leave the photo as it is at this distance
        self.state, self.error = "new", ""       # new -> running -> done | error
        self.alone = False                       # it failed beside others: once more, with nothing beside it
        self.used = time.monotonic()

    def public(self):
        return {"d": self.d, "e": self.e, "state": self.state, "size": self.size,
                "full": self.shown is not None, "worst": self.worst, "score": self.score,
                "measuring": self.measuring, "unmeasured": self.unmeasured,
                "identical": self.identical, "error": self.error, "kept": self.kept,
                "parts": [p.rect for p in self.parts]}

    def tile(self, l, x, y, how=""):
        """(what it is, bytes): 2 the whole photo's, 1 a part's, 0 not made."""
        if how:
            return _pushed_tile(self.pushed, l, x, y, how)
        if self.shown is not None:
            t = self.shown.tile(l, x, y)
            return (2, t) if t else (0, None)
        for p in reversed(self.parts):
            t = p.tile(l, x, y)
            if t:
                return 1, t
        return 0, None


def _pushed_tile(pieces, l, x, y, how):
    for p in reversed(pieces):
        t = p.tile(l, x, y) if p.how == how else None
        if t:
            return (2 if p.whole else 1), t
    return 0, None


class Job(engine.Held):
    """A result that is being made: (photo, d, e), and the program at work for it. ahead: nobody
    looks at it, at least not yet. abreast: so many are made side by side; fits: so many the memory holds."""

    def __init__(self, p, d, e, ahead):
        super().__init__()
        self.key, self.ahead, self.fits, self.abreast = (p, d, e), ahead, 0, 1


def stops_for(item):
    if item.kind == "jpeg" or item.kind == "jxl" and item.treat == "jpeg":
        return OF_JPEG
    return REDUCED if item.kind == "jxl" and item.stored == "lossy" else STOPS


class Photo:
    def __init__(self, item):
        self.item = item
        self.px = self.s16 = self.shown = None
        self.pushed = []                         # the original after a later edit (push.py), whole or a part
        self.more = ()                           # distances that are no step of the list, while the grid shows them (several.py)
        self.hard = {}                           # push -> the places where it shows a loss first (places.py)
        self.results = {}
        self.about = {}                          # (d, e) -> about how large it would be; 0: that can't be told (guess.py)
        self.icc_file = None
        self.embed = {}
        self.back, self.back_lock = None, threading.Lock()          # Compare._came_back
        self.fine, self.fine_lock = None, threading.Lock()          # finer()
        self.lock = threading.Lock()
        st = self.stat = os.stat(item.path)
        self.key = hashlib.sha1(f"{item.path}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]
        self.base = self.key                       # the photo's own, whatever copy of it this is
        self.dir = paths.cache_dir() / "compare" / self.key

    @property
    def id(self):
        return self.item.id

    @property
    def kind(self):
        return self.item.kind

    @property
    def wh(self):
        h, w = self.px.a.shape[:2]
        return (h, w) if self.px.orientation >= 5 else (w, h)

    def _read(self):
        return im.read_any(self.item.path, *tools())

    def read(self):
        """The photo's own pixels, and nothing made of them yet."""
        with self.lock:
            if self.px is None:
                self.px = self._read()
        return self.px

    def as_copy(self, d):
        """Does Convert make a copy in sRGB of it at this distance? A JXL never
        becomes a master, and a JPEG only without loss."""
        return self.kind == "jxl" or (self.kind == "jpeg" and d > 0)

    def finer(self):
        """What such a copy is made from (imaging.read_fine): read once."""
        px = self.read()
        with self.fine_lock:
            if self.fine is None:
                self.fine = _finer(self.item, px)
        return self.fine

    def lossless(self, holder, still=lambda: None, low=False):
        """The photo as a lossless JXL, from which Convert makes every copy.
        Made once, also when several want it at the same moment: another distance, size or
        sharpening begins with it. still(): raises when nobody waits any more."""
        with _masters_lock:
            lock = _masters.setdefault(self.base, threading.Lock())
        with lock:
            folder, src = paths.cache_dir() / "compare" / f"{self.base}-lossless", self.item.path
            whole = folder / "whole.txt"               # written last: its name
            if whole.is_file():
                return str(folder / whole.read_text("utf-8"))
            still()
            script, opts = {"tiff": (engine.ENCODER, engine.passing_opts()),
                            "jpeg": (engine.TRANSCODER, engine.jpeg_master_opts(3)),
                            "png": (engine.TRANSCODER, engine.pixels_to_jxl_opts(0, 1))}[self.item.kind]
            s = holder[0] = engine.Serve(script, opts, low=low)
            try:
                a = s.job(src, _clean(folder))
            finally:
                holder[0] = None
                s.close()
            name = _made(a, src)
            whole.write_text(name, "utf-8")
            return str(folder / name)

    def load(self):
        t = time.perf_counter()
        self.read()
        with self.lock:
            if self.shown is None:
                self.s16 = im.to_srgb16(self.px)
                self.shown = im.Shown(self.s16)
                self.load_time = time.perf_counter() - t

    def public(self):
        return {"id": self.id, "w": self.shown.full_w, "h": self.shown.full_h,
                "levels": len(self.shown.levels), "tile": im.TILE, "bits": self.px.bits,
                "profile": self.item.colour if self.item.colour is not None else colours.of_icc(self.px.icc)[0], "own_profile": self.px.profile_name, "size": self.item.size, "kind": self.item.kind,
                "treat": self.item.treat, "guess": self.item.guess, "scan_d": self.item.scan_d, "name": self.item.name, "copy": None,
                "load_time": round(self.load_time, 2),
                "results": [r.public() for r in list(self.results.values())],
                "about": [[d, e, n] for (d, e), n in list(self.about.items())]}

    def result(self, d, e):
        return self.results.setdefault((d, e), Result(d, e))

    @property
    def nbytes(self):
        n = sum(r.shown.nbytes for r in self.results.values() if r.shown)
        if self.shown:
            n += self.shown.nbytes + self.s16.nbytes + self.px.a.nbytes
        return n + (self.fine.a.nbytes if self.fine is not None and self.fine is not self.px else 0)

    def tile(self, l, x, y, how=""):
        if how:
            return _pushed_tile(self.pushed, l, x, y, how)
        t = self.shown.tile(l, x, y)
        return (2 if t else 0), t


class Copy(Photo):
    """A photo as its small copy will be: the "original" is the very recipe of
    the conversion (sRGB, smaller, sharpened) without loss, made by the same
    script, so what differs from it is the distance and nothing else."""

    def __init__(self, item, long_side, sharpen):
        super().__init__(item)
        self.recipe = {"icc": "sRGB", "long_side": long_side, "sharpen": sharpen}
        self.key += f"-{long_side}-{sharpen}"
        self.dir = paths.cache_dir() / "compare" / f"{self.key}-{next(_numbers)}"
        self.master = self.plain = None             # the lossless JXL of the photo; the copy without loss
        self.bare = None                            # the same copy without sharpening (Compare.unsharpened)
        self.work = engine.Many(2)                  # what makes them: the first, then the second

    def stop(self, master=True):
        """Nobody waits for it any more. master=False: the photo's lossless
        JXL is finished all the same, because the next recipe needs it."""
        self.work.killed = True
        for h in self.work.holders[0 if master else 1:]:
            if h[0]:
                h[0].kill()

    @property
    def id(self):
        return copy_id(self.item.id, self.recipe["long_side"], self.recipe["sharpen"])

    @property
    def kind(self):
        return "copy"

    def _read(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        def still():
            if self.work.killed:
                raise InterruptedError
        self.master = self.item.path if self.item.kind == "jxl" else self.lossless(self.work.holders[0], still)
        if self.work.killed:
            raise InterruptedError
        out = _clean(self.dir / "plain")
        a = engine.run_recompressor(self.master, str(out), 0, 1, self.work.holders[1], as_asked=True, **self.recipe)
        self.plain = str(out / _made(a, self.item.path))
        px = im.read_jxl(self.plain, paths.tool("djxl") or "djxl")
        if self.work.killed:
            raise InterruptedError
        return px

    def public(self):
        return {**super().public(), "treat": "", "copy": self.recipe}


_numbers = itertools.count()                       # no two copies ever share a folder
_masters, _masters_lock = {}, threading.Lock()


def copy_id(item_id, long_side, sharpen):
    return f"{item_id}@{long_side}-{sharpen}"


def _clean(folder):
    for _ in range(40):                              # a program that was ended this instant may still hold a file in it
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            break
        time.sleep(0.05)
    folder.mkdir(parents=True)
    return folder


def _made(a, src):
    """The JXL a script says it made."""
    made = [n for n in a["outputs"] if n.lower().endswith(".jxl")]
    if a["exit"] or not made:
        raise RuntimeError(a["error"] or "the script wrote no JXL")
    name = Path(src).stem + ".jxl"
    return name if name in made else made[0]


def _finer(item, px):
    if px.bits > 8 or item.kind not in ("jpeg", "jxl"):
        return px
    try:
        q = im.read_fine(item.path, *tools())
    except (RuntimeError, OSError, im.Unsupported):        # a JPEG that can't be packed: Convert makes nothing of it
        return px
    return q if q.a.shape == px.a.shape else px


def _like_convert(src, out, photo, d, e, holder, low, still=lambda: None, shrinks=False, **recipe):
    """(the JXL, why Convert would not make it or ""): one copy by the very
    command of Convert. What the script's rules leave alone is made all the
    same, only to be looked at. still(): raises when nobody waits any more."""
    run = lambda **k: engine.run_recompressor(src, str(out), d, e, holder, low=low, **recipe, **k)
    a, why = run(shrinks=shrinks), ""
    if not a["exit"] and not any(n.lower().endswith(".jxl") for n in a["outputs"]):
        why = next((n["reason"] for n in a["not_perfect"] if n.get("reason")), "") or "skipped"
        still()
        a = run(as_asked=True)
    return str(out / _made(a, photo)), why


class Compare:
    def __init__(self, notify):
        self.notify = notify                       # notify(dict): an event for the page
        self.photos = {}                           # by id, the last one opened at the end
        self.opening, self.open_lock = [], threading.Lock()        # the small copies being made
        self.current = None
        self.target = None                         # (photo, d, e): what the user looks at
        self.prefetch = True
        self.cond = threading.Condition()
        self.jobs = []                             # the results being made now (Job)
        self.roomy = CPUS >= 16                    # the strips and the other distances go side by side; else the strips first
        self.guessing, self.thumb = None, True     # the strips at work (Job, without a distance); does a small picture go into a lossy JXL?
        self._paused = False
        self.choice, self.all = "auto", None       # the other distances meanwhile: ahead.py; all: the photo they are made for all the same
        self.speed, self.told = ahead.Speed(paths.data_dir() / "speed.json"), None
        self.part_want, self.part_holder = None, [None]
        self.closing = False
        self.left = lambda: None                   # told when the photo is left (several.py)
        self.pixels16 = None                       # (result, its 16-bit pixels): the last one measured
        self.unpushed = None                       # (result, push) that failed: not tried again and again
        self.how, self.view = "", None             # the push that is on, and what is on the screen
        self.source, self.source_lock = None, threading.Lock()     # (result, its pixels before the screen's colours)
        self.hunt, self.hunt_lock = [None], threading.Lock()       # the look for hard places: what it has started; one at a time
        self.idle, self.idle_lock = [], threading.Lock()   # started encoders, waiting for a photo
        self.side = max(1, min(SIDE, CPUS // 4))   # one on a small computer
        threading.Thread(target=self._whole_loop, daemon=True, name="whole").start()
        for _ in range(self.side):
            threading.Thread(target=self._ahead_loop, daemon=True, name="ahead").start()
        threading.Thread(target=self._guess_loop, daemon=True, name="about").start()
        threading.Thread(target=self._part_loop, daemon=True, name="part").start()
        threading.Thread(target=self._push_loop, daemon=True, name="push").start()

    @property
    def paused(self):
        """While a conversion or Sync runs nothing is made ahead."""
        return self._paused

    @paused.setter
    def paused(self, on):
        with self.cond:
            self._paused = bool(on)
            if on:
                self._end(self._needed)                # it begins again afterwards
            self.cond.notify_all()

    def _needed(self, j):
        """Does what is looked at wait for it? Of a JPEG also the size without loss (_zero_first)."""
        return not j.ahead or j.key == self.target or j.key[0].kind == "jpeg" and j.key[1] == 0

    def _end(self, but=lambda j: False):
        """Stops what is being made, all at once. Called with the lock held."""
        for j in self.jobs + ([self.guessing] if self.guessing else []):
            if not but(j):
                j.kill()

    def ahead(self):
        """Are the other distances worked out meanwhile, now and for the photo
        looked at? As the page is told."""
        t = self.target
        took = self.speed.took(t[0].wh[0] * t[0].wh[1], t[2]) if t else self.speed.last()
        on, why = ahead.decide(self.choice, CPUS, free_memory() + self._held()[1], ahead.battery(), took)
        return {"choice": self.choice, "on": on, "why": why, "s": took, "all": self.all.id if self.all else ""}

    def _held(self):
        """What the programs at work beforehand have of the memory (pace.py: held): it is no reason against them."""
        return pace.held(set().union(*(j.pids() for j in list(self.jobs) if j.ahead)))

    def choose(self, choice):
        with self.cond:
            self.choice = choice
            if choice == "never":
                self._end(lambda j: self._needed(j) or j.key[0] is self.all)
            self.cond.notify_all()

    def make_all(self, item_id):
        """Once, for this photo, whatever was chosen."""
        with self.cond:
            self.all = self.photos[item_id]
            self.cond.notify_all()

    def _last(self, p, d, e):
        """Is this the size without loss that nobody asked for? It takes the
        longest, so it is made last of all, and gives way to everything."""
        return d == 0 and p.kind != "jpeg" and self.target != (p, d, e)

    # -- opening ------------------------------------------------------------

    def open(self, item, made=None, recipe=None):
        """made: a Photo of it that was read already (the sheet's). recipe:
        (long side, sharpening), to see its small copy instead."""
        p = self._known(item, recipe, made)
        if p is not self.current:
            self.forget(p)
        self.current = p
        self._let_go(p)
        self._load(p)
        self._let_go(p)                            # now its size is known
        threading.Thread(target=self._get_ready, args=(p,), daemon=True).start()
        return p

    def _known(self, item, recipe=None, made=None):
        id_ = copy_id(item.id, *recipe) if recipe else item.id
        with self.open_lock:
            p = self.photos.pop(id_, None)
            if p is None or (recipe and p.work.killed):         # one that was overtaken is over
                p = Copy(item, *recipe) if recipe else made or Photo(item)
            self.photos[id_] = p
        return p

    def _load(self, p):
        with self.open_lock:
            self.opening.append(p)
        try:
            p.load()
        except Exception:
            with self.open_lock:
                if self.photos.get(p.id) is p:
                    del self.photos[p.id]
            raise
        finally:
            with self.open_lock:
                self.opening.remove(p)

    def _let_go(self, p):
        """In memory stay the photo looked at and its small copies made last;
        without any, the photo before it."""
        with self.open_lock:
            others = [q for q in reversed(list(self.photos.values())) if q is not p]
            mine = [q for q in others if q.item is p.item]
            room, keep = min(3 << 30, free_memory() // 4), []
            for q in mine[:COPIES]:
                room -= q.nbytes
                if room >= 0 or not keep or q in self.opening:
                    keep.append(q)
            keep += [q for q in others if q.item is not p.item][:0 if mine else 1]
            for q in others:
                if not any(q is k for k in keep):
                    del self.photos[q.id]

    def unsharpened(self, id_):
        """The same small copy without its sharpening, to hold against it."""
        p = self.photos[id_]
        if p.kind != "copy" or p.recipe["sharpen"] == "none":
            raise KeyError(id_)
        if p.bare is None:
            q = self._known(p.item, (p.recipe["long_side"], "none"))
            self._load(q)
            if q.wh != p.wh:
                raise RuntimeError("the copy without sharpening has another shape")
            p.bare = q

    def forget(self, for_=None):
        """Nobody looks at the photo any more: its work ends. for_: the one
        that is opened instead."""
        self.left()
        with self.open_lock:
            for q in self.opening:
                if q is not for_ and q.kind == "copy":
                    q.stop(master=not (for_ and for_.kind == "copy" and for_.item is q.item))
        with self.cond:
            self.target = self.view = self.part_want = self.pixels16 = self.source = None
            self._drop_pushed()
            self._end()
            for h in (self.part_holder[0], self.hunt[0]):
                if h:
                    h.kill()

    def drop(self):
        """Every photo that was opened, and the programs kept ready: the folder
        for passing files is emptied, or another one is used from now on."""
        self.forget()
        with self.open_lock:
            self.photos.clear()
            self.current = None
        with self.idle_lock:
            idle, self.idle = self.idle, []
        for s in idle:
            s.kill()
        self._stopped()

    def _stopped(self):
        """Waits until what was killed has let go of its files."""
        end = time.monotonic() + 10
        while (self.jobs or self.guessing or self.part_holder[0]) and time.monotonic() < end:
            time.sleep(0.02)

    def gone(self):
        """Waits until what was stopped has ended: its memory comes back only then."""
        end = time.monotonic() + 3
        while any(j.killed for j in list(self.jobs)) and time.monotonic() < end:
            time.sleep(0.01)

    def _get_ready(self, p):
        """Asked for soon: whether the profile goes inside, at every stop."""
        try:
            for d in stops_for(p.item):
                if p is self.current and not self.closing:
                    self._embed(p, d)
        except Exception:
            pass

    # Starting a script takes longer than a second, so the ones used last stay
    # open for the next photo.

    def _take_serve(self, script, opts, low, many=1):
        """many: so many work side by side, and its cjxl takes its share of the cores."""
        with self.idle_lock:
            for s in self.idle:
                if not low and s.script == script and s.opts == opts and s.alive:
                    self.idle.remove(s)
                    return s
        return engine.Serve(script, opts, low=low, lanes=many)

    def _warm(self, p, d, e):
        """The script for what is looked at starts while the part in view is made: a second less to wait for."""
        if p.kind not in ("tiff", "png") and (p.kind != "jpeg" or d):
            return
        script, opts = self._script(p.kind, d, e)
        with self.idle_lock:
            if self.closing or any(s.script == script and s.opts == opts and s.alive for s in self.idle):
                return
        try:
            s = engine.Serve(script, opts)
        except Exception:                              # whoever needs it says what is wrong
            return
        with self.cond:                                # drop() may have emptied the folder it works in meanwhile
            if self.target == (p, d, e) and not self.closing:
                return self._keep_serve(s, False)
        s.kill()

    def _keep_serve(self, s, low):
        with self.idle_lock:
            if not low and s.alive and not self.closing:
                self.idle.append(s)
                old, self.idle = self.idle[:-2], self.idle[-2:]
            else:
                old = [s]
        for x in old:
            threading.Thread(target=x.close, daemon=True).start()

    # -- asking for a result -------------------------------------------------

    def want(self, item_id, d, e, view=None, how=""):
        """view: [x0, y0, x1, y1, level], what is on the screen. how: the push
        (push.py) it is looked at with; the verdict never hears of it."""
        p = self.photos[item_id]
        r = p.result(d, e)
        r.used = time.monotonic()
        with self.cond:
            if r.state == "error":
                r.state = "new"
            r.unmeasured = ""
            self.target, self.view = (p, d, e), view or self.view
            if how != self.how:
                self.how, self.unpushed = how, None
                self._drop_pushed()
            alone = self._unfinished(r)                  # it has the computer to itself, until it was made and measured
            for j in self.jobs:
                if j.key == (p, d, e):
                    j.hurry()
                elif alone or not (j.ahead and j.key[0] is p and j.key[2] == e):
                    j.kill()
            if (j := self.guessing) and (j.key[0] is not p or j.key[2] != e or alone):
                j.kill()                               # (what it has told already stays)
            if r.shown is None and view and 0 < self._part_rect(p, view)[1] <= MAX_PART:
                rect, _ = self._part_rect(p, view)
                if not any(_inside(view, q.rect) and (q.src or not how) for q in r.parts):
                    self.part_want = (p, r, rect)
                    h = self.part_holder[0]
                    if h:
                        h.kill()
            else:
                self.part_want = None
            self.cond.notify_all()
        return r.public()

    @staticmethod
    def _part_rect(p, view):
        """The view with some room around it, on the tile grid of its level."""
        x0, y0, x1, y1, l = view
        g = im.TILE << int(l)
        w, h = p.wh
        mx, my = (x1 - x0) * 0.08, (y1 - y0) * 0.08
        x0, y0 = max(0, int((x0 - mx) // g * g)), max(0, int((y0 - my) // g * g))
        x1, y1 = min(w, int(-(-(x1 + mx) // g) * g)), min(h, int(-(-(y1 + my) // g) * g))
        return (x0, y0, x1, y1), max(0, x1 - x0) * max(0, y1 - y0)

    # -- a part of the photo ---------------------------------------------------

    def _embed(self, p, d):
        """Would the encoder put this profile inside the JXL? It asks itself."""
        icc = p.px.icc
        if not icc or (icc[16:20] == b"GRAY") != (p.px.a.ndim == 2):
            return False
        if d <= 0 or p.kind != "tiff":
            return True
        if d not in STOPS and p.embed:             # between two stops, as at the nearest one
            return p.embed[min(p.embed, key=lambda x: abs(x - d))]
        if d not in p.embed:
            p.dir.mkdir(parents=True, exist_ok=True)
            f = p.dir / "profile.icc"
            f.write_bytes(icc)
            try:
                p.embed[d] = engine.probe.ask(op="icc", file=str(f), d=d,
                                              cache=str(paths.data_dir() / "icc-cache"))["embed"]
            except RuntimeError:
                p.embed[d] = True
        return p.embed[d]

    def encode_part(self, p, rect, d, e, holder):
        """The rect as the encoder would give it back, turned as it is shown. A large one is made of pieces: on this
        grid and with this margin they differ from the whole photo's encode far
        less than either differs from the original."""
        x0, y0, x1, y1 = rect
        if (x1 - x0) * (y1 - y0) <= PIECE * PIECE * 1.5:
            a, _, _, icc = self.encode_piece(p, rect, d, e, holder)
            return im.Pixels(a, icc)
        rects = [(x, y, min(x + PIECE, x1), min(y + PIECE, y1))
                 for y in range(y0, y1, PIECE) for x in range(x0, x1, PIECE)]
        out, icc = [None] * len(rects), [p.px.icc]
        many = holder[0] = engine.Many(len(rects))

        def one(i):
            if many.killed:
                raise InterruptedError
            out[i], _, _, icc[0] = self.encode_piece(p, rects[i], d, e, many.holders[i], max(4, CPUS // 4))
        try:
            with ThreadPoolExecutor(max(2, min(5, CPUS // 6))) as pool:
                list(pool.map(one, range(len(rects))))
        finally:
            holder[0] = None
        whole = np.empty((y1 - y0, x1 - x0) + out[0].shape[2:], out[0].dtype)
        for (a, b, c, f), piece in zip(rects, out):
            whole[b - y0:f - y0, a - x0:c - x0] = piece
        return im.Pixels(whole, icc[0])

    def encode_piece(self, p, rect, d, e, holder, threads=0, fine=False):
        """(its pixels, the bytes of its file, the pixels that file holds, the
        profile of its pixels). fine: its bytes count, so a copy is made from
        what Convert makes it from (Photo.finer, some seconds the first time)."""
        x0, y0, x1, y1 = rect
        w, h = p.wh
        a0, b0 = max(0, x0 - PAD), max(0, y0 - PAD)
        a1, b1 = min(w, x1 + PAD), min(h, y1 + PAD)
        src, copy = p.finer() if fine and p.as_copy(d) else p.px, p.as_copy(d)
        c, icc = np.ascontiguousarray(im.orient(src.a, src.orientation)[b0:b1, a0:a1]), src.icc
        if copy and c.ndim == 3:                   # the scripts turn colours into sRGB, and leave a grey picture its own
            c, icc = im.to_srgb16(im.Pixels(c, icc)), None
        png = im.make_png(c, icc if icc and self._embed(p, d) else None)
        jxl = engine.run_bytes(engine.cjxl_crop_cmd(d, e, threads, p.kind == "tiff"), png, holder)
        import imagecodecs
        r = im._plain(np.asarray(imagecodecs.jpegxl_decode(jxl, numthreads=threads or im.THREADS)))
        if r.ndim == 3 and c.ndim == 2:
            r = r[:, :, 0]
        return np.ascontiguousarray(r[y0 - b0:y1 - b0, x0 - a0:x1 - a0]), len(jxl), c.shape[0] * c.shape[1], \
            self._came_back(p, d, jxl, icc)

    @staticmethod
    def _came_back(p, d, jxl, icc):
        """The profile the pixels of a lossy piece are in. Mostly the photo's
        own, or its equal; from some (a screen's, made of tables) the decoder
        gives sRGB instead, and says so. Of a TIFF the numbers come back
        themselves (imaging.read_result). Asked once per photo."""
        if p.kind == "tiff" or d <= 0 or not icc:
            return icc
        with p.back_lock:
            if p.back is None:
                folder = paths.cache_dir() / "compare"
                folder.mkdir(parents=True, exist_ok=True)
                f = folder / f"{p.key}-piece-{next(_numbers)}.jxl"
                f.write_bytes(jxl)
                try:
                    p.back = im.read_jxl(f, paths.tool("djxl") or "djxl").icc or icc
                finally:
                    f.unlink(missing_ok=True)
        return p.back

    def _part_loop(self):
        while not self.closing:
            with self.cond:
                while self.part_want is None and not self.closing:
                    self.cond.wait()
                want, self.part_want = self.part_want, None
                if self.closing:
                    return
            p, r, rect = want
            try:
                t = time.perf_counter()
                src = self.encode_part(p, rect, r.d, r.e, self.part_holder)
                sh = im.Shown(im.to_srgb16(src), rect[0], rect[1], (p.shown.full_h, p.shown.full_w))
                sh.rect, sh.src = rect, src
                with self.cond:
                    if r.shown is None:
                        for q in r.parts:              # what a push is made from is kept for the last one only
                            q.src = None
                        r.parts = r.parts[-5:] + [sh]
                    self.cond.notify_all()
                self.notify({"t": "part", "id": p.id, "ms": round((time.perf_counter() - t) * 1000),
                             **r.public()})
            except InterruptedError:
                pass
            except Exception as x:
                self.notify({"t": "part_error", "id": p.id, "d": r.d, "error": str(x)[:300]})
            with self.cond:                            # what is made beforehand waited for it
                self.cond.notify_all()

    # -- the whole photo, by the real script --------------------------------------

    @staticmethod
    def _unfinished(r):
        """Is something still to be made or measured of it, when it is looked at?"""
        return r.state != "error" and (r.shown is None or r.score is None and not r.unmeasured)

    def _at_work(self, *key):
        """Also one that was stopped and has not let go of its files yet."""
        return any(j.key == key for j in self.jobs)

    def _tell_ahead(self):
        now = self.ahead()
        if now != self.told:
            self.told = now
            self.notify({"t": "ahead", **now})
        return now["on"]

    def _next(self):
        """The job for what is looked at, or None. Called with the lock held."""
        t = self.target
        self._tell_ahead()
        if t and self._unfinished(r := t[0].result(t[1], t[2])):
            job = Job(t[0], 0.0, t[2], True) if r.shown is not None and self._zero_first(t[0], t[2]) else Job(*t, False)
            if not self._at_work(*job.key):
                return job
        return None

    def _next_ahead(self):
        """One of the other distances, or None: only when nothing is left to do for the one that is
        looked at. Called with the lock held."""
        t, on = self.target, self._tell_ahead()
        if not t or t[0] is not self.current or not self.prefetch or self.paused or not (on or self.all is t[0]) or \
                self.part_want or self.part_holder[0] or self._unfinished(t[0].result(t[1], t[2])) or \
                not self.roomy and (self.guessing or self._next_guess()):
            return None
        p, e = t[0], t[2]
        # Of a JPEG lossless is quick, and every other size is held against it. Else it takes the longest, 25 seconds of cjxl
        # at 45 MP with 8 threads as with 32: where there is room it begins with the first ones, or all would wait for it at the end.
        first = (0.0,) if p.kind == "jpeg" or self.side > 3 else ()
        todo = [d for d in dict.fromkeys(first + stops_for(p.item) + p.more) if p.result(d, e).state == "new" and not self._at_work(p, d, e)]
        todo.sort(key=lambda d: p.result(d, e).alone)
        if not todo or self.jobs and (p.result(todo[0], e).alone or any(j.key[0].result(*j.key[1:]).alone for j in self.jobs)):
            return None
        job = Job(p, todo[0], e, True)
        job.abreast = min(self.side, len(todo) + len(self.jobs))
        return job

    def _fit(self, p, d, e):
        """So many results like this one the memory would hold, had it none: as for a photo of a run (fits.py),
        by what is free now and what is held already. 1 when nobody can say."""
        how, i = pace.asks(), p.item
        if how is None:                                # Settings: the memory is no limit
            return self.side
        (w, h), of, master = p.wh, (i.w or 0) * (i.h or 0), p.kind in ("tiff", "png")
        kind = "pack" if p.kind == "jpeg" and not d else "copy" if not master else "lossy" if d else "lossless"
        try:
            rule = engine.probe.ask(op="lanes", task="masters" if master else "phone", d=d, e=e, **how)
            return fits.Fits(rule, {"": (of or w * h, w * h, kind, 1)}, pace.cores(), self._held()).abreast("")
        except (RuntimeError, OSError, ValueError, KeyError, TypeError):
            return 1

    def _crowded(self, job):
        """Does the memory not hold it beside those that began before it? The first one always goes on."""
        if self.side < 2:
            return False
        job.fits = self._fit(*job.key)
        job.abreast = min(job.abreast, job.fits)
        with self.cond:
            before = [j for j in self.jobs[:self.jobs.index(job)] if j.ahead]
        return bool(before) and 1 / job.fits + sum(1 / (j.fits or job.fits) for j in before) > 1.0001

    @staticmethod
    def _zero_first(p, e):
        """A JPEG without loss is what its other sizes are held against, and
        quick to make: before the long verdict."""
        return p.kind == "jpeg" and p.result(0.0, e).state == "new"

    # -- about how large, for every distance at once ----------------------------------

    def _next_guess(self):
        """What is to be estimated now, or None. After what is looked at was made and measured: beside it, even one
        at a time and with what nobody else wanted, it kept a 45 MP photo back by a second or more. Also where the other distances are not worked out because the computer is
        small: there it helps most, and all of it together takes about as long as two of them. Called with the lock held."""
        t = self.target
        if not t or t[0] is not self.current or self.paused or self.part_want or self.part_holder[0] or \
                self.choice == "never" and self.all is not t[0] or not self._to_guess(t[0], t[2]) or \
                self._unfinished(t[0].result(t[1], t[2])):
            return None
        return Job(t[0], None, t[2], True)

    @staticmethod
    def _to_guess(p, e):
        return [d for d in stops_for(p.item) + p.more if (d or p.kind != "jpeg") and (d, e) not in p.about and not p.result(d, e).size]

    def _guess_loop(self):
        while not self.closing:
            with self.cond:
                job = None if self.closing else self._next_guess()
                if job is None:
                    if not self.closing:
                        self.cond.wait()
                    continue
                self.guessing = job
            p, _, e = job.key
            try:
                self._guess(p, e, job)
            except Exception:                          # nothing is said then, as before there was an estimate
                if not job.killed:
                    p.about.update({(d, e): 0 for d in self._to_guess(p, e)})
            finally:
                with self.cond:
                    self.guessing = None
                    self.cond.notify_all()

    def _guess(self, p, e, job):
        """Each distance is told as soon as it is known, once. The strips are cut from what Convert makes the photo from."""
        if guess.more_than_colours(p.item):
            raise im.Unsupported("another channel")
        todo, notes, lock = self._to_guess(p, e), guess.notes(p.item), threading.Lock()
        if p.kind == "tiff":
            notes += len(p.px.icc or b"") * 4 // 3       # the encoder keeps a TIFF's profile as text too: of a scanner it can be 200 KB
        side = max(1, min(4, CPUS // 8))
        cuts, work, made = {}, [], {}
        for d in todo:
            copy, embed = p.as_copy(d), self._embed(p, d)
            if (k := (copy, embed, not d)) not in cuts:
                src = p.finer() if copy else p.px
                some = [im.Pixels(a, src.icc) for a in guess.strips(src.a, d)]
                if copy and src.a.ndim == 3:
                    some = [im.Pixels(im.to_srgb16(x), None) for x in some]
                icc = some[0].icc if embed else None
                pngs = [im.make_png(a, icc) for a in [x.a for x in some] + [np.zeros_like(some[0].a[:16, :16])]]
                cuts[k] = pngs, sum(x.a.shape[0] * x.a.shape[1] for x in some), src.a.shape[0] * src.a.shape[1]
            if job.killed:
                raise InterruptedError
            pngs, part, area = cuts[k]                     # the last of them is a picture without anything: what a file has whatever its size
            made[d] = [None] * len(pngs), part, area
            work += [(d, n, png) for n, png in enumerate(pngs)]
        many = job[0] = engine.Many(len(work))

        def one(i):
            if many.killed:
                raise InterruptedError
            d, n, png = work[i]
            sizes, part, area = made[d]
            cmd = engine.cjxl_crop_cmd(d, e, min(CPUS, 4 if len(sizes) > 2 else max(4, CPUS // 4)), p.kind == "tiff", size=True)
            try:
                size = len(engine.run_bytes(cmd, png, many.holders[i], low=True))
            except RuntimeError:                       # when much is going on a program may fail to begin
                size = len(engine.run_bytes(cmd, png, many.holders[i], low=True))
            with lock:
                sizes[n] = size
                if None in sizes:
                    return
            p.about[d, e] = size = guess.beside(guess.whole(sizes[:-1], sizes[-1], part, area, d), notes, p.kind != "png" and (self.thumb or not d))      # (the transcoder gives a PNG's JXL none)
            self.notify({"t": "size_about", "id": p.id, "d": d, "e": e, "size": size})
        try:
            with ThreadPoolExecutor(side) as pool:
                jobs = [pool.submit(one, i) for i in range(len(work))]
                try:
                    for x in jobs:
                        x.result()
                except Exception:                      # the others are for nothing
                    many.kill()
                    raise
        finally:
            job[0] = None

    def _whole_loop(self):
        """What is looked at, one after another."""
        while not self.closing:
            with self.cond:
                job = self._next()
            if job and job.key[0].result(*job.key[1:]).file is None:
                self._warm(*job.key)
            with self.cond:
                job = self._next()
                # The part in view first: it is what the eye waits for.
                until = time.monotonic() + 4
                while job and (self.part_want or self.part_holder[0]) and time.monotonic() < until and not self.closing:
                    self.cond.wait(0.03)
                    job = self._next()
                if self.closing:
                    return
                if job is None:
                    self.cond.wait()
                    continue
                self.jobs.append(job)
            self._make(job)

    def _ahead_loop(self):
        """The other distances, several side by side."""
        while not self.closing:
            with self.cond:
                job = None if self.closing else self._next_ahead()
                if job is None:
                    if not self.closing:
                        self.cond.wait()
                    continue
                self.jobs.append(job)
            if self._crowded(job):
                with self.cond:
                    self.jobs.remove(job)
                    if job.key == self.target:         # the other loop waits for it
                        self.cond.notify_all()
                    elif any(j.ahead for j in self.jobs):
                        self.cond.wait()               # until one of them has ended, or something else is wanted
                continue
            self._make(job)

    def _make(self, job):
        p, d, e = job.key
        r = p.result(d, e)
        try:
            self._whole(p, r, job)
        except Exception as x:
            once = job.ahead and self.side > 1 and not r.alone and not isinstance(x, InterruptedError) and not job.killed      # the memory may have been the trouble
            r.alone = r.alone or once
            if once or isinstance(x, InterruptedError) or job.killed:      # (a program that was ended may leave any trouble behind)
                if r.state == "running":
                    r.state = "new"
                    self.notify({"t": "result", "id": p.id, "ahead": True, **r.public()})
            else:
                r.state, r.error = "error", str(x)[:600]
                self.notify({"t": "result", "id": p.id, "ahead": job.ahead, **r.public()})
        finally:
            with self.cond:
                self.jobs.remove(job)
                self.cond.notify_all()

    def _whole(self, p, r, job):
        if r.file is None:
            r.state = "running"
            if not job.ahead:
                self.notify({"t": "result", "id": p.id, "ahead": False, **r.public()})
            # Without loss: alone it takes only what nobody else wants; beside others it would get nothing then.
            low = engine.LAST if job.ahead and self._last(*job.key) and job.abreast < 2 else job.ahead and not (p.kind == "jpeg" and r.d == 0)
            begun = time.monotonic()
            f = self._convert(p, r, job, low, job.abreast)
            if job.killed:
                raise InterruptedError
            if not job.ahead and r.d and not self._paused:                  # (without loss it always takes long)
                self.speed.keep(p.wh[0] * p.wh[1], r.e, time.monotonic() - begun)
            r.file, r.size = f, os.path.getsize(f)
            r.state = "done"
        with self.cond:
            job.ahead = job.ahead and self.target != job.key                # somebody may look at it by now
        if job.ahead:
            self.notify({"t": "result", "id": p.id, "ahead": True, **r.public()})
            return
        if r.shown is None:
            s16 = self._pixels(p, r)
            sh = im.Shown(s16) if s16 is not p.s16 else p.shown
            with self.cond:
                r.shown, r.parts, r.pushed = sh, [], [q for q in r.pushed if q.whole]
                self.cond.notify_all()
            r.used = time.monotonic()
            self._make_room(p, r)
        if r.identical and r.score is None:
            r.score = 100.0
        self._tell(p, r)
        if r.score is None and not r.unmeasured and not self._zero_first(p, r.e):
            self._measure(p, r, job)

    def _tell(self, p, r):
        self.notify({"t": "result", "id": p.id, "ahead": False, **r.public()})

    def _pixels(self, p, r):
        """The whole result in 16-bit sRGB, from its file; the last one is kept."""
        kept = self.pixels16
        if kept and kept[0] is r:
            return kept[1]
        q = self._source(p, r)
        if q is p.px:                               # the script checked its MD5: the same JPEG
            r.identical, s16 = True, p.s16
        else:
            s16 = im.to_srgb16(q)
            if s16.shape != p.s16.shape:
                raise RuntimeError("the result has another shape than the photo")
            r.identical = r.d == 0 and bool(np.array_equal(q.a, p.px.a) if p.kind == "tiff"
                                            else np.array_equal(s16, p.s16))
        self.pixels16 = (r, s16)
        return s16

    def _source(self, p, r):
        """The whole result from its file, in the photo's own profile. The last
        one is kept while a push is on: it is made from these."""
        with self.source_lock:
            kept = self.source
            if kept and kept[0] is r:
                return kept[1]
            if p.kind == "tiff":
                q = im.read_result(r.file, p.px)
            elif p.kind == "jpeg" and r.d == 0:
                q = p.px
            else:
                q = im.read_jxl(r.file, paths.tool("djxl") or "djxl")
            self.source = (r, q) if self.how else None
            return q

    # -- the push: both sides after the same later edit ---------------------------

    def _drop_pushed(self, but=()):
        if not self.how:
            self.source = None
        for p in self.photos.values():
            p.pushed = [q for q in p.pushed if q.how == self.how and p in but]
            for r in p.results.values():
                r.pushed = [q for q in r.pushed if q.how == self.how and r in but]

    def _push_next(self):
        """(photo, result, side, rect or None for the whole): what to push now.
        The part on the screen first, both sides, then the rest of the photo."""
        if not self.target or not self.how:
            return None
        p, d, e = self.target
        r = p.result(d, e)
        w, h = p.wh
        rect = None
        if self.view:
            rect, area = self._part_rect(p, self.view)
            if area > w * h / 2 or not area:
                rect = None
        for at in (rect, None):
            for side in ("o", "r"):
                have = [q for q in (p if side == "o" else r).pushed if q.how == self.how]
                if any(q.rect is None or (at and _holds(q.rect, at)) for q in have):
                    continue
                if side == "o" or r.shown is not None:
                    return p, r, side, at
                part = next((q for q in reversed(r.parts) if q.src), None)
                if part and not any(q.rect == part.rect for q in have):
                    return p, r, "part", part
        return None

    def _push_loop(self):
        while not self.closing:
            with self.cond:
                job = self._push_next()
                while (job is None or self.unpushed == (job[1], self.how)) and not self.closing:
                    self.cond.wait()
                    job = self._push_next()
                if self.closing:
                    return
                how = self.how
            p, r, side, at = job
            try:
                full = (p.shown.full_h, p.shown.full_w)
                if side == "part":
                    src, rect = at.src, at.rect
                else:
                    src, rect = p.px if side == "o" else self._source(p, r), at
                    if rect:
                        a = im.orient(src.a, src.orientation)[rect[1]:rect[3], rect[0]:rect[2]]
                        src = im.Pixels(np.ascontiguousarray(a), src.icc)
                sh = im.Shown(im.to_srgb16(push.pushed(src, how)), *(rect or (0, 0))[:2], full)
                sh.how, sh.rect, sh.whole = how, rect, side != "part"
                with self.cond:
                    if how != self.how or not self.target or self.target[0] is not p:
                        continue
                    to = p if side == "o" else r
                    if side == "part" and r.shown is not None:
                        continue                       # the whole one came meanwhile
                    to.pushed = [sh] if rect is None else to.pushed[-3:] + [sh]
                    self._drop_pushed(but=(p, r))
                self.notify({"t": "push", "id": p.id, "how": how, "side": side[0].replace("p", "r"),
                             "d": r.d, "e": r.e, "full": r.shown is not None})
            except Exception as x:
                self.unpushed = (r, how)
                self.notify({"t": "push", "id": p.id, "how": how, "error": str(x)[:300]})

    def _measure(self, p, r, holder):
        """The map, the worst places and the verdict. Another distance or
        another photo ends it at once; it is made again when it is wanted."""
        if self.target != (p, r.d, r.e) or self.closing:
            return
        r.measuring = True
        self._tell(p, r)
        try:
            vmap, worst = measure.measure(p.s16, self._pixels(p, r), holder)
            r.vmap, r.worst = vmap, [[x, y, s, measure.kind(p.s16, x, y)] for x, y, s in worst]
            r.score = min((w[2] for w in worst), default=100.0)
        except (RuntimeError, OSError, ValueError, MemoryError) as x:
            if isinstance(x, InterruptedError):
                raise
            r.unmeasured = str(x)[:300] or type(x).__name__
        finally:
            r.measuring = False
            self._tell(p, r)

    @staticmethod
    def _script(kind, d, e):
        return {"tiff": (engine.ENCODER, engine.encoder_opts(d, e, as_asked=True)),
                "png": (engine.TRANSCODER, engine.pixels_to_jxl_opts(d, e)),
                "jpeg": (engine.TRANSCODER, engine.pixels_to_jxl_opts(d, e) if d > 0 else engine.jpeg_master_opts(e))}[kind]

    def _convert(self, p, r, holder, low, many=1):
        """The file Convert would make, by the same commands (convert.Run._one):
        its size is the size that is shown. many: so many are made side by side."""
        d, e, k = r.d, r.e, p.kind
        out = _clean(p.dir / f"{d:g}_{e}")
        src = p.master if k == "copy" else p.item.path if k == "jxl" else ""

        def still():                                   # between two programs there is none to be stopped
            if self.closing or getattr(holder, "killed", False):
                raise InterruptedError
        if k == "jpeg" and d > 0:
            try:
                src = p.lossless(holder, still, low=low)
            except RuntimeError:
                pass                                   # it can't be packed, so Convert makes nothing of it: only to see
        if src:
            still()
            recipe = p.recipe if k == "copy" else {"icc": "sRGB"}
            f, r.kept = _like_convert(src, out, p.item.path, d, e, holder, low, still, lanes=many, shrinks=convert.shrinks({"long": recipe.get("long_side")}, p.item), **recipe)
            return f
        script, opts = self._script(k, d, e)
        s = holder[0] = self._take_serve(script, opts, low, many)
        try:
            a = s.job(p.item.path, out)
        finally:
            holder[0] = None
            self._keep_serve(s, low)
        return str(out / _made(a, p.item.path))

    def _make_room(self, p, keep):
        """Pixels of results not looked at lately go; their files stay, so they
        come back in under a second."""
        limit = min(5 << 30, max(700 << 20, free_memory() // 3))
        rs = [r for q in list(self.photos.values()) for r in list(q.results.values())
              if r.shown is not None and r is not keep and r.shown is not q.shown]
        total = sum(r.shown.nbytes for r in rs)
        for r in sorted(rs, key=lambda r: r.used):
            if total <= limit:
                break
            total -= r.shown.nbytes
            r.shown = None

    # -- what the page asks --------------------------------------------------------

    def tiles(self, item_id, which, d, e, l, want, how=""):
        p = self.photos[item_id]
        if how == BARE:                            # the original side is the copy without sharpening
            p, how = (p.bare or p) if which == "o" else p, ""
        side = p if which == "o" else p.results.get((d, e))
        return [side.tile(l, x, y, how) if side else (0, None) for x, y in want]

    def region(self, item_id, d, e, rect):
        """The score of the user's own area; None before there is a map."""
        p = self.photos[item_id]
        r = p.results.get((d, e))
        if r is None or r.score is None:
            return None
        if r.identical or r.vmap is None:
            return r.score
        k = tuple(rect)
        if k not in r.areas:
            r.areas[k] = measure.region_score(p.s16, self._pixels(p, r), r.vmap, k)
        return r.areas[k]

    def hard_places(self, item_id, how):
        """[[x, y]]: where this photo shows a loss first after this push, the hardest first. Looked for once, by the
        photo's own pixels, and only when somebody asks: some seconds."""
        p = self.photos[item_id]
        with self.hunt_lock:
            if how not in p.hard:
                if p is not self.current or self.closing:
                    raise InterruptedError
                whole = im.Pixels(im.orient(p.px.a, p.px.orientation), p.px.icc)
                piece = lambda rect, hold: self.encode_part(p, rect, places.AT, 7, hold)
                p.hard[how] = [[x, y] for x, y, _ in places.hardest(p.s16, whole, piece, how, self.hunt)]
        return p.hard[how]

    def map(self, item_id, d, e):
        """The map as bytes, one per block of 8 x 8 pixels, for the page to
        lay over the photo: 100 is Butteraugli's 1.0. Empty: there is none."""
        r = self.photos[item_id].results.get((d, e))
        if r is None or r.score is None:
            return b""
        if r.vmap is None:                                    # identical
            s = self.photos[item_id].shown
            return bytes(-(-s.full_h // measure.BLOCK) * -(-s.full_w // measure.BLOCK))
        return np.clip(r.vmap * 100 + 0.5, 0, 255).astype(np.uint8).tobytes()

    def close(self):
        self.left()
        with self.cond:
            self.closing = True
            for q in self.opening:
                if q.kind == "copy":
                    q.stop()
            self._end()
            for h in (self.part_holder[0], self.hunt[0]):
                if h:
                    h.kill()
            self.cond.notify_all()
        with self.idle_lock:
            for s in self.idle:
                s.kill()
        self._stopped()


def _holds(rect, part):
    return part[0] >= rect[0] and part[1] >= rect[1] and part[2] <= rect[2] and part[3] <= rect[3]


def _inside(view, rect):
    x0, y0, x1, y1 = view[:4]
    return x0 >= rect[0] and y0 >= rect[1] and x1 <= rect[2] and y1 <= rect[3]


# --- the size of a folder ----------------------------------------------------------

class Estimator:
    """How big a set of photos would be: a few small samples of up to six of
    them, encoded for real and scaled by their pixels, plus the open photo's
    true size."""

    def __init__(self, compare):
        self.c, self.samples, self.lock = compare, {}, threading.Lock()

    def _sample(self, item, copies=False):
        """copies: what Convert makes a copy from, in 16-bit sRGB."""
        if (item.id, copies) in self.samples:
            return self.samples[item.id, copies]
        with work.using():
            px = im.read_any(item.path, *tools())
            if copies:
                px = _finer(item, px)
        h, w = px.a.shape[:2]
        # On the grid of the JPEG's own blocks: cut across them, a JPEG takes up
        # to twice the bytes it does whole.
        g = 16 if min(h, w) >= 64 else 1
        # 16 squares of 512. With 9 of 320 the TIFFs of a mixed folder came out 11 to 22 % too large, with these 4 to 6. More
        # of them bring nothing: the exact sizes of six photos miss the whole folder by as much.
        n, at = max(1, min(512, h // 4, w // 4) // g * g), [(i + 0.5) / 4 for i in range(4)]
        rows = []
        for fy in at:
            rows.append(np.concatenate([px.a[(y := int(fy * h - n / 2) // g * g):y + n,
                                             (x := int(fx * w - n / 2) // g * g):x + n]
                                        for fx in at], 1))
        s = im.Pixels(np.ascontiguousarray(np.concatenate(rows, 0)), px.icc)
        if copies and s.a.ndim == 3:
            s = im.Pixels(im.to_srgb16(s), None)
        self.samples[item.id, copies] = (s, h * w)
        return self.samples[item.id, copies]

    def _bpp(self, item, d, e, copies=False):
        s, total = self._sample(item, copies)
        icc = s.icc if s.icc and (s.icc[16:20] == b"GRAY") == (s.a.ndim == 2) else None
        jxl = engine.run_bytes(engine.cjxl_crop_cmd(d, e, 8, item.kind == "tiff" and not copies, size=True), im.make_png(s.a, icc))
        return len(jxl) / (s.a.shape[0] * s.a.shape[1])

    @staticmethod
    def _distance(item, d, copies=False, scan=None):
        """What a conversion gives this photo: as masters film scans have a
        distance of their own (0, unless the user's settings say another), and 8-bit
        TIFFs (and here PNGs) stay lossless at 0.1 or less. scan: the distance chosen for scans."""
        if copies:
            return d
        if item.treat == "scan":
            return scan if scan is not None else d if item.scan_d is None else item.scan_d
        if item.kind == "png" or (item.treat == "8bit" and d <= 0.1):
            return 0.0
        return d

    def estimate(self, items, d, e, known=None, copies=False, scan=None):
        """{"size", "from", "by": {kind: size}} or None. As masters JPEGs are
        lossless archives, about four fifths of the JPEG. copies: every photo
        is encoded from its pixels in sRGB, the JPEGs too."""
        with self.lock:
            px = [i for i in items if (copies or i.kind in ("tiff", "png")) and i.ok and i.w]
            by = {} if copies else {"jpeg": 0.8 * sum(i.size for i in items if i.kind == "jpeg" and i.ok)}
            used = 0
            what = lambda i: (self._distance(i, d, copies, scan), i.kind)
            for at, kind in {what(i) for i in px}:
                group = [i for i in px if what(i) == (at, kind)]
                n = min(6 if at == d else 3, len(group))
                area = lambda some: sum(i.w * i.h for i in some)
                taken, size = [], 0.0
                for i in [group[k * len(group) // n] for k in range(n)]:
                    try:
                        size += self._bpp(i, at, e, copies) * i.w * i.h
                        taken.append(i)
                    except Exception:
                        pass                       # a damaged photo says nothing about the others
                if not taken:
                    return None
                if known and at == d and known[0] in group:       # its true size is known
                    by[kind] = by.get(kind, 0) + known[1]
                    group = [i for i in group if i is not known[0]]
                by[kind] = by.get(kind, 0) + size / area(taken) * area(group)
                used += len(taken)
            total = int(sum(by.values()))
            return {"size": total, "from": used, "by": {k: int(v) for k, v in by.items() if v}} if total else None


# --- what the page asks of it (server.py) ------------------------------------------------------

def _photo(app, b):
    app.item(str(b.get("id")).partition("@")[0])
    if b["id"] not in app.compare.photos or not app.compare.photos[b["id"]].shown:
        raise Problem("err.gone", status=409)
    return b["id"]


def _saved_again(app, it, was=None):
    """The file is another one than the photo that is shown (was: as it was when
    it was opened): what is made of it now would be held against the old picture."""
    if not app.col.scanned:                          # its list is still being made
        return
    try:
        s = os.stat(it.path)
    except OSError:
        return                                       # gone: whoever reads it says so
    if (s.st_size, s.st_mtime_ns) != ((was.st_size, was.st_mtime_ns) if was else (it.size, it.date)):
        app.col.again([i for i in app.col.items if i is it])
        raise Problem("cmp.saved_again", status=409)


def _is_tiff(app, b):
    """Of a TIFF a master is made: only there jxl-photo may know a finer distance."""
    it = app.col and app.col.by_id.get(str(b.get("id")))          # (a small copy has another id)
    return bool(it) and it.kind == "tiff" and programs.fine()


def late(app, b):
    """The page counts its turns from one photo to the folder and back.
    Requests can overtake each other: one of an earlier turn stops nothing."""
    turn = b.get("turn")
    if type(turn) is not int:
        return False
    over, app.turn = turn < app.turn, max(turn, app.turn)
    return over


def call_open(app, b):
    """copy: {long, sharpen}, to see the photo as that small copy of it."""
    it, recipe = app.item(b.get("id")), None
    if isinstance(b.get("copy"), dict):
        o = convert.clean_options("phone", b["copy"])
        recipe = o["long"], o["sharpen"]
        safe.ask(app)                                # (only a copy is made by a script to be opened)
    app._settle()
    programs.before(app)
    _saved_again(app, it)
    if not late(app, b):
        app.sheet.rest()
    try:
        return _opened(app, app.compare.open(it, None if recipe else app.sheet.take(it.id), recipe))
    except im.Unsupported as e:
        raise Problem(str(e))
    except InterruptedError:
        raise Problem("err.overtaken", status=409)
    except Problem:
        raise
    except Exception as e:
        if recipe:
            raise Problem("err.copy", str(e)[:400])
        if not os.path.lexists(it.path):             # set aside, moved, its drive unplugged: nothing is wrong with it
            raise Problem("err.gone")
        raise Problem("err.read", f"{type(e).__name__}: {e}"[:400])


def _opened(app, p):
    return {**p.public(), "eyes": [t for t in app.settings["eyes"] if t["key"] == p.key]}


def call_bare(app, b):
    """The small copy that is open, without its sharpening: "hold" shows it."""
    try:
        app.compare.unsharpened(_photo(app, b))
    except InterruptedError:
        raise Problem("err.overtaken", status=409)
    except (RuntimeError, OSError) as e:
        raise Problem("err.copy", str(e)[:400])
    return {}


def call_want(app, b):
    d, e = convert.asked(b, fine=_is_tiff(app, b))
    safe.ask(app)
    if not work.there() and app._settle():           # its results are gone with the folder: opened again it is made anew
        raise Problem("work.lost", status=409)
    if programs.before(app):                         # the same: they were made with another copy of a program
        raise Problem("prog.moved", status=409)
    p = app.compare.photos.get(str(b.get("id")))
    if p:
        _saved_again(app, p.item, p.stat)
    v = b.get("view")
    if v:
        v = [float(x) for x in v[:4]] + [min(8, max(0, int(v[4])))]
    id_ = _photo(app, b)
    if late(app, b):                                 # it was left for the sheet a moment ago
        return app.compare.photos[id_].result(d, e).public()
    app.sheet.rest()
    return app.compare.want(id_, d, e, v, push.asked(b))


def call_blind(app, b):
    """Keeps the answers of one test beside the verdict, or forgets them.
    Nothing else in the program reads them."""
    d, e = convert.asked(b, fine=_is_tiff(app, b))
    p = app.compare.photos[_photo(app, b)]
    me = {"key": p.key, "d": d, "e": e, "how": push.asked(b)}
    rest = [t for t in app.settings["eyes"] if any(t[k] != v for k, v in me.items())]
    if b.get("forget") is not True:
        right = int(b["right"])
        if not 0 <= right <= ROUNDS:
            raise ValueError("right")
        rest = [{**me, "name": p.item.name, "right": right, "of": ROUNDS, "when": int(time.time())}] + rest
    app.settings["eyes"] = rest[:60]
    app.save_settings()
    return {"eyes": [t for t in app.settings["eyes"] if t["key"] == p.key]}


def call_region(app, b):
    d, e = convert.asked(b, fine=_is_tiff(app, b))
    return {"score": app.compare.region(_photo(app, b), d, e, [max(0, int(x)) for x in b["rect"][:4]])}


def call_hard(app, b):
    """Where the photo shows a loss first after the push that is on (places.py); [] when there is no such place."""
    how = push.asked(b)
    if not how:
        raise ValueError("how")
    if programs.before(app):
        raise Problem("prog.moved", status=409)
    try:
        return {"places": app.compare.hard_places(_photo(app, b), how)}
    except InterruptedError:                         # another photo was opened meanwhile
        raise Problem("err.overtaken", status=409)


def call_tiles(app, b):
    """Header of one byte per tile (0 none, 1 a part's, 2 the whole
    photo's), then the pixels of those there are, 24 bits each."""
    d, e = convert.asked(b, fine=_is_tiff(app, b)) if b.get("which") == "r" else (0, 7)
    want = [(int(x), int(y)) for x, y in b["tiles"][:256]]
    got = app.compare.tiles(_photo(app, b), "r" if b.get("which") == "r" else "o", d, e,
                            min(12, max(0, int(b["l"]))), want,
                            BARE if b.get("how") == BARE else push.asked(b))
    return bytes(k for k, _ in got) + b"".join(t for _, t in got if t)


def call_map(app, b):
    """The map of where the change shows: a byte per block, row by row."""
    d, e = convert.asked(b, fine=_is_tiff(app, b))
    return app.compare.map(_photo(app, b), d, e)


def call_estimate(app, b):
    d, e = convert.asked(b, fine="tiff" in (b.get("kinds") or ()) and b.get("copies") is not True and programs.fine())
    with app.est_cond:
        app.est_want = (d, e, tuple(b.get("kinds") or ()), b.get("copies") is True, None if b.get("scan") is None else convert.clean_distance(b["scan"], programs.fine()))
        app.est_cond.notify()
    return {}


def call_ahead(app, b):
    """Whether the other distances are worked out meanwhile, and why not;
    {do: "all", id}: once for this photo."""
    if b.get("do") == "all":
        app.compare.make_all(_photo(app, b))
    return app.compare.ahead()


CALLS = (Call("ahead", call_ahead), Call("open", call_open), Call("bare", call_bare), Call("want", call_want), Call("blind", call_blind),
         Call("hard", call_hard), Call("region", call_region), Call("tiles", call_tiles), Call("map", call_map), Call("estimate", call_estimate))
