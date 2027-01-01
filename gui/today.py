"""Today: the presets of the user's own jxl-photo folder, what each would do
now, and, where a steps file allows it, the run that brings the library up to
date (routine.py). This is the screen's side: what is known, kept and said.

The window counts nothing. "See what is new" is the preset's own dry run,
started like the user's .bat starts it, and the numbers are the toolkit's.
"""
import json
import os
import subprocess
import sys
import threading
import time

from . import engine, jxl_places, lines, made, order, others, paths, presets, quicklook, routine, stopping, switches, tagging, toolkit, whose
from .calls import Call, Place, Problem
from .routine import Lock, differences, Step as Look, looks_dir, prune, read_summary, tidy  # noqa: F401
from .summary import COLUMNS, left_out, numbers, say


def results_file():
    return paths.data_dir() / "today.json"


def counts_file():
    """Which recipe was counted last, when a run last touched a preset's
    folders, how quick it was, and what is known of each line of its list."""
    return paths.data_dir() / "counts.json"


class Today:
    """remember(name, result, folder): into the history. cut(notes, photos):
    a routine whose window is gone."""

    def __init__(self, notify, remember=lambda name, r, folder: None, cut=lambda notes, photos: None,
                 ended=lambda r: None):
        self.notify, self.remember, self.on_cut, self.on_end = notify, remember, cut, ended
        self.held = lambda: False                    # does another page of this very window hold the lock (aside.py)
        self.others_over = lambda: None              # another window's run has ended, as far as that is seen here
        self.looked = lambda names: None             # a look has ended, of these presets, or a quick one (None): has an event another name (event_name.py)?
        self.anew = lambda: None                     # a look or a run begins: what the last one has led to holds no more
        self.turned = lambda: None                   # something was switched on or off
        self.watched = lambda: None                  # asked every few seconds: has another window noted something?
        self.read_over = lambda: None                # the lists were read to the end, and the page knows it (aside.py)
        self.made_here = lambda p: None              # what a step of a routine made here would take although it was made from another photo there (results.py: in_routine)
        self.folder, self.version, self.problem = "", "", ""
        self.exports, self.may_export = False, lambda p: False       # do its scripts take a yes to JPEGs exported again; has this step a button for it (exported.py)
        self.mends = False                          # can its scripts write the new name of a folder into the masters (renamed.py)?
        self.presets, self.reading, self.error = [], False, ""
        self.steps, self.steps_problem, self.around, self.sums = [], None, {}, {}
        self.lock = threading.RLock()
        self.results, self.counts, self.touched, self.pace, self.asked = {}, {}, {}, {}, 0
        self.lines, self._list, self.took = {}, (None, None, {}), {}
        self._heads = None, []
        self.was_off = {}                            # {preset: is something of it off}: beside the counts, so that a lost file of switches is noticed
        self.switches, self.can_choose, self._sw = switches.Switches(self._had_off), False, (None, None)        # what is off; can_choose: his jxl-photo can run some lines of a list
        self._order, self._ties, self._placed = None, None, None     # what the user has changed of the order (order.py); which steps and lines are tied
        self.undo, self._judged, self._units, self.seen = None, {}, {}, {}      # undo: the last switch that can be taken back; seen: the folders' own numbers when the lists were read
        self.mine = []                               # what may run by this window's own notes (made.py)
        self.half = []                               # routines whose making was cut: {"id", "name", "source"} (made.py)
        self.notes_bad = ""                          # why what this window noted of its routines can't be read (made.py)
        self.tag = tagging.Tag(self)                 # photo-origin-tag, for whoever has named it
        self.quick = quicklook.Quick(self)           # names and dates only; kept apart from all that is here
        self.routine, self.last = None, None         # the one at work, and what became of the last one
        self.busy = self.closed = False              # busy: from the press to the end of it
        self._was, self._read = 0, None              # _read: the kept files as this window knows them
        self._unkept = {}                            # {(part, name): what could not be written into them}
        self.other, self.cut = None, None            # another window's routine; one that was cut short
        self.menu = None                             # what the settings file of this folder has set (options.py: standing); None: not known
        self._over = threading.Event()
        self._look_around(first=True)
        self.see_half()
        threading.Thread(target=self._watch, daemon=True, name="other windows").start()

    @property
    def look(self):
        r = self.routine or self.last
        return r.step if r else None

    @property
    def queue(self):
        r = self.routine
        return [s["name"] for s in r.steps[r.i + 1:]] if r and not r.stopping else []

    @property
    def running(self):
        """Is a run going on that writes?"""
        return bool(self.busy and self.routine and not self.routine.dry)

    # -- the folder

    def use(self, folder, read=True):
        """The folder the user chose; "" for none. read: its presets at once, in the background."""
        with self.lock:
            self.folder, self.presets, self.error, self.last, self.menu = folder, [], "", None, None
            self.steps, self.steps_problem = [], None
            self.quick.use(folder)
            self.switches.use(toolkit.known_as(folder))
            self.version, self.problem = toolkit.release(folder) if folder else ("", "")
            self.mends, self.exports = bool(folder) and not toolkit.mends(folder), bool(folder) and toolkit.new_exports(folder)
            self._unkept, self.undo = {}, None
            self._saved()
        if folder and not self.problem and read:
            self.refresh()

    def _saved(self, files=None):
        """What is kept about this folder. A file somebody broke is an empty one."""
        key, isdict = os.path.normcase(toolkit.known_as(self.folder)), lambda d: d if isinstance(d, dict) else {}
        if not files:
            now = _stamps()
            try:
                files = *map(paths.load_json, (results_file(), counts_file())), now
            except ValueError:
                files = paths.read_json(results_file()), paths.read_json(counts_file()), now
            except OSError:                          # fresh() tries again
                files = paths.read_json(results_file()), paths.read_json(counts_file()), None
        r, c, self._read = files
        d, c = (isdict(x.get(key)) if self.folder else {} for x in (r, c))
        number = lambda x: type(x) in (int, float)
        counted = lambda y: number(y.get("at")) and all(number(y[k]) for k in ("upto", "clear", "todo", "over", "same", "need", "a", "n") if k in y)
        self.results = {k: v for k, v in d.items() if isinstance(v, dict) and _is_result(v)}
        self.counts = {k: v for k, v in isdict(c.get("counts")).items() if isinstance(v, dict) and _names_lines(v) and
                       isinstance(v.get("of"), str) and v["of"] and isinstance(v.get("facts"), dict) and number(v.get("at"))}
        self.touched = {k: v for k, v in isdict(c.get("touched")).items() if number(v)}
        self.lines = {k: {x: y for x, y in v.items() if isinstance(y, dict) and y.get("s") in (*lines.LAST, "never") and counted(y)}
                      for k, v in isdict(c.get("lines")).items() if isinstance(v, dict)}
        self.took = {k: v for k, v in isdict(c.get("took")).items() if isinstance(v, dict) and number(v.get("spent"))}
        self.was_off = {k: True for k, v in isdict(c.get("off")).items() if v is True}
        self.pace = {k: v for k, v in isdict(c.get("pace")).items() if isinstance(v, dict) and number(v.get("rate")) and number(v.get("check"))}
        if self.folder and not self.was_off and not counts_file().exists() and switches.vanished():
            self.was_off = {"": True}                # both files are gone: that must be answered, too
            self._store("off", "", True)

    def fresh(self):
        """What another window has learned and kept meanwhile is known here too.
        Only while nobody is at it (with the lock): then nothing is half written."""
        with self.lock:
            now = _stamps()
            if not self.folder or self._read == now:
                return False
            try:
                files = paths.load_json(results_file()), paths.load_json(counts_file())
            except (OSError, ValueError):            # not now: what is known stays, and the next time it is tried again
                return False
            self._saved((*files, now))
            self._put_back()
            self.others_over()
            return True

    def _put_back(self):
        """What this window could not write is still so, unless somebody has learned something newer."""
        at = lambda x: max(x.get("at", 0), x.get("upto", 0)) if isinstance(x, dict) else x or 0
        for (part, name), mine in list(self._unkept.items()):
            here = getattr(self, "was_off" if part == "off" else part)
            if part == "lines":
                had = here.get(name) or {}
                here[name] = {**had, **{k: x for k, x in mine.items() if at(x) >= at(had.get(k))}}
            elif part == "off":
                here.update({name: True} if mine else {})
            elif part == "pace" and name not in here or part != "pace" and at(mine) >= at(here.get(name)):
                here[name] = mine

    def refresh(self):
        """Read the presets and lists again, in the background."""
        with self.lock:
            if not self.folder or self.busy:
                return
            self.version, self.problem = toolkit.release(self.folder)
            self.mends, self.exports = not toolkit.mends(self.folder), toolkit.new_exports(self.folder)
            self.problem = self.problem or toolkit.config_problem(self.folder)
            if self.problem:
                self.presets = []
                return self.tell()
            self.reading = True
        threading.Thread(target=self._refresh, args=(self.folder,), daemon=True).start()

    def _refresh(self, folder):
        self.read(folder)
        self.settle()                                # first: a folder that is off may have another name now
        self.tell()
        self.read_over()

    def read(self, folder=None):
        """The presets, lists and steps as they are now. The one asked last counts."""
        with self.lock:
            folder = folder or self.folder
            self.asked += 1
            n = self.asked
        steps, problem = toolkit.steps(folder)
        notes, bad_notes = made.known(folder)
        around = routine.surroundings(folder)
        sums = {s["first"]["program"]: toolkit.program(folder, s["first"]["program"])[1:] for s in steps if s["first"]}
        r = read_presets(folder)
        found = r.get("presets") or []
        seen = switches.numbers([r["src"] for p in found for r in p["rows"]])
        around["disks"] = routine.disks([x["src"] for p in found for x in p["rows"]])
        half = made.hidden(folder, notes, found)     # of a making that was cut: no presets of the menu's, and nothing to look at
        found = [{**p, "after": [a for a in p["after"] if a not in half]} for p in found if p["name"] not in half]
        made.mark(folder, found, notes)
        for p in found:
            p["ours"] = made.ours(p)                 # a list of this window's own (lists.py)
        mine = made.steps(folder)
        if not problem and not r.get("error"):
            steps, problem = fitting(folder, steps, found, mine)
        ties = self._tie(found, [s["preset"] for s in steps])        # here, and not while somebody waits for the page
        with self.lock:
            if n == self.asked and folder == self.folder:
                self._ties = ties
                self.presets, self.error, self.reading, self.seen, self.menu = found, r.get("error") or "", False, seen, r.get("menu")
                self.steps, self.steps_problem, self.around, self.sums = steps, problem, around, sums
                self.can_choose, self.notes_bad, self.mine = bool(r.get("some")), bad_notes, [s["preset"] for s in mine]
                self.version = toolkit.release(folder)[0] or self.version
        self.see_half()

    def see_half(self):
        """The routines whose making was cut. One that somebody is at just now, here
        or in another window (the lock), is none of them. True: that has changed."""
        lock, was, there, free = Lock(), self.half, made.known(self.folder or toolkit.own())[0]["half"], False
        known = {x["id"] for x in was}
        try:
            free = not set(there) <= known and lock.take(0)
        except OSError:
            pass
        finally:
            lock.free()
        self.half = [{"id": i, "name": r["name"], "source": r["source"]} for i, r in there.items() if free or i in known]
        return self.half != was

    # -- what is known of a preset

    def by_name(self, name):
        return next((p for p in self.presets if p["name"] == name), None)

    def step_of(self, name):
        return next((s for s in self.steps if s["preset"] == name), None)

    def program_of(self, name):
        """The sum of the user's program that writes this preset's list; "" when none does."""
        s = self.step_of(name)
        return (self.sums.get(s["first"]["program"], ("",))[0] or "?") if s and s["first"] else ""

    def recipe(self, p):
        return routine.recipe(p, self.around, self.program_of(p["name"]))

    def fingerprint(self, p):
        return routine.fingerprint(p, self.around, self.program_of(p["name"]))

    def stamp(self, name):
        """The files a preset is made of, as they are at this instant. Compared
        before and after a run: a change under it spoils the count."""
        try:
            with open(toolkit.presets_file(self.folder), encoding="utf-8-sig") as f:
                saved = json.load(f)["presets"][name]
            s, p, data = self.step_of(name), self.by_name(name), b""
            if s and s["first"]:
                data = toolkit.program(self.folder, s["first"]["program"])[0]
            elif p and p.get("list"):
                with open(p["list"]["path"], "rb") as f:
                    data = f.read()
            return presets.raw(saved), routine._sum(data), routine.surroundings(self.folder)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return time.time()                       # never the same twice

    def why(self, p):
        """Why it can't be used; an empty or missing list is no reason where a
        program of the user's writes it first."""
        s = self.step_of(p["name"])
        return [w for w in p["why"] if not (s and s["first"]) or w not in routine.LIST]

    def asks(self, p):
        """The user's program this preset waits for, as long as nobody allowed it."""
        s = self.step_of(p["name"])
        if not s or not s["first"]:
            return ""
        name = s["first"]["program"]
        sha, bad = self.sums.get(name, ("", "first.gone"))
        return name if bad or toolkit.allowed(self.folder, name) != sha else ""

    # -- in which order (order.py)

    @property
    def by_hand(self):
        """What the user has changed of the order: asked anew whenever the file is another one."""
        s = order.stamp(), self.folder
        if not self._order or self._order[0] != s:
            self._order = s, order.read(toolkit.known_as(self.folder))
        return self._order[1]

    def tied(self):
        """{(a step, one behind it in the steps file): {(line, line): why}} of all
        pairs that must keep their order; None in the place of the lines: one of the
        two has no line now, or the scripts could not be asked, so nobody can say."""
        names, had = [s["preset"] for s in self.steps], self._ties
        if not had or had[0] is not self.presets or had[1] != names:
            self._ties = had = self._tie(self.presets, names)
        return had[3]

    def _tie(self, presets, names):
        """What tied(), must(), line_must() and places() go by. Of what was read anew and is as before the answer stays:
        for thousands of lines that is a second."""
        ps, had = [p for n in names for p in presets if p["name"] == n], self._ties
        of = [[p.get(k) for k in ("name", "origin", "dest", "rows", "reach", "marks")] for p in ps]
        if had and had[2] == of:
            return presets, names, of, *had[3:]
        out = {(p["name"], q["name"]): lines.ties(p, q) for i, p in enumerate(ps) for q in ps[i + 1:]}
        timed, mixed, why = lines.timed(ps, out), {}, lambda some: next(w for w in (lines.READS, lines.PLACE, lines.UNKNOWN) if w in some)
        must = {pair: (*pair, lines.UNKNOWN if x is None else why(set(x.values()))) for pair, x in out.items() if x is None or x}
        for z, a, b in timed:
            x, y = {n for n, _ in a}, {n for n, _ in b}
            for p, q in out:
                if p in x and q in y or p in y and q in x:
                    must.setdefault((p, q), (p, q, lines.THROUGH, z))
            for n in x & y:                          # two lines of one list
                mixed.setdefault(n, []).append((z, {i for m, i in a if m == n}, {i for m, i in b if m == n}))
        return presets, names, of, out, timed, list(must.values()), mixed

    def must(self):
        """[(a, b, why)]: step a comes before step b, whatever the user would like; with
        "through" also the step through which they are tied (lines.timed)."""
        self.tied()
        return self._ties[5]

    def line_must(self, p):
        """The same for the units of one list: [(unit, unit, "through", step)]."""
        self.tied()
        some = self._ties[6].get(p["name"])
        if not some:
            return []
        at, unit, out = {k: n for n, k in enumerate(self.units(p)[1])}, list(self.units(p)[0].values()), {}
        for z, a, b in some:
            x, y = {unit[i] for i in a}, {unit[i] for i in b}
            for u in x:
                for v in y - {u}:
                    out.setdefault((u, v) if at[u] < at[v] else (v, u), z)
        return [(*k, lines.THROUGH, z) for k, z in out.items()]

    def turns(self):
        """The steps in the order in which they run: the user's, as far as that is
        allowed; the file's when that has changed since."""
        names, e = [s["preset"] for s in self.steps], self.by_hand["steps"]
        if not e or e["file"] != self._in_file(names):
            return self.steps
        want = order.arranged(order.merged(names, e["order"]), [m[:2] for m in self.must()]) or names
        return sorted(self.steps, key=lambda s: want.index(s["preset"]))

    def _in_file(self, names):
        return [n for n in names if n not in self.mine]

    def line_order(self, p, by_hand=None):
        """The units of its list in the user's order; None: as the list has them. One
        that the user wrote anew in another order has the last word again."""
        e = (by_hand or self.by_hand)["lines"].get(p["name"])
        if not e or not self.can_choose or not p.get("list"):
            return None
        now = list(self.units(p)[1])
        if not self.written(p["name"]) and not order.same_way(now, e["list"]):
            return None
        want = order.arranged(order.merged(now, e["order"]), [m[:2] for m in self.line_must(p)]) or now
        return None if want == now else want

    def in_turn(self, p, by_hand=None):
        """The numbers of all the lines of its list in the order in which they run."""
        want, unit, keys = self.line_order(p, by_hand), self.units(p)[0], self.keys_of(p)
        at = {u: i for i, u in enumerate(want or ())}
        return sorted(range(1, len(keys) + 1), key=lambda n: at.get(unit[keys[n - 1]], 0))

    def places(self):
        """({folder: its head}, [(a, b, step, step, why)]): the folders of heads(), and
        which of them comes before which when they run one after the other."""
        now, ties = self.heads(), self.tied()
        of, had = [now, ties, *(self.entry(s["preset"]) for s in self.steps)], self._placed
        if not had or len(had[0]) != len(of) or not all(a is b for a, b in zip(had[0], of)):
            self._placed = had = of, self._places(now, ties)
        return had[1]

    def _places(self, now, ties):
        heads = {lines.norm(h["src"]): h for h in now}
        at = {(n, u): k for k, h in heads.items() for n, u in h["lines"]}
        folder = {}
        of = lambda name: folder.get(name) or folder.setdefault(name, [at.get((name, u)) for u in self.units(self.by_name(name))[0].values()])
        out = {}
        for (a, b), some in ties.items() if heads else ():
            if some:
                x, y = of(a), of(b)
                for (i, j), why in some.items():
                    if x[i] and y[j] and x[i] != y[j]:
                        out.setdefault((x[i], y[j]), (a, b, why))
        names = {s["preset"]: n for n, s in enumerate(self.steps)}
        for z, a, b in self._ties[4] if heads else ():
            far = [{}, {}]                           # {(step, folder): its first and its last line} of the ones and of the others
            for some, all_ in zip(far, (a, b)):
                for n, i in all_:
                    k = of(n)[i]
                    if k:
                        lo, hi = some.get((n, k), (i, i))
                        some[n, k] = min(lo, i), max(hi, i)
            for (n, k), (lo, hi) in far[0].items():
                for (m, j), (lo2, hi2) in far[1].items():
                    if k != j:                       # (in one step the list's own order counts; where two folders of it are mixed there is none)
                        if (names[n], hi) < (names[m], lo2) or n == m and lo < hi2:
                            out.setdefault((k, j), (n, m, lines.THROUGH, z))
                        if (names[m], hi2) < (names[n], lo) or n == m and lo2 < hi:
                            out.setdefault((j, k), (m, n, lines.THROUGH, z))
        return heads, [(*k, *v) for k, v in out.items()]

    def folder_by_folder(self):
        """([folders in the order in which they run], "") or (None, why that can't be): a word of the page."""
        heads, must = self.places()
        if not self.can_choose:
            return None, "sw.old"
        if any(some is None and all(self.by_name(n)["rows"] and not self.why(self.by_name(n)) for n in pair) for pair, some in self.tied().items()):
            return None, "or.unsure"
        out = order.arranged(order.merged(list(heads), self.by_hand["places"]), [m[:2] for m in must])
        if out is not None:
            return out, ""
        some = [p.get("reach") or () for p in (self.by_name(s["preset"]) for s in self.steps) if p]
        return None, "or.unsure" if any(r is None for l in some for r in l) else "or.ring"      # (a line that could not be asked ties all: no ring anybody made)

    def tour(self, names):
        """The folders one after the other, when these steps run folder by folder:
        [{key, src, name}]; [] when they run step by step, also because there is one
        step or one folder only."""
        if not self.by_hand["by_folder"]:
            return []
        on = {(p["name"], self.units(p)[0][k]) for p in map(self.by_name, names) if p for k in self.keys_of(p) if k not in self.off_keys(p)}
        heads, keys = self.places()[0], self.folder_by_folder()[0] or []
        some = [k for k in keys if any((n, u) in on for n, u in heads[k]["lines"])]
        return [{"key": k, "src": heads[k]["src"], "name": heads[k]["name"]} for k in some] if len(some) > 1 and len({n for n, _ in on}) > 1 else []

    def order_mark(self):
        """The order in which the steps would run, in one word: the page hands it back with "Start"."""
        ps = [p for p in map(self.by_name, [s["preset"] for s in self.turns()]) if p]
        return routine._sum([[[p["name"], self.line_order(p)] for p in ps], self.by_hand["by_folder"] and self.folder_by_folder()[0]])

    def reorder(self, what, want, name=""):
        """The user's order. what: "steps" (want: their names), "lines" (of the list of
        the preset `name`: its units), "places" (folders), "by_folder" (yes or no).
        want None: as it is without the user. Refused: a place that is not allowed,
        and all of it while anything runs, here or in another window."""
        with self.lock:
            if self.busy or self.quick.on or self.closed:
                raise engine.Refused("today.busy")
            p = self.by_name(name)
            now = {"steps": lambda: [s["preset"] for s in self.steps], "places": lambda: list(self.places()[0]),
                   "lines": lambda: list(self.units(p)[1]) if p and p.get("list") else [], "by_folder": list}[what]()
            if what == "by_folder":
                if want and self.folder_by_folder()[1]:
                    raise engine.Refused(self.folder_by_folder()[1])
            elif want is not None:
                if len(now) < 2 or len(want) != len(now) or set(want) != set(now) or what == "lines" and not self.can_choose:
                    raise engine.Refused("or.gone")
                if order.broken(want, self.must() if what == "steps" else self.places()[1] if what == "places" else self.line_must(p)):
                    raise engine.Refused("or.tied")
            want = None if want == now else want

            def do(e):
                if what == "by_folder":
                    e[what] = bool(want)
                elif what == "steps":
                    e[what] = want and {"file": self._in_file(now), "order": want}
                elif what == "places":
                    e[what] = want or []
                elif want:
                    e["lines"][name] = {"list": now, "order": want}
                else:
                    e["lines"].pop(name, None)
            try:
                self._alone(lambda: order.change(toolkit.known_as(self.folder), do))
            except order.NotWritten:
                raise engine.Refused("or.not_written")

    def order(self):
        """The steps in the order in which they run, then the others as one feeds the next."""
        names = [s["preset"] for s in self.turns()]
        mine = sorted((p for p in self.presets if p["name"] in names), key=lambda p: names.index(p["name"]))
        return mine + in_order([p for p in self.presets if p["name"] not in names]) if names else in_order(self.presets)

    def gaps(self):
        """Folders in the list of one step that the next one of its chain has
        not in its own: what is made there never goes all the way."""
        out, steps = [], [s["preset"] for s in self.steps]
        norm = lambda x: os.path.normcase(os.path.normpath(x))
        up = lambda x: [x] if os.path.dirname(x) == x else [x, *up(os.path.dirname(x))]
        for p in self.presets:
            for q in map(self.by_name, p["after"]):
                if q and p["name"] in steps and q["name"] in steps and not self.program_of(p["name"]) and not self.program_of(q["name"]) and \
                        all(r["mode"] == 7 for r in p["rows"] + q["rows"]):
                    a, b = ({norm(r["src"]): r["src"] for r in x} for x in (self.on_rows(q), p["rows"]))
                    # One inside another is there, or a part of it: then there is nothing to say for certain.
                    there = {d for k in b for d in up(k)}
                    lost = [os.path.basename(a[k].rstrip("\\/")) or a[k] for k in a if k not in there and not any(d in b for d in up(k))]
                    if lost:
                        out.append({"from": q["name"], "to": p["name"], "names": lost[:20]})
        return out

    def uncounted(self, name):
        """Did the last look at it give no count? "No numbers" is not "nothing
        to make", and an older count says nothing about today. (After a run
        the next press simply does the rest.)"""
        r = self.results.get(name)
        return bool(r) and not r.get("ran") and not routine.counts(r)

    # -- what is switched off (switches.py)
    #
    # A switch is for a unit: a line, or an event in a list that a program
    # writes. entry: what the file has of a preset. Without one it is asked for
    # here, and then a file that can't be read is "nothing off": good enough to
    # show and to look. A run hands over the entry it has made sure of.

    NONE_OFF = routine._sum([False, []])

    def _had_off(self):
        return any(self.was_off.values())

    def entry(self, name):
        try:
            return self.switches.entry(name)
        except switches.Unread:
            return switches.NOTHING

    def keys_of(self, p):
        return lines.keys(p["rows"]) if p else []

    def listed(self, p):
        """{key: source} of the lines of its list."""
        return {k: r["src"] for k, r in zip(self.keys_of(p), p["rows"])} if p else {}

    def written(self, name):
        """Does a program write its list? The user's, or this window: the list of
        a routine that was made here has one line for good."""
        return bool(self.program_of(name) or (self.by_name(name) or {}).get("made"))

    def units(self, p):
        """({key: unit}, {unit: its folder}) of its list."""
        by, e, had = self.written(p["name"]), self.entry(p["name"]), self._units.get(p["name"])
        if not had or had[0] is not p or had[1] is not e or had[2] != by:
            listed = self.listed(p)
            of = switches.units(e, listed, by)
            self._units[p["name"]] = had = p, e, by, (of, switches.folders(of, listed))
        return had[3]

    def count(self, p, numbers):
        """[how many of its units these lines are of, how many there are]."""
        of, _ = self.units(p)
        return [len({of[k] for n, k in enumerate(of, 1) if n in numbers}), len(set(of.values()))]

    def off_by(self, p, entry=None):
        """{key: the unit it is off with} of the lines of its list that do not run (switches.judge)."""
        e = (entry or self.entry(p["name"])) if p else None
        if not e or not e["all"] and not e["off"]:
            return {}
        had, by = self._judged.get(p["name"]), self.written(p["name"])
        if not had or had[0] is not e or had[1] is not p or had[2] != by:
            self._judged[p["name"]] = had = e, p, by, switches.judge(e, self.keys_of(p), by)
        return had[3]

    def off_keys(self, p, entry=None):
        """The lines of its list that are off now."""
        return set(self.off_by(p, entry))

    def on_rows(self, p):
        off = self.off_keys(p)
        return [r for k, r in zip(self.keys_of(p), p["rows"]) if k not in off] if p else []

    def all_off(self, name, entry=None):
        """Nothing of it is to be done, whatever its list says next."""
        e, p = entry or self.entry(name), self.by_name(name)
        return e["all"] or bool(p and p["rows"] and not self.written(name) and self.off_keys(p, e) >= set(self.keys_of(p)))

    def numbers_on(self, p, entry, by_hand=None):
        """The numbers of the lines to run, in the order in which they run; None:
        all of them in the list's own, as the .bat does.
        As long as anything is kept as off the numbers are given, also when it
        is not in the list just now: then the wizard refuses a list in which it
        is again."""
        off = self.off_keys(p, entry)
        if not p.get("list"):
            return [] if off else None
        keys, turn = self.keys_of(p), self.in_turn(p, by_hand)
        return [n for n in turn if keys[n - 1] not in off] if entry["all"] or entry["off"] or turn != sorted(turn) else None

    def switch_sum(self, name):
        """What the page shows as off, in one word: it hands it back with "Start"."""
        every, off = switches.mark(self.switches.entry(name))
        return routine._sum([every, [] if every else sorted(off)])

    def switch(self, wanted, undo=""):
        """[(preset, its units or None for all of it and all to come, on)]; to
        switch on, also one that is kept and not in the list now. Not while
        anything runs, here or in another window. undo: what the page did, when
        that can be taken back until the next change or run."""
        with self.lock:
            if self.busy or self.quick.on or self.closed:
                raise engine.Refused("today.busy")
            now, whole, written = {}, set(), set()
            for name, some, on in wanted:
                p, e = self.by_name(name), self.entry(name)
                if p and some is not None:
                    unit, folder = self.units(p)
                    can = set(folder) - switches.fixed(unit, self.written(name)) | ({unit[k] for k in self.off_by(p, e)} if on and not e["all"] else set())
                    if not set(some) <= can | (set(e["off"]) if on else set()):
                        p = None
                if not p or not on and self.why(p):
                    raise engine.Refused("sw.gone")
                if not on and not self.can_choose:
                    raise engine.Refused("sw.old")
                now[name] = self.listed(p)
                (written if self.written(name) else whole).add(name)
            self.undo = None
            before, after = self._alone(lambda: self.switches.set(wanted, now, whole, written, self.seen))
            if undo:
                self.undo = {"what": undo, "id": time.time_ns(), "before": before, "after": after}
            self._note_off(now)
        self.turned()

    def switch_back(self, which):
        """Takes back the last switch, as long as nothing has changed since."""
        with self.lock:
            if self.busy or self.quick.on or self.closed:
                raise engine.Refused("today.busy")
            u, self.undo = self.undo, None
            if not u or u["id"] != which or not self._alone(lambda: self.switches.undo(u["before"], u["after"])):
                raise engine.Refused("sw.no_undo")
            self._note_off(u["before"])
        self.turned()

    def _note_off(self, names):
        for name in names:
            e = self.entry(name)
            has = bool(e["all"] or e["off"])
            if has != self.was_off.get(name, False):
                self.was_off[name] = has
                self._store("off", name, has)

    def forget_switches(self):
        """The user's answer to a file nobody can read: everything is on."""
        with self.lock:
            if self.busy or self.quick.on or self.closed:
                raise engine.Refused("today.busy")
            self.undo = None
            self._alone(self.switches.reset)
            for name in list(self.was_off):
                self.was_off[name] = False
                self._store("off", name, False)

    def _alone(self, do):
        lock = Lock()
        try:
            if not lock.take():
                raise engine.Refused("today.other_on")
            return do()
        except switches.Unread:
            raise engine.Refused("sw.unread")
        except (OSError, switches.NotWritten):
            raise engine.Refused("sw.not_written")
        finally:
            lock.free()

    def settle(self, names=None, routine=False, sure=()):
        """Writes down what follows for the lines of the lists as they are now
        (switches.learn). Nothing is ever forgotten. Only of a list that was
        read, is still the same file, and that nobody is writing now. One that a
        program writes is only whole right after that program came to its end,
        in this very pass (sure): else it makes no line known, and it counts
        only when it does not end in the middle of a line. routine: whoever
        calls holds the lock, and has asked who else is at it."""
        with self.lock:                              # these lists are of this folder, whatever is chosen meanwhile
            sw, folder, listed, programs = switches.Switches(self._had_off), self.folder, list(self.presets), list(self.sums)
            sw.use(toolkit.known_as(folder))
            written = {p["name"] for p in listed if self.written(p["name"])}
            if self.steps_problem:                   # which lists a program writes is not known now
                return False
        now = lambda: {p["name"]: self.listed(p) for p in listed if (names is None or p["name"] in names) and
                       not set(p["why"]) & {"today.why.list_gone", "today.why.list", "today.why.unread"} and _same_list(p) and
                       (p["name"] not in written or p["name"] in sure or _whole_lines(p))}
        whole = {p["name"] for p in listed} - written | set(sure)
        todo = sw.settled(now(), whole, written)
        new = {n for n in todo if not sw.has(n)}     # these only begin: nobody else's word is touched
        lock = Lock()
        try:
            if set(todo) - new and not routine and (self.busy or not lock.take(0.2) or others.running(folder, [p["name"] for p in listed], programs)):
                todo = new
            lists = {n: x for n, x in now().items() if n in todo}
            if lists:
                sw.settle(lists, whole, written)
                return True
        except (OSError, switches.Unread, switches.NotWritten):
            pass                                     # it stays off, and is shown so
        finally:
            lock.free()
        return False

    def changes(self, p):
        """What changed in this preset since it was counted."""
        c = self.counts.get(p["name"])
        return self._that_count(differences(c["facts"], self.recipe(p)), "lines" in c) if c and c["of"] != self.fingerprint(p) else []

    def _that_count(self, changes, by_line):
        """Without what is only so of lines that are off: their drive may be
        away. by_line: a drive that was away at the count is asked of each line."""
        drive = lambda r: os.path.splitdrive(os.path.normcase(r["src"]))[0].upper()
        on = {drive(r) for p in self.presets for r in self.on_rows(p)}
        off = {drive(r) for p in self.presets for r in p["rows"]} - on
        return [c for c in changes if c["k"] not in ("disk", "gone") or
                (d := next((d for d in on | off if c["a"] == d or c["a"].startswith(d + " ")), None)) not in off and not (by_line and c["k"] == "disk" and c["a"] == d)]

    def unseen(self, p):
        """The folders of the lines that are on and were never looked at with
        these settings: they were off then. (Where a program writes the list a
        line that is new in it runs without a look, as in the .bat.)"""
        c = self.counts.get(p["name"])
        if not c or "lines" not in c:                # an older version's: it counts for all it named
            return []
        of, off, listed = self.made_with(p["name"]), self.off_keys(p), not self.written(p["name"])
        unit, folder = self.units(p)
        return list(dict.fromkeys(folder[unit[k]] for k in unit if k not in off and c["lines"].get(k) != of.get(k) and (listed or k in c.get("off", ()))))

    def swaps(self, p, of_line=None):
        """{n: how many JXLs that exist would be replaced as far as is known, of:
        how many there are, seen: did the quick look find more of them than the
        count}: by the count of each line that is on, and by the dates of what
        was exported again since. A step that somebody's JXL stands in the way of
        replaces none: it does not start."""
        n = there = 0
        seen = False
        if self.theirs(p["name"]):
            return {"n": 0, "of": 0, "seen": False}
        for x in of_line or self._lines()[p["name"]]:
            if not x.get("off"):
                w = x["was"] if x["was"]["s"] in ("todo", "none", "look", "made") else {}
                q = x.get("quick") or {}
                over, again = 0 if w.get("ran") else w.get("over", 0), q.get("again", 0) if p.get("how") != "transcode_lossless" or p.get("apart") else 0      # (an archive of another JPEG is never replaced: it is refused, and needs a look, but where the preset keeps it apart)
                n, seen = n + max(over, again), seen or again > over
                there += max(w.get("same", 0) + (w.get("todo", 0) if w.get("ran") else over), again, q.get("n", 0) - q.get("new", 0))
        return {"n": n, "of": there, "seen": seen}

    def most(self, p, of_line=None, since=None):
        """{n, of} when a run needs a yes of its own: ten JXLs or more, and more
        than half of those this step has, would be replaced (swaps); or all
        there are of the masters made from originals.
        by: a preset it reads from has made that many again since the look, so
        they are the copies that follow; since: but not in a run from then on,
        whose question has said so. Else None."""
        if self.theirs(p["name"]) or p.get("apart"):             # (there the scripts leave so many as they are, and name them)
            return None
        listed = of_line or self._lines()[p["name"]]
        n, there = (self.swaps(p, listed)[k] for k in ("n", "of"))
        by, more, had = "", {}, self._known(p) if p["after"] and self.results.get(p["name"]) else {}
        for i, x in enumerate(listed) if had else ():
            old, fed = had.get(x["key"]) or {}, {}
            for q, made in self._facts()[p["name"]]["from"]:
                known, keys = self._known(self.by_name(q)), self._facts()[q]["keys"]
                fed.update({(q, j): y["over"] for j in made.get(i, ()) for y in [known.get(keys[j]) or {}] if y.get("ran") and y.get("over") and y["at"] > old.get("at", 0) and (since is None or y["at"] < since)})
            if fed and old and not x.get("off") and not x.get("quick"):               # (the dates are the newer answer)
                there += old.get("same", 0) + old.get("todo" if old.get("ran") else "over", 0)
                more.update(fed)
        if more:
            by, n = next(iter(more))[0], n + sum(more.values())
            there = max(n, there)
        if n * 2 > there and n >= 10 or n and n == there and p.get("origin") != "jxl":
            return {"n": n, "of": there, **({"by": by} if by else {})}
        return None

    def stale(self, name):
        """Has a run touched this preset's folders, or one it reads from, since its count?"""
        r, seen, todo = self.results[name], set(), [name]
        at = max(r["at"], r["clear"] if type(r.get("clear")) in (int, float) else 0)
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n)
                if self.touched.get(n, 0) > at:
                    return True
                todo += (self.by_name(n) or {}).get("after") or []
        return False

    # -- somebody's JXLs where a routine would replace one (whose.py)

    def theirs(self, name):
        """What the last look, or the last start, found of them in this step; None:
        nothing. Until the next whole look it does not start."""
        p = self.by_name(name) or {}
        return whose.is_theirs((self.results.get(name) or {}).get("theirs")) if p.get("made") or p.get("ours") else None

    def somebodys(self, p):
        """The same, asked of the files themselves: for a routine, and for the lines that are on of a list made here."""
        return whose.in_list(self.folder, p, [n for n, k in enumerate(self.keys_of(p), 1) if k not in self.off_keys(p)]) if p.get("ours") else whose.theirs(p)

    def note_theirs(self, name, x, key="theirs"):
        """It was found after the look: beside the result there is, which stays."""
        with self.lock:
            r = self.results.get(name)
            if not r:
                return
            self.results[name] = r = {**r, key: x}
        self._store("results", name, r)

    # -- what was made from other photos in the folder of a routine (results.py)

    def look_made(self, p):
        """For its look, by whoever looks. An error on the way only leaves the word unsaid."""
        try:
            return self.made_here(p) if p.get("made") else None
        except Exception as e:
            print(f"made here: {type(e).__name__}: {e}", file=sys.stderr)
            return None

    def too(self, name):
        """{"n", "a": folders, "beside"}, as the last look of this step had it; None: none, or it has run since."""
        x = (self.results.get(name) or {}).get("too")
        ok = isinstance(x, dict) and type(x.get("n")) is int and x["n"] > 0 and isinstance(x.get("a"), list) and all(isinstance(a, str) for a in x["a"])
        return x if ok and (self.by_name(name) or {}).get("made") else None

    # -- its lines, one by one (lines.py)

    def _facts(self):
        """Of each preset the keys of its lines, what each is made with (as in
        recipe(), but only what concerns this line), its drive, and the presets
        and lines that make what it reads. Made once for each reading."""
        if self._list[0] is not self.presets or self._list[1] is not self.around:
            out, drive = {}, lambda r: os.path.splitdrive(os.path.normcase(r["src"]))[0].upper()
            disks = self.around.get("disks") or {}
            for p in self.presets:
                own = {k: v for k, v in routine.recipe(p, self.around).items() if k not in (*routine.SOFT, "rows", "list", "program", "disks", "size", "sharpen", "icc")}
                of = {}                              # most lines of a list are made with the same
                for r in p["rows"]:
                    way = drive(r), r.get("size"), r.get("sharpen"), r.get("icc")
                    of[way] = of.get(way) or routine._sum({**own, "line": [disks.get(way[0]), *way]})
                out[p["name"]] = {"keys": lines.keys(p["rows"]), "of": [of[drive(r), r.get("size"), r.get("sharpen"), r.get("icc")] for r in p["rows"]],
                                  "away": [disks.get(drive(r)) == "" for r in p["rows"]],
                                  "from": [(q["name"], lines.feeds(q["rows"], p["rows"])) for a in p["after"] for q in [self.by_name(a)] if q]}
            self._list = self.presets, self.around, out
        return self._list[2]

    def made_with(self, name):
        """{key: what this line is made with}, as it is now."""
        f = self._facts().get(name)
        return dict(zip(f["keys"], f["of"])) if f else {}

    def _known(self, p):
        """{key: the last that was heard of this line}. From a version that kept
        no lines: out of the preset's last result."""
        name = p["name"]
        r = self.results.get(name)
        if name in self.lines or not r:
            return self.lines.get(name) or {}
        f, items = self._facts()[name], [i for i in r.get("items") or [] if isinstance(i, dict)]
        changed = self._changed(name, r, self.fingerprint(p))
        return {f["keys"][n - 1]: {**lines.state(x, [i for i in items if i.get("row") == x["n"]], bool(r.get("ran"))), "at": r["at"], "ran": bool(r.get("ran")),
                                   "of": "" if changed else f["of"][n - 1]} for n, x in lines.pair(r["rows"], p["rows"], r.get("run")).items()}

    def _learn(self, name, r, new_recipe):
        """What a step has told of its lines. A line it did not come to keeps
        what was known of it, and that no run has touched it since."""
        p, said = self.by_name(name), r.pop("lines", None)
        if not p or said is None and r["state"] != "nothing":
            return None
        half = not r["ran"] and r["state"] == "stopped"          # of a look that was stopped only what it did answer
        f, had, out = self._facts()[name], self._known(p), {}
        for k, of in zip(f["keys"], f["of"]):
            x = {"s": "idle"} if said is None else said.get(k)
            if x and new_recipe and x.get("over"):
                x["recipe"] = True                   # not because the photo was exported again
            if x and x["s"] in lines.LAST and not (half and (x["s"] in ("stopped", "unknown", "lost") or x.get("w") in ("cancelled", "killed"))):
                out[k] = {**x, "at": r["at"], "ran": r["ran"], "of": of if r["of"] else ""}
            elif x and k in had:                     # (what an earlier run did in it stays as unknown as it was)
                still = r["ran"] and self._was <= max(had[k]["at"], had[k].get("upto", 0))
                out[k] = {**had[k], "upto": r["at"]} if still else had[k]
            elif x:
                out[k] = {"s": "never", "at": r["at"]}
        self.lines[name] = out
        return out

    def _lines(self):
        """For the page: every line of every preset, {n, key, unit: what it is
        switched with, when that is an event, was: what is known of it, now: its
        state in the run that goes on or was the last, off, new: it came into
        the list since, dry: what feeds it and is off, first in the chain, and
        bare: what it feeds}."""
        f, out, told, fast = self._facts(), {}, {}, {}
        r = self.routine or self.last
        offs, dry, bare = {p["name"]: self.off_by(p) for p in self.presets}, {}, {}
        offs = {n: {i for i, k in enumerate(f[n]["keys"]) if k in off} for n, off in offs.items()}
        for p in in_order(self.presets):
            for i in range(len(p["rows"])):
                above = [(q, j) for q, made in f[p["name"]]["from"] for j in made.get(i, ())]
                dry[p["name"], i] = list(dict.fromkeys(x for q, j in above for x in dry.get((q, j)) or ([(q, j)] if j in offs[q] else [])))
                if i in offs[p["name"]]:
                    for a in above:
                        bare.setdefault(a, []).append((p["name"], i))
        def src(some):
            of = {q: self.units(self.by_name(q)) for q, _ in some}
            return list(map(list, dict.fromkeys((q, of[q][1][of[q][0][f[q]["keys"][j]]]) for q, j in some)))
        for p in in_order(self.presets):
            name, g, (unit, _) = p["name"], f[p["name"]], self.units(p)
            fresh = self.switches.fresh(name, g["keys"], self.written(name))
            had, last, touched = self._known(p), self.results.get(name), self.touched.get(name, 0)
            before, by = max([(self.touched.get(a, 0), a) for a in self._before(name)], default=(0, ""))
            off, failed = self.why(p), last["at"] if last and self.uncounted(name) else 0
            told[name] = was = []
            fast[name], past = [], []                # what the quick look says of it, or why that holds no more
            quick = fast[name]
            for i, k in enumerate(g["keys"]):
                x = had.get(k)
                own = touched if touched > (x or {}).get("upto", 0) else 0
                fed = before if before > (x or {}).get("clear", 0) else 0         # (folder by folder: a later folder's masters are nothing to an earlier one's copies)
                ran = max(fed, own)
                if off:
                    s = {"s": "menu"}
                elif g["away"][i]:
                    s = {"s": "gone"}
                elif not x or x["s"] == "never":
                    s = {"s": "never", "fresh": bool(had) and not x and (unit[k] in fresh or self.switches.known(name) is None)}
                elif x.get("of") != g["of"][i]:
                    s = {"s": "changed", "at": x["at"]}
                elif ran > x["at"]:
                    s = {"s": "stale", "at": x["at"]}
                elif x["at"] < failed:
                    s = {"s": "unknown", "at": failed}
                else:
                    s = {a: b for a, b in x.items() if a not in ("of", "upto", "clear")}
                    waits = [q for q, made in g["from"] for j in made.get(i, ()) if q in told and j not in offs[q] and _has_more(told[q][j], x)]
                    if waits and s["s"] in ("todo", "none", "empty", "made", "gone"):         # (a folder may only be made by the step before)
                        s["after"] = waits[0]
                was.append(s)
                z, why = self.quick.line(name, k, g["of"][i], x, None if failed else last, own, fed)
                why = {"why": "menu"} if off and (z or why) else {"why": "away"} if g["away"][i] and (z or why) else {**why, "a": by} if why else None
                more = [q for q, made in g["from"] for j in made.get(i, ()) if q in fast and j not in offs[q] and _may_bring(told[q][j], fast[q][j])]
                quick.append(None if why or not z else {**z, "after": more[0]} if more else z)
                past.append(why)
            now = r.lines(name, g["keys"], [None if away else of for of, away in zip(g["of"], g["away"])]) if r else None
            if now:                                  # what is off is not waited for, and never began
                now = [{"s": "off"} if i in offs[name] and x["s"] in ("wait", "later", "notbegun") else x for i, x in enumerate(now)]
            more = [{**({"unit": unit[k]} if unit[k] != k else {}), **({"new": True} if unit[k] in fresh else {}), **({"off": True} if i in offs[name] else
                    {**({"dry": src(dry[name, i])} if dry[name, i] else {}), **({"bare": src(bare[name, i])} if (name, i) in bare else {})})} for i, k in enumerate(g["keys"])]
            out[name] = [{"n": i + 1, "key": k, "was": was[i], **more[i], **({"now": now[i]} if now else {}), **({"quick": quick[i]} if quick[i] else {}), **({"past": past[i]} if past[i] else {})} for i, k in enumerate(g["keys"])]
        return out

    def heads(self):
        """The same lines by folder (lines.heads): a way to see them, and no more."""
        now = [] if all(p.get("made") for p in self.presets) else [{"name": p["name"], "units": self.units(p)[1]} for p in self.order()]      # (of routines made here each has its card, and no list)
        if self._heads[0] != now:
            self._heads = now, lines.heads(now)
        return self._heads[1]

    def lines_now(self, name):
        return self._lines().get(name) or []

    def _before(self, name):
        """The presets it reads from, and those they read from."""
        seen, todo = set(), [name]
        while todo:
            for a in (self.by_name(todo.pop()) or {}).get("after") or []:
                if a not in seen and a != name:
                    seen.add(a)
                    todo.append(a)
        return seen

    def folder_of(self, name, key):
        """The folder of a unit, for the page to open: only one of the lists."""
        p = self.by_name(name)
        return self.units(p)[1].get(key, "") if p else ""

    # -- starting

    def start(self, names):
        """See what is new: these presets, one after the other, in the order
        one feeds the next. A greyed-out one is never started."""
        with self.lock:
            if self.busy:
                raise engine.Refused("today.busy")
            can = [p for p in self.order() if p["name"] in names and not self.why(p) and not self.asks(p)]
            if can and all(self.all_off(p["name"]) for p in can):
                raise engine.Refused("today.all_off")
            if not can or self.problem or toolkit.release(self.folder)[1] or toolkit.config_problem(self.folder):
                raise engine.Refused("today.nothing_to_look")
            self._begin([{"name": p["name"], "first": (self.step_of(p["name"]) or {}).get("first")} for p in can], True)

    def run(self, shown, switched=None, sure=None, turn=None, tag=None):
        """Bring up to date: these steps ({name: the recipe the page showed}),
        in the order of the steps file, or in the user's; turn: that order, as the page
        showed it (order_mark). What stands against it is asked anew by
        the routine itself; nothing is started that the page did not show.
        switched: {name: what it showed as off (switch_sum)}; without a word
        it showed everything as on. sure: {name: how many JXLs the user has seen
        would be replaced, and said yes to} (most()). tag: the user's yes to what the
        page showed of photo-origin-tag (tagging.py: mark); without it that is no part of the run."""
        with self.lock:
            if self.busy:
                raise engine.Refused("today.busy")
            steps = [s for s in self.turns() if s["preset"] in shown]
            if not steps or len(steps) != len(shown) or not all(isinstance(v, str) and v for v in shown.values()):
                raise engine.Refused("today.not_a_step")
            if all(self.all_off(s["preset"]) for s in steps):
                raise engine.Refused("today.all_off")
            if turn is not None and turn != self.order_mark():
                raise engine.Refused("today.order_other")
            self._begin([{"name": s["preset"], "first": s["first"]} for s in steps], False, dict(shown), len(steps) == len(self.steps), dict(switched or {}), sure, self.tour(shown), self.tag.job(shown, tag) if tag else None)

    def _begin(self, steps, dry, shown=None, whole=False, switched=None, sure=None, tour=(), tag=None):
        if self.closed or self.quick.on:
            raise engine.Refused("today.busy")
        r = routine.Routine(self, steps, dry, shown, whole, switched, sure, tour, tag)
        self.routine, self.busy = r, True
        try:
            r.start()
        except engine.Refused:
            self.routine, self.busy = None, False
            raise
        if not dry:
            self.cut = self.undo = None
        self.last = None
        self.anew()

    # -- called by the routine

    def touch(self, name, at, done=None):
        """A run that writes begins: from now on every count from before is old. done:
        {step: [keys]} of what this very run has done in earlier folders: what begins
        now is another folder's, and nothing to them."""
        with self.lock:
            self._was, self.touched[name] = self.touched.get(name, 0), at
            some = {n: keys for n, keys in (done or {}).items() if keys and name in self._before(n)}
            for n, keys in some.items():
                self.lines[n] = {k: {**x, "clear": at} if k in keys else x for k, x in (self.lines.get(n) or {}).items()}
                if n in self.results:
                    self.results[n] = {**self.results[n], "clear": at}
        self._store("touched", name, at)
        for n in some:
            self._store("lines", n, self.lines[n])
            if n in self.results:
                self._store("results", n, self.results[n])

    def keep(self, name, r, of, leg=None):
        """leg: what was done of the step just now, when it goes folder by folder; r is
        then all that this run has done of it so far."""
        r = dict(r)
        leg = dict(leg) if leg else r
        if r["state"] == "theirs":
            self.note_theirs(name, r["theirs"])
        if r["state"] in ("off", "theirs", "held"):  # nothing was asked and nothing was done: all that was known stays
            self.remember(name, r, toolkit.known_as(self.folder))
            return self.tell()
        facts, went = r.pop("facts", None), r.pop("went", {})
        if leg is not r:
            r.pop("lines", None)
            leg.pop("went", None)
            leg.pop("facts", None)
        stopped = r["state"] == "stopped"            # half a count is none: the last whole one stays
        with self.lock:
            had = self.counts.get(name)
            r["new_recipe"] = bool(had and r["of"] and facts and had["of"] != r["of"] and routine.hard(self._that_count(differences(had["facts"], facts), "lines" in had)))
            last = self.results.get(name)            # the last count said so, and no run has been through since
            again = r["new_recipe"] or bool(last and last.get("new_recipe") and last["of"] == r["of"] and not (last.get("ran") and last.get("say") in routine.WENT_THROUGH))
            known = self._learn(name, leg, again)
            if not stopped:
                self.results[name] = r
            if routine.counts(leg) and leg["of"] and facts:
                self.counts[name] = c = {"of": leg["of"], "facts": facts, "at": leg["at"], **self._counted(name, leg, had, facts, leg is not r)}
            else:
                c = None
        if not stopped:
            self._store("results", name, r)
        if known is not None:
            self._store("lines", name, known)
            if not leg.get("ran"):                   # (a run puts its folders of JXLs down itself, before it begins)
                self._seen_there(name, known, leg["at"])
        if c:
            self._store("counts", name, c)
        if leg.get("ran") and leg["say"] in ("good", "some", "look", "empty") and not leg["total"]["todo"]:
            with self.lock:                          # it wrote nothing: the other counts are as good as before
                self.touched[name] = self._was
            self._store("touched", name, self._was)
        if r.get("ran") and r.get("rate"):
            self.pace[name] = v = {"rate": r["rate"], "check": max(0.0, r["spent"] - r["making"])}
            self._store("pace", name, v)
        if leg.get("ran") and leg["rows"]:
            p = self.by_name(name)
            try:                                     # they are new no more
                self.switches.know(name, {k for n, k in enumerate(self.keys_of(p), 1) if n in numbers(leg, len(p["rows"]))} if p else set(), self.written(name))
            except (switches.Unread, switches.NotWritten):
                pass
        # The copies of a routine that has not run yet find no photo: that is as it should be.
        self.remember(name, {**r, "went": went, "calm": r["say"] == "empty" and bool((self.by_name(name) or {}).get("made")), **({"missed": self.missed(name, r)} if r["say"] == "part" else {})}, toolkit.known_as(self.folder))
        self.tell()

    def _seen_there(self, name, known, at):
        """A look found JXLs in the folder that a line names, whoever made them: that is remembered, too (jxl_places.py).
        Until when they were put there their own dates say, not the time of the look: a photo that waits for its JXL now
        has come after them, and must not read as one whose JXL was taken away."""
        p = self.by_name(name)
        keys = self.keys_of(p) if p else []
        there = {n for n, k in enumerate(keys, 1) for x in [known.get(k) or {}] if x.get("at") == at and x.get("same", 0) + x.get("over", 0)}
        some = jxl_places.of_preset(p, at, on=there.__contains__) if there else []
        when = {f: jxl_places.newest(f) for f in {f for f, _ in some}}
        jxl_places.add([(f, {**s, "since": when[f], "until": when[f]}) for f, s in some if when[f]])

    def _counted(self, name, r, had, facts, leg=False):
        """Which lines this count is of: those that were on now, and those an
        earlier one has seen with the settings they have now (lines); and which
        nobody has looked at so, because they were off (off). leg: of one folder of
        a run: a line that was not in it may only wait for its own."""
        p, now = self.by_name(name), self.made_with(name)
        keys, old = self.keys_of(p), (had or {}).get("lines")
        if old is None:                              # an older version's count was of all lines
            old = now if had and not routine.hard(self._that_count(differences(had["facts"], facts), False) if had["of"] != r["of"] else []) else {}
        on = set(numbers(r, len(keys))) if r["rows"] else set()
        of = {**{k: v for k, v in old.items() if k in now}, **{k: now[k] for n, k in enumerate(keys, 1) if n in on}}
        waits = set(keys) - self.off_keys(p) if leg else ()
        return {"lines": of, "off": sorted(k for n, k in enumerate(keys, 1) if n not in on and of.get(k) != now[k] and k not in waits) if r.get("run") or r.get("off") else []}

    def _store(self, part, name, value):
        """Into the kept files. What can't be written there is known here all the same (_put_back)."""
        key, known = os.path.normcase(toolkit.known_as(self.folder)), self._read == _stamps()

        def put(d):
            if part == "results":
                return d.setdefault(key, {}).update({name: value})
            f = d.get(key) if isinstance(d.get(key), dict) else {}
            d[key] = {**f, part: {**(f.get(part) if isinstance(f.get(part), dict) else {}), name: value}}
        if paths.update_json(results_file() if part == "results" else counts_file(), put):
            self._unkept.pop((part, name), None)
            if known:                                # else there is still something of another window's to read
                self._read = _stamps()
        else:
            self._unkept[part, name] = value

    def ended(self, r):
        usable = {p["name"] for p in self.presets if not self.why(p) and not self.asks(p) and not self.all_off(p["name"])}
        if r.dry and not r.over and not r.stopping and usable <= {s["name"] for s in r.steps}:
            self.took["look"] = v = {"spent": r.spent}                               # said beside the button
            self._store("took", "look", v)
        prune(looks_dir(), routine.KEEP_LOOKS)
        prune(routine.runs_dir(), routine.KEEP_RUNS)
        with self.lock:
            self.last, self.routine, self.busy = r, None, False
        try:
            self.on_end(r)
        except Exception as e:
            print(f"today: {type(e).__name__}: {e}", file=sys.stderr)
        self.tell()
        if r.dry:                                    # (also one that came to nothing: what was asked before it still is)
            self.looked([s["name"] for s in r.steps])

    # -- stopping

    def stop_other(self, now=False):
        """The button of a routine in another window, which may be closed already."""
        name = routine.read_notes().get("stop")
        return stopping.press(f"{name}-now" if name and now else name)

    def stop(self, now=False):
        r = self.routine
        if r:
            r.stop(now)

    def close(self):
        """The window is gone. A look is simply ended; of a run that writes the
        photos under way are finished first."""
        self.closed = True
        self._over.set()
        self.quick.close()
        r = self.routine
        if r:
            r.end(15 if r.dry else 1800)

    # -- other windows

    def _watch(self):
        while not self._over.wait(5):
            if not self.busy:
                self._first_preset()
                self._look_around()
                s = switches.stamp(), order.stamp()  # another window switched something, or moved it
                if self.see_half() or s != self._sw:
                    self._sw = s
                    self.tell()
                self.watched()

    def _first_preset(self):
        """Nobody has chosen a folder, and there was no preset for this program's
        own scripts: has one been saved in the menu meanwhile, or made in another window?
        Not while a routine is being made, here or there (make.py holds the lock): a
        part of it may still be refused, and then all of it is taken back."""
        lock, now = Lock(), "" if self.folder or self.closed else toolkit.in_use()
        try:
            if not now or not lock.take(0) or not toolkit.in_use():
                return
            with self.lock:
                if not self.folder and not self.busy and not self.quick.on:
                    self.use(now)
        except OSError:
            return
        finally:
            lock.free()
        self.tell()

    def _look_around(self, first=False):
        """Is another window at it, or was one cut short? Its notes say what it
        did; whether it is alive the lock says, and nothing else."""
        lock, was, news = Lock(), self.other, False
        try:
            if not routine.notes_file().exists() and not (Lock.file().exists() and was):
                return
            with self.lock:
                if self.busy or self.quick.on or self.held():
                    return
                free = lock.take(0)
            if not free:
                d = routine.read_notes()
                self.other = {k: d.get(k) for k in ("dry", "now", "at", "i", "steps", "stopping", "killed")} if d.get("state") == "running" else {}
            else:
                self.other = None
                if self.lock.acquire(blocking=False):            # never waited for: a start may hold it, and wait for the other lock
                    try:
                        news = not self.busy and self.fresh()
                    finally:
                        self.lock.release()
                d = routine.read_notes()
                if d.get("state") == "running":
                    news = True
                    routine.write_notes({**d, "state": "cut", "restart": _started() > d["beat"]})
                    if not d.get("dry"):
                        self._cut_short(routine.read_notes(), True)
                elif d.get("state") == "cut" and first and not d.get("dry"):
                    self._cut_short(d, False)
        except OSError:
            return
        finally:
            lock.free()
        if was is not None and self.other is None:   # (one that was cut has kept nothing: fresh() does not see it)
            self.others_over()
        if not first and (news or self.other != was):
            self.tell()

    def _cut_short(self, d, tell):
        s = d["steps"][d["i"]] if type(d.get("i")) is int and 0 <= d["i"] < len(d["steps"]) else {}
        now, log = d.get("now") or {}, s.get("log") or ""
        self.cut = {"folder": d["folder"], "name": tagging.NAME if d.get("tagging") else s.get("name", ""), "row": now.get("row") or 0, "rows": now.get("rows") or 0, "place": now.get("place") or "", "at": d["beat"],
                    "restart": bool(d.get("restart")), "log": bool(log)}
        if tell:                                     # the first window that finds it writes it down
            self.on_cut(d, dict(self.cut, log=log))

    # -- whose folder is this?

    def reads(self, folder):
        """The first card that makes JXLs of the TIFFs or JPEGs in this folder, below it or around it; "": none."""
        f = lines.norm(folder)
        near = lambda a: bool(a) and (lines._inside(a, f) or lines._inside(f, a))
        with self.lock:
            return next((p["name"] for p in self.order() if p.get("origin") in ("tiff", "jpeg") and p.get("dest") == "jxl"
                         and any(near(lines.norm(r["src"])) for r in p["rows"])), "")

    def owners(self, folders):
        """The presets that read or write in these folders."""
        norm = lambda p: os.path.normcase(os.path.normpath(p))
        folders = {norm(f) for f in folders}
        return [p["name"] for p in in_order(self.presets) if any(_holds(r, f, norm) for r in p["rows"] for f in folders)]

    def writes(self, names, folder):
        """Do these presets put their files into this folder, or below it?"""
        norm = lambda p: os.path.normcase(os.path.normpath(p))
        at = norm(folder) if folder else ""
        return bool(at) and any(r["dst"] and (norm(r["dst"]) + os.sep).startswith(at + os.sep) for p in self.presets if p["name"] in names for r in p["rows"])

    # -- telling

    def public(self):
        with self.lock:
            now, by_line = {p["name"]: self.fingerprint(p) for p in self.presets}, self._lines()
            in_turn = lambda p: [by_line[p["name"]][n - 1] for n in self.in_turn(p)]
            folders = {p["name"]: len(p["rows"]) for p in self.presets}
            r = self.routine or self.last
            live = r.step.public() if self.busy and r.step and r.step.state != "done" else None
            mine = lambda c: c and os.path.normcase(c["folder"]) == os.path.normcase(toolkit.known_as(self.folder))
            return {"folder": self.folder, "own": toolkit.is_own(self.folder), "version": self.version, "problem": self.problem, "mends": self.mends,
                    "file": toolkit.presets_file(self.folder) if self.problem == "tk.config" else "", "notes_bad": bool(self.notes_bad), "half": self.half, "his_steps": self._his_steps(),
                    "reading": self.reading, "error": self.error, "busy": self.busy, "menu": self.menu,
                    "presets": [{**self._shown(p, now, by_line[p["name"]]), "lines": in_turn(p)} for p in self.order()],
                    "switches": {"problem": bool(self.folder and self.switches.problem), "can": self.can_choose, "undo": self.undo and {k: self.undo[k] for k in ("what", "id")}},
                    "warns": self.warns(by_line), "folders": self._heads_now(), "order": self._order_shown(),
                    "results": {k: dict(self._for_on(k, _told(v, v.get("folders", folders[k]), self._changed(k, v, now[k]), lambda v, k=k: self.missed(k, v))), stale=self.stale(k), whole=not v.get("lost") and _all_through(by_line[k]))
                                for k, v in self.results.items() if k in now},
                    "look": live, "waiting": self.queue,
                    "steps": [s["preset"] for s in self.turns()], "steps_problem": self.steps_problem,
                    "gaps": self.gaps(), "programs": self._programs(), "routine": r.public() if r else None,
                    "quick": self.quick.public(by_line, self.results, self.touched), "took": (self.took.get("look") or {}).get("spent"),
                    "tag": self.tag.public(), "other": self.other, "cut": {k: v for k, v in self.cut.items() if k != "folder"} if mine(self.cut) else None}

    def _heads_now(self):
        """The folders, in the order in which they run when it goes by folder."""
        heads, on = self.places()[0], self.by_hand["by_folder"] and self.folder_by_folder()[0]
        return [heads[k] for k in on] if on else self.heads()

    def _order_shown(self):
        """What the page needs to let somebody move things: what must stay before what, and what is
        not as the file and the lists have it. step: the steps in the file's order."""
        by, names = self.by_hand, [s["preset"] for s in self.steps]
        keys, why = self.folder_by_folder()
        heads, must = self.places()
        shown = [s["preset"] for s in self.turns()]
        return {"steps": {"must": self.must(), "hand": shown != names}, "lines": [p["name"] for p in self.presets if self.line_order(p)], "line_must": {p["name"]: m for p in self.presets if (m := self.line_must(p))},
                "folders": {"on": by["by_folder"] and not why, "why": why, "must": must, "keys": keys or list(heads), "hand": bool(keys) and keys != order.arranged(list(heads), [m[:2] for m in must])},
                "file": self._his_steps(), "mark": self.order_mark()}

    def may_allow(self, p):
        """May the user let it run from here? Where a steps file of theirs says
        what runs, that is not offered beside it."""
        return not (self.step_of(p["name"]) or self.why(p) or self.steps_problem or self._his_steps())

    def forget(self, names):
        """These presets are gone, by the user's own word: what was known of them
        goes, too, or another one of that name would begin with it."""
        with self.lock:
            key, gone = os.path.normcase(toolkit.known_as(self.folder)), set(names)
            for here in (self.results, self.counts, self.touched, self.lines, self.pace, self.was_off):
                for n in gone & set(here):
                    del here[n]
            self._unkept = {k: v for k, v in self._unkept.items() if k[1] not in gone}

            def drop(parts):
                for x in parts:
                    for n in gone & set(x) if isinstance(x, dict) else ():
                        del x[n]
            paths.update_json(results_file(), lambda d: drop([d.get(key)]))
            paths.update_json(counts_file(), lambda d: drop(d[key].values() if isinstance(d.get(key), dict) else ()))
            self._read = _stamps()
            try:
                if any(map(self.switches.has, gone)):
                    self.switches.change(lambda d: [d.pop(n, None) for n in gone] and None)
            except (switches.Unread, switches.NotWritten):
                pass

    def _his_steps(self):
        """Is there a steps file of the user's? Then only that says which of the user's presets run."""
        return bool(self.folder) and os.path.exists(os.path.join(self.folder, toolkit.STEPS))

    def _changed(self, name, r, now):
        """Is this number of a recipe that made other files than the present one?"""
        c = self.counts.get(name)
        return r.get("of") != now and not (c and c["of"] == r.get("of") and not routine.hard(self.changes(self.by_name(name))))

    def missed(self, name, r):
        """What of this result was not gone through (summary.left_out), an event
        once, by its own name: folders are counted in one way everywhere."""
        p, out = self.by_name(name), {}
        unit, folder = self.units(p) if p else ({}, {})
        for x in left_out(r, r.get("folders") if type(r.get("folders")) is int else 0):
            at = p["rows"][x["n"] - 1] if p and type(x["n"]) is int and 0 < x["n"] <= len(p["rows"]) else None
            u = unit[self.keys_of(p)[x["n"] - 1]] if at and (not x["src"] or lines.norm(x["src"]) == lines.norm(at["src"])) else ""
            if u and "|" not in u:
                src = folder[u]
                x = {**x, "src": os.path.dirname(src) if at["marker"] and os.path.basename(src).lower() == at["marker"].lower() else src}
            out.setdefault(u or (x["n"], x["src"]), x)
        return list(out.values())[:1000]

    def _for_on(self, name, r):
        """A result for the page. A look's numbers are those of the lines that
        are on now; part: of how many lines of the list, when that is not all."""
        p, run = self.by_name(name), r.get("run")
        off = self.off_keys(p)
        on = {n for n, k in enumerate(self.keys_of(p), 1) if k not in off}
        if not off and not r.get("off"):
            return r
        if r.get("ran"):
            return {**r, "part": r.get("units") or self.count(p, on)}
        some = {n: x for n, x in lines.pair(r["rows"], p["rows"], run).items() if n in on}
        return {**r, "part": self.count(p, some), "left_out": [x for x in r["left_out"] if x["n"] in on],
                "total": {c: sum(x[c] for x in some.values() if type(x.get(c)) is int) for c in COLUMNS} if r.get("total") else None}

    def warns(self, by_line=None, names=None):
        """Lines that are on and are fed by one that is off, or feed one:
        [{off: [preset, folder], kind: "dry" or "bare", names: the presets it is
        said of}]. names: only of these presets."""
        out = {}
        for p in in_order(self.presets):
            for x in (by_line or self._lines())[p["name"]] if names is None or p["name"] in names else ():
                for kind in ("dry", "bare"):
                    for q, src in x.get(kind) or ():
                        got = out.setdefault((kind, q, src), [])
                        if p["name"] not in got:
                            got.append(p["name"])
        return [{"off": [q, src], "kind": kind, "names": some} for (kind, q, src), some in out.items()]

    def _shown(self, p, now, of_line):
        c, pace = self.counts.get(p["name"]), self.pace.get(p["name"])
        e = self.entry(p["name"])
        changed, keys, by, (unit, folder), off = self.changes(p), self.keys_of(p), self.written(p["name"]), self.units(p), self.off_by(p, e)
        alone, gone = switches.fixed(unit, by), switches.lost(e)
        with_ = {unit[k]: u for k, u in off.items()}
        more = {u: {"src": folder[u], **({"fixed": True} if u in alone else {}), **(switches.why(e, u, with_[u]) if u in with_ else {})} for u in folder}
        new = [folder[u] for u in self.switches.fresh(p["name"], keys, by) if u not in with_] if gone else []
        return {**{k: v for k, v in p.items() if k not in ("whole", "reach", "marks", "trees")}, "off": len(with_), "kept": switches.kept(e, keys, by), "lost": [gone, sorted(new)] if new else None, "all_off": self.all_off(p["name"]), "to_come": not e["all"],
                "units": {u: x for u, x in more.items() if len(x) > 1 or "|" not in u}, "fixed": switches.why_fixed(e, keys, by) if alone and not p.get("made") else "", "swaps": self.swaps(p, of_line),
                "switches": "" if self.switches.problem else self.switch_sum(p["name"]), "unseen": self.unseen(p), "most": self.most(p, of_line), "theirs": whose.shown(p, self.theirs(p["name"])), "too": self.too(p["name"]), "exports": self.may_export(p), "why": self.why(p), "of": now[p["name"]], "asks": self.asks(p), "may": self.may_allow(p), "here": p["name"] in self.mine and not p.get("made"), "first": ((self.step_of(p["name"]) or {}).get("first") or {}).get("program", ""),
                "counted": c["at"] if c else None, "changes": changed, "again": bool(routine.hard(changed)), "uncounted": self.uncounted(p["name"]), "pace": pace}

    def _programs(self):
        """The user's own programs the steps file names: are they allowed as they are?"""
        out = []
        for name, (sha, bad) in self.sums.items():
            was = toolkit.allowed(self.folder, name)
            out.append({"name": name, "sha": sha, "problem": bad, "allowed": bool(sha) and was == sha, "changed": bool(was) and was != sha,
                        "steps": [s["preset"] for s in self.steps if s["first"] and s["first"]["program"] == name]})
        return out if self.steps else []

    def tell(self):
        """To the page. An error on the way there never touches what is running."""
        try:
            self.notify({"t": "today", **self.public()})
        except Exception as e:
            print(f"today: {type(e).__name__}: {e}", file=sys.stderr)


def read_presets(folder):
    """The presets of a jxl-photo folder and their lines, by a child of its own (presets.py): {"presets", ...}, or {"error"}."""
    try:
        c = engine.Child(paths.child_command("presets") + [folder], env=paths.toolkit_env(paths.logs_dir(), folder),
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            out, _ = c.p.communicate(timeout=120)
        finally:
            c.kill()
        return json.loads(out.decode("utf-8"))
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return {"error": f"{type(e).__name__}: {e}"[:300]}


def _stamps():
    """The files in which windows keep what they know, as they are at this instant."""
    out = []
    for f in (results_file(), counts_file()):
        try:
            s = os.stat(f)
            out.append((s.st_mtime_ns, s.st_size))
        except OSError:
            out.append(None)
    return out


def _has_more(y, x):
    """May this line of an earlier step (y) still make photos for the one that
    reads them (x)? What y did in a run before x's own is in x already."""
    if y.get("after") or y["s"] in ("todo", "stopped") or y["s"] == "look" and not y.get("ran"):
        return True
    return y["s"] in ("look", "word", "never", "changed", "stale", "unknown", "lost") and (not x.get("ran") or y.get("at", 0) > x["at"])


def _may_bring(y, z):
    """The same after a quick look: z is what that says of the earlier line, or
    None. What it could not see may bring more just as well."""
    if z and (z["s"] != "told" or any(map(z.get, ("new", "again", "dim", "part", "after")))):
        return True
    if z and y["s"] in ("never", "stale", "unknown", "lost"):                      # the dates are the newer answer
        return False
    return y["s"] == "gone" or _has_more(y, {"at": 0})


def _started():
    """When Windows was started, in seconds since 1970."""
    return time.time() - routine.clocks()[0]


def _told(v, folders, changed, missed):
    """A result for the page. What it is worth is asked anew each time: the
    file it was kept in may be of an older version, or edited."""
    folders = folders if type(folders) is int else 0
    v = {**v, "folders": folders}
    return dict(v, changed=changed, log=bool(v.get("log")), say=say(v, folders),
                left_out=missed(v) if v.get("state") in ("ok", "partly") else [])


def _all_through(of_line):
    """No tick beside a line that is off, that is fed by one that is off, or
    that the result knows nothing of."""
    return not any(x.get("off") or x.get("dry") or x["was"]["s"] == "never" for x in of_line)


def _names_lines(c):
    """A count of this version names its lines. One in which that is broken is
    none: it must not pass for an older one, which counts for all of them."""
    a, b = c.get("lines", {}), c.get("off", [])
    return isinstance(a, dict) and all(isinstance(v, str) for v in a.values()) and isinstance(b, list) and all(isinstance(k, str) for k in b)


def _same_list(p):
    """Is its list still the file that was read?"""
    if not p.get("list"):
        return True
    try:
        return os.path.getmtime(p["list"]["path"]) == p["list"]["at"]
    except OSError:
        return False


def _whole_lines(p):
    """Does its list end with a whole line? A program that was ended in the
    middle leaves half of one, and that would be another folder."""
    if not p.get("list"):
        return True
    try:
        with open(p["list"]["path"], "rb") as f:
            f.seek(max(0, os.path.getsize(p["list"]["path"]) - 2))
            return b"\n" in f.read()
    except OSError:
        return False


def _is_result(v):
    return isinstance(v.get("at"), (int, float)) and isinstance(v.get("rows"), list) and \
        (v.get("total") is None or isinstance(v["total"], dict)) and isinstance(v.get("state"), str)


def _holds(r, folder, norm):
    inside = lambda a, b: a == b or a.startswith(b.rstrip("\\/") + os.sep)
    if not r["src"]:
        return False
    if r["mode"] == 7 and inside(folder, norm(r["src"])):
        parts = folder.split(os.sep)
        return any(norm(r["marker"]) == a and b in (norm(r["from"] or "?"), norm(r["to"] or "?"))
                   for a, b in zip(parts, parts[1:]))
    if r["mode"] == 2:
        src = norm(r["src"])
        return inside(folder, norm(r["dst"])) or inside(folder, os.path.dirname(src) if
                                                        os.path.splitext(src)[1] else src)
    return False


def fitting(folder, steps, presets, own=()):
    """(the steps, None) when they go with these presets, else ([], why not).
    own: what this window may run besides (made.py). They never spoil the user's
    file: one whose preset is gone is passed over, and each has its place by what
    it reads."""
    names = [s["preset"] for s in steps]
    gone = next((n for n in names if n not in [p["name"] for p in presets]), None)
    if gone is not None:
        return [], {"key": "steps.no_preset", "what": gone, "line": toolkit.line_of(folder, gone)}
    late = out_of_order(names, presets)
    if late:
        return [], {"key": "steps.order", "what": late[0], "with": late[1], "line": toolkit.line_of(folder, late[0])}
    return placed(steps, [s for s in own if s["preset"] not in names], presets), None


def placed(steps, own, presets):
    """The steps with the window's own among them: each before the first that
    reads what it makes, else at the end; the user's stay in their order."""
    out, after = list(steps), {p["name"]: p["after"] for p in presets}
    names = [s["preset"] for s in own]
    for p in in_order([p for p in presets if p["name"] in names]):
        at = next((i for i, s in enumerate(out) if _reads(after, s["preset"], p["name"])), len(out))
        out.insert(at, next(s for s in own if s["preset"] == p["name"]))
    return out


def _reads(after, a, b, seen=()):
    """Does a read what b makes, also through others in between?"""
    return b in after.get(a, ()) or any(_reads(after, x, b, (*seen, a)) for x in after.get(a, ()) if x not in seen)


def out_of_order(names, presets):
    """(a step, a later one whose results it reads), or None: in that order its
    copies would be made from what was there before."""
    after = {p["name"]: p["after"] for p in presets}
    return next(((a, b) for i, a in enumerate(names) for b in names[i + 1:] if _reads(after, a, b) and not _reads(after, b, a)), None)


def in_order(presets):
    """A preset that reads another's results comes after it; otherwise as saved."""
    out, left = [], list(presets)
    while left:
        done = {p["name"] for p in out}
        p = next((p for p in left if not ({a for a in p["after"]} - done -
                                          {p["name"]}) & {q["name"] for q in left}), left[0])
        left.remove(p)
        out.append(p)
    return out


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_toolkit(app, b):
    """Which jxl-photo folder Today works with: from the Windows dialog, and
    only a folder that holds all the scripts in one release."""
    if b.get("do") == "forget":
        app.settings["toolkit"] = ""
    else:
        p = app.shell.pick_folder(str(b.get("title") or "")[:120])
        if not p:
            return {"cancelled": True}
        why = toolkit.release(p)[1] or toolkit.config_problem(p)
        if why:
            raise Problem(why)
        app.settings["toolkit"] = p
    app.save_settings()                              # its scripts are only started once this is written
    app.today.use(toolkit.in_use())
    return app.today.public()


def call_today(app, b):
    """The presets, lists and steps as they are now; nothing is counted. Without
    a chosen folder there may be presets for the program's own scripts now, or
    none any more."""
    t, now = app.today, toolkit.in_use()
    if toolkit.known_as(now) != toolkit.known_as(t.folder) and not t.busy and not t.quick.on:
        t.use(now)
    else:
        t.refresh()
    return app.today.public()


def call_allow(app, b):
    """The user's yes to a program of theirs that the steps file names: to
    the bytes the page spoke of, and only while they are the ones there."""
    name, sha = str(b.get("name")), str(b.get("sha"))
    if not any(s["first"] and s["first"]["program"] == name for s in toolkit.steps(app.today.folder)[0]):
        raise Problem("err.gone")
    _, now, why = toolkit.program(app.today.folder, name)
    if why or now != sha:
        app.today.refresh()
        raise Problem(why or "first.changed")
    toolkit.allow(app.settings, app.today.folder, name, sha)
    app.save_settings()
    app.today.refresh()
    return app.today.public()


def _theirs_file(app, b):
    """The first JXL of somebody's that stands in the way of a step, or the folder nobody can tell of."""
    x = app.today.theirs(str(b.get("name"))) or {}
    return (x.get("files") or [x.get("unread")])[0]


def call_routine(app, b):
    """Bring up to date: {steps: {preset: the recipe the page showed}}, or
    stop. held: which of them the page said do not start. The page can name presets of the steps file, and nothing else."""
    if b.get("do") in ("stop", "stop_now"):          # two words, so a double click is not the second one
        app.today.stop(b["do"] == "stop_now")
        return app.today.public()
    if b.get("do") in ("stop_other", "stop_other_now"):
        app.today.stop_other(b["do"] == "stop_other_now")
        return app.today.public()
    if b.get("do") == "tag_go":                      # some TIFFs could not be written: go on all the same
        if app.today.routine and app.today.routine.asks:
            app.today.routine.answer.set()
        return app.today.public()
    if b.get("do") == "pace":                        # the priority alone: how many at a time is the preset's
        if app.today.routine:
            app.today.routine.turn(b.get("priority"))
        return app.today.public()
    steps = b["steps"]
    if not isinstance(steps, dict):
        raise ValueError("steps")
    switched, sure = b.get("switches", {}), b.get("sure", {})
    if not isinstance(switched, dict) or not isinstance(sure, dict) or not all(type(n) is int for n in sure.values()):
        raise ValueError("switches")
    held = b.get("held")
    if held is not None and set(map(str, held)) != {n for n in steps if app.today.theirs(n)}:
        raise Problem("today.held_other")
    turn = None if b.get("order") is None else str(b["order"])                    # as the page showed it
    tag = b.get("tag")                               # a word only when the user said yes to it
    if tag is not None and not isinstance(tag, str):
        raise ValueError("tag")
    app.sheet.rest()
    _start(app, lambda: app.today.run(steps, switched, sure, turn, tag))
    return app.today.public()


def call_lines(app, b):
    """Switch units of the lists on or off (switches.py): {set: [{name, keys, on}]}, keys null
    for a whole preset and all its list gets later; or everything on; or an
    answer to a file of switches that can't be read (reset). undo: a word for
    what this was, when the page offers to take it back (do: undo, id)."""
    t = app.today
    try:
        if b.get("do") == "reset":
            t.forget_switches()
        elif b.get("do") == "undo":
            t.switch_back(b.get("id"))
        elif b.get("do") == "all_on":
            t.switch([(p["name"], None, True) for p in t.presets], "all_on")
        else:
            wanted = [(str(x["name"]), x["keys"], x["on"]) for x in b["set"]]
            if not wanted or not all(type(on) is bool and (keys is None or isinstance(keys, list) and keys and all(isinstance(k, str) for k in keys)) for _, keys, on in wanted):
                raise ValueError("set")
            t.switch(wanted, b["undo"] if b.get("undo") in ("only", "go") else "")
    except engine.Refused as e:
        raise Problem(str(e))
    return t.public()


def call_order(app, b):
    """In which order (order.py): {of: "steps", "lines" (of the preset `name`) or
    "places", order: [all of them]}, without an order as the file and the list have
    it; or {of: "by_folder", on}."""
    t, what, want = app.today, b.get("of"), b.get("order")
    if what not in ("steps", "lines", "places", "by_folder") or not (want is None or isinstance(want, list) and all(isinstance(n, str) for n in want)):
        raise ValueError("order")
    try:
        t.reorder(what, b.get("on") is True if what == "by_folder" else want, str(b.get("name") or ""))
    except engine.Refused as e:
        raise Problem(str(e))
    return t.public()


def call_look(app, b):
    """See what is new: a dry run of these presets, or stop."""
    if b.get("do") in ("stop", "stop_now"):
        app.today.stop(b["do"] == "stop_now")
        return app.today.public()
    _start(app, lambda: app.today.start([str(n) for n in b.get("names") or []]))
    return app.today.public()


def _start(app, begin):
    try:
        with app.work_lock:                          # (its passing files may go to the window's folder)
            begin()
    except engine.Refused as e:
        raise Problem(str(e) if str(e).startswith("today.") else "err.look", "" if str(e).startswith("today.") else str(e))


def _program(app, b):
    """The user's own program that a step names, to be read as text."""
    t, name = app.today, str(b.get("name"))
    named = any(s["first"] and s["first"]["program"] == name for s in t.steps)
    return os.path.join(t.folder, name) if named and not toolkit.program(t.folder, name)[2] else ""


CALLS = (Call("toolkit", call_toolkit, beside="run"), Call("today", call_today), Call("allow", call_allow, beside="run"),
         Call("lines", call_lines, beside="run"), Call("order", call_order, beside="run"),
         Call("routine", call_routine, beside=("stop", "stop_now", "stop_other", "stop_other_now", "pace", "tag_go")),
         Call("look", call_look, beside=("stop", "stop_now")))
PLACES = (Place("look", lambda app, b: (app.today.results.get(str(b.get("name"))) or {}).get("log", ""), "log"),
          Place("line", lambda app, b: app.today.folder_of(str(b.get("name")), str(b.get("key"))), "line"),
          Place("theirs", _theirs_file, "mark"), Place("toolkit", lambda app, b: app.today.folder), Place("first", _program),
          Place("presets", lambda app, b: toolkit.presets_file(app.today.folder) if app.today.folder else "", "mark"),
          Place("example", lambda app, b: str(paths.example_steps()), "mark"))
