"""Which lines of the folder lists are switched off, by jxl-photo folder and
preset: the window's own file (lines.json). The user's lists and presets are
never written.

A switch is for a unit. In a list written by hand that is a line (lines.key).
In a list that a program writes it is an **event**: the deepest folder that holds
both where a line reads and where it writes (`event`). Whatever lines an event
has today or tomorrow, a folder or single photos, are off with it, and so is a
line that reads inside or around an event that is off. Where no such folder can
be told, or it holds everything the list ever named, the line stays a line and
has no switch: there is only the one of the whole preset (`fixed`).

**What somebody switched off stays off until somebody switches it on.** No list
that got other lines, was cut or emptied, or whose program failed forgets it:
only `turn()` takes anything off this file, and only for the user. A folder that
got another name, or another place on its drive, is still off: Windows keeps a
number for it (`number`, `follow`). A number counts only when the folder that had
it is gone, or has another one now: a cloned disk keeps the numbers of the first.
Where there is no number, off is kept by the name, and `lost()` names what is gone
while something new came. What a list that is not written yet will have off is asked
of the same function (`will`: the page of the folder lists).

    {"schema": 2, "folders": {folder: {preset: {
        "all": false,                       the whole preset is off, and what its list gets later
        "off": {unit: {"src", "ids", "was", "gone"}},     its folder; the numbers of that; the name under which it was
                                            switched off, when that is another one; gone: "", "now", or "said" once a run has named it beside something new
        "known": [units] or null}}}}        what was in its list already: another one is "new"; null: not begun

Nothing is guessed. No file: nothing was ever switched off, unless the window
knows better (`had`). A file that can't be read, that is broken or of another
version: `Unread`, and whoever is about to run something starts nothing until
the user has answered (reset()). It is written whole or not at all, and what
can't be written is not switched.
"""
import copy
import ctypes
import functools
import json
import os
import threading
import time
from pathlib import Path

from . import paths

SCHEMA = 2
_pen = threading.Lock()


class Unread(Exception):
    """What was switched off can't be told."""


class NotWritten(Exception):
    """The file could not be written: everything is as it was."""


def file():
    return paths.data_dir() / "lines.json"


def stamp():
    try:
        s = os.stat(file())
        return s.st_mtime_ns, s.st_size, s.st_ino
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return "?"


def vanished():
    """Is there no file, though there was one? (Its lock is made with it, and stays.)"""
    return not file().exists() and file().with_suffix(".lock").exists()


def _load():
    """The whole file. {} when there is none."""
    for n in range(10):
        try:
            d = json.loads(file().read_bytes().decode("utf-8"))
            break
        except (FileNotFoundError, NotADirectoryError):
            return {}
        except (ValueError, RecursionError) as e:
            raise Unread(f"broken: {e}"[:200])
        except OSError as e:                         # another program holds it for an instant
            if n == 9:
                raise Unread(str(e)[:200])
            time.sleep(0.05)
    if not isinstance(d, dict) or type(d.get("schema")) is not int or d["schema"] != SCHEMA or set(d) != {"schema", "folders"} or not isinstance(d["folders"], dict):
        raise Unread("not a file this version knows")
    return d["folders"]


# --- a folder's own number ---------------------------------------------------------------------

def number(path):
    """The number Windows keeps for this folder or file: it stays through a new
    name and a move on the same drive. "?": it is there, but has none that lasts
    (the network, a drive that is not NTFS); None: it is not there, on a drive
    that is; "": that can't be told."""
    drive = os.path.splitdrive(path)[0] + os.sep
    try:
        s = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None if drive != os.sep and os.path.isdir(drive) else ""
    except (OSError, ValueError):
        return ""
    return f"{s.st_dev:x}:{s.st_ino:x}" if s.st_ino and lasting(drive) else "?"


def numbers(paths_):
    """{folder: its number} of these and all around them, where such a number
    lasts: as they are when a list is read. Somebody may switch by that list
    when a folder has another name already."""
    drives, out = {}, {}
    for p in paths_:
        for d in _up(os.path.normpath(p)) if p else ():
            drive, rest = os.path.splitdrive(d)
            if d in out or not rest:
                break
            if drive not in drives:
                drives[drive] = lasting(drive + os.sep)
            if drives[drive] and not d.lower().endswith(PHOTO):
                out[d] = number(d)
    return {d: n for d, n in out.items() if n and ":" in n}


def lasting(drive):
    kind, k = ctypes.create_unicode_buffer(64), ctypes.windll.kernel32
    return k.GetDriveTypeW(drive) != 4 and bool(k.GetVolumeInformationW(drive, None, 0, None, None, None, kind, 64)) and kind.value in ("NTFS", "ReFS")


# --- one preset's entry, and what follows from it: nothing here reads or writes a file ---------

def blank():
    return {"all": False, "off": {}, "known": None}


NOTHING = blank()                                    # of a preset the file has nothing of; not to be changed


def _entry(name, e):
    """An entry as it was read. Anything else than an entry: Unread."""
    texts = lambda x: isinstance(x, list) and all(isinstance(k, str) for k in x)
    each = lambda x: isinstance(x, dict) and set(x) == {"src", "ids", "was", "gone"} and texts([x["src"], x["was"]]) and texts(x["ids"]) and x["gone"] in ("", "now", "said")
    if not isinstance(e, dict) or set(e) != {"all", "off", "known"} or type(e["all"]) is not bool or not isinstance(e["off"], dict) or \
            not all(map(each, e["off"].values())) or not (e["known"] is None or texts(e["known"])):
        raise Unread(f"not a preset's entry: {name}"[:200])
    return {**e, "known": e["known"] if e["known"] is None else set(e["known"])}


def _of(folders, folder):
    """The presets of one jxl-photo folder, each entry whole."""
    d = folders.get(os.path.normcase(folder), {})
    if not isinstance(d, dict):
        raise Unread("not a folder's entry")
    return {name: _entry(name, e) for name, e in d.items()}


def _up(p):
    """A folder and all those around it."""
    while p:
        yield p
        d = os.path.dirname(p).rstrip("\\/")
        if d == p:
            return
        p = d


def _src(key):
    return key.split("|")[0].rstrip("\\/")


@functools.lru_cache(30000)
def event(key):
    """The deepest folder that holds where a line reads and where it writes; one
    without a destination of its own writes beneath its source. None: there is no
    such folder, or it is the top of a drive."""
    src, dst = key.split("|")[:2]
    try:
        d = os.path.commonpath([src, dst or (os.path.dirname(src) if src.endswith(PHOTO) else src)])
    except ValueError:
        return None
    return d if d and os.path.splitdrive(d)[1] not in ("", os.sep) else None


PHOTO = (".jxl", ".jpg", ".jpeg", ".png", ".tif", ".tiff")


def _place(u):
    return event(u) if "|" in u else u


def _all_in(e, keys):
    """The folder that holds all that this list ever named; None: there is no such folder."""
    seen = {_place(u) for some in (keys, e["off"], e["known"] or ()) for u in some}
    try:
        return None if None in seen or not seen else os.path.commonpath(seen)
    except ValueError:
        return None


def units(e, keys, written=False):
    """{line: what it is switched with}. written: a program writes the list."""
    top = written and _all_in(e, keys)
    return {k: k if not written or event(k) in (None, top) else event(k) for k in keys}


def folders(of, listed):
    """{unit: its folder, as the list writes it}. of: units() of this list, {key: source}."""
    out = {}
    for k, u in of.items():
        if u not in out:
            out[u] = listed[k] if "|" in u else os.path.normpath(listed[k])[:len(u)]
    return out


def fixed(of, written=False):
    """Those of units() that have no switch of their own."""
    return {u for u in of.values() if "|" in u} if written else set()


def why_fixed(e, keys, written=False):
    """Why some lines of a list have no switch: "one", when the list has named
    no more than one event so far, so that the switch of the whole preset is its
    own; "some", when it does not show which event they belong to; "" when all have one."""
    alone = fixed(units(e, keys, written), written)
    return "" if not alone else "one" if len({_place(u) for some in (keys, e["off"], e["known"] or ()) for u in some}) == 1 and _all_in(e, keys) else "some"


def judge(e, keys, written=False):
    """{line: the unit it is off with} of those lines of a list that do not run;
    "" where the whole preset is off."""
    if e["all"]:
        return dict.fromkeys(keys, "")
    off = e["off"]
    out = {k: k for k in keys if k in off}
    if off and (written or any("|" not in u for u in off)):
        of, top = units(e, keys, written), written and _all_in(e, keys)
        at = {(_place(u) if _place(u) not in (None, top) else _src(u)) if "|" in u else u: u for u in off if written or "|" not in u}
        around = {d: u for f, u in at.items() for d in _up(f)}
        some = {of[k]: u for k, u in out.items()}
        for k in keys:
            u = k not in out and (next((at[d] for d in _up(_src(k)) if d in at), None) or around.get(_src(k)))
            if u:
                out[k] = some[of[k]] = u
        out.update({k: some[of[k]] for k in keys if k not in out and of[k] in some})      # no line of an event alone
    return out


def _one(a, b):
    """Two ways to write one folder (a junction, a drive letter that stands for a folder)?"""
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError):
        return False


def will(e, listed, written=False, number=number):
    """What would be off, {line: the unit it is off with}, of a list with these lines,
    {key: source}, once Sync has read it. The entry stays as it is."""
    e = copy.deepcopy(e)
    if e["off"]:
        follow(e, listed, True, written, number)
    return judge(e, listed, written)


def follow(e, listed, whole, written, number):
    """What is off goes along with its folder, by that folder's number, to the
    name it has in the list now. What is gone from a drive that is there is marked."""
    now, places, went, come = {}, {}, [], {}            # (names may go round: a -> b while b -> c, or both swapped: first all that went, then all that came)

    def at(p):
        if p not in now:
            now[p] = number(p)
        return now[p]

    def of(folder):
        """{unit: its folder} that may be one of those that are off, under another name."""
        if folder not in places:
            places[folder] = listed if not folder else {
                os.path.normcase(d): d for src in listed.values() for d in _up(os.path.normpath(src)) if os.path.splitdrive(d)[1] and not d.lower().endswith(PHOTO)}
        return places[folder]
    for u, x in list(e["off"].items()):
        n = at(x["src"])
        x["gone"] = "" if n else x["gone"] if n == "" else x["gone"] or "now"
        same = lambda p: os.path.normcase(os.path.normpath(p)) == os.path.normcase(os.path.normpath(x["src"]))
        # its folder under another name, or written in another way (a junction, a mapped letter)
        # (the same number at two places is a disk and its clone: nobody has switched that one)
        new = {v: p for v, p in of("|" not in u).items() if v != u and at(p) in x["ids"] and not same(p) and (at(p) != n or _one(p, x["src"]))} if x["ids"] else {}
        if not new and u not in of("|" not in u):    # the list names it on another drive now, never seen there: the library was copied, whether the old one is still there or not
            there = lambda p: u.replace(os.path.splitdrive(os.path.normcase(x["src"]))[0], os.path.splitdrive(os.path.normcase(p))[0])
            new = {v: p for v, p in of("|" not in u).items() if v != u and v == there(p) and v not in (e["known"] or ())}
        twin = {v: p for v, p in new.items() if v == u.replace(os.path.normcase(os.path.normpath(x["src"])), os.path.normcase(os.path.normpath(p)))}
        for v, p in (twin or new).items():
            v, was = units(e, [*listed], written)[v] if "|" in v else v, x["was"] or x["src"]
            come.setdefault(v, {"src": p if "|" in v else os.path.normpath(p)[:len(v)], "ids": [at(p)] if ":" in (at(p) or "") else [], "was": "" if os.path.normcase(was) == os.path.normcase(p) else was, "gone": ""})
            if e["known"] is not None:
                e["known"] = e["known"] - {u} | {v}
        if new and n in x["ids"]:
            x["ids"] = [n]                           # both: this one was put there when the other was nowhere
        elif new:                                    # (also from a drive that is away: it has another letter now)
            went.append(u)
        elif whole and n and ":" in n and n not in x["ids"]:
            x["ids"].append(n)                       # another folder has that name now, and the old one is nowhere: off is kept for it, too
    for u in went:
        del e["off"][u]
    for v, x in come.items():
        y = e["off"].setdefault(v, x)
        y["ids"] += [i for i in x["ids"] if i not in y["ids"]]


def learn(e, listed, begin=True, written=False, number=None):
    """Writes down what follows for the lines of this list: {key: source}.
    begin: it is whole, and may say what is there already."""
    if e["all"]:
        for u, src in folders(units(e, listed, written), listed).items():
            _put(e, u, src)
    if number:
        follow(e, listed, begin, written, number)
    if begin and listed and e["known"] is None:
        e["known"] = set(units(e, listed, written).values())
    return e


def _put(e, u, src, seen=None):
    n = (seen or {}).get(src)
    e["off"].setdefault(u, {"src": src, "ids": [n] if n else [], "was": "", "gone": ""})


def turn(e, listed, some, on, begin=True, written=False, number=None, seen=None):
    """The user's switch: these units (of the list, or kept), or None for the
    whole preset. The only place where something that is off is taken out.
    seen: the numbers its folders had when the list was read."""
    learn(e, listed, begin, written)                 # (nothing is followed here: the list may be an old one)
    off, of = e["off"], units(e, listed, written)
    now = folders(of, listed)
    if e["known"] is not None:
        e["known"] |= set(now if some is None else some)
    if some is None:
        e["all"] = not on
        off.clear() if on else [_put(e, u, src, seen) for u, src in now.items()]
    elif not on:
        for u in some:
            _put(e, u, now.get(u, ""), seen)
    else:
        mine = [k for k in listed if of[k] in some]
        e["all"] = False                             # one of them on: the others stay off, one by one
        for u in some:
            off.pop(u, None)
        while hit := set(judge(e, mine, written).values()):
            for u in hit:                            # it was off with these, and says so: they are on now
                del off[u]
    for x in off.values() if number else ():
        n = "" if x["ids"] else number(x["src"])
        x["ids"] += [n] if n and ":" in n else []
    return e


def kept(e, keys, written=False):
    """[{key, src}] of what is off and not in the list now."""
    here = {*units(e, keys, written).values(), *judge(e, keys, written).values()}
    return [] if e["all"] else [{"key": u, "src": x["src"]} for u, x in e["off"].items() if u not in here]


def why(e, u, with_):
    """What is to be said of a unit that is off: {"with": the folder it is off
    with, when that is another one, "was": its name when it was switched off}."""
    x = e["off"].get(with_) or {}
    return {**({"with": x["src"]} if x and with_ != u else {}), **({"was": x["was"]} if x.get("was") else {})}


def fresh(e, keys, written=False):
    """The units that came into the list since the user last had to do with them."""
    if e["known"] is None:
        return set()
    of, top = units(e, keys, written), written and _all_in(e, keys)
    seen, off = e["known"] | {event(u) for u in e["known"] if written and "|" in u}, judge(e, keys, written)
    return {u for k, u in of.items() if not off.get(k) and not {k, u, event(k)} & (seen - {None, top})}


def lost(e):
    """The folders that are off, and gone from a drive that is there, since something new came the last time."""
    return [x["src"] for x in e["off"].values() if x["gone"] == "now"]


def mark(e):
    """What of an entry decides on a run, to be compared."""
    return e["all"], frozenset(e["off"])


class Switches:
    """What the file says of one jxl-photo folder. It is asked anew whenever
    the file is another one: a second window may have switched something. had:
    does the window know from elsewhere that something was off? Then a file that
    is gone is one that can't be read."""

    def __init__(self, had=lambda: False):
        self.folder, self.had, self._seen, self._d, self._why = "", had, ("never",), {}, ""

    def use(self, folder):
        self.folder, self._seen = folder, ("never",)

    def _load(self):
        d = _load()
        if os.path.normcase(self.folder) not in d and self.had():
            raise Unread("what was off in this folder is gone")
        return d

    def _now(self):
        s = stamp()
        if s != self._seen or self._why or s == "?":
            try:
                self._d, self._why = _of(self._load(), self.folder), ""
            except Unread as e:
                self._d, self._why = {}, str(e) or "unread"
            self._seen = s
        return self._d

    @property
    def problem(self):
        """"" when it is known what is off."""
        self._now()
        return self._why

    def entry(self, name):
        """The entry of a preset, as kept; not to be changed. Unread when that can't be told."""
        e = self._now().get(name)
        if self._why:
            raise Unread(self._why)
        return e or NOTHING

    def has(self, name):
        return name in self._now()

    def known(self, name):
        """The units that were in its list already. None: that can't be said."""
        return (self._now().get(name) or blank())["known"]

    def fresh(self, name, keys, written=False):
        return fresh(self._now().get(name) or blank(), keys, written)

    # -- to write

    def change(self, do):
        """do(entries): changes them in place. The file is read again under a
        lock of all windows, and written whole."""
        with _pen:
            f = file()
            try:
                import msvcrt
                f.parent.mkdir(parents=True, exist_ok=True)
                with open(f.with_suffix(".lock"), "a+b") as lock:
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)          # waits up to 10 s
                    folders = self._load()
                    d = _of(folders, self.folder)
                    do(d)
                    _write(f, {**folders, os.path.normcase(self.folder): {
                        n: {**e, "known": e["known"] if e["known"] is None else sorted(e["known"])} for n, e in d.items()}})
            except OSError as e:
                raise NotWritten(str(e)[:200])
        self._seen = ("never",)

    def set(self, wanted, lists, sure=None, written=(), seen=None):
        """wanted: [(preset, its units or None for the whole preset, on)]; lists:
        {preset: {key: source} of its list now}; sure: those of them that are
        whole for certain (None: all); written: by a program; seen: numbers() when they were read.
        All of it, or nothing. What there was before and is now, for undo()."""
        before, after = {}, {}

        def do(d):
            for name, some, on in wanted:
                before.setdefault(name, copy.deepcopy(d.get(name)))
                after[name] = turn(d.setdefault(name, blank()), lists[name], some, on, sure is None or name in sure, name in written, number, seen)
        self.change(do)
        return before, copy.deepcopy(after)

    def undo(self, before, after):
        """As it was before that change. False when somebody has switched since."""
        ok = []

        def do(d):
            if all(name in d and mark(d[name]) == mark(e) for name, e in after.items()):
                ok.append(1)
                for name, e in before.items():
                    d.pop(name) if e is None else d.update({name: copy.deepcopy(e)})
        self.change(do)
        return bool(ok)

    def settled(self, lists, sure=None, written=()):
        """{preset: its entry} of those for which settle() has something to write down."""
        d, out = self._now(), {}
        for name, listed in {} if self._why else lists.items():
            begin = sure is None or name in sure
            if name in d or begin:
                e = learn(copy.deepcopy(d.get(name) or blank()), listed, begin, name in written, number)
                if e != d.get(name):
                    out[name] = e
        return out

    def settle(self, lists, sure=None, written=()):
        """lists: {preset: {key: source} of its list now}, only of lists that
        could be read. Nothing is ever forgotten here. sure: those that are whole
        for certain; the others make no line known, and none new."""
        def do(d):
            for name, listed in lists.items():
                begin = sure is None or name in sure
                if name in d or begin:
                    learn(d.setdefault(name, blank()), listed, begin, name in written, number)
        self.change(do)

    def know(self, name, keys, written=False):
        """A run went through these lines and has told of them: they are new no
        more, and what was gone when they came was named with them."""
        def do(d):
            if name in d and d[name]["known"] is not None:
                e = d[name]
                e["known"] |= set(units(e, keys, written).values())
                for x in e["off"].values():
                    x["gone"] = x["gone"] and "said"
        if self.fresh(name, keys, written):
            self.change(do)

    def reset(self):
        """The user's answer to a file that can't be read: everything is on. The
        old file stays beside it under another name."""
        if not self.problem:
            return
        with _pen:
            f = file()
            aside = f.with_name(time.strftime("lines_%Y%m%d_%H%M%S_old.json"))
            try:
                try:
                    folders = _load()                # only this folder's part is bad, or all of it is gone
                    if f.exists():
                        aside.write_bytes(f.read_bytes())
                    _write(f, {**folders, os.path.normcase(self.folder): {}})
                except Unread:
                    os.replace(f, aside)
                    _write(f, {})
            except OSError as e:
                raise NotWritten(str(e)[:200])
        self._seen = ("never",)


def _write(f, folders):
    f.parent.mkdir(parents=True, exist_ok=True)
    new = Path(f).with_suffix(f".{os.getpid()}.new")
    try:
        with open(new, "w", encoding="utf-8") as t:
            json.dump({"schema": SCHEMA, "folders": folders}, t)
            t.flush()
            os.fsync(t.fileno())
        for n in range(20):
            try:
                return os.replace(new, f)
            except PermissionError:                  # another window reads it this instant
                if n == 19:
                    raise
                time.sleep(0.02)
    except OSError:
        try:
            new.unlink(missing_ok=True)
        except OSError:
            pass
        raise
