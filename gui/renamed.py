"""A folder of photos got another name or place: the new one is written down in the masters.

Each master notes from which file it was made. After a folder was renamed or moved
that note names a path that is gone: Sync skips such a photo and counts it, Convert
leaves it out, and "Free up space" can't let it go. Each of the three has the same link,
and it does one thing: the encoder's own `--restamp-moved`, for those folders (engine.
renamed_cmd). A photo whose bytes are the ones its master names gets the note anew; one
whose bytes differ never does. No picture is made, none is moved or deleted, and no
file is renamed.

    sync     a preset whose last result counted such photos: the lines of that result.
             The preset's own words say where its masters lie, so the wizard starts it
    aside    the photos of a look that stay for this reason ("other_place"), and no others
    convert  the photos of a plan whose JXL names another place, and no others
    event    another press, done the same way: the folders of JXLs of an event get its new name
             (event_name.py says what that is; here it only has its turn)
    exported JPEGs that were exported again: which can be made anew, and the yes to it (exported.py)

What became of each comes as files that grow (the table is in the encoder, above
RESTAMP_KIND). What waits in the cloud is left alone: reading would download it. A folder whose file has no end was not gone through, and is named. While
this is at work nothing else writes: the lock of Sync is held. Then whatever counted
them looks again.
"""
import contextlib
import json
import os
import re
import subprocess
import sys
import threading
import time

from . import aside, engine, others, paths, programs, routine, stopping, summary, toolkit
from .calls import Call, Place, Problem

KIND, FORMAT = "jxl-photo restamp", 1                # of the encoder's answer (RESTAMP_KIND)
# What the page says of a photo; of its pages the first of these that one of them has. The encoder's
# words are the same, but no_jxl: the JXL that was counted is gone, so nothing can be told of it.
STATES = ("failed", "unread", "cloud", "other_bytes", "from_jxl", "no_record", "mended", "already")
KEEP = 300                                           # names of a list
WAIT = 60                                            # seconds the master in hand has after Stop
OLD = 2 * 86400                                      # seconds after which what a killed window left is swept


def takes(p):
    """Can the masters of this preset be mended? Only what is made of TIFFs has such a note."""
    return p.get("origin") == "tiff" and p.get("dest") == "jxl"


class Job:
    """One press. todo: [(command, folder it works in, environment, the files of its answer {file: folder of photos})]."""

    def __init__(self, of, n, todo, tell, name="", again=None):
        self.of, self.n, self.todo, self.tell, self.name, self.again = of, n, todo, tell, name, again
        self.dir = routine.new_folder(routine.runs_dir(), "renamed")
        self.at, self.done, self.sum, self.files = time.time(), 0, 0, {}        # files: {a file of an answer: [where it was read to, did it end]}
        self.photos, self.jxls, self.words, self.lost = {}, [], {}, []
        self.child, self.stop_, self.stopping, self.hand = None, None, False, threading.Lock()

    def run(self):
        for i, (cmd, cwd, env, files) in enumerate(self.todo):
            log = self.dir / f"screen_{i + 1}.log"
            with self.hand:
                if self.stopping:                    # (these were not begun)
                    self.lost += [src for *_, files in self.todo[i:] for src in files.values()]
                    break
                self.stop_ = stopping.Stop()
                out = open(log, "wb")      # noqa: SIM115
                self.child = engine.Child(cmd, env={**env, stopping.NAME: self.stop_.name}, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
            try:
                told = 0.0
                while True:
                    ended = self.child.p.poll() is not None      # asked before the reading: nothing is written after it
                    new = [self._read(f) for f in files]
                    if any(new) and time.monotonic() - told > 0.2:
                        told = time.monotonic()
                        self.tell()
                    if ended and not any(new):
                        break
                    if not any(new):
                        time.sleep(0.1)
            finally:
                with self.hand:
                    c, self.child = self.child, None
                    c.kill()
                    c.done()
                    self.stop_.close()
                    out.close()
            self.lost += [src for f, src in files.items() if not self.files.get(f, [0, False])[1]]

    def _read(self, file):
        """The lines that came since. One that is not whole yet waits for its end."""
        at = self.files.setdefault(file, [0, False])
        try:
            with open(file, "rb") as f:
                f.seek(at[0])
                new = f.read()
        except OSError:                                  # not begun yet
            return False
        new = new[:new.rfind(b"\n") + 1]
        at[0] += len(new)
        for line in new.splitlines():
            d = json.loads(line)
            if "kind" in d:
                if d["kind"] != KIND or d["format"] != FORMAT:
                    raise ValueError("another answer than the one that was asked for")
                self.sum += d["jxls"]
            elif "over" in d:
                at[1] = True
            else:
                self._heard(d)
        return bool(new)

    def _heard(self, d):
        state = d["state"]
        if state == "no_jxl":
            if self.of == "sync":
                return                                   # a photo that waits for its JXL
            state = "unread"
        else:
            self.done += 1
        state = state if state in STATES else "unread"
        if state in ("mended", "failed"):
            self.jxls.append(d["jxl"])                   # (one that failed may have been written all the same, before its drive went)
        k = os.path.normcase(d["photo"])
        had = self.photos.get(k)
        if had is None or STATES.index(state) < STATES.index(had[1]):
            self.photos[k] = d["photo"], state
        if state == "failed" and d.get("reason"):
            self.words[k] = str(d["reason"])[:300]

    def stop(self):
        """The master in hand is finished, and no other begins."""
        with self.hand:
            if self.stopping:
                return
            self.stopping = True
            if self.child:
                self.stop_.set()
                t = threading.Timer(WAIT, self.child.kill)
                t.daemon = True
                t.start()

    def result(self):
        by = {s: [f for f, x in self.photos.values() if x == s] for s in STATES}
        if self.of != "sync" and not self.lost:          # each photo of the list has an answer, or the page says that it has none
            missing = self.n - len(self.photos)
        else:
            missing = 0
        return {"of": self.of, "name": self.name, "at": self.at, "n": {s: len(l) for s, l in by.items() if l}, "stopped": self.stopping, "missing": max(0, missing),
                "names": {s: sorted(l)[:KEEP] for s, l in by.items() if l and s not in ("mended", "already")},
                "lost": list(dict.fromkeys(self.lost)), "words": next(iter(self.words.values()), ""), "log": str(self.dir / "screen_1.log")}


class Renamed:
    def __init__(self, app):
        self.app, self.lock = app, threading.RLock()
        self.job = self.end = self.thread = None
        self.holds = False                               # has this window the lock of Sync for it, also in the moment before it begins (today.py: held)?
        self.plan, self.last, self.closed = None, 0, False       # plan: (its number, [(photo, the folder of its JXL)]), of Convert's last plan

    @property
    def busy(self):
        return self.job is not None

    @property
    def writes(self):
        """Would closing the window cut something? Not a question of exported.py: it only reads."""
        j = self.job
        return bool(j) and not (j.of == "exported" and not j.yes)

    @property
    def word(self):
        """What is said to whoever wants to begin something else meanwhile."""
        return {"event": "rn.on_event", "exported": "rn.on_exported"}.get(self.job and self.job.of, "rn.on")

    # -- what the pages offer

    def of_plan(self, pairs):
        """For Convert's page: these photos of its plan have a JXL that names another place."""
        with self.lock:
            self.last += 1
            self.plan = (self.last, list(pairs)) if pairs else None
            return {"id": self.last, "n": len(pairs)} if pairs else None

    # -- the press

    def start(self, b):
        """b: what the page showed. Whatever is another by now is refused, and nothing begins."""
        make = {"sync": self._sync, "aside": self._aside, "convert": self._convert, "event": lambda b, id_: self.app.events.press(b, self.tell), "exported": lambda b, id_: self.app.exported.press(b, self.tell)}.get(b.get("of"))
        if not make:
            raise ValueError("of")
        with self.lock:
            if self.busy or self.closed:
                raise Problem(self.word, status=409)
            self.holds = True
            try:
                lock = self._alone()
            except BaseException:
                self.holds = False
                raise
            try:
                home = paths.renamed_dir()
                home.mkdir(parents=True, exist_ok=True)
                _sweep(home)
                self.job, self.end = make(b, f"{time.time_ns() // 1000}"), None
            except OSError as e:
                raise Problem("rn.no_notes", str(e)[:200]) from None
            finally:
                if not self.job:
                    lock.free()
                    self.holds = False
            self.thread = threading.Thread(target=self._run, args=(self.job, lock), daemon=True, name="renamed")
            try:
                self.thread.start()
            except RuntimeError as e:                    # no room for one more: nothing has begun
                job, self.job, self.thread, self.holds = self.job, None, None, False
                lock.free()
                if job.of == "event":
                    self.app.events.not_begun(job)
                raise Problem("err.internal", str(e)[:200]) from None
        self.tell()

    def _alone(self):
        """Nothing else is at it, here, in another window or at a prompt."""
        app, t, lock = self.app, self.app.today, routine.Lock()
        if app.run and app.run.busy:
            raise Problem("err.run_on")
        if t.busy or t.quick.on or t.closed:
            raise Problem("err.look_on")
        if app.aside.busy:
            raise Problem("aside.on")
        if app.in_order.busy:
            raise Problem("ord.on", status=409)
        if programs.busy():
            raise Problem("prog.busy", status=409)
        try:
            if not lock.take():
                raise Problem("aside.other_on")
        except OSError:
            raise Problem("today.no_notes") from None
        for _ in range(4):                               # one that just ended is still listed for an instant
            o = t.folder and others.running(t.folder, [p["name"] for p in t.presets], list(t.sums))
            if not o:
                return lock
            time.sleep(0.3)
        lock.free()
        raise Problem("aside.others" if o["what"] != "TAG" else "aside.tag", o["what"])

    def _preset(self, p, run, id_, k, only):
        """The command that mends these lines of a preset, as Job wants it."""
        t = self.app.today
        why = toolkit.mends(t.folder)
        if why:
            raise Problem(why)
        why = routine.ready_folders(t.folder, p["name"], p, False)
        if why:
            raise Problem(why["key"], str(why["what"]))
        run = sorted(run)
        out = paths.renamed_dir() / f"answer-{id_}-{k}.jsonl"
        rows = engine.rows_file(routine.new_folder(routine.runs_dir(), "renamed_rows"), p, run) if p.get("list") else None
        cmd = engine.renamed_cmd(out, only, t.folder, p["name"], rows)
        files = {str(out)[:-len(".jsonl")] + f".{n}.jsonl": p["rows"][n - 1]["src"] for n in (run if p.get("list") else [1])}
        return cmd, t.folder, routine.run_env(t.folder, aside.logs_of(t.folder)), files

    def _sync(self, b, id_):
        t = self.app.today
        t.read()                                         # (somebody may have changed the preset or its list since the look: the wizard goes by what is there now)
        p, r = t.by_name(str(b.get("name"))), t.results.get(str(b.get("name"))) or {}
        if not p or not takes(p) or t.why(p) or t.asks(p) or not r.get("skip_moved") or [r.get("skip_moved"), r.get("at")] != [b.get("n"), b.get("at")] or r.get("of") not in ("", t.fingerprint(p)):
            raise Problem("rn.changed")
        keys, off = t.keys_of(p), t.off_keys(p)              # (a line that was switched off since is left alone)
        run = [n for n in summary.numbers(r, len(p["rows"])) if n <= len(keys) and keys[n - 1] not in off]
        if not run:
            raise Problem("rn.changed")
        return Job("sync", r["skip_moved"], [self._preset(p, run, id_, 0, None)], self.tell, p["name"], again=lambda: t.start([p["name"]]))

    def _aside(self, b, id_):
        a, t = self.app.aside, self.app.today
        look = a.look
        if not look or type(b.get("id")) is not int or look.id != b["id"]:
            raise Problem("rn.changed")
        a.read_again()
        photos = in_other_place(look)
        if not photos or not a.stands(look):
            raise Problem("rn.changed")
        only, todo = _write_list(id_, 0, photos), []
        for k, x in enumerate(look.asked):
            p = t.by_name(x["name"])
            run = [n for r in x["of"] if not r["why"] and any(_below(f, r["src"]) for f in photos) for n in r["lines"]] if x["kind"] == "tiff" else []
            if run:
                todo.append(self._preset(p, run, id_, k, only))
        if not todo:
            raise Problem("rn.changed")
        of = [{"name": x["name"], "sum": x["sum"], "rows": x["rows"]} for x in look.asked]
        return Job("aside", len(photos), todo, self.tell, again=lambda: a.start_look(of))

    def _convert(self, b, id_):
        if not self.plan or type(b.get("id")) is not int or self.plan[0] != b["id"]:
            raise Problem("rn.changed")
        by = {}
        for photo, folder in self.plan[1]:
            by.setdefault((os.path.dirname(photo), folder), []).append(photo)
        only, todo = _write_list(id_, 0, [f for f, _ in self.plan[1]]), []
        env = paths.toolkit_env(paths.logs_dir(), toolkit.own())
        for k, (src, out) in enumerate(by):
            if not os.path.isdir(src) or not os.path.isdir(out):
                raise Problem("rn.changed")
            f = paths.renamed_dir() / f"answer-{id_}-{k}.jsonl"
            todo.append((engine.renamed_cmd(f, only, src=src, dst=out), None, env, {str(f): src}))
        return Job("convert", len(self.plan[1]), todo, self.tell)

    # -- the thread

    def _run(self, job, lock):
        why = ""
        try:
            job.run()
        except Exception as e:                           # noqa: BLE001 (whatever it is, the page hears of it)
            print(f"renamed: {type(e).__name__}: {e}", file=sys.stderr)
            why = f"{type(e).__name__}: {e}"[:300]
        end, follows = {"of": job.of, "name": job.name, "at": time.time(), "n": {}, "stopped": False, "missing": 0, "names": {}, "lost": [], "words": "", "log": "", "broken": why or "?"}, True
        try:                                             # whatever goes wrong here, the window does not stay busy, and a look says how it is
            told = job.result()
            end = {**(told or end), **({"broken": why} if why else {})}
            for *_, files in job.todo:
                for f in files:
                    with contextlib.suppress(OSError):
                        os.unlink(f)
            self._forget(job.jxls)
            follows = self.app.events.over(job, end) if job.of == "event" else self.app.exported.over(job, end) if job.of == "exported" else end["n"].get("mended")
            end = end if told else None
        except Exception as e:                           # noqa: BLE001
            print(f"renamed: {type(e).__name__}: {e}", file=sys.stderr)
        finally:
            lock.free()
            with self.lock:                              # (what came of an event stands in Sync, where it was asked)
                self.job, self.end, self.plan, self.holds = None, None if job.of == "event" else end, None, False
        self.tell()
        self.app.renamed_over()
        if job.again and follows and not self.closed and not self.app.closing:
            try:                                         # what counted them counts anew
                job.again()
                self.app.today.tell()                    # (at once: until then the page has the old numbers)
            except (Problem, engine.Refused, ValueError) as e:
                print(f"renamed: no look after it: {e}", file=sys.stderr)

    def _forget(self, jxls):
        """A master with a new note can have the size and the date it had: what is known by these is known no more."""
        from . import convert
        convert.forget(jxls)
        self.app.notify({"t": "compared"})               # (Convert's page asks for its plan anew)

    def stop(self):
        j = self.job
        if j:
            j.stop()
            self.tell()

    def close(self):
        """The window goes: the master in hand is finished."""
        self.closed = True
        j, t = self.job, self.thread
        if j:
            j.stop()
            t.join(WAIT + 30)

    # -- for the page

    def public(self):
        j = self.job
        return {"job": {"of": j.of, "name": j.name, "done": j.done, "sum": j.sum, "n": j.n, "stopping": j.stopping, "x": min(1.0, j.done / j.sum) if j.sum else 0.0, **(j.public() if j.of in ("event", "exported") else {})} if j else None,
                "end": self.end and {k: v for k, v in self.end.items() if k != "log"}}

    def tell(self):
        try:
            self.app.notify({"t": "renamed", **self.public()})
        except Exception as e:                           # noqa: BLE001 (an error on the way there never touches what is running)
            print(f"renamed: {type(e).__name__}: {e}", file=sys.stderr)


def in_other_place(look):
    """The TIFFs of a look of "Free up space" that stay because their JXL names another place."""
    return [p["src"] for p in look.stay if p["why"] == "other_place" and p["kind"] == "tiff"]


def _below(f, folder):
    return aside.norm(f).startswith(aside.norm(folder).rstrip("\\") + "\\")


def _write_list(id_, k, photos):
    f = paths.renamed_dir() / f"only-{id_}-{k}.json"
    aside.write(f, [os.path.abspath(p) for p in photos])
    return f


def _sweep(home):
    for f in home.iterdir():
        if re.fullmatch(r"(answer|only)-\d+-\d+(\.\d+)?\.(jsonl?|new)", f.name) and time.time() - f.stat().st_mtime > OLD:
            with contextlib.suppress(OSError):
                f.unlink()


def call_renamed(app, b):
    r, do = app.renamed, b.get("do")
    if do == "write":
        r.start(b)
    elif do == "stop":
        r.stop()
    elif do == "seen":
        r.end = None
    return r.public()


CALLS = (Call("renamed", call_renamed, beside=("stop", "seen")),)
PLACES = (Place("renamed", lambda app, b: (app.renamed.end or {}).get("log", ""), "log"),)
