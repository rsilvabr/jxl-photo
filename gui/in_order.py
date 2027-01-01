"""The press of "Care of the archive": finished JXLs are put in order (care.py says which).

**Nothing is decided here.** The two scripts share the work (engine.order_cmd): each gets a list that
says of every file its size, its date and the mends that are ticked, does that and nothing else, proves each new copy
before it takes the old one's place, and passes over a file that is another by now. For every file there is one
answer (the tables: jxl_photo_common.py, above ORDER_LIST_KIND). What this module answers for:

    alone       under the lock of Sync, as renamed.py; not beside a conversion, nor a run of the scripts
                by the menu or a .bat in or beside the folder
    the list    of the look of this sitting that the page showed, with the numbers it showed
    Stop, Close the files in hand are finished, however long one of them takes; no other begins
    the folder  of each press (paths.in_order_dir): press.json, what was asked, written before anything begins;
                answer-*.jsonl, what became of each file, by the scripts themselves; end.json, how it ended. It is the
                kept list, opened again from History. One without end.json belongs to a window that
                was killed: the next one that has the lock ends it, and History has it as cut

A file without an answer is said to be "not reached": it is whole, the old one or the new one, and has to be looked at again.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

from . import care, engine, others, paths, routine, safe, stopping, toolkit
from .aside import write
from .calls import Call, Place, Problem

KIND, FORMAT = "jxl-photo order list", 1             # of the scripts' list (ORDER_LIST_KIND) and of their answer
ANSWER = "jxl-photo order answer"
WAIT = 1800                                          # seconds the files in hand have after Stop: a scan of some GB is read four times
KEPT, SHOWN = 100, 2000                              # presses whose list is kept; names in one answer to the page
NAME = re.compile(r"[0-9]{8}_[0-9]{6}_[0-9]+_[0-9]{3,}_press")

# Why a file stayed, by the scripts' words (care.why.* in web/strings/in_order.json). In AGAIN it is something that passes, or that
# somebody can change: the finding stays, and the next press takes the file again.
AGAIN = ("open", "read_only", "full", "lines", "no_tool", "setting", "cloud", "tool", "memory")
WHY = (*AGAIN, "changed", "gone", "marks", "broken", "another", "damaged", "exif", "several", "no_exif", "signed", "hides", "lossy", "small", "packed", "not_packed", "aside", "proof", "differs", "old_djxl", "untold")
# Beside something that was done they say nothing anybody has to know: there was nothing to do.
QUIET = ("lossy", "small", "packed", "not_packed", "no_exif")
WROTE = ("camera", "jpeg", "picture")
GROUPS = (*(f"did.{m}" for m in WROTE), "original", "other_jpeg", *(f"part.{w}" for w in WHY), *(f"stay.{w}" for w in WHY), "unreached", "right")


def became(d):
    """([its groups], may it be tried again?) by the scripts' answer about a file, None when there is none."""
    if not d:
        return ["unreached"], False
    state, why = d["state"], d.get("reason") or ""
    why = "changed" if state == "elsewhere" else why if why in WHY or not why else "untold"
    if state == "done":
        out = [f"did.{m}" for m in WROTE if m in d["did"]] or ["stay.untold"]
        if "jpeg" in d["did"]:
            out.append("original" if d.get("original") is True else "other_jpeg")
        return out + ([f"part.{why}"] if why and why not in QUIET else []), why in AGAIN
    if state == "right":
        return ["right"], False
    if state not in ("left", "unknown", "elsewhere"):       # a word of a later version
        return ["stay.untold"], False
    return [f"stay.{why or 'untold'}"], why in AGAIN


def answers(folder):
    """{normcase(path): the answer about it} of a press, as far as they are whole."""
    out = {}
    for kind in engine.IN_ORDER:
        with contextlib.suppress(FileNotFoundError), open(os.path.join(folder, f"answer-{kind}.jsonl"), "rb") as f:
            for line in f:
                if not line.endswith(b"\n"):
                    break
                d = json.loads(line)
                if "path" in d:
                    out[os.path.normcase(d["path"])] = d
    return out


def kept(id_):
    """(what is said of a press, {group: [paths]}). A Problem when its list is not there any more."""
    d = os.path.join(paths.in_order_dir(), id_) if isinstance(id_, str) and NAME.fullmatch(id_) else ""
    try:
        with open(os.path.join(d, "press.json"), encoding="utf-8") as f:
            p = json.load(f)
        got = answers(d)
    except (OSError, ValueError):
        raise Problem("ord.kept_gone") from None
    end, by = paths.read_json(os.path.join(d, "end.json")), {g: [] for g in GROUPS}
    for f in p["files"]:
        for g in became(got.get(os.path.normcase(f)))[0]:
            by[g].append(f)
    wrote = {f for m in WROTE for f in by[f"did.{m}"]}
    return {"id": id_, "folder": p["folder"], "at": p["at"], "files": len(p["files"]), "ticks": p["ticks"], "wrote": len(wrote), "right": len(by["right"]),
            "stayed": len(p["files"]) - len(wrote) - len(by["right"]) - len(by["unreached"]), "n": {g: len(l) for g, l in by.items() if l},
            "stopped": bool(end.get("stopped")), "cut": bool(end.get("cut")), "broken": str(end.get("broken") or ""), "spent": end.get("spent") or 0.0, "log": bool(_log(d))}, by


def _log(d):
    """What the script said that has said the most beside its steps; "" for none."""
    logs = [f for f in (os.path.join(d, f"said-{k}.log") for k in engine.IN_ORDER) if os.path.isfile(f)]
    return max(logs, key=os.path.getsize, default="")


class Press:
    """One press. some: [row of the look]."""

    def __init__(self, care_, look, ticks, some, tell):
        self.care, self.look, self.ticks, self.tell, self.n = care_, look, ticks, tell, len(some)
        self.dir = routine.new_folder(paths.in_order_dir(), "press")
        self.at, self.began, self.done, self.left = time.time(), time.monotonic(), 0, None
        self.child, self.stop_, self.stopping, self.killed, self.hand = None, None, False, False, threading.Lock()
        self.kinds = []
        try:
            for kind in engine.IN_ORDER:
                files = [{"path": r["path"], "size": r["size"], "date": r["date"], "may": ticks} for r in some if (r["packed"] is not False) == (kind == "packed")]
                if files:
                    self.kinds.append(kind)
                    write(self.dir / f"list-{kind}.json", {"kind": KIND, "format": FORMAT, "files": files})
            write(self.dir / "press.json", {"folder": look.folder, "at": self.at, "ticks": ticks, "files": [r["path"] for r in some]})
        except BaseException:
            shutil.rmtree(self.dir, ignore_errors=True)
            raise

    @property
    def id(self):
        return self.dir.name

    def run(self):
        """What kept it from getting to its end, in words; "" for nothing."""
        why = []
        for kind in self.kinds:
            words, env = self.dir / f"said-{kind}.log", paths.toolkit_env(paths.logs_dir(), toolkit.own())
            with open(words, "wb") as said:
                with self.hand:
                    if self.stopping:
                        break
                    self.over, self.stop_ = False, stopping.Stop()
                    self.child = engine.Child(engine.order_cmd(kind, self.look.folder, str(self.dir), self.care.lanes()), low=True, env={**env, stopping.NAME: self.stop_.name},
                                              stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT)
                try:
                    care.follow(self.child, self.dir / f"answer-{kind}.jsonl", self._heard, self.tell)
                finally:
                    with self.hand:
                        c, self.child = self.child, None
                        c.kill()
                        c.done()
                        self.stop_.close()
            if not self.over and not self.stopping:
                why.append(care.said_last(words) or f"exit code {c.p.wait(5)}")
        return "\n".join(why)

    def _heard(self, d):
        if "kind" in d:
            if d["kind"] != ANSWER or d["format"] != FORMAT:
                raise ValueError("another answer than the one that was asked for")
        elif "over" in d:
            self.over = True
        else:
            self.done += 1
            spent = time.monotonic() - self.began
            self.left = spent / self.done * (self.n - self.done) if self.done >= 5 and spent > 3 else None

    def stop(self, now=False):
        """The files in hand are finished, and no other begins. now: ended at once; each file is whole all the same."""
        with self.hand:
            first, self.stopping = not self.stopping, True
            if self.child and now:
                self.killed = True
                self.child.kill()
            elif self.child and first:
                self.stop_.set()
                t = threading.Timer(WAIT, self.child.kill)
                t.daemon = True
                t.start()

    def public(self):
        return {"folder": self.look.folder, "done": self.done, "n": self.n, "left": self.left, "stopping": self.stopping, "x": min(1.0, self.done / self.n)}


class InOrder:
    def __init__(self, app):
        self.app, self.lock = app, threading.RLock()
        self.job = self.end = self.thread = None
        self.holds, self.closed = False, False           # holds: this window has the lock of Sync for it, also in the moment before it begins (today.py: held)

    @property
    def busy(self):
        return self.job is not None

    def start(self, b):
        """b: the sum of what the page showed (its folder, ticks and files, each with its size and date), and how many files it said. Whatever is another by now is refused, and nothing begins."""
        c = self.app.care
        with self.lock:
            if self.busy or self.closed:
                raise Problem("ord.on", status=409)
            if c.busy:
                raise Problem("care.on", status=409)
            now, look = c.order(), c.look_of()
            if not now or not now["n"] or [now["id"], now["n"]] != [b.get("id"), b.get("n")]:
                raise Problem("ord.changed", status=409)
            if not os.path.isdir(look.folder):
                raise Problem("care.away", look.folder)
            if "picture" in now["ticks"]:
                safe.heard(self.app)                     # (set to "off" since, the script would take them out)
                c.can = c.pictures()
                if c.can != "on":
                    raise Problem("ord.changed", status=409)
            self.holds = True
            lock = None
            try:
                lock = self._alone(look.folder)
                ticks, some = look.order(c.mends())      # what is pressed is this and nothing else, so this is what has to be what was asked: another page may have ticked something meanwhile
                if c.told(look, ticks, some)["id"] != b["id"]:
                    raise Problem("ord.changed", status=409)
                self.job, self.end = Press(c, look, [m for m in care.MENDS if m in ticks], [r for r, _ in some], self.tell), None
            except OSError as e:
                raise Problem("today.no_notes", str(e)[:200]) from None
            finally:
                if not self.job:
                    if lock:
                        lock.free()
                    self.holds = False
            self.thread = threading.Thread(target=self._run, args=(self.job, lock), daemon=True, name="in order")
            self.thread.start()
        self.tell()

    def _alone(self, folder):
        """Nothing else is at it, here, in another window or at a prompt."""
        if self.app.renamed.busy:
            raise Problem("rn.on", status=409)
        lock = self.app.renamed._alone()
        try:
            if others.scripts_around(folder):
                raise Problem("aside.others")
        except BaseException:
            lock.free()
            raise
        return lock

    # -- the thread

    def _run(self, job, lock):
        why = ""
        self.app.compare.paused = True                   # the computer is wanted for the photos
        try:
            why = job.run()
        except Exception as e:                           # noqa: BLE001 (whatever it is, the page hears of it)
            print(f"in order: {type(e).__name__}: {e}", file=sys.stderr)
            why = f"{type(e).__name__}: {e}"[:300]
        end = None
        try:
            end = self._ended(job.dir, {"stopped": job.stopping, "broken": why, "spent": time.monotonic() - job.began})
            self._forget(job, end)
        except Exception as e:                           # noqa: BLE001 (its answers stay where they are)
            print(f"in order: {type(e).__name__}: {e}", file=sys.stderr)
        self.app.compare.paused = False
        lock.free()
        with self.lock:
            self.job, self.end, self.holds = None, end or {"broken": why or "?", "n": {}, "files": job.n, "wrote": 0, "stayed": 0, "right": 0, "folder": job.look.folder, "id": job.id, "at": job.at, "ticks": job.ticks}, False
        self.tell()
        self.app.in_order_over()

    def _ended(self, folder, how):
        """How it ended is written down, and History hears of it. The kept list of it."""
        with contextlib.suppress(OSError):               # (else the next window ends it once more, as one that was cut)
            write(folder / "end.json", how)
        for f in folder.glob("list-*.json"):
            with contextlib.suppress(OSError):
                f.unlink()
        x = kept(folder.name)[0]
        x.update({k: how.get(k) or x[k] for k in ("stopped", "broken", "spent")})
        self.app.in_history(x)
        old = sorted(d for d in paths.in_order_dir().iterdir() if NAME.fullmatch(d.name) and (d / "end.json").exists())[:-KEPT]
        for d in old:
            shutil.rmtree(d, ignore_errors=True)
        return x

    def _forget(self, job, end):
        """What is known of these files by their size and date holds no more: a mend can leave both as they were."""
        from . import convert
        got, was = answers(job.dir), {}
        with open(job.dir / "press.json", encoding="utf-8") as f:
            files = json.load(f)["files"]
        for f in files:
            d = got.get(os.path.normcase(f))
            was[os.path.normcase(f)] = (d, became(d)[1])
        convert.forget([d["path"] for d, _ in was.values() if d and d["did"]] + [f for f in files if not was[os.path.normcase(f)][0]])
        self.app.notify({"t": "compared"})               # (Convert's page asks for its plan anew)
        self.app.care.pressed(job.look, was, {"id": job.id, "at": job.at, "n": end["wrote"], "left": end["n"].get("unreached", 0)})

    def cuts(self):
        """A press whose window went away in the middle: what became of each file stands in its answers."""
        try:
            open_ = [d for d in paths.in_order_dir().iterdir() if NAME.fullmatch(d.name) and not (d / "end.json").exists()]
        except OSError:
            return
        if not open_:
            return
        lock = routine.Lock()
        with self.lock:
            try:
                if self.busy or self.holds or not lock.take(2):              # somebody is at it (another look around holds it for an instant)
                    return
                for d in open_:
                    if not (d / "press.json").exists():  # it never began
                        shutil.rmtree(d, ignore_errors=True)
                        continue
                    last = max((f.stat().st_mtime for f in d.glob("answer-*.jsonl")), default=0)
                    with contextlib.suppress(OSError, ValueError, KeyError, Problem):
                        at = paths.read_json(d / "press.json")["at"]
                        self._ended(d, {"cut": True, "spent": max(0.0, last - at)})
            except OSError:
                return
            finally:
                lock.free()

    def stop(self, now=False):
        j = self.job
        if j:
            j.stop(now)
            self.tell()

    def close(self):
        """The window goes: the files in hand are finished."""
        self.closed = True
        j, t = self.job, self.thread
        if j:
            j.stop()
            t.join(WAIT + 30)

    # -- for the page

    def public(self):
        j = self.job
        return {"job": j.public() if j else None, "end": self.end}

    def tell(self):
        try:
            self.app.in_order_event({"t": "in_order", **self.public()})
        except Exception as e:                           # noqa: BLE001 (an error on the way there never touches what is running)
            print(f"in order: {type(e).__name__}: {e}", file=sys.stderr)


def call_in_order(app, b):
    o, do = app.in_order, b.get("do")
    if do in ("stop", "stop_now"):
        o.stop(do == "stop_now")
    elif do == "seen":
        o.end = None
    elif do == "kept":                                   # from History, or from the page of Care
        return {"end": kept(b.get("id"))[0]}
    elif do == "names":
        x, by = kept(b.get("id"))
        files, here = by.get(b.get("group")) or [], care.key(x["folder"]).rstrip(os.sep) + os.sep
        return {"names": [os.path.relpath(f, x["folder"]) if os.path.normcase(f).startswith(here) else f for f in files[:SHOWN]], "n": len(files)}
    return o.public()


def _name(app, b):
    files, n = kept(b.get("id"))[1].get(b.get("group")) or [], b.get("n")
    return care.markable(files[n]) if type(n) is int and 0 <= n < min(len(files), SHOWN) else ""


def _said(app, b):
    return _log(os.path.join(paths.in_order_dir(), kept(b.get("id"))[0]["id"]))


CALLS = (Call("in_order", call_in_order),)               # (none of these begins anything: that is care's "press", behind every rule above)
PLACES = (Place("in_order", _name, "mark"), Place("in_order_log", _said, "log"))
