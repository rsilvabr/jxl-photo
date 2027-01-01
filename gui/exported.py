"""JPEGs that were exported again after they were packed: one yes, once, for the photos that were shown.

Sync leaves such a photo as it is: its JXL is the only file that gives the JPEG before it back. jxl-photo's
own option (`--new-export replace`) sets that JXL aside whole and makes the new one, where time, size and picture
agree. A preset of the menu can have it for good. A routine made here never does: the person says yes each time,
so a night, the menu and the next export go on as before. **Nothing is kept of a yes.**

    the question  the transcoder's own dry run with that option, for the one line of the routine: which
                  would be made again, who stays and why. The script goes through the whole folder, so what else it
                  would make is said too: JPEGs that only have a new date (their JXL is made again in its place) and those without
                  a JXL. Counted here: how large the older ones are, whether there is room for all of it. It writes nothing
    a new name    an event of this step may have another name, and nobody has answered yet (event_name.py): its photos would
                  be packed a second time. That is looked for beside the comparison, and until it is answered there is no yes
    the yes       the same command for real. What was shown is what runs: the recipe of the step, and size and date of each
                  JPEG that is newer than its JXL or has none, and of that JXL, have to be as they were. Else it is
                  compared anew, and the question comes again
    in between    a few seconds lie between that look and the script's own count. It gets the number that was
                  shown (`--new-export-yes`), and replaces none when there are more. As many, but
                  another one among them: that is made again as well, and named at the end

Which photo is the same, what is moved and what a cut run leaves: all of that is the script's (jxl_jpeg_transcoder.py,
"NEW_EXPORT"). renamed.py runs the press like its own: one at a time, under the lock of Sync.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import threading
import time

from . import aside, engine, jxl_places, memory, origin, paths, routine, stopping, summary, toolkit
from .calls import Place, Problem

JPEGS = (".jpg", ".jpeg", ".jfif", ".jpe")           # as the transcoder takes them
NAMES = 300                                          # of one reason, for the page
WAIT = 60                                            # seconds the photos in hand have after Stop
# The script asks for no number below ten. So it is told of so many more elsewhere in the step (`--new-export-step`),
# and the yes is to these and the ones that were shown: then its own count holds from the first photo on.
FAR = 1_000_000
_WOULD = re.compile(r"\| INFO \|  DRY \| [^|]+ -> ([^|]+?)( \| would be REPLACED: the old one is set aside)?$")
_DID = re.compile(r"\| INFO \|   NEW EXPORT \| .+ \| (.+)$")


def room(folder):
    return shutil.disk_usage(folder).free


def newer(source, out):
    """{the JXL, as it is compared: (its JPEG, the JXL, their sizes and dates)} of each photo below `source` that is newer than
    its JXL in the same folder below `out`, or has none there (None): what the script would make, or refuse. A junction
    is followed as the script does, once, and never back into the folder itself. OSError: a folder can't be looked into."""
    found, todo, been, top = {}, [""], set(), aside.norm(os.path.realpath(source)) + "\\"
    while todo:
        rel = todo.pop()
        if paths.is_aside(os.path.join(source, rel)):
            continue
        with os.scandir(aside.long(os.path.join(source, rel))) as it:
            some = list(it)
        for e in some:
            if e.is_dir(follow_symlinks=False):
                if e.is_junction():
                    real = aside.norm(os.path.realpath(e.path)) + "\\"
                    if real in been or real.startswith(top) or top.startswith(real):
                        continue
                    been.add(real)
                todo.append(os.path.join(rel, e.name))
            elif os.path.splitext(e.name)[1].lower() in JPEGS:
                jxl = os.path.join(out, rel, os.path.splitext(e.name)[0] + ".jxl")
                a, b = _stat(aside.long(os.path.join(source, rel, e.name))), _stat(aside.long(jxl))
                if a and (not b or a.st_mtime > b.st_mtime):
                    found[aside.norm(jxl)] = os.path.join(source, rel, e.name), jxl, (a.st_size, a.st_mtime_ns), b and (b.st_size, b.st_mtime_ns)
    return found


def _stat(f):
    """None: it is not there."""
    try:
        return os.stat(f)
    except (FileNotFoundError, NotADirectoryError):
        return None


class Exported:
    def __init__(self, app):
        self.app, self.last, self.shown = app, 0, None       # shown: what the last question named, and what it went by

    def can(self, p):
        """Has the step a button for it? One routine of this window, with one folder; and it would start."""
        t = self.app.today
        return bool(t.exports and p and (p.get("made") or {}).get("task") == "archive_jpeg" and len(p["rows"]) == 1 and p["rows"][0]["mode"] == 2 and not p.get("apart") and
                    not t.why(p) and not t.asks(p) and not t.all_off(p["name"]) and not t.theirs(p["name"]))

    def press(self, b, tell):
        """b: {name}, the question; with its number, the yes. renamed.py holds the lock of Sync, and nobody else is at it."""
        t = self.app.today
        t.read()                                     # (somebody may have changed the preset since)
        p, s = t.by_name(str(b.get("name"))), self.shown
        if not self.can(p):
            raise Problem("rn.changed")
        if b.get("id") is not None and not (s and s["id"] == b["id"] and s["of"] == self.of(p)):
            raise Problem("rn.changed")
        other = self._others(p)
        if other:
            raise Problem("exp.shared", other)
        why = routine.ready_folders(t.folder, p["name"], p, False)
        if why:
            raise Problem(why["key"], str(why["what"]))
        self.shown = None
        return Job(self, p, tell, s if b.get("id") is not None else None)

    def of(self, p):
        """What a yes is for, besides the photos: this step of this jxl-photo, with its folders, its disk and its settings."""
        t = self.app.today
        return [toolkit.known_as(t.folder), p["name"], t.fingerprint(p)]

    def _others(self, p):
        """Another folder of photos whose JXLs come into the folder of this step, "" for none: one name could be two photos
        there, and each yes would take the other one's away. Of the lines that are known; out of a folder that is gone from a
        disk that is there nothing comes any more."""
        from . import event_name as ev
        src, out = p["rows"][0]["src"], p["rows"][0]["dst"]
        mine = ev.norm(src), ev.norm(out)
        some = [(x[2], x[3]) for x in ev._live(self.app.today.presets)[0]]
        with contextlib.suppress(ev.Unknown):
            some += ev._remembered()
        for a, b in some:
            of = ev.norm(a), ev.norm(b) if b else ""
            if of[1] and of[0] != mine[0] and (ev._in(of[1], mine[1]) or ev._in(mine[1], of[1])) and not ev._same_way(of, mine) and \
                    not (aside.lies(a) is False and os.path.isdir(os.path.splitdrive(a)[0] + "\\")):
                return a
        return ""

    @staticmethod
    def command(folder, p, n=None):
        from . import convert
        r = p["rows"][0]
        return engine.exported_cmd(folder, r["src"], r["dst"], p["effort"], convert.lanes_default(), r.get("marker") or "_EXPORT", n)

    def over(self, job, end):
        """That press has ended; the lock is still held. Is a look to follow?"""
        self.last += 1
        end["id"] = self.last
        end["can"] = bool(end.get("can")) and not end["broken"]
        if end["can"]:
            self.shown = {"id": self.last, "of": job.mark, "state": job.state, "n": end["n"], "jxls": job.jxls, "need": end["need"]}
        if job.wrote:                                # (without its end it stays "interrupted")
            said = memory.of_step(job.name, job.step, job.kit) if job.step else {**job.cut, "spent": time.time() - job.at}
            self.app._keep(dict, {**said, **({"id": job.record} if job.record else {})})
        return job.wrote


class Job:
    """The question, or the yes, as renamed.py runs it."""
    of, todo = "exported", ()

    def __init__(self, exported, p, tell, yes=None):
        t = exported.app.today
        self.exported, self.p, self.tell, self.yes = exported, p, tell, yes
        self.name, self.folder, self.kit, self.mark = p["name"], t.folder, toolkit.known_as(t.folder), exported.of(p)
        self.src, self.out = p["rows"][0]["src"], p["rows"][0]["dst"]
        self.at, self.dir = time.time(), routine.new_folder(routine.runs_dir(), "exported")
        self.n, self.done, self.sum, self.state, self.jxls = 0, 0, 0, {}, []       # jxls: those that would be made again, or were
        self.others, self.events = [], []            # the other JXLs that would be made; events of this step whose new name is not answered: [old, new]
        self.anew = self.stopping = self.killed = self.wrote = False         # anew: something changed since it was shown, so it is asked again
        self.child = self.stop_ = self.told = self.exit = self.record = self.step = self.cut = None
        self.places, self.hand, self.said = [], threading.Lock(), 0.0
        self.again = None

    def run(self):
        s, self.state = self.yes, newer(self.src, self.out)
        if s and (self.state != s["state"] or room(self.out) < s["need"]):
            self.yes, self.anew = None, True
        if not self.yes:
            return self._asks()
        t, app = self.exported.app.today, self.exported.app
        put = jxl_places.begin(jxl_places.of_preset(self.p, self.at))
        if put is None and origin.allowed():         # (as in routine.py)
            raise Problem("rn.no_notes")
        try:
            self.wrote, self.again = True, lambda: t.start([self.name])
            t.touch(self.name, self.at)              # what was counted before holds no more, whatever becomes of this window
            self.cut = memory.of_cut({"at": self.at, "beat": self.at, "folder": self.kit}, {"name": self.name, "log": str(self.dir / "screen_1.log"), "row": 0, "rows": 0, "restart": False})
            self.record = app._keep(dict, self.cut)
            self._start(s["n"])
        finally:
            jxl_places.end(put, look=True)

    def _asks(self):
        """The comparison, and beside it the look for new names: whatever was known of them, a folder gets its name in Explorer and
        tells nobody. After this question none can come unseen: the photos of such a folder are photos without a JXL."""
        ev = self.exported.app.events
        ev.looked(ev.names, keep=True)
        self._start(None)
        while ev.on and not self.stopping:
            time.sleep(0.05)
        now = ev.now()
        if now is None and not self.stopping and toolkit.names_events(self.folder):       # (this step is always asked about: no answer is no "none")
            raise RuntimeError("the look for new names of folders")
        self.events = [[o["a"], o["b"]] for o in (now or {}).get("offers", ()) if not o.get("notes") and any(x["name"] == self.name for x in o["steps"])]

    def _start(self, n):
        self.stop_ = stopping.Stop()
        try:
            env = {**routine.run_env(self.folder, self.dir if n is None else aside.logs_of(self.folder)), stopping.NAME: self.stop_.name}
            with self.hand:
                if self.stopping:
                    return
                self.child = engine.Child(self.exported.command(self.folder, self.p, n), env=env, cwd=self.folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            self.exit = routine.read_out(self.child, self.dir / "screen_1.log", self._line)
        finally:
            with self.hand:
                c, self.child = self.child, None
                if c:
                    c.kill()
                    c.done()
                self.stop_.close()

    def _line(self, line):
        if line.startswith("##JXLSUM## "):
            self.told = json.loads(line[11:])
        elif m := _WOULD.search(line):
            (self.jxls if m[2] else self.others).append(m[1])
        elif m := _DID.search(line):
            self.places.append(m[1])
        elif m := routine._PHOTO.search(line) or routine._STEP.search(line):
            self.done, self.sum = (int(m[1]), int(m[2])) if m.re is routine._PHOTO else (int(m[2]), int(m[3]))
            if time.monotonic() - self.said > 0.2:
                self.said = time.monotonic()
                self.tell()

    def stop(self):
        """Of a run the photos in hand are finished, and no other begins; a question only reads."""
        with self.hand:
            if self.stopping:
                return
            self.stopping = True
            if self.child and not self.wrote:
                self.child.kill()
            elif self.child:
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
        return {"writes": self.wrote}

    def result(self):
        """For the page. None: a question that was stopped."""
        if self.stopping and not self.wrote:
            return None
        s = self.told
        end = {"of": self.of, "name": self.name, "at": self.at, "step": "done" if self.wrote else "ask", "anew": self.anew, "stopped": self.stopping, "n": 0, "data": 0, "same": 0, "dated": [], "new": 0, "size": 0, "stay": [], "source": self.src, "folder": self.out,
               "need": 0, "free": 0, "fits": True, "events": self.events, "can": False, "place": "", "day": "", "also": [], "more": False, "log": str(self.dir / "screen_1.log"), "broken": ""}
        if not s and self.stopping and not self.killed:          # it was still looking, and had begun with none
            self.step = {**self._as_step(end, [], {}), "state": "stopped", "say": "stopped"}
            return end
        if not s or self.exit not in (0, 1) and not self.stopping:
            return {**end, "broken": f"exit {self.exit}"}
        more, items = s.get("extras") or {}, [routine.keyed({"row": 1, "class": e["class"], "file": e["file"], "why": e["reason"]}) for e in s.get("not_perfect") or []]
        count = {k: more[x] for k, x in summary.EXPORTS.items() if more.get(x)}
        by = {}
        for i in items:
            if i.get("key") in ("why.again_most", "why.again_only_data"):      # (its words name the number of FAR, and the menu as the way on)
                end["more"] = True
                i.update(key="why.exported", why="")
            by.setdefault(i.get("key") or "class." + i["class"], []).append(i["file"])
        named = {k: {"key": k, "n": len(f), "files": f[:NAMES]} for k, f in by.items()}
        n = count.get("new_exports", 0)
        end.update(n=n, data=count.get("new_data", 0), same=max(0, s["overwritten"] - n), new=max(0, s["ok"] - s["overwritten"]),
                   stay=list(named.values()), cropped=max(0, s["errors"] - len(items)) if s.get("not_perfect_truncated") else 0)
        if not self.wrote:
            return self._question(end)
        self._landed(end, items, s, count)
        return end

    def _question(self, end):
        """How many, how large, where to, and is there room? What can't be counted for certain gets no yes."""
        some, rest = ([self.state.get(aside.norm(f)) for f in x] for x in (self.jxls, self.others))
        same = [x for x in rest if x and x[3]]
        if len(some) != end["n"] or None in some or None in rest or [len(same), len(rest) - len(same)] != [end["same"], end["new"]]:
            return {**end, "n": 0, "broken": "another number than the photos that were named"}
        ask = engine.Probe("words")                  # (the scripts know where that folder is)
        try:
            end.update(dated=sorted(x[0] for x in same)[:NAMES], size=sum(x[3][0] for x in some), need=sum(x[2][0] for x in (*some, *rest)), free=room(self.out), place=ask.ask(op="aside", folder=self.out)["folder"] if some else "")
        except (OSError, RuntimeError, ValueError) as e:
            return {**end, "n": 0, "broken": str(e)[:300]}
        finally:
            ask.close()
        end["fits"] = end["free"] >= end["need"]
        return {**end, "can": bool(some) and end["fits"] and not self.events}

    def _landed(self, end, items, s, count):
        """What became of the yes; and its step as Sync would keep it, for History."""
        mine, home = {aside.norm(f) for f in self.yes["jxls"]}, []
        for f in self.places:                        # <the dated folder>\\<its old way below the top of the disk>
            day = next((d for d in _up(f) if os.path.isfile(aside.long(os.path.join(d, paths.ASIDE_JOURNAL)))), "")
            end.update(day=end["day"] or day, place=end["place"] or os.path.dirname(day))
            home += [os.path.join(os.path.dirname(os.path.dirname(day)), os.path.relpath(f, day))] if day else []
        self.jxls = home
        end["also"] = [_photo(self.src, self.out, h) for h in home if aside.norm(h) not in mine]
        row = {"n": 1, "src": self.src, "state": "ok" if self.exit == 0 else "failed" if not self.stopping else "interrupted", "todo": s["ok"], "over": s["overwritten"], "same": s["skipped"], "corrupt": s.get("unreadable", 0), "err": s["errors"]}
        r = {**self._as_step(end, items, count), "rows": [row], "total": {c: row[c] for c in summary.COLUMNS}, "state": "stopped" if self.stopping else "ok" if self.exit == 0 else "partly"}
        self.step = {**r, "say": summary.say(r, 1)}

    def _as_step(self, end, items, count):
        return {"at": self.at, "spent": time.time() - self.at, "exit": self.exit, "log": end["log"], "ran": True, "of": self.mark[2], "folders": 1, "rows": [], "total": None, "items": items, "said": [], **count}


def _up(f):
    while os.path.dirname(f) != f:
        f = os.path.dirname(f)
        yield f


def _photo(source, out, jxl):
    """The JPEG of a JXL that nobody was shown."""
    at = os.path.join(source, os.path.splitext(os.path.relpath(jxl, out))[0])
    return next((at + e for e in JPEGS if os.path.lexists(at + e)), at)


PLACES = (Place("exported", lambda app, b: (app.renamed.end or {}).get("day", "") if (app.renamed.end or {}).get("of") == "exported" else ""),)
