"""Whose JXL is that? A run by dates replaces a JXL that is older than its photo
and says nothing about who made it. A routine made in the window never does: each
JXL that one of its steps would replace is asked first, at the look and again right
before the step starts. One that does not say itself that it was made here of that
photo is somebody's, and so is one that can't be read.

The marks are read by jxl-photo's own functions (probe.py: whose). Nothing here
writes, and no photo is opened for more than its marks.
"""
import hashlib
import os
import re
import threading

from . import engine
from .lines import norm

TIFFS, JPEGS = (".tif", ".tiff"), (".jpg", ".jpeg")
# {task: (what it reads, the answers of the probe that are ours)}. Not there: packed
# JPEGs, for that step replaces nothing; it names the photo as needing a look.
REPLACES = {"archive_tiff": (TIFFS, ("mine", "jpeg")), "derive_jxl": ((".jxl",), ("copy",))}
NAMED = 60                                           # how many are kept by name
SUMS = "checksums.md5"                               # beside packed JPEGs, by the scripts
_proven, _pen = {}, threading.Lock()                 # {(a JXL, its size and date, its photos): whose it is}: read once, but for one that could not be read


def forget(files, below=()):
    """These JXLs got another note, and can have the size and date they had (convert.py: forget): what they said holds no more.
    below: and all that lie in these folders."""
    files, tops = {norm(f) for f in files}, tuple(norm(f).rstrip("\\") + "\\" for f in below)
    with _pen:
        for k in [k for k in _proven if (f := norm(k[1] if k[0] == "says" else k[0])) in files or f.startswith(tops)]:
            del _proven[k]


def names(stem):
    """The names a photo can have whose result is called so: its own, and that of the scan it is a page of."""
    return dict.fromkeys((stem, re.sub(r"(_page\d+)?(_thumbnail)?$", "", stem)))


def ask(files):
    """Of each [JXL, [photos]] what the probe says of it, in the same order."""
    keys = []
    for f, photos in files:
        s = os.stat(f)
        keys.append((f, s.st_size, s.st_mtime_ns, tuple(photos)))
    new = [i for i, k in enumerate(keys) if k not in _proven]
    for i in range(0, len(new), 300):
        part = new[i:i + 300]
        said = engine.probe.ask(op="whose", files=[[files[j][0], list(files[j][1])] for j in part])["whose"]
        with _pen:
            _proven.update({keys[j]: x for j, x in zip(part, said, strict=True) if x != "unread"})      # (a program that holds it lets go of it: the next look asks again)
    return [_proven.get(k, "unread") for k in keys]


def says(files):
    """Of each [a result, a photo of its name], what the result says (probe.py: says): "own", "other" or ""."""
    keys = []
    for f, photo in files:
        s = os.stat(f)
        try:
            at = os.stat(photo).st_mtime_ns          # (its capture time counts)
        except OSError:
            at = 0
        keys.append(("says", f, s.st_size, s.st_mtime_ns, photo, at))
    new = [i for i, k in enumerate(keys) if k not in _proven]
    for i in range(0, len(new), 300):
        part = new[i:i + 300]
        said = engine.probe.ask(op="says", files=[list(files[j]) for j in part])["says"]
        with _pen:
            _proven.update({keys[j]: x for j, x in zip(part, said, strict=True)})
    return [_proven[k] for k in keys]


# What a folder of results of each work holds, and the photos these can have been made from. Not there:
# copies, of whatever kind, say nothing of where they come from.
MADE_OF = {"archive_tiff": (".jxl", TIFFS), "restore_tiff": (".tif", (".jxl",)), "archive_jpeg": (".jxl", JPEGS)}
WRITTEN = (".jxl", ".tif", ".tiff", ".jpg", ".jpeg", ".jpe", ".jfif", ".png")


def all_of(task, source, folder, d=None, packed=lambda: False):
    """Was every photo in this folder of results made of a photo of this source by this kind of work, with the
    folders below it as they are there? False also when nobody can say it. d: the distance masters are to be
    made at; one that says another is no such work, for two distances never lie in one folder (without loss is
    fine at any: scans are kept so). packed: is it known of JPEGs, which carry no mark (make.py: _ours)?"""
    if task not in MADE_OF or task == "archive_jpeg" and not packed():
        return False
    end, ends = MADE_OF[task]
    some = []

    def bad(e):
        raise e
    try:
        for top, below, files in os.walk(folder, onerror=bad):
            below[:] = [x for x in below if not os.path.isjunction(os.path.join(top, x))]
            at = os.path.normpath(os.path.join(source, os.path.relpath(top, folder)))
            for n in files:
                stem, e = os.path.splitext(n)
                if n.lower() == SUMS and task != "archive_jpeg":
                    return False
                if e.lower() not in WRITTEN:         # (what a program of the system or of a cloud has put there)
                    continue
                if e.lower() != end:
                    return False
                some.append((os.path.join(top, n), [os.path.join(at, s + x) for s in names(stem) for x in ends]))
        if task == "archive_jpeg":
            return all(x == "jpeg" for x in ask(some))
        for i in (0, *range(1, len(some), 300)):     # (one first: whose folder it is mostly shows by that)
            part = some[i:i + (300 if i else 1)]
            said = iter(says([(f, p) for f, photos in part for p in photos]))
            if not all([any([next(said) == "own" for _ in photos]) for _, photos in part]):
                return False
            if part and task == "archive_tiff" and d is not None:
                was = [(s.st_size, s.st_mtime_ns) for s in (os.stat(f) for f, _ in part)]
                if any(x not in (None, "jpeg", 0, d) for x, _ in engine.probe.ask(op="distances", files=[f for f, _ in part], was=was, prove=False, within=0)["distances"]):
                    return False
    except (OSError, RuntimeError, KeyError, ValueError):
        return False
    return True


def older(source, output, ends):
    """[(JXL, [photos])]: the results that are older than a photo of their name.
    Rather one too many than one too few: which of them the script replaces is its
    own matter. A folder that can't be read is an OSError."""
    out, todo = [], [""]
    while todo:
        rel, there, photos = todo.pop(), {}, {}
        try:
            with os.scandir(os.path.join(output, rel)) as it:
                for e in it:
                    if e.name.lower().endswith(".jxl"):
                        there[e.name.lower()[:-4]] = e.path
            with os.scandir(os.path.join(source, rel)) as it:
                for e in it:
                    stem, end = os.path.splitext(e.name.lower())
                    if e.is_dir():
                        todo.append(os.path.join(rel, e.name))
                    elif end in ends:
                        photos.setdefault(stem, []).append(e.path)
        except (FileNotFoundError, NotADirectoryError):
            continue                                 # no folder of results, or it has gone from the photos: nothing is replaced in it
        for stem, f in there.items():
            some = [p for n in names(stem) for p in photos.get(n, ())]
            try:
                if some and any(os.stat(p).st_mtime_ns > os.stat(f).st_mtime_ns for p in some):
                    out.append((f, some))
            except FileNotFoundError:
                continue
    return out


def theirs(p):
    """What stands in the way of this preset of a routine: {"n", "files": somebody's
    JXLs where it would replace one, "unread": the folder, when nobody can say}; None:
    nothing does. A preset of the user's own is never asked."""
    task = (p.get("made") or {}).get("task")
    if task not in REPLACES:
        return None
    ends, good = REPLACES[task]
    files, dim = [], ""
    for r in p["rows"]:
        try:
            old = older(r["src"], r["dst"], ends)
            said = ask(old)
            files += [f for (f, _), x in zip(old, said, strict=True) if x not in good and x != "unread"]
            dim = dim or r["dst"] if "unread" in said else dim
        except Exception:                            # whatever it was: what is not known is not ours
            return {"n": 0, "files": [], "unread": r["dst"]}
    return {"n": len(files), "files": sorted(files)[:NAMED], "unread": ""} if files else {"n": 0, "files": [], "unread": dim} if dim else None


def in_list(folder, p, numbers):
    """The same of a list made in the window (lists.py), for these of its lines, in every way
    its photos can go: what each would replace says the scripts' own plan of it (rows.py)."""
    from .lists import Planner
    if p["ours"] not in REPLACES or not numbers:
        return None
    good, asks = REPLACES[p["ours"]][1], Planner()
    try:
        r, _ = asks.ask(folder, op="replaced", preset=p["name"], numbers=numbers)
        said = ask(r["files"])
        files = [f for (f, _), x in zip(r["files"], said, strict=True) if x not in good and x != "unread"]
        dim = r["unread"] or next((os.path.dirname(f) for (f, _), x in zip(r["files"], said, strict=True) if x == "unread"), "")
    except Exception:                                # as above: what is not known is not ours
        files, dim = [], p["rows"][numbers[0] - 1]["src"]
    finally:
        asks.close()
    return {"n": len(files), "files": sorted(files)[:NAMED], "unread": "" if files else dim} if files or dim else None


def is_theirs(x):
    """An answer of theirs() as it was kept in a file. One that is broken still stands in the way."""
    if not x:
        return None
    ok = isinstance(x, dict) and type(x.get("n")) is int and isinstance(x.get("files"), list) and all(isinstance(f, str) for f in x["files"]) and isinstance(x.get("unread"), str)
    return x if ok and (x["n"] and x["files"] or x["unread"]) else {"n": 0, "files": [], "unread": "?"}


def shown(p, x):
    """For the page: how many, the first ones by their place in the folder of results, and the folder when nobody can say."""
    if not x:
        return None
    at = p["rows"][0]["dst"] if p and p["rows"] and not p.get("ours") else ""       # (a list has many folders: there the whole path)
    inside = lambda f: f[len(at):].lstrip("\\/") if at and norm(f).startswith(norm(at) + os.sep) else f
    return {"n": x["n"], "names": [inside(f) for f in x["files"][:5]], "unread": at or p["rows"][0]["src"] if x["unread"] == "?" and p and p["rows"] else x["unread"]}


def packed_here(f):
    """Is this packed JPEG, whose JPEG is gone, the very file that the scripts made
    here? It has no marks; their record of it lies beside it."""
    try:
        with open(os.path.join(os.path.dirname(f), SUMS), encoding="utf-8", errors="replace") as t:
            said = [(k.strip().lower(), v.lower()) for v, _, k in (ln.partition(" ") for ln in t)]
        want = {v for k, v in said if k == os.path.basename(f).lower() + ".jxl-md5"}
        with open(f, "rb") as t:
            return bool(want) and hashlib.file_digest(t, "md5").hexdigest() in want
    except OSError:
        return False
