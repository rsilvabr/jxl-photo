"""The quick look of Sync, the window's side: it starts the child that looks
(quick.py), keeps its answer, and says how long each line of it still holds.

By names and dates only: "seems new", "seems exported again". It is kept apart:
never in the counts, the gate, the bar or the History, and it never gives a
tick. A later look or run of a line, or another setting, ends what it said of
that line, and the page says so: never "nothing new" for what holds no more.
"""
import json
import os
import subprocess
import threading
import time

from . import engine, others, paths, routine, toolkit, whose
from .calls import Call, Problem


UNREAD = {*routine.LIST, "today.why.unread"}         # its folders are not known; other reasons: only for jxl-photo's own menu


def file():
    return paths.data_dir() / "quick.json"


class Cannot(Exception):
    def __init__(self, key, what=""):
        super().__init__(key)
        self.word = {"key": key, "what": str(what)[:300]}


class Quick:
    """today: whose folder, presets and steps these are (today.py)."""

    def __init__(self, today):
        self.today = today
        self.on = self.stopped = False
        self.wrote = []
        self.folder, self.answer, self.error = "", None, None
        self.phase, self.news, self.child, self.thread, self.told = "", {}, None, None, 0.0

    def use(self, folder):
        """Another jxl-photo folder: its last answer, if there is one."""
        self.stop()
        self.folder, self.error = folder, None
        a = paths.read_json(file()).get(os.path.normcase(toolkit.known_as(folder))) if folder else None
        self.answer = a if _is_answer(a) else None

    # -- to begin and to end

    def start(self):
        t = self.today
        with t.lock:
            if self.on or t.busy or t.closed:
                raise engine.Refused("today.busy")
            if not t.folder or toolkit.release(t.folder)[1] or toolkit.config_problem(t.folder):
                raise engine.Refused("today.nothing_to_look")
            self.on, self.stopped, self.error, self.phase, self.news = True, False, None, "begin", {}
            t.anew()
            self.thread = threading.Thread(target=self._run, args=(t.folder,), daemon=True, name="quick look")
        self.thread.start()

    def stop(self):
        self.stopped = True
        c = self.child
        if c:
            c.kill()                                 # it only reads

    def close(self):
        self.stop()
        if self.thread:
            self.thread.join(10)

    def _run(self, folder):
        lock, error, a = routine.Lock(), None, None
        try:
            try:
                if not lock.take():
                    raise Cannot("today.other_on")
            except OSError:
                raise Cannot("today.no_notes")
            a = self._look(folder)
        except Cannot as e:
            error = e.word
        except Exception as e:
            error = Cannot("qk.broken", f"{type(e).__name__}: {e}").word
        finally:
            if self.child:
                self.child.kill()
            self.child = None
            lock.free()
            if self.folder == folder:                # the last whole answer stays when this one came to nothing
                self.error = Cannot("qk.stopped").word if self.stopped else error
                if a and not self.stopped:
                    self.answer = a
                    paths.update_json(file(), lambda d: {**d, os.path.normcase(toolkit.known_as(folder)): a})
            self.on, self.phase = False, ""
            self._tell()
            if self.folder == folder:                # (also one that came to nothing: what was asked before it still is)
                self.today.looked(None)

    # -- the look

    def _look(self, folder):
        t, t0 = self.today, time.monotonic()
        self._nobody_else(folder)
        old, idle = self._programs(folder)
        if idle is None:
            return None
        t.read()
        if t.error:
            raise Cannot("qk.broken", t.error)
        t.settle(routine=True, sure=self.wrote)      # (the lock is held, and nobody else is at it)
        can = [p for p in t.order() if p["name"] not in idle]
        names, at = [p["name"] for p in can if not p["why"]], time.time()
        r = self._ask(folder, names) if names and not self.stopped else {}
        self._whose((r.get("presets") or {}))
        said = {**(r.get("presets") or {}), **{n: {"idle": True} for n in idle},
                **{p["name"]: {"why": p["why"]} for p in can if p["why"] and set(p["why"]) <= UNREAD}}
        return {"at": at, "spent": time.monotonic() - t0, "presets": said, "of": {n: t.made_with(n) for n in names},
                "old": {n: {**v, "at": ((t.by_name(n) or {}).get("list") or {}).get("at")} for n, v in old.items()},
                **{k: r.get(k) for k in ("lone", "lones", "quiet", "bad", "bads", "folders", "photos")}}

    def _whose(self, said):
        """"Seems exported again" can be somebody's JXL just as well, when it is a
        routine that was made here: then its step does not start (whose.py)."""
        t = self.today
        for n, x in said.items():
            p = t.by_name(n)
            if p and p.get("made") and not self.stopped and any(y.get("again") for y in (x.get("lines") or {}).values()):
                theirs = whose.theirs(p)
                if theirs:
                    t.note_theirs(n, theirs)
            if p and p.get("made") and not self.stopped and any(y.get("new") for y in (x.get("lines") or {}).values()):
                t.note_theirs(n, t.look_made(p), "too")

    def _nobody_else(self, folder):
        t = self.today
        for n in range(4):                           # one that just ended is still listed for an instant
            o = others.running(folder, [p["name"] for p in t.presets], list(t.sums))
            if not o:
                return
            time.sleep(0.5)
        raise Cannot("over.tag" if o["what"] == "TAG" else "qk.others", o["what"])

    def _programs(self, folder):
        """The user's own programs that write lists run first, as before the
        complete look. ({preset: why its list is an old one}, [presets with no
        photo for them]); (.., None) when it was stopped."""
        t, old, idle, self.wrote = self.today, {}, [], []        # wrote: whose list is whole, because its program has just come to its end
        env = dict(paths.toolkit_env(paths.logs_dir(), folder), PYTHONUTF8="1")
        for s in toolkit.steps(folder)[0]:
            f, p = s["first"], t.by_name(s["preset"])
            if self.stopped:
                return old, None
            if not f or not p or t.why(p):
                continue
            if toolkit.first_ready(folder, f["program"], f["word"])[1]:
                old[s["preset"]] = {"why": "asks", "a": f["program"]}
                continue
            self._now("first", a=f["program"])
            d = routine.new_folder(routine.looks_dir(), f"first_{f['word']}")
            late, env["JXLPHOTO_LOG_DIR"] = [], str(d)
            try:
                c = self.child = engine.Child(engine.first_cmd(folder, f["program"], f["word"]), env=env, cwd=folder, stdin=subprocess.DEVNULL,
                                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                if self.stopped:                     # pressed in the instant before
                    c.kill()
                timer = threading.Timer(routine.FIRST_LIMIT, lambda c=c: (late.append(1), c.kill()))
                timer.daemon = True
                timer.start()
                code = routine.read_out(c, d / "screen.log", lambda line: None)
                timer.cancel()
            except (OSError, engine.Refused):
                code = None
            self.child = None
            if not late and code in (0, f["nothing"]):
                self.wrote.append(s["preset"])
            if code == f["nothing"] and not late:
                idle.append(s["preset"])
            elif code or code is None or late:
                old[s["preset"]] = {"why": "failed", "a": f["program"]}
        routine.prune(routine.looks_dir(), routine.KEEP_LOOKS)
        return old, idle if not self.stopped else None

    def _ask(self, folder, names):
        self._now("list")
        c = self.child = engine.Child(paths.child_command("quick") + [folder, *names], env=paths.toolkit_env(paths.logs_dir(), folder), stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        if self.stopped:
            c.kill()
        last = {}
        for line in c.p.stdout:
            try:
                last = json.loads(line)
            except ValueError:                       # cut in the middle
                break
            if "at" in last:
                self._now(last.pop("at"), **last)
        c.p.wait(60)
        if "result" not in last and not self.stopped:
            raise Cannot("qk.broken", last.get("error") or f"exit {c.p.returncode}")
        return last.get("result") or {}

    def _now(self, phase, **news):
        always, self.phase, self.news = phase != self.phase, phase, news
        if always or time.monotonic() - self.told > 0.5:
            self._tell()

    def _tell(self):
        self.told = time.monotonic()
        self.today.tell()

    # -- what it is worth now

    def line(self, name, key, made, known, last, ran, before):
        """(what it said of this line, None), or (None, why that holds no more).
        made: with which settings, now; known: the last that was heard of the line
        from a complete look or a run; last: the result of its preset, if that
        was one; ran, before: when a run last touched it, or
        a line it reads from. (None, None): the preset was not looked at so."""
        a, x = self.answer, known or {}
        said = ((a or {}).get("presets", {}).get(name) or {}).get("lines")
        if said is None:
            return None, None
        at, z = a["at"], said.get(key)
        heard = [y for y in (last or {}, x) if y.get("at", 0) > at and (y is not x or x.get("ran") or x["s"] not in ("never", "unknown", "lost", "word"))]      # (not a look that came to nothing)
        why = "added" if not z else "ran" if ran > at or any(y.get("ran") for y in heard) else "before" if before > at else "seen" if heard else \
            "changed" if a["of"].get(name, {}).get(key) != made else ""
        return (None, {"why": why}) if why else (dict(z, at=at), None)

    def public(self, lines, results, touched):
        """For the page. lines: today's, each with its "quick" or its "past".
        Every preset of the look keeps its row; one of which it says nothing any
        more says why. "says" is the headline: "none" (nothing new) only when all
        of it still holds and all of it could be seen, and "none_on" when that is
        so of the lines that are on. What it saw in lines that are off stands
        apart ("off"), and is in no other number: nothing here offers to run them."""
        a, t = self.answer, self.today
        out = {"on": self.on, "phase": self.phase, "news": self.news, "error": self.error, "took": a and a["spent"], "answer": None}
        if not a or not t.presets:
            return out
        rows = [self._row(p["name"], lines[p["name"]], results, touched) for p in t.order()]
        rows = [r for r in rows if r] + [{**_ROW, "name": n, "past": [{"why": "deleted"}], "all": True} for n in a["presets"] if not t.by_name(n)]
        if all(r["all_off"] or r["all"] and {w["why"] for w in r["past"]} <= {"seen", "ran"} for r in rows) and not all(r["all_off"] for r in rows):
            return out                               # something newer is known of each: then it is of no use
        hit, new, again = {r["name"] for r in rows if r["new"] or r["again"]}, *(sum(r[k] for r in rows) for k in ("new", "again"))
        still = not any(v > a["at"] for v in touched.values())
        past = any(r["past"] for r in rows)
        on, off = [r for r in rows if not r["all_off"]], [r["off"] for r in rows if r["off"]]
        aside = {"n": sum(x["n"] for x in off), **{k: sum(x[k] for x in off) for k in ("new", "again", "rest")}, "lines": [[r["name"], k] for r in rows if r["off"] for k in r["off"]["keys"]]} if off else None
        out["answer"] = {"at": a["at"], "spent": a["spent"], "presets": rows, "new": new, "again": again, "past": past, "off": aside,
                         "says": "some" if hit else "off" if not on else "past" if past else "idle" if all(r["idle"] for r in on) else "unknown" if not any(r["told"] for r in on)
                         else "rest" if a["bads"] or any(r["rest"] for r in on) else "none_on" if off else "none",
                         "steps": [s["preset"] for s in t.turns() if (s["preset"] in hit or hit & t._before(s["preset"])) and not t.all_off(s["preset"])],
                         "old": {n: v for n, v in a["old"].items() if any(r["name"] == n and not r["all"] for r in rows)},
                         "lone": a["lone"] if still else None, "lones": a["lones"] if still else None, **{k: a[k] for k in ("quiet", "bad", "bads")}}
        return out

    def _row(self, name, lines, results, touched):
        """One preset. rest: something of it could not be seen; past: what holds
        no more, [{why, n lines, a: the preset that ran}]; all: nothing of it does."""
        a, t = self.answer, self.today
        x, off = a["presets"].get(name), t.why(t.by_name(name))
        if x is None:                                # (one that is only for jxl-photo's own menu was never part of it)
            return None if off else {**_ROW, "name": name, "past": [{"why": "new"}], "all": True}
        if "lines" not in x:                         # its program found no photo, or its list could not be read
            r, run = results.get(name) or {}, touched.get(name, 0)
            why = "ran" if max(run, r.get("at", 0) if r.get("ran") else 0) > a["at"] else "seen" if r.get("at", 0) > a["at"] and not t.uncounted(name) else ""
            return {**_ROW, "name": name, "idle": bool(x.get("idle")) and not why, "why": "" if why else (x.get("why") or [""])[0], "rest": bool(x.get("why")) and not why,
                    "past": [{"why": why}] if why else [], "all": bool(why)}
        # Lines that are switched off are a part of their own, never in these sums.
        aside, off = self._aside([y for y in lines if y.get("off")]), len(lines)
        lines = [y for y in lines if not y.get("off")]
        if off and not lines:
            return {**_ROW, "name": name, "off": aside, "all_off": True}
        keys = {y["key"] for y in lines} | set(aside["all"] if aside else ())
        qs, past = [y["quick"] for y in lines if y.get("quick")], {}
        for y in lines:
            if y.get("past"):
                w = past.setdefault(y["past"]["why"], {**y["past"], "n": 0})
                w["n"] += 1
        gone = len(set(x["lines"]) - keys)
        if gone:
            past["removed"] = {"why": "removed", "n": gone}
        count, of = lambda k: sum(q.get(k, 0) for q in qs), {s: [y["n"] for y in lines if (y.get("quick") or {}).get("s") == s] for s in ("full", "gone", "unread")}
        part = any(q.get("part") for q in qs)
        return {**_ROW, "name": name, "off": aside, "told": sum(q["s"] == "told" for q in qs), "n": count("n"), "new": count("new"), "again": count("again"), "dim": count("dim"), "links": count("links"), "part": part, **of,
                "after": next((q["after"] for q in qs if q.get("after")), ""), "rest": bool(part or count("dim") or any(of.values()) or name in a["old"]), "past": list(past.values()), "all": not qs}

    def _aside(self, lines):
        """The same of the lines that are off. n, rest: how many units these are
        (switches.py), and of how many it can't say it all; keys: those in which
        it found something."""
        if not lines:
            return None
        qs, units = [y.get("quick") or {} for y in lines], [y.get("unit", y["key"]) for y in lines]
        found = lambda q: q.get("new", 0) + q.get("again", 0)
        some = lambda which: list(dict.fromkeys(u for u, q in zip(units, qs) if which(q)))
        return {"n": len(set(units)), "new": sum(q.get("new", 0) for q in qs), "again": sum(q.get("again", 0) for q in qs), "all": [y["key"] for y in lines],
                "rest": len(some(lambda q: q.get("s") != "told" or q.get("part") or q.get("dim"))), "keys": some(found)}


_ROW = {"told": 0, "n": 0, "new": 0, "again": 0, "dim": 0, "links": 0, "part": False, "after": "", "full": [], "gone": [], "unread": [], "idle": False, "why": "", "rest": False, "past": [], "all": False, "off": None, "all_off": False}


def _is_answer(a):
    """The file may be of another version, or edited."""
    number = lambda x: type(x) in (int, float)
    lines = lambda p: isinstance(p, dict) and isinstance(p.get("lines", {}), dict) and all(
        isinstance(x, dict) and isinstance(x.get("s"), str) and all(type(x.get(k, 0)) is int for k in ("n", "new", "again", "dim", "links")) for x in p.get("lines", {}).values())
    return isinstance(a, dict) and number(a.get("at")) and number(a.get("spent")) and all(isinstance(a.get(k), dict) for k in ("presets", "of", "old")) and \
        all(map(lines, a["presets"].values())) and all(isinstance(x, dict) for x in [*a["of"].values(), *a["old"].values()]) and \
        all(k in a for k in ("lone", "lones", "quiet", "bad", "bads"))


def call_quick(app, b):
    """See what is new by names and dates only, or stop. It takes no names: it
    looks at every preset that can be used."""
    if b.get("do") == "stop":
        app.today.quick.stop()
    else:
        try:
            app.today.quick.start()
        except engine.Refused as e:
            raise Problem(str(e))
    return app.today.public()


CALLS = (Call("quick", call_quick, beside=("stop",)),)
