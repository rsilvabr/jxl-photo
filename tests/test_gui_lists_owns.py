"""Folder lists: what a line owns, and who may hand it on or change it (gui/lists.py).

The checks found holes of one kind: something of a line's former state was carried on to where it does
not belong, or one place said what its twin decided otherwise. This is the table the code goes by. What
can be worked out is not kept (*), so nobody can carry it on.

  what a line has             whose it is                       who changes it
  src     its folder          the line's, for good              nobody
  n       its number          the file's                        opening; a save's first half (read again)
  own     its new folder,     this folder's in this kind of     opening; "keep it up to date" (the folder it has filled).
          when it has one     work. NEVER of another line       Goes when the kind of work changes
  way     kind, subfolder,    the person's                      a press, "all as this one", undo, its first proposal.
          place               may be handed to another line     Handed on by "add" and "another": without own
  leave, folder               this line's                       "more". Never handed on
  a cell the page does not    the file's                        nobody: that line keeps its way
          know
  *where its photos go        own, way, the kind of work, and   nobody: Draft.names(), below
                              for one that joins what others write and what lies on the disk
  *off/on in Sync             Sync's                            nobody here: Lists.offs() asks Sync each time, by the very
                              function Sync goes by when it reads the list (switches.will)
  *photos, tree               the disk's, for this very way     the planner; an answer to an earlier question counts no more, nor one of before a run:
                              when one has ended, here or in another window, and none goes on, all of it is asked again (Lists._after_run)
  *whose a file there is      the file's own mark               whose.says(); what is said of it stands below
  last    Sync's last count   the line's as the file has it     goes with the first change of the line
  why, note                   the last check's                  the check of this very turn
  half, trouble               the last save's                   the next change by a person, or the next save
  distance, size, the like    the list's                        nobody, once it has made anything (Draft.locked); so, too, in the list that goes
                              on with a conversion, and in the new one of a deleted preset, whatever their ways are
  the place by hand in Sync   the line's                        nobody here: it goes with the line's key (Lists._order_after)

  a new folder, for a line that joins: nobody has used it
  another line has it, or had it in the file; one that was taken out; a flat folder       it gives way
  two that join want one name                                                             both get names of their own
  another preset or routine writes there, however the folder is written; a forgotten      it gives way
     routine with another folder of photos
  not on the disk, or nothing in it that these scripts could have written                 it is free
  full, and each file proven to be made of this very folder by this work, masters at      it carries on there
     this very distance
  full, and not proven, or nobody can say                                                 it gives way
  its drive or share is not here                                                          the line waits; no save
  the person names the folder ("all in one folder")                                       it is that; what lies there is said
  changed between the look and the press                                                  asked again before anything is written: no save, said

  what is said of files of the photos' names that are there       and what the run does
  the line stands as in its file, and nothing speaks against it   "N are there already": not a word of whose        leaves them
  it joins, or goes another way now, and the file names the photo "N have their own file there"                     leaves them
  the same, and the file says nothing (every copy, packed JPEGs)  "a file of the same name, it can't be told whose" leaves them
  the file names another photo, or has another capture time       the same, also where the line stands as it did    leaves or refuses them
  older than the photo: its own, or a copy                        "made again", and counted with the new ones       makes them again
  older than the photo: a master or a TIFF that says nothing      "a file of the same name"                         refuses them

  what happens                src  way           own            leave,folder  off in Sync afterwards
  put in, pointed "another"   new  handed on     none           none          as Sync has kept it of this folder, by its
                                                                              name or its number; else on
  the folder got another      the old line: "not here"; the new one is one that joins       off goes with the folder, as soon as the list has it
     name in Explorer         (a disk and its clone have one number: the clone is on)
  changes its way             -    the press     - (of use only at its own place)   -   as before, on or off
  another recipe              only as long as nothing was made: then the name follows it, in a list made here
  taken out                   gone, but kept beside the draft                 Sync keeps what it had
  put in again, same draft    the very line it was, with its number, cells, own, leave, folder        as before
  as another list             all of them        the same        the same; none with another recipe      begins as here (not when the whole list was off)
     (with another recipe a line that makes the very files of the first list, whatever its way is called, has to get a new folder: no save before)
  copies of a list            the folders made   as they lie     none          on
  the preset was deleted:     all of them        the same        the same      on, all of them, and the page says so;
     a new list of it                                                          what Sync had left of it goes with the save
  saved                       see below
  another kind of work        -    kept if pressed and possible  goes          -

  a save                      before the write                  after it             it failed           cut, and the next window
  new list                    all that is known under its       it may run           what was known      not written: as failed. Written:
                              name goes (nobody has it)                              is back             it may run. No switch is touched
  a line off                  its new name is noted as off      the old one goes     taken back          the old one goes; else as failed
  a line on                   if its new name is kept as off,   -                    put back            not written: put back
                              that goes: it has been on
  another preset that         the same for each line there      the same                 the same           the same
  runs this very file         (its switches are its own)
  the draft                   what the file will be stands in   dropped              stays               dropped only when the file IS that;
                              it: each line, the recipe                                                  half of it: said, the rest stays

  gone from the table: a line's former folder and its name with another distance; two distances in one list;
  Sync's old state in a list from a deleted preset; lists of more than 2,000 lines (only shown).

Tests: each row by itself with jxl-photo's own command, and some thousand presses in random series in a small
world on the disk, against a plain model of the table. In that world every folder of photos is called TIFF and
has photos of the same names and other contents, some with a capture time and some without, and there are two
common places for results. A stand-in writes the lists and makes the files; a result carries what it was made
of. What must hold is asked after every press and every save:

  P1  said = written = made: what the page showed of a photo right before the save (its folder; off; new; there;
      of the same name) stands in the file and in Sync, and a run makes it so; no file is another photo's result
  P2  a sentence is a count: every number the page names is counted again on the disk
"""
import copy
import gc
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import calls, lines, lists, made, routine, switches, toolkit, whose  # noqa: E402
from gui import rows as planner  # noqa: E402
from test_gui_lists import kit, real  # noqa: E402, F401
from test_gui_lists_edit import Mine, off_now, rows  # noqa: E402
from test_gui_make import tif  # noqa: E402
from test_gui_today import needs, until  # noqa: E402

HEAD = "Source,Destination,Mode,Direction"
pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]


# --- the plain model: a small world without jxl-photo ---------------------------------------------------------

class Dead(BaseException):
    """The window is gone at this instant: nothing after it is done."""


def real_place(p):
    return os.path.normcase(os.path.realpath(p))


real_place.cache_clear = lambda: None


class World:
    """What lies on the disk: photos, what was made of them, presets, their lists, and Sync's own file of switches (the real one)."""

    def __init__(self, root):
        self.root, self.clock, self.away = Path(root), int(time.time()) - 10 ** 6, set()
        self.presets, self.fail, self.dies, self.dead, self.steps = {}, "", None, False, 0
        self.marks = True                            # do the results say what they were made of? (Copies do not.)

    def step(self):
        """Each thing that is written goes through here; the window may end right before or after it."""
        if self.dead:
            raise Dead
        self.steps += 1
        if self.dies is not None and self.steps > self.dies:
            self.dead = True
            raise Dead

    def sums(self, name):
        p = self.presets[name]
        of = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()
        return {"preset": of([p["recipe"], p["menu"]]), "list": of([p["rows"], p["notes"]])}

    def free(self, name):
        n, k = name, 2
        while n in self.presets:
            n, k = f"{name} {k}", k + 1
        return n

    # -- files: each says what it is

    def write(self, f, **says):
        self.clock += 10
        os.makedirs(os.path.dirname(f), exist_ok=True)
        Path(f).write_text(json.dumps(says), "utf-8")
        os.utime(f, (self.clock, self.clock))

    @staticmethod
    def read(f):
        return json.loads(Path(f).read_text("utf-8"))

    @staticmethod
    def photos(src):
        try:
            return sorted(os.path.join(src, n) for n in os.listdir(src) if n.endswith(".tif"))
        except OSError:
            return []

    @staticmethod
    def out(r):
        """The folder where the results of a line lie."""
        return {0: r["source"], 2: r.get("output") or r["source"], 3: r["source"] + "\\JXL_16bits", 8: r["source"]}.get(r["mode"]) or r["source"] + "\\_EXPORT\\" + (r.get("folder") or "16B_JXL")

    def says(self, f, a):
        """What a result says of itself, asked with a photo of its name (probe.py: says)."""
        x, y = self.read(f), self.read(a) if os.path.exists(a) else {"moment": ""}
        return "other" if x["moment"] and y["moment"] and x["moment"] != y["moment"] or x["of"] not in ("", lines.norm(a)) else "own" if x["of"] else ""

    def results(self, r):
        """[(photo, its file to be, "new", "there", "older": its own, or "lies": one of that name that says nothing, or "named":
        one that speaks against it, or that says nothing and is older than the photo)]"""
        out = []
        for a in self.photos(r["source"]):
            f = os.path.join(self.out(r), os.path.basename(a)[:-4] + ".jxl")
            word, older = os.path.exists(f) and self.says(f, a), os.path.exists(f) and os.path.getmtime(a) > os.path.getmtime(f)
            out.append((a, f, "new" if word is False else "named" if word == "other" or older and not word else "older" if older else "there" if word else "lies"))
        return out

    def run(self, name, off):
        """As the scripts do it: by dates; a file of that name whose photo has another capture time is refused, one
        without is passed over, and one that says another photo is never replaced."""
        d = self.presets[name]["recipe"]["distance"]
        for r in self.presets[name]["rows"]:
            for a, f, state in self.results(r) if r["source"] not in off else ():
                if state in ("new", "older"):
                    self.write(f, of=lines.norm(a) if self.marks else "", **self.read(a), d=d)

    def files(self):
        return {os.path.join(d, n): Path(d, n).read_bytes() for d, _, names in os.walk(self.root) for n in names}


class Judge:
    """`list --json`, as far as a save goes: sums, no line lost, one file at a time for a person's own."""

    close = lambda self: None

    def __init__(self, w):
        self.w = w

    @staticmethod
    def line(r, old):
        """What a line of a question becomes."""
        was = copy.deepcopy(old[r["n"] - 1]) if "n" in r else {"source": r["source"], "other": {}}
        if "mode" in r and r["mode"] != was.get("mode"):
            was = {"source": was["source"], "other": was["other"], "exclude": was.get("exclude"), **({"folder": was["folder"]} if was.get("mode") in (6, 7) and r["mode"] in (6, 7) else {})}      # (the cells a new mode has no use for)
        return {"output": "", "keep_folders": False, "subfolder": "", "folder": "", "exclude": [], **{k: v for k, v in was.items() if v is not None}, **{k: v for k, v in r.items() if k != "n"}}

    def ask(self, folder, q, tell=None):
        w = self.w
        if w.dead:
            raise Dead
        if q["do"] == "read":
            p = w.presets.get(q["preset"])
            if not p:
                return {"done": False, "why": "no_preset", "error": "English"}
            s = w.sums(q["preset"])
            return {"done": True, "name": q["preset"], "task": "archive_tiff", "recipe": dict(p["recipe"]), "differ": [], "kept": [], "locked": [], "also": [], "ours": p["ours"], "sum": s["preset"],
                    "list": {"path": f"Q:\\lists\\{q['preset']}.csv", "sum": s["list"], "form": "ok"}, "rows": [{"n": n, **{k: v for k, v in copy.deepcopy(r).items() if v}, "mode": r["mode"]} for n, r in enumerate(p["rows"], 1)]}
        if q["do"] == "forget":
            w.presets.pop(q["preset"], None)
            return {"done": True}
        name = q.get("preset") or q.get("like")
        if name and name not in w.presets:
            return {"done": False, "why": "no_preset", "error": "English"}
        if name and q["was"] != w.sums(name):
            return {"done": False, "why": "changed", "error": "x"}
        old = w.presets[name] if name else {"rows": [], "recipe": {}, "ours": True, "menu": 0, "notes": 0, "file": ""}
        sent = [r["n"] for r in q["rows"] if "n" in r]
        assert sorted(sent + q.get("without", [])) == list(range(1, len(old["rows"]) + 1)), "a line is lost"
        new = [self.line(r, old["rows"]) for r in q["rows"]]
        outs = [lines.norm(r["output"]) for r in new if r["keep_folders"]]
        assert len(set(outs)) == len(outs), ("two folders are mixed in one", outs)
        recipe = {**old["recipe"], **{k: q[k] for k in ("distance", "effort") if k in q}}
        moved = new != old["rows"]
        if "preset" in q and not old["ours"]:
            assert q.get("yes") is True and not (moved and recipe != old["recipe"] and q["do"] == "save")
        to = name if "preset" in q else w.free(q["name"])
        if q["do"] == "check":
            return {"done": True, "name": to, "problems": []}
        if w.fail in ("held", "before"):
            return {"done": False, "why": "held" if w.fail == "held" else "failed", "error": "x"}
        if w.fail == "second" and not moved:
            return {"done": False, "why": "held", "error": "x"}
        w.step()
        w.presets[to] = {**old, "rows": new, "recipe": recipe, "ours": old["ours"] or "preset" not in q, "file": old["file"] if "preset" in q else to}
        for n, p in w.presets.items():               # another preset may run the same file
            if p["file"] == w.presets[to]["file"]:
                p.update(rows=copy.deepcopy(new), notes=w.presets[to]["notes"])
        w.step()
        return {"done": False, "why": "failed", "error": "it ended"} if w.fail == "after" else {"done": True, "name": to}


class Planner:
    """rows.py: its own word on folders that new files may go to; the plan is the world's."""
    settings = ""
    close = lambda self: None

    def __init__(self, w):
        self.w = w
        self.here = SimpleNamespace(w=SimpleNamespace(_place=real_place), quick=SimpleNamespace(norm=lines.norm), _answers=lambda drive: True)

    def house(self, folder):
        return ("", "", None, "")

    def ask(self, folder, op, **q):
        w = self.w
        if op == "look":
            n = len(w.photos(q["root"]))
            return {"s": "ok" if os.path.isdir(q["root"]) else "gone", "n": {"tiff": n}, "part": False}, False
        if op == "propose":
            return {"names": {"marker": "_EXPORT"}, "leaves": [], "back": [], "subs": {}, "auto": None}, False
        if op == "room":
            r = planner.Rows.room(self.here, q)
            for f, x in zip(q["folders"], r["rooms"]):
                if any(lines.norm(f).startswith(lines.norm(a) + os.sep) for a in w.away):
                    x["s"] = "away"
            return r, False
        old = w.presets[q["like"]]["rows"] if "like" in q else []
        r = Judge.line(q["row"], old)
        some = w.results(r)
        first = {"first": sum(lines.norm(f) in {lines.norm(g) for _, g, _ in w.results(old[r_ - 1])} for _, f, _ in some) for r_ in [q["row"]["n"]]} if q.get("first") else {}
        states = {"new": 0, "there": 1, "lies": 1, "older": 2}
        at = [[a, os.path.dirname(f), states.get(s, 1 if os.path.exists(f) and os.path.getmtime(a) <= os.path.getmtime(f) else 2)] for a, f, s in some]
        return {**first, "at": at, "has": [[i, [f]] for i, (_, f, s) in enumerate(some) if s != "new"], "left": []}, False


class Today:
    """Sync, as far as the lists ask it."""
    busy = closed = False
    other = None
    quick = SimpleNamespace(on=False)

    def __init__(self, w, folder, then=lambda: None):
        self.w, self.folder, self.presets, self.then = w, folder, [], then
        self.switches = switches.Switches()
        self.switches.use(toolkit.known_as(folder))
        change = self.switches.change

        def step(do):
            w.step()
            change(do)
            w.step()
        self.switches.change = step
        self.by_hand = {"lines": {}}
        self.read()

    def read(self, folder=None):
        self.presets = [{"name": n, "origin": "tiff", "dest": "jxl", "ours": p["ours"], "list": {"by": p.get("by", ""), "path": f"Q:\\lists\\{p['file']}.csv"}, "rows": [
            {"src": r["source"], "dst": r["output"] if r["mode"] == 2 else r["source"] if r["mode"] == 0 else "", "mode": r["mode"], "marker": "_EXPORT", "from": r["subfolder"], "to": r["folder"]} for r in p["rows"]]} for n, p in self.w.presets.items()]

    def settle(self, *a, **k):
        """What Sync notes when it has read the lists: with its own function."""
        lists_ = {p["name"]: {k: r["src"] for k, r in zip(self.keys_of(p), p["rows"])} for p in self.presets}
        todo = self.switches.settled(lists_)
        if todo:
            self.switches.settle({n: lists_[n] for n in todo})
        self.then()

    by_name = lambda self, name: next((p for p in self.presets if p["name"] == name), None)
    entry = lambda self, name: self.switches.entry(name)
    keys_of = lambda self, p: lines.keys(p["rows"])
    off_by = lambda self, p: switches.judge(self.entry(p["name"]), self.keys_of(p))
    written = lambda self, name: False
    step_of = lambda self, name: None
    lines_now = lambda self, name: []
    tell = lambda self, *a, **k: None
    _note_off = lambda self, names: None

    def forget(self, names):
        if any(map(self.switches.has, names)):
            self.switches.change(lambda d: [d.pop(n, None) for n in names] and None)

    def turn(self, name, src, on):
        p = self.by_name(name)
        k = src and next(k for k, r in zip(self.keys_of(p), p["rows"]) if r["src"] == src)
        self.switches.set([(name, [k] if k else None, on)], {name: {k: r["src"] for k, r in zip(self.keys_of(p), p["rows"])}})

    def off(self, name):
        """The folders of this list that do not run."""
        p = self.by_name(name)
        return {r["src"] for k, r in zip(self.keys_of(p), p["rows"]) if k in self.off_by(p)}


class Now:
    """A thread that is over when it has begun."""
    def __init__(self, target, args=(), **k):
        self.f = lambda: target(*args)

    def start(self):
        self.f()


class Player:
    """Presses at random, and what must follow by the table alone."""
    YEARS = ["2021", "2022", "2023", "2024", "2025", "2026"]

    def __init__(self, seed, monkeypatch, tmp):
        self.r, self.w = random.Random(seed), World(tmp / f"w{seed}")
        self.w.marks = seed % 3 != 1
        monkeypatch.setenv("JXLGUI_DATA", str(tmp / f"data{seed}"))
        w = self.w
        self.S, self.T = str(w.root / "S"), str(w.root / "T")
        os.makedirs(self.S), os.makedirs(self.T)
        self.ino = {}                                # {a folder of photos, under every name it ever had: which one it is}
        for n, y in enumerate(self.YEARS):
            src = str(w.root / y / "TIFF")
            self.ino[src] = n
            for i in (1, 2):
                w.write(os.path.join(src, f"DSC_{i}.tif"), pic=f"{y} {i}", moment=y if n % 2 else "")
        monkeypatch.setattr(lists, "threading", SimpleNamespace(Thread=Now, RLock=threading.RLock, Condition=threading.Condition, Event=threading.Event, Lock=threading.Lock))
        monkeypatch.setattr(lists, "_presets", lambda folder: set(w.presets))
        monkeypatch.setattr(lists, "_marker", lambda folder: "")
        monkeypatch.setattr(lists.others, "running", lambda *a: [])
        monkeypatch.setattr(lists.programs, "busy", lambda: False)
        monkeypatch.setattr(lists.Lists, "_begin", lambda self: None)
        monkeypatch.setattr(lists.Lists, "can", lambda self: True)
        monkeypatch.setattr(lists.work, "inside", lambda p: False)
        monkeypatch.setattr(lists.make, "call_again", lambda app: None)
        monkeypatch.setattr(whose, "says", lambda files: [w.says(f, a) for f, a in files])
        monkeypatch.setattr(whose.engine, "probe", SimpleNamespace(ask=lambda op, files, **k: {"distances": [[w.read(f)["d"], False] for f in files]}))
        change = made.change

        def step(folder, do):
            w.step()
            change(folder, do)
            w.step()
        monkeypatch.setattr(lists.made, "change", step)
        self.folder, self.log = str(tmp / "kit"), []
        self.keys = {}                               # {preset: {(folder, its way)}: what the person has off}
        self.all = set()                             # the presets that are off as a whole, and whatever comes into them
        self.stale_ = False                          # has the world changed since the page asked about it? (A run is no such change: the page looks again.)
        self.window()
        for n in range(self.r.randint(1, 2)):
            self.person(f"HIS{n}")

    # -- the world beside the page

    def src(self):
        return self.r.choice([s for s in self.ino if os.path.isdir(s)])

    def row(self, src):
        m = self.r.choice([2, 2, 0, 3, 6, 7, 8])
        keep = m == 2
        at = self.r.choice([os.path.dirname(src), self.S])
        return {"source": src, "mode": m, "output": os.path.join(at, self.r.choice(["", "x "]) + "TIFF " + str(self.r.randint(0, 9999)) + self.r.choice([" - JXL masters", " mine"])) if keep else "",
                "keep_folders": keep, "subfolder": self.r.choice("TU") if m == 7 else "", "folder": self.r.choice(["", "Hers"]) if m in (6, 7) else "", "exclude": self.r.choice([[], ["raw"]]), "other": {}}

    def person(self, name):
        some = list(dict.fromkeys(self.src() for _ in range(self.r.randint(1, 4))))
        self.w.presets[name] = {"rows": [self.row(s) for s in some], "recipe": {"distance": 0.1, "effort": 7}, "ours": False, "menu": 0, "notes": 0, "file": name}
        self.keys[name] = set()
        if self.r.random() < 0.3:                    # two presets that run one file
            self.w.presets["TWIN " + name] = {**copy.deepcopy(self.w.presets[name]), "recipe": {"distance": 0.2, "effort": 7}}
            self.keys["TWIN " + name] = set()
        self.t.read()

    def window(self):
        self.w.dead, self.w.dies, self.w.fail = False, None, ""
        self.t = Today(self.w, self.folder, self.follow)
        self.app = SimpleNamespace(today=self.t, work_lock=threading.RLock(), working=False, settings={"lists_yes": []}, save_settings=lambda: None, notify=lambda x: None, picks=[], run=None,
                                   make=SimpleNamespace(public=lambda: {}, draft=None, tell=lambda: None), shell=SimpleNamespace(pick_files=lambda title, kind: self.app.picks.pop(0), pick_folder=lambda title: self.app.picks.pop(0)))
        self.L = self.app.lists = lists.Lists(self.app)
        self.L.planner, self.L.judge = Planner(self.w), Judge(self.w)

    @property
    def d(self):
        return self.L.draft

    def ask(self, **b):
        out = lists.call_lists(self.app, b)
        self.pump()
        return out

    def pump(self):
        """What the threads do between two presses."""
        L = self.L
        for _ in range(2000):
            job = L._next()
            if not job:
                break
            job()
        else:
            raise AssertionError("it asks for ever")
        d = L.draft
        if d and d.lines and d.kind != "view" and d.turn != d.checked and getattr(d, "named", lambda: True)():
            turn = d.turn
            L._checked(d, turn, list(d.lines), L.judge.ask("", {"do": "check", **L._words(d, both=False)}))
        L._shelve()

    # -- what must be so, by the table

    @staticmethod
    def way(r):
        """A line of a file, as Sync knows it."""
        return r["source"], r["mode"], r["subfolder"] if r["mode"] == 7 else "", r["output"] if r["mode"] == 2 else "", r["folder"] if r["mode"] in (6, 7) else ""

    def follow(self):
        """Sync has read the lists: what is off goes with its folder to the name the list has for it now."""
        for name, units in self.keys.items():
            for u in [u for u in units if not os.path.isdir(u[0])]:
                new = [self.way(r) for r in self.w.presets[name]["rows"] if self.same_folder(r["source"], u[0])]
                if new:
                    units.discard(u)
                    units.update(new)

    def same_folder(self, now, was):
        """Is it that folder, which had the other name?"""
        return now != was and self.ino[now] == self.ino[was] and os.path.isdir(now) and not os.path.isdir(was)

    def is_off(self, name):
        return {r["source"] for r in self.w.presets[name]["rows"]} if name in self.all else {r["source"] for r in self.w.presets[name]["rows"] if self.way(r) in self.keys[name]}

    def must_be_off(self):
        """The lines of the draft that Sync will not run once it has read them."""
        name, kind, here = self.of, self.d.kind, list(self.want)
        if kind == "new" or name in self.all:
            return set(here) if kind == "change" and name in self.all else set()
        keys = self.keys[name]
        off = {s for s in here if (self.way(self.had[s]) in keys if s in self.had else kind == "change" and any(k[0] == s for k in keys))}
        # (a line that is on gets the way it once was off with: that is taken back, and says nothing of its folder any more)
        on = {self.way(self.whole(x)) for x in self.d.lines if x.way and x.src not in off}
        units = off | ({k[0] for k in keys - on} if kind == "change" else set())
        return {s for s in here if any(self.same_folder(s, u) for u in units) or s in off and not any(self.same_folder(q, s) for q in here)}

    def began(self):
        """The page has read a list, or begun one: what there is of each line, for good."""
        d = self.d
        self.of = d.base["preset"] if d.base else None
        self.had = {r["source"]: copy.deepcopy(r) for r in self.w.presets[self.of]["rows"]} if self.of else {}
        self.want = {s: (r["mode"] if not r["keep_folders"] else None, r["subfolder"], self.place(s) if r["keep_folders"] else r["output"] if r["mode"] == 2 else "", list(r["exclude"])) for s, r in self.had.items()}      # {folder: (mode, subfolder, place, left out)}
        self.first, self.called = dict(self.want), {s: r["folder"] for s, r in self.had.items() if r["folder"]}
        self.stale_ = False

    def place(self, s):
        """Where the new folder lies that this folder has in the file, when that is not beside it."""
        own = self.had.get(s, {}).get("output", "") if self.had.get(s, {}).get("keep_folders") else ""
        return "" if not own or lines.norm(os.path.dirname(own)) == lines.norm(os.path.dirname(s)) else os.path.dirname(own)

    @property
    def new_recipe(self):
        return bool(self.d.base) and self.d.opts["archive_tiff"]["d"] != self.d.base["recipe"]["distance"]

    def expected(self, s):
        """(mode, subfolder, folder or None where only rules hold, left out) of a line."""
        n, sub, to, leave = self.want[s]
        own = self.had.get(s, {}).get("output", "") if self.had.get(s, {}).get("keep_folders") else ""
        if n is None:
            keeps = own and lines.norm(to or os.path.dirname(s)) == lines.norm(os.path.dirname(own)) and not (self.d.kind == "like" and self.new_recipe)
            if keeps and self.d.kind == "change" and self.d.base["ours"] and (self.d.opts["archive_tiff"]["d"] > 0.1) != (self.d.base["recipe"]["distance"] > 0.1):
                keeps = False                        # (nothing was made yet: the name says what will be)
            return 2, "", own if keeps else None, leave
        return n, sub, to if n == 2 else "", leave

    def has_made(self):
        """Has the opened list made anything, or can nobody say that?"""
        rows_ = list(self.had.values())
        return any(not os.path.isdir(r["source"]) if not r["keep_folders"] else self.is_away(r["output"]) for r in rows_) or any(
            os.path.isdir(r["output"]) and os.listdir(r["output"]) if r["keep_folders"] else any(s != "new" for _, _, s in self.w.results(r)) for r in rows_)

    def is_away(self, f):
        return any(lines.norm(f).startswith(lines.norm(a) + os.sep) for a in self.w.away)

    @staticmethod
    def where(mode, folder):
        return (6, folder) if mode in (6, 7) else mode or 8

    def not_in_vain(self, s, out, place, d):
        """Nor does it give way for nothing: where nobody writes, and there is no file, or only its own at this distance,
        it has the plain name, and carries on."""
        plain = os.path.join(place, "TIFF - " + ("JXL masters" if d <= 0.1 else "JXL copies"))
        wanted = [q for q in self.want if self.expected(q)[:3:2] == (2, None) and lines.norm(self.want[q][2] or os.path.dirname(q)) == lines.norm(place)]
        others = {lines.norm(r["output"]) for p in self.w.presets.values() for r in p["rows"] if r["output"]}
        its = [self.w.read(os.path.join(plain, n)) for n in os.listdir(plain)] if os.path.isdir(plain) else []
        if wanted == [s] and lines.norm(plain) not in others and all(os.path.dirname(x["of"]) == lines.norm(s) and x["d"] == d for x in its):
            assert out == plain, ("it gives way to nobody", s, out, its, self.log[-8:])

    def nobody_has(self, s, out, d, but=()):
        """The new folder of a line that joined: nobody has used it."""
        others = {lines.norm(r["output"]) for n, p in self.w.presets.items() for r in p["rows"] if r["output"] and n not in but}
        assert lines.norm(out) not in others, ("another list writes there", s, out, self.log[-8:])
        its = [self.w.read(os.path.join(out, n)) for n in os.listdir(out)] if os.path.isdir(out) else []
        assert all(os.path.dirname(x["of"]) == lines.norm(s) for x in its), ("a folder with another's results", s, out, its, self.log[-8:])
        assert all(x["d"] == d for x in its), ("two distances in one folder", s, out, its, d, self.log[-8:])

    def right(self):
        """The page says what the table says, of every line."""
        d = self.d
        assert [x.src for x in d.lines if x.n] == [s for s in self.had if s in {x.src for x in d.lines}], "their order"
        assert {x.src for x in d.lines} == set(self.want), (sorted(self.want), self.log[-6:])
        shown = self.L.public()["draft"]
        json.dumps(shown)
        off, must = {x.src for x, y in zip(d.lines, shown["lines"]) if y.get("off")}, self.must_be_off()
        if not self.stale_:
            assert off == must, ("off on the page", off, "must be", must, self.log[-8:])
        outs = {}
        for x, y in zip(d.lines, shown["lines"]):
            w, (mode, sub, out, leave) = d.words(x), self.expected(x.src)
            assert w.get("folder", "") == (self.names.get(x.src, "") if mode in (6, 7) else ""), (x.src, w, self.names, self.log[-8:])
            assert (w["mode"], w.get("subfolder", ""), x.leave) == (mode, sub, leave), (x.src, w, self.expected(x.src), self.log[-8:])
            if mode == 2:
                own = bool(w.get("keep_folders"))
                assert own == (self.want[x.src][0] is None)
                if out:
                    assert w["output"] == out, (x.src, w["output"], out, self.log[-8:])
                else:                                # a newcomer: in its place, by its own name, and by the recipe's
                    place = self.want[x.src][2] or os.path.dirname(x.src)
                    assert lines.norm(os.path.dirname(w["output"])) == lines.norm(place) and os.path.basename(w["output"]).startswith("TIFF"), (x.src, w["output"], self.log[-8:])
                    waits = [r for r in y.get("why", ()) if r["k"] == "no_drive"]
                    if not self.stale_:
                        assert bool(waits) == self.is_away(w["output"]) and not (waits and shown["ready"]), (x.src, waits, self.log[-8:])
                        waits or self.nobody_has(x.src, w["output"], d.opts["archive_tiff"]["d"])
                        waits or d.kind == "like" or self.not_in_vain(x.src, w["output"], place, d.opts["archive_tiff"]["d"])
            crowded = d.kind == "like" and self.new_recipe and mode != 2 and x.src in self.had and self.where(mode, w.get("folder", "")) == self.where(self.had[x.src]["mode"], self.had[x.src]["folder"])
            crowded = crowded or d.kind == "like" and self.new_recipe and mode == 2 and not w.get("keep_folders") and x.src in self.had and self.had[x.src]["mode"] == 2 and not self.had[x.src]["keep_folders"] and self.had[x.src]["output"] == w["output"]
            if not self.stale_ and d.kind == "like" and self.new_recipe and x.src in self.had and self.w.photos(x.src) and not w.get("keep_folders"):       # the very same files, whatever the ways are called
                crowded = lines.norm(self.w.out(self.had[x.src])) == lines.norm(self.w.out(self.whole(x)))
            if "locked" in shown and not (self.stale_ and not crowded):
                assert crowded == any(r["k"] == "crowded" for r in y.get("why", ())) and not (crowded and shown["ready"]), ("two recipes in one place", x.src, self.log[-8:])
            if mode == 2:
                if own:
                    k = lines.norm(w["output"])
                    assert k not in outs, ("one folder for two", x.src, outs.get(k), k, self.log[-8:])
                    outs[k] = x.src
        assert shown["dirty"] == (d.kind == "like" or not self.of and bool(self.want) or bool(self.of) and (self.want != self.first or bool(d.recipe()) or any(self.names.get(s, "") != self.had[s]["folder"] for s, w in self.want.items() if w[0] in (6, 7)))), (self.want, self.first, self.log[-8:])
        if d.kind == "change" and not self.stale_ and "locked" in shown:
            assert shown["locked"] == self.has_made() and not (shown["locked"] and self.new_recipe), (shown["locked"], self.log[-8:])

    def says(self):
        """P2: {folder of photos: what the panel says of it}, each number of it counted again on the disk."""
        out = {}
        for x in self.d.lines:
            lists.call_row(self.app, {"id": x.id})   # (it is looked at: the worker sees to it)
            self.pump()
            r = lists.call_row(self.app, {"id": x.id})
            some = [s for _, _, s in self.w.results(self.whole(x))]
            if r["refused"] == "away" or not os.path.isdir(x.src):
                continue
            # Where the line stands as it does in its file no doubt is raised without a reason, and nobody is told whose they are.
            n = {k: some.count(k) for k in ("new", "there", "older", "named")}
            stands = self.stands(x)
            n["there" if stands else "named"] += some.count("lies")
            said = {"new": sum(t["new"] for t in r["tree"]) - r["older"], "there": r["there"], "older": r["older"], "named": r["named"]}
            assert r["todo"] == len(some) and said == n and r["stands"] == stands, ("a sentence is not true", x.src, "said", said, "is", n, stands, self.log[-8:])
            out[x.src] = said
        return out

    def stands(self, x):
        """Is the line what it is in its file?"""
        had, now = self.had.get(x.src), self.whole(x)
        return bool(had) and all(now[k] == had[k] for k in ("mode", "output", "keep_folders", "subfolder")) and (now["mode"] not in (6, 7) or self.names.get(x.src, "") == had["folder"])

    def whole(self, x):
        r = {"output": "", "keep_folders": False, "subfolder": "", "folder": "", "exclude": list(x.leave), **self.d.words(x)}
        return {**r, "exclude": list(x.leave)}

    # -- presses

    def press(self):
        r, d = self.r, self.d
        if not d or not d.lines and d.kind == "new" and r.random() < 0.4:
            what = r.choice(["open", "open", "open", "new", "new", *(["sync", "excel", "touch", "run", "forget"] if self.w.presets else []), "rename"])
        elif d.kind == "view":
            what = r.choice(["change", "change", "like", "sync"])
        else:
            what = r.choices(["way", "to", "flat", "all", "leave", "folder", "distance", "out", "add", "another", "undo", "like", "save", "drop", "sync", "excel", "touch", "restart", "gone", "run", "rename", "export", "hand", "plug"],
                             [6, 5, 1, 2, 1, 1, 2, 4, 6, 2, 1, 1, 9, 1, 3, 1, 1, 2, .4, 2, 1.5, 2, 1.5, .7])[0]
        self.log.append(what)
        getattr(self, "p_" + what)()
        if self.d and self.d.kind != "view":
            if self.stale_ and r.random() < 0.6:     # "read it again"
                self.log[-1] += ", read again"
                self.ask(do="again", ids=[x.id for x in self.d.lines])
                self.stale_ = False
            self.right()
            if not self.stale_:
                self.says()

    def some(self, n=1):
        return self.r.sample(self.d.lines, min(len(self.d.lines), self.r.randint(1, n))) if self.d.lines else []

    def p_open(self):
        if not self.w.presets:
            self.person("HERS")
        name = self.r.choice(list(self.w.presets))
        self.ask(do="drop_draft")
        self.t.read(), self.t.settle()
        self.ask(do="open", name=name)
        self.began()
        if self.d.kind == "view":
            self.ask(do="change", yes=True)
        self.log[-1] = f"open {name}"

    def p_new(self):
        self.ask(do="new")
        self.began()

    def p_change(self):
        self.ask(do="change", yes=True)

    def p_like(self):
        if self.d.base:
            self.ask(do="like")
            self.ask(do="name", name="MORE")

    def set(self, ids, n, sub="", to=""):
        for x in self.d.lines:
            if x.id in ids:
                to_ = to or self.place(x.src) if n is None else to
                self.want[x.src] = (n, sub, "" if n is None and to_ and lines.norm(to_) == lines.norm(os.path.dirname(x.src)) else to_, self.want[x.src][3])

    def p_way(self):
        ids, n = [x.id for x in self.some(3)], self.r.choice([None, 0, 3, 6, 7, 8])
        if ids:
            sub = self.r.choice("TU") if n == 7 else ""
            was = [k for k in self.keys.get(self.of, ()) if k[0] == self.d.line(ids[0]).src and k[1] != 2]
            if was and self.r.random() < 0.5:        # the way it is, or once was, off with
                n, sub = was[0][1:3]
            self.log[-1] = f"way {n}{sub} of {[self.d.line(i).src for i in ids]}"
            here = [i for i in ids if len(ids) == 1 or n is None or self.is_here(i)]
            self.ask(do="way", ids=ids, n=n, sub=sub)
            self.set(here, n, sub)

    def p_to(self, do="to"):
        ids, to = [x.id for x in self.some(3)], self.r.choice([self.S, self.S, self.T])
        if do == "flat":
            ids = ids[:1]
        if ids and not (do == "flat" and any(w[0] == 2 and w[2] == to for w in self.want.values())):          # (two lines in one flat folder: the command refuses that)
            self.log[-1] = f"{do} {to} of {[self.d.line(i).src for i in ids]}"
            self.app.picks.append(to)
            self.ask(do=do, ids=ids)
            self.set(ids, 2 if do == "flat" else None, "", to)

    def is_here(self, i):
        """For many lines at once: only where the way takes a photo, as far as the page knows; of a folder that is not here nobody can say it."""
        x = self.d.line(i)
        return x.s == "ok" or os.path.isdir(x.src)

    def p_flat(self):
        self.p_to("flat")

    def p_all(self):
        for x in self.some():
            n, sub, to = x.way["n"], x.way["sub"], x.way["to"]
            if n == 2:
                return
            others = [y.id for y in self.d.lines if y.way != x.way and (n is None or self.is_here(y.id))]
            self.log[-1] = f"all as {x.src}"
            self.ask(do="all", id=x.id)
            self.set(others, n, sub, to)

    def p_leave(self):
        for x in self.some():
            leave = self.r.choice([[], ["raw"], ["raw", "x"]])
            self.ask(do="more", id=x.id, leave=leave)
            self.want[x.src] = (*self.want[x.src][:3], leave)

    def p_folder(self):
        """Another name for the folders of results in the export folders."""
        for x in self.some():
            name = self.r.choice(["", "Mine", "16B_JXL"])
            self.ask(do="more", id=x.id, folder=name)
            self.names[x.src] = name

    names = property(lambda self: self.__dict__.setdefault("called", {}))

    def p_distance(self):
        now, to = self.d.opts["archive_tiff"]["d"], self.r.choice([0.1, 0.05, 0.5])
        self.log[-1] = f"distance {to}"
        try:
            self.ask(do="set", opts={"d": to})
        except calls.Problem as e:
            self.log[-1] += " refused"
            assert e.key == "ls.fixed" and self.d.kind == "change" and to != now and (self.stale_ or self.has_made()), self.log[-8:]
            assert self.d.opts["archive_tiff"]["d"] == now

    def p_out(self):
        ids = [x.id for x in self.some(2)]
        if ids:
            self.log[-1] = f"out {[self.d.line(i).src for i in ids]}"
            for i in ids:
                self.out[self.d.line(i).src] = self.want.pop(self.d.line(i).src)
            self.ask(do="out", ids=ids)

    out = property(lambda self: self.__dict__.setdefault("taken", {}))

    def p_add(self, of=None):
        here = {self.ino[x.src] for x in self.d.lines}
        kept = sorted({k[0] for k in self.keys.get(self.of, ()) if os.path.isdir(k[0])} - {x.src for x in self.d.lines})      # (what was off when it was here is put in again more often than chance would)
        renamed = [s for s in self.ino if os.path.isdir(s) and s not in self.want and any(self.same_folder(s, u) for u in [*self.had, *(k[0] for k in self.keys.get(self.of, ()))])]
        new = [s for s in {self.r.choice(renamed) if renamed and self.r.random() < 0.6 else self.r.choice(kept) if kept and self.r.random() < 0.5 else self.src() for _ in range(self.r.randint(1, 2))}
               if s not in self.want and (self.ino[s] not in here or s in renamed)]
        if not new:
            return
        self.log[-1] = f"{'another as ' + of.src if of else 'add'} {new}"
        hint = of.way if of else self.d.lines[0].way if self.d.lines and all(x.way == self.d.lines[0].way for x in self.d.lines) else None
        if hint and hint["n"] == 2:
            return
        self.app.picks.append(new)
        self.ask(do="another", id=of.id) if of else self.ask(do="pick")
        for s in new:
            if s not in self.had:
                self.names.pop(s, None)
            back = s in self.had                     # it was in the list: what it was, but for a way that was pointed at
            leave = self.out[s][3] if back else []
            to = hint and hint["to"]
            self.want[s] = self.out[s] if back and not of else (hint["n"], hint["sub"], to, leave) if hint else (None, "", "", leave)

    def p_another(self):
        for x in self.some():
            self.p_add(x)

    def p_undo(self):
        if self.d.undo:
            for i, (way, _given) in self.d.undo["ways"].items():
                self.set([i], way["n"], way["sub"], way["to"])
                s = self.d.line(i).src               # (as it was, also where a save has given it another place since)
                self.want[s] = (*self.want[s][:2], "" if way["n"] is None and way["to"] and lines.norm(way["to"]) == lines.norm(os.path.dirname(s)) else way["to"], self.want[s][3])
            self.ask(do="undo")

    def p_drop(self):
        self.ask(do="drop_draft")

    # -- and what happens beside the page

    def p_run(self, name=""):
        """Any list runs, also the one that is open here."""
        name = name or self.r.choice(list(self.w.presets))
        self.log[-1] = f"{self.log[-1]}, run {name}" if not self.log[-1].startswith("run") else f"run {name}"
        self.t.read(), self.t.settle()
        off = self.t.off(name)
        assert off == self.is_off(name), ("Sync", name, off, self.is_off(name), self.log[-8:])
        before = self.w.files()
        self.w.run(name, off)
        now = self.w.files()
        for r in self.w.presets[name]["rows"]:       # P1: no file is another photo's result
            if r["source"] in off:
                assert all(before.get(f) == now.get(f) for f in now if lines.norm(f).startswith(lines.norm(self.w.out(r)) + os.sep) and lines.norm(f) not in self.owned(name, r)), ("a line that is off made something", r["source"], self.log[-8:])
        self.after_run()

    def after_run(self):
        """The run has ended: the page looks again by itself, not before nobody runs any more, and what was chosen stays."""
        L, d = self.L, self.d
        chosen = lambda: ([(x.src, x.way, x.leave, x.folder, x.own, x.n) for x in d.lines], d.kind, d.name, d.fresh)
        was = copy.deepcopy((chosen(), d.opts, d.undo, d.half)) if d else None
        L.run_over()
        self.app.working = True
        self.pump()
        assert L.ran, "it looks while somebody runs"
        self.app.working = False
        self.pump()
        assert not L.ran
        if d:
            assert self.d is d and chosen() == was[0], ("a run has changed the draft", self.log[-8:])
            assert (d.opts, d.undo, d.half) == was[1:] or d.kind == "change" and d.locked() and not d.another(), ("a run has changed what was chosen", self.log[-8:])
        self.stale_ = False

    def owned(self, name, but):
        """Where the other lines of this list write."""
        return {lines.norm(f) for r in self.w.presets[name]["rows"] if r is not but for _, f, _ in self.w.results(r)}

    def p_rename(self):
        """In Explorer: the folder of a year gets another name."""
        s = self.src()
        y = os.path.dirname(s)
        new = y + "r"
        os.rename(y, new)
        self.ino[os.path.join(new, "TIFF")] = self.ino[s]
        self.log[-1] = f"renamed {s}"
        self.stale_ = True

    def p_export(self):
        """A photo is exported again."""
        mine = [s for s in self.want if os.path.isdir(s)] if self.d else []
        a = self.r.choice(self.w.photos(self.r.choice(mine) if mine and self.r.random() < 0.7 else self.src()))
        self.w.write(a, **{**self.w.read(a), "pic": self.w.read(a)["pic"] + "'"})
        self.stale_ = True

    def p_hand(self):
        """Somebody copies results into a common place by hand, under the name a new folder would get; or a program leaves a file of its own in one."""
        done = [f for p in self.w.presets.values() for r in p["rows"] for _, f, state in self.w.results(r) if state != "new"]
        if done and self.r.random() < 0.6:           # or the result of another photo over one that a list has made
            f, s = self.r.choice(done), self.src()
            a = self.r.choice(self.w.photos(s))
            self.w.write(f, of=lines.norm(a) if self.w.marks else "", **self.w.read(a), d=1)
            self.log[-1] = f"by hand {a} over {f}"
            self.stale_ = True
            return
        s, to = self.src(), os.path.join(self.r.choice([self.S, self.T]), "TIFF - JXL masters")
        for a in self.w.photos(s):
            f = os.path.join(to, os.path.basename(a)[:-4] + ".jxl")
            if not os.path.exists(f):
                self.w.write(f, of=lines.norm(a) if self.w.marks else "", **self.w.read(a), d=1)
        self.log[-1] = f"by hand {s} to {to}"
        self.stale_ = True

    def p_plug(self):
        """The drive of a common place goes, or comes back."""
        self.w.away ^= {self.T}
        self.log[-1] = f"plug {self.w.away}"
        self.stale_ = True

    def p_forget(self):
        ours = [n for n, p in self.w.presets.items() if p["ours"]]
        if ours and len(self.w.presets) > 1:
            name = self.r.choice(ours)
            self.log[-1] = f"forget {name}"
            self.t.read()
            self.ask(do="forget", name=name)
            assert name not in self.w.presets, (self.L.trouble, self.log[-8:])
            self.keys.pop(name), self.all.discard(name)
            self.t.read()

    def p_sync(self):
        """In Sync, also while the list is open here."""
        name = self.r.choice(list(self.w.presets))
        self.t.read(), self.t.settle()
        r = self.r.choice(self.w.presets[name]["rows"])
        if name in self.all or self.r.random() < 0.08:
            if any(not os.path.isdir(x["source"]) for x in self.w.presets[name]["rows"]) or self.keys[name]:
                return
            self.log[-1] = f"sync {name} as a whole {'on' if name in self.all else 'off'}"
            self.t.turn(name, None, name in self.all)
            self.all ^= {name}
            return self.L._shelve()
        on = self.way(r) in self.keys[name]
        if not on and not os.path.isdir(r["source"]):
            return                                   # (it has no number any more that it could be known by)
        self.log[-1] = f"sync {name} {r['source']} {'on' if on else 'off'}"
        self.t.turn(name, r["source"], on)
        (self.keys[name].discard if on else self.keys[name].add)(self.way(r))
        self.L._shelve()

    def p_excel(self):
        """Somebody else gives a line another way: Sync knows it as another line."""
        name = self.r.choice(list(self.w.presets))
        p = self.w.presets[name]
        i = self.r.randrange(len(p["rows"]))
        off = [n for n, r in enumerate(p["rows"]) if self.way(r) in self.keys[name]]
        i = self.r.choice(off) if off and self.r.random() < 0.5 else i
        was = p["rows"][i]
        now = {**self.row(was["source"]), "exclude": was["exclude"]}
        if now == was or name in self.all:
            return
        for q in self.twins(name):
            self.w.presets[q]["rows"][i] = copy.deepcopy(now)
        self.log[-1] = f"excel {name} {p['rows'][i]['source']}"
        self.t.read(), self.t.settle()
        self.stale_ = True
        if self.d and self.d.base and self.of in self.twins(name):
            self.stale()

    def twins(self, name):
        """All presets that run this file."""
        return [n for n, p in self.w.presets.items() if p["file"] == self.w.presets[name]["file"]]

    def p_touch(self):
        name = self.r.choice(list(self.w.presets))
        self.w.presets[name][self.r.choice(["menu", "notes"])] += 1
        self.log[-1] = f"touch {name}"
        if self.d and self.d.base and self.of == name:
            self.stale()

    def stale(self):
        """The list is another one now: nothing is written over it."""
        d = self.d
        if d.dirty() and d.lines:
            before = copy.deepcopy(self.w.presets)
            d.turn += 1
            self.pump()
            shown = self.L.public()["draft"]
            assert not shown["ready"] and (d.trouble or {"key": "ls.why.changed"})["key"] == "ls.why.changed" and self.w.presets == before
        self.ask(do="drop_draft")

    def p_gone(self):
        """The menu deletes the preset of the list that is open."""
        if self.d.base and len(self.w.presets) > 1 and self.of in self.w.presets:
            name = self.of
            del self.w.presets[name], self.keys[name]
            self.all.discard(name)
            self.t.read()
            self.d.turn += 1
            self.pump()
            if self.d.lines and self.d.trouble:
                assert self.d.trouble["key"] == "ls.why.no_preset"
                self.ask(do="fresh")
                assert self.L.public()["draft"]["fresh"] == name
                if self.r.random() < 0.6 and self.L.public()["draft"]["ready"]:                # and it is saved: all of it on, and nothing left of the old one
                    assert not self.L.offs(self.d)
                    self.ask(do="save", sign=self.L.public()["draft"]["sign"], look=False)
                    if self.L.saved:
                        new = self.L.saved["name"]
                        self.keys[new] = set()
                        self.t.read(), self.t.settle()
                        assert not self.t.off(new) and not self.t.switches.has(name) or not self.entries().get(name), self.log[-8:]
                    else:
                        assert self.stale_ and self.L.trouble["key"] == "make.why.other", (self.L.trouble, self.log[-8:])
            self.ask(do="drop_draft")

    def p_restart(self):
        """The window closes, or dies, with something unsaved."""
        said, dirty, kind = self.said(), self.d.dirty(), self.d.kind
        self.L.close() if self.r.random() < 0.5 else self.L.shelf.free()
        self.window()
        self.ask()
        assert bool(self.d) == bool(dirty), self.log[-8:]
        if self.d:
            if not self.stale_:
                assert (self.said(), self.d.kind) == (said, kind), self.log[-8:]
            self.stale_ = False
        self.taken = {s: w for s, w in self.out.items()}

    def said(self):
        return [self.d.words(x) for x in self.d.lines], self.d.recipe(), {x.src for x in self.d.lines if x.id in self.L.offs(self.d)}

    # -- the save, and its ends

    def p_save(self):
        L, d, w = self.L, self.d, self.w
        shown = L.public()["draft"]
        if not shown["ready"]:
            assert not d.lines or not d.dirty() or d.kind == "change" or any(y.get("why") for y in shown["lines"]) or self.stale_, (d.trouble, self.log[-8:])
            return
        how = self.r.choices(["", "held", "before", "after", "second", "kill"], [8, 2, 1, 2, 2, 6])[0]
        change, twice = d.kind == "change", L._twice(d)
        off = {x.src for x in d.lines if x.id in L.offs(d)}
        name = self.of if change else w.free(d.called())
        after = [{"source": x.src, **{k: v for k, v in d.words(x).items() if k != "source"}, "exclude": list(x.leave)} for x in d.lines]
        recipe = {**(d.base["recipe"] if d.base else {}), **{k: v for k, v in d.recipe().items() if k != "task"}}
        says = self.says() if not self.stale_ else None
        self.t.settle()                              # (Sync reads its lists now and then: what it notes of folders that have gone is no change of ours)
        disk, keys, entry = copy.deepcopy(w.presets), copy.deepcopy(self.keys), copy.deepcopy(self.entries())
        entry_names = set(disk)
        if name not in w.presets and self.r.random() < 0.3:                                # what a deleted preset of that name has left behind
            x = d.lines[0]
            self.t.switches.change(lambda e: e.update({name: {"all": False, "off": {L._switch_keys(d)[x.id]: {"src": x.src, "ids": [], "was": "", "gone": ""}}, "known": None}}))
            entry = copy.deepcopy(self.entries())
        twins = {n: self.is_off(n) for n in self.twins(name) if n != name} if name in w.presets else {}
        gone = {x["source"] for x in disk[name]["rows"]} - {x.src for x in d.lines} if change else set()
        self.log[-1] = f"save {name} {how}"
        w.fail, w.steps, w.dies = how if how != "kill" else "", 0, self.r.randint(0, 6) if how == "kill" else None
        try:
            lists.call_lists(self.app, {"do": "save", "sign": shown["sign"], "look": False})
        except Dead:
            pass
        w.dead and gc.collect()                      # (what a process holds goes with it: the lock of a run)
        killed, w.dead, w.dies = w.dead, False, None
        w.fail = ""
        self.t.read()
        wrote = w.presets.get(name) != disk.get(name)
        whole = wrote and w.presets[name]["recipe"] == recipe
        if not killed and not wrote and L.trouble and L.trouble["key"] == "make.why.other":
            assert self.stale_ and w.presets == disk and self.entries() == entry, ("nothing had changed, and it says so", self.log[-8:])
            self.pump()
            self.ask(do="heard")
            self.stale_ = False
            return
        for n in disk:
            assert n == name or n in twins or w.presets[n] == disk[n] and self.entries().get(n) == entry.get(n), "another list was touched"
        if wrote:
            assert self.same(w.presets[name]["rows"], after), (w.presets[name]["rows"], after, self.log[-8:])
            for s, r in ((r["source"], r) for r in w.presets[name]["rows"] if r["keep_folders"]):
                if name in entry_names and s in self.had and r["output"] == self.had[s]["output"] or d.kind == "like" and s in self.had and r["output"] == self.had[s]["output"]:
                    continue                         # (a line of the file keeps its folder)
                self.nobody_has(s, r["output"], d.opts["archive_tiff"]["d"], self.twins(name))        # also when the world changed after the page had asked
            was = self.keys.setdefault(name, set()) if change else self.keys.update({name: set()}) or self.keys[name]
            for r in w.presets[name]["rows"]:
                k = self.way(r)
                if change and name in self.all:      # (it is all of them)
                    continue
                if r["source"] in off:
                    was.difference_update([x for x in was if x[0] == r["source"]])
                    was.add(k)
                else:
                    was.discard(k)
            for n, of in twins.items():
                self.carried(n, of | ({s for s in self.want if s not in self.had and any(k[0] == s for k in self.keys[n])}), gone)
            if not killed:
                self.t.settle()
            else:
                self.follow_said(name)
            if not self.stale_:
                assert self.t.off(name) == off == self.is_off(name), ("P1: off on the page and off in Sync", "Sync", self.t.off(name), "page", off, "model", self.is_off(name), self.log[-8:])
        elif name in disk:
            assert all(self.t.off(n) == self.is_off(n) for n in self.twins(name)), self.log[-8:]
        if killed:
            return self.killed(name, wrote, whole, after, recipe, off, entry, ghosts=not change)
        self.pump()
        if whole:
            assert not L.draft and L.saved["name"] == name, (how, L.trouble, self.log[-8:])
            if not change:
                assert {"preset": name} in made.known(self.folder)[0]["steps"]
            if says is not None and self.r.random() < 0.7:
                self.made_so(name, says, off, recipe["distance"])
        elif wrote:
            self.began_again()
            assert how == "second" and twice and (self.has_made() and not self.new_recipe or L.public()["draft"]["trouble"]["key"] == "ls.half" and L.public()["draft"]["ready"]), self.log[-8:]
        else:
            assert how in ("held", "before") or how == "second", (how, L.trouble, L.draft and L.draft.trouble, self.log[-8:])
            assert self.entries() == entry, ("the switches are not as they were", self.log[-8:])

    def follow_said(self, name):
        """(A window that died has not told Sync's file yet what follows; the next reading does.)"""
        self.t.settle()

    def made_so(self, name, says, off, d):
        """P1: the list runs right after it was saved. What was said to be new is made, of its own photo and at the distance
        that was shown; what was said to be there, or to have the name of another's, is as it was; a line that is off makes nothing."""
        was, now = {}, self.w.files()
        for r in self.w.presets[name]["rows"]:
            was[r["source"]] = self.w.results(r)
        self.p_run(name)
        then = self.w.files()
        touched = {f for f in then if then[f] != now.get(f)}
        for src, some in was.items():
            for a, f, state in some:
                if src in off:
                    continue                         # (p_run has looked at these)
                if state in ("new", "older"):
                    x = self.w.read(f)
                    assert f in touched and x["of"] == (lines.norm(a) if self.w.marks else "") and x["pic"] == self.w.read(a)["pic"] and x["d"] == d, ("P1: said to be made", a, f, x, d, self.log[-8:])
                else:
                    assert f not in touched, ("P1: said to stay", state, f, self.log[-8:])
            if src in says and src not in off:
                assert says[src]["new"] + says[src]["older"] == sum(s in ("new", "older") for _, _, s in some), (says[src], some, self.log[-8:])
        assert touched <= {f for src, some in was.items() if src not in off for _, f, s in some if s in ("new", "older")}, ("another file was touched", self.log[-8:])

    def carried(self, name, off, gone):
        """The same file in another preset: there, too, each line is off or on as it was."""
        for r in self.w.presets[name]["rows"]:
            k, was = self.way(r), self.keys[name]
            if name in self.all:
                continue
            if r["source"] in off or any(self.same_folder(r["source"], u[0]) for u in was):
                was.difference_update([x for x in was if x[0] == r["source"]])
                was.add(k)
            else:
                was.discard(k)

    def killed(self, name, wrote, whole, after, recipe, off, entry, ghosts):
        """The window has died in the save. Then things happen, and then the next one opens the tab."""
        self.L.shelf.free()
        self.window()
        touched = excel = False
        if self.r.random() < 0.4 and name in self.w.presets and name not in self.all:
            r = self.r.choice(self.w.presets[name]["rows"])
            on = self.way(r) in self.keys[name]
            if on or os.path.isdir(r["source"]):
                self.log.append(f"meanwhile {r['source']} {'on' if on else 'off'}")
                self.t.turn(name, r["source"], on)
                (self.keys[name].discard if on else self.keys[name].add)(self.way(r))
        if self.r.random() < 0.3 and name in self.w.presets:
            self.log.append("meanwhile touched")
            self.w.presets[name][self.r.choice(["menu", "notes"])] += 1
            touched = True
        now, state = copy.deepcopy(self.w.presets), name in self.w.presets and self.t.off(name)
        self.ask()
        assert self.w.presets == now, "a draft writes nothing by itself"
        if name in self.w.presets:
            assert self.t.off(name) == state == self.is_off(name), ("the end of an old save switched something", self.t.off(name), state, self.is_off(name), self.log[-8:])
        if whole:
            assert not self.d and self.L.saved["name"] == name, self.log[-8:]
            return
        assert self.d and not self.L.saved, ("lost", self.log[-8:])
        if not self.stale_:
            assert self.same([{"source": x.src, **self.d.words(x), "exclude": x.leave} for x in self.d.lines], after), self.log[-8:]
            assert self.d.after()["recipe"] == recipe or wrote and self.d.locked() and not self.d.another(), self.log[-8:]      # (the lines are in the file, and where they go there is something already: then its distance stays)
        if ghosts:
            assert self.entries() == entry, self.log[-8:]
        if wrote:
            trouble = (self.L.public()["draft"]["trouble"] or {"key": ""})["key"]
            if trouble == "ls.why.changed":
                assert touched
                self.ask(do="drop_draft")
            else:
                self.began_again()
                assert trouble == "ls.half" or self.has_made() and not self.new_recipe, (trouble, self.log[-8:])
        elif touched and self.d.base and self.d.trouble:
            assert self.d.trouble["key"] == "ls.why.changed" and not excel
            self.ask(do="drop_draft")
        self.stale_ = False

    def began_again(self):
        """Its lines are in the file now: what there is of each is what the file has."""
        self.taken, names, stale = {}, self.names, self.stale_
        self.began()
        self.stale_ = stale
        self.called = {**names, **self.called}       # (what was typed stays with the draft, also where the line's way has no use for it)

    def entries(self):
        self.t.switches._seen = ("never",)
        return {n: {**e, "off": e["off"]} for n, e in self.t.switches._now().items() if e["off"] or e["all"]}

    @staticmethod
    def same(some, after):
        of = lambda r: (r["source"], r["mode"], r.get("output") or "" if r["mode"] == 2 else "", bool(r.get("keep_folders")), r.get("subfolder") or "", r.get("folder") or "" if r["mode"] in (6, 7) else "", sorted(r.get("exclude") or []))
        return [of(r) for r in some] == [of(r) for r in after]


@pytest.mark.parametrize("block", range(10))
def test_random_presses_against_the_table(block, monkeypatch, tmp_path):
    """Some thousand presses: each time the page, the file, Sync and what a run makes say what the table says (P1, P2)."""
    done = 0
    one = os.environ.get("JXLGUI_SEED")
    for seed in [int(one)] if one else range(block * 1000, block * 1000 + int(os.environ.get("JXLGUI_SERIES", 30))):
        with monkeypatch.context() as m:
            p = Player(seed, m, tmp_path)
            try:
                for _ in range(40):
                    p.press()
                    done += 1
            except BaseException:
                print("seed", seed, "\n  ".join(["", *p.log]))
                raise
            finally:
                p.L.shelf.free()
    print(done, "presses")


@pytest.mark.parametrize("at", range(9))
def test_the_window_dies_at_every_instant_of_a_save(at, monkeypatch, tmp_path):
    """A was off with way 3, somebody gave it way 8 in Excel, so it is on; here it gets way 3 again. B is off and gets
    way 8. Whenever the window dies, in Sync A is on and B is off, before the next window comes and after."""
    p = Player(1, monkeypatch, tmp_path)
    a, b = r"P:\one\A", r"P:\one\B"
    line = lambda s, m: {"source": s, "mode": m, "output": "", "keep_folders": False, "subfolder": "", "folder": "", "exclude": [], "other": {}}
    p.w.presets = {"HIS": {"rows": [line(a, 3), line(b, 3)], "recipe": {"distance": 0.1, "effort": 7}, "ours": False, "menu": 0, "notes": 0, "file": "HIS"}}
    p.t.read()
    p.t.turn("HIS", a, False), p.t.turn("HIS", b, False)
    p.w.presets["HIS"]["rows"][0]["mode"] = 8
    p.t.read()
    assert p.t.off("HIS") == {b}
    p.ask(do="open", name="HIS")
    p.ask(do="change", yes=True)
    for x, n in zip(list(p.d.lines), (3, 8)):
        p.ask(do="way", ids=[x.id], n=n)
    p.w.steps, p.w.dies = 0, at
    try:
        lists.call_lists(p.app, {"do": "save", "sign": p.L.public()["draft"]["sign"], "look": False})
    except Dead:
        pass
    p.L.shelf.free()
    p.window()
    wrote = p.w.presets["HIS"]["rows"][0]["mode"] == 3
    assert p.t.off("HIS") == {b}
    p.ask()
    assert p.t.off("HIS") == {b} and bool(p.L.saved) == wrote and bool(p.d) != wrote
    if p.d:
        p.ask(do="save", sign=p.L.public()["draft"]["sign"], look=False)
    p.t.read()
    assert p.w.presets["HIS"]["rows"][0]["mode"] == 3 and p.t.off("HIS") == {b} and len(p.entries()["HIS"]["off"]) == 1


# --- the rows of the table with jxl-photo's own command --------------------------------------------------------

def dies(k):
    """The window's end without a word: what is on the disk stays as it is at this instant."""
    L = k.app.lists
    L._shelve = lambda *a: None
    L.over = True
    L.shelf.free()
    L.planner.close(), L.judge.close()
    k.app, old = None, k.app
    k.begin()
    k.app.today.use(str(k.own), read=False)
    k.app.today.read()
    return old


def switch(k, name, folder, on):
    p = k.app.today.by_name(name)
    k.app.today.switch([(name, [next(key for key, r in zip(k.app.today.keys_of(p), p["rows"]) if Path(r["src"]).name == folder)], on)])


def save(k):
    """A save that may fail; what the list's own trouble is then."""
    k.ask(do="save", sign=k.settled()["sign"], look=False)
    until(lambda: not k.s["doing"], 60)
    return k.s["saved"] or (k.d["trouble"] or {}).get("key")


def outs(k):
    return {x["name"]: str(Path(k.row(x)["out"]).relative_to(k.lib)) for x in k.d["lines"] if x["way"]["n"] is None}


@pytest.fixture
def three(kit):  # noqa: F811
    kit.photos("A/1.tif", "B/2.tif", "C/3.tif", "D/4.tif").add("A", "B", "C")
    kit.name = kit.save()["name"]
    kit.app.today.use(str(kit.own), read=False)
    kit.app.today.read()
    return kit


def fill(folder, *names):
    """Results that say nothing of whose they are."""
    for n in names or ("DSC_1.jxl",):
        f = Path(folder) / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"")


@pytest.fixture
def place(kit):  # noqa: F811
    """Folders of photos that are all called TIFF, and one common place for what is made of them."""
    kit.photos("2023/TIFF/DSC_1.tif", "2024/TIFF/DSC_1.tif", "2024/TIFF/DSC_9.tif", "2022/Web/w.tif")
    kit.T = kit.lib / "T"
    kit.T.mkdir()

    def at(*names, task=None):
        """These lines, and their new folders at the common place."""
        if task:
            kit.ask(do="task", task=task)
        kit.add(*names)
        kit.picks.append(kit.T)
        kit.ask(do="to", ids=[x["id"] for x in kit.d["lines"]])
        kit.settled()
        return {Path(x["at"]).name: Path(kit.row(x)["out"]).name for x in kit.d["lines"]}
    kit.common = at
    return kit


FULL, OTHER = "TIFF - JXL masters", "TIFF (2024) - JXL masters"


@pytest.mark.parametrize("how", ["another list", "a list that was never run", "a forgotten list", "a list deleted in the menu", "taken out", "goes another way now", "from another computer", "a flat folder"])
def test_nobody_gets_a_folder_that_somebody_has_used(place, how):
    """2023\\TIFF has filled T\\TIFF - JXL masters. Then 2024\\TIFF comes, to the same place."""
    k = place
    if how == "from another computer":
        fill(k.T / FULL)
    else:
        assert k.common("2023/TIFF", "2022/Web") == {"2023": FULL, "2022": "Web - JXL masters"}
        if how == "a flat folder":
            k.picks.append(k.T / FULL)
            k.ask(do="flat", ids=[k.line("Web")["id"]])
            k.ask(do="out", ids=[k.line("TIFF")["id"]])
            k.settled()
        name = k.save()["name"]
        if how != "a list that was never run":
            fill(k.T / FULL)
        if "forgotten" in how:
            k.ask(do="forget", name=name)
        if "menu" in how:
            k.write({"presets": {}})
            k.app.today.read()
    if how in ("taken out", "goes another way now", "a flat folder"):
        k.ask(do="open", name=name)
        if how == "taken out":
            k.ask(do="out", ids=[k.line("TIFF")["id"]])
        if "way" in how:
            k.way("TIFF", 3)
        k.picks.append([k.lib / "2024/TIFF"])
        k.ask(do="pick")
        x = next(x for x in k.d["lines"] if x["at"].endswith("2024"))
        k.picks.append(k.T)
        k.ask(do="to", ids=[x["id"]])
    else:
        k.ask(do="new")
        k.common("2024/TIFF")
    k.settled()
    x = next(x for x in k.d["lines"] if x["at"].endswith("2024"))
    r = k.row(x)
    assert (Path(r["out"]).name, r["mixed"], r["there"], r["named"]) == (OTHER, FULL, 0, 0) and sum(t["new"] for t in r["tree"]) == 2
    assert k.save()


def test_a_folder_with_no_file_of_ours_is_free(place):
    k = place
    fill(k.T / FULL, ".DS_Store", "._DSC_1", "desktop.ini", "sub/Thumbs.db", ".dropbox")
    assert k.common("2024/TIFF") == {"2024": FULL}
    fill(k.T / FULL, "sub/checksums.md5")                                                  # but this one the scripts write
    k.ask(do="again", ids=[])
    k.settled()
    assert Path(k.row(k.d["lines"][0])["out"]).name == OTHER


def test_one_folder_under_two_names(place):
    """Another list writes to it through a junction: it is the same folder."""
    k = place
    import _winapi
    _winapi.CreateJunction(str(k.T), str(k.lib / "J"))
    Mine(k, "HERS", text=f"{HEAD},KeepFolders\n{k.lib}\\2023\\TIFF,{k.lib}\\J\\{FULL},2,tiff2jxl,yes\n")
    assert k.common("2024/TIFF") == {"2024": OTHER}
    os.rmdir(k.lib / "J")


def test_the_drive_of_the_new_folder_is_not_here(place, monkeypatch):
    """Nothing is named, nothing gives way, and nothing is saved, until it is back."""
    k, ask, gone = place, place.app.lists.planner.ask, [1]
    fill(k.T / FULL)

    def away(folder, op, **q):
        r, new = ask(folder, op=op, **q)
        for f, x in zip(q.get("folders", ()), r.get("rooms", ())):
            x["s"] = "away" if gone and Path(f).parent == k.T else x["s"]
        return r, new
    monkeypatch.setattr(k.app.lists.planner, "ask", away)
    k.add("2024/TIFF", "2022/Web")
    k.picks.append(k.T)
    k.ask(do="to", ids=[k.line("TIFF")["id"]])
    until(lambda: k.line("TIFF").get("why"))
    x, r = k.line("TIFF"), k.row(k.line("TIFF"))
    assert x["why"] == [{"k": "no_drive", "a": k.T.drive}] and (r["refused"], r["out"], r["tree"]) == ("away", "", []) and not k.d["ready"] and "why" not in k.line("Web")
    gone.clear()
    k.ask(do="again", ids=[x["id"]])
    d = k.settled()
    assert d["ready"] and Path(k.row(k.line("TIFF"))["out"]).name == OTHER


def test_the_drive_is_asked(kit):  # noqa: F811
    from gui import rows as planner_
    here = SimpleNamespace(w=SimpleNamespace(_place=real_place), quick=SimpleNamespace(norm=lines.norm), _answers=lambda drive: drive != "Y:\\")
    free = next(c for c in "QRSTUVWX" if not os.path.exists(f"{c}:\\"))
    fill(kit.lib / "a", "x/1.JXL")
    fill(kit.lib / "b", "notes.txt")
    r = planner_.Rows.room(here, {"folders": [f"{free}:\\T\\A - JXL masters", "Y:\\A", str(kit.lib / "a"), str(kit.lib / "b"), str(kit.lib / "c")]})
    assert [x["s"] for x in r["rooms"]] == ["away", "away", "full", "free", "free"]


def test_something_changed_between_the_look_and_the_press(place):
    k = place
    k.common("2024/TIFF")
    fill(k.T / FULL)                                                                       # (from another window, or another computer)
    k.ask(do="save", sign=k.d["sign"], look=False)
    until(lambda: not k.s["doing"], 60)
    assert k.s["trouble"]["key"] == "make.why.other" and not k.s["saved"] and not k.presets
    assert k.settled()["ready"] and Path(k.row(k.d["lines"][0])["out"]).name == OTHER
    assert k.save() and not k.s["trouble"]


def go_name(k):
    """Saved and looked at."""
    name = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 300)
    return name


def go(k):
    """And run."""
    name = go_name(k)
    assert k.run(name)["word"] == "good"
    return name


def test_what_was_made_of_these_photos_is_carried_on(real):  # noqa: F811
    """Three folders called TIFF, with photos of one name, and one place. A folder that was forgotten and put in again finds
    its own JXLs by their marks, and so do its copies; the other one never gets them. What a run makes is what was said."""
    k, T = real, real.lib / "T"
    T.mkdir()
    for n, f in enumerate(("2023/TIFF/DSC_1.tif", "2023/TIFF/in/DSC_2.tif", "2024/TIFF/DSC_1.tif", "2024/TIFF/DSC_9.tif")):
        tif(k.lib / f, 60 + 9 * n)
        os.utime(k.lib / f, (time.time() - 86400,) * 2)

    def begin(folder, task="archive_tiff", **opts):
        k.ask(do="drop_draft"), k.ask(do="new")
        k.ask(do="task", task=task)
        k.ask(do="set", opts={"e": 1, **opts})
        k.picks.append([folder])
        k.ask(do="pick")
        k.picks.append(T)
        k.ask(do="to", ids=[k.d["lines"][0]["id"]])
        k.settled()
        r = k.row(k.d["lines"][0])
        return Path(r["out"]).name, r["there"], r["named"], sum(t["new"] for t in r["tree"])
    assert begin(k.lib / "2023/TIFF") == (FULL, 0, 0, 2)
    k.ask(do="forget", name=go(k))
    was = {f: (f.read_bytes(), f.stat().st_mtime_ns) for f in (T / FULL).rglob("*.jxl")}
    assert len(was) == 2
    assert begin(k.lib / "2024/TIFF") == (OTHER, 0, 0, 2)
    go(k)
    assert sorted(f.name for f in (T / OTHER).iterdir()) == ["DSC_1.jxl", "DSC_9.jxl"]
    assert begin(k.lib / "2023/TIFF") == (FULL, 2, 0, 0)                                   # its own, proven by each file
    assert begin(k.lib / "2023/TIFF", d=0.05) == ("TIFF (2023) - JXL masters", 0, 0, 2)    # but not at another distance: two never lie in one folder
    k.ask(do="drop_draft")
    for f, (b, t) in was.items():
        assert (f.read_bytes(), f.stat().st_mtime_ns) == (b, t)
    # A copy names nobody: it is never called a photo's own, and whoever comes later gets another folder.
    assert begin(T / FULL, "derive_jxl", long=0) == ("TIFF - sRGB copies", 0, 0, 2)
    name = go(k)
    k.ask(do="open", name=name)
    until(lambda: not k.row(k.d["lines"][0])["waiting"])
    r = k.row(k.d["lines"][0])
    assert (r["there"], r["stands"], r["named"], sum(t["new"] for t in r["tree"])) == (2, True, 0, 0)      # (as many as lie there, and not a word of whose)
    k.ask(do="forget", name=name)
    assert begin(T / FULL, "derive_jxl", long=0) == ("TIFF - JXL masters - sRGB copies", 0, 0, 2)
    # The source got another name: nobody can say any more whose these are, and they are never called its own.
    os.rename(k.lib / "2023", k.lib / "2023 Kyoto")
    assert begin(k.lib / "2023 Kyoto/TIFF") == ("TIFF (2023 Kyoto) - JXL masters", 0, 0, 2)
    k.picks.append(T / FULL)
    k.ask(do="flat", ids=[k.d["lines"][0]["id"]])
    k.settled()
    r = k.row(k.d["lines"][0])
    assert (r["there"], r["named"], r["others"]) == (0, 1, False)                          # (DSC_2 lies in a folder below, and "all in one folder" has none)


def said(k, name=""):
    """What the page says of each line of a list (or of the one that is being made): there, does it stand, named, older, new."""
    if name:
        k.ask(do="open", name=name)
    k.settled()
    out = {}
    for x in k.d["lines"]:
        until(lambda x=x: not k.row(x)["waiting"], 60)
        r = k.row(x)
        out[Path(r["src"]).name] = r["there"], r["stands"], r["named"], r["older"], sum(t["new"] for t in r["tree"])
    return out


def flat_into(k, task, src, to):
    """A new list, whose line is pointed at this very folder."""
    k.ask(do="drop_draft"), k.ask(do="new"), k.ask(do="task", task=task)
    k.picks.append([src])
    k.ask(do="pick")
    k.picks.append(to)
    k.ask(do="flat", ids=[k.d["lines"][0]["id"]])


def test_a_list_of_copies_that_ran_raises_no_doubt(real):  # noqa: F811
    """Made here, run, opened again: "2 are there already". A newcomer who finds them there, and one that was taken at another moment, are another matter."""
    k = real
    for n, (f, year) in enumerate((("A/1.tif", 2023), ("A/2.tif", 2023), ("B/1.tif", 2024), ("B/2.tif", 2024))):
        t = tif(k.tmp / "one.tif", 60 + 9 * n)
        subprocess.run([shutil.which("exiftool"), "-q", "-overwrite_original", f"-DateTimeOriginal={year}:05:01 10:00:0{n}", str(t)], check=True, stdin=subprocess.DEVNULL)
        (k.lib / f).parent.mkdir(exist_ok=True)
        os.replace(t, k.lib / f)
        os.utime(k.lib / f, (time.time() - 86400,) * 2)
    k.ask(do="set", opts={"e": 1})
    k.add("A", "B")
    masters = go(k)
    assert said(k, masters) == dict.fromkeys(("A", "B"), (2, True, 0, 0, 0))
    k.ask(do="copies", name=masters)
    k.ask(do="task", task="export_jpeg")
    copies, M, C = go(k), k.lib / "A - JXL masters", k.lib / "A - JPEG copies"
    assert said(k, copies) == dict.fromkeys(("A - JXL masters", "B - JXL masters"), (2, True, 0, 0, 0))
    k.ask(do="like")
    assert said(k)[M.name] == (2, True, 0, 0, 0)                                           # another list of them, with the same choices: nothing speaks against it either
    flat_into(k, "export_jpeg", M, C)
    assert said(k)[M.name] == (0, False, 2, 0, 0)
    # A master is made again: its copy is old, whoever it says it is, and the run makes it anew, as the page has counted.
    os.utime(M / "1.jxl", (time.time() + 5,) * 2)
    assert said(k)[M.name] != (0, False, 1, 1, 1)                                          # (it was looked at before)
    k.ask(do="again", ids=[k.d["lines"][0]["id"]])
    assert said(k)[M.name] == (0, False, 1, 1, 1)
    k.ask(do="drop_draft")
    assert said(k, copies)[M.name] == (1, True, 0, 1, 1) and k.look(copies)[0]["over"] == 1
    k.run(copies)
    assert k.app.today.public()["results"][copies]["total"]["over"] == 1
    # The copy of another photo lies in the place of 2.jpg: it says another capture time, and the run leaves it alone.
    shutil.copyfile(k.lib / "B - JPEG copies" / "2.jpg", C / "2.jpg")
    os.utime(C / "2.jpg", (time.time() + 60,) * 2)
    b = (C / "2.jpg").read_bytes()
    assert said(k, copies)[M.name] == (1, True, 1, 0, 0)
    k.look(copies), k.run(copies)
    t = k.app.today.public()["results"][copies]["total"]
    assert (t["todo"], t["over"]) == (0, 0) and (C / "2.jpg").read_bytes() == b, t


def test_a_list_of_packed_jpegs_that_ran_raises_no_doubt(real):  # noqa: F811
    from test_gui_make import jpg
    k = real
    for i in (1, 2):
        os.utime(jpg(k.lib / "J" / f"{i}.jpg", i), (time.time() - 86400,) * 2)
    k.ask(do="task", task="archive_jpeg")
    k.add("J")
    name = go(k)
    assert said(k, name) == {"J": (2, True, 0, 0, 0)}
    packed = k.lib / "J - JPEGs as JXL" / "1.jxl"
    b = packed.read_bytes()
    jpg(k.lib / "J" / "1.jpg", 9)
    os.utime(k.lib / "J" / "1.jpg", (time.time() + 5,) * 2)
    assert said(k, name) == {"J": (2, True, 0, 0, 0)}
    k.look(name), k.run(name)
    assert packed.read_bytes() == b, k.app.today.public()["results"][name]["total"]        # (an archive of a JPEG is never made again: the run names it)
    flat_into(k, "archive_jpeg", k.lib / "J", k.lib / "J - JPEGs as JXL")
    assert said(k) == {"J": (0, False, 2, 0, 0)}


def test_what_a_result_says_of_itself(real):  # noqa: F811
    """The words of the probe, for files as jxl-photo makes them."""
    k = real
    tif(k.lib / "A/1.tif", 60), tif(k.lib / "B/1.tif", 90)
    k.ask(do="set", opts={"e": 1})
    k.add("A", "B")
    go(k)
    a, b, A = str(k.lib / "A/1.tif"), str(k.lib / "B/1.tif"), str(k.lib / "A - JXL masters/1.jxl")
    r = subprocess.run([sys.executable, str(k.own / "jxl_tiff_decoder.py"), str(k.lib / "A - JXL masters"), str(k.lib / "back"), "--mode", "2"], capture_output=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout[-400:]
    back = str(k.lib / "back/1.tif")
    fill(k.lib, "none.jxl")
    pairs = [(A, a), (A, b), (back, A), (back, str(k.lib / "B - JXL masters/1.jxl")), (a, A), (str(k.lib / "none.jxl"), a)]
    assert whose.says(pairs) == ["own", "other", "own", "other", "", ""]


def tree_of(k, name):
    """(there, new, named) of a line, as the page has it once all is counted."""
    until(lambda: not k.row(k.line(name))["waiting"], 60)
    r = k.row(k.line(name))
    return r["there"], sum(t["new"] for t in r["tree"]), r["named"]


def test_after_a_run_the_open_list_is_looked_at_again(real):  # noqa: F811
    """It stays open while Sync runs it, with something that is not saved yet: no press, and it says what is there now."""
    k = real
    for n, f in enumerate(("2024/1.tif", "2024/2.tif", "2025/1.tif", "2026/1.tif")):
        tif(k.lib / f, 60 + 9 * n)
        os.utime(k.lib / f, (time.time() - 86400,) * 2)
    k.ask(do="set", opts={"e": 1})
    k.add("2024", "2025")
    name = go_name(k)
    k.ask(do="open", name=name)
    assert tree_of(k, "2024") == (0, 2, 0)
    k.add("2026")
    k.ask(do="more", id=k.line("2024")["id"], leave=["raw"])
    was, seen = [(x["name"], x["way"]) for x in k.settled()["lines"]], k.d["seen"]
    k.look(name)
    time.sleep(2.5)
    assert k.d["seen"] == seen                                                             # a look writes nothing
    assert k.run(name)["word"] == "good"
    until(lambda: k.d["seen"] > seen, 20)
    d = k.settled()
    assert tree_of(k, "2024") == (2, 0, 0) and tree_of(k, "2025") == (1, 0, 0) and tree_of(k, "2026") == (0, 1, 0)
    assert [(x["name"], x["way"]) for x in d["lines"]] == was and d["dirty"] and d["ready"] and d["locked"] and k.row(k.line("2024"))["leave"] == ["raw"]


def test_after_a_conversion_and_what_it_leaves_keeps_its_distance(real):  # noqa: F811
    """Convert puts masters into the photos' own folders while a list is open here; then its folder is kept up to date: the distance stays."""
    k, a = real, real.app
    tif(k.lib / "2024/1.tif", 60)
    os.utime(k.lib / "2024/1.tif", (time.time() - 86400,) * 2)
    k.add("2024")
    k.way("2024", 3)
    assert tree_of(k, "2024") == (0, 1, 0)
    a.open_paths([str(k.lib / "2024")])
    until(lambda: a.col.done, 60)
    a.call("run", {"task": "masters", "opts": {"d": 0.1, "e": 1}, "kinds": ["tiff"], "way": {"n": 3, "sub": ""}})
    until(lambda: not a.run.busy, 300)
    until(lambda: k.d["seen"] and tree_of(k, "2024")[1] == 0, 20)
    assert sum(tree_of(k, "2024")) == 1                                                    # (its own by the mark, or one of its name: never a new one)
    k.ask(do="drop_draft")
    k.ask(do="from_run")
    until(lambda: k.settled()["locked"], 20)
    with pytest.raises(calls.Problem, match="ls.fixed"):
        k.ask(do="set", opts={"d": 0.5})
    k.ask(do="set", opts={"e": 7})
    assert k.d["opts"] == {"d": 0.1, "e": 7}
    # Also after the window was closed, and in another way.
    k.settled()
    k.app.lists._shelve()
    dies(k)
    k.ask()
    k.way("2024", None)
    until(lambda: k.settled()["locked"], 20)


@pytest.mark.parametrize("way", [{"n": 3, "sub": ""}, {"n": 8, "sub": ""}, {"n": 7, "sub": "T"}])
def test_the_distance_of_a_conversion_in_the_photos_own_folders(kit, way):  # noqa: F811
    k = kit.photos("A/_EXPORT/T/1.tif", "A/2.tif")
    k.app.run = SimpleNamespace(busy=False, outputs={1: "x"}, plan=SimpleNamespace(way=way, task="masters", opts={"d": 0.05, "e": 7}, whole=True, made=None, items=[SimpleNamespace(id=1, kind="tiff")], source=str(k.lib / "A"), out=str(k.lib / "A - x")))
    k.ask(do="from_run")
    until(lambda: k.settled()["locked"] is False, 20)                                      # (its files are gone again: then nothing holds it)
    fill(k.lib / "A" / {3: "_EXPORT/T/JXL_16bits", 8: "_EXPORT/T", 7: "_EXPORT/16B_JXL"}[way["n"]], "1.jxl")
    k.ask(do="again", ids=[k.d["lines"][0]["id"]])
    until(lambda: k.settled()["locked"], 20)
    with pytest.raises(calls.Problem, match="ls.fixed"):
        k.ask(do="set", opts={"d": 0.5})
    k.app.run = None


def test_never_while_somebody_runs(three, monkeypatch):
    """What another window has made is seen when it has ended; a word on a save that failed, and the way back, stay."""
    k = three
    L, t = k.app.lists, k.app.today
    k.ask(do="open", name=k.name)
    k.way("A", 3)
    k.ask(do="all", id=k.line("A")["id"])
    k.settled()
    assert tree_of(k, "B") == (0, 1, 0) and k.settled()["undo"]
    ask = L.judge.ask
    monkeypatch.setattr(L.judge, "ask", lambda folder, q, *a: {"done": False, "why": "held", "error": "x"} if q["do"] == "save" else ask(folder, q, *a))
    assert save(k) == "ls.why.held"
    # Another window begins to run, and this one sees it.
    lock = routine.Lock()
    assert lock.take(0)
    try:
        routine.write_notes({"state": "running", "dry": False, "steps": [], "i": 0, "beat": time.time(), "folder": str(k.own)})
        t._look_around()
        assert t.other is not None
        fill(k.lib / "B" / "JXL_16bits", "2.jxl")
        L.run_over()                                                                       # (another one has just ended)
        time.sleep(3)
        assert k.d["seen"] == 0 and k.row(k.line("B"))["there"] == 0
        routine.write_notes({"state": "over", "folder": str(k.own)})
    finally:
        lock.free()
    t._look_around()
    until(lambda: k.d["seen"] == 1, 20)
    d = k.settled()
    assert k.row(k.line("B"))["named"] == 1 and (d["trouble"] or {}).get("key") == "ls.why.held" and d["undo"] and d["dirty"] and d["ready"]


def test_a_run_that_fills_the_folder_a_line_would_get(place):
    """The line gives way by itself, and the check is asked for the name it has now."""
    k = place
    k.common("2024/TIFF")
    assert Path(k.row(k.d["lines"][0])["out"]).name == FULL
    fill(k.T / FULL)
    k.app.lists.run_over()
    until(lambda: k.d["seen"] == 1, 20)
    d = k.settled()
    assert Path(k.row(d["lines"][0])["out"]).name == OTHER and d["ready"]
    assert k.save() and [Path(r[1]).name for r in rows(k.presets[k.s["saved"]["name"]]["last_manifest_path"])[1:]] == [OTHER]


@pytest.mark.parametrize("first,then,same", [((8, ""), (0, ""), True), ((0, ""), (8, ""), True), ((None, ""), "its folder", True), ((6, ""), "the name", True), ((3, ""), (1, ""), False), ((4, ""), (5, ""), False), ((3, ""), (8, ""), False)])
def test_another_list_and_the_very_same_files(kit, first, then, same):  # noqa: F811
    """At another distance: two lists never make one file, whatever their ways are called."""
    k = kit.photos("A/_EXPORT/T/1.tif" if first[0] == 6 else "A/1.tif", "B/2.tif")
    k.add("A", "B")
    k.way("A", *first)
    name = k.save()["name"]
    own = k.lib / "A - JXL masters"
    k.ask(do="open", name=name)
    k.ask(do="like")
    x = k.line("A")
    if then == "its folder":
        k.picks.append(own)
        k.ask(do="flat", ids=[x["id"]])
    elif then == "the name":
        k.ask(do="more", id=x["id"], folder="16B_JXL")
    else:
        k.way("A", *then)
    assert k.settled()["ready"] and "why" not in k.line("A")                               # the same recipe: they make the very same
    k.ask(do="set", opts={"d": 0.5})
    d = k.settled()
    assert (k.line("A").get("why") == [{"k": "crowded", "a": name}], d["ready"]) == (same, not same)
    k.way("A", None)
    assert k.settled()["ready"] and Path(k.row(k.line("A"))["out"]).name == "A - JXL copies 0.5"


def test_a_folder_that_is_not_here_and_the_same_files(kit):  # noqa: F811
    k = kit.photos("A/1.tif", "B/2.tif")
    k.add("A", "B")
    k.way("A", 8)
    name = k.save()["name"]
    shutil.rmtree(k.lib / "A")
    k.ask(do="open", name=name)
    k.ask(do="like")
    k.way("A", 0)
    k.ask(do="set", opts={"d": 0.5})
    assert not k.settled()["ready"] and k.line("A")["why"][0]["k"] == "crowded"


def test_a_list_of_a_deleted_preset_keeps_its_distance(kit):  # noqa: F811
    """Its lines have filled the photos' own folders: that is not forgotten with the preset."""
    k = kit.photos("A/1.tif", "B/2.tif")
    k.add("A", "B")
    k.way("A", 3), k.way("B", 3)
    name = k.save()["name"]
    fill(k.lib / "A" / "JXL_16bits", "1.jxl")
    k.ask(do="open", name=name)
    k.way("B", 8)
    k.write({"presets": {}})
    k.app.today.read()
    k.ask(do="again", ids=[])
    until(lambda: (k.settled()["trouble"] or {}).get("key") == "ls.why.no_preset")
    k.ask(do="fresh")
    until(lambda: k.settled()["locked"], 20)
    with pytest.raises(calls.Problem, match="ls.fixed"):
        k.ask(do="set", opts={"d": 0.5})
    assert not k.row(k.line("A"))["stands"] and tree_of(k, "A") == (0, 0, 1)               # (what is said of the files is as before)


def test_a_rule_that_leaves_copies_out_is_counted(real):  # noqa: F811
    """Copies in the whole size of masters that lost something before: the rules of the script leave them out, and the page says how many.
    Smaller ones are made, all of them. Said and made are one number."""
    k, M = real, real.lib / "M"
    M.mkdir()
    for name, d in (("a", 0.1), ("b", 1.0)):         # (b has the distance of the copies already)
        src = k.tmp / f"in{name}"
        src.mkdir()
        tif(src / f"{name}.tif", 60 if name == "a" else 90, size=(400, 300))
        r = subprocess.run([sys.executable, str(k.own / "jxl_tiff_encoder.py"), str(src), str(M), "--mode", "2", "--distance", str(d), "--effort", "1"], capture_output=True, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, r.stdout[-500:]
    for long, says, made_ in ((0, (1, [("rule", 1)]), ["a.jxl"]), (320, (2, []), ["a.jxl", "b.jxl"])):
        k.ask(do="new")
        k.ask(do="task", task="derive_jxl")
        k.ask(do="set", opts={"d": 1.0, "e": 1, "long": long, "sharpen": "none"})
        k.add("M")
        r = k.row(k.line("M"))
        assert (sum(t["new"] for t in r["tree"]), [(x["why"], x["n"]) for x in r["left"]]) == says
        name = go_name(k)
        k.run(name)
        assert sorted(f.name for f in Path(r["out"]).glob("*.jxl")) == made_
    # The same when another list of them, in the whole size, is made from the one of smaller copies: the rules hold again.
    k.ask(do="open", name=name)
    k.ask(do="like")
    k.ask(do="set", opts={"long": 0})
    until(lambda: k.settled() and not k.row(k.line("M"))["waiting"])
    r = k.row(k.line("M"))
    assert (sum(t["new"] for t in r["tree"]), [(x["why"], x["n"]) for x in r["left"]]) == (1, [("rule", 1)])
    k.run(go_name(k))
    assert sorted(f.name for f in Path(r["out"]).glob("*.jxl")) == ["a.jxl"]


@pytest.mark.parametrize("how", ["ours", "a person's folder with a name of its own", "another folder in this way"])
def test_a_folder_that_joins_gets_a_folder_of_its_own(kit, how):  # noqa: F811
    k = kit.photos("P/2026/a.tif", "Q/2026/b.tif", "P/2027/c.tif")
    if how.startswith("ours"):
        k.add("P/2026")
        name = k.save()["name"]
        k.ask(do="open", name=name)
        k.add("Q/2026", "P/2027")
        assert outs(k) == {"2026": "Q\\2026 - JXL masters", "2027": "P\\2027 - JXL masters"} and k.row(k.d["lines"][0])["out"].endswith("P\\2026 - JXL masters")
        k.save()
        assert len({r[1] for r in rows(k.presets[name]["last_manifest_path"])[1:]}) == 3
        return
    m = Mine(k, text=f"{HEAD},KeepFolders\n{k.lib}\\P\\2026,{k.lib}\\Copies\\Masters 2026,2,tiff2jxl,yes\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.picks.append([k.lib / "P" / "2027"])
    k.ask(do="pick") if how.startswith("a person") else k.ask(do="another", id=k.d["lines"][0]["id"])
    k.settled()
    assert outs(k) == {"2026": "Copies\\Masters 2026", "2027": "Copies\\2027 - JXL masters"}
    k.save()
    assert [r[1] for r in rows(m.file)[1:]] == [f"{k.lib}\\Copies\\Masters 2026", f"{k.lib}\\Copies\\2027 - JXL masters"]


def test_the_folder_a_conversion_has_filled_stays_its_own(kit):  # noqa: F811
    k = kit.photos("2024/a.jxl", "2025/b.jxl")
    items = [SimpleNamespace(id=1, kind="jxl")]
    k.app.run = SimpleNamespace(busy=False, outputs={1: "x"}, plan=SimpleNamespace(way=None, task="srgb", opts={"format": "jpeg", "quality": 90, "long": 0, "sharpen": "none"}, whole=True, made=None, items=items, source=str(k.lib / "2024"), out=str(k.lib / "2024 - sRGB copies")))
    k.ask(do="from_run")
    k.add("2025")
    assert outs(k) == {"2024": "2024 - sRGB copies", "2025": "2025 - JPEG copies"}
    k.ask(do="task", task="restore_tiff")                                                  # another kind of work: not into the folder of the copies
    k.settled()
    assert outs(k) == {"2024": "2024 - TIFFs", "2025": "2025 - TIFFs"}
    k.app.run = None


def test_an_old_line_keeps_its_folder_whoever_joins(kit):  # noqa: F811
    k = kit.photos("2024/a.jxl", "2024 - JXL masters/b.jxl")
    k.ask(do="task", task="derive_jxl")
    k.add("2024")
    name = k.save()["name"]
    k.ask(do="open", name=name)
    k.add("2024 - JXL masters")
    assert outs(k) == {"2024": "2024 - Smaller copies", "2024 - JXL masters": "2024 - JXL masters - Smaller copies"}
    k.save()
    assert [Path(r[1]).name for r in rows(k.presets[name]["last_manifest_path"])[1:]] == ["2024 - Smaller copies", "2024 - JXL masters - Smaller copies"]


def test_left_out_folders_go_with_a_new_way(kit):  # noqa: F811
    """What is taken away with the same press as the way does not stay in the file."""
    k = kit.photos("A/1.tif", "A/raw/2.tif")
    m = Mine(k, text=f"{HEAD},ExcludeFolders\n{k.lib}\\A,,3,tiff2jxl,raw\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.ask(do="more", id=k.line("A")["id"], leave=[])
    k.way("A", 8)
    assert k.line("A")["n"] == 2
    k.save()
    assert rows(m.file)[1][2] == "8" and "raw" not in m.now


def test_off_after_a_save_that_failed(three):
    k, t = three, three.app.today
    switch(k, k.name, "A", False)
    was = copy.deepcopy(t.entry(k.name)["off"])
    k.ask(do="open", name=k.name)
    k.way("A", 3)
    ask = k.app.lists.judge.ask
    k.app.lists.judge.ask = lambda folder, words, *a: {"done": False, "why": "held", "error": "x"} if words["do"] == "save" else ask(folder, words, *a)
    assert save(k) == "ls.why.held" and t.entry(k.name)["off"] == was                      # its own note is taken back
    k.app.lists.judge.ask = ask
    k.ask(do="drop_draft")
    switch(k, k.name, "A", True)
    k.ask(do="open", name=k.name)
    k.way("A", 3)
    k.save()
    assert off_now(k, k.name) == [] and not t.entry(k.name)["off"]


def test_on_stays_on_though_a_former_way_is_kept_as_off(kit):  # noqa: F811
    """In Excel A got another way, so Sync has it on. Here B is changed; then A goes back to the way it was off with."""
    k = kit.photos("A/1.tif", "B/2.tif")
    m = Mine(k, text=f"{HEAD}\n{k.lib}\\A,,3,tiff2jxl\n{k.lib}\\B,,3,tiff2jxl\n")
    switch(k, "MASTERS", "A", False)
    m.file.write_text(m.now.replace("\\A,,3", "\\A,,8"), "utf-8")
    k.app.today.read()
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    assert not any(x.get("off") for x in k.d["lines"])
    k.way("B", 8)
    k.save()
    assert off_now(k, "MASTERS") == []
    k.ask(do="open", name="MASTERS")
    k.way("A", 3)
    assert "off" not in k.line("A")
    k.save()
    assert off_now(k, "MASTERS") == []


def test_two_presets_that_run_one_file(kit):  # noqa: F811
    """The switches are each preset's own: a line that is off in the other one does not come on there."""
    k = kit.photos("A/1.tif", "B/2.tif")
    m = Mine(k, text=f"{HEAD}\n{k.lib}\\A,,3,tiff2jxl\n{k.lib}\\B,,3,tiff2jxl\n")
    k.write({"presets": {**k.presets, "TWIN": {**k.presets["MASTERS"], "last_distance": 0.2}}})
    k.app.today.read()
    switch(k, "TWIN", "A", False), switch(k, "MASTERS", "B", False)
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.way("A", 8), k.way("B", 8)
    k.save()
    assert (off_now(k, "TWIN"), off_now(k, "MASTERS")) == (["A"], ["B"]) and [r[2] for r in rows(m.file)[1:]] == ["8", "8"]


def test_put_in_again_it_is_what_sync_has_kept(three):
    k = three
    switch(k, k.name, "A", False)
    k.ask(do="open", name=k.name)
    k.ask(do="out", ids=[k.line("A")["id"]])
    k.add("A")                                                                             # in the same draft: the very line it was
    assert k.line("A")["off"] and not k.d["dirty"]
    k.ask(do="out", ids=[k.line("A")["id"]])
    k.save()
    k.ask(do="open", name=k.name)
    k.add("A", "D")
    assert k.line("A")["off"] and k.row(k.line("A"))["off"] and "off" not in k.line("D")
    k.way("A", 3)
    assert k.line("A")["off"]
    k.save()
    assert off_now(k, k.name) == ["A"] and len(k.app.today.entry(k.name)["off"]) == 1
    k.ask(do="open", name=k.name)
    assert k.line("A")["off"]


def again(k, name):
    """Sync reads the lists once more."""
    k.app.today.read(), k.app.today.settle()
    return off_now(k, name)


@pytest.mark.parametrize("when", ["the old lines go first", "the old lines go last", "both stay", "renamed while the tab is open", "taken out and saved long before", "as another list"])
@pytest.mark.parametrize("whose_", ["ours", "his"])
def test_off_goes_with_the_folder(kit, whose_, when):  # noqa: F811
    """Four lines are off. Same is put in again; Name gets another name, Place another place, and of Copy a copy is put in. The page
    and Sync ask one function: they say the same before the save, after it, after the next reading, and in the next window."""
    k = kit.photos(*[f"{n}/1.tif" for n in ("Same", "Name", "Place", "Copy", "On")])
    if whose_ == "ours":
        name = k.add("Same", "Name", "Place", "Copy", "On") and k.save()["name"]
    else:
        name = Mine(k, text=HEAD + "".join(f"\n{k.lib}\\{x},,3,tiff2jxl" for x in ("Same", "Name", "Place", "Copy", "On")) + "\n").name
    k.app.today.use(str(k.own), read=False)
    k.app.today.read()
    for n in ("Same", "Name", "Place", "Copy"):
        switch(k, name, n, False)

    def begin():
        k.ask(do="open", name=name)
        k.d["mode"] == "view" and k.ask(do="change", yes=True)

    def away():
        k.ask(do="out", ids=[x["id"] for x in k.d["lines"] if x["name"] != "On" and x["at"] == str(k.lib) and x["name"] not in ("Name Kyoto", "Copy 2")])
        k.settled()

    def explorer():
        os.rename(k.lib / "Name", k.lib / "Name Kyoto")
        (k.lib / "2024").mkdir()
        os.rename(k.lib / "Place", k.lib / "2024" / "Place")
        shutil.copytree(k.lib / "Copy", k.lib / "Copy 2")
    if when == "taken out and saved long before":
        begin(), away(), k.save(), explorer(), begin()
    elif when == "renamed while the tab is open":
        begin(), away(), explorer()
    else:
        explorer(), begin()
        when == "as another list" and k.ask(do="like")
        when in ("the old lines go first", "as another list") and away()
    if when in ("the old lines go last", "both stay"):
        k.add("Name Kyoto", "2024/Place", "Copy 2")
    if when == "the old lines go last":
        away()
    if when != "both stay":
        k.add("Same", "Name Kyoto", "2024/Place", "Copy 2")
    page = sorted(str(Path(x["at"], x["name"]).relative_to(k.lib)) for x in k.d["lines"] if x.get("off"))
    # (Both lines: that of the name that is no more is on, for its folder has the other name now. In another list only its own old lines are off.)
    assert page == {"both stay": ["2024\\Place", "Copy", "Name Kyoto", "Same"], "as another list": ["Same"]}.get(when, ["2024\\Place", "Name Kyoto", "Same"])
    k.settled()
    to = k.save()["name"]

    def sync():
        k.app.today.read(), k.app.today.settle()
        p = k.app.today.by_name(to)
        return sorted(str(Path(r["src"]).relative_to(k.lib)) for key, r in zip(k.app.today.keys_of(p), p["rows"]) if key in k.app.today.off_keys(p))
    assert sync() == page and sync() == page
    k.begin()
    k.app.today.use(str(k.own), read=False)
    assert sync() == page


def test_a_disk_and_its_clone():
    """A clone keeps the numbers of the first: they count only when the old folder is gone, or has another one now."""
    key = lambda p: lines.key({"src": p, "dst": "", "mode": 3, "marker": "_EXPORT", "from": "", "to": ""})
    old, new = r"P:\2024", r"R:\Fotos\2024"
    e = {"all": False, "known": None, "off": {key(old): {"src": old, "ids": ["1:7"], "was": "", "gone": ""}}}
    both = {key(new): new, key(r"P:\2025"): r"P:\2025"}
    for of_old, off in (("1:7", set()), (None, {key(new)}), ("1:9", {key(new)}), ("", {key(new)})):
        number = {old: of_old, new: "1:7", r"P:\2025": "1:8"}.get
        assert set(switches.will(e, both, number=number)) == off, of_old
        f = copy.deepcopy(e)
        assert set(switches.judge(switches.learn(f, both, True, False, number), both)) == off and e["off"][key(old)]["ids"] == ["1:7"]


@pytest.mark.parametrize("saved_as", ["the same name", "another name"])
def test_a_list_of_a_deleted_preset_begins_on(three, saved_as):
    k, t = three, three.app.today
    switch(k, k.name, "A", False)
    k.app.call("order", {"of": "lines", "name": k.name, "order": t.keys_of(t.by_name(k.name))[::-1]})
    k.ask(do="open", name=k.name)
    k.way("B", 3)
    assert k.line("A")["off"]
    k.write({"presets": {}})
    t.read()
    k.ask(do="again", ids=[])
    assert k.settled()["trouble"]["key"] == "ls.why.no_preset"                             # (which says that all will be on)
    k.ask(do="fresh")
    assert k.settled()["fresh"] == k.name and not any(x.get("off") for x in k.d["lines"])
    if saved_as == "another name":
        k.ask(do="name", name="NEW")
    k.app.lists._shelve()
    dies(k).close()                                                                        # also over the end of the window
    k.ask()
    assert k.settled()["fresh"] == k.name
    name = k.save()["name"]
    assert name == (k.name if saved_as == "the same name" else "NEW") and again(k, name) == [] == again(k, name)
    t = k.app.today
    assert not t.entry(k.name)["off"] and k.name not in t.by_hand["lines"]                 # nothing of the old one is left for whoever gets its name


def test_the_order_by_hand_goes_with_the_lines(three):
    k, t = three, three.app.today
    turn = lambda: [Path(t.by_name(k.name)["rows"][n - 1]["src"]).name for n in t.in_turn(t.by_name(k.name))]
    k.app.call("order", {"of": "lines", "name": k.name, "order": [t.keys_of(t.by_name(k.name))[i] for i in (2, 0, 1)]})
    assert turn() == ["C", "A", "B"]
    k.ask(do="open", name=k.name)
    k.way("A", 3), k.add("D")
    k.save()
    assert turn() == ["C", "A", "B", "D"] or turn() == ["C", "D", "A", "B"]                # (a new one comes after the one it stands behind in the file)
    k.ask(do="open", name=k.name)
    k.way("C", 8)
    k.save()
    assert [n for n in turn() if n != "D"] == ["C", "A", "B"]
    for do in (lambda: k.ask(do="out", ids=[k.line("A")["id"]]), lambda: k.add("A")):      # out and in again: a new line, and the others stand as before
        k.ask(do="open", name=k.name)
        do()
        k.save()
        assert [n for n in turn() if n not in "AD"] == ["C", "B"]
    k.ask(do="forget", name=k.name)
    assert k.name not in t.by_hand["lines"]
    k.ask(do="new")
    k.add("A", "B", "C")
    assert k.save()["name"] == k.name and turn() == ["A", "B", "C"]


def test_a_list_begun_while_a_run_goes_on_is_kept(kit):  # noqa: F811
    k = kit.photos("A/1.tif", "B/2.tif")
    k.app.today.busy = True
    k.ask(), k.ask(do="begin")
    k.add("A", "B")
    k.app.lists._shelve()
    dies(k).close()
    k.ask(do="begin")
    assert k.d["restored"] and [x["name"] for x in k.settled()["lines"]] == ["A", "B"]


def test_the_cells_that_go_and_the_one_nobody_knows(kit):  # noqa: F811
    """7 to 3: the marker and the folder of results go, and that is said by the number of lines; back to 7: they stay. A line with a cell
    that this page does not know keeps its way."""
    k = kit.photos("A/_FINAL/T/1.tif", "B/_FINAL/T/2.tif", "C/3.tif", "D/4.tif")
    m = Mine(k, text=f"{HEAD},ExportMarker,ExportSubfolder,ExportJxlFolder\n{k.lib}\\A,,7,tiff2jxl,_FINAL,T,Hers\n{k.lib}\\B,,7,tiff2jxl,_FINAL,T,\n{k.lib}\\C,,3,tiff2jxl\n{k.lib}\\D,{k.lib}\\x,0,tiff2jxl\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    until(lambda: not k.row(k.line("A"))["waiting"])
    assert k.d["loses"] == {} and k.row(k.line("A"))["kept"] == ["ExportMarker"]
    k.way("A", 6)
    assert k.d["loses"] == {} and k.row(k.line("A"))["kept"] == ["ExportMarker"]
    k.ask(do="all", id=k.line("C")["id"])
    k.settled()
    assert k.d["loses"] == {"ExportJxlFolder": 1, "ExportMarker": 2} and k.row(k.line("A"))["kept"] == [] == k.line("A").get("kept", [])
    assert (k.d["undo"]["held_n"], k.d["undo"]["held"], k.line("D")["way"]["n"]) == (1, ["D"], 0) and k.row(k.line("D"))["cells"] == ["Destination"]
    with pytest.raises(calls.Problem, match="ls.why.cells"):
        k.way("D", 3)
    k.save()
    # What the page has a word for is never an unknown cell, also where it says nothing: "leave out: -".
    k.write({"presets": {}})
    Mine(k, "MORE", text=f"{HEAD},ExcludeFolders,KeepFolders,ExportSubfolder\n{k.lib}\\A,,3,tiff2jxl,-\n{k.lib}\\B,{k.lib}\\y,2,tiff2jxl,,no\n{k.lib}\\C,,7,tiff2jxl,,,T\n")
    k.ask(do="open", name="MORE")
    k.ask(do="change", yes=True)
    for n in "ABC":
        k.way(n, 8)
    assert k.d["loses"] == {"KeepFolders": 1}
    k.save()
    now = {Path(r[0]).name: r for r in rows(m.file)[1:]}
    assert [[n, r[2], *(x for x in r[4:] if x)] for n, r in now.items()] == [["A", "3"], ["B", "3"], ["C", "3"], ["D", "0"]] and now["D"][1].endswith("x")


def test_switched_while_it_is_open_here(three):
    k = three
    k.ask(do="open", name=k.name)
    k.way("A", 3)
    switch(k, k.name, "A", False)
    assert k.line("A")["off"]                                                              # asked each time, not kept
    switch(k, k.name, "B", False)
    switch(k, k.name, "A", True)
    k.save()
    assert off_now(k, k.name) == ["B"]


def test_cells_come_back_with_a_line_that_is_put_in_again(kit):  # noqa: F811
    k = kit.photos("A/_FINAL/T/1.tif", "B/2.tif")
    m = Mine(k, text=f"{HEAD},ExportMarker,ExportSubfolder\n{k.lib}\\A,,7,tiff2jxl,_FINAL,T\n{k.lib}\\B,,3,tiff2jxl\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.ask(do="out", ids=[k.line("A")["id"]])
    k.way("B", 8)
    old = dies(k)                                                                          # also over the end of the window
    k.ask()
    k.add("A")
    assert [x["name"] for x in k.d["lines"]] == ["A", "B"] and k.line("A")["kept"] == ["ExportMarker"]
    k.save()
    assert rows(m.file)[1][4:6] == ["_FINAL", "T"]
    old.close()


@pytest.mark.parametrize("written", [False, True])
def test_a_cut_save_and_a_file_somebody_touched_since(kit, written):  # noqa: F811
    """T to U in a person's list. The save is cut before, or after, it wrote; then somebody adds a comment."""
    k = kit.photos("A/_EXPORT/T/1.tif", "A/_EXPORT/U/2.tif", "B/3.tif")
    m = Mine(k, text=f"{HEAD},ExportSubfolder\n{k.lib}\\A,,7,tiff2jxl,T\n{k.lib}\\B,,3,tiff2jxl\n")
    k.ask()
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.way("A", 7, "U")
    ask, at = k.app.lists.judge.ask, []

    def cut(folder, words, *a):
        if words["do"] == "save":
            if written:
                ask(folder, words, *a)
            at.append(1)
            threading.Event().wait(20)
        return ask(folder, words, *a)
    k.app.lists.judge.ask = cut
    k.ask(do="save", sign=k.settled()["sign"], look=False)
    until(lambda: at)
    old = dies(k)
    m.file.write_text(m.now + "# checked\n", "utf-8")
    k.app.today.read()
    s = k.ask()
    if written:
        assert s["saved"]["name"] == "MASTERS" and not s["draft"] and rows(m.file)[1][4] == "U"
    else:
        assert not s["saved"] and s["draft"]["lines"][0]["way"] == {"n": 7, "sub": "U"} and rows(m.file)[1][4] == "T"
        until(lambda: k.d["trouble"])
        assert k.d["trouble"]["key"] == "ls.why.changed"
    old.close()


def test_what_was_kept_is_found_whoever_asks_first(kit, monkeypatch):  # noqa: F811
    """The page asks for what there is and begins a list in the same moment; and it takes time to read what was kept."""
    k = kit.photos("A/1.tif")
    k.ask()
    k.add("A")
    dies(k).close()
    of = lists.Draft.of
    monkeypatch.setattr(lists.Draft, "of", classmethod(lambda cls, x: time.sleep(1) or of(x)))
    asked = [threading.Thread(target=lambda b=b: k.ask(**b)) for b in ({"do": "begin"}, {}, {"do": "begin"})]
    for t in asked:
        t.start()
        time.sleep(0.2)
    with pytest.raises(calls.Problem, match="look_on"):
        k.ask(do="new")
    k.app.lists._shelve()                                                                  # (the page is told something meanwhile)
    assert list((made.lists_dir() / "drafts").glob("*.json"))
    for t in asked:
        t.join()
    assert k.d["restored"] and [x["name"] for x in k.d["lines"]] == ["A"] and not k.s["doing"]


def test_a_cut_save_of_the_recipe_alone(kit):  # noqa: F811
    k = kit.photos("M/a.jxl")
    k.ask()
    k.ask(do="task", task="export_jpeg")
    k.add("M")
    name = k.save()["name"]
    k.ask(do="open", name=name)
    until(lambda: k.d["locked"] is False)
    k.ask(do="set", opts={"quality": 80})
    at = []
    k.app.lists.judge.ask = lambda *a: at.append(1) or threading.Event().wait(20)
    k.ask(do="save", sign=k.settled()["sign"], look=False)
    until(lambda: at)
    old = dies(k)
    k.write({"presets": {name: {**k.presets[name], "saved_at": "2026-12-25 12:00"}}})
    k.app.today.read()
    s = k.ask()
    assert not s["saved"] and s["draft"]["opts"]["quality"] == 80 and k.presets[name]["last_quality"] == 92
    old.close()


def test_a_switch_of_the_person_after_a_cut_save(kit, monkeypatch):  # noqa: F811
    """The list is written, the window dies before its end; B is switched off in Sync; then the tab is opened."""
    k = kit.photos("A/1.tif", "B/2.tif")
    k.ask()
    k.add("A", "B")
    at = []
    k.app.lists._finish = lambda *a: at.append(1) or threading.Event().wait(20)
    k.ask(do="save", sign=k.settled()["sign"], look=False)
    until(lambda: at)
    name, old = next(iter(k.presets)), dies(k)
    old_lock = lists.routine.Lock
    monkeypatch.setattr("gui.today.Lock", lambda: SimpleNamespace(take=lambda *a: True, free=lambda: None))            # (as Windows does it for a process that is gone)
    switch(k, name, "B", False)
    monkeypatch.setattr("gui.today.Lock", old_lock)
    s = k.ask()
    assert s["saved"]["name"] == name and off_now(k, name) == ["B"] and {"preset": name} in made.known(str(k.own))[0]["steps"]
    old.close()


# --- and what the second check found beside these --------------------------------------------------------------

def test_a_list_of_many_lines_is_quick_right_after_opening():
    d = lists.Draft()
    for i in range(2000):
        x = lists.Line(i + 1, f"E:\\f\\{i // 200}\\e{i}", n=i + 1)
        row = {"source": x.src, "mode": 2, "keep_folders": True, "output": f"{x.src} - JXL masters"}
        x.way, x.own = lists._way_of(row), row["output"]
        x.base = [dict(x.way), [], ""]
        d.lines.append(x)
    d.kind, d.base = "change", {"preset": "x", "rows": 2000, "recipe": {}, "form": "ok", "ours": True}
    for turn in (0, 1):
        d.turn, t = turn, time.perf_counter()
        d.dirty(), d.sign(), [d.sent(x) for x in d.lines]
        assert time.perf_counter() - t < 1.5                                               # (it was 13 s for 500)


@pytest.mark.parametrize("f,letters", [("lists.bat", "oem"), ("lists.cmd", "utf-8"), ("lists.ps1", "utf-16"), ("lists.py", "utf-8")])
def test_a_list_that_a_program_of_windows_writes(kit, f, letters):  # noqa: F811
    k = kit.photos("A/1.tif")
    Mine(k, "ANIVERSÁRIO", text=f"{HEAD}\n{k.lib}\\A,,3,tiff2jxl\n")
    (k.own / f).write_bytes("echo x > aniversário.CSV".encode(letters))
    k.app.today.read()
    k.ask(do="open", name="ANIVERSÁRIO")
    assert k.d["base"]["by"] == f and not k.d["may"]


def test_a_program_that_begins_to_write_it_while_it_is_open(kit):  # noqa: F811
    k = kit.photos("A/1.tif")
    m = Mine(k, text=f"{HEAD}\n{k.lib}\\A,,3,tiff2jxl\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.way("A", 8)
    (k.own / "mine.bat").write_text("echo x > MASTERS.csv", "utf-8")
    assert save(k) == "ls.why.program" and k.d["trouble"]["what"] == "mine.bat" and m.now == m.text and m.copies == []
    k.ask(do="like")
    k.settled()
    assert k.save()["name"] == "MASTERS 2" and m.now == m.text


def test_half_a_save_is_said_until_it_is_done(kit):  # noqa: F811
    k = kit.photos("A/1.tif", "B/2.tif")
    Mine(k, text=f"{HEAD}\n{k.lib}\\A,,3,tiff2jxl\n{k.lib}\\B,,3,tiff2jxl\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.way("A", 8)
    k.ask(do="set", opts={"d": 0.2})
    ask = k.app.lists.judge.ask
    k.app.lists.judge.ask = lambda folder, words, *a: {"done": False, "why": "held", "error": "x"} if words["do"] == "save" and "distance" in words else ask(folder, words, *a)
    assert save(k) == "ls.half"
    time.sleep(1)
    d = k.settled()
    assert d["trouble"]["key"] == "ls.half" and d["ready"]                                 # the next check says nothing against it, and it is still so
    k.app.lists.judge.ask = ask
    assert k.save()["name"] == "MASTERS" and k.presets["MASTERS"]["last_distance"] == 0.2


def test_a_draft_whose_preset_is_gone(kit):  # noqa: F811
    k = kit.photos("A/1.tif", "B/2.tif")
    Mine(k, text=f"{HEAD}\n{k.lib}\\A,,3,tiff2jxl\n{k.lib}\\B,,3,tiff2jxl\n")
    k.ask(do="open", name="MASTERS")
    k.ask(do="change", yes=True)
    k.way("A", 8)
    k.write({"presets": {}})
    k.app.today.read()
    k.ask(do="again", ids=[])
    assert k.settled()["trouble"]["key"] == "ls.why.no_preset"
    k.ask(do="fresh")
    assert k.settled()["mode"] == "new" and k.save()["name"] == "MASTERS" and [r[2] for r in rows(k.presets["MASTERS"]["last_manifest_path"])[1:]] == ["8", "3"] and k.presets["MASTERS"]["last_distance"] == 0.05


def test_jpegs_that_are_there_are_not_new(real):  # noqa: F811
    k = real
    from test_gui_make import jpg
    for i in (1, 2):
        os.utime(jpg(k.lib / "2024" / f"{i}.jpg", i), (time.time() - 86400,) * 2)
    k.ask(do="task", task="archive_jpeg")
    k.add("2024")
    k.way("2024", 8)
    name = k.save(look=True)["name"]
    until(lambda: not k.app.today.busy, 300)
    k.run(name)
    k.ask(do="new")
    k.ask(do="task", task="recover_jpeg")
    k.add("2024")
    k.way("2024", 8)
    r = k.row(k.line("2024"))
    assert (r["todo"], r["there"], r["named"], r["older"], sum(x["new"] for x in r["tree"])) == (2, 0, 2, 0, 0)      # (a JPEG names nobody)
