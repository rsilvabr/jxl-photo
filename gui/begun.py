"""What a conversion is making right now, noted on disk, so that a window that was
killed leaves nothing behind in a folder of results.

A script writes a new file under a name of its own first (`<32 hex>_photo.jxl.tmp`)
and has a broom for what a kill leaves of it: only its exact pattern, only for the
names it is given, only what is older than an hour. For Convert that broom never
came: the photo is made by then, so nobody starts the script for it again.

So before each photo the run notes the folder and the names of the files it may
make there, and strikes that out when the script has answered. While it works it
writes a sign of life into the note every second or two. The note is locked as long
as its run lives (as the mark of work.py). A note nobody holds is of a run that was
cut: its names go to that same broom.

What carries it is a rule of time, not of who else is at work: a file is taken only if
its newest date is not later than the last sign of life of the run that noted it. Any
other run that is alive, whatever started it, here or on another computer, made its
files after that, or has written to them since. Left alone besides:

- a file older than the note, one with another name, a link;
- one that any program has open now, and one that is younger than the sweep itself;
- a name that a window that is alive has noted, for this folder under any of its names;
- all of it, while a preset, the menu or a .bat works in that folder or beside it, as
  far as that can be seen (others.py: scripts_around);
- all of it, while the folder's drive is not there. The note stays then too.

A note without a sign of life (of an older version, or cut) gets the scripts' own
rule: only what is older than an hour. So does what was left behind the last sign.

The other thing a run that was cut leaves is a packed JPEG that nobody has compared. The
script writes the JXL and its line in checksums.md5, and only then the window takes the
JPEG out again. The line says which JPEG went in, not that it comes back, so to the next
look all would be done. So a note also says of which names that comparison was promised
(prove). What was open when its run ended is put down in uncompared.json, before the note
goes, and stays there until the comparison was made and was right (owed, compared). The
list has an end (KEPT): it counts the oldest names that leave it for that, and the next run
that ends says how many (dropped).
"""
import contextlib
import json
import os
import sys
import threading
import time
import uuid

from . import engine, others, paths, work

LONG = 256 << 10                                     # a note is written anew when it gets longer
BEAT, MARGIN = 1.5, 2.0                              # seconds between two signs of life; and how much later a file of that run may be
ALWAYS = ("checksums.md5", "jxlphoto_not_perfect.txt", "jxlphoto_sent_originals.txt")            # written beside any photo, in the same way
KEPT = 5000                                          # so many names in uncompared.json
_pen = threading.RLock()
_here, _hold = set(), threading.Lock()               # what could not be written there: known as long as this window lives


def place():
    return paths.data_dir() / "begun"


@contextlib.contextmanager
def _gate(seconds):
    """One at a time, over all windows: a photo is noted, or the notes are read and
    swept by. Else a sweep could take what was begun in that instant. False when it
    can't be had: whoever sweeps leaves it then; a photo waits for no broom."""
    with _pen:
        f, mine, end = None, False, time.monotonic() + seconds
        try:
            while not mine:
                try:
                    if f is None:
                        place().mkdir(parents=True, exist_ok=True)
                        f = open(place() / "gate", "a+b")
                    work._lock(f)
                    mine = True
                except OSError:
                    if time.monotonic() > end:
                        break
                    time.sleep(0.005)
            yield mine
        finally:
            if f:
                f.close()                            # (and with it the lock)


class Note:
    """Of one run. It is a comfort: a photo is made without it too. bad: the last thing that
    was to be written was not. owed, lost: after close(), how many JXLs are there that were
    not compared; and how many names of that kind could not be put down."""
    bad, owed, lost = False, 0, 0

    def __init__(self, run=None, said=dict):
        """run: what is to stand in History should the program be ended in the middle (memory.py: begun); said: how far it is."""
        self.run, self.said = run, said
        self.over, self.pulse = threading.Event(), None
        self.path, self.f, self.n, self.open = place() / f"w{os.getpid()}-{uuid.uuid4().hex[:12]}.json", None, 0, {}

    def begin(self, folder, names, prove=False):
        """Before a script starts on a photo; the number is for done(). prove: they are to be
        compared with their JPEG once they are there."""
        with _gate(20):
            self.n += 1
            self.open[self.n] = {"n": self.n, "at": time.time() - 2, "folder": str(folder), "names": [*names, *ALWAYS], **({"prove": list(names)} if prove else {})}      # (two seconds: as coarse as the dates of a card are)
            try:
                if self.f is None:
                    f = open(self.path, "x+b")
                    try:
                        work._lock(f)
                    except OSError:                  # a note that is not held would be taken for one of a run that is gone
                        f.close()
                        _forget(self.path)
                        raise
                    self.f = f
                    self._head()
                    self.pulse = threading.Thread(target=self._beat, daemon=True, name="sign of life")
                    self.pulse.start()
                self._write(self.open[self.n])
                self.bad = False
            except OSError:
                self.bad = True
            return self.n

    def done(self, n):
        with _pen:
            self.open.pop(n, None)
            try:
                if self.f and not self.open:
                    self._again()
                elif self.f:
                    self._write({"done": n})
                self.bad = False
            except OSError:
                self.bad = True
        self._short()

    def _short(self):
        with contextlib.suppress(OSError, ValueError):
            if self.f and self.f.tell() > LONG:      # the others read it, up to the byte that is locked
                with _gate(5) as mine:
                    if mine and self.f:
                        self._again()

    def _again(self):
        """Only what is open, from the beginning."""
        self.f.seek(0)
        self.f.truncate()
        self._head()
        for d in self.open.values():
            self._write(d)

    def _head(self):
        if self.run:
            self._write({"run": self.run})

    def _beat(self):
        """While something is being made. With nothing open the note is empty: nobody asks then."""
        while not self.over.wait(BEAT):
            with _pen:
                try:
                    if self.f and self.open:
                        self._write({"alive": time.time()})
                except (OSError, ValueError):
                    pass
            self._short()

    def _write(self, d):
        self.f.write(json.dumps({**d, **({"far": self.said()} if self.run else {}), "t": time.time()}).encode() + b"\n")
        self.f.flush()

    def close(self):
        """The run is over. What a script that broke off was making stays noted. Nothing is
        raised, whatever the drive says: bad and lost tell it."""
        self.over.set()
        with _pen:
            f, self.f = self.f, None
            some = _promised(self.open.values())
            told = keep(some)
            self.owed, self.lost = sum(map(_may_be_there, some)), self.lost + (0 if told else len(some))
            if f:
                try:
                    if self.open or self.run:
                        f.write(json.dumps({"t": time.time(), "told": told, "over": True}).encode() + b"\n")
                    f.flush()
                except (OSError, ValueError):
                    self.bad = True
                with contextlib.suppress(OSError):   # (it writes what is left once more; the file is let go either way)
                    f.close()
                if not self.open:
                    _forget(self.path)


def _forget(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _promised(entries):
    return [(d["folder"], x) for d in entries for x in d.get("prove", ())]


def may_be_there(folder, name):
    """Not when its folder can be looked at and it is not in there: a drive that is away says "not there" of every file."""
    return _may_be_there((folder, name)) or _there(folder) is None


def _may_be_there(x):
    try:
        os.lstat(os.path.join(*x))
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return True


# --- packed JPEGs that were not compared -----------------------------------------------------------

def _uncompared():
    return paths.data_dir() / "uncompared.json"


def where(folder):
    """The names a folder is known by here: as it is written, as Windows knows it (a drive of
    the network that is away has only the first), and both without the drive: a stick may get
    another letter until the next look. A comparison too many changes nothing."""
    whole = _whole(folder)
    return whole | {_tail(f) for f in whole}


def _whole(folder):
    return {os.path.normcase(os.path.abspath(folder)), _same(folder)}


def _tail(f):
    return os.path.splitdrive(f)[1]


def _keys(pairs):
    return {(f, n.lower()) for folder, n in pairs for f in _whole(folder)}


def _read(d):
    l = d.get("jxls")
    return [tuple(x) for x in (l if isinstance(l, list) else []) if isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) for y in x)]


def keep(pairs):
    """These [(folder, JXL)] are to be compared at the next look. False: that could not be
    written; then only this window knows it."""
    if not pairs:
        return True
    with _hold:
        _here.update(_keys(pairs))

        def put(d):
            l = [list(k) for k in dict.fromkeys(_read(d) + sorted(_here))]
            d["jxls"] = l[-KEPT:]
            if len(l) > KEPT:
                n = d.get("dropped")
                d["dropped"] = (n if type(n) is int else 0) + len({(_tail(f), x) for f, x in l[:-KEPT]})
        if not paths.update_json(_uncompared(), put):
            return False
        _here.clear()
        return True


def dropped():
    """So many names left the list for lack of room since somebody was told: told now."""
    n = []

    def take(d):
        n.append(d.pop("dropped", 0))
    with _hold:
        with contextlib.suppress(OSError, ValueError):
            if paths.load_json(_uncompared()).get("dropped") and paths.update_json(_uncompared(), take):
                return n[-1] if type(n[-1]) is int else 0
    return 0


def compared(folder, name):
    """It gave its JPEG back, byte for byte. Where the list has it under this very drive, only
    that one leaves it: another drive can have the same folders."""
    done = _keys([(folder, name)])
    tails = {(_tail(f), n) for f, n in done}

    def rest(l):
        return [k for k in l if k not in done] if done & set(l) else [k for k in l if (_tail(k[0]), k[1]) not in tails]
    with _hold:
        kept = rest(list(_here))
        _here.clear()
        _here.update(kept)
        paths.update_json(_uncompared(), lambda d: {**d, "jxls": [list(k) for k in rest(_read(d))]})


def owed():
    """{(folder in one of its names, JXL in small letters)}: what was never compared, by the
    runs that are gone. When nobody can say which of the notes are of such, all of them count:
    one comparison too many changes nothing."""
    some = []
    if place().is_dir():
        with _gate(5) as ours:
            if ours:
                for path, l in _notes()[0]:
                    some += _promised(l)
                    _hand_over(path, l)
            else:
                for path in place().glob("*.json"):
                    with contextlib.suppress(OSError):
                        some += _promised(_open_in(path))
    with _hold:
        listed = {}
        with contextlib.suppress(OSError, ValueError):       # (another thread may be writing it this instant: that is waited for)
            listed = paths.load_json(_uncompared())
        all_ = _keys(some) | set(_read(listed)) | _here
    return all_ | {(_tail(f), n) for f, n in all_}


def _hand_over(path, l):
    """At the gate: what the note of a run that is gone says of comparisons goes to the list,
    once. False: it could not be written; the note has to stay."""
    some = _promised(l)
    if not some:
        return True
    if not keep(some):
        return False
    with contextlib.suppress(OSError), open(path, "ab") as f:      # (without a sign of life. Its last line may have been cut)
        f.write(b'\n{"told": true}\n')
    return True


def _open_in(path):
    """What stands in a note and was not struck out. A last line that was cut is no
    beginning: the script starts only after its line is whole. last: the last sign of
    life of that run, by the last line and not by the largest number, for a clock can be
    set back in the middle; None when it left none. prove: what of it has to be compared
    and is not on the list yet."""
    out, last = {}, None
    with open(path, "rb") as f:
        for line in f:
            try:
                d = json.loads(line)
                if isinstance(d.get("t"), (int, float)):
                    last = d["t"]
                if d.get("told") is True:
                    for e in out.values():
                        e.pop("prove", None)
                if "done" in d:
                    out.pop(d["done"], None)
                elif "folder" in d and "\0" not in d["folder"] and isinstance(d["at"], (int, float)):
                    out[d["n"]] = {"at": d["at"], "folder": d["folder"], "names": [n for n in d["names"] if isinstance(n, str)],
                                   "prove": [n for n in d.get("prove") or () if isinstance(n, str)]}
            except (ValueError, KeyError, TypeError, AttributeError):
                pass
    return [dict(d, last=last) for d in out.values()]


def _of(path):
    """(what is to stand in History of its run, how far it was, its last sign of life, did it come to its end)."""
    run, far, last, over = None, {}, None, False
    with open(path, "rb") as f:
        for line in f:
            try:
                d = json.loads(line)
                run, far, last, over = d.get("run", run), d.get("far", far), d.get("t", last), over or d.get("over") is True
            except (ValueError, AttributeError):
                pass
    return run, far, last, over


def untold(names=False):
    """The conversions that are not in History yet: at work now, in any window, or cut and not swept yet. Only
    read. names: [(such a one, the name of its note)]."""
    out = []
    with contextlib.suppress(OSError):
        for n in os.listdir(place()):
            with contextlib.suppress(OSError):
                run, _, _, over = _of(place() / n) if n.endswith(".json") else (None, 0, 0, True)
                if isinstance(run, dict) and not over and isinstance(run.get("at"), (int, float)):
                    out.append((run, n) if names else run)
    return out


def _cut(path):
    """A run that is gone and never came to its end goes into History, once. Only at the gate. False: that could not be written."""
    from . import memory
    try:
        run, far, last, over = _of(path)
        if over or not isinstance(run, dict):
            return True
        memory.add(memory.of_killed(run, far if isinstance(far, dict) else {}, last))
        with open(path, "ab") as f:
            f.write(b'\n{"over": true}\n')
        return True
    except (OSError, KeyError, TypeError, ValueError) as e:
        print(f"history: {type(e).__name__}: {e}", file=sys.stderr)
        return not isinstance(e, OSError)


def _notes():
    """([(path, what it holds)] of runs that are gone, [what it holds] of those that
    are alive); None for the second when one of them can't be read. Only at the gate:
    a note that is being made is not locked yet."""
    dead, alive = [], []
    try:
        names = [n for n in os.listdir(place()) if n.endswith(".json")]
    except OSError:
        return [], []
    for n in names:
        p = place() / n
        try:
            with open(p, "r+b") as f:
                work._lock(f)
        except FileNotFoundError:
            continue
        except OSError:
            try:
                if alive is not None:
                    alive += _open_in(p)
            except OSError:
                alive = None
            continue
        try:
            dead.append((p, _open_in(p)))
        except OSError:
            pass
    return dead, alive


def _same(p):
    """A folder as Windows knows it: through a junction or a mapped drive it is the same one."""
    try:
        return os.path.normcase(os.path.realpath(p))
    except (OSError, ValueError):
        return os.path.normcase(os.path.abspath(p))


def noted():
    """Is there any note, of whomever?"""
    try:
        return any(n.endswith(".json") for n in os.listdir(place()))
    except OSError:
        return False


def sweep(under=None):
    """Takes away what runs that are gone were making. under: only in these folders,
    and in those inside them (the run that begins now goes there). How many files."""
    near = None if under is None else {_same(f) for f in under}
    known = {}

    def same(p):
        return known.get(p) or known.setdefault(p, _same(p))

    def mine(e):
        d, up = same(e["folder"]), ""
        while near is not None and d not in near and d != up:
            up, d = d, os.path.dirname(d)
        return near is None or d in near
    with _gate(5) as ours:
        if not ours:
            return 0
        dead, _ = _notes()
        for path, l in dead:
            if _cut(path) and not l:
                _forget(path)
    look = dict.fromkeys(e["folder"] for _, l in dead for e in l if mine(e))
    if not look:
        return 0
    n = 0
    try:
        engine.probe.ask(op="sweep", folder="", names=[], since=0, until=0, last=None)      # it takes seconds to start; nobody waits at the gate for that
    except (RuntimeError, OSError, ValueError):
        return 0
    for f in look:                                   # nor for a drive that takes its time to say no
        look[f] = _there(f)
    with _gate(5) as ours:
        dead, alive = _notes() if ours else ([], [])
        until, now = time.time(), others.at_work()
        for path, l in dead:
            left = False
            for e in l:
                at = look.get(e["folder"])
                if at is False:                      # the drive is there, that folder is not: nothing to look for
                    continue
                held = {x.lower() for a in alive or () if same(a["folder"]) == same(e["folder"]) for x in a["names"]}
                names = [x for x in e["names"] if x.lower() not in held]
                if at is None or alive is None or others.scripts_around(e["folder"], now):
                    left = True
                    continue
                try:
                    r = engine.probe.ask(op="sweep", folder=e["folder"], names=names, since=e["at"], until=until, last=e["last"] + MARGIN if e["last"] and e["last"] <= until + MARGIN else None)      # (one that lies ahead: the clock was set back since)
                    n, left = n + r["n"], left or r["left"] > 0 or len(names) < len(e["names"])
                except (RuntimeError, OSError, ValueError):
                    left = True
            if _hand_over(path, l) and not left:
                _forget(path)
    return n


def _there(folder):
    """True, False when its drive is there and the folder is not, None when nobody can say."""
    try:
        os.scandir(folder).close()
        return True
    except ValueError:
        return False
    except (FileNotFoundError, NotADirectoryError):
        top = os.path.splitdrive(os.path.abspath(folder))[0]
        return False if not top.startswith("\\\\") and os.path.isdir(top + os.sep) else None
    except OSError:
        return None
