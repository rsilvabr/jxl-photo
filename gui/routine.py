"""A routine of Today: presets of the user's jxl-photo folder, one after the
other, as his .bat runs them. Dry: only to see what each would do.

The window decides nothing about a file and adds nothing up. Each step is the
wizard's own preset run, and its numbers are read from the summary the toolkit
writes. In every doubt the .bat's way is taken, or less is done, never more.

One thread runs a routine from beginning to end, and has one way out: whatever
happens, nothing it started stays behind, the lock is free and the notes say so.
"""
import copy
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import engine, faulty, jxl_places, lines, made, order, origin, others, pace, paths, progress, programs, stopping, switches, tagging, toolkit, whose, work
from .summary import COLUMNS, COUNTED, numbers, read_summary, say

KEEP_LOOKS, KEEP_RUNS = 40, 200                      # folders of logs, the newest
LIST = ("today.why.list_gone", "today.why.empty", "today.why.list")    # no reasons where a program writes the list first
FIRST_LIMIT = 3600                                   # seconds for the user's own program
WATCH = 1                                            # and between two looks whether the drives a step works on are still there
BEAT = 30                                            # seconds between two notes of a run
TICK = 5                                             # and between two words to the page when nothing else happens


def looks_dir():
    return paths.logs_dir() / "today"


def runs_dir():
    return paths.logs_dir() / "runs"


# --- the toolkit's words ----------------------------------------------------------

_ON = re.compile(r"^\[(\d+)/(\d+)\] ")
_FOUND = re.compile(r"\| (?:Files|JXLs) found: (\d+)")
# "  Analyzed 250/3837 TIFF(s)...", "  Provenance markers: 400/3836 read (12s, ...)"
_STEP = re.compile(r"\| INFO \| {2,}(Analyzed |[^|:]+: )(\d+)/(\d+) ")
_PHOTO = re.compile(r"\| (?:INFO|WARNING|ERROR) \| *\[(\d+)/(\d+)\] (SKIP|KEEP)?")       # these two: passed, nothing was made
_WRONG = re.compile(r"\| ERROR \| *(?:\[\d+/\d+\] )?(?:ERROR|UNREADABLE)[^|]*\| ([^|]+)")
_HELD = re.compile(r"MOVE FAILED, kept in staging \| .*? -> (.+?) \| \[WinError (?:5|32)\]")
_FULL = re.compile(r"ABORTING RUN: no space left on (.+?) \(")
_LOG = re.compile(r"^  (.+\.log)$")
# The folder the wizard names at the start of a row, and, when some lines are off, the row's number in the whole list.
_ROW = re.compile(r"^\[\d+/\d+\] (?:row (\d+) \| )?(?:Mode )?\S+ \| (.*)")
_MOVED = re.compile(r"The folder list is not the one these rows were chosen from")
_ONLY_COPY = re.compile(r"\b(can be the only copy of its photo|whether an original that lay here was set aside)\b")      # jxl_photo_common.py: _ONLY_WORDS, _LEFT_WORDS
_OTHERS = re.compile(r"^refused: .+ is there, and ")             # jxl_photo_common.py: _say_other_photos
# jxl_jpeg_transcoder.py: NEW_EXPORT_WHY, a JPEG that is not taken as its photo exported again; jxl_photo_common.py: ASIDE_CUT_WHY,
# an older JXL that a stopped run left in the set-aside folder. Each code has a sentence of its own.
_AGAIN = re.compile(r"Not taken as that photo exported again \[(\w+)\]"), re.compile(r"older JXL waits in the set-aside folder \[(\w+)\]")
AGAIN = {"why.again_": ("own_copy", "no_archive", "other_line", "size_unread", "no_time", "other_time", "other_size", "other_scene", "not_compared", "not_movable", "cloud", "name_too_long", "unread", "changed", "damaged", "most", "only_data"),
         "why.cut_": ("journal", "jpeg_unread", "folder_gone", "another_file", "busy", "refused", "landing", "shut")}
_EXPORTED = re.compile(r"\bit is the lossless archive of a DIFFERENT JPEG \(")       # jxl_jpeg_transcoder.py: the JPEG was exported again, or is another photo (exported.py)
_INPUT = re.compile(r"\| INFO \| Input:(.*)")                     # and the script of that row, its line perhaps broken into several
_NEXT = re.compile(r"\s*\d\d:\d\d:\d\d \| |\[\d+/\d+\] ")            # where the next one begins
# The wizard's own word about a row it does not go through.
_NOT = ((re.compile(r"^\W*Source not found: "), {"s": "gone"}), (re.compile(r"^\W*Entry REJECTED by "), {"s": "word", "w": "rejected"}),
        (re.compile(r"^\W*Entry stopped by a safety check"), {"s": "word", "w": "aborted"}), (re.compile(r"^\W*Entry killed "), {"s": "word", "w": "killed"}),
        (re.compile(r"^\W*Cancelled by user"), {"s": "word", "w": "cancelled"}))


_number = itertools.count(1)


def new_folder(base, name):
    """A folder for the logs of one step, of its own: two that begin in the same
    second never read each other's numbers."""
    d = base / f"{time.strftime('%Y%m%d_%H%M%S')}_{os.getpid()}_{next(_number):03}_{name}"
    d.mkdir(parents=True)
    return d


def tidy(line):
    """A line of the wizard without the padding of its boxes."""
    return re.sub(r"\s{12,}([│|])\s*$", r" \1", re.sub(r"[─━═]{60,}", "─" * 40, line.rstrip()))


# --- what a count was made with -------------------------------------------------------

def _sum(data):
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]


def settings_path(folder):
    """The scripts' own settings, where they look for them; None: they read none."""
    env = os.environ.get("JXLPHOTO_SETTINGS")
    if env is not None:
        return Path(env) if env.strip() else None
    f = Path(folder) / toolkit.SETTINGS
    return f if f.exists() else Path(os.environ.get("USERPROFILE") or Path.home()) / toolkit.SETTINGS


UNREAD = "unread"


def settings_now(folder):
    """(a sum of the scripts' settings file, "" when there is none; what the scripts of one step get in its
    place, None where that stays as it is)."""
    f = settings_path(folder)
    try:
        data = toolkit.settings_in(f)
        return ("" if data is None else _sum(data)), b"{}" if data is None and f else data
    except OSError as e:
        return f"{UNREAD} {type(e).__name__}", None


def surroundings(folder):
    """What besides the preset decides what comes out: the scripts, their
    settings, the tools they find."""
    settings = settings_now(folder)[0]
    scripts = hashlib.sha256()
    for n in toolkit.SCRIPTS:
        try:
            scripts.update((Path(folder) / n).read_bytes())
        except OSError:
            scripts.update(b"?")
    path = paths.toolkit_env(paths.logs_dir(), folder)["PATH"]  # his own tools first
    return {**_chosen(folder), **_links(folder), "settings": settings, "release": toolkit.release(folder)[0], "scripts": scripts.hexdigest()[:16],
            "tools": {n: os.path.normcase(shutil.which(n, path=path) or "") for n in ("cjxl", "djxl", "exiftool", "magick")}}


def _links(folder):
    """The answers for links (jxl_photo.py: _links_file), which the menu hands to every run in the modes 6 and 7.
    Nothing at all when nobody gave any, as below."""
    try:
        return {"links": _sum(Path(toolkit.presets_file(folder)).with_name(".jxl_photo_links.json").read_bytes())}
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except OSError as e:
        return {"links": f"unread {type(e).__name__}"}


def _chosen(folder):
    """The programs chosen in jxl-photo, as the scripts of this folder look for
    that file: beside them, else the user's. Nothing at all when nobody chose
    any, so that a count of before stays what it is."""
    try:
        f = programs.place_of_choice() if os.environ.get(programs.ENV) is not None else Path(folder) / programs.FILE
        if os.environ.get(programs.ENV) is None and not f.exists():
            f = Path(os.environ.get("USERPROFILE") or Path.home()) / programs.FILE
        return {"programs": _sum(f.read_bytes())} if f else {}
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except OSError as e:
        return {"programs": f"unread {type(e).__name__}"}


def disks(paths_):
    """{drive: name and number of the disk} of these folders: another disk may
    answer to the same letter."""
    import ctypes
    out = {}
    for d in sorted({os.path.splitdrive(os.path.normcase(p))[0] for p in paths_} - {""}):
        name, number = ctypes.create_unicode_buffer(261), ctypes.c_uint32()
        ok = ctypes.windll.kernel32.GetVolumeInformationW(d + "\\", name, 261, ctypes.byref(number), None, None, None, 0)
        out[d.upper()] = f"{name.value} {number.value >> 16:04X}-{number.value & 0xFFFF:04X}".strip() if ok else ""
    return out


SOFT = ("settings", "tools", "programs")                         # said, but no reason to count again: the .bat does not ask either


def recipe(p, around=None, program=""):
    """What a preset does, in plain facts. Its folders are left out where a
    program of the user's writes the list anew each time: then the program counts."""
    r = p["rows"][0] if p["rows"] else {}
    return {**{k: p.get(k) for k in ("origin", "dest", "how", "distance", "effort", "quality", "guard", "flags", "raw")},
            "list": (p.get("list") or {}).get("path"), "program": program,
            "rows": None if program else p["rows"],
            "size": None if program else r.get("size"), "sharpen": None if program else r.get("sharpen"),
            "icc": None if program else r.get("icc"), **(around or {})}


def fingerprint(p, around=None, program=""):
    return _sum(recipe(p, around, program))


def differences(old, new):
    """Which plain facts changed between two recipes: [{k, a, b}]."""
    out = [{"k": k, "a": old.get(k), "b": new.get(k)} for k in ("distance", "effort", "quality", "size", "sharpen", "icc", "dest")
           if old.get(k) != new.get(k)]
    if old.get("rows") != new.get("rows") or old.get("list") != new.get("list"):
        out.append({"k": "folders"})
    a, b = old.get("disks") or {}, new.get("disks") or {}
    out += [{"k": "disk", "a": f"{d} {a[d]}".strip(), "b": f"{d} {b[d]}".strip()} for d in a if b.get(d) and a[d] != b[d]]
    out += [{"k": "gone", "a": d} for d in a if a[d] and b.get(d) == ""]
    out += [{"k": k} for k in ("settings", "tools", "programs", "program", "links") if old.get(k) != new.get(k)]
    if old.get("release") != new.get("release"):
        out.append({"k": "release", "a": old.get("release"), "b": new.get("release")})
    elif old.get("scripts") != new.get("scripts"):
        out.append({"k": "scripts"})
    if old.get("raw") != new.get("raw") and not [c for c in out if c["k"] not in SOFT + ("folders", "disk", "gone", "program", "release", "scripts")]:
        out.append({"k": "other"})                   # something in the preset the page has no word for
    return out or [{"k": "other"}]


def hard(changes):
    """Those of the changes that ask for a new count."""
    return [c for c in changes if c["k"] not in SOFT]


WENT_THROUGH = ("good", "some", "left", "look", "empty")     # every folder of the step was gone through
UNTOUCHED = ("source not found", "rejected", "not started", "cancelled")         # nothing was done in such a folder


def counts(r):
    """Did this result come to its own end with this recipe? A folder that was
    not there, or one refused because it holds nothing yet, does not spoil it;
    one that was cut short does, and so does a drive that is not there."""
    if r.get("state") == "nothing":
        return True
    rows = r.get("rows") or []
    return r.get("state") in ("ok", "partly") and bool(r.get("total")) and len(rows) == r.get("folders") and \
        all(type(x.get("todo")) is int if x.get("state") in ("ok", "failed") else x.get("state") in ("source not found", "rejected")
            for x in rows) and any(x.get("state") != "source not found" for x in rows)


# --- the clock and sleep ----------------------------------------------------------------

def clocks():
    """(seconds since the start of Windows, the same without the time asleep)."""
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.GetTickCount64.restype = ctypes.c_uint64
    t = ctypes.c_uint64()
    k.QueryUnbiasedInterruptTime(ctypes.byref(t))
    return k.GetTickCount64() / 1000, t.value / 1e7


# --- one step ------------------------------------------------------------------------------

class Step:
    """A preset's run by the wizard. States: running, stopping, done."""
    photo = _began = None
    full = combined = ""
    tail, making, made, passed, finished = [], 0.0, 0, 0, False
    line, lost, was_lost, _not, _wrong, _path = 0, False, False, None, 0, None
    run_, astray, units, settings = None, "", {}, None         # settings: of the scripts, as they were when it was asked whether it may start (settings_now)
    drives = ()                                      # those it works on, as far as they were there when it began

    def __init__(self, folder, preset, on_change, dry=True, of="", plan=None, run=None, crew=None, home=None):
        """crew: gives it its priority. home: the folder in which it makes the one for its logs. run: the numbers of the lines that are on, from 1, in the
        order in which they run; None: all of them, as the .bat does."""
        self.name, self.preset, self.on_change, self.dry = preset["name"], preset, on_change, dry
        self.folder, self.of, self.run_, self.crew = folder, of, run, crew
        self.rows = [r["src"] for r in (preset["rows"] if run is None else [preset["rows"][n - 1] for n in run])]
        self.at, self.t0 = time.time(), time.monotonic()
        self.state, self.row, self.found, self.step = "running", 0, None, None
        self.photo, self.errors, self.result, self.tail = None, 0, None, []
        self.wrong, self.held, self.full, self.combined = set(), set(), "", ""
        self.making, self._began, self.made, self.passed = 0.0, None, 0, 0
        self.child, self._clocks = None, clocks()
        # Only the recompressor numbers just the photos it has to make.
        self.bar = progress.Progress(plan or [{} for _ in self.rows], dry, not (preset.get("origin") == preset.get("dest") == "jxl"))
        # Its lines, by their keys; line: the one at work (0: none, or nobody can
        # say which), past: what the screen told of those before it.
        self.keys, self.past = lines.keys(preset["rows"]), {}
        self.units = dict(zip(self.keys, self.keys))  # what a line counts with, where that is an event (Routine: _one)
        self.dir = new_folder(home or (looks_dir() if dry else runs_dir()), re.sub(r"[^\w-]", "_", self.name)[:40])
        # A real run writes its logs where the .bat's are: one place holds
        # everything that ever changed the library. Not beside this program's own
        # scripts: that folder may be read-only, and goes with the next version.
        self.logs = self.dir if dry else Path(os.environ.get("JXLPHOTO_LOG_DIR") or (paths.logs_dir() if toolkit.is_own(folder) else Path(folder) / "Logs"))
        self.stop_ = stopping.Stop()

    def run(self):
        """From its start to its end, on the thread of the routine."""
        env = paths.toolkit_env(self.logs, self.folder) if self.dry else run_env(self.folder, self.logs)
        env[stopping.NAME] = self.stop_.name
        if self.settings is not None:                # each of its folders is a script of its own: the last one goes by the same as the first, whatever the menu saves meanwhile
            (self.dir / "settings.json").write_bytes(self.settings)
            env["JXLPHOTO_SETTINGS"] = str(self.dir / "settings.json")
        if self.state == "running":
            rows = None if self.run_ is None else engine.rows_file(self.dir, self.preset, self.run_)
            self.child = engine.Child(engine.preset_cmd(self.folder, self.name, self.dry, rows), env=env, crew=self.crew, cwd=self.folder,
                                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        code = read_out(self.child, self.dir / "screen.log", self._line) if self.child else 130
        self._row_over()
        self.stop_.close()
        self.result = self._outcome(code)
        self.bar.finish(self.result["say"] in WENT_THROUGH)
        self.state = "done"

    def _line(self, line):
        """Its output is read to the end whatever happens to the window's own
        notes: a pipe nobody reads would stop the wizard."""
        if line:
            self.tail = (self.tail + [line])[-12:]
        self._news(line)
        self.on_change(self)

    def _news(self, line):
        if self._path is not None:                   # the script's folder: whole when the next line begins
            if _NEXT.match(line):
                self._input(self._path)
            else:
                self._path += line
        if m := _ON.match(line):
            self._row_over()
            self.row, self.found, self.step, self.photo = int(m[1]), None, None, None
            text = _ROW.match(line)
            self._at(self._which(int(m[1]), int(m[2]), *(text.groups() if text else (None, ""))))
            self.bar.row(self.row)
        elif m := _PHOTO.search(line):
            now, n = time.monotonic(), max(int(m[1]), (self.photo or [0])[0])
            self._began = self._began or now
            self.photo = [n, int(m[2])]
            self.passed += bool(m[3])
            self.bar.photo(int(m[1]), int(m[2]), bool(m[3]))
        elif m := _FOUND.search(line):
            self.found = int(m[1])
            self.bar.found(self.found)
        elif m := _STEP.search(line):
            self.step = [int(m[2]), int(m[3])]
            self.bar.check(m[1], *self.step)
        elif m := _FULL.search(line):
            self.full = m[1]
        elif "Manifest complete: " in line:
            self.finished = True
        elif self.tail[-2:-1] == ["Combined log:"] and (m := _LOG.match(line)):
            self.combined = m[1]
        if m := _INPUT.search(line):
            self._path = m[1]
        for sign, state in _NOT:
            if sign.match(line):
                self._not = dict(state, why=line.strip(" \u2717")[:300])
        if m := _HELD.search(line):
            self.held.add(m[1])
        if "| ERROR |" in line:
            self.errors += 1
            if m := _WRONG.search(line):
                self.wrong.add(m[1].strip())

    def _which(self, i, n, row, text):
        """The number of the line that begins. When some are off the wizard says
        it itself, and that number holds: a long name may be broken on its
        screen. One that is off must never begin: then all of it ends at once."""
        rows, said = self.preset["rows"], int(row or 0)
        if self.run_ is None:
            return lines.find(rows, i, n, text)
        k = said if 0 < said <= len(rows) else lines.find(rows, 0, len(rows), text)
        if (k or said) and k not in self.run_:
            self.astray = rows[k - 1]["src"] if k else text
            self.stop(now=True)
        return k

    def _at(self, n):
        self.line, self.was_lost, self.lost = n, self.lost, self.lost or not n
        self._not, self._wrong = None, len(self.wrong)

    def _input(self, text):
        """The script names its folder too, and all of it: the list may have
        changed after it was read here. (Without the spaces: a line is broken at one.)"""
        self._path, bare = None, lambda p: lines.norm("".join(p.split()))
        same = lambda r: bare(r["src"]) == bare(text)
        rows = self.preset["rows"]
        if self.line and (same(rows[self.line - 1]) or self.run_ is not None) or not self.row:
            return                                   # (with some off the wizard has compared the list with this one, and said the number)
        fits = [n for n, r in enumerate(rows, 1) if same(r) and self._on(n)]
        if self.line or len(fits) == 1:
            self.lost = self.was_lost
            self._at(fits[0] if len(fits) == 1 else 0)

    def _on(self, n):
        return self.run_ is None or n in self.run_

    def _row_over(self):
        if self.line:
            here = self.bar.here() or (None, 0, 0)
            self.past[self.line] = self._not or {"s": "through", "a": max((self.photo or [0])[0] - self.passed, 0) if not self.dry else 0, "need": len(self.wrong) - self._wrong,
                                                 "at": [here[1], here[2]]}
        if self._began:
            self.making += time.monotonic() - self._began
            self.made += max(self.photo[0] - self.passed, 0)
        self._began, self.passed = None, 0

    # -- its lines

    def lines(self):
        """{key: the state of that line} at this instant, for the whole list as it was at the start."""
        if self.result:
            return self.result["lines"]
        rest = {"s": "lost"} if self.lost else {"s": "later" if self.state == "stopping" else "wait"}
        return {k: {"s": "off"} if not self._on(n) else self._here() if n == self.line else {x: v for x, v in self.past[n].items() if x != "at"} if n in self.past else rest
                for n, k in enumerate(self.keys, 1)}

    def _here(self):
        here = self.bar.here()
        if here:
            return dict(zip(("s", "kind", "a", "n"), ("work", *here)))
        return {"s": "check", **(dict(zip("an", self.step)) if self.step else {})}

    def _ended(self, r):
        """The same at its end: what the summary says of each folder, and where
        it says nothing, that."""
        told, out = lines.pair(r["rows"], self.preset["rows"], self.run_), {}
        halted = r["state"] in ("stopped", "cut")
        for n, k in enumerate(self.keys, 1):
            x, was = told.get(n), self.past.get(n)
            if not self._on(n):
                s = {"s": "off"}
            elif x:
                s = lines.state(x, [i for i in r["items"] if i["row"] == x["n"]], not self.dry)
            elif r["rows"] or self.lost:
                s = {"s": "lost"}                    # there is a summary, and it does not name this folder
            elif was and was["s"] != "through":
                s = {k: v for k, v in was.items() if k != "at"}
            elif was:
                s = {"s": "stopped" if halted and n == self.line and not self.finished else "unknown"}
            else:
                s = {"s": "unknown" if self.finished else "notbegun"}
            if s["s"] == "stopped" and was and not self.dry and was.get("at", (0, 0))[1]:
                s["a"], s["n"] = was["at"]
            if s["s"] == "word" and was and was.get("why"):
                s["why"] = was["why"]
            out[k] = dict(s, ran=not self.dry)
        return out

    def _summary(self):
        """The wizard's own summary of this run: where it said, else by its process number."""
        d = self.logs / "jxl_photo"
        said = [Path(self.combined)] if self.combined else []
        for f in said + sorted(d.glob("*.log" if self.dry else f"*_{self.child.p.pid if self.child else 'x'}.log"), reverse=True):
            try:
                if os.path.normcase(f.parent) == os.path.normcase(d) and f.stat().st_mtime > self.at - 5:
                    return f, f.read_text("utf-8", "replace")
            except OSError:
                pass
        return None, ""

    def _outcome(self, code):
        real, awake = (b - a for a, b in zip(self._clocks, clocks()))
        r = {"at": self.at, "spent": time.monotonic() - self.t0, "exit": code, "log": str(self.dir / "screen.log"), "ran": not self.dry,
             "of": self.of, "folders": len(self.rows), "rows": [], "total": None, "items": [], "said": [],
             "full": os.path.splitdrive(self.full)[0] or self.full, "slept": max(0, round(real - awake)),
             "rate": self.made / self.making * 60 if self.making > 5 and self.made > 4 else None, "making": self.making}
        if self.run_ is not None:                    # which lines of the list this result is of, and how many were off
            r.update(run=self.run_, of_rows=len(self.preset["rows"]), off=len(self.preset["rows"]) - len(self.run_))
        f, text = self._summary()
        if text:
            r.update(read_summary(text))
            r["summary"] = str(f)
        if not self.child or self.child.killed or code == 130 or (self.state == "stopping" and code):
            r["state"] = "stopped"
        elif code == 2:
            r["state"] = "refused"
        elif r["total"] is None:
            # One folder and no list: the wizard adds nothing up, so neither
            # does the window. The script's own sentence is shown. With a list
            # it always does, unless it was ended from outside (or its log
            # could not be written: then it came to its end and says so).
            r["state"] = ("said" if code == 0 else "failed") if not self.preset.get("list") or self.finished else \
                "cut" if self.row or code not in (0, 1, 3) else "failed"
        else:
            r["state"] = "ok" if code == 0 else "partly"
        held = {os.path.basename(p).lower() for p in self.held if _writable(p)}
        for i in r["items"]:
            keyed(i, held)
        r["say"] = say(r, len(self.rows))
        if r["state"] in ("said", "refused", "failed"):
            said = [x.split("| INFO |")[-1].strip() for x in self._lines() if "Dry run" in x or "DRY RUN:" in x]
            r["said"] = (said if r["state"] == "said" and said else self.tail)[-6:]
            if r["state"] == "refused" and any(map(_MOVED.search, self.tail)):
                r["why"], r["said"] = "sw.moved", []
        r["lines"] = self._ended(r)
        r["went"] = {k: n for n, k in enumerate(self.keys, 1) if self._on(n)}       # for the history: which lines this speaks for
        return r

    def _lines(self):
        try:
            return (self.dir / "screen.log").read_text("utf-8").splitlines()
        except OSError:
            return []

    def stop(self, now=False):
        """As one Ctrl+C at the prompt. now: everything ends at once."""
        if self.state == "running":
            self.state = "stopping"
            self.stop_.set()
        if now and self.state == "stopping" and self.child:
            self.child.kill()

    def folder_at(self):
        """(the number of the folder at work, how many there are), as the page
        counts them: an event is one, whatever lines the list has of it. 0: none
        yet, or nobody can say which."""
        on = list(dict.fromkeys(self.units[k] for k in (self.keys if self.run_ is None else [self.keys[n - 1] for n in self.run_])))
        at = self.units[self.keys[self.line - 1]] if self.line and self.row else None
        return on.index(at) + 1 if at in on else 0, len(on)

    def public(self):
        return {"name": self.name, "state": self.state, "dry": self.dry, "row": self.row, "rows": len(self.rows) or 1,
                "folder": self.preset["rows"][self.line - 1]["src"] if self.line else "",
                "found": self.found, "step": self.step, "photo": None if self.dry else self.photo,
                "errors": self.errors, "need": len(self.wrong), "spent": time.monotonic() - self.t0}


def keyed(i, held=()):
    """A photo the scripts name, with the window's own sentence for the reason, where there is one. held: the
    JXLs another program had open."""
    m = re.search(r"([^|]+?) did not reach its folder", i["why"])
    if m and re.sub(r"^.*(MOVE FAILED: |its JXL )", "", m[1]).strip().lower() in held:
        i["key"] = "why.open"
    elif c := next((k + x[1] for r, (k, codes) in zip(_AGAIN, AGAIN.items()) if (x := r.search(i["why"])) and x[1] in codes), ""):
        i["key"] = c
    elif _ONLY_COPY.search(i["why"]):
        i["key"] = "why.only_copy"
    elif _OTHERS.search(i["why"]):
        i["key"] = "why.other_photo"
    elif _EXPORTED.search(i["why"]):
        i["key"] = "why.exported"
    return i


def _writable(path):
    """An old JXL that is marked read-only is not "open in another program"."""
    try:
        return not os.stat(path).st_file_attributes & 1
    except (OSError, AttributeError):
        return False


def read_out(child, log_file, each):
    """Every line of a child until it says no more, into a log of the window's
    and to each(line). Its exit code; None when it did not end by itself."""
    log = None
    try:
        log = open(log_file, "w", encoding="utf-8", buffering=1)
    except OSError:
        pass
    complained = False
    try:
        for line in child.p.stdout:
            line = tidy(line)
            if log:
                try:
                    log.write(line + "\n")
                except OSError:                      # a full disk
                    log = None
            try:
                each(line)
            except Exception as e:
                if not complained:
                    complained = True
                    print(f"today: {type(e).__name__}: {e}", file=sys.stderr)
        child.p.wait(60)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    code = child.p.poll()
    child.done()                                     # and whatever it left behind
    try:
        if log:
            log.close()
    except OSError:
        pass
    return code


def work_folders(folder):
    """(TEMP_DIR, all the work folders) the scripts' settings name."""
    f = settings_path(folder)
    try:
        d = json.loads(f.read_text("utf-8-sig")) if f else {}
    except (OSError, ValueError):
        d = {}
    named = [(k, v[k]) for v in (d.values() if isinstance(d, dict) else ()) if isinstance(v, dict)
             for k in ("TEMP_DIR", "TEMP2_DIR") if isinstance(v.get(k), str) and os.path.isabs(v[k])]
    return next((v for k, v in named if k == "TEMP_DIR"), ""), list(dict.fromkeys(v for _, v in named))


def ready_folders(folder, name, p, dry, make=True):
    """The folders jxl-photo works in for this preset: made when only they
    are missing, as the .bat does, and also to look, for without them the
    scripts refuse. None, or why nothing starts."""
    named, own = work_folders(folder)[1], p.get("staging")
    for d in dict.fromkeys([*named, p.get("temp"), own]):
        if not d or os.path.isdir(d):
            continue
        if not _there(os.path.splitdrive(d)[0] + "\\"):
            if dry and d == own and d not in named:
                continue                             # a look writes nothing there, and the scripts don't ask for it
            return over("over.work_drive", step=name, what=d)
        try:
            if make:
                os.makedirs(d, exist_ok=True)
        except OSError:
            return over("over.work", step=name, what=d)
    return None


def run_env(folder, logs):
    """The .bat's environment: the scripts' own folder for passing files, and UTF-8."""
    env = paths.toolkit_env(logs, folder)
    env["PYTHONUTF8"] = "1"
    temp, _ = work_folders(folder)
    if temp and os.path.isdir(temp):
        env["TEMP"] = env["TMP"] = temp
    return env


# --- one at a time ----------------------------------------------------------------------------

class Lock:
    """Held by the window's process for a whole routine. Windows frees it when
    the process ends, however it ends."""

    def __init__(self):
        self.f = None

    @staticmethod
    def file():
        return paths.data_dir() / "routine.lock"

    def take(self, wait=0.6):
        """True, or False when another window has it. OSError: it cannot be made."""
        import msvcrt
        self.file().parent.mkdir(parents=True, exist_ok=True)
        f, end = open(self.file(), "a+b"), time.monotonic() + wait
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                self.f = f
                return True
            except OSError:
                if time.monotonic() > end:           # (another window only looks for an instant)
                    f.close()
                    return False
                time.sleep(0.05)

    def free(self):
        f, self.f = self.f, None
        if f:
            f.close()


def notes_file():
    return paths.data_dir() / "routine.json"


def write_notes(d):
    """Whole and on the disk, or the old ones stay."""
    f = notes_file()
    new = f.with_suffix(".new")
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(new, "w", encoding="utf-8") as t:
        json.dump(d, t, ensure_ascii=False)
        t.flush()
        os.fsync(t.fileno())
    for _ in range(20):
        try:
            return os.replace(new, f)
        except PermissionError:                      # another window reads them this instant
            time.sleep(0.02)
    os.replace(new, f)


def read_notes():
    d = paths.read_json(notes_file())
    ok = isinstance(d.get("folder"), str) and isinstance(d.get("steps"), list) and all(
        isinstance(s, dict) and isinstance(s.get("name"), str) for s in d["steps"]) and all(
        type(d.get(k)) in (int, float) for k in ("at", "beat"))
    return d if ok else {}


# --- the whole ------------------------------------------------------------------------------------

def over(key, **more):
    return {"key": key, **more}


BROKE = ("refused", "failed", "first_failed", "first_late")


class Routine:
    """These steps, one after the other. today: what the screen knows (today.py).

    tour: the folders of the lists, when all of one is done before the next
    (Today.tour). Then each step runs once for each folder, only with the lines
    that are in it: a **leg**. What its legs have done is joined to one result
    (_joined), as if it had run once; there is one lock, one end and one record
    of each step."""

    def __init__(self, today, steps, dry, shown=None, whole=False, switched=None, sure=None, tour=(), tag=None):
        """shown, switched: what the page showed of each step, its recipe and
        what is off in it; sure: how many replaced JXLs of a step the user has
        said yes to: up to that number, and no more. tag: what photo-origin-tag may
        write into the TIFFs right before they are read (tagging.py: Job)."""
        self.today, self.folder, self.dry, self.whole = today, today.folder, dry, whole
        self.switched, self.sure = switched or {}, dict(sure or {})
        self.entries, self.known, self.off = {}, {}, {}      # of each step: what is off, and its units, as at the press; what was off in the end
        self.came, self.lost = [], []                # what came into a list in this run; what is off and gone while something new came
        # last: how long the last look at it took
        # leg: what it did just now; legs, did: all of them, and {key: what became of that line}; part: these joined; out: it does not start again
        self.steps = [dict(s, state="waiting", result=None, last=dry and self._took(s["name"]), leg=None, legs=[], did={}, part=None, out=False) for s in steps]
        self.tour, self.home = [dict(f, state="wait", legs=0, todo=0, need=0, fine=True, good=True, off=[], held=[]) for f in tour], None
        self.at_folder, self.far = 0, 0              # the folder at work, and how far the steps have come in any of them
        self.by_hand = copy.deepcopy(today.by_hand)  # in which order the lines of a list go: as at the press
        self.looks = {s["name"]: today.results.get(s["name"]) for s in steps}
        self.i, self.phase, self.step, self.child = 0, "checking", None, None
        # photo-origin-tag (tagging.py): what it may write, None without a yes; how far it is; a question the run waits with
        self.tag, self.tagged, self.asks, self.answer, self.tag_docs = tag, None, None, threading.Event(), {}
        self.shown = shown or {}                     # name -> the recipe the page showed
        self.stopping = self.killed = self.done = False
        self.faulty = None                           # does what failed speak against this computer? (faulty.py)
        self.over, self.at, self.t0, self.told, self.spent = None, time.time(), time.monotonic(), 0.0, 0.0
        self.lock, self.first_said, self._dirty, self._row = Lock(), [], threading.Event(), None
        # For another window, because this one may be closed already: "stop" and "stop now".
        self.button = stopping.Stop(again=True)
        self.button_now = stopping.Stop(again=True, name=self.button.name + "-now")
        # What is in the steps file and not in this run, for the words at its end.
        self.others = [] if dry else [s["preset"] for s in today.steps if s["preset"] not in [x["name"] for x in steps]]
        self.covers, self.gaps, self.warns = [], [], []
        self.held = {}                               # {step: why it does not start, though the others do}: somebody's JXL, or a step it reads from
        self._pen, self._hand = threading.Lock(), threading.Lock()       # the notes; the stop button
        self.named = [s["name"] for s in steps], [s["first"]["program"] for s in steps if s["first"]]
        # How many photos at a time a preset makes is its own business; the priority of its programs is the
        # window's, as chosen for Convert. Another one, chosen while it runs, holds for this run only.
        self.priority = "normal" if dry else pace.priority()
        self.crew = None if dry else engine.Crew(pace.PRIORITIES[self.priority])
        self.thread = threading.Thread(target=self._run, daemon=True, name="routine")

    # -- the frame

    def start(self):
        """The lock, the notes, then the thread. Refused: nothing has begun."""
        try:
            if not self.lock.take():
                raise engine.Refused("today.other_on")
            try:
                write_notes(self.notes("running"))
            except OSError:
                self.lock.free()
                raise engine.Refused("today.no_notes")
        except OSError:
            raise engine.Refused("today.no_notes")
        self.today.fresh()                           # nobody else is at it now
        threading.Thread(target=self._beat, daemon=True).start()
        threading.Thread(target=self._other_hand, daemon=True).start()
        threading.Thread(target=self._tick, daemon=True).start()
        if not self.dry:
            threading.Thread(target=self._drives, daemon=True).start()
        self.thread.start()

    def _run(self):
        try:
            self._work()
        except Exception as e:
            self.over = over("over.broken", what=f"{type(e).__name__}: {e}"[:300])
        finally:
            for s in self.steps:                     # folder by folder, and it ended before the last one: what there is of it
                if s["part"] and not s["result"]:
                    s["result"], s["state"] = s["part"], s["part"]["say"]
            for c in (self.child, self.step and self.step.child):
                if c:
                    c.kill()                         # nothing goes on without its routine
            self.spent = time.monotonic() - self.t0
            if not self.dry:
                try:
                    from . import memory
                    failed = [i for s in self.steps if s["result"] for i in s["result"]["items"]]
                    self.faulty = faulty.of(failed, [r for r in memory.runs() if r["at"] < self.at] if failed else ())
                except (OSError, KeyError, TypeError, ValueError) as e:      # (the end of a run hangs on no sentence)
                    print(f"faulty: {type(e).__name__}: {e}", file=sys.stderr)
            with self._pen:                          # after this no "running" can be written any more
                self.phase, self.done = "", True
                try:
                    write_notes(self.notes("done"))
                except OSError:
                    pass
            self._dirty.set()
            self.lock.free()
            self.today.ended(self)

    def _other_hand(self):
        """Stop, or stop now, pressed in another window."""
        while not self.done:
            if self.button.pressed(0.5) and not self.done:
                self.stop()
            if self.button_now.pressed(0) and not self.done:
                self.stop(now=True)
        self.button.close()
        self.button_now.close()

    def notes(self, state):
        now = self.step.public() if self.step and self.step.state != "done" else {}
        return {"state": state, "dry": self.dry, "folder": toolkit.known_as(self.folder), "pid": os.getpid(), "at": self.at, "beat": time.time(), "i": self.i,
                "stopping": self.stopping, "killed": self.killed, "whole": self.whole, "stop": self.button.name, "tagging": self.phase in ("tag", "asks"),
                "steps": [{"name": s["name"], "state": s["state"], "at": s.get("at"), "say": (s["result"] or {}).get("say"),
                           "log": str(self.step.dir / "screen.log") if n == self.i and self.step and now else (s["result"] or {}).get("log", "")}
                          for n, s in enumerate(self.steps)],
                "now": {**{k: now.get(k) for k in ("name", "folder", "photo")}, **dict(zip(("row", "rows"), self.step.folder_at())), **({"place": self.tour[self.at_folder]["name"]} if self.tour else {})} if now else None}

    def note_now(self):
        """The notes as they are this instant, on the disk before anything goes on: another window goes by them. OSError."""
        with self._pen:
            write_notes(self.notes("running"))

    def _beat(self):
        """A note at every new step or folder, and every half minute; then also
        a look whether the .bat was started beside this run."""
        while not self.done:
            told = self._dirty.wait(BEAT)
            self._dirty.clear()
            if not told and not self.dry:
                self._beside()
            with self._pen:
                if not self.done:
                    try:
                        write_notes(self.notes("running"))
                    except OSError:
                        pass

    def _tick(self):
        """A photo can take minutes; the time that is left goes on meanwhile."""
        while not self.done:
            time.sleep(TICK)
            if self.step and not self.done:
                self._tell(False)

    def _drives(self):
        """A drive that goes away in the middle of a step: each photo that is left would fail for it."""
        while not self.done:
            time.sleep(WATCH)
            step = self.step
            if step and step.state == "running" and not self.stopping and work.away(step.drives):
                time.sleep(WATCH)                    # (a cable that was touched, a share that is back at once)
                d = work.away(step.drives)
                if d and step.state == "running" and not self.stopping:
                    self.over = over("over.went", what=d, step=step.name)
                    self.stop()

    def _beside(self):
        """Both at once lose no photo, but give false errors by the hundred: the
        photos under way are finished, and this run gives way."""
        step = self.step
        if self.stopping or not step or step.state != "running" or not step.child:
            return
        found = None
        for _ in range(2):                           # twice: a child of ours may have ended between the two questions
            c = others.commands()
            mine = step.child.job.pids()
            if mine is None or step.state != "running":
                return
            o = others.running(self.folder, *self._names(), mine=mine, now=c)
            if not o or (found and o["pid"] != found["pid"]):
                return
            found = o
            time.sleep(1.0)
        self.over = over("over.others_in" if found["what"] != "TAG" else "over.tag", what=found["what"], step=step.name)
        self.stop()

    def _took(self, name):
        r = self.today.results.get(name) or {}
        return r["spent"] if not r.get("ran") and r.get("state") == "ok" and type(r.get("spent")) in (int, float) else None

    def _names(self):
        names, programs = self.named
        return names + [p["name"] for p in self.today.presets], programs + list(self.today.sums)

    def _tell(self, always=True):
        if always or time.monotonic() - self.told > 0.2:
            self.told = time.monotonic()
            self.today.tell()

    def _news(self, step):
        if (step.name, step.row) != self._row:
            self._row = step.name, step.row
            self._dirty.set()
        self._tell(False)

    # -- the work

    def _work(self):
        # Everything is asked before the first step, and again before each:
        # hours may lie between.
        why = self._world() or (not self.dry and self._all_gates()) or None
        if why:
            self.over = why
            return
        self.gaps = [g for g in self.today.gaps() if g["to"] in self.named[0]]
        self.covers = list(dict.fromkeys(name for s in self.steps if not s["first"] for p in [self.today.by_name(s["name"])] for name in (
            [p["made"]["name"]] if p and p.get("made") else [os.path.basename(r["src"].rstrip("\\/")) or r["src"] for r in self.today.on_rows(p)])))
        self.warns = [] if self.dry else self.today.warns(names=[s["name"] for s in self.steps])
        for self.at_folder, self.i in itertools.product(range(len(self.tour) or 1), range(len(self.steps))):
            s, self.step = self.steps[self.i], None
            if self.stopping:
                return
            if self.tour and not self._comes(s):
                continue
            self.phase, s["leg"], self.far = "checking", None, max(self.far, self.i)
            self._dirty.set()
            self._tell()
            why = self._one(s)
            self._tell()
            if why or self.stopping:
                self.over = self.over or why
                return
            r = s["leg"]
            if not r:                                # nothing of it is in this folder
                continue
            if r["state"] in ("stopped", "cut"):
                return
            if r.get("full"):
                self.over = over("over.full", what=r["full"], replaced=self._replaced())
                return
            d = work.away(self.step.drives) if not self.dry and self.step and r["say"] not in ("good", "some", "left", "empty", "nothing", "off", "theirs", "held") else ""
            if d:                                    # (it came to its end before anybody looked)
                self.over = over("over.went", what=d, step=s["name"])
                return
            if self.tour and r["say"] in BROKE:
                self.over = over("over.leg", step=s["name"], what=self.tour[self.at_folder]["name"])
                return
        for f in self.tour:                          # (all of them once more: something may have come into one that was done)
            self._close(f)

    # -- folder by folder

    def _home(self):
        """Where its logs go. Of a run that goes folder by folder all of them are in one
        folder: as many runs are kept as of the others (prune), and none drops its own."""
        if self.tour and not self.home:
            self.home = new_folder(runs_dir(), "folders")
        return self.home or (looks_dir() if self.dry else runs_dir())

    def _close(self, f):
        """A folder is done: is anything of it left? {"off": the steps that have lines in
        it that are off, "held": those that did not go through all the others}."""
        t, n = self.today, self.tour.index(f)
        f.update(state="done", off=[], held=[])
        for s in self.steps:
            p = t.by_name(s["name"])
            if not p or (s["result"] or {}).get("state") == "nothing":
                continue
            unit, folder = t.units(p)
            off = t.off_keys(p, self.entries.get(s["name"]) or t.entry(s["name"]))
            mine = [k for k in t.keys_of(p) if k not in s["did"] and self._place(folder[unit[k]]) in (n, None if n == len(self.tour) - 1 else n)]
            for word, some in (("off", [k for k in mine if k in off]), ("held", [k for k in mine if k not in off])):
                if some:
                    f[word].append(s["name"])
        f["good"] = f["fine"] and not f["off"] and not f["held"]

    def _comes(self, s):
        """Has this step something to do in the folder at work, as far as is known? The
        user's own program is always asked: it may have found something there."""
        for f in self.tour[:self.at_folder]:
            if f["state"] != "done":
                self._close(f)
        self.tour[self.at_folder]["state"] = "at"
        p = self.today.by_name(s["name"])
        return not s["out"] and bool(s["first"] or not p or not s["legs"] and self.at_folder == len(self.tour) - 1 or self._here(s, p, self.today.numbers_on(p, self.today.entry(s["name"]), self.by_hand)))

    def _here(self, s, p, run):
        """Those of the lines that belong to the folder at work. In the last one also what
        is in none of them, and what came into the list after its folder was done."""
        t, last = self.today, self.at_folder == len(self.tour) - 1
        keys, (unit, folder) = t.keys_of(p), t.units(p)
        left = [n for n in (t.in_turn(p, self.by_hand) if run is None else run) if keys[n - 1] not in s["did"]]
        return left if last else [n for n in left if self._place(folder[unit[keys[n - 1]]]) == self.at_folder]

    def _place(self, folder):
        """Which of the folders holds this one, as lines.heads() has it: the outermost; a whole drive holds no other."""
        at, root = lines.norm(folder), lambda k: os.path.splitdrive(k)[1] in ("", os.sep)
        some = [(len(f["key"]), n) for n, f in enumerate(self.tour) if at == f["key"] or not root(f["key"]) and at.startswith(f["key"] + os.sep)]
        return min(some)[1] if some else None

    def _late(self, s, p, run):
        """(a step, numbers of lines): what stands in the way of these lines, as the lists
        are now. The step comes first by itself, and has not been at what they need: ""
        for none. The lines are tied to one of a step behind, which this run has made
        already. ("", {}) always when all goes as in the steps file."""
        t = self.today
        mine, at = [x["preset"] for x in t.steps], {x["name"]: (i, x) for i, x in enumerate(self.steps)}
        if self.dry or not self.tour and [x["name"] for x in self.steps] == [n for n in mine if n in at]:
            return "", {}
        here, behind = set(run or range(1, len(p["rows"]) + 1)), {}

        def ran(x):
            """{number of a line: has this run been at it?} of another step's lines that are on."""
            q = t.by_name(x["name"])
            keys, on = t.keys_of(q), t.numbers_on(q, t.entry(x["name"]), self.by_hand)
            return {n: keys[n - 1] in x["did"] if self.tour else bool(x["result"]) for n in (range(1, len(keys) + 1) if on is None else on)}
        for (a, b), some in t.tied().items():
            if s["name"] not in (a, b) or a not in at or b not in at:
                continue
            first, (i, x) = s["name"] == b, at[a if s["name"] == b else b]        # first: the other one comes first by itself
            if x["out"] or (x["result"] or {}).get("state") == "nothing":
                continue
            if some is None:                         # it has no line now, or nobody could ask: who can say what it will have
                if first and (i > self.i or self.tour and t.by_name(x["name"])["rows"]) or not first and (x["did"] if self.tour else x["result"]):
                    return x["name"], {}
                continue
            was = ran(x)
            for k, j in some:
                mine, its = (j + 1, k + 1) if first else (k + 1, j + 1)
                if mine in here and was.get(its) is (not first):
                    if first:
                        return x["name"], {}
                    behind[mine] = x["name"]
        return "", behind

    def _turned(self, s):
        """The other step, when the lists as they are now tie two of them, or two folders,
        through a third one, and this run would turn their order round; else ""."""
        t = self.today
        if self.dry:
            return ""
        if self.tour:
            m = order.broken([f["key"] for f in self.tour], [m for m in t.places()[1] if lines.THROUGH in m[4:5]])
            return (m[3] if m[2] == s["name"] else m[2]) if m else ""
        m = order.broken([x["name"] for x in self.steps], [m for m in t.must() if m[2] == lines.THROUGH and s["name"] in m[:2]])
        return (m[1] if m[0] == s["name"] else m[0]) if m else ""

    def _joined(self, s, r):
        """All that this run has done of the step, r with it, as one result over the
        lines that are on: what waits for its folder is "not started" in it."""
        t = self.today
        p = t.by_name(s["name"])
        of = {n: k for k, n in (r.get("went") or {}).items()}
        rows, items = {x["n"]: x for x in r["rows"]}, [dict(i, log=r["log"]) for i in r["items"]]
        s["legs"].append(r)
        s["did"].update({k: {"row": rows.get(n), "items": [i for i in items if i["row"] == n], "line": r["lines"][k]} for n, k in of.items()})
        keys, on = t.keys_of(p), p and t.numbers_on(p, self.entries[s["name"]], self.by_hand)
        at = {k: n for n, k in enumerate(keys, 1)}
        rest = [k for n, k in enumerate(keys, 1) if (on is None or n in on) and k not in s["did"]] if p else []
        s["rest"] = len(rest)
        if len(s["legs"]) == 1 and not rest:
            return r
        gone = [k for k in s["did"] if k not in at]              # a line that has left the list since: it counts all the same
        at.update({k: len(keys) + n for n, k in enumerate(gone, 1)})
        run = sorted(at[k] for k in (*s["did"], *rest))
        told = [dict(x["row"], n=at[k]) for k, x in s["did"].items() if x["row"]]
        some, legs = [x for x in told if all(type(x.get(c)) is int for c in COLUMNS)], s["legs"]
        rates = [(x["rate"], x["making"]) for x in legs if x.get("rate") and x.get("making")]
        exits = [x["exit"] for x in legs]
        out = {**r, "state": r["state"] if r["state"] not in ("ok", "partly") else "partly" if rest or any(x["state"] == "partly" for x in legs) else "ok",
               "exit": next((x for x in exits if x not in (0, 1)), 1 if rest or 1 in exits else 0), "spent": sum(x["spent"] for x in legs),
               "rows": sorted(told + [{"n": at[k], "src": p["rows"][at[k] - 1]["src"], "state": "not started"} for k in rest], key=lambda x: x["n"]),
               "total": {c: sum(x[c] for x in some) for c in COLUMNS} if some else None, "items": [dict(i, row=at[k]) for k, x in s["did"].items() for i in x["items"]],
               "folders": len(run), "run": run, "of_rows": len(at), "off": len(at) - len(run), "rows_off": [n for n in range(1, len(at) + 1) if n not in run],
               "slept": sum(x.get("slept", 0) for x in legs), "making": sum(x.get("making", 0) for x in legs), "rate": sum(a * b for a, b in rates) / sum(b for _, b in rates) if rates else None,
               "went": {k: at[k] for k in s["did"]}, "of": r["of"] if len({x["of"] for x in legs}) == 1 else "", "logs": [x["log"] for x in legs if x["log"]],
               "units": t.count(p, [n for n in run if n <= len(keys)]), "tour": f"{os.getpid()}-{self.at:.3f}"}
        for k in ("noted", "rule", "dry", "lost", *COUNTED):   # (what the user's own program says of the photos it left out it says each time)
            some = [x[k] for x in legs if x.get(k)]
            if some:
                out[k] = some[-1] if k in ("noted", "dry") and not r.get("rule") else sum(some, []) if k == "noted" else sum(some) if k in ("rule", *COUNTED) else True if k == "lost" else some[-1]
        out["say"] = say(out, out["folders"])
        return out

    def _replaced(self):
        """How many older JXLs this run has replaced so far; None when one of
        its folders gave no number."""
        n = 0
        for r in (s["result"] or s["part"] for s in self.steps if s["result"] or s["part"]):
            if r["state"] in ("nothing", "off", "theirs", "held", "refused", "first_failed", "first_late"):
                continue                             # the preset was not started, or stopped at its door
            if not r["total"] or any(type(x.get("over")) is not int and x.get("state") not in UNTOUCHED for x in r["rows"]):
                return None
            n += r["total"]["over"]
        return n

    def _world(self):
        """What must be so whatever the step: nobody else at it, a whole folder,
        the steps as they were at the start."""
        for n in range(4):                           # one that just ended is still listed for an instant
            o = others.running(self.folder, *self._names())
            if not o:
                break
            time.sleep(0.5)
        else:
            return over("over.others" if o["what"] != "TAG" else "over.tag", what=o["what"])
        bad = toolkit.release(self.folder)[1] or toolkit.config_problem(self.folder)
        if bad:
            return over("over.kit", why=bad)
        now, problem = toolkit.steps(self.folder)
        now = now + made.steps(self.folder)
        was = [{"preset": s["name"], "first": s["first"]} for s in self.steps if s["first"] or not self.dry]
        if was and (problem or any(s not in now for s in was)):
            return over("over.steps")
        for s in self.steps:
            if s["first"] and not self.today.all_off(s["name"]):
                why = toolkit.first_ready(self.folder, s["first"]["program"], s["first"]["word"])[1]
                if why:
                    return over("over.first", what=s["first"]["program"], why=why)
        return None

    def _unheard(self, sum_):
        """Could nobody read the settings file of the scripts, now (settings_now) or when they were asked for their presets?
        Then what the page says of it is not what they would do."""
        return sum_.startswith(UNREAD) or bool((self.today.menu or {}).get("unread"))

    def _gate(self, s, listed=False):
        """(the preset as it is now, why it does not start). listed: the user's
        program has just written its list, so the list counts too."""
        t = self.today
        p = t.by_name(s["name"])
        if not self.dry:
            why = self._switches(s["name"], p)
            if why:
                return p, why
        if t.error or not p:
            return None, over("over.unread", what=t.error or s["name"], step=s["name"])
        why = [w for w in p["why"] if listed or not s["first"] or w not in LIST]
        if why:
            return p, over("over.preset", why=why[0], step=s["name"], what=p.get("said", ""))
        if self._unheard(t.around.get("settings", "")):
            return p, over("over.menu_file", step=s["name"])
        if self.dry:
            return p, None
        if t.steps_problem:                          # found by reading the lists anew: a step before the one it reads from
            return p, over("over.steps_bad", step=s["name"])
        now, had, on = t.fingerprint(p), t.counts.get(s["name"]), t.on_rows(p)
        if on and (listed or not s["first"]) and not any(_there(r["src"]) for r in on):
            return p, over("over.gone", step=s["name"], what=os.path.splitdrive(on[0]["src"])[0])
        if not had:
            return p, over("over.never", step=s["name"])
        if t.uncounted(s["name"]):                   # an older count exists, but the last look came to nothing
            return p, over("over.uncounted", step=s["name"])
        changes = t.changes(p)
        # What the page showed must be what there is; and what there is must
        # have been counted, but for changes that leave the count as it is.
        if hard(changes):
            return p, over("over.changed", step=s["name"], what=changes)
        if self.shown.get(s["name"], now) != now:
            return p, over("over.shown", step=s["name"])
        unseen = t.unseen(p)                         # each line that is on, not only the preset
        if unseen:
            return p, over("over.unseen", step=s["name"], what=unseen)
        most = t.most(p, since=self.at)
        if most and self.sure.get(s["name"], 0) < most["n"]:         # (fewer than were said yes to are a part of that)
            return p, over("over.most", step=s["name"], what=most["n"])
        return p, None

    def _switches(self, name, p):
        """What is off must be what the page showed, at the press and before
        each step: nothing may run that was switched off meanwhile, nor stay off
        without a word."""
        t = self.today
        try:
            now = t.switches.entry(name)
            if name not in self.entries:
                self.entries[name], self.known[name] = now, set(t.units(p)[1]) if p else set()
                same = self.switched.get(name, t.NONE_OFF) == t.switch_sum(name)
            else:
                same = switches.mark(self.entries[name]) == switches.mark(now)
        except switches.Unread:
            return over("over.lines_unread", step=name)
        if not same:
            return over("over.switched", step=name)
        if p and not t.can_choose and t.off_keys(p, now) and not t.all_off(name, now):
            return over("over.no_rows", step=name)
        return None

    def _all_gates(self):
        t = self.today
        t.read()
        why = next((w for w in (self._switches(s["name"], t.by_name(s["name"])) for s in self.steps) if w), None)
        if why:
            return why
        steps = [s for s in self.steps if not t.all_off(s["name"], self.entries[s["name"]]) and not self._holds(s["name"])]
        return self._drive() or next((w for w in (self._gate(s)[1] for s in steps) if w), None) or \
            next((w for w in (self._folders(s["name"], t.by_name(s["name"]), make=False) for s in steps) if w), None)

    def _holds(self, name, look=False):
        """Why this step of a run does not start, while the others go on: a JXL that
        was not made here stands where it would replace one (whose.py), or it reads
        what such a step makes. look: the files themselves are asked, right before it
        starts; what the last look has said holds in any case."""
        if self.dry or name in self.held:
            return self.held.get(name)
        t = self.today
        p = t.by_name(name)
        x = t.theirs(name) or look and p and t.somebodys(p)
        after = next((a for a in (p or {}).get("after") or [] if a in self.held), "")
        if x or after:
            self.held[name] = {"state": "theirs", "theirs": x} if x else {"state": "held", "after": after}
        return self.held.get(name)

    def _hold(self, s, why):
        """It is not started, and nothing that was known of it changes."""
        p = self.today.by_name(s["name"])
        return self._keep(s, {**self._bare(s, why["state"], p), **why, "said": (why.get("theirs") or {}).get("files", [])[:3]})

    def _drive(self):
        """The folders of all the lists that are known, and that are on: is any of them there?"""
        src = [r["src"] for p in self.today.presets if not self.today.program_of(p["name"]) for r in self.today.on_rows(p)]
        if src and not any(map(_there, src)):
            return over("over.gone", what=os.path.splitdrive(src[0])[0])
        return None

    def _folders(self, name, p, make=True):
        return ready_folders(self.folder, name, p, self.dry, make)

    def _one(self, s, first=True):
        """One step. Its result is kept in s; what is returned ends the routine. first: the
        user's own program has not run for it just now."""
        t = self.today
        why = self._world()
        if why:
            return dict(why, step=s["name"])
        t.read()
        if self.dry:                                 # (where nobody can tell what is off, a look looks at all)
            p = t.by_name(s["name"])
            self.entries[s["name"]], self.known[s["name"]] = t.entry(s["name"]), set(t.units(p)[1]) if p else set()
        else:
            why = self._switches(s["name"], t.by_name(s["name"]))
            if why:
                return why
        seen = t.switches.known(s["name"])           # (as before this list: one that was cut at the press makes nothing new)
        why = not s["first"] and self._settled(s["name"]) or None
        if why:
            return why
        if t.all_off(s["name"], self.entries[s["name"]]):       # neither his program nor the preset
            return self._off(s, t.by_name(s["name"]))
        if self._holds(s["name"]):
            return self._hold(s, self.held[s["name"]])
        why = not self.dry and s["first"] and self._drive() or None
        p, why = (None, why) if why else self._gate(s)
        if why:
            return self._cannot(s, why)
        why = self._folders(s["name"], p)
        if why:
            return why
        s["at"] = time.time()
        if s["first"]:
            r = self._first(s, p) if first else None
            if r:
                if r["state"] == "nothing" and (s["legs"] or s["result"]):
                    return None                      # (in an earlier folder there was something, or it was said there)
                if r["state"] == "nothing" and self.dry:
                    t.tag.nothing(s["name"])
                if r["state"] == "nothing" and t.off_keys(p, self.entries[s["name"]]):
                    t.read()                         # has the program taken them out of the list?
                    r["off"] = self._told_off(s["name"])
                return self._keep(s, r)
            why = self._world()                      # it may have looked for photos for minutes
            if why:
                return dict(why, step=s["name"])
            t.read()
            why = self._settled(s["name"])           # (his program has just come to its end: the list is whole)
            if why:
                return why
            p, why = self._gate(s, listed=True)
            if why and why["key"] == "over.preset":  # the list it wrote cannot be used: nothing of this step starts
                return self._keep(s, {**self._bare(s, "refused", p), "said": [x for x in (p.get("said"),) if x], "why": why["why"]})
            if why:
                return self._cannot(s, why)
        if self.stopping:
            return self._keep(s, self._bare(s, "stopped", p))
        run = t.numbers_on(p, self.entries[s["name"]], self.by_hand)
        if run == [] and p["rows"]:                  # after his program every line that is there is off
            return None if s["legs"] else self._off(s, p)
        if run and not t.can_choose:
            if not self.dry:
                return over("over.no_rows", step=s["name"])
            run = None
        if self.tour:
            run = self._here(s, p, run)
            if not run:
                return None
            run = run if p.get("list") else None
        late, behind = self._late(s, p, run)
        late = late or self._turned(s)
        if behind and self.tour and run:             # new in a folder that is done: it waits for the next run, and the end names it
            run = [n for n in run if n not in behind]
            if not run:
                return None
        elif behind:
            late = next(iter(behind.values()))
        if late:
            return over("over.order", step=s["name"], what=late)
        if self._holds(s["name"], look=True):
            return self._hold(s, self.held[s["name"]])
        if self.dry:
            t.tag.look(self, s["name"], p, run, bool(s["first"]))
            self.phase = "checking"
        elif self.tag:                               # it may take an hour: then all of this is asked anew
            at_it, why = t.tag.write(self, s, p, run)
            self.phase, s["state"] = "checking", "waiting"
            if why:
                return why
            if at_it and not self.stopping:
                return self._one(s, first=False)     # (its list is the one the marks were written for)
        if self.stopping:
            return self._keep(s, self._bare(s, "stopped", p))
        # Its folders of JXLs are put down before the first one is made: the list may name others one day.
        place = "" if self.dry else jxl_places.begin(jxl_places.of_preset(p, time.time(), on=lambda n: not run or n in run))
        if place is None and origin.allowed():       # (for whoever has no use for it, it is no reason to stop)
            return over("today.no_notes", step=s["name"])
        try:
            return self._runs(s, p, run, seen)
        finally:
            jxl_places.end(place, look=True)         # (a line it did not come to has got nothing)

    def _runs(self, s, p, run, seen):
        """The step itself, when all has been asked."""
        t = self.today
        before, (sum_, settings) = t.stamp(s["name"]), settings_now(self.folder)
        if self._unheard(sum_):
            return over("over.menu_file", step=s["name"])
        if sum_ != t.around["settings"]:             # saved since the presets were read for this step: nobody was told
            return over("over.shown", step=s["name"])
        step = Step(self.folder, p, self._news, self.dry, t.fingerprint(p), self._plan(s, p, run), run, self.crew, self._home())
        step.units, step.settings = t.units(p)[0], settings
        step.drives = () if self.dry else [d for d in {work.drive(x) for n, r in enumerate(p["rows"], 1) if step._on(n) for x in (r["src"], r["dst"]) if os.path.isabs(x)} if not work.away([d])]
        self._told_off(s["name"])
        new = self._new(s["name"], p, seen, [k for n, k in enumerate(step.keys, 1) if step._on(n)])
        with self._hand:
            self.step = step
            if self.stopping:                        # pressed since the last look at it
                step.stop(self.killed)
        s["state"], self.phase, s["of"] = "running", "running", t.made_with(p["name"])
        if not self.dry:
            t.touch(s["name"], step.at, {x["name"]: set(x["did"]) for x in self.steps if x["legs"]})
        self._dirty.set()
        self._tell()
        try:
            step.run()
        except (OSError, engine.Refused) as e:
            step.state = "done"
            step.stop_.close()
            return over("over.broken", step=s["name"], what=str(e)[:300])
        r = dict(step.result, facts=t.recipe(p), first_said=self.first_said if s["first"] else [])
        x = t.somebodys(p) if self.dry and r["say"] in WENT_THROUGH and not self.stopping else None
        if x:
            r["theirs"] = x
        too = t.look_made(p) if self.dry and r["say"] in WENT_THROUGH and not self.stopping else None
        if too:
            r["too"] = too
        # Of a routine made here: a photo that a rule of the scripts gives no copy (its file
        # is a second JPEG's already, for one) is named, and there is no tick beside it.
        rule = [os.path.basename(i["file"]) for i in r["items"] if i["class"] == "policy"] if (p.get("made") or {}).get("task") == "derive_jxl" and r["say"] in ("good", "some") else []
        if rule:
            r.update(noted=rule[:60], rule=len(rule))
            r["say"] = say(r, r["folders"])
        dry = sum(bool(x.get("dry")) for x in t.lines_now(s["name"]))
        if dry:                                      # lines that got only what was there already: what feeds them is off
            r["dry"] = dry
        if new and not self.dry and switches.lost(self.entries[s["name"]]):
            r["lost"] = True                         # is one of the new ones what was off, under another name?
            self.lost.append({"name": s["name"], "gone": switches.lost(self.entries[s["name"]]), "new": new})
        r["units"] = t.count(p, range(1, len(p["rows"]) + 1) if step.run_ is None else step.run_)
        if step.astray:
            self._keep(s, dict(r, of=""))
            return over("over.astray", step=s["name"], what=step.astray)
        if s["first"] and self.first_said[1:]:       # more than its one line: photos it left out
            r["noted"] = self.first_said[1:]
            r["say"] = say(r, r["folders"])
        if t.stamp(s["name"]) != before:             # changed under it: no count of the recipe there is now
            r["of"] = ""
        return self._keep(s, r)

    def _off(self, s, p):
        """Every line of it is off: it is not started, and what was known of it stays."""
        self._told_off(s["name"])
        n = len(p["rows"]) if p else 0
        return self._keep(s, dict(self._bare(s, "off", p), off=n or 1, of_rows=n, units=[0, len(self.today.units(p)[1]) if n else 1]))

    def _told_off(self, name):
        """What is off in this step, for the words at the end. How many units."""
        t, p, e = self.today, self.today.by_name(name), self.entries[name]
        off = t.off_by(p, e)
        self.off.pop(name, None)
        if not off and not t.all_off(name, e):
            return 0
        unit, folder = t.units(p) if p else ({}, {})
        some = {unit[k]: u for k, u in off.items()}
        why = [[folder[u], x] for u, with_ in some.items() for x in [switches.why(e, u, with_)] if x]
        self.off[name] = {"name": name, "src": [folder[u] for u in some], "all": t.all_off(name, e), "n": len(folder), **({"because": why} if why else {})}
        return len(some)

    def _new(self, name, p, seen, on):
        """The folders of the units that run and that nobody has seen in this
        list. Those that were not there at the press are named at the end."""
        t = self.today
        unit, folder = t.units(p)
        fresh = switches.fresh({**self.entries[name], "known": seen}, list(unit), t.written(name)) if seen is not None else {unit[k] for k in on}
        new = [u for u in dict.fromkeys(unit[k] for k in on) if u in fresh]
        came = [folder[u] for u in new if u not in self.known[name]]
        if came and not self.dry:
            self.came.append({"name": name, "src": came})
        return [folder[u] for u in new] if seen is not None else []

    def _settled(self, name):
        """What is off now that the list is what will run: as before, and what
        follows from that for this list (switches.learn). That must be written
        down, or what is off under another name now would run."""
        t = self.today
        p = t.by_name(name)
        t.settle([name], routine=True, sure=[name])
        if self.dry:
            self.entries[name] = t.entry(name)
            return None
        try:
            now, was = t.switches.entry(name), self.entries[name]
        except switches.Unread:
            return over("over.lines_unread", step=name)
        want = switches.mark(switches.learn(copy.deepcopy(was), t.listed(p), written=t.written(name), number=switches.number))
        if switches.mark(now) != want:
            return over("over.not_noted" if switches.mark(now) == switches.mark(was) else "over.switched", step=name)
        self.entries[name] = now
        return None

    def _plan(self, s, p, run):
        """What each folder is expected to have: only for the page to show."""
        t = self.today
        last, by = (self.looks if self.tour else t.results).get(s["name"]), {x["name"]: x["part"] or x["result"] for x in self.steps[:self.i]}
        usable = bool(last) and not last.get("ran") and not t._changed(s["name"], last, t.fingerprint(p))
        before = [(q, by[a]) for a in p["after"] for q in [t.by_name(a)] if q and by.get(a)]
        try:
            plan = progress.expected(p, last, usable, bool(last) and self.at - last["at"] < progress.FRESH, before)
            return plan if run is None else [plan[n - 1] for n in run]
        except (KeyError, TypeError, ValueError):    # an old file of results: then nothing is known
            return None

    def _cannot(self, s, why):
        """A look goes on with the next preset; a run ends here."""
        if not self.dry:
            return dict(why, step=s["name"])
        return self._keep(s, {**self._bare(s, "failed", None), "said": [str(why.get("what") or "")], "why": why.get("why", "")})

    def _bare(self, s, state, p):
        return {"at": s.get("at") or time.time(), "spent": 0.0, "exit": None, "log": "", "ran": not self.dry, "of": self.today.fingerprint(p) if p else "",
                "folders": 0, "rows": [], "total": None, "items": [], "said": [], "state": state, "say": state,
                "facts": self.today.recipe(p) if p else {}, "first_said": self.first_said if s["first"] else []}

    def _keep(self, s, r):
        s["leg"] = leg = r
        if self.tour:
            s["out"] = r["state"] in ("off", "theirs", "held")
            if not s["out"] and r["state"] != "nothing":
                f = self.tour[self.at_folder]
                r = s["part"] = self._joined(s, r)
                n = leg["total"] or {}
                f.update(legs=f["legs"] + 1, todo=f["todo"] + n.get("todo", 0), need=f["need"] + n.get("err", 0), fine=f["fine"] and leg["say"] in ("good", "some", "empty") and not leg.get("noted"))
        whole = not s["part"] or not s["rest"]
        s["result"], s["state"] = (r, r["say"]) if whole else (None, "waiting")
        self.today.keep(s["name"], r, self, leg if s["part"] else None)
        return None

    def _first(self, s, p):
        """The user's own program. None when the preset follows; else the result
        of the step."""
        f, t0 = s["first"], time.monotonic()
        self.phase, s["state"], self.first_said = "first", "first", []
        self._dirty.set()
        self._tell()
        d = new_folder(self._home(), f"first_{f['word']}")
        env = dict(paths.toolkit_env(d, self.folder), PYTHONUTF8="1")
        late = []
        try:
            c = self.child = engine.Child(engine.first_cmd(self.folder, f["program"], f["word"]), env=env, crew=self.crew, cwd=self.folder,
                                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                          encoding="utf-8", errors="replace")
        except (OSError, engine.Refused) as e:
            return dict(self._bare(s, "first_failed", p), said=[str(e)[:300]])
        if self.stopping:                            # pressed in the instant before
            c.kill()
        timer = threading.Timer(FIRST_LIMIT, lambda: (late.append(1), c.kill()))
        timer.daemon = True
        timer.start()
        code = read_out(c, d / "screen.log", lambda ln: ln and len(self.first_said) < 60 and self.first_said.append(ln[:400]))
        timer.cancel()
        self.child = None
        if self.stopping:
            state = "stopped"
        elif late:
            state = "first_late"
        elif code == f["nothing"]:
            state = "nothing"
        elif code == 0:
            return None
        else:
            state = "first_failed"
        r = dict(self._bare(s, state, p), exit=code, spent=time.monotonic() - t0, log=str(d / "screen.log"), said=self.first_said[-12:])
        if state == "nothing" and self.first_said[1:]:
            r["noted"], r["say"] = self.first_said[1:], "left"
        return r

    # -- control

    def turn(self, priority):
        """Another priority for all that the steps start, at once."""
        with self._hand:
            if self.crew and not self.done and priority in pace.PRIORITIES:
                self.priority = priority
                self.crew.turn(pace.PRIORITIES[priority])
        self._tell()

    def stop(self, now=False):
        """The photos under way are finished and put in their folder, and
        nothing more starts; pressed again it is the same. now, a button of its
        own: everything ends at once."""
        with self._hand:
            self.stopping, self.killed = True, self.killed or now
            c, step = self.child, self.step
            if c and getattr(c, "soft", None) and not self.killed:
                c.soft.set()                         # it writes into TIFFs: the one at hand is let go, and no other begun
            elif c:
                c.kill()                             # it only reads photos
            if step and step.state != "done":
                step.stop(self.killed)
        self._dirty.set()
        self._tell()

    def end(self, seconds):
        """For the way out: as stop(), then at most so long."""
        if not self.stopping:
            self.stop()
        self.thread.join(seconds)
        if self.thread.is_alive():
            for c in (self.child, self.step and self.step.child):
                if c:
                    c.kill()
            self.thread.join(10)

    # -- telling

    def word(self):
        """What became of it, in one word. "good" is the only one with a tick,
        and it needs every line on, and all that feeds it: some: as good, for
        what was on; off: all was off."""
        said = [s["result"]["say"] for s in self.steps if s["result"]]
        if self.over:
            return "over"
        if "cut" in said:
            return "cut"
        if "stopped" in said or self.stopping and len(said) < len(self.steps):       # (pressed after the last step's end: nothing was stopped)
            return "stopped"
        if any(x in ("refused", "failed", "first_failed", "first_late") for x in said):
            return "refused"
        if "theirs" in said:
            return "theirs"
        if len(said) < len(self.steps) or "part" in said:
            return "part"
        if not said or not all(x in ("good", "nothing", "left", "some", "off") for x in said):
            return "look"
        if all(x == "off" for x in said):
            return "off"
        if any((s["result"] or {}).get(k) for s in self.steps for k in ("off", "dry", "lost")):
            return "some"
        return "gaps" if self.gaps else "left" if "left" in said else "good"

    def lines(self, name, keys, of):
        """The states of these lines of a preset in this run, or None when it
        has no part in it. of: what each is made with now."""
        n = next((n for n, s in enumerate(self.steps) if s["name"] == name), None)
        if n is None:
            return None
        s, step, by = self.steps[n], self.step, None
        r = s["result"]
        if self.tour and s["legs"] and not s["out"] or self.tour and not r:        # a line has its state from the leg of its folder; before that it waits
            live = step.lines() if step and n == self.i and s["state"] == "running" and step.name == name else {}
            by = {**{k: x for k, x in live.items() if x["s"] != "off"}, **{k: x["line"] for k, x in s["did"].items()}}
            rest = {"s": "notbegun" if self.done or self.over else "later" if self.stopping else "wait"}
        elif r:
            by = r.get("lines")
            rest = {"s": "never", "fresh": True} if by is not None else {"s": {"nothing": "idle", "off": "off"}.get(r["state"], "notbegun")}
        elif step and n == self.i and s["state"] == "running" and step.name == name:
            by, rest = step.lines(), {"s": "never", "fresh": True}                       # it came into the list after the step began
        else:
            rest = {"s": "notbegun" if self.done or self.over else "later" if self.stopping else "wait"}
        out = [(by or {}).get(k) or rest for k in keys]
        if (r or s["did"]) and by is not None:       # a result of other settings than those the page shows beside it
            was = s.get("of") or {}                  # (now None: its drive is away, and that is no change)
            out = [{"s": "changed"} if now is not None and x["s"] in lines.LAST and was.get(k, now) != now else x for x, k, now in zip(out, keys, of)]
        return out

    def _tour(self):
        """For the page: the folders in their order, what became of each, and how many folders still wait."""
        if not self.tour:
            return None
        t, waits, at = self.today, 0, self.step
        for s in self.steps if not self.done else ():
            p = t.by_name(s["name"])
            if p and not s["out"]:
                keys, unit, on = t.keys_of(p), t.units(p)[0], t.numbers_on(p, t.entry(s["name"]), self.by_hand)
                met = {*s["did"], *([at.keys[n - 1] for n in {*at.past, at.line} if n] if at and at.name == s["name"] and at.state != "done" else [])}
                waits += len({unit[k] for n, k in enumerate(keys, 1) if (on is None or n in on)} - {unit.get(k) for k in met})
        most = max(1, sum(not s["out"] for s in self.steps))
        return {"i": self.at_folder, "waits": waits, "folders": [{**{k: f[k] for k in ("src", "name", "state", "todo", "need", "good", "off", "held")}, "x": min(1, f["legs"] / most) if f["state"] == "at" else f["state"] == "done"} for f in self.tour]}

    def public(self):
        step = self.step
        now = step.public() if step and step.state != "done" else None
        bar = {**step.bar.public(), "name": step.name} if step and step.name == self.steps[self.i]["name"] else None
        return {"bar": bar, "tour": self._tour(), "far": self.far, "dry": self.dry, "whole": self.whole, "done": self.done, "i": self.i, "phase": self.phase, "stopping": self.stopping,
                "killed": self.killed, "at": self.at, "priority": None if self.dry else self.priority, "spent": self.spent if self.done else time.monotonic() - self.t0, "now": now, "over": self.over, "faulty": self.faulty,
                "word": tagging.word(self) if self.done else "", "tag": self.tag and self.tag.public(), "tagged": self.tagged if self.phase == "tag" else None, "asks": self.asks, "covers": self.covers, "gaps": self.gaps, "others": self.others,
                "off": [self.off[s["name"]] for s in self.steps if s["name"] in self.off], "came": self.came, "lost": self.lost, "warns": self.warns,
                "steps": [{"name": s["name"], "state": s["state"], "first": s["first"] and s["first"]["program"], "last": s["last"] or None,
                           "result": s["result"] and {**{k: s["result"].get(k) for k in (
                               "state", "say", "total", "spent", "said", "why", "first_said", "noted", "rule", "slept", "full", "off", "of_rows", "dry", "units", "lost", *COUNTED)}, "folders": s["result"]["folders"],
                               **({"after": s["result"]["after"]} if s["result"].get("after") else {}), **({"theirs": whose.shown(self.today.by_name(s["name"]), s["result"]["theirs"])} if s["result"].get("theirs") else {}),
                               "left_out": self.today.missed(s["name"], s["result"]) if s["result"]["say"] == "part" else []}}
                          for s in self.steps]}


def _there(path):
    """Can this folder or photo be looked at? "No" and "cannot tell" are one
    answer here: nothing starts on either."""
    try:
        os.stat(path)
        return True
    except (OSError, ValueError):
        return False


def prune(folder, keep):
    """The oldest folders of logs go."""
    try:
        for d in sorted((d for d in Path(folder).iterdir() if d.is_dir()), key=lambda d: d.name)[:-keep]:
            shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass
