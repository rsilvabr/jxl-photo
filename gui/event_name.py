"""An event got another name, and its JXLs lie in folders of their own that still have the
old one: every photo of it would be made again. After each look of Sync jxl-photo's own
command is asked for such events (`renamed --json --do look`, it only reads), the page asks
the person, and a press gives the folders the new name (`--do give`).

**Nothing is decided here.** Which JXL is whose, what goes along, what is set aside and what
is no offer: all of that the command says (jxl_photo.py, "A RENAMED EVENT"). It looks anew at
a press, and the disk is its only memory, so a press that was cut is finished by a second one.
What this module answers for:

    ask_of      every step and **every other line** that is known, for one that is forgotten can
                put the JXLs of another source under a wrong name. When one can't be read there
                is no offer. One whose folder is not there stops nothing: nothing comes from it now.
                It is built anew at the press, and must be the same.
    in_the_way  what keeps the command from a whole step (a disk that is away, two steps with one
                folder of JXLs): asked once more without it, to say it beside the event
    Events      the look behind the look of Sync (it holds nothing up, and goes with it), what
                the page shows, and what became of a press
    Press       the press, run by renamed.py like its own: one at a time, under the lock of Sync
    events.json which two folders are not one event, by the person's word; and the press that is
                at work, so that one whose window went away is in History

What is a step: a line whose photos go into the same folders below its output as they lie in
below its source, by the scripts' own plan (reach.py: "trees"), and that makes masters, packed
JPEGs, or copies of these. All else is one of the others: lines in other ways, of presets that
only the menu runs, of another jxl-photo folder whose presets this window knows, of routines
that were forgotten or cut, and lines that have left their list (jxl_places.py).
"""
import contextlib
import json
import os
import subprocess
import sys
import threading
import time

from . import aside, engine, jxl_places, lines, made, memory, paths, routine, stopping, switches, toolkit
from .calls import Call, Place, Problem

STEPS = 1000                                         # so many the command takes
UNREAD = {"today.why.list_gone", "today.why.list", "today.why.unread"}        # the lines of such a preset are not known
# Why there is no offer: said beside the event with a way on, because somebody can do something about it. All other
# reasons of the command stand only behind "Details".
WAY = ("name_too_long", "originals_aside", "new_exists", "too_few", "other_photo", "other_line", "many", "cloud", "unread", "in_use", "busy", "away", "shared_output")
# After these the same press can simply be tried again.
AGAIN = ("in_use", "busy", "unread", "cloud", "rename_failed", "stopped", "originals_aside", "name_too_long")
# The others: what they say is true, and nothing follows from it.
QUIET = ("not_proven", "below_too", "gone", "two", "old_exists", "inside", "network", "link", "name_not_openable", "no_record", "other_source", "from_jxl",
         "other_files", "place", "rename_failed", "half", "stopped")
WHY = {*WAY, *QUIET}                                 # all the command has (RENAMED_WHY)
WAIT = 180                                           # seconds that what is in hand has after Stop (a scan of 2 GB is read twice)
RATE = 1.2                                           # seconds for a master or a copy, until a press has shown it
SHOWN = 200                                          # names in one answer
PART = {"look": (0, .05), "compare": (.05, .55), "aside": (.55, .6), "names": (.6, .65), "notes": (.65, 1)}       # of the bar, by the words of the command
norm = lines.norm


class Unknown(Exception):
    """A line that is there and can't be read: a word of the page, and what it is about."""

    def __init__(self, key, what=""):
        super().__init__(key)
        self.word = {"key": key, "what": str(what)[:300]}


# --- what the command is asked ----------------------------------------------------------------

def kind_of(p):
    """Which of the command's kinds this preset makes; "" for all else."""
    if p.get("dest") != "jxl":
        return ""
    return {"tiff": "masters", "jxl": "copies"}.get(p.get("origin"), "packed" if p.get("origin") == "jpeg" and p.get("how") == "transcode_lossless" else "")


def _whole(p):
    """A path as the command takes it."""
    if not isinstance(p, str) or not os.path.isabs(p) or not os.path.splitdrive(p)[0] or p != p.strip() or ".." in p.replace("/", "\\").split("\\") or any(ord(c) < 32 for c in p):
        raise Unknown("ev.unknown.path", p)
    return os.path.normpath(p)


def _live(presets, usable=lambda p: True, off=lambda p: ()):
    """([(name, kind, source, output, on, is it a tree)] of every line of these presets, the words of those that can't be
    read). A line that writes to several folders comes once for each, one that writes to none with ""."""
    out, bad = [], []
    for p in presets:
        try:
            out += _lines_of(p, usable(p), set(off(p)))
        except Unknown as e:
            bad.append(e.word)
    return out, bad


def _lines_of(p, usable, off):
    if UNREAD & set(p["why"]) and (p.get("list") or "today.why.unread" in p["why"]):           # (a preset without a folder names none)
        raise Unknown("ev.unknown.list", p["name"])
    trees, out = p.get("trees") or [], []
    trees = trees if len(trees) == len(p["rows"]) else [None] * len(p["rows"])
    for r, x, k in zip(p["rows"], trees, lines.keys(p["rows"])):
        on, src = usable and k not in off, _whole(r["src"])
        x = x or _by_its_row(p, r, src)
        tree = x["tree"] and _whole(x["tree"])
        if tree and norm(tree) == norm(src):         # in place: it puts nothing into any other folder
            out.append((p["name"], "", src, "", on, False))
        elif tree and kind_of(p):
            out.append((p["name"], kind_of(p), src, tree, on, True))
        else:
            out += [(p["name"], "", src, f and _whole(f), on, False) for f in x["out"] or [""]]
    return out


def _by_its_row(p, r, src):
    """A line the scripts could not be asked about, because its folder is not there or they refuse the preset. One that goes from
    a folder into another says itself where it writes, and out of a folder that is not there nothing comes."""
    if r.get("dst"):
        return {"tree": "", "out": [r["dst"]]}
    if _gone(src):
        return {"tree": "", "out": []}
    raise Unknown("ev.unknown.line", p["name"])


def _folder_of(x):
    """The folder a line reads in: that of its photo, when it names one."""
    return os.path.dirname(x[2]) if x[2].lower().endswith(lines.PHOTO) and not os.path.isdir(x[2]) else x[2]


def _in(a, b):
    """Is folder a the folder b, or below it?"""
    return (a + "\\").startswith(b.rstrip("\\") + "\\")


def _same_way(a, b):
    """Two lines (source, output): do they put a photo that both read into the same place? One of them may be about a
    folder below the other's."""
    for (s, o), (s2, o2) in ((a, b), (b, a)):
        if o and o2 and _in(s, s2) and _in(o, o2) and s[len(s2.rstrip("\\")):] == o[len(o2.rstrip("\\")):]:
            return True
    return False


def _gone(folder):
    """Is the folder a line reads not there: moved, or its disk is away? A drive of the network is not asked: one that is
    off takes half a minute to say so."""
    import ctypes
    drive = os.path.splitdrive(folder)[0]
    if drive[1:] == ":" and ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 1:
        return True
    if drive[1:] != ":" or ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4:
        return False
    try:
        os.lstat(folder)
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError:
        pass
    return False


def _other_kits(folder):
    """The other jxl-photo folders this window knows whose presets stand in another file than this one's. Unknown."""
    try:
        known = {"own", *made._load(), *switches._load()}
    except (made.Unread, switches.Unread):
        raise Unknown("ev.unknown.notes") from None
    seen, out = {norm(toolkit.presets_file(folder))}, []
    for k in sorted(known):
        k = toolkit.own() if k == "own" else k
        if not os.path.isdir(k) or toolkit.release(k)[1]:
            continue                                 # (gone: what its lines have made is in jxl_places)
        f = toolkit.presets_file(k)
        if norm(f) not in seen and os.path.lexists(f):
            seen.add(norm(f))
            out.append(k)
    return out


def _remembered():
    """[(source, output)] of lines that no list names any more, or not yet: routines that were forgotten, cut or belong to
    another jxl-photo folder, and what a line of a list has put JXLs into (jxl_places.py). Not what Convert has made:
    that is no line, nobody makes it again."""
    try:
        notes = made._load()
        places = jxl_places.read()["places"]
    except (made.Unread, OSError, ValueError):
        raise Unknown("ev.unknown.notes") from None
    out = []
    for e in notes.values():
        out += [(x["source"], x["output"]) for x in e["past"]]
        for r in e["made"].values():                 # (the copies are made from what comes before them)
            out += [(r["source"] if p["task"] != "derive_jxl" else r["parts"][0]["output"], p["output"]) for p in r["parts"]]
        out += [(p["source"], p["output"]) for r in e["half"].values() for p in r["parts"]]
    out += [(s["src"], os.path.join(p["folder"], s["to"]) if s["to"] else p["folder"]) for p in places for s in p["of"] if s["by"] and s["src"]]
    return out


def ask_of(today):
    """{"steps", "others": what the command is asked; "names": {a step's id: its preset}; "blame": {a source: the presets
    that read it}; "beside": {a folder: the presets that make other files of what lies in it}; "menu": those that are never
    run from here; "away": [(its preset or "", source, output)] of lines whose folder is not there: nothing comes from
    them now, so they stop nothing, but packed JPEGs that say nothing of their photo can be theirs; "unknown": the word of a line
    that can't be read, or None. With one the command may still look (it only reads), but nothing is offered}."""
    nothing = {"steps": [], "others": [], "names": {}, "blame": {}, "beside": {}, "menu": [], "away": [], "unknown": None}
    with today.lock:
        presets, folder = list(today.presets), today.folder
        usable = {p["name"] for p in presets if not today.why(p)}
        off = {p["name"]: today.off_keys(p) for p in presets}
    live, bad = _live(presets, lambda p: p["name"] in usable, lambda p: off[p["name"]])
    key = lambda x: (norm(x[2]), norm(x[3]), x[1])
    trees = {}
    for x in live:
        if x[5]:                                     # (one line in two presets is one step; on, when one of them is)
            had = trees.get(key(x))
            trees[key(x)] = x if not had or x[4] and not had[4] else had
    # (Copies are made from the output of another step: whether that is there is that one's question.)
    here = {k for k, x in trees.items() if k[2] == "copies" or not _gone(x[2])}
    trees = {k: x for k, x in trees.items() if k in here or any(j != k and j[2] != "copies" and _in(k[0], j[0]) for j in here)}
    # A line for one event beside one for all of them names the event itself, and does not follow it: one of the others.
    part = lambda k: any(j != k and k[0] != j[0] and k[1] != j[1] and _in(k[0], j[0]) and _in(k[1], j[1]) for j in trees)
    steps = {k: x for k, x in trees.items() if not part(k)}
    first = {k[1] for k in steps if k[2] != "copies"}
    steps = {k: x for k, x in steps.items() if k[2] != "copies" or k[0] in first}
    if not steps:
        return nothing
    if len(steps) > STEPS:
        return {**nothing, "unknown": Unknown("ev.unknown.many").word}
    others, away = {}, []

    def other(name, src, dst):
        """One of the others. Where its folder is not there it stops nothing, but for one of these very photos: a list that
        names the event, by the name it had."""
        if not any(k[2] != "copies" and _in(norm(src), k[0]) for k in steps) and _gone(src):
            away.extend([(name, src, dst)] if dst and (name, src, dst) not in away else [])
        else:
            others.setdefault((norm(src), norm(dst) if dst else ""), (src, dst))
    for x in live:
        if not (x[5] and key(x) in steps):
            other(x[0], _folder_of(x), x[3])
    try:
        for k in _other_kits(folder):
            more, worse = _live(_read(k)["presets"])
            bad += worse
            for x in more:
                if not (x[5] and key(x) in steps):   # (the very same line is no other one)
                    other("", _folder_of(x), x[3])
        for src, dst in _remembered():
            a = norm(src), norm(dst)
            if os.path.isabs(src) and os.path.isabs(dst) and not any(_same_way(a, k[:2]) for k in (*steps, *others)):
                other("", _whole(src), _whole(dst))
    except Unknown as e:
        bad.append(e.word)
    blame, beside = {}, {}
    for x in live:
        if not (x[5] and key(x) in steps):
            blame.setdefault(norm(_folder_of(x)), []).append(x[0])
            if x[4] and x[3]:
                beside.setdefault(norm(x[2]), []).append(x[0])
    unique = lambda d: {k: list(dict.fromkeys(v)) for k, v in d.items()}
    return {"steps": [{"id": str(n), "kind": x[1], "source": x[2], "output": x[3], "on": x[4]} for n, x in enumerate(steps.values())],
            "others": [{"source": a, "output": b} for a, b in others.values()], "names": {str(n): x[0] for n, x in enumerate(steps.values())}, "blame": unique(blame), "beside": unique(beside), "menu": sorted({p["name"] for p in presets} - usable), "away": away, "unknown": bad[0] if bad else None}


# --- what need not be asked --------------------------------------------------------------------------
#
# The command holds every step against every other one: with some hundred lines of one folder each that takes minutes.
# An event with another name shows in the folders' names alone: a folder of JXLs whose folder of photos is gone.

def _local(folder):
    """A disk of this computer that is there? Of all others the command says why it does not look."""
    import ctypes
    drive = os.path.splitdrive(folder)[0]
    return drive[1:] == ":" and ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") in (2, 3, 5, 6)


def _with_jxls(top):
    """The folders below `top` in which JXLs lie, as paths below it. OSError: one can't be looked into."""
    todo = [""] if os.path.lexists(aside.long(top)) else []
    while todo:
        rel, some = todo.pop(), False
        with os.scandir(aside.long(os.path.join(top, rel))) as it:
            for e in it:
                if e.is_dir(follow_symlinks=False):
                    todo += [] if e.is_junction() else [os.path.join(rel, e.name)]
                else:
                    some = some or e.name.lower().endswith(".jxl")
        if some and rel:
            yield rel


def only_what_can(ask, gone):
    """The same question with those steps alone in which an event can have another name, the rest among the others; None: there
    is none. gone: a folder of photos is not there that has JXLs, so that a run would make them again; else also where only
    notes can be missing. In every doubt a step stays, and so do all that meet one that stays."""
    first = {norm(s["output"]): s["source"] for s in ask["steps"] if s["kind"] != "copies"}
    source = lambda s: first.get(norm(s["source"]), s["source"]) if s["kind"] == "copies" else s["source"]

    def can(s):
        try:
            return not (_local(s["output"]) and _local(source(s))) or any(not gone or not os.path.lexists(aside.long(os.path.join(source(s), rel))) for rel in _with_jxls(s["output"]))
        except OSError:
            return True
    of = {s["id"]: (norm(source(s)), norm(s["output"])) for s in ask["steps"]}
    new = stay = {s["id"] for s in ask["steps"] if can(s)}
    while new:
        meet = lambda i, new=new: any(_in(a, b) or _in(b, a) for j in new for a, b in zip(of[i], of[j]))
        new = {i for i in of if i not in stay and meet(i)}
        stay = stay | new
    if not stay:
        return None
    return {**ask, "steps": [s for s in ask["steps"] if s["id"] in stay], "others": [*ask["others"], *({"source": s["source"], "output": s["output"]} for s in ask["steps"] if s["id"] not in stay)]}


def _read(kit):
    from . import today
    r = today.read_presets(kit)
    if r.get("error"):
        raise Unknown("ev.unknown.kit", kit)
    return r


def words(ask, **more):
    """The line the command reads."""
    return json.dumps({"schema": 1, "steps": ask["steps"], "others": ask["others"], **more}).encode("ascii") + b"\n"


def run(child, data, heard):
    """Gives the command its words and hears it to its end: (its last word, or None when it had none)."""
    def give():                                      # (a pipe holds little: it reads while it is written)
        with contextlib.suppress(OSError, ValueError):
            child.p.stdin.write(data)
            child.p.stdin.close()
    threading.Thread(target=give, daemon=True, name="event words").start()
    last = None
    for line in child.p.stdout:
        try:
            d = json.loads(line)
        except ValueError:                           # cut in the middle
            break
        if "done" in d:
            last = d
        elif "at" in d:
            heard(d)
    child.p.wait(60)
    return last if isinstance(last, dict) and last.get("schema") == 1 and type(last.get("done")) is bool else None


# --- what is kept --------------------------------------------------------------------------------

def _entry(d, kit):
    """The part of one jxl-photo folder, whatever stands there."""
    e = (d.get("folders") if isinstance(d.get("folders"), dict) else {}).get(kit)
    e = e if isinstance(e, dict) else {}
    two = lambda x: isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k] for k in ("old", "new")) and type(x.get("at")) in (int, float)
    out = {"no": [{**x, **{k: x[k] if isinstance(x.get(k), str) else "" for k in ("why", "c")}} for x in e.get("no", ()) if two(x)] if isinstance(e.get("no"), list) else []}      # why: "", they are other photos; else the reason that is not to be said again, and c, its place
    if two({"old": "-", **e["open"]} if isinstance(e.get("open"), dict) else None) and isinstance(e["open"].get("run"), str):
        out["open"] = e["open"]
    for k in ("did", "rate"):
        if type(e.get(k)) in (int, float) and e[k] > 0:
            out[k] = e[k]
    return out


def notes(kit):
    return _entry(paths.read_json(paths.events_file()), kit)


def note(kit, change):
    """change(the entry), written. OSError: it could not be."""
    def put(d):
        d = d if isinstance(d.get("folders"), dict) else {"schema": 1, "folders": {}}
        e = _entry(d, kit)
        change(e)
        d["folders"][kit] = e
        return d
    if not paths.update_json(paths.events_file(), put, lambda: {"schema": 1, "folders": {}}):
        raise OSError(f"{paths.events_file()} could not be written")


def _stamp():
    try:
        s = os.stat(paths.events_file())
        return s.st_mtime_ns, s.st_size
    except OSError:
        return None


def _pair(x):
    return norm(x["old"]) if x["old"] else "", norm(x["new"])


# --- the press ---------------------------------------------------------------------------------------

class Press:
    """What renamed.py runs, one at a time: here one command. Stop, and a window that closes, let it finish
    the step in hand: before the first folder has its name nothing has changed, after it all of them get it."""
    of, todo, jxls = "event", (), ()

    def __init__(self, events, kit, folder, offer, ask, again, tell):
        self.events, self.kit, self.folder, self.offer, self.ask, self.again, self.tell = events, kit, folder, offer, ask, again, tell
        self.name, self.n, self.at = offer["b"], offer["photos"], time.time()
        self.dir = routine.new_folder(routine.runs_dir(), "event")
        self.phase, self.done, self.sum, self.x = "look", 0, 0, 0.0
        self.child, self.stop_, self.stopping, self.killed, self.hand = None, None, False, False, threading.Lock()
        self.answer, self.spent, self.masters = None, 0.0, 0

    def run(self):
        self.stop_, log = stopping.Stop(), open(self.dir / "screen_1.log", "wb")      # noqa: SIM115
        try:
            env = {**routine.run_env(self.folder, aside.logs_of(self.folder)), stopping.NAME: self.stop_.name}
            with self.hand:
                if self.stopping:
                    self.answer = {"done": False, "why": "stopped", "path": ""}
                    return
                self.child = engine.Child(engine.event_cmd(self.folder, "give"), env=env, cwd=self.folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)
            self.answer = run(self.child, words(self.ask, old=self.offer["old"], new=self.offer["new"]), self._heard)
        finally:
            with self.hand:
                c, self.child = self.child, None
                if c:
                    c.kill()
                    c.done()
                self.stop_.close()
                log.close()
            self.spent = time.time() - self.at
            with contextlib.suppress(OSError):
                (self.dir / "answer.json").write_text(json.dumps(self.answer, indent=1), "utf-8")

    def _heard(self, d):
        phase, n, of = str(d["at"]), d.get("n") or 0, d.get("of") or 0
        self.phase = phase if phase in PART else self.phase
        self.done, self.sum = n, of
        a, b = PART[self.phase]
        self.x = max(self.x, a + (b - a) * (min(1.0, n / of) if of else 0))
        if phase == "notes":
            self.masters = max(self.masters, n)
        self.tell()

    def stop(self):
        with self.hand:
            if self.stopping:
                return
            self.stopping = True
            if self.child:
                self.stop_.set()
                t = threading.Timer(WAIT, self._kill)
                t.daemon = True
                t.start()

    def _kill(self):
        with self.hand:
            if self.child:
                self.killed = True
                self.child.kill()

    def public(self):
        return {"phase": self.phase, "a": self.offer["a"], "b": self.offer["b"], "x": self.x}

    def result(self):
        """For the page and for History, in the words of the command."""
        r, o = self.answer or {}, self.offer
        at = where(self.ask, r, o["old"], o["new"])
        number = lambda k, d=None: v if type(v := (d if d is not None else r).get(k)) is int else 0
        aside_ = r["aside"] if isinstance(r.get("aside"), dict) else {}
        some = lambda x: [str(f) for f in x[:SHOWN]] if isinstance(x, list) else []
        return {"of": "event", "n": {}, "finish": o["unfinished"], "at": self.at, "spent": self.spent, "a": o["a"], "b": o["b"], "old": o["old"], "new": o["new"],
                "done": r.get("done") is True, "why": "" if r.get("done") else "ended" if not r else r["why"] if r.get("why") in WHY else "failed", "path": at["c"], "s": at["s"], "d": at["d"], "blame": at["names"], "line": at["line"], "folders": at["folders"], "error": str(r.get("error") or "")[:600],
                "changed": bool(r.get("changed", not r or r.get("why") not in WHY)), "already": r.get("already") is True, "same": number("same"), "lone": number("lone"),
                "aside": {"n": number("n", aside_), "jxls": number("jxls", aside_), "folders": some(aside_.get("folders") or r.get("folders"))},
                "notes": {k: v for k, v in r["notes"].items() if type(v) is int} if isinstance(r.get("notes"), dict) else {},
                "not_told": number("not_told"), "names": some(r.get("not_told_photos")), "unfinished": str(r.get("unfinished") or "")[:300],
                "kept": some(r.get("kept")), "steps": [{"name": self.ask["names"].get(str(s.get("id")), ""), "kind": s.get("kind"), "folder": s.get("folder")} for s in r.get("steps") or () if isinstance(s, dict)],
                "stopped": self.stopping, "log": str(self.dir / "screen_1.log")}


# --- the look, and what the page shows ----------------------------------------------------------------------

class Events:
    def __init__(self, app):
        self.app = app
        self.lock = threading.RLock()                # held for an instant, and nobody waits for that of Sync in it: Sync holds its own when it comes here (drop)
        self.turn, self.n, self.on, self.child, self.thread = 0, 0, False, None, None
        self.found = None                            # {"id", "kit", "mark", "ask", "names": of the look before it, "offers", "not", "rest"}
        self.did, self.closed, self.seen = None, False, _stamp()      # did: what became of the last press
        self.last, self.rev, self.names = 0, 0, None         # last: the number (turn) of the last look that has ended; rev: which of two words to the page is the later one; names: of the last look of Sync

    @property
    def today(self):
        return self.app.today

    def kit(self):
        return os.path.normcase(toolkit.known_as(self.today.folder))

    # -- the look

    def drop(self):
        """A look or a run begins: what the last look has led to holds no more."""
        if self._stop():
            self.tell()

    def _stop(self, keep=False):
        """No look goes on from here. keep: what the last one found stays for now."""
        with self.lock:
            was = self.on or self.found and not keep
            self.turn += 1
            self.last, self.on, self.found = self.turn, False, self.found if keep else None
            if self.child:
                self.child.kill()                    # it only reads
        return was

    def looked(self, names, keep=False):
        """A look of Sync has ended (names: its presets; None: the quick one). Nobody waits for this one, and it
        never spoils the end of that."""
        try:
            self._begin(names, keep)
        except Exception as e:                       # noqa: BLE001
            print(f"event names: {type(e).__name__}: {e}", file=sys.stderr)
            self.thread = None
            self._stop(keep)                         # nobody waits for one that has not begun

    def _begin(self, names, keep=False):
        t, self.names = self.today, names
        if self.closed or t.closed or self.app.closing or not t.folder:
            return
        self._stop(keep)
        if not toolkit.names_events(t.folder):       # (an older jxl-photo: nobody waits for it)
            return
        with self.lock:
            self.turn += 1                           # (more than "last", until it is over)
            self.on, turn = True, self.turn
            self.thread = threading.Thread(target=self._look, args=(turn, names, t.folder, keep), daemon=True, name="event names")
            self.thread.start()
        self.tell()

    def recheck(self):
        """Something was switched, or a list was read that is another one now: the same question again. After a run
        there is none until somebody looks."""
        f, t = self.found, self.today
        if f and f["kit"] == self.kit() and f["mark"] != self._mark() and f["touched"] == t.touched and not (t.busy or t.quick.on or self.app.renamed.holds):
            self.looked(f["names"])

    def _look(self, turn, names, folder, gone):
        """gone: somebody waits, so only what a run would make again is asked, and of the rest what was found before stays."""
        about, found = {"kit": os.path.normcase(toolkit.known_as(folder)), "names": names, "touched": dict(self.today.touched)}, None
        try:
            with contextlib.suppress(OSError):
                self.cut()
            mark, ask, before = self._mark(), ask_of(self.today), self.now() if gone else None
            if ask["steps"]:
                q = only_what_can(ask, gone)
                said = self._ask(turn, folder, q) if q else {"offers": [], "not": [], "rest": []}
                found = {**about, "mark": mark, "at": time.time(), "ask": ask, **(with_the_rest(said, before, q) if before else said)}
            elif ask["unknown"]:
                found = {**about, "mark": mark, "at": time.time(), "ask": ask, "offers": [], "not": [], "rest": [ask["unknown"]]}
        except Exception as e:                       # noqa: BLE001 (a look of Sync that went well stays one)
            if turn == self.turn:
                print(f"event names: {type(e).__name__}: {e}", file=sys.stderr)
                found = {**about, "mark": self._mark(), "at": time.time(), "ask": None, "offers": [], "not": [], "rest": [{"key": "ev.unknown.broken", "what": str(e)[:300]}]}
        with self.lock:
            if turn != self.turn or self.closed:
                return
            self.n += 1
            self.found, self.on, self.last = found and {"id": self.n, **found}, False, turn
        self.tell()

    def _ask(self, turn, folder, ask):
        """What the look has found; and of steps with something in the way, which events would be asked about."""
        r = self._hear(turn, folder, ask)
        out, seen = read_look(r, ask, notes(os.path.normcase(toolkit.known_as(folder))).get("rate") or RATE), {}
        todo, done = [(ask, d) for d in r["doubts"]], 0
        while todo:
            now, d = todo.pop(0)
            for q, why in in_the_way(now, d) if done < 8 else ():
                r, done = self._hear(turn, folder, q), done + 1
                if now is ask:                       # it is looked for all the same: then this is no place where nobody does
                    out["rest"] = [x for x in out["rest"] if x.get("new") or (x["why"], x["c"]) != (d["why"], aside.plain(d["path"]))]
                for x in beside(r, {**ask, "steps": ask["steps"]}, why, len(seen)):
                    seen.setdefault(_pair(x), x)
                todo += [(q, e) for e in r["doubts"] if set(e["steps"]) & set(d["steps"])]
        have = {_pair(x) for k in ("offers", "not") for x in out[k] if x.get("new")}
        return {**out, "not": [*out["not"], *(x for p, x in seen.items() if p not in have)]}

    def _hear(self, turn, folder, ask):
        c = engine.Child(engine.event_cmd(folder, "look"), low=True, env=routine.run_env(folder, paths.logs_dir()), cwd=folder,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            with self.lock:
                if turn != self.turn:
                    return {"pairs": [], "unfinished": [], "doubts": []}
                self.child = c
            r = run(c, words(ask), lambda d: None)
        finally:
            with self.lock:
                self.child = None if self.child is c else self.child
            c.kill()
            c.done()
        if not r or not r["done"]:
            raise RuntimeError((r or {}).get("error") or f"exit {c.p.returncode}")
        return r

    def ask_now(self):
        """The question before a run is opened: it is asked now, whatever was known a moment ago, for a folder gets its name in
        Explorer and tells nobody. The number of that look: "Start" waits until it, or a later one, is over."""
        if not (self.today.busy or self.today.quick.on or self.app.renamed.holds):
            self.looked(self.names, keep=True)
        return self.turn

    def _mark(self):
        """What the look went by, in one word: another one, and nothing it said holds."""
        t = self.today
        with t.lock:
            return routine._sum([t.folder, [[p["name"], p.get("sum"), (p.get("list") or {}).get("at"), sorted(p["why"]), sorted(t.off_keys(p))] for p in t.presets], sorted(t.touched.items())])

    def now(self):
        """What the last look found, as long as it holds, without what the person has answered; else None."""
        f = self.found
        if not f or f["kit"] != self.kit() or f["mark"] != self._mark():
            return None
        n = notes(f["kit"])
        if n.get("did", 0) > f["at"]:                # another window's press: a look of its own says how it is now
            return None
        no, hid = {_pair(x) for x in n["no"] if not x["why"]}, {(_pair(x), (x["why"], x["c"])) for x in n["no"]}
        other = lambda o: bool(o.get("new")) and _pair(o) in no
        return {**f, "offers": [o for o in f["offers"] if o["unfinished"] or not other(o)], "not": [o for o in f["not"] if not other(o) and not (o.get("new") and (_pair(o), why_of(o)) in hid)], "rest": [o for o in f["rest"] if not other(o)]}

    # -- the person's answers

    def no(self, b):
        """They are other photos: that pair is asked no more. Or a reason why it can't be offered is not to be said again:
        that reason, never the offer, and no other reason."""
        o = self._offer(b, "not")
        if o.get("unfinished"):
            raise Problem("rn.changed")
        why, c = why_of(o)
        x = {"old": o["old"], "new": o["new"], "a": o["a"], "b": o["b"], "at": time.time(), "why": why, "c": c}
        self._note(self.kit(), lambda e: e.update(no=[y for y in e["no"] if (_pair(y), y["why"], y["c"]) != (_pair(x), why, c)] + [x]))

    def ask_again(self, b):
        """That is taken back; the next look asks again, and one that still holds at once."""
        x, why, c = {"old": str(b.get("old")), "new": str(b.get("new"))}, str(b.get("why") or ""), str(b.get("c") or "")
        self._note(self.kit(), lambda e: e.update(no=[y for y in e["no"] if (_pair(y), y["why"], y["c"]) != (_pair(x), why, c)]))

    def _note(self, kit, change):
        try:
            note(kit, change)
        except OSError as e:
            raise Problem("rn.no_notes", str(e)[:200]) from None
        self.seen = _stamp()
        self.tell()

    def _offer(self, b, *more):
        f = self.now()
        o = next((o for k in ("offers", *more) for o in f[k] if o.get("k") and o["k"] == b.get("k")), None) if f and type(b.get("id")) is int and f["id"] == b["id"] else None
        if not o:
            raise Problem("rn.changed")
        return o

    # -- a press (renamed.py holds the lock of Sync, and nobody else is at it)

    def press(self, b, tell):
        t, o = self.today, self._offer(b)
        f = self.found
        self._stop(keep=True)
        t.read()                                     # (somebody may have changed a preset or a list since)
        ask = ask_of(t)
        if ask["unknown"]:
            raise Problem(ask["unknown"]["key"], ask["unknown"]["what"])
        same = lambda a: [a["steps"], sorted(a["others"], key=str)]
        if same(ask) != same(f["ask"]):
            f["mark"] = ""                           # it is asked anew (watched)
            self.tell()
            raise Problem("rn.changed")
        names, kit = f["names"], self.kit()
        job = Press(self, kit, t.folder, o, ask, (lambda: t.quick.start()) if names is None else (lambda: t.start(names)), tell)
        note(kit, lambda e: e.update(open={"old": o["old"] or o["new"], "new": o["new"], "a": o["a"], "b": o["b"], "at": time.time(), "run": jxl_places.new_run()}))
        self.seen, self.did = _stamp(), None
        return job

    def not_begun(self, job):
        """Its thread could not start: nothing is at work, and nothing was cut."""
        with contextlib.suppress(OSError):
            note(job.kit, lambda e: e.pop("open", None))

    def over(self, job, end):
        """That press has ended; the lock is still held. Is a look to follow?"""
        from . import convert
        if end.get("broken"):
            end.update(done=False, why="ended", changed=True, error=end["broken"])
        try:
            note(job.kit, lambda e: (e.pop("open", None), e.update({"did": time.time()} if end["changed"] else {}, **({"rate": min(30.0, max(.2, job.spent / job.masters))} if end["done"] and job.masters >= 5 else {}))))
        except OSError as e:
            print(f"event names: {e}", file=sys.stderr)
        convert.forget([], [os.path.join(s["output"], os.path.relpath(p, s["source"])) for s in job.ask["steps"] for p in (end["old"], end["new"]) if p and _in(norm(p), norm(s["source"]))])
        again = end["changed"] or end["done"] or end["why"] in ("gone", "ended", "failed", "half", "not_proven")
        with self.lock:
            self.seen, self.did = _stamp(), end
            f = self.found
            if f and not again and end["why"] not in AGAIN:        # the press has read more than the look: this one is no offer
                o = next((o for o in f["offers"] if o["k"] == job.offer["k"]), None)
                self.found = {**f, "offers": [x for x in f["offers"] if x is not o]}
        self.app._keep(memory.of_event, end, toolkit.known_as(job.folder))
        self.tell()
        return again

    def cut(self):
        """A press whose window went away: into History, once."""
        d = paths.read_json(paths.events_file())
        for kit in d["folders"] if isinstance(d.get("folders"), dict) else ():
            x = _entry(d, kit).get("open")
            if x and not jxl_places.alive(x["run"]):
                got = []
                note(kit, lambda e, x=x, got=got: got.append(e.pop("open")) if e.get("open") == x else None)
                if got:
                    self.app._keep(memory.of_event, {"at": x["at"], "spent": 0.0, "a": str(x.get("a") or x["old"]), "b": str(x.get("b") or x["new"]), "old": x["old"], "new": x["new"], "done": False, "why": "cut", "changed": True}, kit)

    def close(self):
        self.closed = True
        with self.lock:
            self.turn += 1
            if self.child:
                self.child.kill()
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(10)

    # -- for the page

    def watched(self):
        """Another window has answered, or pressed: said here, too. And a list that was read anew on some other way."""
        self.recheck()
        s = _stamp()
        if s != self.seen:
            self.seen = s
            self.tell()

    def public(self):
        with self.lock:                              # (before it is read: whoever changes something tells it afterwards, with a later number)
            self.rev += 1
            rev = self.rev
        f, d = self.now(), self.did
        told = lambda o: {k: v for k, v in o.items() if k not in ("old", "new")}
        return {"on": self.on, "rev": rev, "over": self.last, "id": f["id"] if f else 0, "offers": [told(o) for o in f["offers"]] if f else [], "not": [told(o) for o in f["not"]] if f else [], "rest": [told(o) for o in f["rest"]] if f else [],
                "did": d and {k: v for k, v in d.items() if k not in ("log", "old", "new", "n", "of")},
                "no": [{"old": x["old"], "new": x["new"], "a": str(x.get("a") or x["old"]), "b": str(x.get("b") or x["new"]), "why": x["why"], "c": x["c"]} for x in notes(self.kit())["no"]]}

    def tell(self):
        try:
            self.app.notify({"t": "event", **self.public()})
        except Exception as e:                       # noqa: BLE001 (an error on the way there never touches what is running)
            print(f"event names: {type(e).__name__}: {e}", file=sys.stderr)


def why_of(o):
    """The reason of a line about an event and the place it is about, ("", "") for an offer."""
    return o.get("why") or o.get("key") or "", str(o.get("c") or o.get("what") or "") if o.get("why") or o.get("key") else ""


def with_the_rest(said, before, q):
    """What an earlier look has found in the steps that were not asked this time: missing notes, and where nobody looks."""
    asked = [norm(x) for s in (q["steps"] if q else ()) for x in (s["source"], s["output"])]
    new = lambda c: not c or not any(_in(norm(c), x) for x in asked)
    left = [{**o, "k": f"o{n}"} for n, o in enumerate(before["offers"]) if o.get("notes") and new(o["new"])]
    return {**said, "offers": [*said["offers"], *left], "rest": [*said["rest"], *(x for x in before["rest"] if not x.get("new") and new(x.get("c")))]}


# The way on is the new name by hand, in Explorer: then the page names the folders.
HAND = ("too_few", "shared_output")


def where(ask, e, old="", new=""):
    """What a reason of the command is about: {"c": the place, "s": its preset, "names": the presets to blame for another line,
    "line": which kind of other line, "d": the folder with the JXLs of all events, where one of them is to leave it, "folders": those of the event that still have the old name}."""
    c, names, line = str(e.get("path") or ""), [], ""
    at = norm(c) if c else ""
    if c and e.get("why") == "other_line":
        names = ask["blame"].get(at, [])
        line = "reads" if any(_in(at, norm(s["output"])) for s in ask["steps"]) else "own" if names and any(s["kind"] != "copies" and _in(at, norm(s["source"])) for s in ask["steps"]) else "other"
    its = next((s["output"] for s in ask["steps"] if at and at != norm(s["output"]) and _in(at, norm(s["output"]))), "") if e.get("why") == "new_exists" else ""
    s = ask["names"].get(str(e.get("step"))) or next((ask["names"][s["id"]] for s in ask["steps"] if at and _in(at, norm(s["output"]))), "")
    return {"c": aside.plain(c) if c else "", "s": s, "d": its, "names": names, "line": line, "folders": old_folders(ask, old, new) if e.get("why") in HAND or line == "other" else []}


def old_folders(ask, old, new):
    """The JXL folders of an event that have its old name, in every step of its photos."""
    if not old:
        return []
    its = [s for s in ask["steps"] if s["kind"] != "copies" and _in(norm(new), norm(s["source"]))]
    out = {norm(s["output"]): s["output"] for s in its}
    rel = os.path.relpath(old, its[0]["source"]) if its else ""
    out.update({norm(s["output"]): s["output"] for s in ask["steps"] if s["kind"] == "copies" and norm(s["source"]) in out})
    return [f for f in (os.path.join(d, rel) for d in out.values()) if rel and os.path.isdir(f)]


def called(path, source):
    """The event as the page names it: its folder below the source."""
    rel = os.path.relpath(path, source) if path else ""
    return rel if rel and not rel.startswith("..") else path


def without(ask, ids):
    """The same question without these steps, and without the copies that are made from them; None: nothing is left to ask."""
    steps = [s for s in ask["steps"] if s["id"] not in ids]
    first = {norm(s["output"]) for s in steps if s["kind"] != "copies"}
    steps = [s for s in steps if s["kind"] != "copies" or norm(s["source"]) in first]
    return {**ask, "steps": steps} if first else None


def in_the_way(ask, d):
    """The command looks at no event of a step when something of that step is not right. For what a person can do something
    about, the question without that: [(the question, the reason as it is said beside the event)]."""
    its, at = [s for s in ask["steps"] if s["id"] in d["steps"]], norm(d["path"]) if d["path"] else ""
    if d["why"] == "away":                           # a folder of JXLs on a disk that is not there
        far = [s for s in its if norm(s["output"]) == at]
        q = without(ask, {s["id"] for s in far}) if far else None
        return [(q, {"why": "away", "path": far[0]["output"], "step": far[0]["id"]})] if q else []
    if d["why"] != "shared_output":
        return []
    meet = lambda a, b: a is not b and (_in(norm(a["output"]), norm(b["output"])) or _in(norm(b["output"]), norm(a["output"])))
    both = [s for s in its if any(meet(s, o) for o in ask["steps"])]
    mates = [o for o in ask["steps"] if o not in its and any(meet(s, o) for s in its)]
    why = {"why": "other_line", "path": mates[0]["source"]} if mates else {"why": "shared_output", "path": d["path"], "of": [ask["names"][s["id"]] for s in both]}
    out = [without(ask, {o["id"] for o in (*both, *mates) if o is not s}) for s in both[:3]]
    return [(q, why) for q in out if q]


def beside(r, ask, why, n):
    """[the line] for each event that a look without what is in the way has found."""
    out = []
    for p in r["pairs"]:
        if p["same"] > 0:
            source = next((s["source"] for s in ask["steps"] if s["kind"] != "copies" and _in(norm(p["new"]), norm(s["source"]))), os.path.dirname(p["new"]))
            x = {"k": f"w{n + len(out)}", "a": called(p["old"], source), "b": called(p["new"], source), "old": p["old"], "new": p["new"], "why": why["why"], **where(ask, why, p["old"], p["new"])}
            out.append({**x, "names": why.get("of") or x["names"]})
    return out


def read_look(r, ask, rate):
    """{"offers": what can be pressed, "not": what can't, with a way on, "rest": the other reasons, "doubts": the command's
    own, for in_the_way} from the answer to a look."""
    by, offers, no, rest = {s["id"]: s for s in ask["steps"]}, [], [], []
    name = lambda i: ask["names"].get(i, "")

    def why(e, **more):
        x = {**more, "why": e["why"], **where(ask, e, more.get("old", ""), more.get("new", ""))}
        (no if e["why"] in WAY and (more or e["why"] == "many") else rest).append(x)       # (without two names nobody knows of an event)

    for n, p in enumerate(r["pairs"]):
        of = [s for s in ask["steps"] if s["kind"] != "copies" and _in(norm(p["new"]), norm(s["source"]))]
        source = of[0]["source"] if of else os.path.dirname(p["new"])
        two = {"k": f"p{n}", "a": called(p["old"], source), "b": called(p["new"], source), "old": p["old"], "new": p["new"]}
        if p["stop"]:
            why({"why": p["stop"], "path": p.get("path"), "step": p.get("step")}, **two)
            continue
        steps = [{"name": name(s["id"]), "kind": s["kind"], "jxls": s["jxls"], "lone": s.get("lone", 0), "named": s["named"], "folder": s["folder"], "to": os.path.join(by[s["id"]]["output"], os.path.relpath(p["new"], source))} for s in p["steps"]]
        its = {norm(source), *(norm(by[s["id"]]["output"]) for s in p["steps"])}
        left = list(dict.fromkeys(name(i) for i in p["off"]))
        # Some say nothing of their photo: can they be of a line whose folder is not there now?
        lone = [norm(s["folder"]) for s in p["steps"] if s.get("lone")] if p.get("lone_silent") else []
        far = list({norm(f): {"name": who, "folder": f} for who, f, d in ask["away"] if any(_in(x, norm(d)) or _in(norm(d), x) for x in lone)}.values())
        offers.append({**two, "unfinished": bool(p["unfinished"]), "photos": p["photos"], "steps": steps, "lone": sum(s["lone"] for s in steps), "away": far, "off": [x for x in left if x not in ask["menu"]], "menu": [x for x in left if x in ask["menu"]],
                       "beside": list(dict.fromkeys(x for d, some in ask["beside"].items() if d in its for x in some)), "secs": 5 + sum(s["jxls"] * (.1 if s["kind"] == "packed" else rate) for s in p["steps"])})
    for n, p in enumerate(r["unfinished"]):          # only notes are missing
        of = [by[i] for i in p["steps"] if i in by]
        source = of[0]["source"] if of else os.path.dirname(p["new"])
        offers.append({"k": f"u{n}", "a": called(p["old"], source), "b": called(p["new"], source), "old": p["old"], "new": p["new"], "unfinished": True, "photos": 0, "lone": 0, "away": [], "off": [], "menu": [], "beside": [], "secs": 0, "notes": True,
                       "steps": [{"name": name(s["id"]), "kind": s["kind"], "jxls": 0, "lone": 0, "named": True, "folder": os.path.join(s["output"], os.path.relpath(p["new"], s["source"])), "to": ""} for s in of]})
    for e in r["doubts"]:
        why(e)
    if ask["unknown"]:                               # a line is not known, and it could be one that puts its JXLs there, too
        no, offers = [*({**{k: o[k] for k in ("k", "a", "b", "old", "new")}, "names": [], "folders": [], **ask["unknown"]} for o in offers), *no], []
    return {"offers": offers, "not": no, "rest": rest}


# --- what the page asks of it (server.py) ------------------------------------------------------------

def call_event(app, b):
    """The person's answers: {do: "no", id, k} they are other photos, or not to be said again; {do: "ask", old, new} that is taken back; "seen"
    what became of a press; "look": is there any, before a run? The press itself goes the way of renamed.py."""
    e, do = app.events, b.get("do")
    if do == "no":
        e.no(b)
    elif do == "ask":
        e.ask_again(b)
    elif do == "seen":
        e.did = None
    elif do == "look":
        n = e.ask_now()
        return {**e.public(), "asked": n}
    return e.public()


def _folder(app, b):
    """The folder of JXLs with the old name, of an event that is on the page."""
    f = app.events.now()
    o = next((o for o in (*f["offers"], *f["not"]) if o["k"] == b.get("k")), None) if f and b.get("k") else None
    of = [os.path.join(s["output"], os.path.relpath(o["old"], s["source"])) for s in f["ask"]["steps"] if s["kind"] != "copies" and _in(norm(o["old"]), norm(s["source"]))] if o and o["old"] and f["ask"] else []
    return next((d for d in of if os.path.isdir(d)), "")


CALLS = (Call("event", call_event),)
PLACES = (Place("event_old", _folder), Place("event_aside", lambda app, b: next(iter(((app.events.did or {}).get("aside") or {}).get("folders") or ()), "")),
          Place("event_log", lambda app, b: (app.events.did or {}).get("log", ""), "log"))
