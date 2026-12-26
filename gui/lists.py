"""Folder lists made in the window: several folders, each in its own way, in one preset.

What is being made is kept here (Draft), for the page never sends a path: a line has a
number, and the folders come from Windows' own dialog or from a drop. Two programs of the
jxl-photo folder that is in use answer, both kept open while the page is used:

- `jxl_photo.py list --json` (Judge) checks the list after each change and saves it. It
  writes the list and the preset, and its verdict is its wizard's. Nothing is judged here.
- rows.py (Planner) says of each line how many photos it takes and where they go, by names
  and dates.

A new line proposes its way: as the others, when all have one and it takes photos there
too; else what Auto Mode says, and only of export folders; else the new folder beside.
Nothing is written before the press on save, and saving converts nothing: a list runs in
Sync, after a look, like any other. That it may run from here stands in `steps` of
routines.json (made.py). A list is this window's own by its place (made.own_lists).

A list that is there is opened with its old lines, each by its number (Line.n), and what is
sent of them is only what changed: "line 3 as it stands" keeps every cell, also those the page
has no word for. One of the user's own is only shown; it is changed after a yes for that very
list, by a command that puts a dated copy beside it first, or saved as another list. What is
off in Sync is off here, and goes with its line (offs, _off_plan): what Sync will have off
once it has read the list is asked of Sync's own function (switches.will).

A new folder is one that nobody has used (Draft.names): by what other lists write, and by what
lies there. A list that has made something keeps its distance, size and the like (locked): for
others there is another list of these folders, which gets new folders.

What is not saved yet is kept on the disk (drafts.py), and a save that was cut after the
command had written is brought to its end by the next look at it (_written).
"""
import itertools
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections import Counter, deque
from types import SimpleNamespace

from . import convert, drafts, engine, lines, made, make, order, others, paths, programs, routine, switches, toolkit, ways, whose, work
from .calls import Call, Place, Problem

# The kinds of work, in the order of the page: the photos each reads, the words of
# `list --json` its recipe has, and what the choice begins with.
_COPY = {"long": 0, "sharpen": "none", "icc": "srgb"}
TASKS = {
    "archive_tiff": ("tiff", ("distance", "effort"), {"d": 0.1, "e": 7}),
    "archive_jpeg": ("jpeg", ("effort",), {"e": 7}),
    "derive_jxl": ("jxl", ("distance", "effort", "size", "icc", "sharpen"), {"d": 1.0, "e": 7, "long": 3072, "sharpen": "screen", "icc": "srgb"}),
    "export_jpeg": ("jxl", ("quality", "size", "icc", "sharpen"), {"quality": 92, **_COPY}),
    "export_png": ("jxl", ("size", "icc", "sharpen"), dict(_COPY)),
    "restore_tiff": ("jxl", (), {}),
    "recover_jpeg": ("jxl", (), {}),
}
EXCLUDES = ("archive_tiff", "restore_tiff")          # the scripts that can leave folders out by their name
RENAMES = ("archive_tiff", "derive_jxl", "export_jpeg", "export_png")       # and those whose folder of results in an export folder can have another
PATIENCE = 3600                                      # seconds without any word from a program (over a large folder of JPEGs that came back it may be silent for long)
MOST = 2000                                          # lines that can be made or changed here; a longer list is only shown
NAMES = 200                                          # photos that are named
LOOKED = 1000                                        # files of one line that are asked whose they are, while somebody waits
# What the command empties when a line gets a way that has no use for it (jxl_photo.py: _list_of), by the modes
# that have; and the columns that hold in every way. Any other: this page does not know what it would do.
COPIES = ("derive_jxl", "export_jpeg", "export_png")     # works that make a result again by the dates alone, whatever it says of itself
GOES, STAYS = {"exportmarker": (6, 7), "exportjxlfolder": (6, 7), "exportsubfolder": (7,), "keepfolders": (2,)}, ("outputicc", "resize", "sharpen", "excludefolders")


class Ended(Exception):
    """A program gave no answer that can be read."""


# --- the two programs -----------------------------------------------------------------------------

def _stamp(folder):
    out = [folder]
    for n in toolkit.SCRIPTS:
        try:
            s = os.stat(os.path.join(folder, n))
            out.append((s.st_size, s.st_mtime_ns))
        except OSError:
            out.append(None)
    return tuple(out)


def _file_stamp(f):
    try:
        s = os.stat(f)
        return s.st_size, s.st_mtime_ns
    except OSError:
        return None


_marks = {}                                          # {presets file: (its size and date, the export marker in it)}


def _marker(folder):
    f = toolkit.presets_file(folder)
    try:
        s = os.stat(f)
        k = s.st_size, s.st_mtime_ns
        if _marks.get(f, (None,))[0] != k:
            with open(f, encoding="utf-8-sig") as t:
                _marks[f] = k, str(json.load(t).get("export_marker"))
        return _marks[f][1]
    except (OSError, ValueError, AttributeError):
        return ""


class _Kept:
    """A program of the folder in use, kept open. It is started anew when its scripts are others."""

    def __init__(self):
        self.child = self.key = None
        self.settings = ""                           # the settings file of the scripts, as they name it themselves
        self.lock, self.closed = threading.Lock(), False

    def house(self, folder):
        """What decides where a line's photos go beside its own words: the scripts, their
        settings file, and the export marker of the menu."""
        try:
            s = os.stat(self.settings) if self.settings else None
        except OSError:
            s = None
        return _stamp(folder), self.settings, s and (s.st_size, s.st_mtime_ns), _marker(folder)

    def command(self, folder):
        raise NotImplementedError

    def at_work(self):
        """Would somebody lose an answer if it were ended now?"""
        return False

    def _open(self, folder):
        """True: it was started just now."""
        if self.closed:
            raise Ended("closed")
        if self.child and self.child.p.poll() is None and (self.key == self.house(folder) or self.at_work()):
            return False
        if toolkit.release(folder)[1]:
            raise Ended("not a whole jxl-photo folder")
        if self.child:
            self.child.kill()
        try:
            self.child = engine.Child(self.command(folder), env=paths.toolkit_env(paths.logs_dir(), folder), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except (OSError, engine.Refused) as e:
            raise Ended(f"{type(e).__name__}: {e}"[:300]) from None
        self.key = self.house(folder)
        return True

    def rest(self):
        with self.lock:
            if self.child:
                self.child.kill()
            self.child = None

    def close(self):
        self.closed = True
        c = self.child
        if c:
            c.kill()


class Planner(_Kept):
    """rows.py: one question, one answer."""

    def command(self, folder):
        return paths.child_command("rows") + [folder]

    def ask(self, folder, **q):
        """(its answer, True when it was started for this question: then it knows no folder yet)."""
        with self.lock:
            new = self._open(folder)
            timer = threading.Timer(PATIENCE, self.child.kill)
            timer.daemon = True
            timer.start()
            try:
                if new:
                    self.settings = json.loads(self.child.p.stdout.readline())["ready"]
                    self.key = self.house(folder)
                self.child.p.stdin.write(json.dumps(q).encode("ascii") + b"\n")
                self.child.p.stdin.flush()
                r = json.loads(self.child.p.stdout.readline())
            except (OSError, ValueError, KeyError) as e:
                self.child.kill()
                self.child = None
                raise Ended(f"{type(e).__name__}: {e}"[:300]) from None
            finally:
                timer.cancel()
            if "error" in r:
                raise Ended(r["error"])
            return r, new


class Judge(_Kept):
    """`jxl_photo.py list --json`. Its answers come in the order of the questions; a newer
    one ends a check that is at work, and that one's answer says so ("dropped")."""

    def __init__(self):
        super().__init__()
        self.waiting = deque()

    def house(self, folder):
        return _stamp(folder)                        # (it looks at the settings itself before each answer)

    def at_work(self):
        return bool(self.waiting)                    # a save, above all, is never broken off by another question

    def command(self, folder):
        # As in make.py: in a test it would write into the home folder.
        if os.environ.get(toolkit.ONLY) == "beside" and not os.path.exists(os.path.join(folder, toolkit.CONFIG)):
            raise engine.Refused(f"{toolkit.ONLY}: no presets file beside the scripts")
        return engine.list_json_cmd(folder)

    def send(self, folder, words, done, tell=lambda x: None):
        """done(answer) is called once, on another thread; tell(x) for each word on the way."""
        with self.lock:
            if self._open(folder):
                self.waiting = deque()
                threading.Thread(target=self._read, args=(self.child, self.waiting), daemon=True, name="list --json").start()
            self.waiting.append((done, tell))
            try:
                self.child.p.stdin.write(json.dumps({"schema": 1, **words}).encode("ascii") + b"\n")
                self.child.p.stdin.flush()
            except OSError:
                self.child.kill()                    # _read answers for it

    def ask(self, folder, words, tell=lambda x: None):
        """The answer; the program is ended when nothing at all is heard for PATIENCE."""
        got, heard = [], threading.Event()

        def news(x):
            tell(x)
            heard.set()
        self.send(folder, words, lambda a: (got.append(a), heard.set()), news)
        while not got:
            if not heard.wait(PATIENCE):
                self.rest()
                heard.wait(10)
                break
            heard.clear()
        return got[0] if got else {"done": False, "why": "failed", "error": "no answer"}

    def _read(self, child, waiting):
        why = "it ended"
        try:
            for line in child.p.stdout:
                d = json.loads(line)
                if d.get("at") == "row":
                    if waiting:
                        waiting[0][1](d)
                elif waiting:
                    waiting.popleft()[0](d)
        except (OSError, ValueError) as e:
            why = f"{type(e).__name__}: {e}"[:300]
        child.kill()
        with self.lock:                              # (no question is being written: each of them gets its word)
            left = list(waiting)
            waiting.clear()
        for done, _ in left:
            done({"done": False, "why": "failed", "error": why})


# --- what is being made ----------------------------------------------------------------------------

class Line:
    """One folder. What of it may be handed on or changed, and by whom, stands in a table at the top
    of tests/test_gui_lists_owns.py. way: {"n": None (a new folder) or a mode, "sub": of mode 7, "to":
    where the new folder lies when that is not beside this one, or the one folder of mode 2}; None: not proposed
    yet. own: the new folder that this very folder has already, in the list that was opened or by the
    conversion that is kept up to date; it is never another line's. n: its number in the list that was
    opened, 0 for a new one; base: (way, folders left out, folder of results) it has there.
    Where its photos go (Draft.names) and whether it is off (Lists.offs) is worked out, never kept."""

    def __init__(self, id_, src, hint=None, given=False, n=0):
        self.id, self.src, self.hint, self.way, self.given = id_, src, hint, hint if given else None, given
        self.leave, self.folder, self.own = [], "", ""      # leave: folders left out by name; folder: another name for the folder of results
        self.s, self.of, self.part = "?", {}, False  # ok, gone, unread; {kind: photos}
        self.facts, self.of_task = {}, ""            # rows.py: propose, and of which work
        self.plan, self.of_plan = None, ""           # its answer, and to which words
        self.why = []                                # what the check says of it: [{"k", "a", "b", "c"}]
        self.note = []                               # and what stops nothing: the lists that bring files back into its folder
        self.n, self.base, self.kept, self.found = n, None, [], False                      # kept: columns without a word here; found: a list without modes, this is what the wizard finds
        self.lazy, self.last = False, None           # lazy: nobody has looked into its folder yet; last: its photos, as Sync last knew them

    def loses(self):
        """The cells of its line in the file that go when it is saved with the way it has now."""
        if not self.base or not self.way:
            return []
        was, now = (2 if w["n"] is None else w["n"] for w in (self.base[0], self.way))
        return [c for c in [*self.kept, *(["ExportJxlFolder"] if self.base[2] else [])] if was in GOES.get(c.lower(), ()) and now not in GOES[c.lower()]]

    def unknown(self):
        """Its cells that nobody here knows what they do in another way: so it keeps the one it has."""
        return [c for c in self.kept if c.lower() not in GOES and c.lower() not in STAYS]

    @property
    def name(self):
        return os.path.basename(self.src.rstrip("\\/")) or self.src


def fixed_words(task):
    """What of the choice for all decides what a file is: that of a list which has made some stays."""
    return [k for k in TASKS[task][2] if k != "e" or not task.startswith("archive")]


def _opts_of(task, r):
    """The recipe of a list, as the page has it."""
    return {k: {"sRGB": "srgb", "": "own"}.get(r[word]) if word == "icc" and word in r else r.get(word) for word, k in WORDS.items() if k in TASKS[task][2]}


def beside(task, opts):
    """What the new folder beside is called after the folder's own name."""
    if task == "archive_tiff":
        return make.COPIES if (opts["d"] or 0) > 0.1 else convert.FOLDERS["masters"]
    if task == "derive_jxl":
        return convert.FOLDERS["phone" if opts["long"] else "srgb" if opts["icc"] == "srgb" else "light"]
    return {"archive_jpeg": convert.FOLDERS["pack"], "export_jpeg": "JPEG copies", "export_png": "PNG copies", "restore_tiff": convert.FOLDERS["tiff"], "recover_jpeg": convert.FOLDERS["jpeg"]}[task]


_OURS = tuple(" - " + n for n in (convert.FOLDERS["masters"], make.COPIES, convert.FOLDERS["pack"]))


def _short(name, task):
    """The photos' own name, without what this window called the folder of their masters."""
    end = next((e for e in _OURS if TASKS[task][0] == "jxl" and name.endswith(e) and name != e), "")
    return name[:-len(end)] if end else name


def _presets(folder):
    """The names in its presets file; none when it can't be read."""
    try:
        with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
            return set(json.load(f).get("presets") or ())
    except (OSError, ValueError, AttributeError):
        return set()


def _at(folder):
    return os.path.dirname(folder.rstrip("\\/"))


def _place(src, out):
    """The way of a folder whose new folder is this one."""
    return {"n": None, "sub": "", "to": "" if lines.norm(_at(out)) == lines.norm(_at(src)) else _at(out)}


def _way_of(row):
    """The way of a line that was read, as the page has it."""
    m = row["mode"]
    if m == 2 and row.get("keep_folders"):
        return _place(row["source"], row["output"])
    return {"n": m, "sub": row.get("subfolder", ""), "to": row.get("output", "") if m == 2 else ""}


def made_by_us(name, task):
    """Is this a folder as this window calls those it fills with what was made from photos of this kind?"""
    kind = TASKS[task][0]
    ends = {"tiff": (convert.FOLDERS["tiff"],), "jpeg": (convert.FOLDERS["jpeg"], "JPEG copies", convert.FOLDERS["srgb"], convert.FOLDERS["phone"]),
            "jxl": (convert.FOLDERS["phone"], convert.FOLDERS["srgb"], convert.FOLDERS["light"])}[kind]
    return re.search("^.+ - (" + "|".join(map(re.escape, ends)) + r")( \d[\d.]*)?$", name) is not None


def cannot(task):
    """{mode: why it is not offered}: in words of Convert's page."""
    return ways.cannot("tiff", {}, ()) if task == "restore_tiff" else ways.cannot("srgb", {"format": "jxl"}, ()) if task == "derive_jxl" else {}


WORDS = {"distance": "d", "effort": "e", "quality": "quality", "size": "long", "icc": "icc", "sharpen": "sharpen"}      # {of the command: of the page}


def _said(word, v):
    """A choice of the page in the command's words; None: nothing is asked for."""
    return {"srgb": "sRGB", "own": ""}[v] if word == "icc" and v is not None else v


class Draft:
    """kind: "new"; "view" (a list that was opened, only shown); "change" (it is saved under its
    name); "like" (another one, made from it). base: what was opened (Lists.open)."""

    def __init__(self):
        self.kind, self.base, self.restored = "new", None, False
        self.era = 0                                 # goes on when the scripts' settings are others (Lists._settled_anew)
        self.id, self.more = time.time_ns(), 0       # more: reasons beyond those that were named
        self._names = None                           # names(), of which turn
        self.true = None                             # the recipe for which the names of the lines' own folders are true, where they follow it: not in a list of the user's
        self.gone = []                               # lines of the opened list that were taken out: put in again they are what they were
        self.rooms, self.proven, self.claims = {}, {}, None          # what was asked of folders (Lists._rooms), and where other lists write (Lists._claims)
        self.made, self.empty = None, set()          # has it made anything (Lists._has_made)? empty: the lines that have not
        self.fresh = ""                              # the preset that was deleted, and whose lines these were
        self.half = False                            # its lines are saved and its recipe is not
        self.task, self.opts = "archive_tiff", {k: dict(v[2]) for k, v in TASKS.items()}
        self.lines, self.last, self.name = [], 0, ""
        self.turn = 0                                # each change; an answer to an older one counts no more
        self.seen, self.stood = 0, None              # how often it was looked at again after a run (Lists._after_run); the new folders before that
        self.free = ""                               # the name it would get, when its own is taken
        self.trouble, self.away, self.checked = None, False, -1
        self.stuck = False                           # did the check itself say no to the whole list? (After a save that failed one may press again.)
        self.undo = None                             # {"ways": {id: (way, given)}, "to": id of one of them, "unfit": [names]}

    def line(self, id_):
        x = next((x for x in self.lines if x.id == id_), None)
        if x is None:
            raise Problem("err.gone")
        return x

    # -- the new folders

    def output(self, x, way=None):
        """The new folder of this line, or the one it would have in this way."""
        w = way or x.way
        if w != x.way:
            return self.names(x, w)["out"].get(x.id) or self._called(x, w)
        if x.id not in self.names()["out"]:
            self._names = None
        return self.names()["out"].get(x.id) or self._called(x, w)

    def _called(self, x, w, name=None):
        """In another list of folders that have masters already the distance stands in the name (the owner's
        decision: masters of two distances never lie in one folder), also where these lie in the photos' own folders."""
        d = self.opts[self.task]["d"] if self.kind == "like" and x.base and self.task == "archive_tiff" and self.another() else None
        return os.path.join(w["to"] or _at(x.src), f"{name or _short(x.name, self.task)} - {beside(self.task, self.opts[self.task])}" + (f" {d:g}" if d is not None else ""))

    def fixed(self, x, w):
        """The folder it has already, when it goes to where that is, and as long as what is made is what lies
        there: another list with another recipe begins new ones, and where nothing was made yet the name
        follows the recipe. "" else."""
        if not x.own or lines.norm(_at(x.own)) != lines.norm(w["to"] or _at(x.src)) or self.kind == "like" and self.another():
            return ""
        return x.own if not self.true or beside(self.task, self.true) == beside(self.task, self.opts[self.task]) else ""

    def another(self):
        """Is what decides about a file (fixed_words) other than in the list that was opened?"""
        o, was = self.opts[self.task], _opts_of(self.task, self.base["recipe"]) if self.base else self.true or {}
        return any(o[k] != was.get(k, o[k]) for k in fixed_words(self.task))

    def crowded(self, x):
        """In another list with another recipe: does this line still put its files where the first list puts them? In
        the photos' own folders there is no other name to give way to: it needs a new folder. By the way it goes, and
        where that is another one by the files themselves (rows.py: plan, "first"); None: these are being asked."""
        place = lambda w, folder: (2, lines.norm(w["to"])) if w["n"] == 2 else (6, folder.lower()) if w["n"] in (6, 7) else w["n"] or 8      # (0 and 8: next to each photo)
        if self.kind != "like" or not x.base or not x.way or x.way["n"] is None or not self.another():
            return False
        if x.base[0]["n"] is not None and place(x.way, x.folder) == place(x.base[0], x.base[2]):
            return True
        if x.lazy or x.s not in ("?", "ok"):         # (a folder that is not here: only its way can be told)
            return False
        return bool((x.plan or {}).get("first")) if x.s == "ok" and x.of_plan == Lists._key(self, x) else None

    def _other_names(self, x, w):
        """What a new folder may be called where its name is another's: by all of its own name, then by
        the folders it lies in, one more each time, then by a number."""
        up = [p.rstrip(":") for p in re.split(r"[\\/]+", _at(x.src)) if p]
        if x.name != _short(x.name, self.task):
            yield self._called(x, w, x.name)
        for n in range(1, len(up) + 1):
            yield self._called(x, w, f"{x.name} ({' '.join(up[-n:])})")
        for n in itertools.count(2):
            yield self._called(x, w, f"{x.name} ({n})")

    def _at(self, folder):
        """One name for a folder, however it is written, as far as that was asked."""
        k = lines.norm(folder)
        return self.rooms[k]["at"] if k in self.rooms else k

    def _may_have(self, y, f, r):
        """May this line have this new folder? Nobody else writes there, and on the disk it is not there, or
        empty, or holds only what was made of this very source by this kind of work, masters at this very distance. What was not asked
        yet goes for free, and into r: "ask" ([(id, folder)]), "prove" ([(line, folder)]). Where the drive is
        not here, or nobody answers for it, the line waits: r["away"] = {id: why}."""
        k, mine = lines.norm(f), (self.task, lines.norm(y.src))
        at = self._at(f)
        if {k, at} & r["used"] or any((self.claims or {}).get(p, mine) != mine for p in (k, at)):
            return False
        room = self.rooms.get(k)
        if not room:
            r["ask"].append((y.id, f))
        elif room["s"] in ("away", "dim"):
            r["away"][y.id] = {"k": "no_drive" if room["s"] == "away" else "no_answer", "a": os.path.splitdrive(f)[0]}
        elif room["s"] == "full":
            if (*mine, k, self.opts[self.task].get("d")) not in self.proven:
                r["prove"].append((y, f))
            return self.proven.get((*mine, k, self.opts[self.task].get("d")), True)
        return True

    def names(self, x=None, way=None):
        """{"out": {id: the new folder} of every line that gets one, "used": those, what the lines of the file
        have (also those that were taken out, or go another way now), and names that two would have had;
        "ask", "prove", "away": _may_have}. No two are the same: a line of the file keeps its folder,
        whoever joins; who joins gets one that nobody has used, and those that would share one get
        names of their own. x, way: as if this line had this way."""
        if x is None and self._names and self._names["turn"] == self.turn:
            return self._names
        out, used, free = {}, set(), {}
        r = {"turn": self.turn, "out": out, "used": used, "ask": [], "prove": [], "away": {}}

        def take(f, sure=True):
            used.update((lines.norm(f), self._at(f)))
            if not sure and lines.norm(f) not in self.rooms:
                r["ask"].append((0, f))              # (of the lines of a list its real place is among the claims)
        of = lambda y: way if y is x else y.way
        for y in [*self.lines, *self.gone]:
            if y.own:
                take(y.own, bool(y.n))
            for w in (of(y), y.base and y.base[0]):
                if w and w["n"] == 2:
                    take(w["to"], w is not of(y))
        for y in self.lines:
            w = of(y)
            if w and w["n"] is None:
                f = self.fixed(y, w)
                if f:
                    out[y.id] = f
                else:
                    f = self._called(y, w)
                    free.setdefault(self._at(f), []).append((y, w, f))
        left = {}
        for some in free.values():
            for y, w, f in some:
                if len(some) == 1 and self._may_have(y, f, r):
                    out[y.id] = f
                else:
                    more = self._other_names(y, w)
                    left[y.id] = [y, more, next(more)]
        for some in free.values():
            take(some[0][2])
        while left:
            n = Counter(self._at(f) for _, _, f in left.values())
            bad = [i for i, (y, _, f) in left.items() if n[self._at(f)] > 1 or not self._may_have(y, f, r)]
            if not bad:
                break
            for i in bad:
                left[i][2] = next(left[i][1])
        for i, (_, _, f) in left.items():
            out[i] = f
            take(f)
        if x is None:
            self._names = r
        return r

    def named(self):
        """Does every line that gets a new folder know which?"""
        r = self.names()
        return not (r["ask"] or r["prove"] or r["away"])

    def makers(self):
        """The lines that may have made something: those of the opened list, or of one whose preset is gone, and the
        one whose folder a conversion has filled, be that a new one or the photos' own (base)."""
        return [x for x in [*self.lines, *self.gone] if x.n or x.own or x.base] if self.kind in ("new", "change") else []

    def locked(self):
        """Does it keep its distance, size and the like? True: it has made something, or that can't be told;
        None: it is being asked."""
        return False if self.made is False or not self.makers() else self.made

    def mixed(self, x, w):
        """Did it have to give way to another line's folder?"""
        return w["n"] is None and not self.fixed(x, w) and lines.norm(self.output(x, w)) != lines.norm(self._called(x, w))

    def towards(self, x, way):
        """A new folder, and no word where: that is the place of the one it has."""
        return _place(x.src, x.own) if way["n"] is None and not way["to"] and x.own else dict(way)

    def proposed(self, x):
        """A line has got its first way. True: others may be called otherwise by that. (Thousands of
        lines get theirs one after the other: so nothing of all is worked out anew each time, unless
        what is known of them is older than the last change, or another has the same name.)"""
        had = self._names if self._names and self._names["turn"] == self.turn else None
        self.turn += 1
        if not had:
            return True
        if x.way["n"] is None:
            f = self.fixed(x, x.way)
            if not f:
                f = self._called(x, x.way)
                if not self._may_have(x, f, had):
                    return True
            had["used"].update((lines.norm(f), self._at(f)))
            had["out"][x.id] = f
        had["turn"] = self.turn
        return False

    def words(self, x, way=None, leave=None, folder=None, out=None):
        """The line as `list --json` has it. out: its new folder, when that is known."""
        w, n = way or x.way, (way or x.way)["n"]
        leave, folder = x.leave if leave is None else leave, x.folder if folder is None else folder
        d = {"source": x.src, "mode": 2 if n is None else n}
        if n is None:
            d.update(output=out or self.output(x, w), keep_folders=True)
        elif n == 2:
            d["output"] = w["to"]
        elif n == 7:
            d["subfolder"] = w["sub"]
        if folder and n in (6, 7) and self.task in RENAMES:
            d["folder"] = folder
        if leave and self.task in EXCLUDES:          # (the cell takes the place of the scripts' own names: they stay)
            d["exclude"] = list(dict.fromkeys([*x.facts.get("leaves", ()), *leave]))
        return d

    def sent(self, x, way=None):
        """The line as it goes to the command: an old one by its number, with what changed of it."""
        now = self.words(x, way)
        if not x.n:
            return now
        was = self.words(x, *x.base, out=x.own) if x.base else {}
        d = {k: v for k, v in now.items() if k != "source" and (was.get("mode") != now["mode"] or was.get(k) != v)}
        # What it had, and has no more: a cell that nobody empties goes on counting, in its new way too.
        none = {"keep_folders": (False, (2,)), "folder": ("", (6, 7)), "exclude": (x.facts.get("leaves", []), range(9))}
        d.update({k: v for k, (v, modes) in none.items() if k in was and k not in now and now["mode"] in modes})
        return {"n": x.n, **d}

    def recipe(self):
        """What holds for all, in the command's words. Of a list that was opened only what is other now:
        the rest stays as it is, also what its lines have each in their own way."""
        o = self.opts[self.task]
        all_ = {k: _said(k, o[WORDS[k]]) for k in TASKS[self.task][1]}
        return {k: v for k, v in all_.items() if v is not None and self.base["recipe"].get(k) != v} if self.base else {"task": self.task, **all_}

    def without(self):
        have = {x.n for x in self.lines}
        return [n for n in range(1, self.base["rows"] + 1) if n not in have] if self.base else []

    def moved(self):
        """Are its lines others than those that were opened?"""
        return [self.sent(x) if x.way else 0 for x in self.lines] != [{"n": n} for n in range(1, self.base["rows"] + 1)] if self.base else bool(self.lines)

    def dirty(self):
        """Is there anything one would lose?"""
        return self.kind != "view" and (self.moved() or bool(self.base and (self.recipe() or self.kind == "like" or self.base["form"] not in ("ok", "old"))))       # (a file that can't be read as a list is mended by saving it)

    def after(self):
        """What the list will say once it is saved: {"rows": its lines in the words of the command, each
        whole, "leaves": the names the scripts leave out by themselves, "recipe"}. Kept with the draft for as
        long as it is being saved (Lists._written)."""
        rows, leaves = [], set()
        for x in self.lines:
            leaves |= {n.lower() for n in x.facts.get("leaves", ())} if self.task in EXCLUDES else set()
            rows.append({**self.words(x), "exclude": list(x.leave) if x.n or self.task in EXCLUDES else [], **({"folder": x.folder} if x.n and self.task not in RENAMES else {})})
        return {"rows": rows, "leaves": sorted(leaves), "recipe": {**(self.base["recipe"] if self.base else {}), **{k: v for k, v in self.recipe().items() if k != "task"}}}

    @property
    def now(self):
        """For which work, and with which settings of the scripts, a line was asked."""
        return f"{self.task} {self.era}"

    def called(self):
        """Its name: the user's, else that of the folder all of them lie in."""
        if self.base and self.kind != "like":
            return self.base["preset"]
        if self.name or self.base:
            return self.name or self.base["preset"]
        what = beside(self.task, self.opts[self.task])
        if not self.lines:
            return ""
        try:
            top = self.lines[0].src if len(self.lines) == 1 else os.path.commonpath([x.src for x in self.lines])
        except ValueError:                           # two drives
            top = ""
        return make.preset_name(" - ".join(filter(None, (_short(os.path.basename(top.rstrip("\\/")), self.task), what))))

    def sign(self):
        """What the page shows, handed back with the press."""
        return routine._sum([self.kind, self.called(), self.recipe(), [[x.src, x.way and self.sent(x)] for x in self.lines]])

    # -- on the disk

    KEPT = ("src", "hint", "way", "given", "leave", "folder", "own", "n", "base", "kept", "found", "lazy", "last")

    def data(self):
        its = lambda some: [{k: getattr(x, k) for k in self.KEPT} for x in some]
        return {"kind": self.kind, "base": self.base, "task": self.task, "opts": self.opts, "name": self.name, "true": self.true, "half": self.half, "fresh": self.fresh, "lines": its(self.lines), "gone": its(self.gone)}

    @classmethod
    def of(cls, k):
        """From the disk again; ValueError and its like when it is none."""
        d = cls()
        d.kind, d.base, d.task, d.name = k["kind"], k["base"], k["task"], str(k["name"])
        if d.kind not in ("new", "change", "like") or (d.kind == "new") != (d.base is None) or d.task not in TASKS:
            raise ValueError("kind")
        d.opts.update({t: {**o, **{x: v for x, v in k["opts"][t].items() if x in o}} for t, o in d.opts.items() if t in k["opts"]})
        d.true, d.half, d.fresh = k["true"], bool(k["half"]), str(k.get("fresh") or "")
        for y in [*k["lines"], *k["gone"]]:
            d.last += 1
            x = Line(d.last, y["src"])
            for a in cls.KEPT:
                setattr(x, a, y[a])
            (d.lines if d.last <= len(k["lines"]) else d.gone).append(x)
        d.turn = 1
        d.sign(), d.dirty()                          # (all of it can be read)
        return d


def fits(plan):
    """Does this way take any photo of the line? Where there is none of all, nobody can say it does not."""
    return "at" in plan and (bool(plan["at"]) or not plan["left"])


# --- the whole ----------------------------------------------------------------------------------------

def _same_words(row, want, leaves):
    """Does this line of a file say what was to be written?"""
    def of(r):
        m, names = r["mode"], {str(n).lower() for n in r.get("exclude") or ()} | leaves
        return (lines.norm(r["source"]), m, lines.norm(r.get("output")) if m == 2 else "", m == 2 and bool(r.get("keep_folders")), r.get("subfolder") or "" if m == 7 else "", r.get("folder") or "" if m in (6, 7) else "", names)
    return of(row) == of(want)


def _same_recipe(now, want):
    """The words of a recipe; what is not asked for is not there, or empty. (How many at a time changes no photo.)"""
    of = lambda r, k: None if r.get(k) in (None, "", "none") or k == "size" and not r[k] else r[k]
    return all(of(now, k) == of(want, k) for k in {*now, *want} - {"workers"})


class Lists:
    def __init__(self, app):
        self.app, self.draft, self.lock = app, None, threading.RLock()
        self.work = threading.Condition(self.lock)
        self.planner, self.judge = Planner(), Judge()
        self.todo = self.todo_of = None              # _next
        self.first, self.jobs = 0, deque()           # the line that is looked at; what was asked for beside the lines
        self.doing, self.at, self.trouble, self.saved, self.said = "", None, None, None, None
        self.able = {}                               # {the stamp of a folder: does its jxl-photo know the command}
        self.asked = self.failed = None              # (the draft, its turn) of the last check; and of one that got no answer
        self.threads, self.over, self.dirty = [], False, threading.Event()
        self._offs, self._nums = None, {}            # offs(), of what; the numbers of folders that were asked for it
        self._claimed = None                         # (the presets, the file of the routines, _claims) of the last time
        self.ran = False                             # has a run ended since the lines were asked (_after_run)?
        self.house = None                            # with which scripts and settings the lines were asked (_Kept.house)
        self.kit = None                              # the jxl-photo folder all of this is of
        self.shelf, self.shelved = drafts.Shelf(), False                                   # shelved: was a draft of an earlier window looked for?

    # -- telling

    def tell(self):
        """To the page, a few times a second at most: with thousands of lines each word costs it."""
        self._begin()
        self.dirty.set()

    def _teller(self):
        while not self.over:
            self.dirty.wait()
            self.dirty.clear()
            if self.over:
                return
            try:
                self.app.notify({"t": "lists", **self.public()})
                self._shelve()
            except Exception as e:
                print(f"lists: {type(e).__name__}: {e}", file=sys.stderr)
            time.sleep(0.12 + len(self.draft.lines if self.draft else ()) / 2500)

    def _begin(self):
        with self.lock:
            if self.threads or self.over:
                return
            self.threads = [threading.Thread(target=f, daemon=True, name=f"lists {f.__name__}") for f in (self._teller, self._worker, self._checker)]
        for t in self.threads:
            t.start()

    def close(self):
        """The window is gone. A save that is at work ends with nothing written, or all of it."""
        with self.lock:
            self.over = True
            self.work.notify_all()
            if self.doing != "saving":               # (what is being saved is written there as such)
                self._shelve()
            self.shelf.free()
        self.dirty.set()
        self.planner.close()
        self.judge.close()

    # -- what is not saved yet

    def _shelve(self, saving=None):
        """Into the file of this window, or out of it."""
        with self.lock:
            d = self.draft
            if d and d.dirty() and self.doing != "restoring":
                self.shelved = True                  # (begun while a run went on, before anybody could look for an older one: that waits for the next window)
            if self.doing in ("saving", "restoring") and saving is None or not self.shelved or self.kit not in (None, toolkit.known_as(self.folder())):
                return
            if d and d.dirty():
                self.shelf.keep({"schema": drafts.SCHEMA, "kit": toolkit.known_as(self.folder()), "at": time.time(), **d.data(), **({"saving": saving} if saving else {})})
            else:
                self.shelf.drop()

    def _same_house(self):
        """Another jxl-photo folder was chosen: what was being made belongs to the one before, and
        waits there."""
        with self.lock:
            now = toolkit.known_as(self.folder())
            if self.kit is not None and self.kit != now and not self.doing:
                d, self.draft, self.saved, self.said, self.trouble = self.draft, None, None, None, None
                if d and d.dirty() and self.shelved:
                    self.shelf.keep({"schema": drafts.SCHEMA, "kit": self.kit, "at": time.time(), **d.data()})
                self.shelf.free()
                self.shelved = False
            self.kit = now

    def _restore(self):
        """What an earlier window left: once, when the page is opened. A save that was cut
        after the command had written is brought to its end; else it is offered again."""
        with self.lock:
            if self.shelved or self.draft and self.draft.dirty() or self.app.today.busy:
                return
            self.shelved = True
            folder = self.folder()
            k = self.shelf.find(toolkit.known_as(folder))
            if not k:
                return
            self.doing = "restoring"                 # (nobody begins another one meanwhile, and nothing is written over its file: _shelve)
        try:
            self._take_up(folder, k)
        finally:
            with self.lock:
                self.doing = ""
                self.work.notify_all()
            self.tell()

    def _take_up(self, folder, k):
        try:
            d = Draft.of(k)
            cut = k.get("saving")
            had, after, off = (cut["had"], cut["after"], cut["off"]) if cut else (None, None, None)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            return self.shelf.drop()
        name, what = self._written(folder, d, had, after) if cut else ("", "")
        try:                                         # (the person may have switched something since: only what is this save's own is touched)
            if what == "all":
                noted = self._finish(folder, d, name, off, False)
            elif what == "lines":
                d.half = True
                for r in off or ():
                    self._off_after(r, r["name"], False)
                self._rebase(folder, d)
            elif what == "none":
                for r in off or ():
                    self._off_back(r)
        except (made.NotWritten, switches.NotWritten, switches.Unread, Ended):
            noted = False
        if what == "all":
            return self._over_and_done(d, name, False, noted)
        with self.lock:
            self.draft, d.restored = d, True
            d.turn += 1
            self.work.notify_all()

    def folder(self):
        return self.app.today.folder or toolkit.own()

    def can(self):
        """Does the jxl-photo of this folder know the command? None: it is being asked."""
        f = self.folder()
        if toolkit.is_own(f):
            return True
        k = _stamp(f)
        if k not in self.able:
            self.able[k] = None

            def ask():
                try:
                    a = self.judge.ask(f, {})
                    ok = a.get("done") is True and "save" in (a.get("do") or ())
                except Ended:
                    ok = False
                with self.lock:
                    self.able[k] = ok
                    self.work.notify_all()
                self.tell()
            threading.Thread(target=ask, daemon=True, name="list --json?").start()
        return self.able[k]

    def public(self):
        with self.lock:
            d = self.draft
            return {"can": self.can(), "folder": self.folder(), "doing": self.doing, "at": self.at, "trouble": self.trouble, "saved": self.saved, "said": self.said, "draft": d and self._shown(d)}

    def _shown(self, d):
        kind, b = TASKS[d.task][0], d.base
        name = d.called()
        return {"mode": d.kind, "dirty": d.dirty(), "restored": d.restored, "may": bool(b) and self.may_change(d), "base": b and {**{k: b[k] for k in ("preset", "ours", "also", "form", "kept", "locked", "differ", "by", "file")}, "long": b["rows"] > MOST}, "fresh": d.fresh,
                "locked": d.locked(), "moved": d.moved(), "loses": dict(sorted(Counter(c for x in d.lines for c in x.loses()).items())) if b and d.kind != "view" else {},
                "task": d.task, "opts": d.opts[d.task], "name": name, "mine": bool(d.name), "free": d.free if d.free and d.free != name else "", "sign": d.sign(), "kind": kind,
                "id": d.id, "seen": d.seen, "more": d.more, "checking": bool(d.lines) and d.kind != "view" and d.checked != d.turn, "trouble": d.trouble or ({"key": "ls.half", "what": "", "file": "", "said": ""} if d.half else None), "away": d.away, "ready": self._ready(d),
                "undo": d.undo and {"changed": self._changed(d), "unfit": d.undo["unfit"][:NAMES], "n": len(d.undo["unfit"]), "held": d.undo["held"][:NAMES], "held_n": len(d.undo["held"])},
                "lines": [self._line(d, x, kind, off, away) for off, away in [(self.offs(d), d.names()["away"] if d.kind != "view" else {})] for x in d.lines]}

    def _beside_it(self, d):
        """The presets of the menu that run the very file of the opened list, too: it is one file, but each
        preset has switches of its own."""
        t = self.app.today
        path = lambda p: lines.norm((p.get("list") or {}).get("path"))
        p = t.by_name(d.base["preset"])
        return [q["name"] for q in t.presets if p and q["name"] != p["name"] and path(p) and path(q) == path(p)]

    def offs(self, d, name=""):
        """The ids of the lines that Sync does not run, or will not once it has read the list: asked of its
        file at this moment, never kept with a line. One that is in the list is off or on as it is there,
        whatever way it gets here; one that is put in is off when Sync has kept that of its folder, under
        this name or another (switches.will). Another list made from this one begins with the same lines
        off, but not when the whole list was. name: of another preset that runs the same file."""
        t, name = self.app.today, name or d.base and d.base["preset"]
        p, e = (t.by_name(name), t.entry(name)) if d.base else (None, None)
        if not p or not e["off"] and not e["all"] or e["all"] and d.kind == "like":
            return frozenset()
        c = self._offs
        if c and c[0] is d and c[1] == d.turn and c[2] is p and c[3] is e:
            return c[4]
        keys, off, norm = t.keys_of(p), t.off_by(p), lines.norm
        same = [norm(r["src"]) for r in p["rows"]] == d.base["srcs"]
        there = {norm(r["src"]): k in off for r, k in zip(p["rows"], keys)}
        kept = {norm(x["src"]) for x in switches.kept(e, keys, t.written(p["name"]))}
        out = set()
        for x in d.lines:
            k = norm(x.src)
            if e["all"] or (keys[x.n - 1] in off if same else there.get(k, k in kept)) if x.n else d.kind != "like" and (e["all"] or k in kept):
                out.add(x.id)
        if not e["all"]:                             # and what Sync makes of that, by the numbers of the folders
            will, sim = self._switch_keys(d, name), {"all": False, "known": None, "off": {} if d.kind == "like" else dict(e["off"])}
            plan = self._off_changes(e, d.lines, out, will, d.kind == "like", t.written(name), keys)
            for u in [*plan["free"], *plan["old"]]:
                sim["off"].pop(u, None)
            sim["off"].update(plan["put"])
            here = {will[x.id]: x.src for x in d.lines if x.id in will}
            its = switches.will(sim, here, t.written(name) and d.kind != "like", self._number(sim))
            out = {x.id for x in d.lines if (will[x.id] in its if x.id in will else x.id in out)}
        self._offs = d, d.turn, p, e, frozenset(out)
        return self._offs[4]

    def _number(self, e):
        """switches.number for this: of a folder that is off always asked anew, for it may have got another name;
        of the others once, or as Sync knew it when it read the lists. Never of the network: nothing lasts there."""
        off, seen, nums = {lines.norm(y["src"]) for y in e["off"].values()}, {lines.norm(p): n for p, n in getattr(self.app.today, "seen", {}).items()}, self._nums

        def ask(p):
            k, drive = lines.norm(p), os.path.splitdrive(p)[0] + os.sep
            if drive not in nums:
                nums[drive] = not drive.startswith("\\\\") and switches.lasting(drive)
            if not nums[drive]:
                return ""
            if k in off or k not in seen and k not in nums:
                nums[k] = switches.number(p)
            return nums[k] if k in nums else seen[k]
        return ask

    def _switch_keys(self, d, name=""):
        """{id: what Sync will know the line by (lines.key)} as far as can be told before it is written."""
        p = self.app.today.by_name(name or d.base["preset"]) if d.base else None
        rows = p["rows"] if p and [lines.norm(r["src"]) for r in p["rows"]] == d.base["srcs"] else []
        plain = next((rows[x.n - 1]["marker"] for x in d.lines if x.n and rows and "exportmarker" not in map(str.lower, x.kept)), "") or next((x.facts["names"]["marker"] for x in d.lines if x.facts.get("names")), "") or {"None": ""}.get(m := _marker(self.folder()), m) or "_EXPORT"
        marked = {x.id for x in d.lines if "exportmarker" in map(str.lower, x.kept)}
        out = {}
        for x in d.lines:
            if not x.way:
                continue
            r = rows[x.n - 1] if x.n and rows else None
            if r and d.sent(x) == {"n": x.n}:
                out[x.id] = lines.key(r)
                continue
            w = d.words(x)
            own = r and x.id in marked and (w["mode"] in (6, 7) or w["mode"] == r["mode"])
            out[x.id] = lines.key({"src": x.src, "dst": w["output"] if w["mode"] == 2 else x.src if w["mode"] == 0 else "", "mode": w["mode"], "marker": r["marker"] if own else plain, "from": w.get("subfolder", ""), "to": w.get("folder", "")})
        return out

    def _line(self, d, x, kind, off=(), away={}):
        plan = x.plan if x.s == "ok" and x.of_plan == self._key(d, x) else None      # (one of the choice before says nothing)
        p = plan if plan and "at" in plan else None
        r = {"id": x.id, "name": x.name, "at": os.path.dirname(x.src), "s": x.s, "way": x.way and {"n": x.way["n"], "sub": x.way["sub"]}, "of": x.of.get(kind), "n": len(p["at"]) if p else None}
        if x.lazy:
            r["lazy"], r["n"] = True, x.last
        if x.id in off:
            r["off"] = True
        if x.kept or x.found:
            r["kept"], r["found"] = [c for c in x.kept if c not in x.loses()], x.found
        if x.n and x.way and d.kind != "view" and len(d.sent(x)) > 1:
            r["other"] = True                        # it will be written anew
        if x.why or x.id in away or d.crowded(x):
            r["why"] = ([away[x.id]] if x.id in away else []) + ([{"k": "crowded", "a": d.base["preset"]}] if d.crowded(x) else []) + x.why
        if x.note:
            r["note"] = x.note
        if plan and p is None:
            r["refused"] = plan["refused"]
        if x.part:
            r["part"] = True
        if not x.given and x.way and x.way["n"] in (6, 7) and (x.facts.get("auto") or [None])[0] == x.way["n"]:
            r["auto"] = True
        if p and not p["at"] and x.way["n"] == 7 and x.facts.get("subs"):       # none in this folder: where are they?
            sub, n = max(x.facts["subs"].items(), key=lambda s: s[1])
            r["else"] = {"a": f"{x.facts['names']['marker']}\\{x.way['sub']}", "sub": sub, "n": n, "c": f"{x.facts['names']['marker']}\\{sub}"}
        return r

    @staticmethod
    def _ready(d):
        """Each line has its way, and nothing the check has found stands against it."""
        return bool(d.lines) and d.kind != "view" and (d.kind != "change" or d.dirty()) and all(x.way for x in d.lines) and d.named() and d.checked == d.turn and not d.stuck and not any(x.why or d.crowded(x) is not False for x in d.lines)

    @staticmethod
    def _changed(d):
        out = {}
        for x in d.lines:
            was = d.undo["ways"].get(x.id)
            if was and was[0] and x.way and was[0] != x.way:
                k = json.dumps([{k: w[k] for k in ("n", "sub")} for w in (was[0], x.way)])
                out[k] = out.get(k, 0) + 1
        return [{"n": n, "from": json.loads(k)[0], "to": json.loads(k)[1]} for k, n in out.items()]

    # -- the lines: one after the other, that under the pointer first

    def _change(self, d, x=None):
        """Something in it is other than before."""
        d.turn += 1
        d.trouble, d.stuck, d.half = None, False, False
        if d.undo and (x is None or x.id in d.undo["ways"]):
            d.undo = None
        self.trouble = self.todo = None
        self.work.notify_all()
        self.tell()

    def run_over(self):
        """A run that writes has ended, here or in another window. Only noted, for whoever says it may hold a lock
        of its own: the worker finds it."""
        self.ran = True

    def _after_run(self, d):
        """What was said of the files that are there is of before the run: all of it is asked again. Nobody has
        changed the list by that: what was chosen, a way back, and the word on a save that failed stay. The check
        is asked once more only when a new folder is called otherwise now (_see_rooms)."""
        out = d.names()["out"] if d.kind != "view" else {}
        self._anew(d)
        d.stood = out if d.kind != "view" and not d.named() else None
        for x in d.lines:
            x.s = x.s if x.lazy else "?"
        d.seen += 1
        self.todo = None
        self.tell()

    def _anew(self, d):
        """Nothing that was asked of the disk for all of the list counts any more."""
        d.rooms, d.proven, d.made, d.empty, d._names = {}, {}, None, set(), None
        self._claimed, self._offs, self._nums = None, None, {}

    def _next(self):
        """The next piece of work. todo: the lines that may need one, None when any may; what needs
        nothing goes out of it, so that thousands are not gone through for each."""
        d = self.draft
        if self.ran and not (self.doing or self.app.working or self.app.today.other is not None):      # (never while one goes on: its end says so again)
            self.ran = False
            if d:
                self._after_run(d)
        if self.jobs:
            return self.jobs.popleft()
        if not d or not self.can():
            return None
        if d.kind != "view" and (d.names()["ask"] or d.names()["prove"]):
            return lambda: self._see_rooms(d)
        if self.todo is None or self.todo_of is not d:
            self.todo, self.todo_of = {x.id: x for x in d.lines}, d
        need = lambda x: not (x.lazy and x.way) and (x.s == "?" or x.s == "ok" and (x.of_task != d.now or not x.way or x.of_plan != self._key(d, x)) or not x.way)
        x = self.todo.get(self.first)
        if not x or not need(x):
            if d.kind == "change" and d.made is None or d.kind == "new" and d.made is None and d.makers():
                return lambda: self._has_made(d)
            for i in list(self.todo):
                x = self.todo[i]
                if need(x):
                    break
                del self.todo[i]
            else:
                return None
        return lambda: self._see(d, x)

    def _wanted(self, x):
        """Somebody looks at this line: it comes first."""
        self.first = x.id
        if self.todo is not None:
            self.todo[x.id] = x
        self.work.notify_all()

    @staticmethod
    def _key(d, x):
        return json.dumps([d.task, d.era, d.kind == "like", d.sent(x), d.words(x)]) if x.way else ""

    def _ask_of(self, d, x, way=None):
        """The question for the plan of a line. One of a list that was opened is asked with all it has there."""
        b = d.base
        if not b:
            return {"op": "plan", **d.recipe(), "row": d.words(x, way)}
        return {"op": "plan", "gives": d.task, **d.recipe(), "like": b["preset"], "was": b["was"], "ours": b["ours"], "root": x.src, "row": d.sent(x, way)}

    def _settled_anew(self):
        """The scripts, their settings or the marker are others than those the lines were asked
        with: all that was said of them is asked again. True: that was so."""
        with self.lock:
            d, now = self.draft, self.planner.house(self.folder())
            was, self.house = self.house, now
            if was is None or was == now or not was[1]:      # (the scripts have only just said which file it is)
                return False
            if d:
                d.era, half = d.era + 1, d.half
                self._change(d)
                d.half = half
            return True

    def _worker(self):
        while True:
            with self.lock:
                if self.draft and self.draft.lines and self.doing != "saving":
                    self._settled_anew()
                job = self._next()
                while not job:
                    if self.over:
                        return
                    self.work.wait(2 if self.draft and self.draft.lines else None)
                    if self.draft and self.draft.lines and self.doing != "saving":
                        self._settled_anew()
                    job = None if self.over else self._next()
            if self.over:
                return
            try:
                job()
            except Exception as e:                   # (a line's own: _see; this keeps the thread)
                print(f"lists: {type(e).__name__}: {e}", file=sys.stderr)
                time.sleep(0.2)
            self.tell()

    def _see(self, d, x):
        """The next thing that is not known of this line."""
        folder, task, now = self.folder(), d.task, d.now
        try:
            if x.s == "?":
                self._look(folder, x)
            if x.s == "ok" and x.of_task != now:
                r = self._over(folder, x, op="propose", root=x.src, task=task)
                with self.lock:
                    x.facts, x.of_task = r, now
            if not x.way:
                way = self._propose(folder, d, x, task)
                with self.lock:
                    if d.task != task:
                        return
                    x.way, x.hint = way, None
                    x.lazy = False
                    if d.proposed(x):                # (its first way: the check has to know it)
                        self.todo = None
                    self.work.notify_all()
                self._see_rooms(d)
            if x.s != "ok":
                with self.lock:
                    x.plan, x.of_plan = None, self._key(d, x)
                return
            with self.lock:
                key, words = self._key(d, x), {**self._ask_of(d, x), **({"first": True} if d.kind == "like" and x.n and x.way["n"] is not None else {})}
            r = self._over(folder, x, **words)
            with self.lock:
                x.plan, x.of_plan = r, key
        except Ended as e:
            with self.lock:                          # nobody can say it: never "0 photos"
                x.s, x.plan, x.of_task, x.facts = "unread", {"refused": str(e)}, now, x.facts or {}
                x.way = x.way or {"n": None, "sub": "", "to": ""}
                d.turn += 1
                self.todo = None
                x.of_plan = self._key(d, x)
                self.work.notify_all()

    # -- the folders that new files go to

    def _claims(self, folder):
        """{a folder, as it is written and by its real place: ""} of all that any preset writes to or a routine
        has filled; of a routine that was forgotten: (task, source), who may have it again."""
        t, stamp = self.app.today, _file_stamp(made.file())
        c = self._claimed
        if c and c[0] is t.presets and c[1] == stamp:
            return c[2]
        out, ask, presets = {}, [], t.presets

        def put(f, who=""):
            k = lines.norm(f)
            out[k] = who if out.get(k, who) == who else ""
        for p in presets:
            for r, g in itertools.zip_longest(p["rows"], p.get("reach") or ()):
                for f in {x[0] for x in g["out"]} if g else ():
                    put(f)
                if r and r["dst"]:
                    put(r["dst"])
                    ask += [] if g else [(r["dst"], "")]
        e = made.known(folder)[0]
        ask += [(x["output"], "") for some in (e["made"], e["half"]) for r in some.values() for x in r["parts"]] + [(x["output"], (x["task"], lines.norm(x["source"]))) for x in e["past"]]
        if ask:
            said, _ = self.planner.ask(folder, op="room", folders=[f for f, _ in ask])
            for (f, who), room in zip(ask, said["rooms"], strict=True):
                put(f, who), put(room["at"], who)
        self._claimed = presets, stamp, out
        return out

    def _see_rooms(self, d, x=None, way=None):
        """Asks what has to be known of folders before a line may have one (Draft._may_have), until all of it is.
        x, way: only of this line, as if it had this way. Not under the lock: a drive may take its time."""
        folder = self.folder()
        while not self.over:
            with self.lock:
                r, task, at = d.names(x, way), d.task, d.opts[d.task].get("d")
                ask = list(dict.fromkeys(f for i, f in r["ask"] if x is None or i == x.id))
                prove = [(y.src, f) for y, f in r["prove"] if x is None or y is x]
            if not ask and not prove:
                with self.lock:
                    if x is None and d.stood is not None and r["turn"] == d.turn:
                        if r["out"] != d.stood:      # (what the check has seen is not what would be saved)
                            d.turn += 1
                            self.todo = None
                            self.work.notify_all()
                        d.stood = None
                return r
            try:
                claims = self._claims(folder)
                rooms = self.planner.ask(folder, op="room", folders=ask)[0]["rooms"] if ask else []
            except Ended:                            # nobody can say it: the line waits
                claims, rooms = d.claims or {}, [{"at": lines.norm(f), "s": "dim"} for f in ask]
            proven = {(task, lines.norm(src), lines.norm(f), at): whose.all_of(task, src, f, at, lambda: make.Draft._ours(SimpleNamespace(app=self.app, source=src), "pack", f)) for src, f in prove}
            with self.lock:
                had, some = d._names, list(zip(map(lines.norm, ask), rooms))
                d.rooms.update(some)
                d.proven.update(proven)
                # All of them free, and no other name of what somebody has: the names stay as they are. (Thousands of lines get
                # theirs one after the other, and nothing of all is worked out anew each time.)
                if x is None and had is r and not prove and claims is d.claims and all(room["s"] == "free" and (room["at"] == k or room["at"] not in had["used"] and room["at"] not in claims) for k, room in some):
                    had["ask"] = []
                    had["used"].update(room["at"] for _, room in some)
                else:
                    d.claims, d._names = claims, None
                    if x is None:
                        self.todo = None             # (a line whose folder is called otherwise now is asked again)
                self.work.notify_all()

    def _has_made(self, d):
        """Has the list made anything? The next of its lines is asked: is there a result of any of its photos, or
        any file in the new folder it has? One is enough, and so is one of which nobody can say it."""
        with self.lock:
            x = next((x for x in d.makers() if x.id not in d.empty), None)
            if x is None:
                d.made = False
                return
            w, folder = x.base[0] if x.base else {"n": None}, self.folder()
        try:
            if w["n"] is None:
                yes = self.planner.ask(folder, op="room", folders=[x.own])[0]["rooms"][0]["s"] != "free"
            else:
                q = {"op": "plan", "gives": d.task, "like": d.base["preset"], "was": d.base["was"], "root": x.src, "row": {"n": x.n}} if d.base else {"op": "plan", **d.recipe(), "row": d.words(x, *x.base)}
                yes = self.planner.ask(folder, op="look", root=x.src, again=True)[0]["s"] != "ok"
                yes = yes or bool(self._over(folder, x, **q).get("has", True))
        except Ended:
            yes = True
        with self.lock:
            if not yes:
                d.empty.add(x.id)
                return
            d.made = True
            was = _opts_of(d.task, d.base["recipe"]) if d.base else d.true
            if d.another():                          # (it was changed while nobody knew that: in an earlier window, or in this moment)
                d.opts[d.task].update({k: was[k] for k in fixed_words(d.task)})
                self._change(d)

    def _other_now(self, d):
        """Is something other than the page has said it, since it was asked? Asked once more right before
        a save writes anything: what other lists write, what lies in the folders, and what the list has made."""
        with self.lock:
            was, turn = d.names()["out"], d.turn
            fresh = any(x.way["n"] is None and was[x.id] != x.own for x in d.lines)
        if fresh:
            self._read(self.folder())
        with self.lock:
            d.rooms, d._names, self._claimed, self._offs, self._nums = {}, None, None, None, {}
            if d.kind != "like" and d.another():
                d.made, d.empty = None, set()
        while d.made is None and d.makers() and d.another():
            self._has_made(d)
        return d.turn != turn or bool(self._see_rooms(d)["away"]) or d.names()["out"] != was

    def _look(self, folder, x):
        r, _ = self.planner.ask(folder, op="look", root=x.src, again=True)
        with self.lock:
            x.s, x.of, x.part, x.lazy, x.of_task, x.of_plan = r["s"], r["n"], r["part"], False, "", ""

    def _over(self, folder, x, **q):
        """A question over the listing of a line; rows.py lists it again when it was started anew."""
        try:
            r, new = self.planner.ask(folder, **q)
        except Ended:
            new = True
        if new:
            self.planner.ask(folder, op="look", root=x.src)
            r, _ = self.planner.ask(folder, **q)
        return r

    def _propose(self, folder, d, x, task):
        """As the others; as Auto Mode says of its export folders; the new folder beside."""
        new = {"n": None, "sub": "", "to": ""}
        if x.hint and x.hint["n"] not in cannot(task):
            if x.s != "ok" or x.hint["n"] is None or fits(self._over(folder, x, **self._ask_of(d, x, x.hint))):
                return dict(x.hint)
        auto = x.facts.get("auto") if x.s == "ok" else None
        return {"n": auto[0], "sub": auto[1], "to": ""} if auto else new

    def _as_all(self, d, ids, way):
        """The same way for many: only where it takes photos. The others keep theirs, and are named."""
        folder, good, unfit = self.folder(), [], []
        held = [x for x in d.lines if x.id in ids and x.unknown()]
        for x in [x for x in d.lines if x.id in ids and x not in held]:
            ok = way["n"] is None
            try:
                if x.s == "?":
                    self._look(folder, x)
                if not ok and x.s == "ok":
                    ok = fits(self._over(folder, x, **self._ask_of(d, x, way)))
            except Ended:
                pass
            (good if ok else unfit).append(x)
        with self.lock:
            was = {x.id: (x.way, x.given) for x in good}
            for x in good:
                x.way, x.given, x.lazy = d.towards(x, way), True, False
            self._change(d)
            d.undo = {"ways": was, "unfit": [x.name for x in unfit], "held": [x.name for x in held]}
            self.doing = ""

    # -- the check: the latest question counts

    def _checker(self):
        while True:
            with self.lock:
                while True:
                    d = self.draft
                    if self.over:
                        return
                    if d and d.lines and d.kind != "view" and d.turn != d.checked and (d, d.turn) != self.asked and self.doing != "saving" and all(x.way for x in d.lines) and d.named() and self.can():
                        break
                    self.work.wait()
                self.asked = d, d.turn
                turn, some = d.turn, list(d.lines)
                words = {"do": "check", **self._words(d, both=False)}
            try:
                self.judge.send(self.folder(), words, lambda a, d=d, turn=turn, some=some: self._checked(d, turn, some, a))
            except Ended as e:
                self._checked(d, turn, some, {"done": False, "why": "failed", "error": str(e)})

    def _words(self, d, both=True):
        """The whole list for the command. both=False: of a list that is not this window's own the lines
        without the recipe, when both changed: they are saved one after the other."""
        w = {"lists": str(made.own_lists()), "rows": [d.sent(x) for x in d.lines]}
        if not d.base:
            return {"name": d.called(), "workers": convert.lanes_default(), **w, **d.recipe()}
        w.update(was=d.base["was"], without=d.without(), **(d.recipe() if both or not self._twice(d) else {}))
        if d.kind == "like":
            return {"like": d.base["preset"], "name": d.called(), **w}
        return {"preset": d.base["preset"], **w, **({} if d.base["ours"] else {"yes": True})}

    @staticmethod
    def _twice(d):
        return d.kind == "change" and not d.base["ours"] and d.moved() and bool(d.recipe())

    def _checked(self, d, turn, some, a):
        with self.lock:
            if d is not self.draft or turn != d.turn:
                return
            if a.get("why") == "dropped" or a.get("why") == "failed" and self.failed != (d, turn):      # by a question of another kind, or the program ended: once more
                self.asked, self.failed = None, (d, turn) if a["why"] == "failed" else self.failed
                return self.work.notify_all()
            d.checked = turn
            self._judged(d, some, a)
            d.stuck = d.trouble is not None
        self.tell()

    def _judged(self, d, some, a):
        """An answer of the check or of a save, put on the lines it speaks of."""
        for x in some:
            x.why, x.note = [], []
        d.more = a.get("more") or 0
        d.trouble, d.free = None, a.get("name") or d.free
        problems = a.get("problems") or ()
        d.away = any(p["why"] == "gone" for p in problems)
        for p in problems:                           # said, and stops nothing: the list on the other side is the one to change
            for i in p.get("rows", ()) if p["why"] == "circle" else ():
                if 0 < i <= len(some):
                    some[i - 1].note.append(p.get("preset", ""))
        if a.get("done") is True:
            return
        named = False
        for p in problems:
            on = [some[i - 1] for i in p.get("rows", ()) if 0 < i <= len(some)]
            k = p["why"]
            if k in ("gone", "circle") or not on:
                continue
            named = True
            if k in ("twice", "inside") and len(on) == 2:
                on[0].why.append({"k": k, "a": on[1].src})
                on[1].why.append({"k": k if k == "twice" else "around", "a": on[0].src})
            elif k == "one_output":
                a_, b = (os.path.basename(f) for f in (p.get("files") or ("?", "?"))[:2])
                for x in on:
                    x.why.append({"k": k, "a": a_, "b": b, "c": p.get("folder", "")})
            elif k == "feeds" and len(on) == 2:
                on[0].why.append({"k": k, "a": on[1].src})
            elif k == "other_list":
                for x in on:
                    x.why.append({"k": k, "a": p.get("preset", "")})
            elif k == "undone":
                for x in on:
                    x.why.append({"k": k, "a": _plain(p.get("asked")), "b": _plain(p.get("runs"))})
            elif k == "folder_name":
                on[0].why.append({"k": k, "a": on[0].folder})
            else:
                for x in on:
                    x.why.append({"k": k} if k in ON_LINE else {"k": "wizard", "a": str(p.get("said") or a.get("error") or k)[:300]})       # (a word of a later jxl-photo: its own sentence)
        if a.get("why") == "no_answer":
            for i in a.get("rows") or ():
                if 0 < i <= len(some):
                    some[i - 1].why.append({"k": "no_answer", "a": os.path.splitdrive(some[i - 1].src)[0]})
                    named = True
        if not named:
            d.trouble = _told(a, self.folder())

    # -- saving

    def save(self, sign, look):
        d, app, t = self.draft, self.app, self.app.today
        with app.work_lock:
            if app.working or t.quick.on or t.closed:
                raise Problem("ls.why.run_on")
            if programs.busy():
                raise Problem("prog.busy", status=409)
            with self.lock:
                if self.doing or not d or self._settled_anew() or not self._ready(d) or not self.can():
                    raise Problem("make.why.other")
                if sign != d.sign():
                    raise Problem("make.why.other")
                folder = self.folder()
                if len(made.known(folder)[0]["steps"]) >= made.MOST:
                    raise Problem("make.why.many")
                lock = self._hold(folder)
                self.doing, self.trouble, self.saved, self.at = "saving", None, None, {"n": 0, "of": len(d.lines)}
        self.tell()
        threading.Thread(target=self._save, args=(d, folder, lock, look), daemon=True, name="save a list").start()

    def _hold(self, folder):
        """The lock of a run, for as long as it is written: nothing begins meanwhile, here or in another window."""
        lock = routine.Lock()
        try:
            if not lock.take():
                raise Problem("ls.why.run_on")
        except OSError:
            raise Problem("today.no_notes")
        if others.running(folder, [p["name"] for p in self.app.today.presets]):
            lock.free()
            raise Problem("ls.why.run_on")
        return lock

    def _write(self, folder, words, do="save"):
        def tell(x):
            self.at = {"n": x["n"], "of": x["of"]}
            self.tell()
        try:
            return self.judge.ask(folder, {"do": do, **words}, tell)
        except Ended as e:
            return {"done": False, "why": "failed", "error": str(e)}

    def _save(self, d, folder, lock, look):
        t, some, a, name, noted, off, half = self.app.today, list(d.lines), None, "", True, None, False
        try:
            a = {"why": "other"} if self._other_now(d) else None
            had = sorted(_presets(folder))
            if not a and d.kind == "change" and not d.base["ours"]:
                self._read(folder)                   # a program may have begun to write it since it was opened
                d.base["by"] = self._by(d.base["preset"]) or d.base["by"]
                a = {"why": "program", "by": d.base["by"]} if d.base["by"] else None
            if not a:
                off = self._off_plans(d, d.base["preset"] if d.kind == "change" else self._to_be(d, had))
                self._shelve({"had": had, "after": d.after(), "off": off})                 # from here on whoever finds it knows what may be written, and what goes with it
                for r in off:
                    self._off_before(r)
                if self._twice(d):                   # the lines of a list of the user's, then its recipe: jxl-photo writes one file at a time
                    a = self._write(folder, self._words(d, both=False))
                    if a.get("done") is True or a.get("why") == "failed" and self._written(folder, d, had, d.after())[1] == "lines":
                        half, one, off = True, off, None
                        self._read(folder)
                        try:
                            for r in one:
                                self._off_after(r, r["name"], True)
                        except (switches.NotWritten, switches.Unread):
                            pass                     # (what is left there is of ways that are no more)
                        self._rebase(folder, d)
                        d.half = True
                        self._shelve({"had": had, "after": d.after(), "off": None})
                        a = self._write(folder, self._words(d))
                else:
                    a = self._write(folder, self._words(d))
                name = a["name"] if a.get("done") is True else ""
                if a.get("why") == "failed":
                    name, what = self._written(folder, d, had, d.after())
                    off = off if what != "?" else None                                     # nobody can say it: what is noted as off stays so
                if name:
                    noted = self._finish(folder, d, name, off, True)
        except (switches.NotWritten, switches.Unread):
            if name:
                noted = False
            else:                                    # nothing was written: a line that is off would have come on
                a = {"why": "off"}
        except Exception as e:
            print(f"lists: {type(e).__name__}: {e}", file=sys.stderr)
            noted, a = noted and not name, {"why": "failed", "error": f"{type(e).__name__}: {e}"}
        finally:
            try:
                for r in off or () if not name else ():
                    self._off_back(r)
            except (switches.NotWritten, switches.Unread):
                pass                                 # (off, and said to be: never on)
            lock.free()
        look = look and noted and bool(name)
        if look:
            try:
                t.start([name])
            except engine.Refused:                   # Sync says itself what stands against it
                look = False
        t.tell()
        if name:
            return self._over_and_done(d, name, look, noted, some)
        with self.lock:
            self._judged(d, some, a)
            if half:
                d.turn, d.half, d.trouble = d.turn + 1, True, None
            if a.get("why") == "other":              # (all of it is looked at and shown anew; that nothing was saved is said until somebody has heard it)
                for x in d.lines:
                    x.s = x.s if x.lazy else "?"
                d.made, d.empty = None, set()
                self.trouble, self.todo = _told(a, folder), None
                d.turn, d.trouble = d.turn + 1, None
            self.doing, self.at = "", None
            self.work.notify_all()
        self.tell()

    @staticmethod
    def _to_be(d, had):
        """The name the new list will get."""
        return d.free or d.called()

    def _by(self, name):
        """The program that writes this list, as far as is known."""
        t = self.app.today
        return ((t.by_name(name) or {}).get("list") or {}).get("by") or ((t.step_of(name) or {}).get("first") or {}).get("program", "")

    # -- the switches of Sync that go with a save. All of it is worked out before anything is written, and
    # lies beside the draft: so it can be ended or taken back, now or by the next window.

    def _off_plans(self, d, name):
        """One for the preset that is saved (name), and one for each other preset that runs the same file."""
        return [self._off_plan(d, n) for n in [name, *(self._beside_it(d) if d.kind == "change" else ())]]

    def _off_plan(self, d, name):
        """{"name": of the preset, "new": is it one that is not there yet, "was": what is kept of that name
        (its entry), "put": {key: its entry} to be off, "free": [keys] of lines that are on, "old": [keys]
        these lines are off with until then, "off": [their folders], "keys": {the key of a line: the one it gets}}.
        Unread: nobody can say what is off."""
        t, new = self.app.today, d.kind != "change"
        e = t.switches.entry(d.base["preset"] if new else name) if d.base else switches.NOTHING
        was = t.switches.entry(name) if t.switches.has(name) else None
        keys, p = self._switch_keys(d, "" if new else name), None if new else t.by_name(name)
        its = t.keys_of(p) if p and [lines.norm(x["src"]) for x in p["rows"]] == d.base["srcs"] else []
        return {"name": name, "new": new, "was": was and {**was, "known": None if was["known"] is None else sorted(was["known"])}, "keys": {its[x.n - 1]: keys[x.id] for x in d.lines if x.n and its and its[x.n - 1] != keys[x.id]},
                **self._off_changes(e, d.lines, self.offs(d, "" if new else name), keys, new, t.written(name), t.keys_of(p) if p else [])}

    @staticmethod
    def _off_changes(e, some, off, keys, new, written, now):
        """What of the entry e has to change so that of these lines the ones in `off` (ids) are off, and the others
        on. now: the keys that are in the list as it is: such a one stays off until the list is another."""
        norm, r = lines.norm, {"put": {}, "free": [], "old": [], "off": []}
        judged = {} if new else switches.judge(e, {keys[x.id]: x.src for x in some if x.id in keys}, written)
        its = {}
        for u, y in e["off"].items():
            if "|" in u:
                its.setdefault(norm(y["src"]), []).append(u)
        for x in some:
            if x.id not in keys:
                continue
            k, mine = keys[x.id], its.get(norm(x.src), [])
            if x.id in off:
                r["off"].append(x.src)
                if k not in judged:
                    ids = list(dict.fromkeys(i for u in mine for i in e["off"][u]["ids"]))
                    if not ids:
                        n = switches.number(x.src) or ""
                        ids = [n] if ":" in n else []
                    was = next((e["off"][u]["was"] for u in mine if e["off"][u]["was"]), "") if mine else next((y["was"] or y["src"] for y in e["off"].values() if set(ids) & set(y["ids"])), "")
                    r["put"][k] = {"src": x.src, "ids": ids, "was": was, "gone": ""}
                r["old"] += [] if new else [u for u in mine if u != k]
            elif not new and k in e["off"]:
                r["old" if k in now else "free"].append(k)
        return r

    def _off_before(self, r):
        """Before the list is written: what will be off is, under its new name; the present list knows none
        of these. And a new list begins with nothing of one that had its name."""
        t = self.app.today
        if r["new"]:
            self._forget(r["name"])
        if r["put"] or r["free"]:
            def do(all_):
                e = all_.setdefault(r["name"], switches.blank())
                for k in r["free"]:
                    e["off"].pop(k, None)
                e["off"].update({k: dict(y) for k, y in r["put"].items() if k not in e["off"]})
                if e["known"] is not None:
                    e["known"] |= set(r["put"])
            t.switches.change(do)
            t._note_off([r["name"]])

    def _off_back(self, r):
        """Nothing was written: everything there is as it was, but for what somebody has switched since."""
        t = self.app.today
        if not r or not r["new"] and not r["put"] and not r["free"] or r["new"] and not t.switches.has(r["name"]) and not r["was"]:
            return
        had = r["was"] or {"all": False, "off": {}, "known": None}

        def do(all_):
            if r["new"]:                             # (a name that no preset has: nobody else could have switched it)
                all_.pop(r["name"], None)
                if r["was"]:
                    all_[r["name"]] = {**had, "known": None if had["known"] is None else set(had["known"])}
                return
            e = all_.setdefault(r["name"], switches.blank())
            for k in r["put"]:
                e["off"].pop(k, None)
            for k in r["free"]:
                e["off"].setdefault(k, had["off"][k])
            if e["known"] is not None:
                e["known"] -= set(r["put"]) - set(had["known"] or ())
        t.switches.change(do)
        t._note_off([r["name"]])

    def _off_after(self, r, name, live):
        """The list is written: what its lines were off with before goes. live: in the save itself, when
        nobody can have switched anything since; then each line is also asked whether it is as it was."""
        t = self.app.today
        q = t.by_name(name)
        if not r or not q or not q["rows"]:
            return
        norm, keys = lines.norm, t.keys_of(q)
        self._order_after(r, name, set(keys))
        here, off = dict(zip(keys, (r_["src"] for r_ in q["rows"]))), {norm(f) for f in r["off"]}
        known = {norm(y["src"]) for k, y in r["put"].items() if k in here}

        def do(all_):
            e = all_.setdefault(name, switches.blank())
            for k in [*r["old"], *r["put"]]:
                if k not in here:
                    e["off"].pop(k, None)
            judged = switches.judge(e, here, t.written(name))
            for k, src in here.items():
                if norm(src) in off and k not in judged and (live or norm(src) not in known and any(norm(y["src"]) == norm(src) for y in r["put"].values())):
                    switches._put(e, k, src)
                    if e["known"] is not None:
                        e["known"].add(k)
                elif live and norm(src) not in off:
                    e["off"].pop(k, None)
        e = t.switches.entry(name)
        now = {name: {**e, "off": dict(e["off"]), "known": None if e["known"] is None else set(e["known"])}}
        do(now)
        if now[name]["off"] != e["off"]:
            t.switches.change(do)
            t._note_off([name])

    def _order_after(self, r, name, here):
        """The order by hand goes with the lines: one that got another way stands where it stood, and one that
        was taken out has no place any more. here: the keys of the list as it is now."""
        t = self.app.today
        if r["new"] or name not in t.by_hand["lines"]:
            return

        def do(e):
            if name in e["lines"]:
                e["lines"][name] = {k: [u for u in dict.fromkeys(r["keys"].get(u, u) for u in some) if u in here] for k, some in e["lines"][name].items()}
        try:
            order.change(toolkit.known_as(t.folder), do)
        except order.NotWritten:
            pass                                     # (it changes when something is made, never what)

    def _forget(self, name):
        """No preset has this name, or its list goes: nothing of Sync's stays for one that gets it later."""
        t = self.app.today
        t.forget([name])
        if name in t.by_hand["lines"]:
            try:
                order.change(toolkit.known_as(t.folder), lambda e: e["lines"].pop(name, None))
            except order.NotWritten:
                pass

    def _over_and_done(self, d, name, look, noted, some=None):
        """It is saved. (For the page all of it is one moment.)"""
        with self.lock:
            x = [len(x.plan["at"]) if x.plan and "at" in x.plan else x.last for x in some or d.lines]
            self.saved = {"name": name, "folders": len(d.lines), "photos": None if None in x else sum(x), "look": look, "changed": d.kind == "change"}
            self.draft, self.doing, self.at = None, "", None
            if not noted:
                self.trouble = {"key": "ls.not_noted", "what": name, "file": "", "said": ""}
            self.work.notify_all()
        self.tell()

    def _read(self, folder):
        """What Sync knows, as it is now."""
        t = self.app.today
        if toolkit.known_as(t.folder) != toolkit.known_as(folder) and _presets(folder):
            t.use(folder, read=False)
        if t.folder:
            t.read(folder)

    def _finish(self, folder, d, name, off, live):
        """What belongs to a list that is written: what was off is off, and a new one may run from
        here. May be done twice. live: in the save itself. When an earlier window's save is brought to its
        end the person may have had to do with that list since: nothing known of it is forgotten, and no
        switch is touched that is theirs. False: it could not be noted."""
        self._read(folder)
        for r in off or ():
            if live and r["new"] and name != r["name"]:                                    # (somebody took the name in the last instant)
                self._off_back(r)
                self.app.today.forget([name])
            self._off_after(r, name if r["new"] else r["name"], live)
        if d.fresh and not self.app.today.by_name(d.fresh):
            self._forget(d.fresh)
        self.app.today.settle()
        if d.kind != "change":
            try:
                made.change(folder, lambda e: e["steps"].append({"preset": name}) if name not in [s["preset"] for s in e["steps"]] else None)
            except (made.NotWritten, ValueError):
                return False
            self.app.today.read(folder)
        return True

    def _written(self, folder, d, had, after):
        """What is there of a save whose end nobody was told (the program or the window ended): (name, "all"),
        (name, "lines"): the lines of a list of the user's and not its recipe, ("", "none"), or ("", "?") when that
        can't be told. By every word that was to be written (Draft.after), not by sums: somebody may have
        touched the file or the preset since. had: the presets before it."""
        self._read(folder)

        def what(name):
            a = self._write(folder, {"preset": name}, "read")
            if a.get("done") is not True:
                return "?" if a.get("why") in ("failed", "no_answer", "unreadable", "held", "busy") else "none"
            leaves = set(after["leaves"])
            if a["task"] != d.task or a["list"]["form"] not in ("ok", "old") or len(a["rows"]) != len(after["rows"]) or not all(_same_words(r, w, leaves) for r, w in zip(a["rows"], after["rows"])):
                return "none"
            if _same_recipe(a["recipe"], after["recipe"]):
                return "all"
            return "lines" if d.kind == "change" and not d.base["ours"] and _same_recipe(a["recipe"], d.base["recipe"]) else "none"
        if d.kind == "change":
            r = what(d.base["preset"])
            if r == "lines" and not d.moved():       # (they were there before)
                r = "none"
            return (d.base["preset"] if r in ("all", "lines") else ""), r
        said = {p["name"]: what(p["name"]) for p in self.app.today.presets if p.get("ours") and p["name"] not in had}
        name = next((n for n, r in said.items() if r == "all"), "")
        return name, "all" if name else "?" if "?" in said.values() else "none"

    def _rebase(self, folder, d):
        """The lines of the draft are those of the file now."""
        a = self._write(folder, {"preset": d.base["preset"]}, "read")
        if a.get("done") is not True or len(a["rows"]) != len(d.lines):
            raise Ended("the list is not as it was written")
        with self.lock:
            d.base.update(was={"preset": a["sum"], "list": a["list"]["sum"]}, rows=len(a["rows"]))
            for n, x in enumerate(d.lines, 1):
                x.n, x.base = n, [dict(x.way), list(x.leave), x.folder]
                x.own = a["rows"][n - 1]["output"] if x.way["n"] is None else ""
            d.base["srcs"], d.gone = [lines.norm(x.src) for x in d.lines], []
            d.made, d.empty = None, set()            # (it may run from now on)
            d.turn += 1
            self.todo = None                         # what they send is less now: their plans are asked with that
            self.work.notify_all()

    # -- a list that is there

    def open(self, name):
        """Reads a list. One of this window's own may be changed at once, another one is shown."""
        t, folder = self.app.today, self.folder()
        self.doing = "opening"
        self.tell()
        try:
            a = self._write(folder, {"preset": name, "lists": str(made.own_lists())}, "read")
            if a.get("done") is not True:
                self.trouble = _told(a, folder)
                return
            if a["task"] not in TASKS or any(r["mode"] is None for r in a["rows"]):
                raise Problem("ls.why.other_work")
            p = t.by_name(name) or {}
            d, said = Draft(), a["list"]
            d.task, r = a["task"], a["recipe"]
            o = d.opts[d.task]
            o.update(_opts_of(d.task, r))
            d.base = {"preset": name, "was": {"preset": a["sum"], "list": said["sum"]}, "ours": bool(a.get("ours")), "also": a["also"], "form": said["form"], "kept": a["kept"], "locked": a["locked"], "differ": a["differ"],
                      "recipe": r, "rows": len(a["rows"]), "srcs": [lines.norm(x["source"]) for x in a["rows"]], "by": self._by(name), "file": said["path"]}
            d.true = dict(o) if d.base["ours"] else None
            self._nums = {}
            known = t.lines_now(name) if p.get("rows") and [lines.norm(x["src"]) for x in p["rows"]] == [lines.norm(x["source"]) for x in a["rows"]] else []
            for n, row in enumerate(a["rows"], 1):
                x = Line(n, row["source"], n=n)
                x.way, x.given = _way_of(row), True
                x.own = row["output"] if x.way["n"] is None else ""
                x.leave, x.folder = list(row.get("exclude", ())), row.get("folder", "")
                x.base, x.lazy, x.kept, x.found = [dict(x.way), list(x.leave), x.folder], True, sorted(row.get("other", ())), bool(row.get("found"))
                if known:
                    w = known[n - 1]["was"]
                    d.made = d.made or bool(w.get("same") or w.get("over") or w["s"] == "made") or None      # (what Sync has seen there needs no other look)
                    x.last = w["todo"] + w["same"] if w["s"] in ("todo", "none", "made") and "todo" in w else 0 if w["s"] == "empty" else None
                d.lines.append(x)
            d.last, d.turn = len(d.lines), 1
            may = d.base["ours"] or lines.norm(said["path"]) in self.app.settings["lists_yes"] and self.may_change(d)
            d.kind = "change" if may and self.may_change(d) else "view"
            with self.lock:
                self.draft, self.saved, self.said, self.trouble = d, None, None, None
                self.work.notify_all()
        finally:
            self.doing = ""
            self.tell()

    @staticmethod
    def may_change(d):
        """Could this list be changed, with the user's yes? Not one that a program writes: it would write it anew;
        nor one with more lines than this page can hold."""
        b = d.base
        return not b["locked"] and b["rows"] <= MOST and (b["ours"] or not b["by"] and b["form"] in ("ok", "old"))

    def turn_to(self, kind, yes=False):
        """The opened list is to be changed (yes: the user's, for this very list), or another one made from it."""
        d = self.draft
        if not d or not d.base or d.base["locked"] or d.base["rows"] > MOST or kind == "change" and not (self.may_change(d) and (d.base["ours"] or yes)):
            raise Problem("ls.why.not_ours")
        with self.lock:
            if kind == "change" and not d.base["ours"]:
                s = self.app.settings
                s["lists_yes"] = list(dict.fromkeys([*s["lists_yes"], lines.norm(d.base["file"])]))[-200:]
                self.app.save_settings()
            d.kind = kind
            self._change(d)

    def copies(self, name):
        """A new list: copies of what this one makes."""
        folder = self.folder()
        self.open(name)
        o = self.draft
        if not o or o.base["preset"] != name or TASKS[o.task][0] == "jxl":
            return
        try:
            r, _ = self.planner.ask(folder, op="makes", task=o.task, rows=[o.words(x) for x in o.lines])
        except Ended as e:
            self.trouble = _told({"why": "failed", "error": str(e)}, folder)
            return
        if len(r["makes"]) > MOST:
            self.said = {"out": [{"k": "many", "a": str(MOST)}]}
            return
        with self.lock:
            self.draft = d = Draft()
            d.task = "derive_jxl"
        for src, sub in r["makes"]:
            self.add([src], {"n": 7, "sub": sub, "to": ""} if sub else None, bool(sub))

    def from_run(self):
        """The folder of the last conversion in the way it was made: a list of one line."""
        from_ = make.offer(self.app)
        if not from_ or not from_.get("list"):
            raise Problem("err.gone")
        p = self.app.run.plan
        with self.lock:
            self.draft = d = Draft()
            d.task = make.list_task(p)
            d.opts[d.task] = clean(d.task, {**d.opts[d.task], **{k: v for k, v in {"icc": "srgb", **p.opts}.items() if k in d.opts[d.task]}})
        n = p.way and p.way["n"]
        d.true = dict(d.opts[d.task])
        way = _place(p.source, p.out) if n is None else {"n": n, "sub": p.way["sub"], "to": p.out if n == 2 else ""}
        for x in self.add([p.source], way, True, p.out if n is None else "")[0]:
            x.base = [dict(way), [], ""]             # (what lies there is of this very conversion: _stands)

    def forget(self, name):
        """A list of this window's own: its preset goes, its file a day later. The photos and the JXLs stay."""
        t, folder = self.app.today, self.folder()
        p = t.by_name(name)
        if not p or not p.get("ours"):
            raise Problem("err.gone")
        with self.app.work_lock:
            if self.app.working or t.quick.on or t.closed or self.doing:
                raise Problem("ls.why.run_on")
            lock = self._hold(folder)
            try:
                a = self.judge.ask(folder, {"do": "read", "preset": name, "lists": str(made.own_lists())})
                was = {"preset": a.get("sum", ""), "list": (a.get("list") or {}).get("sum", "")}
                had = {"preset": name} in made.known(folder)[0]["steps"]
                # First that it may run: a preset that gets this name later was not let run by anybody.
                made.change(folder, lambda e: e.update(steps=[s for s in e["steps"] if s["preset"] != name]))
                a = self.judge.ask(folder, {"do": "forget", "preset": name, "lists": str(made.own_lists()), "was": was})
                if a.get("done") is not True and a.get("why") != "no_preset":
                    if had:
                        made.change(folder, lambda e: e["steps"].append({"preset": name}))
                    self.trouble = _told(a, folder)
                else:
                    self._forget(name)
                    if self.saved and self.saved["name"] == name:
                        self.saved = None
            except Ended as e:
                self.trouble = _told({"why": "failed", "error": str(e)}, folder)
            except made.NotWritten:
                self.trouble = {"key": "make.why.read_only", "what": str(made.file()), "file": str(made.file()), "said": ""}
            finally:
                lock.free()
        make.call_again(self.app)
        self.tell()

    # -- folders

    def fresh(self):
        """The preset or the file of an opened list is gone: its folders and their ways become a new list, and
        all of them are on in it, whatever Sync had off: the page says so."""
        d = self.draft
        if not d or not d.base or d.kind == "view":
            raise Problem("err.gone")
        with self.lock:
            d.kind, d.fresh, d.name, d.base, d.gone, d.true = "new", d.base["preset"], d.name or d.base["preset"], None, [], d.true or dict(d.opts[d.task])
            for x in d.lines:
                x.n, x.kept, x.found, x.lazy = 0, [], False, False      # (base stays: that way it may have made something)
            self._change(d)

    def add(self, found, way=None, given=False, own=""):
        """Folders become lines, each once. What was left out, and why, is said. A way that is handed on
        (way, or that of all the others) is only that: no line gets another's folder. One of the opened list
        that was taken out is what it was. own: the new folder this one has already."""
        d, new, back, out = self.draft, [], [], []
        with self.lock:
            have = {lines.norm(x.src) for x in d.lines}
            all_ = [x.way for x in d.lines]
            hint = way or (all_[0] if all_ and all(all_) and all(w == all_[0] for w in all_) else None)
            if len(d.lines) + len({lines.norm(os.path.abspath(p)) for p in found} - have) > MOST:
                return [], [{"k": "many", "a": str(MOST)}]                                 # (nothing of it: nobody would find out which are missing)
            for p in found:
                p = os.path.abspath(p)
                if os.path.isfile(p):
                    out.append({"k": "files", "a": os.path.basename(p)})
                elif os.path.dirname(p) == p:
                    out.append({"k": "drive_root", "a": p})
                elif work.inside(p):
                    out.append({"k": "passing", "a": p})
                elif lines.norm(p) in have:
                    out.append({"k": "there", "a": os.path.basename(p)})
                elif x := next((x for x in d.gone if lines.norm(x.src) == lines.norm(p)), None):
                    have.add(lines.norm(p))
                    d.gone.remove(x)
                    x.s, x.plan, x.of_plan = "?", None, ""                                 # (what lies there may be other by now)
                    if given and way and not x.unknown():
                        x.way, x.given, x.lazy = dict(way), True, False
                    d.lines.insert(next((i for i, y in enumerate(d.lines) if y.n > x.n), len(d.lines)), x)
                    back.append(x)
                else:
                    have.add(lines.norm(p))
                    d.last += 1
                    new.append(Line(d.last, p, hint and dict(hint), given))
                    new[-1].own = own
            for x in new:                            # beside the others of its folder
                at = max((i for i, y in enumerate(d.lines) if lines.norm(os.path.dirname(y.src)) == lines.norm(os.path.dirname(x.src))), default=len(d.lines) - 1)
                d.lines.insert(at + 1, x)
            if new or back:
                self._change(d)
                self.first = (new or back)[0].id
        return new + back, out

    def each(self, root):
        """One line for each folder right inside that has such photos."""
        d = self.draft
        if os.path.dirname(root) == root:            # (nobody waits for a walk over a whole drive)
            raise Problem("ls.why.drive_root")
        self.doing = "each"
        self.tell()
        try:
            r, _ = self.planner.ask(self.folder(), op="each", root=root, task=d.task)
        except Ended as e:
            raise Problem("ls.why.no_answer", str(e))
        finally:
            self.doing = ""
            self.tell()
        if r["s"] != "ok":
            raise Problem("make.why.not_readable", root)
        ours = [p for p, n in r["each"] if n and made_by_us(os.path.basename(p), d.task)]       # (by hand they can be added all the same)
        new, out = self.add([p for p, n in r["each"] if n and p not in ours])
        return {"new": len(new), "loose": r["loose"], "ours": [os.path.basename(p) for p in ours], "in": os.path.basename(root) or root, "empty": [os.path.basename(p) for p, n in r["each"] if not n], "out": out}


# The reasons that lie on a line and have a sentence of their own (ls.why.*).
def _plain(v):
    return "–" if v in (None, "", []) else ", ".join(map(str, v)) if isinstance(v, list) else f"{v:g}" if isinstance(v, float) else str(v)


ON_LINE = ("twice", "inside", "one_output", "feeds", "output_inside", "subfolder", "folder_name", "way", "drive_root")
# Those of the whole list with one of their own; the others are those of a routine (make.why.*).
WHOLE = ("held", "full", "not_written", "lost", "empty", "gone", "letters", "changed", "off", "locked", "not_ours", "column", "form", "dry_run", "program", "no_preset")


def _told(a, folder):
    """A refusal that is of no line, for the page."""
    why, file = str(a.get("why") or "failed"), str(a.get("file") or "")
    why = "locked" if why in ("deletes", "moves", "replaces") else why
    if why == "not_ours" and a.get("also"):
        return {"key": "ls.why.shared", "what": ", ".join(map(str, a["also"])), "file": file, "said": ""}
    key = f"ls.why.{why}" if why in WHOLE else f"make.why.{why}" if why in make.WHY else "ls.why.wizard"       # (a word of a later jxl-photo: its own sentence)
    what = str(a.get("error") or why)[:300] if key == "ls.why.wizard" else a.get("by") or file or toolkit.presets_file(folder)
    return {"key": key, "what": what, "file": file, "said": str(a.get("error") or "")[:600]}


# --- what the page asks of it (server.py) ----------------------------------------------------------------

def _again(s, d):
    """The list was changed somewhere else: it is read anew, and what was chosen here goes."""
    name, kind = d.base["preset"], d.kind
    s.draft = None
    s.open(name)
    if s.draft and kind == "like":
        s.turn_to("like")


def _picked(app, b, many=True):
    title = str(b.get("title") or "")[:120]
    return [p for p in (app.shell.pick_files(title, "folders") if many else [app.shell.pick_folder(title)]) if p]


def _way(d, b):
    """The way a request names; its place comes from Windows' dialog alone."""
    w = ways.clean({"n": b["n"], "sub": b.get("sub")}) if b.get("n") is not None else None
    if b.get("n") is not None and (w is None or w["n"] in cannot(d.task) or w["n"] == 2):
        raise ValueError("way")
    return {"n": w and w["n"], "sub": w["sub"] if w else "", "to": ""}


def _names(x):
    """Names of folders, as the file can hold them; nothing is guessed of one that can't be."""
    out = [str(n).strip() for n in x if str(n).strip()]
    if any(re.search(r'[\\/:*?"<>|;\x00-\x1f]', n) or n in ("-", ".", "..") or n.lower() == "none" for n in out):
        raise Problem("ls.why.bad_name")
    return list(dict.fromkeys(out))


def call_lists(app, b):
    s, do = app.lists, b.get("do")
    s._begin()
    s._same_house()
    if not do or do == "begin":                      # (the page asks both at once when it is opened: whoever comes first finds what was kept)
        s._restore()
    if not do or do == "begin" and s.doing:
        return s.public()
    s.shelved = s.shelved or not s.app.today.busy    # (whoever begins something begins it anew: what lies there waits for the next window)
    if do == "save":
        s.save(b.get("sign"), b.get("look") is True)
        return s.public()
    if do == "forget":
        s.forget(str(b.get("name")))
        return s.public()
    if do == "heard":
        s.trouble = s.said = s.saved = None
        if s.draft:
            s.draft.restored = False
        return s.public()
    if s.doing:
        raise Problem("err.look_on")
    if do == "drop_draft":
        with s.lock:
            s.draft, s.said, s.trouble = None, None, None
        return s.public()
    if do in ("open", "copies", "from_run", "new") and s.draft and s.draft.dirty() and not (do == "new" and s.draft.kind == "new"):
        raise Problem("ls.why.unsaved")
    if do in ("open", "copies"):
        (s.open if do == "open" else s.copies)(str(b.get("name")))
        return s.public()
    if do == "from_run":
        s.from_run()
        return s.public()
    if not s.draft or do == "new" and s.draft.kind != "new":
        with s.lock:
            s.draft, s.saved, s.said, s.trouble = Draft(), None, None, None
    if do in ("new", "begin"):                       # (begin: of the page itself, when it finds nothing. It never takes the place of a list that was opened meanwhile)
        return s.public()
    if do in ("change", "like"):
        s.turn_to(do, b.get("yes") is True)
    elif do == "fresh":
        s.fresh()
    elif do == "reread":
        _again(s, s.draft)
    elif s.draft.kind == "view":
        raise Problem("ls.why.not_ours")
    else:
        _edit(app, s, s.draft, do, b)
    s.tell()
    return s.public()


def _edit(app, s, d, do, b):
    if do in ("pick", "each", "another", "to", "flat"):          # (each opens a dialog: nothing is held meanwhile)
        got = app.shell.dropped([str(n) for n in b.get("names", [])]) if b.get("names") else _picked(app, b, do in ("pick", "another"))
        if not got:
            if b.get("names"):
                raise Problem("err.drop")
            return
        if do == "each":
            s.said = {"each": s.each(os.path.abspath(got[0]))}
        elif do in ("pick", "another"):
            x = d.line(b.get("id")) if do == "another" else None
            _, out = s.add(sorted(got, key=str.lower), x and x.way, x is not None)
            s.said = {"out": out} if out else None
        elif work.inside(got[0]):                    # it is emptied without asking
            raise Problem("work.not_out")
        else:
            way = {"n": 2 if do == "flat" else None, "sub": "", "to": os.path.abspath(got[0])}
            _for_all(s, d, set(b["ids"]), way) if len(b["ids"]) > 1 else _give(s, d, b, way)
        return
    with s.lock:
        if do == "task":
            if b["task"] not in TASKS or d.base:     # (a list is of one kind of work for good)
                raise ValueError("task")
            d.task, d.true = b["task"], None
            for x in d.lines:
                x.plan, x.of_plan, x.own, x.base = None, "", "", None                      # (a folder of copies is none of masters)
                if not x.given or x.way["n"] in cannot(d.task):
                    x.way, x.given = None, False
            s._change(d)
        elif do == "set":
            o, new = d.opts[d.task], {k: v for k, v in (b.get("opts") or {}).items() if k in d.opts[d.task]}
            if d.locked() is not False and any(k in fixed_words(d.task) and v != o[k] for k, v in new.items()):
                raise Problem("ls.fixed")
            good = clean(d.task, {**TASKS[d.task][2], **{k: v for k, v in o.items() if v is not None}, **new})
            d.opts[d.task] = {k: good[k] if k in new else v for k, v in o.items()}       # (what nobody touched stays what it is, also "each its own")
            s._change(d)
        elif do == "way":
            _for_all(s, d, set(b["ids"]), _way(d, b)) if len(b["ids"]) > 1 else _give(s, d, b, _way(d, b))
        elif do == "all":
            x = d.line(b.get("id"))
            if not x.way:
                raise Problem("err.gone")
            _for_all(s, d, {y.id for y in d.lines if y.id != x.id and y.way != x.way}, dict(x.way))
        elif do == "undo":
            for x in d.lines:
                if d.undo and x.id in d.undo["ways"]:
                    x.way, x.given = d.undo["ways"][x.id]
            d.undo = None
            s._change(d)
        elif do == "more":
            x = d.line(b.get("id"))
            if "leave" in b:
                x.leave = _names(b["leave"])
            if "folder" in b:
                x.folder = (_names([b["folder"]]) or [""])[0]
            x.lazy = False                           # (what Sync last counted was without that)
            s._change(d, x)
        elif do == "out":
            ids = {d.line(i).id for i in b["ids"]}
            d.gone += [x for x in d.lines if x.id in ids and x.n]
            d.lines = [x for x in d.lines if x.id not in ids]
            s._change(d)
        elif do == "name":
            d.name, d.free = make.preset_name(str(b["name"])) if str(b.get("name") or "").strip() else "", ""
            s._change(d)
        elif do == "again":
            for i in b["ids"]:
                d.line(i).s, d.line(i).lazy = "?", False
            s._anew(d)
            s._change(d)
        else:
            raise ValueError("do")


def _give(s, d, b, way):
    with s.lock:
        for i in b["ids"]:
            if d.line(i).unknown():
                raise Problem("ls.why.cells", ", ".join(d.line(i).unknown()))
        for i in b["ids"]:
            x = d.line(i)
            x.way, x.given, x.lazy = d.towards(x, way), True, False
            s._change(d, x)


def _for_all(s, d, ids, way):
    with s.lock:
        s.doing = "fitting"
        s.jobs.append(lambda: s._as_all(d, ids, way))
        s.work.notify_all()
    s.tell()


def clean(task, o):
    """The choices as the scripts take them."""
    out = dict(TASKS[task][2])
    if "d" in out:
        out["d"] = convert.clean_distance(o["d"], fine=task == "archive_tiff" and programs.fine())
    if "e" in out:
        out["e"] = min(9, max(1, int(o["e"])))
    if "quality" in out:
        out["quality"] = min(100, max(40, int(o["quality"])))
    if "long" in out:
        out["long"] = 0 if not int(o["long"] or 0) else min(convert.LONG[1], max(convert.LONG[0], int(o["long"])))
        out["sharpen"] = o["sharpen"] if o["sharpen"] in ("none", "screen", "print") else "none"
        out["icc"] = "own" if o["icc"] == "own" else "srgb"
    return out


def call_row(app, b):
    """One line, for the panel: where its photos go, or would go in another way (way)."""
    s, d = app.lists, app.lists.draft
    if not d:
        raise Problem("err.gone")
    with s.lock:
        x = d.line(b.get("id"))
        x.lazy = False
        s._wanted(x)
        way = None
        if "way" in b:
            flat = b["way"] and b["way"].get("n") == 2
            way = {"n": 2, "sub": "", "to": x.way["to"]} if flat and x.way and x.way["n"] == 2 else d.towards(x, _way(d, b["way"] or {}))
        now, plan, words = way or x.way, x.plan, None
        here = x.way if x.way and x.way["n"] is None else d.towards(x, {"n": None, "sub": "", "to": ""})
    for w in (way, here) if x.way and d.kind != "view" else ():
        if w and w["n"] is None and w != x.way:      # (its own is asked by the worker)
            s._see_rooms(d, x, w)
    with s.lock:
        r = d.names() if d.kind != "view" and not way and now and now["n"] is None else None
        if way and x.s == "ok" and x.of_task == d.now:
            words = s._ask_of(d, x, way)
        elif x.of_plan != s._key(d, x) or r and (any(i == x.id for i, _ in r["ask"]) or any(y is x for y, _ in r["prove"])):
            plan = None                              # it is being asked: the answer comes by itself
    if words:
        try:
            plan = s._over(s.folder(), x, **words)
        except Ended:
            plan = None
    stands = _stands(d, x, now)
    return panel(app, d, x, now, plan, _no_doubt(d, plan, stands) if plan and "at" in plan else (), stands)


def _stands(d, x, way):
    """Does the line go where it goes in its file, or where Convert has just filled its folder? Then what lies there
    raises no question by itself. (Not in a new list of a deleted preset: there is no file it stands in.)"""
    return bool(x.base and way) and not d.fresh and way == x.base[0] and (way["n"] not in (6, 7) or x.folder == x.base[2]) and (way["n"] is not None or lines.norm(d.output(x, way)) == lines.norm(x.own))


def _no_doubt(d, plan, stands):
    """Which photos of this plan have a file there about which nothing is to be asked: it says that it is theirs
    (whose.py: says), or it says nothing and lies where the line has put its files all along (stands), or it is a
    copy that is made again in any case. Not one that names another photo or was taken at another moment; nor a
    master or a TIFF that says nothing and is older than its photo, for the run leaves it."""
    once, at = d.task in ("archive_jpeg", "recover_jpeg"), plan["at"]
    pairs = sorted(((i, f) for i, files in plan["has"] for f in files), key=lambda p: at[p[0]][2] != 2)      # (what is older first: whether that is made again hangs on it)
    try:
        said = whose.says([(f, at[i][0]) for i, f in pairs[:LOOKED]])
    except (OSError, RuntimeError, KeyError, ValueError):
        said = []
    words = {}
    for (i, _), w in itertools.zip_longest(pairs, said, fillvalue=""):
        words.setdefault(i, set()).add(w)
    fine = lambda i: stands and (at[i][2] == 1 or once) or at[i][2] == 2 and d.task in COPIES
    return {i for i, w in words.items() if w == {"own"} or "other" not in w and fine(i)}


def call_many(app, b):
    """The lines that are ticked, as one: what they have in common, and their numbers together."""
    s, d = app.lists, app.lists.draft
    if not d:
        raise Problem("err.gone")
    with s.lock:
        ids = set(b["ids"])
        some = [x for x in d.lines if x.id in ids]
        if not some:
            raise Problem("err.gone")
        facts = [x.facts for x in some if x.facts]
        subs, left = {}, {}
        for f in facts:
            for k, n in f.get("subs", {}).items():
                subs[k] = subs.get(k, 0) + n
        shown = [s._line(d, x, TASKS[d.task][0]) for x in some]
        for x in some:
            for f, why in (x.plan or {}).get("left", ()) if x.of_plan == s._key(d, x) else ():
                left[why] = left.get(why, 0) + 1
        same = all(x.way == some[0].way for x in some) and some[0].way
        if not facts:                                # one of them is looked into: the names are those of all
            some[0].lazy = False
            s._wanted(some[0])
        return {"n": len(some), "todo": sum(x["n"] or 0 for x in shown), "of": sum(x["of"] or 0 if x["of"] is not None else x["n"] or 0 for x in shown), "dim": sum(x["n"] is None for x in shown), "same": bool(same),
                "way": {"n": same["n"], "sub": same["sub"]} if same and same["n"] is not None else None, "left_n": sum(left.values()), "left": [{"why": k, "n": n, "items": []} for k, n in left.items()], "tree": [],
                "beside": beside(d.task, d.opts[d.task]), "info": {"names": facts[0].get("names", {}) if facts else {}, "subs": subs, "auto": None, "no": cannot(d.task), "flat": same["to"] if same and same["n"] == 2 else ""}}


def panel(app, d, x, way, plan, mine=(), stands=False):
    """What the page shows beside the list of one line. mine: which photos of the plan have a file there that raises
    no doubt (_no_doubt); where the line stands as it did (_stands) it is only said how many lie there, else
    that they are theirs. The others that have one of their name are said as such, and never as done: the run may
    pass over them by the name, or refuse them."""
    task, kind = d.task, TASKS[d.task][0]
    here = x.way if x.way and x.way["n"] is None else d.towards(x, {"n": None, "sub": "", "to": ""})
    out = d.output(x, way) if way and way["n"] is None else way["to"] if way and way["n"] == 2 else ""
    r = {"id": x.id, "name": x.name, "src": x.src, "s": x.s, "way": way and way["n"] is not None and {"n": way["n"], "sub": way["sub"]} or None, "asked": way is not None, "out": out, "beside": d.output(x, here), "kept": [c for c in x.kept if c not in x.loses()], "cells": x.unknown(), "found": x.found, "off": x.id in app.lists.offs(d),
         "of": x.of.get(kind, 0), "info": {"names": x.facts.get("names", {}), "subs": x.facts.get("subs", {}), "auto": x.facts.get("auto"), "no": cannot(task), "flat": x.way["to"] if x.way and x.way["n"] == 2 else ""},
         "leave": x.leave, "folder": x.folder, "leaves": task in EXCLUDES, "renames": task in RENAMES and bool(way) and way["n"] in (6, 7), "todo": 0, "left_n": 0, "left": [], "tree": [], "refused": (plan or {}).get("refused", ""), "waiting": x.s in ("ok", "?") and plan is None}
    away = d.kind != "view" and way and way["n"] is None and (d.names() if way == x.way else d.names(x, way))["away"].get(x.id)
    if away:                                         # nothing is named on a drive that is not here
        return {**r, "out": "", "refused": "away", "away": away, "waiting": False}
    if not plan or "at" not in plan:
        return r
    once = task in ("archive_jpeg", "recover_jpeg")          # (an archive of a JPEG is never made again, nor a JPEG that is there given back over itself)
    has = {i: is_ for i, (_, _, is_) in enumerate(plan["at"]) if is_}
    there, named = {i for i, is_ in has.items() if i in mine and (is_ == 1 or once)}, {i for i in has if i not in mine}
    flat = way["n"] == 2 and not (x.base and x.base[0] == way and not d.fresh) and d.rooms.get(lines.norm(out), {}).get("s") == "full"
    todo = [(SimpleNamespace(path=a), f, i) for i, (a, f, _) in enumerate(plan["at"])]
    lefts = {}
    for f, why in plan["left"]:
        lefts.setdefault(why, []).append({"name": os.path.basename(f), "folder": os.path.relpath(os.path.dirname(f), x.src).strip(".")})
    back = {n.lower() for n in x.facts.get("back", ())} if task == "archive_tiff" else set()
    found = {}
    for a, _, _ in plan["at"] if task == "archive_tiff" else ():
        for n in os.path.relpath(os.path.dirname(a), x.src).split(os.sep):
            if n.lower() in back or made_by_us(n, task):
                found[n] = found.get(n, 0) + 1
    return {**r, "todo": len(todo), "there": len(there), "stands": stands, "named": len(named), "older": len(has) - len(there) - len(named), "others": flat and not has, "made": made_by_us(x.name, task), "mixed": os.path.basename(d._called(x, way)) if d.mixed(x, way) else "", "left_n": len(plan["left"]), "left": [{"why": k, "n": len(v), "items": v[:NAMES]} for k, v in sorted(lefts.items(), key=lambda kv: -len(kv[1]))],
            "tree": ways.tree(SimpleNamespace(todo=todo, way=r["way"], out=out, opened=True), [x.src], there | named), "back": found, "also": also(app, d, x, way, out)}


def also(app, d, x, way, out):
    """The presets that write into the same folders."""
    norm, src = lines.norm, lines.norm(x.src)
    o, to = make.DOES[d.task]
    near = lambda a: lines._inside(a, src) or lines._inside(src, a)
    n = way["n"]

    def same(p, r):
        if out:
            return r["mode"] == 2 and norm(r["dst"]) == norm(out) or r["mode"] == 0 and norm(r["dst"] or r["src"]) == norm(out)
        return (p.get("origin"), p.get("dest")) == (o, to) and near(norm(r["src"])) and (r["mode"] == n or {r["mode"], n} == {6, 7})
    mine = d.base["preset"] if d.base and d.kind != "like" else ""
    return [p["name"] for p in app.today.presets if p["name"] != mine and any(same(p, r) for r in p["rows"])]


def _file(app, b):
    p = app.today.by_name(str(b.get("name"))) or {}
    return (p.get("list") or {}).get("path", "")


CALLS = (Call("lists", call_lists), Call("lists_row", call_row), Call("lists_many", call_many))       # (what writes asks itself whether anything goes on: save, forget)
PLACES = (Place("list", _file, "mark"), Place("list_trouble", lambda app, b: ((app.lists.draft and app.lists.draft.trouble or app.lists.trouble) or {}).get("file"), "mark"))
