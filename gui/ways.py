"""Where the new files of Convert go: a new folder beside the photos, the window's
own way, or one of jxl-photo's modes 0 to 8. This is the window's side; the
answers are the scripts' (where.py), and convert.py makes one job of each photo,
with the folder that was answered.

Whose settings hold: those of the jxl-photo folder chosen in Settings, else of the
program's own scripts with the settings file of the user. A chosen folder that
can't answer gives no way at all, never another folder's names in silence.
"""
import json
import os
import subprocess
import threading

from . import engine, paths, toolkit, where
from .calls import Call, Problem

MODES = range(9)
USUAL = where.USUAL
KINDS_ALL = ("tiff", "jpeg", "png", "jxl")
COPIES = ("srgb", "phone", "light")
ENDS = {"jxl": ".jxl", "png": ".png", "jpeg": ".jpg"}      # of a copy, by its format
LEFT = ("sub", "outside", "link", "link_results", "copy", "own", "own_name")      # why a way leaves a photo out: way.left.* in the page
MADE = {(a, b) for a in ("tiff", "png", "jpeg") for b in ("jxl", "jpeg", "png")} | {("jxl", b) for b in ("tiff", "jpeg", "jxl", "png")}      # (a photo, what can be made from it): where.py
KINDS = {"masters": ("tiff", "jpeg", "png"), "pack": ("jpeg",), "tiff": ("jxl",), "jpeg": ("jxl",)}


def clean(way):
    """The way a request names: None (the new folder beside), or {"n", "sub"}, in the modes of the export folders
    with the name the user gave them, if it is another than the usual one ("mark")."""
    if not isinstance(way, dict) or type(way.get("n")) is not int or way["n"] not in MODES:
        return None
    sub = way.get("sub") if way["n"] == 7 else ""
    if way["n"] == 7 and (not isinstance(sub, str) or not sub or len(sub) > 250 or any(c in sub for c in '\\/:*?"<>|')):
        raise Problem("err.internal", "sub")
    mark = clean_mark(way.get("mark")) if way["n"] in (6, 7) else ""
    return {"n": way["n"], "sub": sub, **({"mark": mark} if mark else {})}


def clean_mark(mark):
    """What somebody calls the export folders, "" for the usual name; a Problem when no folder can be called that."""
    if not mark:
        return ""
    good = where.name_of(mark)
    if not good:
        raise Problem("way.bad_mark", str(mark)[:80])
    return good


def usual_mark(folder):
    """The name that the menu of this jxl-photo has for them, "" where it is the scripts' own."""
    try:
        m = toolkit.export_marker(folder)
    except (OSError, ValueError, AttributeError):
        return ""
    return "" if m == USUAL else where.name_of(m)


def cannot(task, opts, kinds):
    """{mode: why it is not offered for this work}: words of the page.
    A TIFF that comes back beside its JXL is newer than it, and the next run would make
    a new JXL from it in the place of the master. A copy would take the name of a photo,
    or of its master."""
    if task == "tiff":
        return dict.fromkeys((0, 4, 8), "way.no.tiff")
    if task in COPIES and opts.get("format") == "jxl":
        return dict.fromkeys((0, 8), "way.no.copy_jxl")
    if task in COPIES and set(kinds) == {opts.get("format")}:      # (a JPEG of a JPEG, a PNG of a PNG)
        return dict.fromkeys((0, 8), "way.no.copy_jpeg")
    return {}


# --- the new folder beside: which folder in it is a photo's ----------------------------------------

def below(out, rel):
    """The folder of a photo that is shown in `rel`, in the new folder."""
    return os.path.join(out, rel) if rel else out


def top_rel(folder, alone):
    """Where the photos right in a folder that was opened are shown. alone: nothing else was opened."""
    return "" if alone else os.path.basename(folder)


def single_rel(path, root, given):
    """The subfolder a single photo is shown in, below the folder that was given for all."""
    if not given:
        return ""
    d, top = os.path.dirname(path), root.rstrip("\\/")
    return d[len(top) + 1:] if os.path.normcase(d).startswith(os.path.normcase(top) + os.sep) else "" if os.path.normcase(d) == os.path.normcase(top) else d.replace(":", "").lstrip("\\/")


class Pick:
    """What somebody opened once, as History keeps it: in which subfolder was a photo shown? The
    photos are not looked for again, only whether one lies in what was opened. The words above
    are those by which library.py lists it."""

    def __init__(self, picked, given="", real=None):
        self.given, self.root = given, given or os.path.dirname(picked[0])
        self.alone, self.at, norm = len(picked) == 1, {}, lambda p: os.path.normcase(p).rstrip("\\/")
        for p in picked:
            self.at[norm(p)] = p
        for p in picked if real else ():             # and by its real place: a photo may be asked for by that one
            self.at.setdefault(norm(real(p) if len(picked) < 50 else os.path.join(real(os.path.dirname(p)), os.path.basename(p))), p)

    def singles(self):
        """{what was opened, in small letters: the subfolder it is shown in, if it was a photo}."""
        return {k: single_rel(p, self.root, self.given) for k, p in self.at.items()}

    def of_folder(self, d):
        """[the subfolder in which the photos of this folder are shown], one for each folder around
        it, or it itself, that was opened."""
        d = os.path.normpath(d)
        out, up = [], d
        while True:
            p = self.at.get(os.path.normcase(up).rstrip("\\/"))
            if p:
                out.append(os.path.join(top_rel(p, self.alone), d[len(up):].lstrip("\\/")).rstrip("\\/"))
            if os.path.dirname(up) == up:
                return list(dict.fromkeys(out))
            up = os.path.dirname(up)


def work_of(task, opts):
    return {"masters": "masters", "pack": "masters", "tiff": "tiff", "jpeg": "back"}.get(task) or "copy:" + opts["format"]


def roots(col, items=None):
    """[(folder, [photos])]: what the modes look at as "this folder": the one that was
    opened, each of several, or of a photo that was picked its own."""
    tops = [p for p in col.picked if os.path.isdir(p)] if not col.is_folder else [col.root]
    if col._given:
        tops = [col.root]
    out, at = {t: [] for t in tops}, {}
    inside = sorted(((os.path.normcase(t).rstrip("\\/") + os.sep, t) for t in tops), key=lambda x: -len(x[0]))
    for i in list(col.items if items is None else items):
        d = os.path.dirname(i.path)
        if d not in at:
            at[d] = next((t for k, t in inside if (os.path.normcase(d).rstrip("\\/") + os.sep).startswith(k)), d)
        out.setdefault(at[d], []).append(i)
    return [(t, l) for t, l in out.items() if l]


class Ways:
    """One child for the photos that are open; what it said is kept until they, or
    the settings of the scripts, are others."""

    def __init__(self, app):
        self.app, self.lock, self.child = app, threading.RLock(), None
        self.key = self.listed = None
        self.said, self.settings = {}, ""
        self.marks = set()                           # the names of export folders that were chosen in this window (other_marks)

    def folder(self):
        return toolkit.chosen() or toolkit.own()

    def _stamp(self, folder):
        out = [folder]
        for f in [os.path.join(folder, n) for n in toolkit.SCRIPTS] + [self.settings]:
            try:
                s = os.stat(f)
                out.append((s.st_size, s.st_mtime_ns))
            except OSError:
                out.append(None)
        return tuple(out)

    def _ask(self, **q):
        try:
            self.child.p.stdin.write(json.dumps(q) + "\n")
            self.child.p.stdin.flush()
            r = json.loads(self.child.p.stdout.readline())
        except (OSError, ValueError, AttributeError) as e:
            self.rest()
            raise Problem("way.no_answer", f"{type(e).__name__}: {e}"[:200]) from None
        if "error" in r:
            raise Problem("way.no_answer", r["error"][:300])
        return r

    def _ready(self, col, items=None):
        """A child of the scripts that hold now, with these photos, else all that are open."""
        folder = self.folder()
        if self.child is None or self.child.p.poll() is not None or self._stamp(folder) != self.key:
            self.rest()
            if toolkit.release(folder)[1]:
                raise Problem("way.no_answer")
            self.child = engine.Child(paths.child_command("where") + [folder], env=paths.toolkit_env(paths.logs_dir(), folder), stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
            try:
                r = json.loads(self.child.p.stdout.readline())
            except (OSError, ValueError):
                r = {"error": "it ended"}
            if "error" in r:
                self.rest()
                raise Problem("way.no_answer", r["error"][:300])
            self.settings = r["settings"]
            self.key = self._stamp(folder)
        items = list(col.items) if items is None else items
        now = (col.id, col.turn, len(items), hash(tuple(i.id for i in items)))
        if self.listed != now:
            self.said.clear()
            self._ask(op="list", roots=[[t, [[i.path, i.size, i.date] for i in l], col.linked] for t, l in roots(col, items)])
            self.listed = now

    def made(self, dirs, col):
        """where.py: made, for these [folder, kind of photo]."""
        with self.lock:
            self._ready(col)
            return self._ask(op="made", dirs=dirs, marker=usual_mark(self.folder()), markers=self.other_marks())["into"]

    def other_marks(self):
        """The names of export folders that somebody chose here, now or by what History says: what
        was made in them is no photo to convert once more."""
        from . import memory
        out = set(self.marks)
        for r in memory.runs():
            w = r.get("way")
            if r["kind"] == "convert" and isinstance(w, dict) and w.get("mark"):
                out.add(where.name_of(w["mark"]))
        return sorted(x for x in out if x)

    def chosen_mark(self, mark, col):
        """This name was chosen on the page: photos may lie in such folders already that were made there."""
        if mark and mark not in self.marks:
            new = mark not in self.other_marks()
            self.marks.add(mark)
            if new:
                col.made_again()
                return True
        return False

    def whole(self, col, kinds):
        """The paths of these kinds that a run over the whole folder takes, whatever made them (mode 2, as a routine's)."""
        out = {}
        with self.lock:
            self._ready(col)
            r = self._ask(op="place", work="masters", kinds=[k for k in KINDS["masters"] if k in kinds and any(i.kind == k for i in col.items)], mode=2, out=os.path.join(col.root, "x"), sub="")
            out = {os.path.normcase(a) for a, _ in r["at"]}
        return out

    def takes(self, task, opts, kinds, n, out, sub, mark=""):
        """{a photo: its folder} of a run over all that is open, whatever made it (command.py)."""
        with self.lock:
            self._ready(self.app.col)
            have = {i.kind for i in self.app.col.items}
            r = self._ask(op="place", work=work_of(task, opts), kinds=[k for k in KINDS_ALL if k in kinds and k in have], mode=n, out=out if n == 2 else "", sub=sub, marker=mark or usual_mark(self.folder()))
        return {os.path.normcase(a): b for a, b in r["at"]}

    def ask(self, op, task, opts, kinds, n=None, out="", sub="", made=(), mark=""):
        """The child's answer for this work on the photos of these kinds. made: of these
        also what was made from another photo here; else the scripts are not shown them. mark:
        what the export folders are called, "": as in the menu."""
        items = self.app.items(KINDS_ALL, {*KINDS_ALL} - {*kinds} | {*made})
        have = {i.kind for i in items}
        kinds = [k for k in KINDS.get(task, ("tiff", "jxl", "png", "jpeg")) if k in kinds and k in have]
        q = {"op": op, "work": work_of(task, opts), "kinds": kinds, **({"mode": n, "out": out if n == 2 else "", "sub": sub} if op == "place" else {})}
        if n in (None, 6, 7):
            q["marker"] = mark or usual_mark(self.folder())
        if not kinds:
            return {"at": {}, "left": {}, "subs": {}, "marker": ""} if op == "place" else {}
        with self.lock:
            self._ready(self.app.col, items)
            k = json.dumps(q)
            if k not in self.said:
                r = self._ask(**q)
                if op == "place":
                    r = {"at": {os.path.normcase(a): b for a, b in r["at"]}, "left": {os.path.normcase(a): w for a, w in r["left"]}, "subs": r["subs"], "marker": r["marker"], "refused": r.get("refused", "")}
                self.said[k] = r
            if self.said[k].get("refused"):
                raise Problem("way.mark_" + self.said[k]["refused"], self.said[k]["marker"])
            return self.said[k]

    def rest(self):
        with self.lock:
            if self.child:
                self.child.kill()
            self.child = self.listed = self.key = None
            self.said.clear()

    def close(self):
        """At the end, or when other photos are opened: whoever waits for an answer gets none."""
        c = self.child
        if c:
            c.kill()


def call_menu(app, b):
    """jxl-photo's own menu in a console of its own, as from the Start menu: it lives on
    when the window closes, and the window sees what it runs (others.py)."""
    folder, c = toolkit.chosen(), paths.menu_command()
    if not all(os.path.isfile(x) for x in c) or folder and toolkit.release(folder)[1]:
        raise Problem("way.no_menu", c[-1])
    try:
        subprocess.Popen(c, cwd=os.path.dirname(c[-1]), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True,
                         env={**{k: v for k, v in os.environ.items() if not k.startswith(("JXLGUI_", "_PYI"))}, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    except OSError as e:
        raise Problem("way.no_menu", str(e)[:200])
    return {}


CALLS = (Call("menu", call_menu),)


# --- what the page shows of a plan ----------------------------------------------------------------

def common(folders, else_):
    """The folder that holds all of these."""
    try:
        return os.path.commonpath(folders) if folders else else_
    except ValueError:                               # two drives
        return next(iter(folders))


def tree(plan, tops, there=()):
    """The lines of "what will happen": each folder with photos that are taken, or with
    new files: [{"in": what stands before the name, "name", "n": photos, "new", "fresh":
    nothing but new files in it and below, "out": outside of what was opened, and of the new folder}]. Levels that hold nothing are joined with the
    next; new folders come after those with photos. What lies outside of the opened
    folders stands beside them, with its whole path ("whole"): a bare name is said only
    of a folder that was opened, and of the new folder beside it. tops: these, and of a
    photo that was picked its own. there: what stands third in plan.todo of those whose
    file is there already: they are no new ones (lists.py)."""
    norm = lambda p: os.path.normcase(p).rstrip("\\/")

    class Node:
        def __init__(self, name):
            self.name, self.n, self.new, self.kids = name, 0, 0, {}

    top = Node("")                                   # all of the paths, folder by folder

    def at(folder):
        x = top
        for part in folder.rstrip("\\/").split(os.sep):
            x = x.kids.get(os.path.normcase(part)) or x.kids.setdefault(os.path.normcase(part), Node(part))
        return x
    count, opened = {}, {}
    for it, folder, k in plan.todo:
        d = os.path.dirname(it.path)
        if not plan.way:                             # the photos as one number: their folders come again below the new one
            if d not in opened:
                opened[d] = next((t for t in tops if (norm(d) + os.sep).startswith(norm(t) + os.sep)), d)
            d = opened[d]
        count[d, 0] = count.get((d, 0), 0) + 1
        count[folder, 1] = count.get((folder, 1), 0) + (k not in there)
    for (folder, new), n in count.items():
        x = at(folder)
        x.n, x.new = x.n + (0 if new else n), x.new + (n if new else 0)
    if not count:
        return []

    def fresh(x):
        """Marks each folder, from below: is there nothing but new files in it?"""
        todo, order = [x], []
        while todo:
            order.append(todo.pop())
            todo += order[-1].kids.values()
        for y in reversed(order):
            y.fresh = not y.n and all(k.fresh for k in y.kids.values())
    fresh(top)
    out = []

    def walk(x, name, before, last, first, away):
        out.append({"in": before + ("" if first else "└ " if last else "├ "), "name": name + "\\", "n": x.n, "new": x.new, "fresh": x.fresh, "whole": first and os.sep in name, "out": away})
        kids = sorted(x.kids.items(), key=lambda k: (k[1].fresh, k[0]))
        for i, (_, y) in enumerate(kids):
            words = y.name
            while not y.n and not y.new and len(y.kids) == 1:
                y = next(iter(y.kids.values()))
                words += os.sep + y.name
            walk(y, words, before + ("" if first else "  " if last else "│ "), i == len(kids) - 1, False, away)

    # Where the lines begin: at the folders that were opened, at the new one, and at whatever else lies outside of both.
    begin, starts = [], {norm(t) for t in tops} | (set() if plan.way else {norm(plan.out)})
    names = [os.path.basename(norm(t)) for t in tops]
    bare = {norm(t) for t in tops if names.count(os.path.basename(norm(t))) == 1 and (plan.opened or len(tops) == 1)}
    if not plan.way and len(tops) == 1 and norm(os.path.dirname(plan.out)) == norm(os.path.dirname(tops[0])):
        bare.add(norm(plan.out))

    def look(x, path, below=True):
        k = norm(path)
        if k in starts or x.n or x.new:
            return begin.append((x, path, k))
        for _, y in sorted(x.kids.items()):
            look(y, path + os.sep + y.name if below else y.name)      # (a share begins with two strokes: two names without a letter)
    look(top, "", False)
    for x, path, k in sorted(begin, key=lambda b: (b[0].fresh, b[2])):
        walk(x, (os.path.basename(path) or path) if k in bare else path, "", True, True, k not in starts)
    return out
