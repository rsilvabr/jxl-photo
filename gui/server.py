"""The local server between the page and the program.

Only this computer, only this window: it listens on 127.0.0.1, every request
carries the token made at the start, and the Host and Origin must be its own.
The page never sends a path. It names photos by an id the server gave to files
the user picked, so no request can reach any other file.
"""
import hmac
import json
import mimetypes
import os
import queue
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import ahead, aside, compare, convert, engine, library, make, memory, pace, parts, paths, quicklook, results, reveal, see, sheet, today, toolkit, ways, work
from .calls import Call, Place, Problem, is_number as _is_number
from . import folders, jxl_places, news, origin, programs, thumbs  # noqa: E402 (Settings, "Programs")
from . import lists  # noqa: E402
from . import again, command, profiles, safe  # noqa: E402 (Convert's "More options", History)
from . import event_name, exported, renamed, several, several_save
from . import care, in_order  # (Settings, "Care of the archive")

MAX_BODY = 4 << 20                                   # (twenty thousand names of folders that were dropped: lists.py)
LEAST, MOST = 80, 1200                               # how high a row of photos can be (web/grid.js)
HINTS = ("slow",)                                    # said once
AROUND = ("dark", "mid", "light")                    # the grey around the photo
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' blob: data:; connect-src 'self'; font-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class App:
    """What the program knows; the handler below only translates HTTP."""

    def __init__(self, shell, initial=(), page=""):
        self.closing = False                         # the user closed the window during a run
        self.token = secrets.token_urlsafe(32)
        self.clients, self.clients_lock = [], threading.Lock()
        self.last_client = time.monotonic()
        self.ever = False
        self.settings = self._load_settings()
        self.saved = json.loads(json.dumps(self.settings))      # as the file has them, or would (save_settings)
        jxl_places.start()                           # before History lets go of anything
        pace.use(self.settings["computer"])
        self.work_why = work.settle(self.settings["work"])       # why the folder the user chose for passing files is not used
        self.work_lock = threading.RLock()           # held while it is changed or emptied, and while a run begins: never both
        self.use_shell(shell)
        self.col = None
        self.run = None
        self.plan = None
        self.outs, self.flats = {}, {}               # task -> folder the user chose; and for "all in one folder"
        self.ways = ways.Ways(self)
        self.sums = convert.Sums(self._compared)
        self.today = today.Today(self._today_event, lambda *a: self._keep(memory.of_step, *a),
                                 lambda *a: self._keep(memory.of_cut, *a), self._routine_over)
        self.today.made_here = lambda p: results.in_routine(self, p)
        self.today.tag.note = lambda record: self._keep(dict, record)
        self.make = make.Make(self)
        self.lists = lists.Lists(self)
        self.today.others_over = self.lists.run_over
        self.aside, self.aside_on = aside.Aside(self), False
        self.renamed, self.events, self.exported = renamed.Renamed(self), event_name.Events(self), exported.Exported(self)
        self.today.may_export = self.exported.can
        self.care, self.in_order = care.Care(self), in_order.InOrder(self)
        self.today.held, self.today.read_over = lambda: self.aside.busy or self.renamed.holds or self.in_order.holds, lambda: (self.aside.lists_read(), self.events.recheck())
        self.today.looked, self.today.anew, self.today.turned, self.today.watched = self.events.looked, self.events.drop, self.events.recheck, self.events.watched
        self.today.use(toolkit.in_use())
        self.slow = None                             # the hint about a hard disk that is on the screen
        self.about, self.about_known = None, threading.Event()
        self.unsettled = False                       # were the settings of the scripts others in the middle of a run? Then its photos are read again after it (safe.py)
        self.programs_used = None                    # the chosen copies Compare works with (programs.py)
        programs.tell = self.notify
        self.compare = compare.Compare(self.notify)
        self.compare.choice = self.settings["ahead"]
        self.sheet = sheet.Sheet(self.compare, self.notify)
        self.several = several.Several(self.compare, self.notify)
        self.compare.left = self.several.rest
        self.turn = 0                                # see compare.late()
        self.estimator = compare.Estimator(self.compare)
        self.est_want, self.est_cond = None, threading.Condition()
        threading.Thread(target=self._estimates, daemon=True).start()
        threading.Thread(target=self._ask_about, daemon=True).start()
        self.over = threading.Event()                # the window is closed
        threading.Thread(target=self.in_order.cuts, daemon=True, name="cut presses").start()
        news.begin(self)
        self.at = None                               # begun on Sync, for a folder (_begin_at)
        if page == "sync":
            self._begin_at(list(initial))
        elif initial:
            self.open_paths(list(initial))

    def _begin_at(self, picked):
        """Sync, for the one folder of the command line: the card that looks after it, else
        the page of a new routine filled in with it. Nothing is looked at, and it is not
        opened in Photos. sure: this is all there is to say; until then the presets are
        being read, or a drive takes its time."""
        f = os.path.abspath(picked[0]) if len(picked) == 1 else ""
        self.at = {"folder": f, "gone": False, "pick": "", "sure": False}

        def go():
            t, m, pick = self.today, self.make, ""
            gone = bool(f) and not os.path.exists(f)
            there = bool(f) and os.path.isdir(f)
            while there and t.reading and not t.closed:
                time.sleep(0.05)
            if t.closed:                             # the window is gone already
                return
            if there:
                pick = t.reads(f)
                # Presets that can't be read may have one for it: the page says that, and offers no new routine.
                if not pick and not t.error and not t.problem and not work.inside(f):
                    d = make.Draft(self, f)
                    if m.draft or m.doing:           # somebody was quicker
                        d.close()
                    else:
                        m.begin(d)
                        m.tell()
            self.at = {"folder": f if there or gone else "", "gone": gone, "pick": pick, "sure": True}
            self.notify({"t": "at", **self.at})
        threading.Thread(target=go, daemon=True, name="begin at").start()

    def use_shell(self, shell):
        self.shell = shell
        shell.place = self.settings["window"]
        shell.may_close = self.may_close
        return shell

    # -- events ---------------------------------------------------------------

    def notify(self, ev):
        with self.clients_lock:
            for q in self.clients:
                q.put(ev)

    # -- settings ---------------------------------------------------------------

    def _load_settings(self):
        try:
            s = json.loads(paths.settings_file().read_text("utf-8"))
        except (OSError, ValueError):
            s = {}
        s = s if isinstance(s, dict) else {}
        return {"lang": s.get("lang") if s.get("lang") in parts.LANGS.values() else "",
                "theme": s.get("theme") if s.get("theme") in ("dark", "light") else "dark",
                "recent": [r for r in s["recent"] if isinstance(r, str)][:8] if isinstance(s.get("recent"), list) else [],
                "window": s.get("window") if _is_place(s.get("window")) else None,
                "d": convert.clean_distance(s["d"], fine=True) if _is_number(s.get("d")) else 0.1,
                "e": min(9, max(1, int(s["e"]))) if _is_number(s.get("e")) else 7,
                "hinted": bool(s.get("hinted")), "large": bool(s.get("large")),
                "fold": s.get("fold") if isinstance(s.get("fold"), bool) else None,
                "around": s.get("around") if s.get("around") in AROUND else "",
                "ahead": s.get("ahead") if s.get("ahead") in ahead.CHOICES else "auto",
                "eyes": [t for t in s.get("eyes", []) if _is_test(t)][:60] if isinstance(s.get("eyes"), list) else [],
                "several": several.clean_sets(s.get("several")),
                "save_in": s["save_in"] if _is_folder(s.get("save_in")) else "",
                "grid": min(MOST, max(LEAST, int(s["grid"]))) if _is_number(s.get("grid")) and s["grid"] else 0,
                "open": _names(s.get("open")),
                "work": s["work"] if _is_folder(s.get("work")) else "",
                "works": [p for p in s["works"] if _is_folder(p)][:8] if isinstance(s.get("works"), list) else [],
                "hints": [h for h in s["hints"] if h in HINTS] if isinstance(s.get("hints"), list) else [],
                "lists_yes": [p for p in s["lists_yes"] if isinstance(p, str)][-200:] if isinstance(s.get("lists_yes"), list) else [],       # folder lists of the user's that may be changed here (lists.py)
                "toolkit": s["toolkit"] if isinstance(s.get("toolkit"), str) and os.path.isabs(s["toolkit"]) else "",
                "computer": pace.clean(s.get("computer")),
                "backup": s["backup"] if _is_folder(s.get("backup")) else "",
                "news": s.get("news") is not False, "origin": origin.clean(s.get("origin")),
                "allowed": {k: v for k, v in s["allowed"].items() if isinstance(v, str)} if isinstance(s.get("allowed"), dict) else {}}

    def save_settings(self):
        """Only what this window changed since it read or wrote them: another one may have chosen something else meanwhile."""
        now = json.loads(json.dumps(self.settings))
        mine = {k: v for k, v in now.items() if k not in self.saved or self.saved[k] != v}
        if paths.update_json(paths.settings_file(), lambda d: {**now, **(d if isinstance(d, dict) else {}), **mine}):
            self.saved.update(mine)

    def _ask_about(self):
        def there(name):
            try:
                return paths.tool(name)
            except Problem:                          # chosen, and gone: that has its own sentence
                return True
        a = {"version": "", "unsafe": [], "missing": [t for t in ("cjxl", "djxl", "exiftool", "magick", "butteraugli_main", "ssimulacra2")
                                                       if not there(t)]}
        try:
            programs.settle(self)
            a.update(safe.about())
            pace.heard(a)
            self.compare.thumb = a.get("thumb", True)
        except Exception as e:
            a["broken"] = str(e)[:300]
        self.about = a
        self.about_known.set()
        self.notify({"t": "about", **a})

    # -- photos -----------------------------------------------------------------

    def open_paths(self, picked, root=""):
        """root: the folder all of them are shown under (see.py); else that of the first."""
        picked = [p for p in picked if os.path.exists(p)]
        if not picked:
            raise Problem("err.gone")
        if self.run and self.run.busy:
            raise Problem("err.run_on")
        if self.col:
            self.col.stop()
        self.col, self.unsettled = library.Collection(picked, self._col_changed, self._words, root=root, on_found=self._found), False
        self.sheet.forget()
        self.compare.forget()
        self.compare.photos.clear()
        self.compare.current = None
        self.estimator.samples.clear()
        self.outs.clear(), self.flats.clear()
        self.sums.rest()
        self.plan = None
        if self.col.is_folder:
            r = [p for p in self.settings["recent"] if os.path.normcase(p) != os.path.normcase(picked[0])]
            self.settings["recent"] = ([picked[0]] + r)[:8]
            self.save_settings()
        return self.col.public()

    def _found(self, col):
        return results.in_folders(self, col)

    def _compared(self):
        """Something is known of what is read behind the page. The photos are told anew when
        some of them turned out to be made here."""
        if self.col and results.news(self.col):
            self._col_changed(self.col)
        self.notify({"t": "compared"})

    def _col_changed(self, col):
        if col is self.col:
            self.notify({"t": "photos", **col.public()})

    def _words(self, col, words):
        if col is self.col:
            self.notify({"t": "words", "id": col.id, "words": words})

    def item(self, id_):
        it = self.col.by_id.get(str(id_)) if self.col else None
        if it is None:
            raise Problem("err.gone", status=404)
        return it

    def items(self, kinds, made=results.KINDS):
        """The photos of these kinds. made: of which kinds also what was made from another
        photo here (results.py); Convert names them, everybody else takes all."""
        if not self.col:
            raise Problem("err.gone")
        out = {} if {*results.KINDS} <= {*made} else results.of(self.col)
        return [i for i in self.col.items if i.kind in (kinds or ()) and (i.id not in out or i.kind in made)]

    # -- requests ----------------------------------------------------------------

    def get_state(self, q):
        self.turn = 0                                # a page that starts counts from the beginning
        return {"settings": {**self.settings, "recent": [
                    {"n": n, "name": os.path.basename(p) or p, "path": p}
                    for n, p in enumerate(self.settings["recent"])]},
                "system_lang": system_language(), "about": self.about, "version": paths.version(),
                "photos": self.col.public() if self.col else None,
                "defaults": convert.DEFAULTS, "computer": pace.public(),
                "stops": sorted(compare.STOPS), "ahead": self.compare.ahead(),
                "asks_on_close": self.shell.page_asks_on_close, "own": self.shell.own,
                "run": self.run.public() if self.run else None, "at": self.at,
                "today": self.today.public(), "make": self.make.public(), "lists": self.lists.public(), "aside": self.aside.public(), "renamed": self.renamed.public(), "event": self.events.public(), "in_order": self.in_order.public(), "memory": memory.public()}

    def call(self, name, b):
        """The answer to a request of the page. Whether it may be asked for now,
        its table says (calls.py)."""
        c = self.CALLS[name]
        if c.beside is not True and not (isinstance(c.beside, tuple) and b.get("do") in c.beside):
            if c.beside != "run" and self.run and self.run.busy:
                raise Problem("err.run_on")
            if self.today.busy:
                raise Problem("err.look_on")
            if self.aside.busy:
                raise Problem("aside.on")
            if self.renamed.busy:
                raise Problem(self.renamed.word, status=409)
            if self.in_order.busy:
                raise Problem("ord.on", status=409)
            if c.beside != "run" and name != "programs" and programs.busy():
                raise Problem("prog.busy", status=409)
        return c.do(self, b)

    def _new_settings(self, b):
        if b.get("lang") in parts.LANGS.values():
            self.settings["lang"] = b["lang"]
        if b.get("theme") in ("dark", "light"):
            self.settings["theme"] = b["theme"]
            self.shell.set_theme(b["theme"] == "dark")
        if b.get("around") in AROUND:
            self.settings["around"] = b["around"]
        if b.get("ahead") in ahead.CHOICES:
            self.settings["ahead"] = b["ahead"]
            self.compare.choose(b["ahead"])
        for k in ("large", "fold"):
            if isinstance(b.get(k), bool):
                self.settings[k] = b[k]
        if _is_number(b.get("grid")):                # 0: as large as the page allows
            self.settings["grid"] = min(MOST, max(LEAST, int(b["grid"]))) if b["grid"] else 0
        if isinstance(b.get("several"), dict):       # the pictures of Compare's grid
            self.settings["several"] = several.clean_sets(b["several"])
        if isinstance(b.get("open"), list):          # the cards of Sync that show their lines
            self.settings["open"] = _names(b["open"])
        if b.get("hint") in HINTS:
            self._said(b["hint"])
        if b.get("hinted") is True:
            self.settings["hinted"] = True
        if _is_number(b.get("d")) and _is_number(b.get("e")):
            self.settings["d"], self.settings["e"] = convert.asked(b, fine=True)
        self.save_settings()
        return {}

    def _estimates(self):
        while True:
            with self.est_cond:
                while self.est_want is None:
                    self.est_cond.wait()
                want, self.est_want = self.est_want, None
            d, e, kinds, copies, scan = want
            said = {"t": "estimate", "d": d, "e": e, "copies": copies, "scan": scan}
            try:
                if not self.col or not self.col.done:          # of half the photos it would say far too little; the next plan asks again
                    self.notify({**said, "r": None})
                    continue
                known = None
                p = self.compare.current
                if p and p.kind in (("jpeg", "jxl") if copies else ("tiff",)) and not (p.kind == "jpeg" and d == 0):
                    r = p.results.get((d, e))          # (a TIFF opened there is made into a master, not a copy)
                    if r and r.size and not r.kept:
                        known = (p.item, r.size)
                items = [i for i in self.items(kinds) if i.ok and (copies or i.kind != "jxl")]
                r = self.estimator.estimate(items, d, e, known, copies, scan)
                self.notify({**said, "n": len(items), "in": sum(i.size for i in items),
                             "in_by": {k: sum(i.size for i in items if i.kind == k) for k in {i.kind for i in items}},
                             "exact": bool(known), "r": r})
            except Exception:
                self.notify({**said, "r": None})

    # -- converting ----------------------------------------------------------------

    def _run_event(self, ev):
        over = ev["state"] == "done"
        if over:
            self.compare.paused = False
        _calmly(self.shell.progress, {"done": "", "paused": "paused"}.get(ev["state"], "run"), ev["progress"])
        self.notify(ev)
        if not over or self.run.heard:               # (a word more after its end: a run is written down once)
            return
        self.run.heard = True
        if not self._keep(memory.of_convert, self.run):      # the page says so, beside what was made
            _calmly(self._not_in_history)
        self.lists.run_over()
        self.make.tell()                             # can what it made be kept up to date?
        _calmly(self.shell.call)
        if self.closing:
            self.shell.stop()

    def tell_past(self):
        """What the notes of runs that were cut brought into History (begun.py, event_name.py)."""
        _calmly(self.events.cut)
        self.notify({"t": "memory", **memory.public()})

    def _not_in_history(self):
        self.run.unsaved.append("history")
        self.notify({"t": "run", **self.run.public(True)})

    # -- the folder for passing files (work.py)

    @property
    def working(self):
        return bool(self.run and self.run.busy or self.today.busy or self.aside.busy or self.renamed.busy or self.in_order.busy)

    def work_places(self):
        """Where windows of this user may have left something."""
        return [p for p in dict.fromkeys([self.settings["work"], *self.settings["works"]]) if p]

    def _settle(self):
        """Before a piece of work: is the chosen folder still good? True when
        another one is used from now on. Never in the middle of a run."""
        with self.work_lock:
            return not self.working and self._settled()

    def _settled(self):
        was, known = work.chosen_now(), {r["src"] for p in self.today.presets for r in p["rows"]}
        lost = not work.there()
        why = work.settle(self.settings["work"], known, stay=False)
        if why == "work.full":
            if work.used(self.work_places())[0] > work.ROOM_NOW:       # full of what this window keeps itself
                self._empty()
            why = work.settle(self.settings["work"], known)
        new = was != work.chosen_now() or lost
        if new:
            self.compare.drop()
            self.sheet.forget()
            engine.probe.rest()
        if why != self.work_why:
            self.work_why = why
            self.notify({"t": "work", "why": why, "chosen": self.settings["work"]})
        return new

    def _empty(self):
        self.compare.drop()
        self.sheet.forget()
        engine.probe.rest()
        work.empty_now(self.work_places())

    def _said(self, hint):
        self.settings["hints"] = list(dict.fromkeys(self.settings["hints"] + [hint]))
        self.save_settings()

    # -- Today

    def _today_event(self, ev):
        r = ev["routine"]
        if not (self.run and self.run.busy or self.aside.busy):
            bar, at = (r["bar"] or {}, r["steps"][r["i"]]) if ev["busy"] and r else ({}, None)
            says = [f"{bar['a']}/{bar['n']}" if bar.get("kind") in ("photos", "here", "passed") else "",
                    at["name"] + (f" ({r['i'] + 1}/{len(r['steps'])})" if len(r["steps"]) > 1 else "")] if at else []
            self.shell.progress("run" if ev["busy"] else "", bar.get("x", 0.0), " - ".join(filter(None, says)))      # the numbers of the page
            self.compare.paused = ev["busy"] and bool(r) and not r["dry"]       # the computer is wanted for the photos
        self.notify(ev)

    def _keep(self, make, *what):
        """Into the memory. It is a comfort: nothing else waits for it or fails with it.
        False when it did not get there, else its number."""
        try:
            run = make(*what)
            id_ = memory.add(run) if run else True
            self.notify({"t": "memory", **memory.public()})
            return id_
        except Exception as e:
            print(f"history: {type(e).__name__}: {e}", file=sys.stderr)
            return False

    def _routine_over(self, r):
        if not r.dry:
            self.lists.run_over()
        if r.over and not r.dry:
            self._keep(memory.of_over, r, toolkit.known_as(r.folder))
        self.shell.call()
        if self.closing and not (self.run and self.run.busy):
            self.shell.stop()

    # -- the page that frees space

    def aside_event(self, ev):
        j, was = ev["job"], self.aside_on
        self.aside_on = bool(j)
        if (j or was) and not (self.run and self.run.busy):
            self.shell.progress("run" if j else "", j["x"] if j else 0.0, f"{j['done']}/{j['n']}" if j and j["n"] else "")
            self.compare.paused = bool(j) and not j["looks"]      # the computer is wanted for the photos
        self.notify(ev)

    def aside_over(self, do):
        if do not in ("look", "erase_look"):
            _calmly(self.shell.call)
            self.today.refresh()                     # its lists are the same, what lies in them is not
            self.lists.run_over()
        if self.closing and not self.working:
            self.shell.stop()

    def renamed_over(self):
        self.lists.run_over()
        if self.closing and not self.working:
            self.shell.stop()

    def in_order_event(self, ev):
        j = ev["job"]
        _calmly(self.shell.progress, "run" if j else "", j["x"] if j else 0.0, f"{j['done']}/{j['n']}" if j else "")
        self.notify(ev)

    def in_history(self, press):
        """A press of "Care of the archive" is over, or was found cut (in_order.py)."""
        self._keep(memory.of_press, press)

    def in_order_over(self):
        _calmly(self.shell.call)
        self.lists.run_over()
        if self.closing and not self.working:
            self.shell.stop()

    # -- the window is closed during a run

    def may_close(self):
        """Asked by the window, on its own thread. No: the page asks the user."""
        if not (self.run and self.run.busy or self.today.running or self.aside.writes or self.renamed.writes or self.in_order.busy) or not self.clients:
            return True                              # close() lets the photos under way finish
        self.notify({"t": "closing", "finishing": self.closing})
        return False

    def _close(self, b):
        """The user's answer: finish the photos under way, then close."""
        self.closing = b.get("do") == "finish"
        if self.closing:
            if self.run and self.run.busy:
                self.run.cancel()
            if self.today.running:
                self.today.stop()
            self.aside.stop()
            self.renamed.stop()
            self.in_order.stop()
            if not (self.run and self.run.busy or self.today.running or self.aside.busy or self.renamed.busy or self.in_order.busy):
                self.shell.stop()
        return {}

    def close(self):
        """The window is gone: photos under way are finished, nothing new starts."""
        if self.shell.place != self.settings["window"]:
            self.settings["window"] = self.shell.place
            self.save_settings()
        self.today.close()
        self.aside.close()
        self.renamed.close()
        self.in_order.close()
        self.events.close()
        self.care.close()
        self.make.close()
        self.lists.close()
        self.sheet.rest()
        if self.run and self.run.busy:
            self.run.cancel()
            self.run.wait(1800)
            if self.run.busy:
                self.run.cancel(now=True)            # one that hangs: nobody is there any more to press "Stop now"
                self.run.wait(60)
        self.ways.close()
        self.sums.rest(over=True)
        self.sheet.close()
        self.compare.close()
        if self.col:
            self.col.stop()
        engine.probe.close()
        programs.close()
        self.over.set()


def _calmly(f, *a):
    """What only decorates never keeps the end of a run from being told."""
    try:
        f(*a)
    except Exception as e:
        print(f"{getattr(f, '__name__', 'window')}: {type(e).__name__}: {e}", file=sys.stderr)


def _names(x):
    """Names of presets, as many as a page can show."""
    return list(dict.fromkeys(n for n in x if isinstance(n, str) and 0 < len(n) <= 200))[:100] if isinstance(x, list) else []


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e6


def _is_test(t):
    return isinstance(t, dict) and all(_is_number(t.get(k)) for k in ("d", "e", "right", "of")) and \
        type(t.get("when")) is int and \
        all(isinstance(t.get(k), str) for k in ("key", "how", "name"))


def _is_folder(p):
    return isinstance(p, str) and 0 < len(p) < 1000 and os.path.isabs(p) and "\0" not in p


def _is_place(w):
    return isinstance(w, list) and len(w) == 5 and all(_is_number(x) for x in w[:4]) and \
        isinstance(w[4], bool)


def system_language():
    """The language of Windows, where the window speaks it, else "en"."""
    try:
        import ctypes
        return parts.LANGS.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
    except (AttributeError, OSError):
        return "en"


# --- everything the page can ask for --------------------------------------------

MODULES = (library, compare, sheet, convert, work, today, make, see, quicklook, memory, reveal)      # each with its tables (calls.py)
OWN = (Call("settings", App._new_settings), Call("close", App._close))
OWN_PLACES = (Place("logs", lambda app, b: str(paths.logs_dir())), Place("data", lambda app, b: str(paths.data_dir())))
MODULES += (ways, programs, origin, thumbs, folders, news, pace, aside)   # Settings, "Programs" and "Performance"
MODULES += (profiles, command, again, lists, safe)
MODULES += (renamed, event_name, exported)
MODULES += (several, several_save)
MODULES += (care, in_order)                          # Settings, "Care of the archive"


def _by_name(rows):
    d = {r.name: r for r in rows}
    if len(d) != len(rows):
        raise ValueError("two of one name: " + ", ".join(sorted(r.name for r in rows)))
    return d


App.CALLS = _by_name([*OWN, *(c for m in MODULES for c in getattr(m, "CALLS", ()))])
App.PLACES = _by_name([*OWN_PLACES, *(p for m in MODULES for p in getattr(m, "PLACES", ()))])


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "jxl-photo", ""
    app: App = None

    def log_message(self, *a):
        pass

    def setup(self):
        super().setup()
        import socket
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    # -- the door -------------------------------------------------------------

    def _allowed(self, q):
        port = self.server.server_address[1]
        if self.headers.get("Host") != f"127.0.0.1:{port}":
            return False
        o = self.headers.get("Origin")
        if o is not None and o != f"http://127.0.0.1:{port}":
            return False
        if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            return False
        t = self.headers.get("X-Token") or (q.get("t") or [""])[0]
        return hmac.compare_digest(t.encode(), self.app.token.encode())

    def _send(self, body, ctype="application/json", status=200, cache=False):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, max-age=3600" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(body)

    def _refuse(self, status):
        self.close_connection = True
        self._send(b"", "text/plain", status)

    def _do(self, f):
        try:
            f()
        except Problem as e:
            self._send({"error": e.key, "detail": e.detail}, status=e.status)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except (KeyError, ValueError, TypeError, IndexError) as e:
            self._send({"error": "err.internal", "detail": f"{type(e).__name__}: {e}"[:300]}, status=400)
        except Exception as e:
            self._send({"error": "err.internal", "detail": f"{type(e).__name__}: {e}"[:300]}, status=500)

    def do_GET(self):
        u = urlsplit(self.path)
        q = parse_qs(u.query)
        if not self._allowed(q):
            return self._refuse(403)
        if u.path == "/api/events":
            return self._events()
        if u.path == "/api/thumb":
            return self._do(lambda: self._thumb(q))
        if u.path == "/api/state":
            return self._do(lambda: self._send(self.app.get_state(q)))
        if u.path == "/strings.json":
            return self._do(lambda: self._send(parts.words()))
        return self._do(lambda: self._static(u.path))

    def do_POST(self):
        u = urlsplit(self.path)
        n = max(0, int(self.headers.get("Content-Length") or 0))
        may = self._allowed({}) and n <= MAX_BODY            # a POST needs the header, not the address
        if not may:
            self.connection.settimeout(5)                    # (whoever promised more than comes is not waited for)
        try:
            body = self.rfile.read(min(n, MAX_BODY))         # also what is refused: with some of it unread Windows would break the line off, and no 403 arrive
        except OSError:
            if may:
                raise                                        # half a request is never taken for an empty one
        if not may:
            return self._refuse(403)

        def go():
            b = json.loads(body or b"{}")
            if not isinstance(b, dict):
                raise ValueError("an object is expected")
            name = u.path.removeprefix("/api/")
            if name == u.path or name not in self.app.CALLS:
                return self._refuse(404)
            a = self.app.call(name, b)
            self._send(a, "application/octet-stream" if isinstance(a, bytes) else "application/json")
        self._do(go)

    # -- answers ----------------------------------------------------------------

    def _thumb(self, q):
        size, then = ((int(x) if x.isdecimal() and int(x) in library.SIZES else 0) for x in ((q.get(k) or [""])[0] for k in ("s", "then")))
        it = self.app.item((q.get("id") or [""])[0])
        if not work.there():
            self.app._settle()
        b = it.picture(size) if size else it.thumb(then)
        if not b:
            return self._refuse(404)
        self._send(b, "image/jpeg", cache=True)
        col = self.app.col
        if col and not size and it.id in col.by_id:
            col.looked(it)

    def _static(self, path):
        name = "index.html" if path == "/" else path[1:]
        if not re.fullmatch(r"[a-z0-9_-]+\.(html|css|js|json|svg|png|ico)", name):
            return self._refuse(404)
        f = paths.WEB_DIR / name
        if name == "icon.ico":
            f = paths.ICON_ICO
        if not f.is_file():
            return self._refuse(404)
        b = parts.index().replace("%TOKEN%", self.app.token).encode() if name == "index.html" else f.read_bytes()
        t = {"js": "text/javascript", "ico": "image/x-icon"}.get(name.rsplit(".", 1)[1]) or \
            mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._send(b, t + ("; charset=utf-8" if t.startswith("text/") else ""))

    def _events(self):
        q = queue.Queue()
        app = self.app
        with app.clients_lock:
            app.clients.append(q)
            app.ever = True
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b": hello\n\n")
            q.put({"t": "programs", **programs.public()})      # each page begins with what is known, and hears what changes
            q.put({"t": "news", **news.public(app)})
            self.wfile.flush()
            while True:
                try:
                    ev = q.get(timeout=2)
                    self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
                except queue.Empty:
                    self.wfile.write(b": .\n\n")
                self.wfile.flush()
        except (ConnectionError, OSError):
            pass
        finally:
            self.close_connection = True
            with app.clients_lock:
                app.clients.remove(q)
                app.last_client = time.monotonic()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 64

    def handle_error(self, request, client_address):
        pass


def serve(app):
    h = type("H", (Handler,), {"app": app})
    s = Server(("127.0.0.1", 0), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}/?t={app.token}"
