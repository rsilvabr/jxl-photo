"""A conversion: what it will do, said before it starts, and the run itself.

Each photo is one job of a script in serve mode; a few of those processes work
side by side. A file that is already there is never written over: the plan
names it, and right before each photo it is asked again. "Can't tell" is an answer
of its own, and nothing is made then: the scripts replace what is older by themselves.

A TIFF of several pages becomes several JXLs. It is there only when all of them
are. When some are missing (a kill between two pages), the encoder is told to add
them, but only beside JXLs that say they were made from this very TIFF and are not
older than it (probe.py: pages); else the photo is named and left alone.
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import uuid
from pathlib import Path

from . import begun, beside, clock, colours, engine, faulty, fits, imaging as im, jxl_places, memory, options, origin, pace, paths, profiles, programs, results, safe, tagging, ways, work
from .calls import Call, Place, Problem

# Two borders, and they are not one. MASTERS: up to this distance the window calls the JXL of a TIFF a master, one that is
# kept to edit and to copy from; above it, a copy (web/core.js has it too). FREES: up to this one it may stand for its
# TIFF where that goes: the scripts' MASTER_MAX_DISTANCE, and Free up space (aside.py: MASTER). 0.1 is also what is
# recommended, and up to it 8-bit TIFFs stay without loss: none of that moves with the word.
MASTERS, FREES = 0.3, 0.1

FOLDERS = {"masters": "JXL masters", "srgb": "sRGB copies", "phone": "Smaller copies", "light": "Lighter JXL", "tiff": "TIFFs",
           "pack": "JPEGs as JXL", "jpeg": "JPEGs"}
# These bring a file back. They get a folder of their own, wherever the user points.
BACK = {"tiff": ".tif", "jpeg": ".jpg"}
OTHER_NAME = {".tif": ".tiff", ".jpg": ".jpeg"}

DEFAULTS = {
    "masters": {"d": 0.1, "e": 7, "verify": True, "scan": None, "beside": False},      # scan: the distance of film scans, None: as the scripts' settings have it (0); beside: beside.py
    "srgb": {"format": "jpeg", "quality": 92, "d": 0.5, "e": 7, "long": 0, "sharpen": "none", "bits": 8, "turned": ""},      # bits: of a PNG; sharpen: engine.py, sharpening; turned: of a JPEG, "": as the scripts' settings have it
    "phone": {"format": "jxl", "quality": 85, "d": 1.0, "e": 7, "long": 3072, "sharpen": "screen", "icc": "srgb", "bits": 8, "turned": ""},
    "light": {"format": "jxl", "quality": 85, "d": 1.0, "e": 7, "long": 0, "sharpen": "none", "icc": "own", "bits": 8, "turned": ""},      # the page of the smaller copies with another recipe
    "pack": {"e": 7, "verify": True, "beside": False},
    "tiff": {"bits": 0, "pack": "", "preview": ""},  # 0: the master's own depth; "": packed, and with a small preview or not, as the scripts' settings have it
    "jpeg": {},
}


APPEARED = "a file appeared at the output path"      # the scripts' words for it (jxl_photo_common.py)
MAX_D = 25.0                        # cjxl's own end, and the scripts'
LONG = 320, 20000                   # the sizes a copy can be asked for


def lanes_default(room=int):
    """room: what of the free memory may be used (pace.py)."""
    from .compare import free_memory
    return max(1, min(8, (os.cpu_count() or 2) // 4, int(room(free_memory()) // (4 << 30))))


def lanes_most():
    """The end of the number: as the scripts' own default for their workers, or as Settings says."""
    return pace.most()


def lanes_that_fit(plan, n):
    """n, or fewer when the memory that is free now would never hold n photos of this plan at
    once. plan.fits: which of them it holds together (fits.py); None: nobody asks."""
    how, o, holds = pace.asks(), plan.opts, None
    if how is None or n < 2 and len(plan.todo) < 2:      # (one at a time for want of memory can become more: pace.py: again)
        plan.fits = None
        return n
    lossy = o.get("format", "jxl") == "jxl" and "d" in o
    try:
        rule = engine.probe.ask(op="lanes", task=plan.task, d=o["d"] if lossy else 1.0, e=o["e"] if "e" in o else 7, **how)
        photos = {}
        for i, _, _ in plan.todo:
            kind, doors = done_with(plan, i)
            photos[i.id] = i.w * i.h, copied(o, i), kind, len(doors)
        holds = fits.Fits(rule, photos, pace.cores(), getattr(plan, "held", None) or (0, 0))      # (held: asked again while it runs)
    except (RuntimeError, OSError, ValueError, KeyError):
        pass                                         # not to be told: as the scripts do then
    plan.fits = holds                                # (at one stroke: photos may be at work)
    return holds.most(n) if holds else n


def copied(o, it):
    """The pixels of what is made of this photo."""
    long = o.get("long") or 0
    return int(it.w * it.h * (min(1.0, long / max(it.w, it.h, 1)) ** 2 if long else 1))


def done_with(plan, it):
    """(the kind of work this photo is (clock.py: TOOK), the scripts that do it, each with its options)."""
    t, o = plan.task, plan.opts
    doors = tuple((s, *how) for s, how in steps(t, o, it))
    if it.id in plan.prove:                          # its JXL is there: it is only taken out and compared
        return "unpack", ((engine.TRANSCODER, *engine.jpeg_back_opts()),)
    if t in BACK:
        return ("tiff" if t == "tiff" else "unpack"), doors
    if t in ("masters", "pack") or straight(t, o, it):
        if it.kind == "jpeg" and t in ("masters", "pack"):
            return "pack", doors
        d = o["d"]
        if t in ("masters", "pack") and it.kind != "tiff":
            d = 0
        elif it.treat == "scan" and plan.scan_d(it) is not None:
            d = plan.scan_d(it)
        elif it.treat == "8bit" and d <= 0.1:        # (as the encoder keeps them)
            d = 0
        return "lossy" if d else "lossless8" if it.bits == 8 else "scan" if it.treat == "scan" else "lossless", doors
    return f"{it.kind} {o['format']}", doors


def work_of(plan, it):
    kind, doors = done_with(plan, it)
    mp = (it.w * it.h or it.size / 4) / 1e6
    return clock.work(kind, mp, (copied(plan.opts, it) or it.size / 4) / 1e6, it.size / 1e6, it.grey, plan.opts.get("e", 7), doors, plan.opts.get("d", 0))


# About how much a photo at work needs beside its result, in bytes a pixel: a
# copy is made from a lossless JXL and the pixels of that.
PASSING = {"srgb": 12, "phone": 12, "light": 12, "masters": 8, "tiff": 8}


def passing(plan, n=0):
    """Room the passing files of a run take at once, at most: those of the
    largest photos, as many as are made side by side."""
    of = lambda i: i.w * i.h * PASSING[plan.task] if plan.task in PASSING and i.w else i.size * 3
    return int(sum(sorted((of(i) for i, _, _ in plan.todo), reverse=True)[:n or plan.opts["lanes"]])) + (200 << 20 if plan.todo else 0)


def lanes_with_room(plan, n, tmp):
    """(n, or fewer when their passing files would not fit on their drive now; that drive).
    What this run has there already counts as free to it. tmp: its folder."""
    free = work.free(tmp)
    if free:                                         # (0: nobody can say)
        free += work.size(tmp) + work.size(paths.cache_dir() / "tmp")
        while n > 1 and passing(plan, n) > free:
            n -= 1
    return n, work.drive(tmp)


ONLY_PAGES = re.compile(r"pages missing lost \([^;]*\)")      # the decoder's reason when a page less is in the TIFF than was recorded, and nothing else of the picture is out
NO_ROOM = re.compile(r"space left|disk (is )?full|no space|not enough space|Errno 28", re.I)


def clean_options(task, o):
    """The page's options, checked: only known names, only sane values."""
    r = dict(DEFAULTS[task])
    for k in r:
        if o and k in o:
            r[k] = o[k]
    if "d" in r:
        r["d"] = clean_distance(r["d"], fine=task == "masters" and programs.fine())
    if "e" in r:
        r["e"] = min(9, max(1, int(r["e"])))
    for k in ("verify", "beside"):
        if k in r:
            r[k] = bool(r[k])
    if r.get("scan") is not None:
        r["scan"] = clean_distance(r["scan"], fine=programs.fine())
    if task == "tiff":
        r["bits"] = r["bits"] if r["bits"] in (8, 16) else 0
        r["pack"] = r["pack"] if r["pack"] in ("zip", "lzw", "none") else ""
        r["preview"] = "no" if r["preview"] == "no" else ""      # (the scripts have no word for "yes": where the menu says no, only the menu changes it)
    if "format" in r:
        r["quality"] = min(100, max(40, int(r["quality"])))
        r["long"] = 0 if not int(r["long"] or 0) else min(LONG[1], max(LONG[0], int(r["long"])))
        r["sharpen"] = engine.sharpening(r["sharpen"])
        r["format"] = r["format"] if r["format"] in ("jxl", "png") else "jpeg"
        r["bits"] = 16 if r["bits"] == 16 else 8
        r["turned"] = r["turned"] if r["format"] == "jpeg" and r["turned"] in ("original", "upright") else ""      # (a PNG is always upright)
    if "icc" in r:                                   # (a JPEG in a wide space looks dull in most programs: only where one names the space)
        r["icc"] = r["icc"] if r["icc"] == "adobe" or profiles.is_file(r["icc"]) or r["icc"] == "own" and r["format"] != "jpeg" else "srgb"
    r["lanes"] = min(lanes_most(), max(1, int((o or {}).get("lanes") or lanes_default())))
    return r


def clean_distance(d, fine=False):
    """0, or from 0.05 (the least a lossy JXL can be asked for) to 25. fine: a
    master of a TIFF, by a libjxl that goes down to 0.01 (programs.py). A small
    distance never becomes 0: "without loss" is another wish. The page does the
    same (core.js cleanDistance; tests/test_gui_page.py)."""
    d = round(float(d), 2)
    return 0.0 if d < 0.01 else min(MAX_D, max(0.01 if fine else 0.05, d))


def straight(task, o, it):
    """Is this photo made in one step, as a master is, only at another distance: its own
    colours, its whole size, not sharpened? Everything else goes through a JXL without
    loss in the passing folder."""
    return task in ways.COPIES and it.kind != "jxl" and o["format"] == "jxl" and o.get("icc") == "own" and not o["long"] and o["sharpen"] == "none"


def space(o):
    """The colours of a copy, in the words of the scripts: sRGB, AdobeRGB, a file, or None: its own."""
    icc = o.get("icc", "srgb")
    return None if icc == "own" else {"srgb": "sRGB", "adobe": "AdobeRGB"}.get(icc) or profiles.path(icc)


def carried(app, p):
    """Would a routine make the same as this conversion? It has the distance of the photos, and
    film scans as the scripts' settings have them; it copies no original (make.py: _recipe)."""
    return not p.opts.get("beside") and p.opts.get("scan") in (None, (app.about or {}).get("scan_distance"))


def shrinks(o, it):
    """Does this copy get smaller in pixels? Then the loss it has already is no reason to
    leave it alone."""
    return bool(o.get("long") and max(it.w, it.h) > o["long"])


def lighter(o, it):
    """What the recompressor is told for a copy as JXL (engine.py: recompress_opts)."""
    return {"d": o["d"], "e": o["e"], "icc": space(o), "long_side": o["long"], "sharpen": o["sharpen"], "shrinks": shrinks(o, it)}


def steps(task, o, it, every=False):
    """[(script, its options)]: what makes the file of this photo, one step or two: a copy is
    made from a JXL, and a photo that is none becomes a lossless one first, in the passing
    folder. The run takes them from here, and so does "Show the command" (command.py).
    every: also the small pages of a scan that the encoder would leave out (probe.py: pages)."""
    enc, tra = engine.ENCODER, engine.TRANSCODER
    if task == "tiff":
        return [(engine.DECODER, engine.decoder_opts(o["bits"], o["pack"], o["preview"]))]
    if task == "jpeg":
        return [(tra, engine.jpeg_back_opts())]
    if task in ("masters", "pack"):
        return [(enc, engine.encoder_opts(o["d"], o["e"], verify=o["verify"], every_page=every, scans=o["scan"])) if it.kind == "tiff" else
                (tra, engine.jpeg_master_opts(o["e"]) if it.kind == "jpeg" else engine.pixels_to_jxl_opts(0, o["e"]))]
    if straight(task, o, it):
        return [(enc, engine.encoder_opts(o["d"], o["e"], every_page=every)) if it.kind == "tiff" else (tra, engine.pixels_to_jxl_opts(o["d"], o["e"]))]
    first = {"tiff": (enc, engine.passing_opts()), "jpeg": (tra, engine.jpeg_master_opts(3)), "png": (tra, engine.pixels_to_jxl_opts(0, 1))}
    last = (engine.RECOMPRESSOR, engine.recompress_opts(**lighter(o, it))) if o["format"] == "jxl" else \
        (tra, engine.copy_opts(o["quality"], o["long"], o["sharpen"], o["bits"] if o["format"] == "png" else 0, space(o), o["turned"]))
    return ([] if it.kind == "jxl" else [first[it.kind]]) + [last]


def default_out(col, task):
    """A new folder beside the photos' own one."""
    root = Path(col.root)
    if root.parent == root:
        return str(root / FOLDERS[task])
    return str(root.parent / f"{root.name} - {FOLDERS[task]}")


def own_folder(col, task, picked):
    """The folder a conversion writes to, for a place the user chose. What
    comes back always gets one of its own there: a chosen folder may hold
    anything, the originals too."""
    if task not in BACK:
        return picked
    return os.path.join(picked, os.path.basename(default_out(col, task)))


def rank(it):
    """Which of several photos of one name in one folder is made: the one that
    holds most. A JXL that is not looked into yet may be a packed JPEG."""
    return {"tiff": 0, "png": 2, "jpeg": 4}.get(it.kind, 1 if it.treat == "pixels" else 3)


def there(path):
    """True, False, or None: it can't be told (no right to look, the disk went)."""
    try:
        os.lstat(path)
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return None


def long_names():
    """Does this Windows let programs use paths of more than 260 characters?"""
    try:
        import ctypes
        return bool(ctypes.WinDLL("ntdll").RtlAreLongPathsEnabled())
    except (AttributeError, OSError):
        return False


def too_long(folder, name):
    """The scripts write NAME under a longer one first: 32 digits, a line, ".tmp"."""
    units = lambda s: len(s.encode("utf-16-le", "surrogatepass")) // 2
    return (units(folder) > 247 or units(folder) + 1 + units(name) + 37 > 259) and not long_names()


def name_too_long(task, kind, name):
    """The same of the name alone, which may have 255 on any Windows. For a master of a
    TIFF or a PNG ExifTool adds "_exiftool_tmp" to that once more."""
    more = 50 if task == "masters" and kind != "jpeg" else 37
    return len(name.encode("utf-16-le", "surrogatepass")) // 2 + more > 255


def writable(folder):
    """"" or why no file can be made there, asked with one that goes by itself."""
    f = os.path.join(folder, f"{uuid.uuid4().hex}_jxl-photo.tmp")
    try:
        os.close(os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_TEMPORARY", 0)))
        return ""
    except OSError as e:
        return "fail.space" if e.errno == 28 else "fail.no_write"


_asked, _pen = {}, threading.Lock()                  # {(a TIFF, its size and date, a folder, what of it is there): the answer}


def ask_pages(items, prove=False):
    """Of [(photo, folder)] how the pages of each TIFF stand there (probe.py: pages),
    in the same order. No answer is one too. prove: right before one is begun."""
    def key(it, folder):
        seen, now = [], stamp(it.path)               # (as it is now: it may have been saved again since it was opened here)
        for n in it.pages or ():
            try:
                x = os.stat(os.path.join(folder, n))
                seen.append((n, x.st_size, x.st_mtime_ns))
            except OSError:
                pass
        return it.path, now, folder, tuple(seen), prove, drives
    drives = _drives()
    keys = [key(it, f) for it, f in items]
    new = [i for i, k in enumerate(keys) if k not in _asked]
    for n in range(0, len(new), 200):
        part = new[n:n + 200]
        try:
            r = engine.probe.ask(op="pages", prove=prove, files=[[items[i][0].path, items[i][1]] for i in part])["pages"]
        except (RuntimeError, OSError, ValueError, KeyError):
            r = [None] * len(part)
        with _pen:
            _asked.update({keys[i]: a for i, a in zip(part, r) if a and a["state"] != "unread"})
    return [_asked.get(k) or {"state": "unread", "names": list(it.pages or ()), "missing": [], "lack": [], "all": False} for k, (it, _) in zip(keys, items)]


def ask_there(pairs):
    """Of [(JXL that is there, its size and date, the photo's path, size and date of the
    checksums.md5 beside it)]: whose it is (probe.py: there), in the same order."""
    drives = _drives()
    pairs = [(*k, drives) for k in pairs]
    new, got = [k for k in dict.fromkeys(pairs) if k not in _asked], {}
    for n in range(0, len(new), 500):
        part = new[n:n + 500]
        try:
            said = engine.probe.ask(op="there", files=[[k[0], k[2]] for k in part])["there"]
        except (RuntimeError, OSError, ValueError, KeyError):
            continue
        got.update(zip(part, said))
        with _pen:
            _asked.update({k: x for k, x in zip(part, said) if x[0] != "unread"})
    return [_asked.get(k) or got.get(k) or ["unread", False] for k in pairs]


def ask_left(pairs):
    """Of [(photo, the JXL of its name)]: the photos that came to the place of an original which was set aside, or deleted
    for good since (probe.py: left). Asked only where there is such a folder above them, or a copy of a journal."""
    above = {str(d) for f in {os.path.dirname(p) for p, _ in pairs} for d in (Path(f), *Path(f).parents)}
    if not pairs or not (any(paths.aside_dir().glob("receipt-*.jsonl")) or any(os.path.lexists(os.path.join(d, paths.ASIDE)) for d in above)):
        return set()
    try:
        return set(engine.probe.ask(op="left", files=[list(x) for x in pairs])["left"])
    except (RuntimeError, OSError, ValueError, KeyError):
        return set()


def forget(files, below=()):
    """These JXLs got another note, and may have the size and date they had (renamed.py): nothing that was read of them holds.
    below: the same of all that lies in these folders (event_name.py)."""
    norm = lambda f: os.path.normcase(os.path.abspath(f))
    files, tops = {norm(f) for f in files}, tuple(norm(f).rstrip("\\") + "\\" for f in below)
    where = files | {os.path.dirname(f) for f in files}
    with _pen:
        for k in [k for k in _asked if any(isinstance(x, str) and os.path.isabs(x) and (norm(x) in where or (norm(x) + "\\").startswith(tops)) for x in k)]:
            del _asked[k]
    from .whose import forget as whose_forget

    whose_forget(files, below)


class Sums:
    """What only the bytes can tell: (JXL, its size and date, photo, its size and date): was it
    made of this photo (probe.py: ours, same)? And ("back", TIFF, its size and date, JXL, ((page,
    its size and date), ...)): is the TIFF still as it came back from this JXL (probe.py:
    came_back)? ("out", JPEG, .., JXL, ..): is it the very JPEG that was packed ("none": nothing
    says it; probe.py: packed)? ("taken", a file, .., the photo it would be of, ..): was its
    picture taken at another moment (probe.py: others)? Most are read whole for it, so that goes on behind the page, one after the
    other, by a process of its own; tell: something is known now. It reads for the last plan
    the page asked for (work) and ends with it: another card, a run, other photos."""
    OWN = "back", "out", "taken"                     # the names of the keys that have one
    dumb, backs = {}, 0                              # dumb: no answer came, though nobody ended the reading: a "no" ("?" of a moment) as long as these photos are open. backs: so many answers about TIFFs came (results.py: of)

    def __init__(self, tell):
        self.tell, self.want, self.cond, self.probe, self.over = tell, {}, threading.Condition(), None, False
        self.missed = self.ready = 0                 # the last plan that came too late to be read for, and the last one that was the page's own to its end
        self.turn = 1

    def work(self):
        """A plan begins: its number, for of() and done()."""
        with self.cond:
            self.turn += 1
            return self.turn

    @staticmethod
    def known(k):
        return _asked.get(k if k[0] in Sums.OWN else ("sum", *k), Sums.dumb.get(k))

    @staticmethod
    def ask(probe, keys):
        """Reads these, all of one kind: those of them without an answer that holds."""
        k, own, bad = keys[0], keys[0][0] if keys[0][0] in Sums.OWN else "", []
        try:
            if own == "taken":
                said = probe.ask(op="others", files=[[x[3], x[1]] for x in keys])["others"]
            else:
                said = [probe.ask(op="came_back", tiff=k[1], jxl=k[3], pages=[f for f, _ in k[4]])["same"] if own == "back" else
                        probe.ask(op="packed", jpeg=k[1], jxl=k[3])["same"] if own else probe.ask(op="same", jxl=k[0], photo=k[2])["same"]]
        except (RuntimeError, OSError, ValueError, KeyError):
            return keys                              # no answer, which is no "no"
        for k, x in zip(keys, said):
            files = (k[1:3], *k[4]) if own == "back" else (k[1:3], k[3:]) if own else (k[:2], k[2:])
            if any(stamp(f) != s for f, s in files):
                bad.append(k)
                continue
            with _pen:
                _asked[k if own else ("sum", *k)] = x
                Sums.backs += bool(own)
        return bad

    def of(self, keys, turn, wait=3):
        """Of each: True, False, or None: not
        known yet. A plan that is not the last one any more (0: a proposal) has nothing read for it."""
        with self.cond:
            if turn == self.turn and not self.over:
                self.want = {k: 1 for k in dict.fromkeys(keys) if self.known(k) is None}
                if self.want and self.probe is None:
                    self.probe = engine.Probe()
                    threading.Thread(target=self._go, args=(self.probe,), daemon=True, name="same bytes").start()
                self.cond.wait_for(lambda: self.over or turn != self.turn or not any(k in self.want for k in keys), wait)      # a few are answered at once
            return [self.known(k) for k in keys]

    def _go(self, probe):
        told = time.monotonic()
        while True:
            with self.cond:
                k = next(iter(self.want), None)
                if k is None or self.over or probe is not self.probe:
                    if probe is self.probe:
                        self.probe = None
                    break
                some = [k] if k[0] != "taken" else [x for x in self.want if x[0] == "taken"][:200]      # (these need only their beginnings read)
            bad = self.ask(probe, some)
            with self.cond:
                if probe is not self.probe:          # it was ended in the middle: what is wanted by now is not its business
                    break
                for k in bad:
                    self.dumb[k] = "?" if k[0] == "taken" else False
                    Sums.backs += 1
                had = [self.want.pop(k, None) for k in some]
                last = any(had) and not self.want
                self.cond.notify_all()
            if last or time.monotonic() - told > 3:
                told = time.monotonic()
                self.tell()
        probe.close()

    def done(self, turn, comparing):
        """The plan of this number is made, and so many of its photos are still being compared.
        Two can overtake each other on the way here: when the page shows one that nobody reads
        for, and no other is on its way or being read for, it is told once to ask anew."""
        with self.cond:
            if turn == self.turn:
                self.ready = turn
                if not comparing:
                    self._stop()
            elif comparing:
                self.missed = turn
            lost = self.missed and self.ready == self.turn and self.probe is None
            if lost or self.probe:
                self.missed = 0
        if lost:
            self.tell()

    def _stop(self):
        self.want, p, self.probe = {}, self.probe, None
        self.cond.notify_all()
        if p:
            p.end()

    def rest(self, over=False):
        """Other photos are open now, a run begins, or the window goes."""
        with self.cond:
            self.turn, self.over = self.turn + 1, over
            self.dumb.clear()
            with _pen:
                for k in [k for k, x in _asked.items() if x == "none"]:      # (a line may be written about it by then)
                    del _asked[k]
            Sums.backs += 1
            self._stop()


def _drives():
    """Which drive letters there are now: another one may bring the photo a JXL names."""
    try:
        import ctypes
        return ctypes.WinDLL("kernel32").GetLogicalDrives()
    except (AttributeError, OSError):
        return 0


def ask_distances(files):
    """{(JXL, its size and date): the distance its notes name, 0 without loss}, of those
    that say one (probe.py: distances). For a few seconds at the most: then the page says
    nothing of the others."""
    new, end = [k for k in dict.fromkeys(files) if ("d", *k) not in _asked], time.monotonic() + 3
    for n in range(0, len(new), 100):
        part = new[n:n + 100]
        if time.monotonic() > end:
            break
        try:
            said = engine.probe.ask(op="distances", files=[f for f, _ in part], was=[list(s) for _, s in part], prove=False, within=0)["distances"]
        except (RuntimeError, OSError, ValueError, KeyError):
            break
        with _pen:
            _asked.update({("d", *k): d for k, (d, _) in zip(part, said)})
    return {k: _asked.get(("d", *k)) for k in files}


def stamp(path):
    """The size and date of a file now; None when it is not there, or can't be looked at."""
    try:
        s = os.stat(path)
        return s.st_size, s.st_mtime_ns
    except (OSError, ValueError):
        return None


PAGES = {"old": "why.page_old", "other": "why.page_other", "set": "why.page_set", "jpeg": "why.there_jpeg", "damaged": "why.there_damaged", "unread": "why.pages_unread"}
OLD = "why.older", "why.differs"                      # there under that name, and not this photo as it is now
SUSPECT = 16 << 30                                   # and so many bytes of photos whose date speaks against them: a date alone is no new version
CHEAP = 1 << 30                                      # so many bytes of JPEGs that are there already are read for their sums, before a plan is said
FEW = 3                                              # so many moved photos are named one by one; more are one line
# The JXL that has the name already is no JXL of this photo: named, never passed over as done.
WHOSE = {"jpeg": "why.there_jpeg", "other": "why.there_other", "none": "why.there_other", "damaged": "why.there_damaged", "unread": "why.pages_unread"}


class Plan:
    """tiffs: the collection's answer to "which JXLs become one TIFF"; None
    while it is not known yet. source: the folder the photos came from. more: the
    pages of some TIFFs are still being counted. way: None (a new folder beside, with
    the folders of the photos in it) or one of the modes (ways.py), with places, the
    scripts' answer to it: which photo goes into which folder, and why some do not."""

    def __init__(self, items, task, opts, out, tiffs=None, source="", more=False, way=None, places=None, tops=(), sums=None, turn=0):
        self.items, self.task, self.opts, self.out = items, task, clean_options(task, opts), out
        self.source = source
        self.whole = False                               # was this folder opened as a whole? (make.py: offer)
        self.menu, self.set = [], None                   # what the menu has set and counts here (options.py: of_plan); the sum of all it has set, as this plan was made by it (standing)
        self.opened = True                               # were folders opened, and not single photos picked? (ways.py: tree)
        self.made = None                                 # what was left out because it was made from another photo here (results.py: names)
        self.keep = False                                # and would a routine for this folder take some of it? (results.py: a_routine_takes)
        self.comparing = 0                               # so many photos are still being compared with the JXL that is there (Sums)
        self.checking = 0                                # so many photos whose name is taken there are being looked at: is it they? (_held)
        self.old = []                                    # [(photo, one of OLD)]
        self.proving = 0                                 # so many TIFFs that came back are being read: are they still what the decoder wrote? (results.py)
        self.sorting = False                             # is it still being read which of them are copies of others?
        self.looking = False                             # is it still being found out which TIFFs are film scans?
        self.way, self.places, self.tops, self.sums, self.turn = way, places, list(tops) or [source], sums, turn
        self.marker = places.get("marker", "") if way and places and way["n"] in (6, 7) else ""      # what the export folders are called by it
        self.fresh = []                                  # folders that were made for it before it began
        self.left = []                                   # [(photo, why)]: what this way does not take (ways.LEFT)
        self.carried = True                              # could a routine do the same? (carried)
        self.beside = task == "jpeg" and bool(way) and way["n"] in (0, 8)      # the JPEGs go beside their JXLs: that is what was asked for
        self.unread, self.capped = 0, False              # what the search for photos could not see (server.py)
        self.todo, self.exists, self.clash, self.notfor, self.elsewhere = [], [], [], [], []
        self.pages = {}                                  # item id -> all the JXLs of its TIFF
        self.names = {}                                  # item id -> the names of all the files it becomes, the photo's first
        self.finish = {}                                 # item id -> which of them are missing, where others are there already
        self.lack = {}                                   # item id -> the pages that are missing and are not made, in words
        self.prove = set()                               # item ids: their JXL is there, and nothing says yet that the JPEG comes back whole
        self.owed = begun.owed() if task in ("masters", "pack") and self.opts.get("verify") and any(i.kind == "jpeg" for i in items) else set()      # JXLs of runs that were cut before the comparison
        self.known_as = {}                               # folder -> its names (begun.py: where)
        self.seen = {}                                   # item id -> {file: its size and date} of what the run must find as it is now
        self.apart = set()                               # of clash: item ids that share a name with a photo of another folder
        self.listed, self.wants, self.real = {}, [], {}
        self.reading = (task == "tiff" and tiffs is None) or \
            (task == "jpeg" and any(i.kind == "jxl" and i.ok and not i.treat for i in items))
        if self.reading:
            return
        ext = ".jxl" if task in ("masters", "pack") else ways.ENDS[self.opts.get("format", "jpeg")]
        for it in items:
            if not it.ok or it.unread:
                self.notfor.append((it, "why.kind"))
            elif task == "masters" and it.kind == "jxl":
                self.notfor.append((it, "why.already_jxl"))
            elif task == "pack" and it.kind != "jpeg":
                self.notfor.append((it, "why.not_jpeg"))
            elif task == "jpeg" and it.treat != "jpeg":
                self.notfor.append((it, "why.not_jxl" if it.kind != "jxl" else
                                    "why.marks" if it.treat == "unread" else "why.no_jpeg"))
            elif self.opts.get("icc") == "own" and self.opts["format"] == "jxl" and (it.kind == "png" or straight(task, self.opts, it)) and profiles.one_way(it):
                self.notfor.append((it, "why.one_way"))
            elif way and self._left(it):
                self.left.append((it, self._left(it)))
            elif it.kind == "tiff" and it.pages == [] and "MULTIPAGE_TIFF_MODE" in it.touch:
                self.notfor.append((it, options.SKIPPED))      # (the encoder would pass over it, whatever is made of it)
            elif task in BACK and it.kind == "jxl" and self._names(self._folder(it)) is None:
                self.notfor.append((it, "why.no_look"))
            elif task == "jpeg" and not self.beside and beside_master(self._folder(it), it.path, it.name):
                self.notfor.append((it, "why.beside_jpeg"))
            elif task == "tiff":
                self._tiff(it, tiffs)
            elif self._paged(it) and it.pages:
                self.wants.append((it, self._folder(it), it.pages))
            else:
                self.wants.append((it, self._folder(it), [os.path.splitext(it.name)[0] + ext]))
        self._place(more)
        if self.reading:                                 # nothing is said, and nothing begins, before the pages are counted
            self.todo, self.exists, self.clash, self.notfor, self.left, self.old = [], [], [], [], [], []
        if way and way["n"] != 2:                        # the folder that is opened afterwards, and whose drive counts
            self.out = ways.common({f for _, f, _ in self.todo} or {f for _, f, _ in self.wants}, self.source or out)
        self.copies = sum(bool(tiffs[i.id]["copy"]) for i, _, _ in self.todo) if task == "tiff" else 0
        self.real = {i.id: tiffs[i.id].get("real") for i, _, _ in self.todo} if task == "tiff" else {}      # how many of its pages are no small pictures of it
        self.jpegs = sum(bool(tiffs[i.id]["jpeg"]) for i, _, _ in self.todo) if task == "tiff" else 0
        self.short = [i for i, _, _ in self.todo if i.id in self.pages and tiffs[i.id]["state"]] \
            if task == "tiff" else []

    def _names(self, folder):
        """What is in it, in small letters; None when nobody can say."""
        if folder not in self.listed:
            try:
                with os.scandir(folder) as es:
                    self.listed[folder] = {e.name.lower(): e for e in es}
            except OSError:
                self.listed[folder] = {} if there(folder) is False else None
        return self.listed[folder]

    def _paged(self, it):
        """Does a TIFF become one JXL for each of its pages here?"""
        return it.kind == "tiff" and (self.task == "masters" or straight(self.task, self.opts, it))

    def _left(self, it):
        """Why this way does not take the photo, "" when it does."""
        k = os.path.normcase(it.path)
        if k not in self.places["at"]:
            return self.places["left"].get(k, "own")
        # A JPEG of a JPEG in the same folder would have the name of the photo itself, and so a PNG of a PNG.
        return "own_name" if self.task in ways.COPIES and it.kind == self.opts["format"] and self.way["n"] in (0, 8) else ""

    def _folder(self, it):
        if self.way:
            return self.places["at"][os.path.normcase(it.path)]
        return ways.below(self.out, it.rel)

    def _place(self, more):
        """Who gets which name, and what of it is there already."""
        by = {}
        for w in self.wants:
            if w[1] not in self.real:                    # (one folder can have two names)
                self.real[w[1]] = os.path.normcase(os.path.realpath(w[1]))
            for n in w[2]:
                by.setdefault(os.path.join(self.real[w[1]], os.path.normcase(n)), []).append(w[0])
        out = {}                                         # item id -> the photo that takes its name
        for l in by.values():
            if len(l) < 2:
                continue
            if len({os.path.normcase(os.path.dirname(i.path)) for i in l}) > 1:
                # Two photos, not two forms of one: made, the first would pass for the second at the next look.
                out.update({i.id: out.get(i.id) or next(j for j in l if j is not i) for i in l})
                self.apart |= {i.id for i in l}
            else:
                best = min(l, key=rank)
                out.update({i.id: out.get(i.id) or best for i in l if i is not best})
        ask, look = [], []
        for it, folder, names in self.wants:
            if it.id in out and it.id not in self.apart and it.kind == "jpeg" and self.task == "masters" and (self._names(folder) or {}).get(names[0].lower()):
                look.append((it, folder, names, out[it.id]))      # another photo has the better claim to the name; but this one may be there already
                continue
            if it.id in out:
                other = out[it.id]
                self.clash.append((it, other.name if os.path.dirname(other.path) == os.path.dirname(it.path) else
                                   os.path.join(os.path.basename(os.path.dirname(other.path)), other.name)))
                continue
            if any(name_too_long(self.task, it.kind, n) for n in names):
                self.notfor.append((it, "why.name_too_long"))
                continue
            if max(map(len, names)) + len(folder) > 200 and any(too_long(folder, n) for n in names):
                self.notfor.append((it, "why.too_long"))
                continue
            have = self._names(folder)
            if have is None:
                self.notfor.append((it, "why.no_look"))
                continue
            self.names[it.id] = names
            got = [n.lower() in have or self.task in BACK and other_name(n).lower() in have for n in names]
            pages = self._paged(it)
            if not any(got):
                self.todo.append((it, folder, names[0]))
            elif pages and it.pages is None and more:
                self.reading = True
            elif pages and not it.pages:                 # they can't be read, so nobody knows that all are there: the run asks once more, and says so
                self.todo.append((it, folder, names[0]))
            elif all(got) and self.task in ("masters", "pack"):
                look.append((it, folder, names, None))
            elif all(got):
                self.exists.append(it)
            else:
                ask.append((it, folder, names[0]))
        if self.reading:
            return
        there = was = ask_there([self._there(i, f, n[0]) for i, f, n, _ in look])
        paged = ask_pages([(i, f) for i, f, _ in ask]) if ask else []
        # Where the bytes have to be asked: (JXL, photo) -> is it the photo's?
        far = [(self._there(i, f, n[0])[0], i.path) for (i, f, n, _), (x, _) in zip(look, there) if x == "sum"] + [(a["sum"], i.path) for (i, _, _), a in zip(ask, paged) if a.get("sum") and a["state"] in ("whole", "finish")]
        same = dict(zip(far, self._same(far)))
        self.comparing = sum(x is None for x in same.values())
        if self.comparing:
            self.reading = True
            return
        there = [(("mine" if same[self._there(i, f, n[0])[0], i.path] else "other") if x == "sum" else x, line) for (i, f, n, _), (x, line) in zip(look, there)]
        paged = [{**a, "state": "other"} if same.get((a.get("sum"), i.path)) is False else a for (i, _, _), a in zip(ask, paged)]
        self.elsewhere = [(i.path, f) for (i, f, _, better), (x, _) in zip(look, was) if x == "other" and i.kind == "tiff" and self.task == "masters" and not better]      # (their JXL names another place: renamed.py)
        for (it, folder, names, better), (whose, line) in zip(look, there):
            mine = whose == "jpeg" if it.kind == "jpeg" else whose == "mine" or it.kind == "png" and whose == "none"
            if better and not mine:
                self.clash.append((it, better.name))
            elif not mine:
                self.notfor.append((it, "why.there_tiff" if it.kind == "jpeg" and whose not in ("unread", "damaged") else WHOSE[whose]))
            elif it.kind == "jpeg" and self.opts.get("verify") and (not line or self.owes(folder, names[0])):
                self.names[it.id] = names
                self.prove.add(it.id)
                self.todo.append((it, folder, names[0]))
            else:
                self.exists.append(it)
        for (it, folder, name), a in zip(ask, paged):
            if a["state"] in ("none", "finish"):
                self.todo.append((it, folder, name))
                if a["state"] == "finish":
                    self.finish[it.id] = a["missing"]
            elif a["state"] == "whole":
                self.exists.append(it)
            else:
                self.notfor.append((it, PAGES[a["state"]]))
                self.lack[it.id] = ", ".join(map(str, a["lack"]))
        self._held({i.id for (i, f, n, _), (x, _) in zip(look, was) if x == "sum"})
        if self.reading:
            return
        if ask or look:                                  # in the order of the photos
            at = {i.id: n for n, i in enumerate(self.items)}
            for l in (self.todo, self.clash):
                l.sort(key=lambda x: at[x[0].id])
            self.exists.sort(key=lambda x: at[x.id])
        for it, folder, _ in self.todo:                  # what is given to the script is what was looked at here, or nothing (Run._look)
            if it.id in self.finish or it.id in self.prove:
                self.seen[it.id] = {os.path.join(folder, n): stamp(os.path.join(folder, n)) for n in self.names[it.id]}
            for f in self.pages.get(it.id, ()):
                self.seen.setdefault(it.id, {})[f] = stamp(f)

    def _held(self, proven):
        """Of the photos whose name is there already: does that file hold them as they are now? A
        name proves nothing: a photo is exported again over itself, a camera counts from 1 again.
        Those it does not hold are named apart (old), and nothing is replaced. In doubt they are named.

        - a JPEG and the JXL it was packed into: the sum in checksums.md5 decides, as long as all that
          has to be read for it is not more than CHEAP;
        - a TIFF or a JPEG with a newer date than its JXL: the bytes, as long as these are not more than
          SUSPECT. The scripts, too, keep a JXL whose photo was only touched;
        - a TIFF where an original was set aside, or deleted for good: the bytes too, whatever its date;
        - another moment at which the picture was taken (the scripts' own witness): another photo;
        - a photo saved after the file was made: older. Not where that is the way of things: a
          JPEG or a TIFF is there that the JXL was made from.
        proven: the ids of those whose bytes were compared already. A proposal does not ask: it
        shows none of them, and what is to be made does not hang on it."""
        if self.sums and not self.turn:
            return
        at, by, look, sums = {w[0].id: w for w in self.wants}, {}, [], {}
        for it in self.exists:
            if it.id in proven or it.id not in at:
                continue
            folder, names = at[it.id][1:]
            have, files = self.listed.get(folder) or {}, []
            for n in names:
                e = have.get(n.lower()) or have.get(other_name(n).lower())
                s = e and stamp(e.path)              # (a listing may lag behind the file itself)
                if s:
                    files.append((e.path, s))
            if files:
                look.append((it, files))
        whole = {os.path.normcase(i.path): i.date for i in self.items} if self.task == "tiff" else {}
        for it, files in look:
            f, s = files[0]
            jpeg = (it.path, (it.size, it.date)) if it.kind == "jpeg" else (f, s)
            if self.task in ("masters", "pack") and it.kind == "jpeg" or self.task == "jpeg":
                sums[it.id] = "out", *jpeg, *((f, s) if it.kind == "jpeg" else (it.path, (it.size, it.date)))
            date = max([it.date, *(whole.get(os.path.normcase(p)) or (stamp(p) or (0, 0))[1] for p in self.pages.get(it.id, ()))])
            by[it.id] = self.task != "jpeg" and date > min(d for _, (_, d) in files)
        origin = [(it, files[0]) for it, files in look if by[it.id] and self.task == "tiff"]
        for (it, _), (whose, _) in zip(origin, ask_there([(it.path, (it.size, it.date), f, None) for it, (f, _) in origin])):
            by[it.id] = whose != "mine"                  # (the TIFF this JXL was made from is older than it, as it should be)
        came = ask_left([(it.path, files[0][0]) for it, files in look if it.kind == "tiff"]) if self.task == "masters" else ()
        came = {it.id for it, _ in look if it.path in came}
        for it, files in look:                           # a new date alone is no new version: the scripts, too, go by the bytes then
            if self.task == "masters" and it.kind == "tiff" and (by[it.id] or it.id in came):
                sums[it.id] = *files[0], it.path, (it.size, it.date)
        large = lambda some: sum((k[2] if k[0] in Sums.OWN else k[3])[0] for k in some.values() if Sums.known(k) is None)
        for most, few in ((CHEAP, lambda n: by[n] or n in came), (SUSPECT, lambda n: False)):      # rather those whose date speaks against them
            if large(sums) > most:
                sums = {n: k for n, k in sums.items() if few(n) or Sums.known(k) is not None}
        said = self._read(list(sums.values()))
        taken = {it.id: ("taken", *files[0], it.path, (it.size, it.date)) for it, files in look if said.get(sums.get(it.id)) not in (True, None) or it.id not in sums}
        if None not in said.values():
            said.update(self._read(list(taken.values())))
        self.checking = sum(said.get(k) is None for k in {**sums, **taken}.values())
        if self.checking:
            self.reading = True
            return
        for it, _ in look:
            x = said.get(sums.get(it.id))
            if x is True:
                continue
            if said[taken[it.id]] in (True, "?"):        # another photo of that name, whatever its date
                self.old.append((it, OLD[1]))
            elif by[it.id] or x is False or it.id in came:
                self.old.append((it, OLD[0] if by[it.id] else OLD[1]))
        if self.old:
            gone = {i.id for i, _ in self.old}
            self.exists = [i for i in self.exists if i.id not in gone]

    def _read(self, keys):
        """{key: what the files say} (Sums); without the program around it, here and now."""
        if self.sums:
            return dict(zip(keys, self.sums.of(keys, self.turn))) if keys else {}
        for k in keys:
            if Sums.known(k) is None and Sums.ask(engine.probe, [k]):
                Sums.dumb[k] = "?" if k[0] == "taken" else False
        return {k: Sums.known(k) for k in keys}

    def owes(self, folder, name):
        """Was this JXL written by a run that never came to compare it?"""
        if not self.owed:
            return False
        if folder not in self.known_as:
            self.known_as[folder] = begun.where(folder)
        return any((f, name.lower()) in self.owed for f in self.known_as[folder])

    def _same(self, pairs):
        keys = [(f, stamp(f), photo, stamp(photo)) for f, photo in pairs]
        return self.sums.of(keys, self.turn) if self.sums and keys else [engine.probe.ask(op="same", jxl=f, photo=photo)["same"] for f, photo in pairs]

    def distances(self):
        """[[distance, how many]] of the JXLs that are there already and were made at another
        distance than the one that is chosen now, by what their own notes say."""
        if not self.exists or self.task not in ("masters", *ways.COPIES) or self.task != "masters" and self.opts["format"] != "jxl":
            return []
        at, asked = {w[0].id: w for w in self.wants}, {}
        for i in self.exists:
            want = self.opts["d"] if self.task != "masters" else 0 if i.kind == "png" else None if i.kind == "jpeg" else self.scan_d(i) if i.treat == "scan" else self.opts["d"]
            f = os.path.join(at[i.id][1], at[i.id][2][0]) if i.id in at else ""
            now = stamp(f) if f and want is not None else None
            if now:
                asked[f, now] = want
        out = {}
        for k, d in ask_distances(list(asked)).items():
            if isinstance(d, (int, float)) and abs(d - asked[k]) > 1e-6:
                out[d] = out.get(d, 0) + 1
        return sorted(([d, n] for d, n in out.items()), key=lambda x: -x[1])[:3]

    def _there(self, it, folder, name):
        e = self.listed[folder][name.lower()]
        try:
            s = e.stat()
            now = s.st_size, s.st_mtime_ns
        except OSError:
            now = None
        sums = self.listed[folder].get("checksums.md5")
        return e.path, now, it.path, sums and stamp(sums.path)

    def _tiff(self, it, tiffs):
        if it.kind != "jxl":
            self.notfor.append((it, "why.not_jxl"))
            return
        g = tiffs.get(it.id)
        if g is None or g["state"] == "unread":
            self.notfor.append((it, "why.marks"))
        elif g["state"] == "mixed":
            self.notfor.append((it, "why.mixed"))
        elif g["main"] == it.id:                         # a scan's other pages come with their first
            why = self.way and (self._left(it) or self.way["n"] == 6 and g["copy"] and "copy")      # (the decoder leaves marked copies out itself, once it has read them)
            if why:
                self.left.append((it, why))
                return
            if beside_master(self._folder(it), it.path, g["name"]):
                self.notfor.append((it, "why.beside"))
                return
            self.pages[it.id] = g["files"]
            self.wants.append((it, self._folder(it), [g["name"]]))

    def need(self, it):
        """Bytes one file that comes back may take, at most. A TIFF: its pixels
        without compression. A JPEG is about a quarter larger than its JXL."""
        if self.task == "jpeg":
            return int(it.size * 1.6) + (1 << 20)
        if self.task in ways.COPIES:                 # a PNG: its pixels, which it packs a little
            long = self.opts["long"] or 0
            part = min(1.0, long / max(it.w, it.h, 1)) ** 2 if long else 1.0
            return int(it.w * it.h * part * 3 * self.opts["bits"] / 8 * 1.03) + (1 << 20)
        n = 0
        for f in self.pages.get(it.id, [it.path]):
            try:
                x = im.jxl_facts(f)
                n += x["w"] * x["h"] * 3 * (self.opts["bits"] or (8 if x["bits"] == 8 else 16)) // 8
            except (OSError, im.Unsupported):
                pass
        return int(n * 1.03) + (1 << 20)

    def _lefts(self):
        """What the way leaves out: [{"why", "n", "items": the first of them}]."""
        by = {}
        for it, why in self.left:
            by.setdefault(why, []).append(it)
        return [{"why": w, "n": len(l), "items": [{"id": i.id, "name": i.name, "folder": i.rel} for i in l[:500]]} for w, l in sorted(by.items(), key=lambda x: ways.LEFT.index(x[0]))]

    def _scans(self):
        """The film scans among them, for one sentence (web/core.js: scanSays)."""
        l = [i for i, _, _ in self.todo if i.treat == "scan"]
        d = {self.scan_d(i) for i in l}
        return {"n": len(l), "guess": any(i.guess for i in l), "d": d.pop() if len(d) == 1 else None, "chosen": self.opts.get("scan") is not None}

    def _doubt(self):
        """TIFFs that would lose something here, and may be film scans that an editor saved again: nothing in them says so."""
        if self.task != "masters" or not self.opts["d"]:
            return []
        return [i for i, _, _ in self.todo if i.kind == "tiff" and i.doubt and not (i.treat == "8bit" and self.opts["d"] <= FREES)]

    def scan_d(self, it):
        """The distance the encoder gives this film scan."""
        return it.scan_d if self.opts.get("scan") is None else self.opts["scan"]

    def above(self, it, up_to=MASTERS):
        """Does this TIFF become a copy: above the distance up to which a JXL is called a master?"""
        d = self.scan_d(it) if it.treat == "scan" else None
        return (self.opts["d"] if d is None else d) > up_to

    @property
    def above_any(self):
        """Is one of what it makes such a copy? Then nothing calls all of it masters."""
        return self.task == "masters" and any(i.kind == "tiff" and self.above(i) for i, _, _ in self.todo)

    @property
    def past_free(self):
        """Is one of them beyond what Free up space trusts with its TIFF's place? A narrower border than that of the word."""
        return self.task == "masters" and any(i.kind == "tiff" and self.above(i, FREES) for i, _, _ in self.todo)

    def public(self):
        name = lambda x: {"id": x.id, "name": x.name, "folder": x.rel}
        kinds = {}
        for it, _, _ in self.todo:
            kinds[it.kind] = kinds.get(it.kind, 0) + 1
        free, doubt = room(self.out), self._doubt()
        return {"doubt": [name(i) for i in doubt[:500]], "doubt_n": len(doubt), "task": self.task, "above_any": self.above_any, "opts": self.opts, "out": self.out, "todo": len(self.todo),
                "reading": self.reading, "sorting": self.sorting, "comparing": self.comparing, "checking": self.checking, "proving": self.proving, "looking": self.looking,
                "tiff": {"need": sum(self.need(i) for i, _, _ in self.todo), "copies": self.copies,
                         "jpegs": self.jpegs, "drive": os.path.splitdrive(self.out)[0],
                         "scans": sum(len(self.pages[i.id]) > 1 for i, _, _ in self.todo),
                         "paged": sum((self.real.get(i.id) or 1) > 1 for i, _, _ in self.todo),
                         "short": [name(i) for i in self.short[:500]], "short_n": len(self.short)}
                if self.task == "tiff" and not self.reading else None,
                "need": sum(self.need(i) for i, _, _ in self.todo) if self.task == "jpeg" or self.opts.get("format") == "png" else 0,
                "profile": profiles.name(self.opts["icc"]) if profiles.is_file(self.opts.get("icc")) else "",
                "drive": os.path.splitdrive(self.out)[0], "kinds": kinds, "in_size": sum(i.size for i, _, _ in self.todo), "free": free,
                "beside_no": not beside.place(self.way), "way": self.way, "marker": self.marker, "of": len(self.items), "left": self._lefts(), "left_n": len(self.left), "tree": None if self.reading else ways.tree(self, self.tops),
                "out_exists": os.path.isdir(self.out), "unread": self.unread, "capped": self.capped,
                "folders": len({f for _, f, _ in self.todo}), "menu": self.menu,
                "small": sum(0 < max(i.w, i.h) <= self.opts.get("long", 0) for i, _, _ in self.todo),
                "scans": self._scans() if self.task == "masters" or any(straight(self.task, self.opts, i) for i, _, _ in self.todo) else None,
                "lossy": sum(i.kind == "jpeg" or i.treat == "jpeg" or i.stored == "lossy" for i, _, _ in self.todo),
                "lossless": {"png": kinds.get("png", 0),
                             "eight": sum(i.treat == "8bit" for i, _, _ in self.todo)
                             if self.opts["d"] <= 0.1 else 0} if self.task == "masters" else None,
                "exists": [name(i) for i in self.exists[:500]], "exists_n": len(self.exists),
                "old": [{**name(i), "why": w} for i, w in self.old[:500]], "older_n": sum(w == OLD[0] for _, w in self.old), "differs_n": sum(w == OLD[1] for _, w in self.old), "there": self.ending(),
                "clash": [{**name(i), "with": w} for i, w in self.clash[:500]],
                "clash_n": len(self.clash),
                "there_d": self.distances(), "finish": len(self.finish), "prove": len(self.prove), "colours": colours.count(i for i, _, _ in self.todo),
                "notfor": [{**name(i), "why": w, "a": self.lack.get(i.id, "")} for i, w in self.rest()[:500]],
                "notfor_n": len(self.rest()), "moved": [name(i) for i in self.moved()[:500]], "moved_n": len(self.moved())}

    def ending(self):
        """What the files are that it makes, in one word."""
        return "JXL" if self.task in ("masters", "pack") or self.task not in BACK and self.opts.get("format") == "jxl" else "TIFF" if self.task == "tiff" else "JPEG"

    def moved(self):
        """The photos whose JXL there names another place, when they are many: a library that
        was moved is one thing to say, not thousands."""
        l = [i for i, w in self.notfor if w == "why.there_other"]
        return l if len(l) > FEW else []

    def rest(self):
        """What else is not made, each with its own reason."""
        return [x for x in self.notfor if x[1] != "why.there_other"] if self.moved() else self.notfor


def other_name(name):
    """a.tif is there already when a.tiff is, and a.jpg when a.jpeg is."""
    stem, ext = os.path.splitext(name)
    return stem + OTHER_NAME.get(ext.lower(), ext)


def room(folder):
    """Free bytes on the drive of a folder that may not exist yet; 0: not known."""
    anchor = Path(folder)
    while not anchor.exists() and anchor.parent != anchor:
        anchor = anchor.parent
    try:
        return shutil.disk_usage(anchor).free
    except OSError:
        return 0


def beside_master(folder, master, name):
    """Would the file that comes back lie in a folder that holds its JXL (or
    another JXL of its name)? There a later run could take one for the other."""
    real = lambda p: os.path.normcase(os.path.realpath(p))
    if real(folder) == real(os.path.dirname(master)):
        return True
    return there(os.path.join(folder, os.path.splitext(name)[0] + ".jxl")) is not False


class Left(Exception):
    """A photo that is not made, with the words for it: a key, and what goes into it."""

    def __init__(self, key, a=""):
        self.key, self.a = key, a


class Run(pace.Paced):
    """States: running, paused, stopping, done."""

    def __init__(self, plan, notify):
        self.plan, self.notify = plan, notify
        self.queue = list(plan.todo)
        self.total = len(self.queue)
        self.state = "running"
        self.cancelled = False
        self.active, self.ok, self.failed, self.skipped, self.notes = {}, [], [], [], []
        self.folders_n = len({f for _, f, _ in plan.todo})
        self.made, self.asked_folders = list(plan.fresh), {}      # folders this run made; and whether files can be made in each
        self.copied = []                     # of ok: those that would not have become smaller, so the script copied them as they are
        self.completed = []                  # of ok: those that were there without all of their pages
        self.kept = []                       # the script's own rules left these alone, with its reason
        self.outputs, self.proven = {}, set()    # id -> its new file; those a script proved to come back whole
        self.beside = beside.Sender() if plan.opts.get("beside") and beside.place(plan.way) else None      # the originals of what could not keep everything are copied to their JXLs
        self.in_done = self.out_done = 0
        self.logs = []
        self.full = self.lost = None         # a disk that had no room: {"what": "work" or "out", ...}; the folder for passing files went
        self.programs = programs.Hold()      # the copies it began with, for all of its photos
        self.above_any, self.past_free = plan.above_any, plan.past_free
        self.faulty = None                   # does what failed speak against this computer? (faulty.py)
        self.away, self.back = "", set()     # a drive that went in the middle: the run ends there; the photos that were at work then (ids)
        self.gone = None                     # a chosen program went away: {"why"}; the run ends there (programs.py)
        self.dropped = 0                     # so many names left the list of what was not compared, for it was full (begun.py)
        self.unsaved = []                    # what could not be written down at its end: "note" (begun.py), "history"
        self.started = time.monotonic()
        self.paused_for = 0.0
        self._pause_at = None
        self.finished = None
        self.cond = threading.Condition()
        self.tmp = paths.cache_dir() / "run" / f"{os.getpid()}_{int(time.time() * 1000)}"
        self.begin_pace(plan, {i.id: work_of(plan, i) for i, _, _ in plan.todo}, lambda n: lanes_that_fit(plan, n), lambda n: lanes_with_room(plan, n, self.tmp))
        with contextlib.suppress(Exception):
            begun.sweep({f for _, f, _ in plan.todo} if plan.way else [plan.out])      # what a run that was killed left there, before anything new is begun
        self.heard = False                   # is its end in History? (server.py)
        self.waiting = begun.noted()             # there are notes that this look could not settle
        self.note = begun.Note(memory.begun(plan, time.time()), lambda: {"ok": len(self.ok), "failed": len(self.failed), "kept": len(self.kept), "skipped": len(self.skipped), "proven": len(self.proven), "in": self.in_done, "out": self.out_done})
        with self.cond:
            self.more_lanes()

    # -- control --------------------------------------------------------------

    def pause(self):
        with self.cond:
            if self.state == "running":
                self.state, self._pause_at = "paused", time.monotonic()
                self.cond.notify_all()               # (a lane that waits for memory waits for the user now)
        self._tell()

    def resume(self):
        with self.cond:
            if self.state == "paused":
                self.paused_for += time.monotonic() - self._pause_at
                self.state, self._pause_at = "running", None
                self.cond.notify_all()
        self._tell()

    def cancel(self, now=False):
        """No new photo starts; the ones being made are finished. now, pressed after that: they
        are ended too, as by a power cut. A file has its final name only when it is whole, and
        what they leave is noted (begun.py); they count as not made."""
        with self.cond:
            if now and self.state == "stopping" and not self.killed:
                self.killed = True
                threading.Thread(target=self.crew.end, daemon=True).start()
                if self.beside:
                    threading.Thread(target=self.beside.end, daemon=True).start()
            if self.state in ("running", "paused"):
                if self._pause_at:
                    self.paused_for += time.monotonic() - self._pause_at
                    self._pause_at = None
                self.state, self.cancelled = "stopping", True
                self.cond.notify_all()
        self._tell()

    @property
    def busy(self):
        return self.state != "done"

    def wait(self, timeout=None):
        end = None if timeout is None else time.monotonic() + timeout
        for t in self.lanes:
            t.join(None if end is None else max(0.0, end - time.monotonic()))

    # -- work ------------------------------------------------------------------

    def _lane(self, i):
        serves = pace.Serves()
        try:
            while True:
                with self.cond:
                    if not self.goes_on(i):
                        break
                    it, folder, name = self.queue.pop(0)
                    many = self.begins(it, i)
                self._tell()
                serves.began = False
                try:
                    if self._program_gone(it, folder, name):
                        break
                    serves.share(*many)
                    self._one(serves, i, it, folder, name)
                except Exception as x:
                    try:
                        self._fail(it, str(x)[:600], "")
                    except Exception:                # (not even that could be asked: the photo is named all the same)
                        self.failed.append(self._row(it, str(x)[:600], "", out=""))
                with self.cond:
                    if self._broken_off(it):
                        self.active.pop(it.id, None)
                        self.cond.notify_all()
                        break
                    self.ends(it, serves.began)
                with contextlib.suppress(Exception):
                    self.again()
                self._tell()
        finally:
            for tidy in (*(s.close for s in serves.values()), lambda: shutil.rmtree(self.tmp / str(i), ignore_errors=True)):
                with contextlib.suppress(Exception):
                    tidy()
            with self.cond:
                self.left -= 1
                last = self.left == 0
            if last:
                self._over()

    def _over(self):
        """The last lane is out. The run ends whatever goes wrong here, and what could not be
        written down is said."""
        noted = False
        try:
            if self.beside:
                self.beside.close()
            self.note.close()
            noted = not self.note.bad and not self.note.lost
            self.dropped = begun.dropped()
            if self.killed or self.waiting:          # what was cut goes now, where nobody else works; else before the next run. Of an earlier run too, what had to wait for its JXL
                begun.sweep({f for _, f, _ in self.plan.todo})
        except Exception as x:
            print(f"note: {type(x).__name__}: {x}", file=sys.stderr)
        finally:
            if not noted:
                self.unsaved.append("note")
            with contextlib.suppress(Exception):     # (a JXL that was there before is no work of this run)
                self.faulty = faulty.of([dict(f, file=f["path"]) for f in self.failed if f["id"] not in self.plan.prove], memory.runs() if self.failed else ())
            with self.cond:
                self.state, self.finished = "done", time.monotonic()
        for f in sorted(self.made, key=len, reverse=True):      # no photo came into it: then it goes again
            with contextlib.suppress(Exception):
                os.rmdir(f)
        with contextlib.suppress(Exception):
            shutil.rmtree(self.tmp, ignore_errors=True)
        self._tell(final=True)

    def _unheard(self, it):
        """Was all ended before anybody could say what became of this photo?"""
        return self.killed and it.id not in self.outputs and not any(it.id == r["id"] for l in (self.failed, self.kept, self.skipped) for r in l)

    def _broken_off(self, it):
        """Then it is one for the next run."""
        if not self._unheard(it):
            return False
        self.cut.append(it.id)
        return True

    def _program_gone(self, it, folder, name):
        """Is a program that was chosen in Settings no longer there? Then no
        other photo is tried: said once at the end, not once for each."""
        why = self.programs.gone()
        if not why:
            return False
        self.gone = self.gone or {"why": why}
        return self._not_begun(it, folder, name)

    def _not_begun(self, it, folder, name):
        """It is one for the next run, and so are all that wait."""
        with self.cond:
            self.queue.insert(0, (it, folder, name))
            self.active.pop(it.id, None)
            self.state, self.cancelled = "stopping", True
            self.cond.notify_all()
        return True

    def _drive_gone(self, it):
        """It failed: because its drive went, or the one it was to be written to? Then no other photo is tried,
        and this one was not begun. What may lie there of it stays noted, for the next run (begun.py)."""
        t = next(t for t in self.plan.todo if t[0] is it)
        self.away = self.away or work.away([it.path, t[1]])      # (one that comes back in this instant does not change it: the next run asks again)
        if self.away:
            self.back.add(it.id)
            self._not_begun(*t)
        return bool(self.away)

    def _row(self, it, why, log, **more):
        return {"id": it.id, "name": it.name, "folder": it.rel, "path": it.path, "why": why, "log": log, **more}

    def _fail(self, it, why, log, **more):
        if self.killed or self._drive_gone(it):      # by the user's word, or a drive's, not for a fault of its own
            return
        want = "" if "out" in more else next((os.path.join(f, n) for i, f, n in self.plan.todo if i is it), "")
        if want and os.path.lexists(want):           # it failed and left this: no proof of a later success
            want = ""
        elif want and self._program_gone(*next(t for t in self.plan.todo if t[0] is it)):
            return                                   # not the photo's fault: it counts as not begun
        if NO_ROOM.search(why) and not self.full:
            a, b = work.free(self.tmp), room(self.plan.out)      # as it is now, before what failed is cleared away
            da, db = work.drive(self.tmp), work.drive(self.plan.out)
            what = "work" if da != db and a < b else "out"
            self.full = {"what": what, "drive": da if what == "work" else db, "both": da == db, "free": a if what == "work" else b}
        elif not work.there():
            self.lost, more = True, {"key": "fail.work", **more}
        self.failed.append(self._row(it, why, log, **{"out": want, **more}))

    def _serve(self, serves, script, opts, pages=None):
        k = (script, tuple(opts), pages)
        s = serves.get(k)
        if s is None or not s.alive:
            s = serves[k] = engine.Serve(script, opts, pages=pages, programs=self.programs.file(self.tmp), lanes=serves.many if script == engine.ENCODER else 1, crew=self.crew, settings=self.settings(serves.slow))      # (the others have no such rule)
            serves.began = True
            self.logs.append(s)
        return s

    def _folder(self, folder):
        """It is there, and files can be made in it: asked once, or each photo would
        fail after minutes of work."""
        with self.cond:
            way, new = folder, []
            while not os.path.exists(way) and os.path.dirname(way) != way:
                new.append(way)
                way = os.path.dirname(way)
            os.makedirs(folder, exist_ok=True)
            self.made += new
            if folder not in self.asked_folders:
                self.asked_folders[folder] = writable(folder)
        if self.asked_folders[folder]:
            raise Left(self.asked_folders[folder])

    def _look(self, it, folder, name):
        """Right before a photo: (what it becomes, which of that are to be made,
        is a small page among them that the script would leave out by itself?).
        Nothing to be made: all is there. A Left when it is not made at all."""
        names, was, now = self.plan.names.get(it.id) or [name], self.plan.seen.get(it.id, {}), stamp(it.path)
        if it.date and now and now != (it.size, it.date):
            raise Left("fail.saved_again")
        if any(stamp(f) != x for f, x in was.items()):
            raise Left("why.place_changed")
        try:
            os.scandir(folder).close()
        except OSError:
            raise Left("why.no_look")
        if it.id in self.plan.prove:
            return names, names, False
        have = [there(os.path.join(folder, n)) for n in names + ([other_name(name)] if self.plan.task in BACK else [])]
        if None in have:
            raise Left("why.no_look")
        if not self.plan._paged(it) or it.pages and not any(have):
            return names, [] if any(have) else names, False
        if it.pages == [] and not any(have):
            return names, names, False               # (the script says what is wrong with it)
        a = ask_pages([(it, folder)], prove=True)[0]
        if a["state"] == "whole" and it.id in self.plan.finish:
            raise Left("why.place_changed")
        if a["state"] in PAGES and (any(have) or a["state"] != "unread"):
            raise Left(PAGES[a["state"]], ", ".join(map(str, a["lack"])))
        return a["names"] or names, [] if a["state"] == "whole" else a["missing"] or names, a["all"]

    def _one(self, serves, lane, it, folder, name):
        try:
            self._folder(folder)
            names, missing, every = self._look(it, folder, name)
        except Left as x:
            return self._fail(it, "", "", key=x.key, a=x.a, out="", **{"class": "environment" if x.key in ("why.no_look", "why.place_changed") or x.key.startswith("fail.") else "damaged"})
        if not missing:
            self.skipped.append({"id": it.id, "name": it.name, "folder": it.rel})
            return
        prove = it.kind == "jpeg" and self.plan.task in ("masters", "pack") and bool(self.plan.opts.get("verify"))
        n = self.note.begin(folder, missing, prove)
        self._make(serves, lane, it, folder, names, missing, every)
        if prove and it.id in self.proven and self.plan.owes(folder, name):
            begun.compared(folder, name)
        elif prove and any(it.id == r["id"] for r in self.failed) and begun.may_be_there(folder, name):
            self.note.lost += not begun.keep([(folder, name)])      # it failed the comparison, or that could not be made: the next look asks again
        if not self._unheard(it) and it.id not in self.back:      # (not when it broke off: then something may lie there)
            self.note.done(n)

    def _make(self, serves, lane, it, folder, names, missing, every):
        o, t, name = self.plan.opts, self.plan.task, names[0]
        dst = os.path.join(folder, name)
        if it.id in self.plan.prove:
            return self._late_proof(serves, lane, it, dst)
        proof = None                                 # the script's word on "the very same file"
        if t == "tiff":
            a, log = self._tiff(serves, lane, it, folder, name)
        elif t == "jpeg":
            a, log, proof = self._jpeg(serves, it, folder)
        elif t in ("masters", "pack") or straight(t, o, it):
            s = self._serve(serves, *steps(t, o, it, every)[0])
            a = s.job(it.path, folder)
            log = s.log()
            if it.kind == "jpeg" and o.get("verify") and not a["exit"] and os.path.exists(dst):
                proof, why, log2 = self._prove(serves, lane, dst, it.path if name != name.strip() else None)      # (the scripts read the line of such a name without its space, and find none)
                if proof is not True:
                    return self._fail(it, why, log2, key="fail.unproven", **{"class": "pixels"}, out="")
        else:
            src, tmp, way = it.path, None, steps(t, o, it)
            try:
                if it.kind != "jxl":
                    # Copies are made from a JXL: a lossless one, quickly, in the cache.
                    tmp = self.tmp / str(lane)
                    shutil.rmtree(tmp, ignore_errors=True)
                    tmp.mkdir(parents=True)
                    s = self._serve(serves, *way[0])
                    a = s.job(it.path, tmp)
                    want = os.path.splitext(it.name)[0] + ".jxl"
                    if a["exit"] or want not in a["outputs"]:
                        self._fail(it, a["error"] or "the script wrote no JXL", s.log())
                        return
                    src = str(tmp / want)
                if o["format"] == "jxl":
                    a = engine.run_recompressor(src, folder, **lighter(o, it), lanes=serves.many,
                                                programs=self.programs.file(self.tmp), crew=self.crew, settings=self.settings(serves.slow))
                    log = a.get("log", "")
                else:
                    if o["format"] == "png":
                        self._enough(it, folder)
                    s = self._serve(serves, *way[-1])
                    a = s.job(src, folder)
                    log = s.log()
            finally:
                if tmp:
                    shutil.rmtree(tmp, ignore_errors=True)
        if a.get("copied"):
            self.copied.append(it.id)
        said, new = a.get("not_perfect") or [], {n.lower() for n in a["outputs"]}
        if t == "tiff":
            said = self._asked_out(it, dst, said)
        made = [n for n in missing if n.lower() in new and os.path.exists(os.path.join(folder, n))]
        gone = [n for n in missing if not os.path.exists(os.path.join(folder, n))]
        if not gone and (not made or a["exit"] and APPEARED in (a["error"] or "")):
            # It came there while the script worked, from somewhere else (another window): the script never replaces it.
            self.skipped.append({"id": it.id, "name": it.name, "folder": it.rel})
        elif a["exit"]:
            self._fail(it, a["error"] or f"exit {a['exit']}", log,
                       **{"class": said[0].get("class", "") if said else ""})
        elif gone:
            why = [n.get("reason", "") for n in said]
            if why and not made:             # it ended well and wrote nothing, on purpose
                self.kept.append(self._row(it, why[0], log, **{"class": said[0].get("class", "")}))
            else:
                self._fail(it, a["error"] or "the script wrote no file" + (f" for {', '.join(gone)}" if len(names) > 1 else ""), log)
        else:
            size, adds = sum(os.path.getsize(os.path.join(folder, n)) for n in made), len(missing) < len(names)
            with self.cond:
                self.ok.append(it.id)
                self.outputs[it.id] = dst
                if proof:
                    self.proven.add(it.id)
                if adds:                             # (its size says nothing about what was saved)
                    self.completed.append(it.id)
                else:
                    self.in_done += it.size
                    self.out_done += size
            if t == "jpeg" and not proof:
                self.notes.append(self._row(it, "", log, key="why.unproven", out=dst, **{"class": "not_verified"}))
            for n in said:
                self.notes.append(self._row(it, n.get("reason", ""), log, out=dst, **{"class": n.get("class", "")}))
            if self.beside and {n.get("class") for n in said} & beside.CLASSES:
                self.beside.send(it, folder)

    def _asked_out(self, it, dst, said):
        """What the script says of a TIFF that came back, without the word that a page is missing where that page is the small
        picture which was not wanted. It says the same of any page, so it is known by the rest: the decoder misses no JXL of
        the group (short), and the TIFF holds every page that is no small picture."""
        if self.plan.opts.get("preview") != "no" or it in self.plan.short or not self.plan.real.get(it.id):
            return said
        mine = [n for n in said if n.get("class") == "picture_left_out" and ONLY_PAGES.fullmatch(n.get("reason") or "")]
        return [n for n in said if n not in mine] if mine and im.pages_of(dst) == self.plan.real[it.id] else said

    def _enough(self, it, folder):
        need, free = self.plan.need(it), room(folder)
        if free and free < need + (200 << 20):       # never fill a disk to the last byte
            raise RuntimeError(f"no space left on the drive: {free} bytes free, {need} needed")

    def _jpeg(self, serves, it, folder):
        """The JPEG inside a JXL. "The very same file" is the script's word: it
        compared the bytes with the sum written when the JXL was made."""
        if not self.plan.beside and beside_master(folder, it.path, it.name):
            raise RuntimeError("the JPEG would lie beside its master")
        self._enough(it, folder)
        s = self._serve(serves, engine.TRANSCODER, engine.jpeg_back_opts())
        a = s.job(it.path, folder)
        return a, s.log(), "[MD5 PASS]" in s.said()

    def _late_proof(self, serves, lane, it, dst):
        """Its JXL was there without a word on whether the JPEG comes back: a run was cut
        between the two. The JPEG is taken out and compared, and then it is noted down."""
        same, why, log = self._prove(serves, lane, dst, it.path)
        if same:
            try:
                noted = engine.probe.ask(op="proven", jxl=dst, jpeg=it.path)["done"]
            except (RuntimeError, OSError, ValueError, KeyError):
                noted = False
            with self.cond:
                self.ok.append(it.id)
                self.outputs[it.id] = dst
                self.proven.add(it.id)
                self.completed.append(it.id)
            if not noted:
                self.notes.append(self._row(it, "", log, key="why.unproven", out=dst, **{"class": "not_verified"}))
            return
        self._fail(it, why, log, key="why.there_jpeg_other" if why == "other" else "fail.unproven", out="", **{"class": "pixels" if why != "other" else "damaged"})

    def _prove(self, serves, lane, jxl, jpeg=None):
        """Take the JPEG out of a new JXL again, in the cache: (same bytes?,
        why not, log)."""
        tmp = self.tmp / f"{lane}-back"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        try:
            s = self._serve(serves, engine.TRANSCODER, engine.jpeg_back_opts())
            a = s.job(jxl, tmp)
            if jpeg:                                 # (without a line about it the script has nothing to compare with)
                back = next((tmp / n for n in a["outputs"] if n.lower().endswith((".jpg", ".jpeg"))), None)
                if a["exit"] or not back:
                    return False, a["error"] or "no JPEG came out", s.log()
                with open(back, "rb") as x, open(jpeg, "rb") as y:
                    while (p := x.read(1 << 20)) == (q := y.read(1 << 20)) and p:
                        pass
                return p == q, "" if p == q else "other", s.log()
            return not a["exit"] and "[MD5 PASS]" in s.said(), a["error"] or "no proof in the log", s.log()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _tiff(self, serves, lane, it, folder, name):
        """One TIFF, by the decoder. A scan of several pages is several JXLs of
        one folder: the decoder gets the folder, and the names of these."""
        if beside_master(folder, it.path, name):
            raise RuntimeError("the TIFF would lie beside its master")
        self._enough(it, folder)
        files, how = self.plan.pages[it.id], steps("tiff", self.plan.opts, it)[0]
        if len(files) == 1:
            s = self._serve(serves, *how)
            a = s.job(files[0], folder)
        else:
            self.tmp.mkdir(parents=True, exist_ok=True)
            pages = self.tmp / f"pages-{lane}.json"
            pages.write_text(json.dumps(files), "utf-8")
            s = self._serve(serves, *how, pages=pages)
            a = s.job(os.path.dirname(files[0]), folder)
        if it in self.plan.short and not a["exit"]:
            self.notes.append(self._row(it, "", s.log(), key="why.short", out=os.path.join(folder, name),
                                        **{"class": "picture_left_out"}))
        return a, s.log()

    # -- telling ----------------------------------------------------------------

    def public(self, final=False):
        with self.cond:
            now = self.finished or time.monotonic()
            spent = now - self.started - self.paused_for
            if self._pause_at:
                spent -= now - self._pause_at
            done = len(self.ok) + len(self.failed) + len(self.skipped) + len(self.kept)
            left, rate, paced = None, done / spent * 60 if done > 2 and spent > 5 else None, self.paced()
            if paced["measuring"]:                       # by the new pace alone, once there is something to tell it by
                rate = None
            elif (self.clock.seen or self.raised) and self.state in ("running", "paused"):
                left = self.ahead()
                rate = self.rate() if paced["pressed"] else rate
            at = next(iter(self.active.values()), None)
            r = {"state": self.state, "total": self.total, "done": done, "proven": len(self.proven),
                 "at": at.rel if at else "", "source": os.path.basename(self.plan.source) or self.plan.source,
                 "need": len(self.failed) + len({n["id"] for n in self.notes if n.get("class") not in memory.NOTHING}), "lanes": self.side(), "asked": self.asked, "pace": paced,
                 "rate": rate, "ok": len(self.ok),
                 "failed_n": len(self.failed), "completed": len(self.completed), "copied": len(self.copied), "skipped_n": len(self.skipped), "kept_n": len(self.kept),
                 "active": [{"id": i.id, "name": i.name} for i in self.active.values()],
                 "last": self.ok[-14:], "left": left, "spent": spent, "in": self.in_done,
                 "out": self.out_done, "progress": self.clock.progress(),
                 "cancelled": self.cancelled, "task": self.plan.task, "folder": self.plan.out, "way": self.plan.way, "folders_n": self.folders_n,
                 "opts": self.plan.opts, "above_any": self.above_any, "killed": self.killed, "cut_n": len(self.cut)}
            if final or self.state == "done":
                said = lambda rows: [{k: v for k, v in f.items() if k not in ("path", "out")} for f in rows[:500]]
                r["failed"], r["notes"], r["kept"] = said(self.failed), said(self.notes), said(self.kept)
                r["skipped"] = self.skipped[:500]
                r["unfit"] = [{"id": i.id, "name": i.name, "folder": i.rel, "key": w, "with": self.plan.lack.get(i.id, "")} for i, w in self.plan.rest()[:500]] + [
                    {"id": i.id, "name": i.name, "folder": i.rel, "key": "why.same_name", "with": w}
                    for i, w in self.plan.clash[:500]]
                r["old"], r["older_n"], r["differs_n"], r["there"] = [{"id": i.id, "name": i.name, "folder": i.rel, "why": w} for i, w in self.plan.old[:500]], sum(w == OLD[0] for _, w in self.plan.old), sum(w == OLD[1] for _, w in self.plan.old), self.plan.ending()
                r["exists_n"], r["full"], r["lost"], r["gone"], r["away"], r["faulty"] = len(self.plan.exists), self.full, bool(self.lost), self.gone, self.away, self.faulty
                r["unread"], r["capped"] = self.plan.unread, self.plan.capped
                r["cut_there"] = self.note.owed if self.killed else 0      # of those broken off: their JXL is there, and was not compared
                r["beside"] = self.beside and self.beside.public()
                r["unsaved"] = {"what": self.unsaved, "lost": self.note.lost, "dropped": self.dropped, "drive": work.drive(paths.data_dir())} if self.unsaved or self.dropped else None
                r["notfor_n"] = len(self.plan.rest()) + len(self.plan.clash)
                r["moved"], r["moved_n"] = [{"id": i.id, "name": i.name, "folder": i.rel} for i in self.plan.moved()[:500]], len(self.plan.moved())
                r["not_started"], r["made"], r["keep"], r["whole"] = len(self.queue), self.plan.made, self.plan.keep, self.plan.whole and not self.plan.way
                r["by_menu"] = not self.plan.carried
                r["above"] = sum(i.kind == "tiff" and self.plan.above(i) for i in self.plan.items if i.id in self.outputs) if self.plan.task == "masters" else 0
            return r

    def _tell(self, final=False):
        """No photo and no end of a run hangs on whether somebody could be told of it."""
        try:
            self.notify({"t": "run", **self.public(final)})
        except Exception as x:
            print(f"run: {type(x).__name__}: {x}", file=sys.stderr)

    def log_files(self):
        out = [s.log() for s in self.logs]
        return [f for f in out if f]


# --- what the page asks of it (server.py) ------------------------------------------------------

def asked(b, fine=False):
    """The distance and the effort a request names."""
    return clean_distance(b["d"], fine), min(9, max(1, int(b.get("e", 7))))


def plan_of(app, b, turn=0):
    """turn: the number of the page's work (Sums), 0 of a plan nothing is to be read for."""
    task = b.get("task")
    if task not in DEFAULTS:
        raise Problem("err.internal")
    way, opts = ways.clean(b.get("way")), clean_options(task, b.get("opts"))
    menu = (app.about or {}).get("menu")             # (once, before anything is asked of the photos: what changes meanwhile is another sum at the press)
    out = app.outs.get(task) or default_out(app.col, task)
    made = [k for k in b.get("made") or () if k in results.KINDS]
    proving = 0 if b.get("only") else results.prove(app.col, [i for i in app.items(b.get("kinds"), made) if i.kind not in made], app.sums, turn)
    items = app.items(b.get("kinds"), made)          # (some may be known by now)
    if b.get("only"):
        items = [app.item(b["only"])]
    tiffs = None
    if task == "tiff":
        app.col.sort_tiffs()
        tiffs = app.col.tiffs
        if app.col.tiffs_error:
            raise Problem("err.marks", app.col.tiffs_error)
    places = None
    if way:
        why = ways.cannot(task, opts, b.get("kinds") or ()).get(way["n"])
        if why:
            raise Problem(why)
        if way["n"] == 2:
            out = app.flats.get(task)
            if not out:
                raise Problem("way.no_folder")
        if app.col.scanned:
            places = app.ways.ask("place", task, opts, b.get("kinds") or (), way["n"], out, way["sub"], made=made, mark=way.get("mark", ""))
    p = Plan(items if places is not None or not way else [], task, b.get("opts"), out, tiffs, app.col.root, more=not app.col.done, way=way, places=places, tops=[t for t, _ in ways.roots(app.col)] if way else [app.col.root], sums=app.sums, turn=0 if proving else turn)      # (one reading at a time)
    p.reading = p.reading or bool(way) and places is None
    if not beside.place(p.way):
        p.opts = {**p.opts, **({"beside": False} if "beside" in p.opts else {})}      # (dimmed in the page, with the reason)
    if profiles.is_file(p.opts.get("icc")):
        profiles.path(p.opts["icc"])                 # (gone: a Problem, before anything begins)
    p.asked = {"kinds": [k for k in b.get("kinds") or () if k in results.KINDS], "made": made, "picked": app.col.picked, "whole": app.col.is_folder, "given": app.col._given, "used": used(app.about, task, p.opts)}      # for "do it again" (again.py)
    pace.take(p, b.get("opts"))
    p.sorting = not b.get("only") and results.unknown(app.col, [i for i in items if i.kind not in made])
    p.proving = proving
    if proving:
        p.comparing = p.checking = 0
    if p.sorting or proving:                         # one of them may turn out to be a copy of another
        p.reading, p.todo, p.exists, p.clash, p.notfor, p.left, p.old = True, [], [], [], [], [], []
    p.menu, p.set = options.of_plan(menu, p, steps, app.col.done), menu and menu["set"]
    p.unread, p.capped, p.whole = app.col.unread, len(app.col.items) >= app.col.limit, app.col.is_folder and not b.get("only")
    p.opened = all(map(os.path.isdir, app.col.picked))
    if not b.get("only"):
        some = results.of(app.col)
        p.made = results.names([i for i in app.col.items if i.kind not in made and i.kind in ("tiff", "jpeg", *(b.get("kinds") or ()))], some) if some else None
    # (nothing is known of the settings in the first seconds: then it is said that nobody knows yet)
    p.looking = task == "masters" and not app.col.done and (p.opts["d"] > 0 or (p.opts["scan"] or 0) > 0 or not app.about or bool(app.about.get("scan_distance"))) and any(i.kind == "tiff" for i, _, _ in p.todo)
    return p


_short = lambda v: hashlib.sha1(json.dumps(v, sort_keys=True).encode()).hexdigest()[:12]


def sign(app, p):
    """What the page tells the user by this plan, each part as a short sum. It
    comes back with the press: what the server would decide otherwise by now is
    not begun (changed). Not the colours of the photos: a file that is the same has
    the same, only their names may come later."""
    parts = {"set": p.set, "finish": [sorted(p.finish), sorted(p.prove)], "programs": programs.uses(), "opts": {**p.opts, "lanes": p.paced}, "out": p.out, "way": p.way, "mark": p.marker, "photos": [(i.id, folder, name) for i, folder, name in p.todo]}
    return {k: _short(v) for k, v in parts.items()}


def changed(app, p, seen):
    """Why the press is not for what would be done now: words for the page
    (web/convert.js: other), [] when it is. The files are looked at too: one that
    was saved again or went since it was opened here is another photo."""
    mine = {i.path for i, _, _ in p.todo} | {f for i, _, _ in p.todo for f in p.pages.get(i.id, ())}
    now = sign(app, p)
    again, gone = app.col.again([i for i in app.col.items if i.path in mine])
    early = seen.get("set") == _short(None) and not options.matters((app.about or {}).get("menu"))      # (drawn before the scripts had answered: that is nothing to stop for when they have nothing to say)
    return [k for k in now if seen.get(k) != now[k] and not (k == "set" and early)] + ([f"again:{again}"] if again else []) + ([f"gone:{gone}"] if gone else [])


def call_plan(app, b):
    programs.settle(app)
    safe.look(app)                                   # (what the menu has set meanwhile is said before the press, not only refused by it)
    turn, p = app.sums.work(), None
    try:
        p = plan_of(app, b, turn)
    finally:
        app.sums.done(turn, p.comparing or p.checking or p.proving if p else 0)
    # Folder work belongs to the toolkit: a folder one of its presets
    # looks after is named, so nobody makes a second set by accident.
    owners = app.today.owners({os.path.dirname(i.path) for i in p.items})
    return {**p.public(), "sign": sign(app, p), "renamed": app.renamed.of_plan([] if p.reading else p.elsewhere), "owners": owners, "into": app.today.writes(owners, p.out), "work": _room(app, p), "computer": pace.public()}


def call_ways(app, b):
    """What the page has to know of the modes for this work: what their folders are
    called, which are not offered, the folder for "all in one", what the export folders may be
    called where the photos lie in none (marks; mark: the name that was chosen), and one proposal at
    most: the way of the last conversion like this one, or the export folders when the
    wizard's Auto Mode speaks of them."""
    task, kinds, made = b.get("task"), b.get("kinds") or [], [k for k in b.get("made") or () if k in results.KINDS]
    if task not in DEFAULTS:
        raise Problem("err.internal")
    opts = clean_options(task, b.get("opts"))
    r = {"task": task, "names": {}, "bad": "", "no": ways.cannot(task, opts, kinds), "flat": app.flats.get(task, ""), "subs": {}, "auto": None, "hint": None, "marks": [], "in": None}
    if not app.col or not app.col.scanned:
        return r
    mark, no = ways.clean_mark(b.get("mark")), ""
    try:
        r["names"] = dict(app.ways.ask("names", task, opts, kinds, made=made, mark=mark))
        no = r["names"].pop("no", "")
        if mark and no:
            raise Problem("way.mark_" + no, mark)
        if app.ways.chosen_mark(mark, app.col):
            app._col_changed(app.col)
        if no:                                       # the menu's own name, and not to be had for what is open now
            r["no"], r["in"] = {**r["no"], 6: "way.mark_" + no, 7: "way.mark_" + no}, 0
        else:
            inside = app.ways.ask("place", task, opts, kinds, 6, made=made, mark=mark)
            r["subs"], r["in"] = inside["subs"], len(inside["at"])
        with contextlib.suppress(Problem):           # (an older jxl-photo may not know how to say it: then the name is typed)
            r["marks"] = app.ways.ask("marks", task, opts, kinds, made=made, mark=mark).get("marks", [])
        said = {tuple(x) for x in app.ways.ask("auto", task, opts, kinds, made=made, mark=mark).get("auto", ())}
        r["auto"] = (list(next(iter(said))) if len(said) == 1 else [6, ""]) if said else None
        if b.get("hint") and app.col.done and any(os.path.isdir(p) for p in app.col.picked) or b.get("hint") and app.col._given:
            r["hint"] = _hint(app, task, opts, kinds, r, made)
    except Problem as e:
        if mark and no:
            raise
        r["bad"], r["detail"] = e.key, e.detail
    return r


def _hint(app, task, opts, kinds, r, made=()):
    """{"k": "folder", "n": 2 or None, "out"}: the folder that was chosen for the last conversion like
    this one, from this very folder: else the next day the rest would go somewhere else. Or {"k": "last" or "auto", "n", "sub", "in": how many photos it takes, "of"}. Quiet
    when somebody looks after the folder already, or nothing would be made."""
    items = app.items(kinds, made)
    if app.today.owners({os.path.dirname(i.path) for i in items}):
        return None

    chosen = memory.last_folder(task, app.col.root) if not app.outs.get(task) and not app.flats.get(task) else None
    if chosen and os.path.isdir(chosen["folder"]) and not work.inside(chosen["folder"]) and str(chosen["n"]) not in {str(k) for k in r["no"]} and \
            (chosen["n"] == 2 or os.path.normcase(chosen["folder"]) != os.path.normcase(default_out(app.col, task))):
        return {"k": "folder", "n": chosen["n"], "sub": "", "out": chosen["folder"]}

    def fits(n, sub, mark=""):
        why = {str(k): x for k, x in r["no"].items()}.get(str(n), "")
        if why and not (mark and why.startswith("way.mark_")) or n == 2 and not app.flats.get(task):      # (the menu's name is none here, and that one is another)
            return None
        try:
            if n == 7 and sub not in (app.ways.ask("place", task, opts, kinds, 6, made=made, mark=mark)["subs"] if mark else r["subs"]):
                return None
            p = plan_of(app, {"task": task, "opts": opts, "kinds": kinds, "made": made, "way": {"n": n, "sub": sub, "mark": mark}})
        except Problem:                              # (a name that is none here: nothing is proposed)
            return None
        return {"n": n, "sub": sub, **({"mark": mark} if mark else {}), "in": len(items) - sum(w == "outside" for _, w in p.left), "of": len(items)} if p.todo else None
    last = memory.last_way(task)
    if last:
        h = fits(last["n"], last["sub"], last.get("mark", ""))
        if h:
            return {"k": "last", **h}
    h = fits(*r["auto"]) if r["auto"] else None
    return {"k": "auto", **h} if h and h["in"] < h["of"] else None      # (in: how many lie there; some of them may be made already, or not be taken)


def used(about, task, opts):
    """What "as the scripts' settings say" stands for, by what they say now: the distance of film
    scans, the bits, the compression and the small preview of a TIFF, how a turned photo comes as JPEG. {}: not
    known, or nothing is left to them."""
    a, way = about or {}, {}
    if "scan_distance" in a and (task == "masters" or straight(task, opts, _TIFF)):
        way["scan"] = opts["scan"] if opts.get("scan") is not None else opts["d"] if a["scan_distance"] is None else a["scan_distance"]
    if task == "tiff" and "tiff" in a:
        way.update(bits=opts["bits"] or a["tiff"]["bits"], pack=opts["pack"] or a["tiff"]["pack"], preview=opts["preview"] or a["tiff"].get("preview"))
    if opts.get("format") == "jpeg" and "turned" in a:
        way["turned"] = opts["turned"] or a["turned"]
    return way


class _TIFF:
    kind = "tiff"


def _room(app, p):
    """What the page says by itself about the folder for passing files."""
    at, need = str(work.folder()), passing(p)
    free = work.free(at)
    app.slow = None if "slow" in app.settings["hints"] or not p.todo else work.slow_beside(p.todo[0][0].path)
    return {"need": need, "free": free, "drive": work.drive(at), "short": bool(free and need > free), "slow": app.slow}


def call_out(app, b):
    task = b.get("task")
    if task not in DEFAULTS:
        raise Problem("err.internal")
    if b.get("reset"):
        app.outs.pop(task, None)
        return {}
    if b.get("last"):                                # the one that was proposed (_hint)
        last = memory.last_folder(task, app.col.root) if app.col else None
        if not last or not os.path.isdir(last["folder"]) or work.inside(last["folder"]):
            raise Problem("err.gone")
        (app.flats if last["n"] == 2 else app.outs)[task] = last["folder"]
        return {"out": last["folder"], "n": last["n"]}
    flat = b.get("way") == 2                         # one folder for all of them
    p = app.shell.pick_folder(str(b.get("title") or "")[:120])
    if not p:
        return {"cancelled": True}
    if work.inside(p):                               # it is emptied without asking
        raise Problem("work.not_out")
    at = app.flats if flat else app.outs
    at[task] = own_folder(app.col, task, p)
    return {"out": at[task]}


def call_run(app, b):
    if safe.ask(app):                                # the settings of the scripts are others than the page knew
        raise Problem("run.changed", "set", 409)
    if app.col and not app.col.scanned:              # it would do a part and call it all
        raise Problem("err.scanning")
    if tagging.at_it(app.today.folder):              # (and once more when its folder is put down, below)
        raise Problem("err.tag_on", status=409)
    with app.work_lock:
        if programs.busy():                          # it would begin with one copy and end with another
            raise Problem("prog.busy", status=409)
        programs.before(app)
        app._settle()
        plan = plan_of(app, b, app.sums.work())
        why = changed(app, plan, b["seen"]) if isinstance(b.get("seen"), dict) else []
        if why:                                      # the page plans again, says what is other, and the user presses again
            raise Problem("run.changed", ",".join(why), 409)
        if not plan.todo:
            raise Problem("err.nothing")
        plan.settings = safe.settings()              # for every script of this run, also one that starts late
        if plan.settings is None:
            raise Problem("run.changed", "set", 409)
        try:
            if not plan.way or plan.way["n"] == 2:   # (the others are made one by one, where a photo goes)
                f = plan.out
                while not os.path.exists(f) and os.path.dirname(f) != f:
                    plan.fresh.append(f)
                    f = os.path.dirname(f)
                os.makedirs(plan.out, exist_ok=True)
        except OSError as e:
            raise Problem("err.out", str(e))
        if plan.made and plan.whole and not plan.way and plan.task in ("masters", "pack"):
            plan.keep = results.a_routine_takes(app, app.col, [k for k in ("tiff", "jpeg") if k not in (b.get("made") or ())])
        if app.slow:                                 # it was on the screen, and the user went on
            app._said("slow")
        # Where its JXLs go is put down first, and then it is asked whether somebody marks originals now: a
        # window that is about to does the same the other way round (tagging.py: at_it).
        plan.place = jxl_places.begin(jxl_places.of_plan(plan, time.time()))
        try:
            if tagging.at_it(app.today.folder):
                raise Problem("err.tag_on", status=409)
            if plan.place is None and origin.allowed():
                raise Problem("today.no_notes")
            app.compare.paused, plan.carried = True, carried(app, plan)
            app.sums.rest()                          # (nobody waits for them now)
            app.compare.gone()                       # (what its programs held is free to this run, whose room is reckoned once)
            app.run = Run(plan, app._run_event)
        except BaseException:                        # it never began
            app.compare.paused = False
            jxl_places.end(plan.place, look=True)
            for f in sorted(plan.fresh, key=len, reverse=True):
                with contextlib.suppress(OSError):
                    os.rmdir(f)
            raise
    app.shell.progress("run", 0.0)
    return app.run.public()


def call_control(app, b):
    if not app.run:
        raise Problem("err.gone")
    what = b.get("do")
    if what in ("pause", "resume", "cancel"):
        getattr(app.run, what)()
    elif what == "cancel_now":                       # a word of its own, so a double click on Stop is not that
        app.run.cancel(now=True)
    elif what == "pace":
        app.run.change(b)
    return app.run.public()


def _log(app, b):
    """The log of one photo of the run, else the first there is."""
    if not app.run:
        return ""
    mine = [f["log"] for f in app.run.failed + app.run.notes + app.run.kept if f["id"] == b.get("id") and f["log"]]
    return (mine or app.run.log_files() or [""])[0]


CALLS = (Call("plan", call_plan), Call("ways", call_ways), Call("out", call_out), Call("run", call_run, beside=False), Call("control", call_control))
PLACES = (Place("out", lambda app, b: app.run and app.run.plan.out), Place("log", _log, "log"),
          Place("result", lambda app, b: app.run and app.run.outputs.get(b.get("id")), "photo"))
