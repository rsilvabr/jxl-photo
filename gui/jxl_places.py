"""Where JXLs of originals were put: by Convert, and by the lines of Sync that name a folder
of their own (modes 0 and 2). A small file of the window's own (jxl_places.json), which
nothing but this module writes. History lets go of what is old, or is cleared; a list
names another folder one day; this file keeps the places all the same. What it is for:
photo-origin-tag writes into an original only when no JXL is known that was made from it
as it is now (converted.py asks the places, tagging.py says why).

It holds places, not photos:

    {"schema": 1, "lost": 0, "older": [], "places": [{"folder", "disk", "real", "of": [
        {"src": the folder of the photos, "id": its own number, "how", "to": where in the folder,
         "names", "kinds": ["tiff", "jpeg"], "by": "" for Convert, else the preset,
         "since", "until": the end of the last run, null when nobody knows it,
         "busy": {the runs that are at it now: when they began}}]}]}

how, for a photo in src or below it:

    tree      in the same folders below folder\\to
    flat      right in folder\\to
    line      one of the two: a line of a list, whose preset may have changed since
    dir       in folder\\to, and only what lies right in src
    ask       anywhere in the folder: the entry can't say where. here: right in it

older: what a window of an earlier version has left in History and in its notes, and is in here.
names: null for all of them, a few names (without their ending), or "some": then a JXL of
that name is asked whose it is.

A place is a folder on a disk: another disk under the same letter is another place (disk:
its number, real: where the folder really lies, for a letter or a link that leads
elsewhere). The same place again is the same entry, so the file grows with the folders
there are, not with the runs.

**An entry says that JXLs were put there, and stays when they are there no more**: moved, renamed,
deleted, nobody can tell which (converted.py). It leaves only when this program knows why: the run
that noted it has put nothing there (end), or a later run has made the same photos anew and noted
where, and there are many of those (tidy). Whatever the photos' own folder is called now, it is known
by the number Windows keeps for it, else by its name.

It is written before the first JXL is made, whole or not at all. No file yet: what
History and the window's notes of the lines (lines.json, counts.json) still know begins it.
One that is broken can't be mended; what was made until then is not known any more
("lost"), and a copy of it stays beside it. Whoever deletes it begins anew.
"""
import contextlib
import ctypes
import json
import os
import shutil
import time
import uuid

from . import paths, ways

SCHEMA = 1
NAMES, GONE = 50, 500                                # single photos by name in one entry; places that are gone, before those that a later run has replaced leave
TASKS = {"masters": ("tiff", "jpeg"), "pack": ("jpeg",)}
KINDS = ("tiff", "jpeg")
PHOTOS = (".tif", ".tiff", ".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".jxl")
HOW = ("tree", "flat", "line", "dir", "ask", "here")


def file():
    return paths.data_dir() / "jxl_places.json"


def norm(p):
    return os.path.normcase(os.path.normpath(p))


# --- which disk ------------------------------------------------------------------------------------

def disk_of(folder):
    """(the number of the disk that holds this folder, or would; where it really lies). No number:
    the disk is away, does not answer, or has none."""
    real, d = norm(os.path.realpath(folder)), os.path.abspath(folder)
    while True:
        try:
            return os.stat(d).st_dev & 0xFFFFFFFF or None, real
        except (FileNotFoundError, NotADirectoryError):
            if os.path.lexists(d) or os.path.dirname(d) == d:      # a link that leads nowhere; no such letter
                return None, real
            d = os.path.dirname(d)
        except (OSError, ValueError):
            return None, real


def letters():
    """The drives that are there, but for those of the network: one that is off takes half a minute to say so.
    JXLGUI_LETTERS: for the tests, which ask none but these (the packed program doesn't know it)."""
    if os.name != "nt":
        return []
    k, some = ctypes.WinDLL("kernel32"), "" if paths.FROZEN else os.environ.get("JXLGUI_LETTERS", "")
    bits = k.GetLogicalDrives()
    return [c + ":" for n, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if bits >> n & 1 and (not some or c in some) and k.GetDriveTypeW(c + ":\\") != 4]


def where_now(p, drives):
    """(the folder of a place, or the same on its disk when that has another letter now; "" when its own disk
    is there, "away", "other": something else has its letter). For a place whose disk was noted. drives: {} the
    first time; each drive is asked its number once."""
    now, (drive, rest) = disk_of(p["folder"]), os.path.splitdrive(p["folder"])
    if now == (p["disk"], p["real"]):
        return p["folder"], ""
    if not drives:
        drives.update({c: disk_of(c + os.sep)[0] for c in letters()} or {"": None})
    for c, n in drives.items() if drive[1:] == ":" else ():
        if n == p["disk"] and c != drive.upper() and os.path.isdir(c + rest):
            return c + rest, ""
    return p["folder"], "away" if now[0] is None else "other"


def _empty(folder):
    """Is it known that not one JXL lies in it, or below it?"""
    if disk_of(folder)[0] is None:
        return False
    todo = [folder]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    if e.name.lower().endswith(".jxl"):
                        return False
                    if e.is_dir():
                        todo.append(e.path)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return False
    return True


def newest(folder):
    """The date of the newest JXL in it, or below it: until then JXLs were put there. 0: there is none, or nobody can say."""
    at, todo = 0, [folder]
    while todo:
        with contextlib.suppress(OSError), os.scandir(todo.pop()) as it:
            for e in it:
                if e.is_dir():
                    todo.append(e.path)
                elif e.name.lower().endswith(".jxl"):
                    at = max(at, e.stat().st_mtime)
    return min(at, time.time())


# --- who is at it ------------------------------------------------------------------------------------

def _born(pid):
    """When this process began; 0: there is none (any more), None: that can't be told."""
    try:
        k, t = ctypes.WinDLL("kernel32", use_last_error=True), (ctypes.c_uint64 * 4)()
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return 0 if ctypes.get_last_error() == 87 else None
        try:
            at = [ctypes.byref(t, 8 * n) for n in range(4)]
            return (0 if t[1] else t[0]) if k.GetProcessTimes(ctypes.c_void_p(h), *at) else None
        finally:
            k.CloseHandle(ctypes.c_void_p(h))
    except (AttributeError, OSError, ValueError):
        return None


def new_run():
    """The word for a run of this window."""
    return f"{os.getpid()}-{_born(os.getpid()) or 0}-{uuid.uuid4().hex[:8]}"


def alive(run):
    """Is the window of this run still there? "Can't tell" is yes. (One of an earlier version is known by its number alone.)"""
    try:
        pid, born = map(int, run.split("-")[:2])
    except ValueError:
        return False
    now = _born(pid)
    return now is None or now != 0 and born in (0, now)


# --- the file ------------------------------------------------------------------------------------------

def _good(d):
    return isinstance(d, dict) and d.get("schema") == SCHEMA and _number(d.get("lost")) and isinstance(d.get("places"), list) and all(map(_place, d["places"])) and \
        isinstance(d.get("older", []), list) and all(isinstance(x, str) for x in d.get("older", []))


def _number(x):
    return type(x) in (int, float) and x == x and abs(x) != float("inf")


def _place(p):
    text = lambda *some: all(isinstance(x, str) for x in some)
    return isinstance(p, dict) and text(p.get("folder"), p.get("real")) and os.path.isabs(p["folder"]) and (p.get("disk") is None or type(p["disk"]) is int) and isinstance(p.get("of"), list) and all(
        isinstance(s, dict) and text(s.get("src"), s.get("how"), s.get("to"), s.get("by"), s.get("id", "")) and s["how"] in HOW and isinstance(s.get("kinds"), list) and isinstance(s.get("busy"), dict)
        and (s.get("names") in (None, "some") or isinstance(s.get("names"), list) and text(*s["names"])) and _number(s.get("since")) and (s.get("until") is None or _number(s["until"])) for s in p["of"])


def read():
    """The whole of it, for whoever only reads. OSError, ValueError: nobody can say what is in it."""
    d = paths.load_json(file())
    if not d and not os.path.lexists(file()):
        return _before()
    if not _good(d):
        raise ValueError("jxl_places.json")
    return d


def _change(put=lambda d: None):
    """put(all of it), written. False: it could not be, and nothing changed."""
    def do(d):
        if not _good(d):
            there = os.path.lexists(file())
            if there:                                # (it can be read, and is no such file)
                shutil.copyfile(file(), file().with_suffix(".broken"))
            d = _lost() if there else _before()
        for p in d["places"]:
            for s in p["of"]:
                for run in [r for r in s["busy"] if not alive(r)]:       # its window is gone, and its end is not known: before now
                    began = s["busy"].pop(run)
                    s["until"] = max(s["until"] or 0, began if _number(began) else 0, newest(p["folder"]) or (time.time() if s["by"] else 0))
        put(d)
        return d
    return bool(paths.update_json(file(), do, _lost))


def _lost():
    return {**_before(), "lost": time.time()}


def start():
    """Is there a file that can be read? Before anything goes by it: when the window begins, before History
    lets go of something, at each look. What a window of an earlier version has done since (its entries in
    History and its notes name no place here) comes into it, too."""
    try:
        d = paths.load_json(file())
        if not _good(d):
            return _change()
        late, seen = _older_window(set(d.get("older", ())))
    except (OSError, ValueError):
        return _change()
    if not late:
        return all(alive(r) for p in d["places"] for s in p["of"] for r in s["busy"]) or _change()
    return _change(lambda d: (_put(d, late), d.update(older=seen)))


def _older_window(had=()):
    """([(folder, source)], what stands there) of the conversions that no window with this file began: such an
    entry of History, such a note, names no place. had: those that are in the file already."""
    from . import begun, memory
    runs = {str(r["id"]): r for r in memory._runs(paths.load_json(memory.file())) if r["kind"] == "convert" and "put" not in r}
    notes = {note: r for r, note in begun.untold(names=True) if "put" not in r}
    return [x for k, r in runs.items() if k not in had and not made_nothing(r) for x in of_run(r)] + [x for note, r in notes.items() if note not in had for x in _of_note(r, note)], sorted({*runs, *notes})


def _of_note(r, note):
    """The same of the note of a run (begun.py), whose name has the number of its window ("w123-...json")."""
    return [(f, {**s, "until": None, "busy": {f"{note[1:].split('-')[0]}-0-{note[-10:-5]}": s["since"]}}) for f, s in of_run(r)]


def begin(work):
    """Before the first JXL. work: [(folder, source)] (of_run, of_line). The word for end(), "" when there is
    nothing to put down; None: it could not be written."""
    run = new_run() if work else ""
    return run if not work or _change(lambda d: _put(d, [(f, {**s, "until": None, "busy": {run: time.time()}}) for f, s in work])) else None


def end(run, at=None, look=False):
    """That run is over. False: nobody knows of it, or it could not be written. look: it may have made nothing.
    Then its folders are looked into: where no JXL lies nothing was put, and what this run noted first goes again."""
    if not run:
        return False
    met, bare = [], set()
    if look:
        try:
            bare = {_at(p) for p in read()["places"] if any(run in s["busy"] for s in p["of"]) and _empty(p["folder"])}
        except (OSError, ValueError):
            pass

    def put(d):
        for p in d["places"]:
            for s in [s for s in p["of"] if run in s["busy"]]:
                met.append(s["busy"].pop(run))
                first = s.pop("first", None)
                if _at(p) not in bare:
                    s["until"] = max(s["until"] or 0, at or time.time())
                elif first == run and not s["busy"]:
                    p["of"].remove(s)
        d["places"] = [p for p in d["places"] if p["of"]]
    return _change(put) and bool(met)


def _at(p):
    return norm(p["folder"]), p["disk"], p["real"]


def add(work):
    """Places where JXLs were seen, or of a run that is over."""
    return not work or _change(lambda d: _put(d, work))


def _put(d, work):
    """Into the entries: what is there already gets the later end and the names."""
    from . import switches
    at = {_at(p): p for p in d["places"]}
    of = {k: {(_key(s), s.get("id", "")): s for s in p["of"]} for k, p in at.items()}
    seen = {}
    for folder, new in work:
        folder = os.path.normpath(folder)
        if folder not in seen:
            seen[folder] = disk_of(folder)
        k = norm(folder), *seen[folder]
        if k not in at:
            at[k] = {"folder": folder, "disk": k[1], "real": k[2], "of": []}
            of[k] = {}
            d["places"].append(at[k])
        id_ = switches.number(new["src"]) if new["src"] else ""
        id_ = id_ if id_ and ":" in id_ else ""
        s = of[k].get((_key(new), id_)) or of[k].get((_key(new), ""))      # (another folder has that name now: the photos of the one from then are known by its number)
        if s is None:
            s = of[k][_key(new), id_] = {**new, "names": _some(new["names"]), "busy": dict(new["busy"]), "id": id_, **{"first": r for r in new["busy"]}}
            at[k]["of"].append(s)
            continue
        s["names"] = None if None in (s["names"], new["names"]) else "some" if "some" in (s["names"], new["names"]) else _some(s["names"] + new["names"])
        s["since"], s["by"], s["id"] = min(s["since"] or new["since"], new["since"] or s["since"]), new["by"], id_ or s.get("id", "")
        if not new["busy"]:
            s["until"] = None if new["until"] is None else max(s["until"] or 0, new["until"])
            s["busy"] = {r: t for r, t in s["busy"].items() if "-0-" not in r}        # (the end of a run of an earlier version, by its entry in History)
        s["busy"].update(new["busy"])


def _key(s):
    return norm(s["src"]) if s["src"] else "", s["how"], norm(s["to"]) if s["to"] else "", *sorted(s["kinds"])


def _some(names):
    if not isinstance(names, list):
        return names
    names = sorted(set(map(os.path.normcase, names)))
    return names if len(names) <= NAMES else "some"


def tidy():
    """Too many places that are gone, each from its own disk: the oldest leave whose photos a later run has made anew.
    That one holds them back by itself, wherever its JXLs go."""
    try:
        d = read()
    except (OSError, ValueError):
        return
    if len(d["places"]) <= GONE:
        return
    of = {}
    for p in d["places"]:
        for s in p["of"]:
            if s["names"] is None and s["until"] and s["src"]:
                of.setdefault(norm(s["src"]), []).append((p, s))
    anew = lambda p, s: any(q is not p and x.get("id") == s.get("id") and x["until"] > (s["until"] or s["since"]) and set(s["kinds"]) <= set(x["kinds"]) and (x["how"] in ("tree", "flat", "line") or x["how"] == s["how"] == "dir") for q, x in of.get(norm(s["src"]) if s["src"] else "", ()))
    gone = [p for p in d["places"] if p["disk"] is not None and not any(s["busy"] for s in p["of"]) and disk_of(p["folder"]) == (p["disk"], p["real"]) and not os.path.lexists(p["folder"])]
    old = sorted((p for p in gone if all(anew(p, s) for s in p["of"])), key=lambda p: max(s["until"] or s["since"] for s in p["of"]))
    old = {_at(p) for p in old[:max(0, len(gone) - GONE)]}
    if old:
        _change(lambda d: d.update(places=[p for p in d["places"] if _at(p) not in old or any(s["busy"] for s in p["of"])]))


# --- what goes into it -----------------------------------------------------------------------------------

def _source(src, how, kinds, by="", to="", names=None, since=0.0, until=None, busy=None):
    return {"src": src, "id": "", "how": how, "to": to, "names": names, "kinds": list(kinds), "by": by, "since": since or until or 0.0, "until": until, "busy": busy or {}}


def made_nothing(r):
    """Has this conversion put no JXL anywhere, by its record? One that was cut can't say."""
    return r.get("ok") == 0 and not r.get("skipped") and not r.get("cut")


def _is_photo(p):
    return not os.path.isdir(p) and (os.path.isfile(p) or os.path.splitext(p)[1].lower() in PHOTOS)


def of_run(r, folders=()):
    """[(folder, source)] of a conversion, by its record (memory.py). folders: [(the folder of the photos, that of
    their JXLs)], where the plan is known: for the modes, which find their own places."""
    folder, start, task = r.get("folder"), r.get("from"), r.get("task")
    if r.get("kind") != "convert" or not isinstance(task, str) or task not in TASKS or not isinstance(folder, str) or not os.path.isabs(folder):
        return []
    asked, way = r.get("asked") if isinstance(r.get("asked"), dict) else {}, r.get("way")
    some, given, n = asked.get("picked"), asked.get("given"), way.get("n") if isinstance(way, dict) else None
    kinds = [k for k in TASKS[task] if not isinstance(asked.get("kinds"), list) or k in asked["kinds"]]
    if not kinds:
        return []
    known = isinstance(some, list) and some and all(isinstance(p, str) for p in some) and asked.get("picked_n", len(some)) == len(some)
    at = {"since": r["at"] if _number(r.get("at")) else 0.0, "until": r["end"] if _number(r.get("end")) else None}
    if at["until"] is None and "spent" in r and at["since"]:      # over, and of an earlier version, that noted no end. (What it made something of was there before it began)
        at["until"] = at["since"] + (r["spent"] if _number(r["spent"]) else 0)
    if n not in (None, 2):
        start = start if isinstance(start, str) and os.path.isabs(start) else ""
        if folders:
            return [(b, _source(a, "dir", kinds, **at)) for a, b in dict.fromkeys(folders)]
        l = r.get("folders")
        return [(f, _source(start, "here", kinds, **at)) for f in (l if isinstance(l, list) and l else [folder]) if isinstance(f, str) and os.path.isabs(f)]
    if not known:
        return [(folder, _source(start if isinstance(start, str) and os.path.isabs(start) else "", "ask", kinds, **at))]
    out, given, one = [], given if isinstance(given, str) else "", {}
    pick = ways.Pick(some, given)
    for p in some:
        if not _is_photo(p):
            out.append((folder, _source(p, "flat" if n == 2 else "tree", kinds, to="" if n == 2 else ways.top_rel(p, pick.alone), **at)))
        else:                                        # (many of one folder are one entry)
            one.setdefault((os.path.dirname(p), "" if n == 2 else ways.single_rel(p, pick.root, given)), []).append(os.path.splitext(os.path.basename(p))[0])
    return out + [(folder, _source(a, "dir", kinds, to=to, names=names, **at)) for (a, to), names in one.items()]


def of_plan(p, at):
    """The same of a conversion that is about to begin."""
    asked = {**(getattr(p, "asked", None) or {})}
    asked["picked_n"] = len(asked.get("picked") or ())
    return of_run({"kind": "convert", "task": p.task, "at": at, "from": p.source, "folder": p.out, "way": p.way, "asked": asked}, [(os.path.dirname(it.path), f) for it, f, _ in p.todo] if p.way and p.way["n"] != 2 else ())


def of_line(kinds, by, src, dst, mode, at, until=None):
    """[(folder, source)] of a line of a list; none when its mode finds its own place (on_disk.py)."""
    if mode not in (0, 2) or not dst or not src or not os.path.isabs(dst) or not os.path.isabs(src):
        return []
    if _is_photo(src):
        return [(dst, _source(os.path.dirname(src), "dir", kinds, by, names=[os.path.splitext(os.path.basename(src))[0]], since=at, until=until))]
    return [(dst, _source(src, "line", kinds, by, since=at, until=until))]


def of_preset(p, at, until=None, on=lambda n: True):
    """The same of the lines of a preset that makes JXLs of TIFFs or JPEGs. on: which of them, by their numbers."""
    if p.get("dest") != "jxl" or p.get("origin") not in KINDS:
        return []
    return [x for n, r in enumerate(p["rows"], 1) if on(n) for x in of_line([p["origin"]], p["name"], r["src"], r["dst"], r["mode"], at, until)]


# --- what was known before there was this file ----------------------------------------------------------------

def _before():
    """A first one: of History, of the notes of the runs that nobody has brought there yet, and of what is
    known of the lines. OSError: one of them can't be read now. One that is broken: what stood in it is lost."""
    from . import memory, switches, today
    d, lost = {"schema": SCHEMA, "lost": 0, "places": []}, 0

    def of(file):
        nonlocal lost
        try:
            return paths.load_json(file)
        except ValueError:
            lost = time.time()
            return {}
    runs, work = memory._runs(of(memory.file())), []
    for r in runs:
        work += of_run(r) if "put" in r and not made_nothing(r) else []
    try:
        late, d["older"] = _older_window()
    except ValueError:                               # (said above: lost)
        late = []
    known, folders = {}, lambda x: x if isinstance(x, dict) else {}
    for r in runs:
        if r["kind"] == "run":
            known.update({(str(r.get("from")), r["task"], k): {"at": r["at"]} for k in r.get("lines") or ()})
    for kit, entry in folders(of(switches.file()).get("folders")).items():
        for preset, x in folders(entry).items():
            known.update({(kit, preset, k): {} for k in [*(folders(x).get("known") or ()), *folders(folders(x).get("off"))] if isinstance(k, str)})
    for kit, entry in of(today.counts_file()).items():
        for preset, x in folders(folders(entry).get("counts")).items():
            known.update({(kit, preset, k): {} for k in folders(folders(x).get("lines"))})
        for preset, x in folders(folders(entry).get("lines")).items():
            known.update({(kit, preset, k): folders(v) for k, v in folders(x).items()})
    kinds = {}
    for (kit, preset, k), x in known.items():
        part = k.split("|")                          # (lines.py: key)
        had = [x[c] for c in ("same", "over", "todo") if type(x.get(c)) is int and (c != "todo" or x.get("ran"))]
        if len(part) != 6 or not part[2].isdecimal() or had and not any(had):
            continue
        if (kit, preset) not in kinds:
            kinds[kit, preset] = _kinds(kit, preset)
        at = max((x[c] for c in ("at", "upto") if _number(x.get(c))), default=None)
        at = at and (newest(part[1]) if part[1] else 0) or at        # (that was a look, maybe: what waited then must not read as older than its JXL)
        work += of_line(kinds[kit, preset], preset, part[0], part[1], int(part[2]), at or 0.0, at) if kinds[kit, preset] else []
    _put(d, work + late)
    d["lost"] = lost
    return d


def _kinds(kit, preset):
    """Of what that preset makes JXLs, by its settings; one that is gone: maybe of both."""
    from . import toolkit
    try:
        with open(toolkit.presets_file(toolkit.own() if kit == "own" else kit), encoding="utf-8-sig") as f:
            s = json.load(f)["presets"][preset]
        origin = s.get("last_origin_format") or "tiff"
        return [origin] if origin in KINDS and (s.get("last_dest_format") or "jxl") == "jxl" else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return list(KINDS)
