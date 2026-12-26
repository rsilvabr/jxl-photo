"""Which copy of libjxl, ExifTool and ImageMagick jxl-photo runs: here, in its
menu and in every scheduled run, for the choice is jxl-photo's own (its file
.jxl_photo_programs.json) and not this window's.

jxl-photo answers and writes, this module only asks: `setup --json` says what
runs, `setup --json --do ...` changes it and puts its questions, one JSON line
each. The page gives those questions its own words (web/programs.js). What is
not answered with a clear yes is a no.

- Compare starts cjxl and djxl itself, Convert lets the scripts start them. Both
  take the copy named here: `path_of()`, through paths.tool().
- The answer is kept, and asked for again when the file or a chosen program is
  another one than before.
- A chosen copy that is gone is never replaced by another in silence: `Gone`.
"""
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from . import engine, paths, thumbs, toolkit
from .calls import Call, Problem

FILE, ENV = ".jxl_photo_programs.json", "JXLPHOTO_PROGRAMS"
SLOTS = ("masters", "libjxl", "exiftool", "magick")
NAMES = {"libjxl": ("cjxl", "djxl", "jxlinfo"), "exiftool": ("exiftool", "exiftool-k", "exiftool(-k)"), "magick": ("magick",)}
OF = {n: unit for unit, names in NAMES.items() for n in names}
LABEL = {"libjxl": "libjxl", "exiftool": "ExifTool", "magick": "ImageMagick"}
PATIENCE = 120                                       # seconds for one answer of jxl-photo
AGAIN = 10                                           # ... and before it is asked again when it gave none


class Gone(Problem):
    """What was chosen can't run, so nothing does: one sentence on the page.
    Its text is for a log line; web/convert.js knows it by "chosen in jxl-photo"."""

    def __init__(self, name="", why=""):
        super().__init__("prog.stopped", "", 409)
        self.text = f"{name or 'a program'} chosen in jxl-photo can't run: {why}"

    def __str__(self):
        return self.text


# --- what was chosen --------------------------------------------------------------------

class _Known:
    """The last answer: `full` as jxl-photo gave it (None: nobody asked, or
    nothing is chosen), `chosen` {place: {folder, version, ok, why}}. back: how
    often a program that was gone came back."""

    def __init__(self):
        self.stamp, self.full, self.chosen, self.problem, self.until, self.said, self.back = None, None, {}, "", 0.0, None, 0


_lock, _known = threading.RLock(), _Known()
tell = lambda ev: None                               # server.App: an event for the page


def place_of_choice():
    """The file that holds the choice, by jxl-photo's own rule (_programs_file;
    a test holds the two together). None: there is no choice to be made."""
    env = os.environ.get(ENV)
    if env is not None:
        env = env.strip().strip('"')
        return Path(env) if env else None
    beside = paths.SCRIPTS_DIR / FILE
    if _sign(beside) is not None:
        return beside
    try:
        return Path(os.environ.get("USERPROFILE") or Path.home()) / FILE
    except RuntimeError:
        return None


def _sign(file):
    """What tells one file from another under its name; None: there is none,
    "?": Windows does not say."""
    try:
        s = os.stat(file)
        return s.st_mtime_ns, s.st_size, s.st_ino
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError):
        return "?"


def _files(chosen):
    return tuple((p, c["folder"], tuple(_sign(os.path.join(c["folder"], n + ".exe")) for n in NAMES[_unit(p)])) for p, c in sorted(chosen.items()))


def _unit(place):
    return "libjxl" if place == "masters" else place


def _asked():
    """jxl-photo is asked, which takes some seconds: (the file as it was before,
    the answer, or why there is none)."""
    file = place_of_choice()
    before = str(file), _sign(file) if file else None
    try:
        return before, _answer(), ""
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError) as e:
        return before, None, f"jxl-photo gives no answer ({e})"[:300]


def _take(k, before, full, why):
    """No answer is no "nothing chosen": then nothing runs, as long as a choice
    may be there."""
    was = gone(k)
    k.full, k.problem = full, why or full.get("file_problem") or ""
    k.chosen = {r["place"]: {x: r[x] for x in ("folder", "version", "ok", "why")} for r in full["runs"] if r["from"] == "chosen"} if full else {}
    k.until = time.monotonic() + AGAIN if why else 0.0
    k.stamp = (*before, _files(k.chosen))
    k.back += bool(was and not gone(k))


def _answer():
    c = engine.Child(engine.setup_cmd(), env=setup_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = c.p.communicate(timeout=PATIENCE)
    finally:
        c.kill()
    line = (out.decode("utf-8", "replace").strip().splitlines() or [""])[-1]
    try:
        d = json.loads(line)
    except ValueError:
        raise ValueError(err.decode("utf-8", "replace").strip()[-200:] or "it said nothing") from None
    if not isinstance(d, dict) or "runs" not in d:
        raise ValueError(str(d.get("error") if isinstance(d, dict) else d)[:200])
    return d


def setup_env():
    """The setup's lock lies in the folder for passing files, where the menu
    looks for it too: so it gets the one of Windows, not the window's."""
    env = paths.child_env()
    for k in ("TEMP", "TMP"):
        env.pop(k, None)
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def now():
    """What is chosen at this moment. Nothing chosen, as for nearly everybody,
    costs one look at the disk and starts no program."""
    with _lock:
        k, file = _known, place_of_choice()
        if file is None or (_sign(file) is None and os.environ.get(ENV) is None):
            if k.stamp != (str(file), None, ()):
                k.full, k.chosen, k.problem, k.stamp = None, {}, "", (str(file), None, ())
        elif k.stamp != (str(file), _sign(file), _files(k.chosen)) or (k.until and time.monotonic() > k.until):
            _take(k, *_asked())
        _say()
        return k


def _say():
    """To the page, when there is something new to say."""
    p = public()
    if p != _known.said:
        _known.said = p
        tell({"t": "programs", **p})


def path_of(name, masters=False):
    """The chosen copy of a tool; None when it runs as it comes. masters: the
    libjxl that makes masters of TIFFs may be one of its own."""
    unit = OF.get(name)
    if unit is None:
        return None
    k = now()
    if k.problem:
        raise Gone("a program", k.problem)
    c = (k.chosen.get("masters") if masters and unit == "libjxl" else None) or k.chosen.get(unit)
    if c is None:
        return None
    for n in NAMES[unit] if unit == "exiftool" else (name,):
        f = os.path.join(c["folder"], n + ".exe")
        if c["ok"] and os.path.isfile(f):
            return f
    raise Gone(f"{LABEL[unit]} {c['version']}", c["why"] or f"{c['folder']} does not hold it")


def ready():
    """Before anything is made: is all that was chosen there? jxl-photo's own
    scripts would each refuse, photo by photo."""
    g = gone(now())
    if g:
        raise Gone(g["name"], g["why"])


def gone(k):
    if k.problem:
        return {"place": "", "name": "", "why": k.problem}
    for place in SLOTS:
        c = k.chosen.get(place)
        if c and not c["ok"]:
            return {"place": place, "name": f"{LABEL[_unit(place)]} {c['version']}", "why": c["why"]}
    return None


def fine():
    """Does the libjxl that makes masters now go below 0.05? Only when jxl-photo
    says so of its version."""
    return _fine(now())


def _fine(k):
    return bool(k.full) and (k.full.get("masters") or {}).get("distance_floor") == 0.01


def public():
    """For the page, without asking anybody: what is known now."""
    return {"known": _known.stamp is not None, "gone": gone(_known), "fine": _fine(_known), "talk": _talk.public() if _talk else None}


# --- another copy than before ---------------------------------------------------------------

def uses():
    """What is in use; another value too when a copy that was gone is back, for
    what failed meanwhile (the pages of scans, for one) has to be asked again."""
    k = now()
    return k.back, *((p, c["folder"], c["version"]) for p, c in sorted(k.chosen.items()))


def settle(app):
    """Programs that are kept open, and what they made in Compare, belong to the
    copy they were started with. True: another one is used from now on, and all
    that was open has to be made again. Never in the middle of a run."""
    if uses() == app.programs_used:
        return False
    with app.work_lock:
        if app.working:
            return False
        was, app.programs_used = app.programs_used, uses()
        if was is None:                              # the first look: nothing was made yet
            engine.probe.rest()
            return False
        app._empty()
        app.estimator.samples.clear()
        if app.col:                                  # it could not be read with a program that was gone
            app.col.tiffs, app.col.tiffs_error, app.col._sorting = None, "", False
    app.notify({"t": "programs", **public(), "moved": True})
    return True


def before(app):
    """What Compare and Convert ask before each piece of work."""
    ready()
    return settle(app)


class Hold:
    """The copies a conversion began with. All its photos are made with them,
    whatever is chosen in jxl-photo's menu meanwhile: its scripts get this choice
    in a file of its own."""

    def __init__(self):
        self.chosen = {p: dict(c) for p, c in now().chosen.items()}
        self.files, self.lock = _files(self.chosen), threading.Lock()

    def file(self, folder):
        """Its place, written when it is first asked for; "" when nothing is chosen."""
        if not self.chosen:
            return ""
        f = Path(folder) / "programs.json"
        with self.lock:
            if not f.is_file():
                f.parent.mkdir(parents=True, exist_ok=True)
                rows = [{"program": _unit(p), "version": c["version"], "folder": c["folder"]} for p, c in self.chosen.items()]
                f.write_text(json.dumps({"schema": 1, "programs": rows, "use": {p: c["folder"] for p, c in self.chosen.items()}}, ensure_ascii=False), "utf-8")
        return str(f)

    def gone(self):
        """Why one of them can't go on, or "". (An ExifTool that was updated in
        its folder can.)"""
        for (place, folder, was), (_, _, is_) in zip(self.files, _files(self.chosen)):
            if any(a not in (None, b) and (b in (None, "?") or _unit(place) == "libjxl") for a, b in zip(was, is_)):
                now()                                # the page hears of it, if it is still the choice
                return str(Gone(f"{LABEL[_unit(place)]} {self.chosen[place]['version']}", f"{folder} does not hold it any more"))
        return ""


# --- one change, and the questions about it ------------------------------------------------------

class Talk:
    """`setup --json --do ...`, one or several after another. jxl-photo decides
    and writes; its questions wait here until the page answers. steps:
    [(action, program, value)]."""

    def __init__(self, app, what, steps):
        self.app, self.what, self.steps = app, what, steps
        self.cond = threading.Condition()
        self.child, self.asked, self.answer, self.n = None, None, None, 0
        self.lines, self.part, self.then = [], None, ""
        self.late = ""                               # the last warning since the last answer
        self.over, self.stopped = None, False
        threading.Thread(target=self._run, daemon=True, name="setup").start()

    @property
    def busy(self):
        return self.over is None

    def public(self):
        with self.cond:
            return {"what": self.what, "busy": self.over is None, "ask": self.asked, "part": self.part, "over": self.over,
                    "program": self.steps[0][1], "said": [s for s, _ in self.lines[-8:]], "calls": self._calls()}

    def _calls(self):
        """The version an unknown archive gives itself, from its lines."""
        for s, _ in reversed(self.lines):
            m = re.search(r"It calls itself (.{1,60}?)\.$", s)
            if m:
                return m[1]
        return ""

    def _run(self):
        error, made, was, had = "", 0, None, 0       # made: the steps that wrote something and ended well
        try:
            was, had = uses()[1:], len((now().full or {}).get("list") or [])
            for step in self.steps:
                with self.cond:
                    if self.stopped:
                        break
                done = self._one(*step)
                if not done.get("done"):
                    error = str(done.get("error") or "")[:300] or "?"
                    break
                if self.late:                        # it says that it could not: the next step would build on it
                    break
                made += bool(done.get("changed"))
        except Exception as e:
            error = f"{type(e).__name__}: {e}"[:300]
        with _lock:
            _known.stamp = None                      # whatever came of it: asked anew
        try:
            word = self._came_of_it(made, bool(error or self.late), was, had)
        except Exception as e:                       # nothing is known: that is no "done"
            word, error = "not_done", error or f"{type(e).__name__}: {e}"[:300]
        with self.cond:
            self.asked, self.part = None, None
            self.over = {"word": word, "changed": word in ("done", "listed"), "why": "" if self.stopped else error or self.late}
        try:
            settle(self.app)
        except Exception:
            pass
        _say()

    def _came_of_it(self, made, trouble, was, had):
        """One word for the page: done, listed (on the list, and nothing else
        runs), same, not_done, not_all, stopped. Looked at in what is there now:
        that the file changed proves nothing, the menu may have written it."""
        k = now()
        others, rows = uses()[1:] != was, (k.full or {}).get("list") or []
        if self.stopped:
            return "stopped"
        if trouble or k.problem:
            return "not_all" if made or others and self.what in ("add", "prepare") else "not_done"
        key = lambda f: os.path.normcase(os.path.normpath(f))
        _, place, value = self.steps[0]
        if self.what == "usual":
            return "done" if made and not any(p in k.chosen for _, p, _ in self.steps) else "same"
        if self.what == "use":
            return "done" if made and place in k.chosen and key(k.chosen[place]["folder"]) == key(value) else "same"
        if self.what == "forget":
            return "done" if made and not any(e["program"] == place and key(e["folder"]) == key(value) for e in rows) else "same"
        return "done" if made and others else "listed" if made and len(rows) > had else "same"

    def _one(self, action, program, value):
        c = engine.Child(engine.setup_cmd(action, program, value), env=setup_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        with self.cond:
            self.child = c
            if self.stopped:
                c.kill()
        try:
            for line in c.p.stdout:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                if "done" in d:
                    return d
                if "say" in d:
                    self._line(str(d["say"]).strip(), d.get("kind"))
                elif "ask" in d:
                    a = self._wait(d, action)
                    try:
                        c.p.stdin.write(json.dumps({"answer": a}) + "\n")
                        c.p.stdin.flush()
                    except (OSError, ValueError):
                        pass
            return {}
        finally:
            c.kill()

    def _line(self, text, kind):
        m = re.fullmatch(r"([\d.]+) MB(?: of ([\d.]+) MB \((\d+) %\))?", text)
        with self.cond:
            if m:
                self.part = {"a": int(float(m[1]) * 1e6), "b": int(float(m[2] or 0) * 1e6), "x": int(m[3] or 0) / 100}
            elif text:
                self.part = None
                self.lines = self.lines[-40:] + [(text, kind)]
                self.late = text if kind == "warning" else self.late
        _say()

    def _wait(self, d, action):
        """The page's answer to one question. "no" to the PATH without asking:
        that is about other programs, and stays in jxl-photo's menu."""
        q, kind = str(d["ask"]), str(d.get("kind"))
        if q in NEVER:
            return False if kind == "confirm" else "0" if kind == "choose" else ""
        with self.cond:
            if kind == "text" and self.then:         # it was chosen with the answer before
                then, self.then = self.then, ""
                return then
            self.n += 1
            self.answer, self.part = None, None
            self.asked = {"n": self.n, "q": q, "kind": kind, "action": action, "text": str(d.get("text"))[:1000],
                          "options": [{"key": str(o.get("key") or ""), "text": str(o.get("text"))[:300]} for o in d.get("options") or [] if isinstance(o, dict)]}
        _say()
        with self.cond:
            while self.answer is None and not self.stopped:
                self.cond.wait()
            a, self.asked = self.answer, None
        _say()
        return a[0] if a and not self.stopped else None

    def reply(self, n, answer, then=""):
        """Only to the question that is there, and only of its kind."""
        with self.cond:
            q = self.asked
            if not q or q["n"] != n:
                raise Problem("prog.late", status=409)
            if q["kind"] == "confirm":
                answer = answer is True
            elif q["kind"] == "choose":
                answer = answer if answer in [o["key"] for o in q["options"] if o["key"]] else "0"
            else:
                answer = answer if isinstance(answer, str) else ""
            self.answer, self.then, self.late = (answer,), then, ""
            self.cond.notify_all()

    def stop(self):
        with self.cond:
            self.stopped = True
            if self.child:
                self.child.kill()
            self.cond.notify_all()


_talk = None
# Questions that never reach the page, all of them about the PATH, the Python
# packages or the menu's own lists.
NEVER = ("setup.path", "setup.remove_old", "setup.elevate", "setup.undo", "setup.main", "setup.unit", "setup.packages", "setup.open",
         "setup.choose", "setup.forget")


def busy():
    return bool(_talk and _talk.busy)


def begin(app, what, steps):
    global _talk
    with app.work_lock:                              # a run begins under it too
        if app.working:
            raise Problem("prog.wait", status=409)
        if busy():
            raise Problem("prog.busy", status=409)
        _talk = Talk(app, what, steps)
    _say()


def close():
    if _talk:
        _talk.stop()


# --- what the page asks of it (server.py) ------------------------------------------------------

def _id(e):
    return hashlib.sha1(f"{e['program']}|{os.path.normcase(e['folder'])}".encode()).hexdigest()[:12]


def view():
    """All the page Programs shows. It names a version by its id, never by a folder."""
    k = now()
    if k.full is None:
        got = _asked()                               # not under the lock: Compare goes on meanwhile
        if got[2] and not k.problem:                 # nothing is chosen, and jxl-photo does not say what runs
            return {"problem": got[2]}
        with _lock:
            _take(k, *got)
            _say()
    full, chosen = k.full, k.chosen
    if full is None:
        return {"problem": k.problem}
    runs = {r["place"]: r for r in full["runs"]}
    rows = [{**{x: r[x] for x in ("version", "folder", "from", "ok", "why")}, "place": p, "same": p == "masters" and p not in runs}
            for p in SLOTS for r in [runs.get(p) or runs.get("libjxl")] if r]
    return {"version": full["version"], "problem": k.problem, "can": bool(full["file"]), "file": full["file"] or "", "rows": rows,
            "all": not k.problem and not full["missing"] and all(r["ok"] for r in rows), "any": bool(chosen),
            "list": [{"id": _id(e), **{x: e[x] for x in ("program", "version", "folder", "ok", "why", "masters_only", "in_use")}} for e in full["list"]],
            "tested": {u: full["tested"][u] for u in LABEL}, "missing": [{"program": u, **full["tested"][u]} for u in full["missing"]],
            "thumbs": thumbs.view()}


def _sync(app):
    """What the folder of Sync makes of the choice: "" the same, "old" its
    scripts don't know it, "own" it has one for itself."""
    folder = app.today.folder
    if not folder:
        return ""
    try:
        with open(os.path.join(folder, toolkit.SCRIPTS[1]), "rb") as f:
            if FILE.encode() not in f.read():
                return "old"
    except OSError:
        return ""
    mine = Path(folder) / FILE
    return "own" if os.environ.get(ENV) is None and _sign(mine) is not None and _sign(mine) != _sign(place_of_choice() or mine) else ""


def _entry(b):
    e = next((e for e in view().get("list") or [] if e["id"] == b.get("id")), None)
    if e is None:
        raise Problem("prog.late", status=409)
    return e


def _from(app, b):
    """What the user chose in a Windows dialog, or a link the page sent. A
    folder or a file is never named by the page."""
    how = b.get("how")
    if how == "link":
        link = str(b.get("link") or "").strip()
        if not re.fullmatch(r"https://[^\s\"]{4,1990}", link):
            raise Problem("prog.link")
        return link
    title = str(b.get("title") or "")[:120]
    return app.shell.pick_folder(title) if how == "folder" else (app.shell.pick_files(title, "archive") or [""])[0]


def call_programs(app, b):
    """{do: look} what runs; answer, stop: the questions of a change; usual, use,
    add, prepare, forget: a change."""
    do = b.get("do")
    if do == "answer":
        return _answered(app, b)
    if do == "stop":
        if _talk:
            _talk.stop()
    elif do == "look":
        if b.get("again") is True:
            with _lock:
                _known.stamp = _known.full = None
        settle(app)
        return {**public(), "view": view(), "sync": _sync(app)}
    elif do == "usual":
        now()
        places = [b["place"]] if b.get("place") in SLOTS else [p for p in SLOTS if p in _known.chosen] or ["libjxl"]
        begin(app, "usual", [("as-it-comes", p, "") for p in places])
    elif do == "use":
        if b.get("place") not in SLOTS:
            raise ValueError("place")
        begin(app, "use", [("use", b["place"], _entry(b)["folder"])])
    elif do == "forget":
        e = _entry(b)
        begin(app, "forget", [("forget", e["program"], e["folder"])])
    elif do == "prepare":
        begin(app, "prepare", [("prepare", "", "")])
    elif do == "add":
        if b.get("program") not in LABEL:
            raise ValueError("program")
        got = _from(app, b)
        if not got:
            return {"cancelled": True}
        begin(app, "add", [("add", b["program"], got)])
    else:
        raise ValueError("do")
    return public()


def _answered(app, b):
    t, n = _talk, b.get("n")
    if t is None:
        raise Problem("prog.late", status=409)
    if b.get("how"):                                 # another folder, file or link
        got = _from(app, b)
        if not got:
            return {"cancelled": True}
        choose = (t.public()["ask"] or {}).get("kind") == "choose"
        t.reply(n, "a" if choose else got, got if choose else "")
    else:
        t.reply(n, b.get("answer"))
    return public()


CALLS = (Call("programs", call_programs, beside=("look", "answer", "stop")),)
