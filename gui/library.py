"""The photos the user picked: what was found, header facts, thumbnails."""
import contextlib
import io
import os
import re
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import beside, imaging as im, paths, results, ways, work
from .calls import Call, Problem
from .engine import Probe, probe

THUMB = 360                                          # the small picture, for every screen
SIZES = 720, 1440, 2400                              # the larger ones Photos asks for (web/grid.js: the same)


class Item:
    __slots__ = ("id", "was", "path", "rel", "kind", "size", "date", "w", "h", "bits", "ok", "treat", "guess", "scan_d", "pages", "colour", "grey", "stored", "made", "_proven", "_thumb", "says", "named",
                 "touch", "doubt", "_lock")

    def __init__(self, id_, path, rel, size, date=0, was=""):
        """date: when it was saved, as Windows counts. was: the id of the same
        file before it was saved again (Collection.again)."""
        self.id, self.path, self.rel, self.size, self.date, self.was = id_, path, rel, size, date, was
        self.kind = im.kind_of(path)
        self.w = self.h = self.bits = 0
        self.ok, self.treat, self.stored = True, "", ""       # stored: of a JXL, "lossy", "lossless" or "" (not known, not sure)
        self.colour, self.grey = None, False         # colours.py
        self.pages = None                            # of a TIFF: the names of the JXLs it becomes (probe.py, kinds); []: can't be told; None: not asked yet
        self.guess, self.scan_d = False, None        # of a film scan: is it only guessed, and the distance the encoder gives it (probe.py, kinds)
        self.doubt = False                           # of a TIFF: does it name a program that is no scanner's, and no camera (probe.py, kinds)? It may be a scan that was saved again
        self.touch = ()                              # of a TIFF: the names of the settings that make another thing of it than the scripts' own would (probe.py, kinds)
        self.made, self._proven = None, False       # of a lossy JXL: its distance, when that is proven (probe.py, made); was it looked for?
        self.says = None                             # what it says of where it comes from: some of "copy", "jpeg", "png", "jxl" (results.py); None: not read yet
        self.named = None                            # of a TIFF that came back: the path of the JXL here that its mark names, "" none (probe.py, came_from); None: not asked yet
        self._thumb, self._lock = None, threading.Lock()

    @property
    def name(self):
        return os.path.basename(self.path)

    @property
    def copy(self):
        """Does it say itself that it is a copy the scripts made?"""
        return "copy" in (self.says or ())

    def public(self):
        return {"id": self.id, "was": self.was, "name": self.name, "folder": self.rel, "kind": self.kind,
                "size": self.size, "w": self.w, "h": self.h, "bits": self.bits,
                "ok": self.ok, "treat": self.treat, "guess": self.guess, "doubt": self.doubt, "scan_d": self.scan_d, "stored": self.stored, "made": self.made, "colour": self.colour, "grey": self.grey, "unread": self.unread}

    @property
    def unread(self):
        """Its header is good and its picture is not: found by its thumbnail."""
        return self._thumb == b""

    def read_facts(self):
        try:
            if self.kind == "tiff":
                f = im.tiff_facts(self.path)
                self.w, self.h, self.bits, self.ok, self.colour, self.grey = f["w"], f["h"], f["bits"], f["ok"], f["colour"], f["grey"]
                self.says = ("jxl",) if f["decoded"] else ()
                if f["orientation"] >= 5:
                    self.w, self.h = self.h, self.w
            elif self.kind in ("jpeg", "png"):
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = None
                with open(self.path, "rb") as f, Image.open(f) as i:
                    self.w, self.h = i.size
                    self.bits = 8
                    self.colour, self.grey = im.of_picture(f, i)
                    if i.format == "PNG":            # its header has the depth; 16-bit colours look like 8 to Pillow
                        f.seek(24)
                        self.bits = f.read(1)[0]
                        self.says = im.says_png(f)
                    if self.kind == "jpeg":
                        self.ok = i.mode in ("RGB", "L")
                        self.says = ("copy",) if im.says_copy(f) else ()
                        if i.getexif().get(274, 1) >= 5:
                            self.w, self.h = self.h, self.w
            elif self.kind == "jxl":
                f = im.jxl_facts(self.path)
                self.w, self.h, self.bits = f["w"], f["h"], f["bits"]
        except Exception:
            self.ok = False
            self.colour = "?"

    def thumb(self, then=0):
        """The small picture, quickly. then: the size that is wanted after it;
        made at once where the whole photo has to be read for this one too."""
        with self._lock:
            if self._thumb is None:
                try:
                    with work.using():
                        self._thumb, more = make_thumb(self.path, then)
                    if more:
                        _larger.keep((self.id, then), more)
                except Problem:                      # a chosen program is gone: that says nothing about the photo either
                    return b""
                except Exception:
                    # The folder for passing files went, or the photo itself (set aside, moved, its drive unplugged):
                    # that says nothing about the photo, and it may come back.
                    if not work.there() or not os.path.lexists(self.path):
                        return b""
                    self._thumb = b""
            return self._thumb

    def picture(self, size):
        """The same picture larger and better, `size` pixels at the most; b"" when it can't be made."""
        got = _larger.get((self.id, size))
        if got:
            return got
        with _few, self._lock:                       # a few at a time: each may hold a whole photo in memory
            got = _larger.get((self.id, size))
            if not got:
                try:
                    with work.using():
                        got = _jpeg(im.to_srgb16(_reduced(self.path, size)[0]), size, 88)
                except Exception:
                    return b""
                _larger.keep((self.id, size), got)
            return got


class _Larger:
    """The larger pictures made last, up to so many bytes; the others are made
    again when somebody looks there again."""

    def __init__(self, most):
        self.most, self.have, self.lock = most, OrderedDict(), threading.Lock()

    def get(self, key):
        with self.lock:
            if key in self.have:
                self.have.move_to_end(key)
            return self.have.get(key)

    def keep(self, key, data):
        with self.lock:
            self.have[key] = data
            self.have.move_to_end(key)
            total = sum(map(len, self.have.values()))
            while total > self.most and len(self.have) > 1:
                total -= len(self.have.popitem(last=False)[1])


_larger, _few = _Larger(200 << 20), threading.BoundedSemaphore(3)


def make_thumb(path, then=0):
    """(the small picture, the one of size `then` or b"")."""
    px, whole = _reduced(path, THUMB, then)
    s16 = im.to_srgb16(px)
    return _jpeg(s16, THUMB, 86), _jpeg(s16, then, 88) if whole and then > THUMB else b""


def _jpeg(s16, size, quality):
    from PIL import Image
    i = Image.fromarray((s16 >> 8).astype(np.uint8))
    i.thumbnail((size, size), Image.LANCZOS)
    b = io.BytesIO()
    i.save(b, "JPEG", quality=quality)
    return b.getvalue()


def _reduced(path, size, then=0):
    """(the photo with one and a half times `size` pixels or more, was all of it
    decoded?). Then it comes large enough for `then` too."""
    from PIL import Image
    k = im.kind_of(path)
    if k == "jpeg":
        from PIL import ImageOps
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(path) as i:
            icc = i.info.get("icc_profile")
            mode = "L" if i.mode == "L" else "RGB"       # a grey profile is for one channel
            i.draft(mode, (size * 2, size * 2))
            i = ImageOps.exif_transpose(i.convert(mode))
            i.thumbnail((size * 2, size * 2))
            return im.Pixels(np.array(i), icc), False
    px = _small_tiff(path, size) if k == "tiff" else None
    if px is not None:
        return px, False
    px = im.read_any(path, *tools(k))
    return im.Pixels(_shrunk(px.a, max(size, then)), px.icc, px.orientation), True


def _shrunk(a, size):
    """Smaller by a whole number, each pixel the mean of its square."""
    h, w = a.shape[:2]
    k = max(1, max(h, w) * 2 // (size * 3))
    k = min(k, h, w)
    if k == 1:
        return im._plain(np.array(a))
    out = np.empty((h // k, w // k) + ((min(a.shape[2], 3),) if a.ndim == 3 else ()), a.dtype.newbyteorder("="))

    def one(rows):
        y0, y1 = rows
        s = np.zeros((y1 - y0,) + out.shape[1:], np.uint32)
        part = np.asarray(a[y0 * k:y1 * k, :w // k * k] if a.ndim == 2 else a[y0 * k:y1 * k, :w // k * k, :3])
        for j in range(k):                           # k * k * 65535 fits in 32 bits up to k = 256
            for i in range(k):
                s += part[j::k, i::k]
        out[y0:y1] = (s + k * k // 2) // (k * k)
    list(im._pool.map(one, im._strips(h // k)))
    return im._plain(out)


def tools(kind=""):
    """djxl and cjxl. A TIFF and a JPEG are read without them, also when the
    copy that was chosen is gone."""
    if kind in ("tiff", "jpeg"):
        return "djxl", "cjxl"
    return paths.tool("djxl") or "djxl", paths.tool("cjxl") or "cjxl"


def _small_tiff(path, size):
    """The picture made smaller straight from an uncompressed file; None
    otherwise. The small one takes every n-th pixel, which is quickest."""
    import tifffile
    facts = im.tiff_facts(path)
    if not facts["ok"]:
        raise im.Unsupported("err.kind")
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        if int(p.compression) != 1 or int(p.planarconfig) != 1 or not p.is_memmappable \
                or int(p.photometric) == 0:
            return None
        m = np.memmap(path, dtype=t.byteorder + p.dtype.char, mode="r",
                      offset=p.dataoffsets[0], shape=p.shape)
        s = max(1, max(p.shape[:2]) // (THUMB * 3))
        a = np.array(m[::s, ::s]) if size == THUMB else _shrunk(m, size)
        del m
        tag = p.tags.get(34675)
        icc = bytes(tag.value) if tag is not None and tag.value else None
    return im.Pixels(im._plain(a), icc, facts["orientation"])


class Collection:
    """What one pick found. `root` is the folder the output keeps the shape of."""
    _n = 0

    def __init__(self, picked, on_change, on_words=lambda col, words: None, limit=20000, root="", on_found=lambda col: {}):
        Collection._n += 1
        self.id = f"c{Collection._n}"
        self.picked = [os.path.abspath(p) for p in picked]
        self.is_folder = len(self.picked) == 1 and os.path.isdir(self.picked[0])
        self.root = self.picked[0] if self.is_folder else root or os.path.dirname(self.picked[0])
        self._given = root
        self.items, self.by_id = [], {}
        self.other = self.aside = 0          # aside: folders of originals that were set aside, passed over
        self.kept = self.kept_jxl = 0        # files of tiff-workflow, and JXLs made of such: passed over (paths.py)
        self.linked = []                     # the folders the search went into, and the photos, that are links: modes 6 and 7 leave them out (where.py)
        self.passed, self.sent_in, self.sent = 0, [], {}      # folders the search did not go into; those where the scripts noted copies of originals, and {the copy: its photo} (beside.py)
        self.unread = 0
        self.done = self.scanned = False
        self._joined = 0                     # how often its JXLs had to be joined anew: regroup()
        self._settled = 0                    # how often the scripts' settings turned out to be others: settled()
        self._reading = 1                    # so many times the facts of some photos are being read
        self.limit = limit
        self.turn = 0                        # how often its list was made anew: again()
        self.tiffs = None                    # item id -> the TIFF it becomes; None: nobody asked yet
        self.tiffs_error, self._sorting, self._asker = "", False, None
        self._on_change, self._on_words, self._on_found = on_change, on_words, on_found
        self.made_in, self.results, self.near, self.told = {}, None, None, {}        # what may be made from another one of them, by where it lies (results.py)
        self._to_word, self._to_colour, self._to_prove, self.wording, self._worder, self._words = [], [], [], False, None, threading.Condition()      # what comes after the rest: _word
        self._stop = False
        self.pool = ThreadPoolExecutor(6, thread_name_prefix="facts")
        threading.Thread(target=self._scan, daemon=True).start()

    def stop(self):
        self._stop = True
        with self._words:
            self._words.notify_all()
        self.pool.shutdown(wait=False, cancel_futures=True)
        for p in (self._asker, self._worder):
            if p:
                p.close()

    def _add(self, path, rel, stat):
        if not im.kind_of(path):
            self.other += 1
            return
        it = Item(f"{self.id}-{len(self.items)}", path, rel, stat.st_size, stat.st_mtime_ns)
        self.items.append(it)
        self.by_id[it.id] = it

    def _rel(self, path):
        """The subfolder a single photo is shown in, below the folder that was given for all."""
        return ways.single_rel(path, self.root, self._given)

    def _scan(self):
        try:
            for p in self.picked:
                if os.path.isdir(p):
                    self._walk(p, ways.top_rel(p, self.is_folder))
                elif len(self.items) < self.limit:
                    self._add(p, self._rel(p), os.stat(p))
        except OSError:
            self.unread += 1
        self._find_made()                            # before anybody can press: what was made here is no photo to convert
        self.scanned = True
        self._on_change(self)
        try:
            list(self.pool.map(Item.read_facts, list(self.items)))
            self._on_change(self)
        except Exception:
            pass                        # a stopped scan
        self._treats(self.items)

    def _find_made(self):
        try:
            self.made_in = self._on_found(self)
        except Exception:                            # nobody can say: then all are photos
            self.made_in = {}
        self.sent = beside.named(self.sent_in)

    def made_again(self):
        """The export folders may have another name than was known (ways.py): what lies in them is looked at anew."""
        if self.scanned:
            self._find_made()
            self.results = None

    def _treats(self, items):
        """Which TIFFs are film scans, which JXLs hold a JPEG: the scripts say.
        Then all is known that is needed to convert; which JXLs are lossless
        takes longer, and comes after it."""
        look, dim = [], []
        try:
            if not self._kinds(items):
                return
            jxls = [i for i in items if i.kind == "jxl" and i.ok]
            for i in jxls:
                i.bits = 0                           # its header may say 16 of a photo of 8 bits (probe.py, depth)
            for n in range(0, len(jxls), 200):
                if self._stop:
                    return
                part = jxls[n:n + 200]
                r = probe.ask(op="jpegs", files=[i.path for i in part], was=[(i.size, i.date) for i in part])
                for i, k, how, more, (colour, grey), says in zip(part, r["kinds"], r["stored"], r["look"], r["colours"], r["says"]):
                    i.treat, i.stored, i.colour, i.grey, i.says = k, how, colour, grey, tuple(says)
                    if colour is None:
                        dim.append(i)
                    if more:
                        look.append(i)
            pairs = results.to_name(self, items)
            for n in range(0, len(pairs), 200):
                if self._stop:
                    return
                results.name(pairs[n:n + 200], probe.ask)
        except Exception:
            pass                        # a stopped scan; or the scripts are not there
        later = {i.id for i in dim}
        for i in items:
            if i.kind == "jxl" and i.ok and not i.treat:
                i.treat = "unread"
            if i.colour is None and i.id not in later:
                i.colour = "?"
        self._reading -= 1
        self.done = not self._reading
        self._on_change(self)
        self._after(self._to_word, look)
        self._after(self._to_colour, dim)
        for i in items:
            self.looked(i)                           # (its picture may have been quicker)

    def _kinds(self, items):
        """What the encoder takes these TIFFs for, and which files each becomes. False: this folder was
        left. Begun once more when the settings changed meanwhile (settled): an answer by the old ones is none."""
        tiffs, n, turn = [i for i in items if i.kind == "tiff" and i.ok], 0, self._settled
        while n < len(tiffs):
            if self._stop:
                return False
            part = tiffs[n:n + 50]
            r = probe.ask(op="kinds", files=[i.path for i in part])
            if turn != self._settled:
                turn, n = self._settled, 0
                continue
            for i, k, guess, names, touch, doubt in zip(part, r["kinds"], r["guess"], r["pages"], r.get("touch") or [()] * len(part), r.get("doubt") or [False] * len(part)):
                i.pages, i.touch, i.doubt = names, tuple(touch), doubt
                i.treat, i.guess, i.scan_d = k, guess, r["scan_distance"] if k == "scan" else None
            n += 50
        return True

    def settled(self):
        """The settings by which the encoder tells what a TIFF is are others (safe.py). All of them are read again,
        behind the page, for there may be thousands: until then nothing is known of them, as when the folder was opened."""
        self._settled += 1
        if self._stop or not self.scanned:           # (the first reading has not begun: it goes by the new ones)
            return
        items = list(self.items)
        for i in items:
            if i.kind == "tiff":
                i.treat, i.guess, i.scan_d, i.pages, i.touch, i.doubt = "", False, None, None, (), False
        self.done, self._reading = False, self._reading + 1

        def again():
            with contextlib.suppress(Exception):     # (as in _treats)
                if not self._kinds(items):
                    return
            self._reading -= 1
            self.done = not self._reading
            self._on_change(self)
        threading.Thread(target=again, daemon=True).start()

    def looked(self, i):
        """Its picture was made, so the file was just read whole and lies in
        memory: the moment to prove the distance of a lossy JXL, once. Never for a
        whole folder: the proof reads every byte."""
        if i.stored == "lossy" and i._thumb:
            with self._words:
                if not i._proven:
                    i._proven = True
                    self._after(self._to_prove, [i])

    def _after(self, line, items):
        with self._words:
            if not items or self._stop:
                return
            line += items
            self.wording = True
            if self._worder is None:
                self._worder = Probe("words")
                threading.Thread(target=self._word, args=(self._worder,), name="words", daemon=True).start()
            self._words.notify_all()

    def _word(self, asker):
        """What comes after the rest: the proofs of the photos somebody looks at
        first, then the second pass, for the JXLs whose header is not enough, and
        the names of profiles that lie packed in one. It asks a
        process of its own, so nobody waits behind it, and one that ends with
        the folder; what it finds is told in small pieces, not with all the news."""
        whole = False
        try:
            while True:
                with self._words:
                    if not self._to_prove and not self._to_word and not self._to_colour:
                        if whole:
                            self._tell_words(self.items)      # whole once more: a page that lost a piece has it now
                        whole = self.wording = False
                        self._words.wait_for(lambda: self._stop or self._to_prove or self._to_word or self._to_colour, 8)      # somebody may scroll on
                    if self._stop or not self._to_prove and not self._to_word and not self._to_colour:
                        self._worder, self.wording = None, False      # (under the lock: what comes from here on begins a new one)
                        break
                    i = self._to_prove.pop(0) if self._to_prove else None
                    line = self._to_word or self._to_colour
                    part = [] if i else line[:200]
                if i:
                    i.made = asker.ask(op="made", file=i.path, was=(i.size, i.date))["made"]
                    if i.made:
                        self._tell_words([i])
                    continue
                whole = True
                if line is self._to_colour:
                    r = asker.ask(op="colours", files=[i.path for i in part], was=[(i.size, i.date) for i in part], within=0.5)["colours"]
                    with self._words:
                        del self._to_colour[:len(r)]
                    for i, (i.colour, i.grey) in zip(part, r):
                        pass
                    self._tell_words(part[:len(r)])
                    continue
                r = asker.ask(op="words", files=[i.path for i in part], was=[(i.size, i.date) for i in part], within=0.5)["words"]
                with self._words:
                    del self._to_word[:len(r)]
                for i, (word, bits) in zip(part, r):
                    i.stored, i.bits = word, bits
                self._tell_words(part[:len(r)])
        except Exception:                                 # a folder that was left; or the scripts are not there: no words
            with self._words:
                self._to_word.clear(), self._to_prove.clear(), self._to_colour.clear()
                self._worder, self.wording = None, False
        finally:
            asker.close()

    def _tell_words(self, items):
        words = {i.id: [i.stored, i.bits, i.made, i.colour, i.grey] for i in items if i.stored or i.kind == "jxl" and i.colour is not None}
        if words and not self._stop:
            self._on_words(self, words)

    def again(self, items):
        """(how many of these were saved again, how many are gone) since they
        were found. A file that was saved again gets another id: nothing that was
        made or shown of the old one is taken for it. A folder that can't be read
        is a Problem and changes nothing: its drive may only be unplugged."""
        there, new, gone = {}, {}, set()
        for i in items:
            folder = os.path.dirname(i.path)
            if folder not in there:
                try:
                    with os.scandir(folder) as es:
                        there[folder] = {e.name.lower(): e for e in es}
                except OSError:
                    raise Problem("run.no_folder", folder, 409) from None
            e = there[folder].get(i.name.lower())
            try:
                s = e and e.stat()
                if s and (s.st_size, s.st_mtime_ns) != (i.size, i.date):
                    s = os.stat(i.path)              # a listing may lag behind the file itself
            except OSError:
                s = None
            if not s:
                gone.add(i.id)
            elif (s.st_size, s.st_mtime_ns) != (i.size, i.date):
                new[i.id] = s
        if not new and not gone:
            return 0, 0
        out, fresh = [], []
        for i in self.items:
            if i.id in new:
                i = Item(f"{self.id}-{len(self.by_id)}", i.path, i.rel, new[i.id].st_size, new[i.id].st_mtime_ns, i.id)
                self.by_id[i.id] = i                 # (the old id stays known: a run may still show it)
                fresh.append(i)
            if i.id not in gone:
                out.append(i)
        self.items, self.turn = out, self.turn + 1
        self._find_made()
        self.regroup()
        if fresh:
            self.done, self._reading = False, self._reading + 1
            threading.Thread(target=self._facts_of, args=(fresh,), daemon=True).start()
        self._on_change(self)
        return len(new), len(gone)

    def _facts_of(self, items):
        for i in items:
            i.read_facts()
        self._on_change(self)
        self._treats(items)

    def sort_tiffs(self):
        """Ask the decoder which JXLs become one TIFF. It reads every file's
        marks, so only when somebody wants TIFFs, and in the background."""
        if self.tiffs is None and not self._sorting and self.scanned:
            self._sorting = True
            threading.Thread(target=self._sort_tiffs, daemon=True).start()

    def regroup(self):
        """The settings by which JXLs are joined into one TIFF are others (safe.py): asked anew when somebody wants TIFFs."""
        self._joined += 1
        self.tiffs, self.tiffs_error, self._sorting = None, "", False

    def _sort_tiffs(self):
        out, turn, asker = {}, self._joined, Probe()
        self._asker = asker                  # its own: the comparison asks the other one
        try:
            folders = {}
            for i in self.items:
                if i.kind == "jxl" and i.ok:
                    folders.setdefault(os.path.dirname(i.path), []).append(i)
            for folder, items in folders.items():
                if self._stop:
                    return
                mine = {os.path.normcase(i.path): i for i in items}
                more = [] if self.is_folder else _other_pages(folder, items)
                for g in asker.ask(op="groups", files=[i.path for i in items] + more)["groups"]:
                    here = [mine[k] for k in map(os.path.normcase, g["files"]) if k in mine]
                    for i in here:
                        out[i.id] = dict(g, main=here[0].id)
        except Exception as e:
            if turn == self._joined:
                self.tiffs_error = f"{type(e).__name__}: {e}"[:300]
        finally:
            asker.close()
        if turn != self._joined:             # joined by settings that are no more: who asks next begins anew
            return
        self.tiffs = out
        self._on_change(self)

    def _walk(self, folder, rel, below=""):
        """rel: where its photos are shown; below: the folder below the one that was picked."""
        if self._stop or len(self.items) >= self.limit:
            return
        if paths.is_aside(folder) or (folder in self.picked or os.path.isjunction(folder)) and paths.in_aside(os.path.realpath(folder)):
            self.aside += 1
            return
        try:
            es = sorted(os.scandir(folder), key=lambda e: e.name.lower())
        except OSError:
            self.unread += 1
            return
        if any(e.name == beside.NOTED for e in es) and folder not in self.sent_in:
            self.sent_in.append(folder)
        for e in es:
            try:
                if e.stat(follow_symlinks=False).st_reparse_tag & 0x20000000:
                    self.linked.append(e.path)
                if e.is_dir(follow_symlinks=False):
                    if not e.name.startswith((".", "$")) and not work.is_ours(e.path):      # (its own passing files are nobody's photos)
                        self._walk(e.path, os.path.join(rel, e.name), os.path.join(below, e.name))
                    else:
                        self.passed += 1
                elif (kind := im.kind_of(e.name)) in ("tiff", "jxl") and paths.of_tiff_workflow(e.name, below):
                    self.kept += kind == "tiff"
                    self.kept_jxl += kind == "jxl"
                elif not e.name.startswith("._"):
                    self._add(e.path, rel, e.stat())
            except OSError:
                self.unread += 1

    def public(self, with_items=True):
        kinds = {}
        for i in self.items:
            k = kinds.setdefault(i.kind, {"n": 0, "size": 0, "scan": 0, "eight": 0, "jpeg": 0, "bad": 0})
            k["n"] += 1
            k["size"] += i.size
            k["scan"] += i.treat == "scan"
            k["eight"] += i.treat == "8bit"
            k["jpeg"] += i.treat == "jpeg"
            k["bad"] += not i.ok
        r = {"id": self.id, "turn": self.turn, "label": os.path.basename(self.root) or self.root, "root": self.root,
             "is_folder": self.is_folder, "kinds": kinds, "other": self.other, "aside": self.aside, "kept": self.kept, "kept_jxl": self.kept_jxl,
             "unread": self.unread, "folders": len({i.rel for i in self.items}),
             "scanned": self.scanned, "done": self.done, "capped": len(self.items) >= self.limit}
        if with_items:
            made = self.told = results.of(self)
            r["items"] = [{**i.public(), "from": made[i.id]} if i.id in made else i.public() for i in self.items]
        return r


class Listing(Collection):
    """The photos of a folder by their names alone: nothing is read, nobody is told."""

    def __init__(self, folder):
        Collection._n += 1
        self.id, self.root, self.picked, self.is_folder, self._given = f"c{Collection._n}", os.path.abspath(folder), [os.path.abspath(folder)], True, ""
        self.items, self.by_id, self.other, self.aside, self.unread, self.limit, self.turn = [], {}, 0, 0, 0, 1 << 30, 0
        self.passed, self.sent_in, self.sent, self.kept, self.kept_jxl, self.linked = 0, [], {}, 0, 0, []
        self.made_in, self.results, self.near, self.told, self.done, self.scanned, self._stop = {}, None, None, {}, True, True, False
        self._walk(self.root, "")


def _other_pages(folder, items):
    """JXLs beside the picked ones that are named like pages of the same scan
    (scan.jxl, scan_page1.jxl, ...). Whether they are, their marks say."""
    page = re.compile(r"(_page\d+)?(_thumbnail)?\.jxl$", re.I)
    stems = {page.sub("", i.name).lower() for i in items}
    have = {i.name.lower() for i in items}
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return [os.path.join(folder, n) for n in names
            if n.lower().endswith(".jxl") and n.lower() not in have and page.sub("", n).lower() in stems]


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_pick(app, b):
    title = str(b.get("title") or "")[:120]
    if b.get("kind") == "folder":
        p = app.shell.pick_folder(title)
        got = [p] if p else []
    else:
        got = app.shell.pick_files(title)
    return app.open_paths(got) if got else {"cancelled": True}


def call_drop(app, b):
    got = app.shell.dropped([str(n) for n in b.get("names", [])][:2000])
    if not got:
        raise Problem("err.drop")
    return app.open_paths(got)


def call_recent(app, b):
    r = app.settings["recent"]
    n = int(b.get("n", -1))
    if not 0 <= n < len(r):
        raise Problem("err.gone")
    if not os.path.isdir(r[n]):
        del r[n]
        app.save_settings()
        raise Problem("err.gone")
    return app.open_paths([r[n]])


def call_what(app, b):
    """What a JXL says about how it was made; the scripts read it."""
    it = app.item(b.get("id"))
    if it.kind != "jxl":
        raise Problem("err.kind")                    # the others have nothing to tell
    try:
        r = probe.ask(op="what", file=it.path)
    except (RuntimeError, OSError, ValueError) as e:
        raise Problem("err.marks", str(e)[:300])
    return {"kind": "jxl", **r}


CALLS = (Call("pick", call_pick), Call("drop", call_drop), Call("recent", call_recent),      # (other photos during a run: App.open_paths)
         Call("what", call_what))
