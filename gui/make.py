"""A routine made in the window: "keep this folder up to date". The user chooses
one folder; for its TIFFs, its JPEGs and smaller copies there is a new folder
each, beside it or somewhere else. Nothing of it can be edited: for another
recipe one forgets it and makes it anew, and the filled folders are taken over.

Who writes what: the preset and its list of one line are written by jxl-photo's
own command (`preset --json --do save`), which has no word for deleting, moving
or overwriting and asks its wizard before it writes. It judges the folders, too:
its reason is shown in the window's words (make.why.*), and nothing is judged a
second time here. The window makes the empty result folders and notes what it
may run (made.py): before the first preset is written that it is at it, and at the
end that it is made. Then it looks, by the same way as ever; nothing runs before that.

The page never sends a path: what is being chosen is kept here (Draft).
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

from . import convert, engine, folders, library, lines, made, memory, paths, programs, results, routine, safe, toolkit, whose, work
from .calls import Call, Place, Problem

PARTS = ("masters", "pack", "phone")                 # in the order they run: the copies are made from what comes before
TASK = {"masters": "archive_tiff", "pack": "archive_jpeg", "phone": "derive_jxl"}
COPIES = "JXL copies"                                # what masters are called above convert.MASTERS: that is a copy, and no master
FROM = {"masters": (".tif", ".tiff", ".jpg", ".jpeg", ".png"), "pack": (".jpg", ".jpeg"), "phone": (".tif", ".tiff", ".jpg", ".jpeg", ".png")}
BESIDE = ("desktop.ini", "thumbs.db", "checksums.md5", "jxlphoto_not_perfect.txt")      # Windows' own, in any folder, and what the scripts write beside JXLs: sums, and the list of what could not keep everything
PATIENCE = 180
NAME = 40                                            # the longest name jxl-photo takes for a preset


lists_dir = made.lists_dir


def preset_name(name):
    """A name as jxl-photo takes it for a preset."""
    if len(name) > NAME:                             # the end says what it is: the beginning gives way
        head, dash, tail = name.rpartition(" - ")
        name = (head[:NAME - len(dash + tail)].rstrip() + dash + tail) if dash and len(tail) < NAME - 8 else name[:NAME]
    name = re.sub(r"[\x00-\x1f]", "", name).strip().strip("\"'").lstrip("-").strip()
    return name or "jxl-photo"


class Refusal(Exception):
    """jxl-photo said no, and nothing was changed: its word, and what it is about."""

    def __init__(self, why, what="", file="", said=""):
        super().__init__(why)
        self.why, self.what, self.file, self.said = why, str(what)[:300], file, str(said)[:600]


# --- what is being chosen ------------------------------------------------------------------------

class Draft:
    """One folder, what is to be made of it, and where to."""

    taken, hand, lie, holds, _home = {}, frozenset(), {}, {}, (None, None, None)    # hand: the parts the user has ticked or cleared; lie, holds: _where

    def __init__(self, app, source, col=None, place="", taken=None, d=None, on=None):
        """col: the photos of this folder, when they are open already. taken:
        {part: a folder Convert has just filled}; on: which parts are on."""
        self.app, self.source, self.place, self.taken = app, source, place or os.path.dirname(source), dict(taken or {})
        self.d = convert.DEFAULTS["masters"]["d"] if d is None else d
        self.on, self.states, self.turn, self.looking = dict(on or {}), {}, 0, False
        self.other_d = None                          # {"n", "d"}: masters that are there already and were made at another distance
        self.mine = col is None                      # its photos are looked for only to be counted
        self.col = library.Collection([source], lambda c: app.make.tell(), on_found=app._found) if self.mine else col
        self.sums = convert.Sums(app.make.tell)      # it reads the TIFFs that came back: are they still what they were? (results.py)
        self.turn_of = self.sums.work()
        self.packs = convert.Sums(app.make.tell)     # and the JPEGs that seem to lie packed already: is each the one in its JXL?
        self.turn_of_packs = self.packs.work()
        self.too = None                              # {kind: what was made here and would be taken too}, with what it was asked for
        self.look()

    def close(self):
        self.turn += 1
        self.sums.rest(over=True)
        self.packs.rest(over=True)
        if self.mine:
            self.col.stop()

    # -- in words of its own

    @property
    def name(self):
        return os.path.basename(self.source.rstrip("\\/")) or os.path.splitdrive(self.source)[0].rstrip(":")

    def own(self, k):
        """The folder that has the name of this part."""
        what = COPIES if k == "masters" and self.d > convert.MASTERS else convert.FOLDERS[k]
        return self.taken.get(k) or os.path.join(self.place, f"{self.name} - {what}")

    def folder(self, k):
        return self.home()["at"] if k == "pack" else self.own(k)

    def preset(self, k):
        """The name of its preset: that of its own folder, as one sees it in Explorer."""
        return preset_name(os.path.basename(self.own(k)))

    def count(self, *kinds):
        """Of the photos."""
        return len(self.photos(*kinds))

    def photos(self, *kinds):
        """What was made from another one here is none, nor what may be and has not been read yet."""
        some = [i for i in self.col.items if i.kind in kinds]
        made = results.of(self.col).keys() | results.dim(self.col, some) | results.waiting(self.col).keys()
        return [i for i in some if i.id not in made]

    def made_here(self, on):
        """What the parts that are on would take although it was made from another photo
        here (results.py: names); None: nothing. The scripts are asked on a thread."""
        made = results.of(self.col) if self.col.scanned else {}
        if not made:
            return None
        key = self.col.turn, hash(frozenset(made))
        if self.too is None or self.too[0] != key:
            self.too = key, {}

            def ask(col=self.col, too=self.too[1]):
                try:
                    for i in results.taken_too(self.app, col, ("tiff", "jpeg")):
                        too.setdefault(i.kind, []).append(i)
                except Exception as e:
                    print(f"made here: {type(e).__name__}: {e}", file=sys.stderr)
                self.app.make.tell()
            threading.Thread(target=ask, daemon=True, name="made here").start()
        return results.names([i for k, part in (("tiff", "masters"), ("jpeg", "pack")) if on[part] for i in self.too[1].get(k, ())], made)

    @property
    def parts(self):
        """{part: is it on}. As long as the user has said nothing, by what there
        is. Copies need something to be made from: never both, for DSC_1.tif and
        DSC_1.jpg would want one name."""
        tiffs, jpegs = self.count("tiff"), self.count("jpeg")
        on = {"masters": self.on.get("masters", tiffs > 0), "pack": self.on.get("pack", jpegs > 0) and ("pack" in self.hand or not self.settled), "phone": bool(self.on.get("phone"))}
        if on["phone"] and not on["masters"] and not on["pack"]:
            on["pack" if jpegs and not tiffs else "masters"] = True
        return on

    def before(self):
        """What the copies are made from."""
        return "masters" if self.parts["masters"] else "pack"

    def set(self, k, on):
        """A tick. What the copies are made from goes only together with them."""
        self.hand |= {k}
        now = {**self.parts, k: on}
        if k != "phone" and not now["masters"] and not now["pack"]:
            now["phone"] = False
        self.on = now
        self.on = {x: v for x, v in self.parts.items() if x != "pack" or "pack" in self.hand or not self.settled}

    # -- JPEGs that lie packed already (table: tests/test_gui_twice.py)

    def _places(self):
        """Where the JPEGs of here may lie packed already: the folder of that name, those of the
        masters, for Convert puts them there with the TIFFs, and where a preset packs them to."""
        said = [r["dst"] for p in self.app.today.presets if (p.get("origin"), p.get("dest")) == ("jpeg", "jxl") for r in p["rows"] if r["dst"] and lines.norm(r["src"]) == lines.norm(self.source)]
        return {lines.norm(f): f for f in (*said, *(os.path.join(self.place, f"{self.name} - {x}") for x in (COPIES, convert.FOLDERS["masters"])), self.own("masters"), self.own("pack"))}.values()

    def _lying(self, folder):
        """{a JPEG of here: "other", the JXL of its name in that folder was made of something else; or the
        question for its bytes (convert.py: Sums), whether that JXL holds it}. None: it can't be read
        now, or its drive or share is not there."""
        have, some = {}, []
        if _away(folder):
            return None
        try:
            for d, below, files in os.walk(folder, onerror=_raise) if os.path.isdir(folder) else ():
                below[:] = [x for x in below if not os.path.isjunction(os.path.join(d, x)) and not paths.is_aside(os.path.join(d, x))]
                for f in files:
                    photos, gone = self._of_a_photo("pack", os.path.relpath(d, folder), f, have)
                    some += [(os.path.join(d, f), p) for p in photos if not gone and os.path.splitext(os.path.basename(p))[0].lower() == os.path.splitext(f)[0].lower()]
            out = {}
            for (f, p), x in zip(some, whose.ask([(f, [p]) for f, p in some]), strict=True):
                jpeg, jxl = convert.stamp(p), convert.stamp(f)
                if x == "unread" or not jpeg or not jxl:
                    return None
                out[p] = "other" if x != "jpeg" else ("out", p, jpeg, f, jxl)
            return out
        except (OSError, RuntimeError, ValueError, KeyError):
            return None

    def _where(self):
        """(lie: {folder: _lying}, holds: {folder: is it one this window filled from here}), of those with JPEGs of here."""
        lie = {f: x for f in self._places() if (x := self._lying(f)) or x is None}
        return lie, {f: self.state("masters", f, "pack") for f, x in lie.items() if x}

    def home(self):
        """{"at": the folder for the packed JPEGs; "with": they go to where JXLs of their names lie
        already, among the masters; "m": how many of these are proven to be theirs; "stays": how many have
        changed since, so that the JXL there stays an old one. Of those that have none in "at": "n": how many are proven to
        lie packed, most of them in "a"; "newer": how many have changed since they were packed; "unsure":
        how many have a JXL of their name in "b" and nothing says whose it is. "met": all of these; "dim": a
        folder that can't be read now; "ask": what has to be read before all this is so}.
        The folder where they lie is taken only when this window filled it, each JXL of a JPEG's
        name in it is that JPEG's, and no other photo here wants such a name."""
        own = self.own("pack")
        if not self.lie:
            return {"at": own, "with": 0, "m": 0, "stays": 0, "n": 0, "a": "", "newer": 0, "unsure": 0, "b": "", "met": set(), "dim": "", "ask": []}
        lie, key = self.lie, (own, convert.Sums.backs, len(self.col.items), self.col.turn)
        if self._home[0] is not lie or self._home[1] != key:       # (it is asked for many times, and there may be thousands)
            self._home = lie, key, self._find_home(own, lie)
        return self._home[2]

    def _find_home(self, own, lie):
        have, fits, ask = {}, [], []                 # have: {folder: {a JPEG: True, "newer" or "none"}}
        for f, l in lie.items():
            said = {}
            for p, x in (l or {}).items():
                said[p] = x if isinstance(x, str) else convert.Sums.known(x) if x not in convert.Sums.dumb else "none"
                if said[p] is None:                  # as long as nobody knows it is taken for the same
                    ask.append(x)
                    said[p] = True
                elif said[p] is False and x[2][1] > x[4][1]:
                    said[p] = "newer"                # not what was packed, and saved after it (a new date alone is no new version)
            have[f] = {p: x for p, x in said.items() if x in (True, "newer", "none")}
            if have[f] and all(x in (True, "newer") for x in said.values()) and self.holds[f]["s"] == "filled":
                fits.append(f)
        mine = next((f for f in have if lines.norm(f) == lines.norm(own)), own)
        best = max(fits, key=lambda f: len(have[f]), default=mine)
        at = best if len(have.get(best, ())) > len(have.get(mine, ())) and "pack" not in self.taken and not self._one_name() else own
        there, best_ = have.get(mine if at == own else at, {}), {}
        for x in (True, "newer", "none"):            # what is proven somewhere counts before what is only so by its date or its name
            for p in (p for l in have.values() for p, y in l.items() if y == x and p not in there):
                best_.setdefault(p, x)
        n = lambda some, x: sum(y == x for y in some.values())
        most = lambda x: max((f for f in have if any(best_.get(p) == x == y for p, y in have[f].items())), key=lambda f: n(have[f], x), default="")
        return {"at": at, "with": len(there) if at != own else 0, "m": n(there, True), "stays": n(there, "newer"), "n": n(best_, True), "a": most(True), "newer": n(best_, "newer"),
                "unsure": n(best_, "none"), "b": most("none"), "met": {os.path.normcase(p) for p in (*there, *best_)}, "dim": next((f for f, l in lie.items() if l is None and f != mine), ""), "ask": ask}

    @property
    def fresh(self):
        """How many JPEGs of here have no JXL of theirs anywhere we know of."""
        met = self.home()["met"]
        return sum(os.path.normcase(i.path) not in met for i in self.photos("jpeg"))

    @property
    def settled(self):
        """Is there no reason to pack the JPEGs of here: each of them is packed in another folder, or nobody can say? One
        that is packed nowhere as it is now, a new one or one that has changed since, is a reason: rather some a second time than that one never."""
        h = self.home() if self.lie else {"n": 0, "unsure": 0, "dim": ""}
        return bool(h["dim"] or (h["n"] or h["unsure"]) and not h["newer"] and not self.fresh)

    def _told(self):
        """For the page: what it says of JPEGs that have a JXL already; None: nothing."""
        h = self.home()
        if not any(h[k] for k in ("n", "newer", "unsure", "stays", "dim")):
            return None
        more = h["n"] or h["newer"] or h["unsure"]
        return {**{k: h[k] for k in ("n", "newer", "unsure", "stays")}, **{k: os.path.basename(h[k]) for k in ("a", "b", "dim")}, "fresh": self.fresh if more and not h["dim"] else 0}

    def copied(self):
        """The folder the smaller copies are made from, when JXLs of TIFFs and of JPEGs lie in it: then
        they are made of all of them, whatever is ticked above. "": it holds one kind only."""
        before, h = self.before(), self.home()
        at = self.folder(before)
        packed = any(lines.norm(f) == lines.norm(at) and any(x != "other" for x in (l or {}).values()) for f, l in self.lie.items())
        return at if h["with"] and lines.norm(h["at"]) == lines.norm(at) or before == "masters" and packed else ""

    def _one_name(self):
        """Has a JPEG of here the name of another photo beside it? In one folder of results there is one JXL for both."""
        by = {}
        for i in list(self.col.items):
            by.setdefault(os.path.splitext(i.path.lower())[0], set()).add(i.kind)
        return any("jpeg" in kinds and kinds & {"tiff", "png"} for kinds in by.values())

    # -- its result folders

    def look(self):
        """What is in them now: on a thread, for a drive may take its time."""
        self.turn += 1
        self.looking, self.other_d = True, None
        threading.Thread(target=self._look, args=(self.turn, {k: self.own(k) for k in PARTS}), daemon=True, name="result folders").start()

    def _look(self, turn, at):
        states = {k: self.state(k, f) for k, f in at.items()}
        lie, holds = self._where()
        if turn == self.turn:
            self.states, self.lie, self.holds, self.looking = states, lie, holds, False
            self.app.make.tell()
        for prove in (False, True) if states["masters"]["s"] == "filled" else ():       # first what they say, then what is so: that takes a while
            try:
                said = self._distances(at["masters"], self.d, prove)
            except (OSError, RuntimeError, ValueError, KeyError):
                said = None                          # (it is only a word more)
            if turn != self.turn or not said:
                break
            self.other_d = said
            self.app.make.tell()

    def _distances(self, folder, d, prove):
        """{"n": how many of the masters that are there were made at another distance than
        the one that is chosen now, "d": which, when it is one and proven for each}: they
        stay as they are. Scans and TIFFs of 8 bits, which jxl-photo keeps without loss at
        any distance, are none; nor is one that says nothing."""
        lossless = {os.path.normcase(os.path.splitext(os.path.relpath(i.path, self.source))[0]) for i in list(self.col.items) if i.treat in ("scan", "8bit") or i.kind != "tiff"}
        files, was = [], []
        for top, below, names in os.walk(folder, onerror=_raise):
            below[:] = [x for x in below if not os.path.isjunction(os.path.join(top, x)) and not paths.is_aside(os.path.join(top, x))]
            for n in names:
                if n.lower().endswith(".jxl"):
                    f = os.path.join(top, n)
                    s = os.stat(f)
                    files.append(f), was.append((s.st_size, s.st_mtime_ns))
        known = [os.path.normcase(os.path.splitext(os.path.relpath(f, folder))[0]) for f in files]
        got = engine.probe.ask(op="distances", files=files, was=was, prove=prove, within=20)["distances"] if files else []
        other = [(x, sure) for k, (x, sure) in zip(known, got, strict=True) if x not in (None, "jpeg", d) and not (x == 0 and any(s in lossless for s in whose.names(k)))]
        one = {x for x, _ in other}
        return {"n": len(other), "d": one.pop() if len(one) == 1 and all(sure for _, sure in other) else None} if other else None

    def state(self, k, folder, part=""):
        """{"s": new (not there, or without a file), filled (only what this window
        made of these very photos: n), used (a preset writes there), taken (somebody's
        files: a names one), unread; any: is there any file}. new is asked again by
        jxl-photo itself; filled is what it takes our word for. part: the part that asks, when it is not k."""
        if lines.norm(folder) in self._used(part or k):
            return {"s": "used"}
        n, theirs, ours, have, jxls = 0, "", None, {}, []
        try:
            if _away(folder):
                return {"s": "unread", "a": os.path.splitdrive(folder)[0]}
            if not os.path.exists(folder):
                return {"s": "new"}
            if not os.path.isdir(folder):
                return {"s": "taken", "a": os.path.basename(folder)}
            for d, below, files in os.walk(folder, onerror=_raise):
                below[:] = [x for x in below if not os.path.isjunction(os.path.join(d, x))]       # (where one leads jxl-photo asks)
                for f in files:
                    n += 1
                    if f.lower() in BESIDE:
                        continue
                    ours = self._ours(k, folder) if ours is None else ours
                    photos, gone = self._of_a_photo(k, os.path.relpath(d, folder), f, have) if ours else ([], False)
                    if not photos:
                        theirs = f
                        break
                    jxls.append((os.path.join(d, f), photos, gone))
                if theirs:
                    break
            theirs = theirs or self._not_ours(k, jxls)
        except (OSError, RuntimeError, KeyError) as e:
            return {"s": "unread", "a": str(e)[:200]}
        return {"s": "taken", "a": theirs} if theirs else {"s": "filled", "n": len(jxls), "any": True} if jxls else {"s": "new", "any": n > 0}

    def _not_ours(self, k, jxls):
        """The name of the first that does not say itself that these scripts made
        it of that photo (whose.py). One whose photo has gone from the source says it
        by the place that photo had; a packed JPEG has no such mark, and there it
        must be the very file the scripts have noted beside it. (A smaller copy names
        no photo at all: that it is one of theirs has to do.)"""
        good = {"masters": ("mine", "jpeg"), "pack": ("mine", "jpeg"), "phone": ("copy",)}[k]
        said = whose.ask([(f, photos) for f, photos, _ in jxls])
        return next((os.path.basename(f) for (f, _, gone), x in zip(jxls, said, strict=True) if x not in good or x == "jpeg" and gone and not whose.packed_here(f)), "")

    def _used(self, k):
        """The folders somebody writes to already. Not where a routine made here keeps the other
        kind of photos of this very folder: TIFFs and JPEGs may lie together."""
        t, others = self.app.today, {"masters": TASK["pack"], "pack": TASK["masters"]}
        other = lambda task, source: task == others.get(k) and lines.norm(source) == lines.norm(self.source)
        return {lines.norm(r["dst"]) for p in t.presets for r in p["rows"] if r["dst"] and not (p.get("made") and other(p["made"]["task"], p["made"]["source"]))} | {
            lines.norm(p["output"]) for r in made.known(t.folder or toolkit.own())[0]["made"].values() for p in r["parts"] if not other(p["task"], r["source"])}

    def _ours(self, k, folder):
        """Did this window fill this folder from these photos: a conversion, by
        History or just now, or a routine that was forgotten since?"""
        same = lambda a, b: lines.norm(a or "") == lines.norm(b)
        r = self.app.run
        if k != "phone" and (any(x["kind"] == "convert" and x.get("task") == k and not x.get("way") and same(x.get("folder"), folder) and same(x.get("from"), self.source) for x in memory.runs()) or
                             r and not r.busy and r.plan.task == k and not r.plan.way and same(r.plan.out, folder) and same(r.plan.source, self.source)):
            return True
        return any((x["task"] == TASK[k] or k == "masters" and x["task"] == TASK["pack"]) and same(x["output"], folder) and same(x["source"], self.source) for x in made.known(self.app.today.folder or toolkit.own())[0]["past"])

    def _of_a_photo(self, k, rel, name, have):
        """(the photos in the same subfolder of the source whose name this file
        carries, False). With none there any more: (where such a photo would have
        been, True). ([], ..) when it is no JXL."""
        stem, end = os.path.splitext(name.lower())
        if end != ".jxl":
            return [], False
        if rel not in have:
            at, have[rel] = os.path.normpath(os.path.join(self.source, rel)), {}
            try:
                for f in os.listdir(at):
                    if f.lower().endswith(FROM[k]):
                        have[rel].setdefault(os.path.splitext(f.lower())[0], []).append(os.path.join(at, f))
            except (FileNotFoundError, NotADirectoryError):
                pass
        some = [p for n in whose.names(stem) for p in have[rel].get(n, ())]
        return (some, False) if some else ([os.path.normpath(os.path.join(self.source, rel, n + e)) for n in whose.names(stem) for e in FROM[k]], True)

    # -- telling

    def sign(self):
        """What the page shows of it, handed back with the press."""
        h = self.home()
        return routine._sum([self.source, self.d, self._told(), h["a"], h["b"], h["dim"], self.copied(), [[k, on, self.folder(k), self.states_of(k).get("s")] for k, on in self.parts.items()]])

    def states_of(self, k):
        """What is known of the folder this part fills."""
        h = self.home() if k == "pack" else {"with": 0}
        return {**self.holds[h["at"]], "n": h["m"]} if h["with"] else self.states.get(k, {})

    def public(self):
        proving = results.prove(self.col, [i for i in self.col.items if i.kind in ("tiff", "jpeg")], self.sums, self.turn_of, 0) if self.col.scanned else 0
        c, on, h = self.col.public(with_items=False), self.parts, self.home()
        packs = self.packs.of(h["ask"], self.turn_of_packs, 0).count(None) if h["ask"] and not self.looking and (on["pack"] or "pack" not in self.hand) else 0        # (nobody waits for a part that was left out)
        scans = [i for i in self.col.items if i.treat == "scan"]
        d = {i.scan_d for i in scans}
        return {"source": self.source, "name": self.name, "place": self.place, "beside": lines.norm(self.place) == lines.norm(os.path.dirname(self.source)), "d": self.d,
                "count": {**{k: c[k] for k in ("scanned", "done", "capped", "unread", "folders", "aside", "kept", "kept_jxl")}, **{k: (c["kinds"].get(k) or {}).get("n", 0) for k in ("tiff", "jpeg", "png", "jxl")}},
                "scans": {"n": len(scans), "guess": any(i.guess for i in scans), "d": d.pop() if len(d) == 1 else None},
                "parts": [{"k": k, "on": on[k], "folder": self.folder(k), "name": os.path.basename(self.folder(k)), **({"s": "?"} if self.looking else self.states_of(k) or {"s": "?"}), **({"with": True} if k == "pack" and h["with"] else {})} for k in PARTS],
                "twice": None if self.looking else self._told(), "copied": os.path.basename(self.copied()), "comparing": packs,
                "made": self.made_here(on), "before": self.before(), "other_d": self.other_d if on["masters"] else None, "sign": self.sign(), "proving": proving, "ready": self.col.scanned and not self.looking and not proving and not packs and not results.unknown(self.col, [i for i in self.col.items if i.kind in ("tiff", "jpeg")]) and any(on.values())}


def _raise(e):
    raise e


def _away(folder):
    """Is its drive or its share not there now? Then a folder that isn't found is no new one, and no empty one."""
    top = os.path.splitdrive(folder)[0]
    return bool(top) and not os.path.exists(top + os.sep)


# --- making and forgetting ----------------------------------------------------------------------------

class Make:
    def __init__(self, app):
        self.app, self.draft, self.doing, self.trouble, self.lock = app, None, "", None, threading.Lock()

    def close(self):
        if self.draft:
            self.draft.close()

    def begin(self, draft):
        self.close()
        self.draft, self.trouble = draft, None

    def tell(self):
        """To the page. An error on the way there never touches what is running, nor the end of a conversion."""
        try:
            self.app.notify({"t": "make", **self.public()})
        except Exception as e:
            print(f"make: {type(e).__name__}: {e}", file=sys.stderr)

    def public(self):
        d = self.draft
        return {"draft": d and d.public(), "doing": self.doing, "trouble": self.trouble, "offer": offer(self.app), "frees": self.app.aside.after(self.app.run)}

    # -- jxl-photo's own command

    def _ask(self, folder, do, words, was=""):
        """Its answer; a Refusal when it said no, or nothing that can be read."""
        if os.environ.get(toolkit.ONLY) == "beside" and not os.path.exists(os.path.join(folder, toolkit.CONFIG)):
            raise Refusal("failed", said=f"{toolkit.ONLY}: no presets file beside the scripts")          # (it would write into the home folder)
        try:
            c = engine.Child(engine.preset_json_cmd(folder, do, was), env=paths.toolkit_env(paths.logs_dir(), folder), stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                out = c.p.communicate(json.dumps(words).encode("ascii") + b"\n", timeout=PATIENCE)[0].decode("utf-8", "replace")
            finally:
                c.kill()
            a = json.loads(out.splitlines()[-1])
        except (OSError, ValueError, IndexError, subprocess.SubprocessError, engine.Refused) as e:
            raise Refusal("failed", said=f"{type(e).__name__}: {e}")
        if not isinstance(a, dict) or a.get("done") is not True:
            a = a if isinstance(a, dict) else {}
            why, word = str(a.get("why") or "failed"), a.get("word")
            raise Refusal(why, words.get(word) if word in ("source", "output", "lists") else a.get("file") or "", str(a.get("file") or ""), a.get("error"))
        return a

    def _alone(self, do):
        """Nothing else goes on meanwhile, here or in another window."""
        app, lock = self.app, routine.Lock()
        with app.work_lock:
            if app.working or app.today.quick.on or app.today.closed:
                raise Problem("err.run_on" if app.run and app.run.busy else "aside.on" if app.aside.busy else "err.look_on")
            if programs.busy():
                raise Problem("prog.busy", status=409)
            try:
                free = lock.take()
            except OSError:
                raise Problem("today.no_notes")
            if not free:
                raise Problem("today.other_on")
            try:
                return do()
            finally:
                lock.free()

    def _begins(self, doing):
        with self.lock:                              # a double click
            if self.doing:
                raise Problem("err.look_on")
            self.doing, self.trouble = doing, None
        self.tell()

    def make(self, seen):
        """All of it, or nothing. Then the look."""
        d, app, t, names = self.draft, self.app, self.app.today, None
        folder = t.folder or toolkit.own()
        self._begins("making")
        try:
            names = self._alone(lambda: self._make(d, folder, seen))
            if toolkit.known_as(t.folder) != toolkit.known_as(folder):
                t.use(folder, read=False)
            t.read(folder)                           # (of a slow drive: until then it is being made)
            t.settle()
        except Refusal as e:
            self.trouble = _told(e, folder)
            d.look()
            return
        finally:
            if names:                                # the page gets the cards first, and then hears that nothing is being chosen any more
                self.begin(None)
                t.tell()
            self.doing = ""
            self.tell()
            if t.see_half():                         # something was left that could not be taken back
                t.tell()
        try:
            t.start(names)                           # it says itself what stands against it
        except engine.Refused:
            t.tell()

    def _make(self, d, folder, seen):
        if toolkit.release(folder)[1] or toolkit.config_problem(folder) == "tk.config":
            raise Refusal("unreadable", toolkit.presets_file(folder), toolkit.presets_file(folder))
        if not toolkit.is_own(folder) and not folders.can(folder, "save"):
            raise Refusal("old", folder)
        d.states = {**d.states, **{k: d.state(k, d.own(k)) for k in PARTS if d.parts[k] or k == "masters"}}
        d.lie, d.holds = d._where()                  # (a JPEG may have been packed meanwhile)
        on = [k for k in PARTS if d.parts[k]]
        states = {k: d.states_of(k) for k in on}
        if not on or seen != d.sign() or "pack" in on and d.home()["ask"]:               # what the page showed is not what there is
            raise Refusal("other")
        for k in on:
            if states[k]["s"] not in ("new", "filled"):
                raise Refusal({"unread": "not_readable", "used": "used"}.get(states[k]["s"], "not_empty"), d.folder(k))
        if len(made.known(folder)[0]["steps"]) + len(on) > made.MOST:
            raise Refusal("many")
        outputs = {lines.norm(d.folder(k)) for k in on}
        for i, r in made.known(folder)[0]["half"].items():               # what an earlier try has left of these very folders
            if outputs & {lines.norm(p["output"]) for p in r["parts"]}:
                self._clear(folder, i)
        parts, new = [], list(dict.fromkeys(f for k in on for f in _missing(d.folder(k))))
        for k in on:
            parts.append({"preset": d.preset(k), "sum": "", "list": "", "task": TASK[k], "source": d.folder(d.before()) if k == "phone" else d.source, "output": d.folder(k),
                          "recipe": {x: v for x, v in _recipe(k, d.d).items() if x in ("distance", "effort")}})
        half = {"name": d.name, "source": d.source, "at": time.time(), "new": new, "parts": parts}
        ids = []
        try:
            made.change(folder, lambda e: (ids.append(_id(e)), e["half"].update({ids[0]: half})))
        except made.NotWritten as e:                 # so far nothing was written anywhere
            raise Refusal("read_only", made.file(), said=e)
        try:
            for k, p in zip(on, parts, strict=True):
                a = self._ask(folder, "save", {"schema": 1, "task": TASK[k], "name": p["preset"], "source": p["source"], "output": p["output"], "lists": str(lists_dir()),
                                               "workers": convert.lanes_default(), **_recipe(k, d.d), **({"filled": True} if states[k].get("any") else {})})
                p.update(preset=a["name"], sum=a["sum"], list=a["list"])
                _make_folder(p["output"])            # without it the first look at the copies would not find their source
                if p is not parts[-1]:
                    made.change(folder, lambda e: e["half"].update({ids[0]: half}))
            whole = [{x: p[x] for x in ("preset", "sum", "list", "task", "output")} for p in parts]
            made.change(folder, lambda e: (e["steps"].extend({"preset": p["preset"]} for p in parts), e["half"].pop(ids[0], None), e["made"].update(
                {ids[0]: {"name": d.name, "source": d.source, "at": half["at"], "parts": whole}})))
        except (Refusal, OSError, made.NotWritten) as e:
            why = e if isinstance(e, Refusal) else Refusal("read_only", made.file() if isinstance(e, made.NotWritten) else getattr(e, "filename", "") or d.place, said=e)
            try:
                self._clear(folder, ids[0])
            except Refusal as x:                     # it stays noted, runs never, and can be forgotten
                raise Refusal("half", why.what, x.file or why.file, f"{why.why} {why.said} / {x.why} {x.said}")
            raise why
        return [p["preset"] for p in parts]

    def _clear(self, folder, id_):
        """Takes away what a making that was cut has written, and nothing else: its
        presets as long as they are as they were made, their lists, and the folders
        that were not there before, while nothing is in them. Only when all of that
        is gone the note goes; a Refusal says what could not go now. The names of
        presets that are somebody's by now."""
        left = []
        try:
            e = made.of(folder)
            r = e["half"].get(id_)
            for p in reversed(r["parts"] if r else []):
                name, sum_, lists = made.written(folder, p, e)
                try:
                    if name:
                        self._ask(folder, "forget", {"schema": 1, "name": name}, sum_)
                except Refusal as x:
                    if x.why not in ("gone", "changed"):
                        raise
                    if x.why == "changed":
                        left.append(name)
                        lists = []
                for f in lists:
                    _drop_list(f)
            for f in reversed(r["new"] if r else []):
                try:
                    os.rmdir(f)
                except OSError:
                    pass
            made.change(folder, lambda e: e["half"].pop(id_, None))
        except made.Unread as x:
            raise Refusal("unreadable", toolkit.presets_file(folder), said=x)
        except made.NotWritten as x:
            raise Refusal("read_only", made.file(), said=x)
        return left

    def forget_half(self, id_):
        """The same by the user's own press."""
        t = self.app.today
        folder = t.folder or toolkit.own()
        self._begins("forgetting")
        try:
            if id_ not in made.known(folder)[0]["half"]:
                raise Problem("err.gone")
            left = self._alone(lambda: self._clear(folder, id_))
            if left:
                self.trouble = {"key": "make.left", "what": ", ".join(left), "file": "", "said": ""}
        except Refusal as e:
            self.trouble = _told(e, folder)
        finally:
            self.doing = ""
            t.see_half()
            t.tell()
            self.tell()
            if self.draft:
                self.draft.look()
        call_again(self.app)

    def forget(self, id_):
        """Its presets and their lists go, the photos and the folders stay. One
        that somebody has changed in the menu is theirs: it stays there."""
        folder = self.app.today.folder
        self._begins("forgetting")
        try:
            left = self._alone(lambda: self._forget(folder, id_))
            if left:
                self.trouble = {"key": "make.left", "what": ", ".join(left), "file": "", "said": ""}
        except Refusal as e:
            self.trouble = _told(e, folder)
        finally:
            self.doing = ""
            self.tell()
        call_again(self.app)

    def _forget(self, folder, id_):
        try:
            r = made.of(folder)["made"].get(id_)
        except made.Unread:
            r = None
        if not r:
            raise Problem("err.gone")
        gone, left = [], []
        try:
            for p in reversed(r["parts"]):
                try:
                    self._ask(folder, "forget", {"schema": 1, "name": p["preset"]}, p["sum"])
                    _drop_list(p["list"])
                except Refusal as e:
                    if e.why not in ("gone", "changed"):
                        raise
                    left += [p["preset"]] if e.why == "changed" else []
                gone.append(p)
        finally:                                     # what has gone is noted, also when the rest could not go now
            if gone:
                try:
                    made.change(folder, lambda e: _without(e, id_, r, gone))
                except made.NotWritten as x:
                    raise Refusal("read_only", made.file(), said=x)
                self.app.today.forget([p["preset"] for p in gone if p["preset"] not in left])
        return left

    # -- presets of the menu

    def allow(self, name, on):
        """Let a preset that was made in jxl-photo's menu run from here, or no longer."""
        t = self.app.today
        p, folder = t.by_name(name), t.folder
        if not p or on and not t.may_allow(p):
            raise Problem("err.gone")

        def put(e):
            e["steps"] = [s for s in e["steps"] if s["preset"] != name] + ([{"preset": name}] if on else [])

        def do():
            if on and len(made.known(folder)[0]["steps"]) >= made.MOST:
                raise Problem("make.why.many")
            try:
                made.change(folder, put)
            except made.NotWritten:
                raise Problem("sw.not_written")
        self._alone(do)
        t.refresh()


def _recipe(k, d):
    phone = convert.DEFAULTS["phone"]
    return {"masters": {"distance": d, "effort": convert.DEFAULTS["masters"]["e"], "check": True}, "pack": {"effort": convert.DEFAULTS["pack"]["e"]},
            "phone": {"distance": phone["d"], "effort": phone["e"], "size": phone["long"], "sharpen": phone["sharpen"]}}[k]


def _told(e, folder):
    """For the page. Where jxl-photo names nothing it is about its own file: no sentence ends at a colon."""
    return {"key": f"make.why.{e.why if e.why in WHY else 'failed'}", "what": e.what or e.file or toolkit.presets_file(folder), "file": e.file, "said": e.said}


# Every word of jxl-photo's, and five of the window's own: each has its sentence (make.why.*).
WHY = ("word", "value", "missing", "request", "command", "unreadable", "newer", "settings", "settings_delete", "settings_env", "not_empty", "not_a_folder",
       "not_readable", "read_only", "no_answer", "drive_root", "inside", "percent", "wizard", "busy", "again", "gone", "changed", "failed", "old", "other", "used", "many", "half")


def _make_folder(folder):
    os.makedirs(folder, exist_ok=True)


def _missing(folder):
    """The folders that are not there yet and that it needs, itself the last."""
    new, f = [], folder
    while not os.path.isdir(f) and os.path.dirname(f) != f:
        new.append(f)
        f = os.path.dirname(f)
    return new[::-1]


def _drop_list(f):
    """A list of this window's own, whose preset is gone."""
    if lines.norm(os.path.dirname(f)) == lines.norm(str(lists_dir())) and f.lower().endswith(".csv"):
        try:
            os.unlink(f)
        except OSError:
            pass


def _without(e, id_, r, gone):
    names = {p["preset"] for p in gone}
    e["steps"] = [s for s in e["steps"] if s["preset"] not in names]
    e["past"] += [{"task": p["task"], "source": r["source"], "output": p["output"]} for p in gone]
    rest = [p for p in r["parts"] if p["preset"] not in names]
    e["made"].pop(id_, None)
    if rest:
        e["made"][id_] = {**r, "parts": rest}


def _id(e):
    return str(max([0, *(int(i) for i in (*e["made"], *e["half"]) if i.isdecimal())]) + 1)


# --- the way in from Convert -------------------------------------------------------------------------------

def list_task(p):
    """The kind of work of a folder list that does again what this conversion did (lists.py), "" for none.
    Only the plain kinds, of which a list makes the very same: it knows no PNG of another depth, no profile out
    of a file, no other depth or packing of TIFFs that come back, none without its small preview, no sharpening by one's own
    numbers, no turned photos set upright, and no other name of the export folders; and which smaller copies as JXL are made
    Convert decides photo by photo."""
    o = p.opts
    if o.get("format") == "png" or o.get("icc") not in (None, "srgb", "own") or p.task == "jpeg" or p.task == "tiff" and (o.get("bits") or o.get("pack") or o.get("preview")) or \
            str(o.get("sharpen", "")).startswith("own_") or o.get("turned") or (getattr(p, "way", None) or {}).get("mark") or o.get("format") == "jxl" and o.get("long"):
        return ""
    kinds = {i.kind for i in p.items}
    task = {"masters": "archive_tiff", "pack": "archive_jpeg", "tiff": "restore_tiff"}.get(p.task) or ("derive_jxl" if p.opts.get("format") == "jxl" else "export_jpeg")
    return task if kinds == {{"archive_tiff": "tiff", "archive_jpeg": "jpeg"}.get(task, "jxl")} else ""


# What each kind of work of a folder list reads and writes, in the words of a preset.
DOES = {"archive_tiff": ("tiff", "jxl"), "archive_jpeg": ("jpeg", "jxl"), "derive_jxl": ("jxl", "jxl"), "export_jpeg": ("jxl", "jpeg"), "export_png": ("jxl", "png"), "restore_tiff": ("jxl", "tiff"), "recover_jpeg": ("jxl", "jpeg")}


def _looked_after(app, source, task):
    """Does a preset do this kind of work with this folder already, or with one around it?"""
    f = lines.norm(source)
    return any((p.get("origin"), p.get("dest")) == DOES.get(task) and r["src"] and lines._inside(f, lines.norm(r["src"])) for p in app.today.presets for r in p["rows"])


def offer(app):
    """{"name", "k"}: the folder the last conversion began with, when what it
    made can be kept up to date: masters of TIFFs, or packed JPEGs, in a folder
    of their own, and nobody looks after it yet. Not after a choice that a routine can't
    carry (convert.py: carried). Nor when something was left out as made
    from other photos here: a routine takes the whole folder. Else None."""
    r = app.run
    if not r or r.busy or not r.outputs or not r.plan.whole or r.plan.made or not convert.carried(app, r.plan) or toolkit.release(toolkit.own())[1]:
        return None
    if r.plan.way or r.plan.task not in ("masters", "pack"):       # in a way of its own, or another kind of work: a folder list of one line
        if any(getattr(r.plan, k, ()) for k in ("left", "notfor", "clash", "old")) or getattr(r, "kept", ()) or _looked_after(app, r.plan.source, list_task(r.plan)):
            return None                              # (photos were left out, and a list takes the whole folder; or somebody looks after it already)
        return {"name": os.path.basename(r.plan.source), "k": r.plan.task, "list": True} if list_task(r.plan) and os.path.dirname(r.plan.source) != r.plan.source else None
    kinds = {i.kind for i in r.plan.items if i.id in r.outputs}
    source = r.plan.source
    if not kinds & ({"tiff"} if r.plan.task == "masters" else {"jpeg"}) or lines._inside(lines.norm(r.plan.out), lines.norm(source)) or \
            app.today.owners([source]) or os.path.dirname(source) == source:
        return None
    return {"name": os.path.basename(source), "k": r.plan.task}


def _from_run(app):
    if not offer(app) or offer(app).get("list"):
        raise Problem("err.gone")
    p = app.run.plan
    col = app.col if app.col and app.col.is_folder and lines.norm(app.col.root) == lines.norm(p.source) else None
    return Draft(app, p.source, col, os.path.dirname(p.out), {p.task: p.out}, p.opts.get("d") if p.task == "masters" else None)


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_again(app):
    from .today import call_today
    return call_today(app, {})


def call_make(app, b):
    m, do = app.make, b.get("do")
    d = m.draft
    if m.doing and do:
        raise Problem("err.look_on")
    if do == "source" or do == "place" and not b.get("reset"):
        p = app.shell.pick_folder(str(b.get("title") or "")[:120])
        if not p:
            return {**m.public(), "cancelled": True}
        p = os.path.abspath(p)
        if work.inside(p):                           # it is emptied without asking
            raise Problem("work.not_out")
        if do == "source":
            m.begin(Draft(app, p))
    if do in ("place", "set", "make") and not d:
        raise Problem("err.gone")
    if do == "place":
        d.place, d.taken, m.trouble = os.path.dirname(d.source) if b.get("reset") else p, {}, None
        d.look()
    elif do == "set":
        m.trouble = None
        if b.get("part") in PARTS and type(b.get("on")) is bool:
            d.set(b["part"], b["on"])
        elif "d" in b:
            d.d = convert.clean_distance(b["d"])
            d.look()                                 # (above convert.MASTERS its folder has another name)
        else:
            raise ValueError("set")
    elif do == "make":
        if safe.look(app):                           # what the page says of film scans was by other settings
            raise Problem("run.changed", "", 409)
        m.make(b.get("sign"))
    elif do == "from_run":
        m.begin(_from_run(app))
    elif do == "drop":
        m.begin(None)
    elif do == "forget":
        m.forget(str(b.get("id")))
    elif do == "forget_half":
        m.forget_half(str(b.get("id")))
    elif do in ("allow", "disallow"):
        m.allow(str(b.get("name")), do == "allow")
    elif do == "heard":
        m.trouble = None
    return m.public()


def _place_of(app, b):
    """The folder a routine reads or fills, for Explorer."""
    p = app.today.by_name(str(b.get("name"))) or {}
    if not p.get("made"):
        return ""
    return p["made"]["output"] if b.get("which") == "output" else p["rows"][0]["src"] if p["rows"] else p["made"]["source"]


CALLS = (Call("make", call_make),)                   # (what writes asks itself whether anything goes on: _alone)
PLACES = (Place("make_file", lambda app, b: (app.make.trouble or {}).get("file"), "mark"), Place("routine", _place_of, "line"))
