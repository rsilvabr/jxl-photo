"""photo-origin-tag as a step of Sync (origin.py has the program itself): it writes
into each TIFF, and into each JPEG in the folder JPG_only of an _EXPORT, what the photo came from, right
before the first step that reads that file. Only for whoever has named it in Settings; for everybody else nothing of it is
there.

It writes into originals, so:

- It is the program that writes, never the window, and only what `--plan` names: rows
  of a look of its own, unchanged. It writes one only while the TIFF, its originals and
  what is to be written are still those of that row.
- A run writes only after a yes to those very rows (mark()). Without it, or with
  anything between that nobody can tell, the run goes on without this step.
- A new date of a TIFF makes the scripts make its JXL again. So a TIFF whose JXL is up
  to date is left out, unless the user has asked for these too (origin.py: "again");
  masters_of.py says which they are, at the look and once more right before writing:
  those of every preset, what else lies on the disk, and what lies where Convert and Sync
  have put JXLs before (jxl_places.py). A step that can't be asked, a folder of JXLs that
  can't be reached, and a conversion that is at it now mean "can't tell", and what nobody
  can tell is left alone. A preset that is no step and can't be asked is only named.
- No conversion begins while another window, or a .bat, writes here (at_it), and nothing
  is written while the scripts run in these folders for somebody else.
- An export whose original was set aside or deleted by "Free up space" gets no mark: what
  still lies beside it may not be what it was made from (absent.py).
- The number the question says and the files that are written come from one function
  (offer()), for the very steps of that run.
- A JPEG is written only while it has no JXL at all, whatever the options say: a packed
  one gives back exactly the JPEG it was made from, and no later JPEG takes its place.
- When it doesn't come to its own end no step after it starts. When some TIFFs could
  not be written, the user is asked.

A look is kept by jxl-photo folder and preset (origin_look.json). It counts until its
preset runs, or the program or its options change.
"""
import hashlib
import itertools
import json
import os
import re
import subprocess
import threading
import time

from . import absent, engine, jxl_places, lines, origin, others, paths, stopping, switches, toolkit
from .calls import Problem

NAME = "photo-origin-tag"
SCHEMA = 1
KIND = {"raw": "raw", "jpeg": "jpeg", "tiff8": "tiff", "tiff16": "tiff"}
TIFF, JPEG = (".tif", ".tiff"), (".jpg", ".jpeg")
LONG = 24000                                         # letters of folders on one command line; Windows takes 32767 in all
SHOWN = 200
MOST = 5000                                          # names of what would be written
AROUND = ("changed", "originals_changed", "original_open", "open_elsewhere", "gone", "away", "not_attempted", "held")      # what lies around a file and not in it: the next time it may go
SLOTS = ("write", "redo", "there", "unknown", "undecided", "alone", "failed")
_PROGRESS = re.compile(r"^  ([a-zA-Z ]+): (\d+)/(\d+)  ")


def file():
    return paths.data_dir() / "origin_look.json"


def as_is(f):
    """A file as it is: its size and its date."""
    s = _stamp(f)
    return s and [s[1], s[0]]


def _stamp(f):
    try:
        s = os.stat(f)
        return s.st_mtime_ns, s.st_size, s.st_ino
    except (OSError, ValueError):
        return None


def norm(p):
    return os.path.normcase(os.path.normpath(p))


# --- what a row means; nothing here reads or writes a file --------------------------------------

def is_jpeg(row):
    return os.path.splitext(row["path"])[1].lower() in JPEG


def free(row, s, again):
    """May this file be written, when its JXL is in the state s now (masters_of.py)?
    One that no preset makes ("lone") keeps it from that, whatever the options say."""
    return s == "none" if is_jpeg(row) else s in ("none", "again") or s == "there" and again


def slot(row, again):
    """Where a row of its look belongs. again: the user wants those with an
    up-to-date JXL marked too. What nobody can tell is left alone either way."""
    act, s = row.get("action"), row.get("s")
    if is_jpeg(row) and (row.get("code") in ("archived", "archive_unclear") or act == "write"):        # (it may lie where the program looks for it, and no step writes)
        return "there" if row.get("code") == "archived" or s in ("there", "again", "lone") else "write" if act == "write" and s == "none" else "unknown"
    if act == "write":
        if s in ("none", "again"):
            return "write"
        return "unknown" if s not in ("there", "lone") else "redo" if again and s == "there" else "there"      # (no run makes a lone one again)
    return "undecided" if act == "review" else "failed" if act == "error" else "alone"


def keep(doc, states, name, keys):
    """Of one answer of the program what this preset's look keeps: the rows of the
    files it reads, with their state and their lines; how many are marked already;
    what else it would mark and this preset does not read: how many TIFFs, which JPEGs."""
    out = {"items": [], "ok": 0, "bare": [], "loose": [], "other": 0, "folders": [], "n": 0}
    for row in doc["items"]:
        end = os.path.splitext(row["path"])[1].lower()
        if row.get("code") == "folder":
            out["folders"].append(row["path"])
            continue
        out["n"] += 1
        if end not in TIFF + JPEG:
            continue
        at = states.at(row["path"])
        x = states.files.get(at)
        own = [keys[n - 1] for p, n, _ in (x or {}).get("by", ()) if p == name and n <= len(keys)]
        if not own and end in JPEG:
            if row["action"] == "write" and not x:
                out["loose"].append(at)
        elif not own:
            out["other"] += row["action"] == "write" and not x
        elif row["action"] == "ok":
            out["ok"] += 1
            if x["s"] != "there":                    # marked, and its JXL is still to be made: it is known, too
                out["bare"].append(at)
        else:
            out["items"].append({**row, "at": at, "s": x["s"], "lines": own})
    return out


class States:
    """What masters_of.py says of each file, by its place, and who could not be asked."""

    def __init__(self, files, bad, past=()):
        self.files, self.bad, self.past = files, bad, list(past)      # past: where JXLs were put, and nobody can look now: [[where, when, by whom, why]]
        self._at = {norm(p): k for k, x in files.items() for p in x["paths"]}

    def at(self, path):
        """The place of a file, by any way in which a list names it."""
        return self._at.get(norm(path), norm(path))


def judge(code, doc, rows):
    """What became of these rows: {path: ("done" | "same" | "failed" | "left", code, reason)},
    and whether the program came to its own end and answers for every one of them."""
    ours = isinstance(doc, dict) and doc.get("program") == NAME and doc.get("apply") is True and isinstance(doc.get("items"), list)
    said, out = {norm(i["path"]): i for i in doc["items"] if isinstance(i, dict) and isinstance(i.get("path"), str)} if ours else {}, {}
    for k in rows:
        i = said.get(k) or {}
        act = i.get("action")
        out[k] = ({"written": "done", "ok": "same", "write": "left"}.get(act, "failed") if act else "left", str(i.get("code") or ""), str(i.get("reason") or ""))
    got = {x[0] for x in out.values()}
    return out, ours and doc.get("exit") == code and code in (0, 1) and "left" not in got and ("failed" in got) == (code == 1)


def outermost(folders):
    """Each folder once, and none that lies in another one."""
    out = []
    for f in sorted(dict.fromkeys(folders), key=lambda f: len(norm(f))):
        if not any(lines._inside(norm(f), norm(o)) for o in out):
            out.append(f)
    return out


def batches(roots, most=LONG):
    out, room = [[]], most
    for r in roots:
        if out[-1] and room < len(str(r)) + 3:
            out.append([])
            room = most
        out[-1].append(r)
        room -= len(str(r)) + 3
    return out


def at_it(folder):
    """Does another window write into originals now, or is it about to, or the program itself, wherever
    it was started? A window says so in its notes before it asks which files have a JXL; whoever
    begins a conversion puts its folder down first and asks here then: so one of the two sees the other."""
    from . import routine
    if others.tag_running(folder):
        return True
    d, lock = routine.read_notes(), routine.Lock()
    if d.get("state") != "running" and (d or not routine.notes_file().exists()) or d and (d.get("dry") or not d.get("tagging")):
        return False
    try:                                             # (notes that can't be read: whoever holds the lock may be at it)
        return not lock.take(0)
    except OSError:
        return True
    finally:
        lock.free()


def word(r):
    """What became of a run (Routine.word); no tick where a TIFF stayed without its mark."""
    w = r.word()
    return "look" if w in ("good", "some", "left", "gaps") and r.tag and r.tag.failed else w


# --- one run -----------------------------------------------------------------------------------------

class Job:
    """What the user has said yes to, and what became of it."""

    def __init__(self, mine, rows):
        self.mine, self.rows = mine, rows            # the program as it was allowed; {place: row}
        self.did, self.failed = {}, []               # {place: done, same, failed, late, left or unsure}
        self.new = set()                             # TIFFs that no look has seen, and whose JXL this run makes all the same
        self.a, self.n, self.label = 0, 0, ""        # of the files at work
        self.kind = "tiff"                           # and what these are
        self.logs, self.spent, self.lock = [], 0.0, threading.Lock()

    def count(self, what):
        return sum(x == what for x in list(self.did.values()))

    def jpegs(self):
        """How many of those that were marked are JPEGs."""
        return sum(x == "done" and is_jpeg(self.rows[k]) for k, x in list(self.did.items()))

    def public(self):
        return {"n": len(self.rows), "kind": self.kind, "jpegs": self.jpegs(), "a": self.a, "of": self.n, "label": self.label, **{k: self.count(k) for k in ("done", "same", "late", "left", "unsure")},
                "failed": len(self.failed), "new": len(self.new), "items": [shown(i) for i in self.failed[:SHOWN]], "began": bool(self.logs or self.did)}


def shown(row):
    p = row["path"]
    return {"name": os.path.basename(p), "folder": os.path.dirname(p), "code": row.get("code") or "", "why": str(row.get("reason") or "")[:400]}


class Tag:
    """Of today.py: what is known of this step."""

    def __init__(self, today):
        self.today, self._kept, self._origin = today, (None, {}), (None, None)
        self._said = None, None                      # public(), and what it was worked out from
        self.note = lambda record: None              # into the history (server.py)

    # -- the program, and what its last looks said

    def program(self):
        """origin.py's word on the program as it is now; None when none is named."""
        mine = origin.allowed()
        if not mine:
            return None
        at = mine, _stamp(mine["path"])
        if self._origin[0] != at:
            _, sha, version, why = origin.look(mine["path"])
            self._origin = at, {**mine, "why": why or ("tag.changed" if sha != mine["sha"] else "" if mine["version"] else "tag.silent")}
        return self._origin[1]

    def _key(self):
        return os.path.normcase(toolkit.known_as(self.today.folder))

    def looks(self):
        """{preset: its last look, "": what the last run did} of this jxl-photo folder."""
        at = _stamp(file())
        if self._kept[0] != at or at is None:
            d = paths.read_json(file())
            self._kept = at, d["folders"] if d.get("schema") == SCHEMA and isinstance(d.get("folders"), dict) else {}
        d = self._kept[1].get(self._key())
        return {k: v for k, v in d.items() if isinstance(v, dict) and _sound(v)} if isinstance(d, dict) else {}

    def _store(self, change):
        def put(d):
            d = d if d.get("schema") == SCHEMA and isinstance(d.get("folders"), dict) else {"schema": SCHEMA, "folders": {}}
            here = d["folders"].get(self._key())
            d["folders"][self._key()] = here = here if isinstance(here, dict) else {}
            change(here)
            return d
        return bool(paths.update_json(file(), put))

    def steps(self):
        """The steps that read TIFFs or JPEGs, in the order in which they run; not one that
        would not start (it is off, or somebody's JXL stands in its way)."""
        t = self.today
        return [s["preset"] for s in t.turns() for p in [t.by_name(s["preset"])] if p and p.get("origin") in ("tiff", "jpeg") and not t.why(p) and not t.all_off(p["name"]) and not t.theirs(p["name"])]

    def why_not(self, name, look):
        """Why this look says nothing about now: a word, "" when it does."""
        o = self.program()
        if not look:
            return "never"
        if look["sha"] != o["sha"] or bool(look["trio"]) != bool(o.get("trio")):
            return "other"
        if self.today.touched.get(name, 0) > look["at"]:
            return "old"
        return "failed" if look["say"] else ""

    def passed(self):
        """{place: what the program could not do to this file, which the user has let pass}, with
        the file as it was then ("is") and the program's sum."""
        self.looks()                                 # (reads the file when it is another one)
        d = self._kept[1].get(self._key())
        x = d.get("") if isinstance(d, dict) else None
        x = x.get("passed") if isinstance(x, dict) else None
        return {k: v for k, v in x.items() if isinstance(v, dict) and isinstance(v.get("path"), str) and "is" in v} if isinstance(x, dict) else {}

    def _let_pass(self, at, path):
        """That word on a file, as long as the file is still as it was."""
        x = self.passed().get(at)
        return x if x and x["is"] and x["is"] == as_is(path) else None

    def _pass(self, new):
        """The user goes on without these: they are not asked about again as long as they are as they are."""
        old = {k: v for k, v in self.passed().items() if v["is"] and v["is"] == as_is(v["path"])}
        self._store(lambda here: here.update({"": {"passed": {**old, **new}}}))

    def rows(self, names=None):
        """{place: row} of the looks that count, for the lines that are on. A file that
        two steps read is here once, with the lines of both, also when their lists name
        it in two ways."""
        t, looks, out = self.today, self.looks(), {}
        for name in self.steps() if names is None else [n for n in self.steps() if n in names]:
            look, p = looks.get(name), t.by_name(name)
            if self.why_not(name, look):
                continue
            on = set(t.keys_of(p)) - t.off_keys(p)
            for row in look["items"]:
                mine = [k for k in row["lines"] if k in on]
                if mine:
                    x = out.setdefault(row["at"], {**row, "lines": {}})
                    x["lines"][name] = mine
        return out

    def offer(self, names=None):
        """What a run of these steps may write, and all the question says of it: the one
        place where both come from. {"rows": {place: row}, "n": {slot: how many}, "tiffs",
        "jpegs", "kinds", "rewrites", "mark": the word for these very rows, "" for none}."""
        o, all_ = self.program(), self.rows(names)
        again, out = bool(o and o.get("again")), {"n": dict.fromkeys(SLOTS, 0), "kinds": {}}
        by = {k: slot(r, again) for k, r in all_.items()}
        for x in by.values():
            out["n"][x] += 1
        some = {k: all_[k] for k, x in by.items() if x in ("write", "redo")} if o and not o["why"] else {}
        for r in some.values():
            k = KIND.get(r.get("origin"), "tiff")
            out["kinds"][k] = out["kinds"].get(k, 0) + 1
        jpegs = sum(map(is_jpeg, some.values()))
        word = [[k, *(some[k].get(x) for x in ("path", "seen", "beside", "comment", "relation_add", "relation_remove")), by[k]] for k in sorted(some)]
        return {**out, "rows": some, "tiffs": len(some) - jpegs, "jpegs": jpegs, "rewrites": sum(bool(r.get("rewrite")) for r in some.values()),
                "mark": hashlib.sha256(json.dumps([o["sha"], bool(o.get("trio")), word]).encode()).hexdigest()[:16] if some else ""}

    def names(self, names):
        """Which files these are, for the page: {"mark", "items"}."""
        o = self.offer(names)
        some = sorted((r["path"], str(r.get("comment") or "")) for r in o["rows"].values())
        return {"mark": o["mark"], "items": [{"name": os.path.basename(p), "folder": os.path.dirname(p), "code": "", "why": c} for p, c in some[:MOST]]}

    def job(self, names, mark):
        """What a run may write after a yes to `mark`. It is not what there is now: refused."""
        now = self.offer(names)
        if not mark or mark != now["mark"]:
            raise engine.Refused("today.tag_other")
        return Job(self.program(), now["rows"])

    # -- its children

    def _ask(self, r, cmd, env, log=None, each=lambda ln: None, soft=None):
        """A child of this routine: (its exit code, None when it did not end by itself; its lines)."""
        from . import routine
        if soft:
            env = {**env, stopping.NAME: soft.name}
        c = engine.Child(cmd, env=env, crew=r.crew, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if log else subprocess.DEVNULL,
                         text=True, encoding="utf-8", errors="replace")
        c.soft = soft
        r.child = c
        if r.stopping:                               # pressed in the instant before
            c.kill()
        out = []
        try:
            if not log:
                return (0, c.p.communicate()[0].splitlines()) if not c.killed else (None, [])
            code = routine.read_out(c, log, lambda ln: (out.append(ln), each(ln)))
            return code, out
        finally:
            r.child = None
            c.done()

    def states(self, r):
        """States, of masters_of.py; a string: why there are none."""
        t = self.today
        jxl_places.start()                           # (what an earlier version has converted since is in it, too)
        _, out = self._ask(r, paths.child_command("masters_of") + [t.folder], paths.toolkit_env(paths.logs_dir(), t.folder))
        try:
            d = json.loads(out[-1])
            return self._kept_by(self._blind(States(d["files"], d["bad"], d["past"]))) if "files" in d else str(d.get("error"))[:300]
        except (IndexError, ValueError, KeyError, TypeError, AttributeError):
            return "masters_of"

    def _blind(self, states):
        """A step whose list or drive is away: nobody can say what it has made, so nothing of its
        kind of file is known to have no JXL; one that is there stays, and the option does not reach it. Any other preset of that sort is only named: what it
        made and what lies in its usual place is found on the disk. bad: {PRESET: [origin, why, what, is it a step]}."""
        steps = {s["preset"] for s in self.today.steps}
        states.bad = {n: [*x[:3], n in steps] for n, x in states.bad.items()}
        kinds = {k for kind, why, _, step in states.bad.values() if step and why in ("list", "away") for k in ((kind,) if kind else ("tiff", "jpeg"))}
        for f, x in states.files.items():
            if ("jpeg" if os.path.splitext(f)[1] in JPEG else "tiff") in kinds and x["s"] != "lone":
                x["s"] = "lone" if x["s"] == "there" else "unknown"
        return states

    def _kept_by(self, states):
        """An up-to-date JXL of a line that no run here makes again (its preset is no step, is refused
        or off, or the line is off) is one that nobody makes: the option does not reach its TIFF. Nor one
        that may have another JXL where nobody can look now."""
        t = self.today
        on = {n: {i for i, k in enumerate(t.keys_of(p), 1) if k not in t.off_keys(p)} for n in self.steps() for p in [t.by_name(n)]}
        for x in states.files.values():
            if x["s"] == "there" and (x.get("doubt") or any(s == "there" and n not in on.get(p, ()) for p, n, s in x["by"])):
                x["s"] = "lone"
        return states

    # -- a look

    def nothing(self, name):
        """The user's own program found no photo for this step: that is a look, too."""
        o = self.program()
        if o and not o["why"] and name in self.steps():
            self._store(lambda here: here.update({name: {"at": time.time(), "sha": o["sha"], "trio": bool(o.get("trio")), "say": "", "keys": [], "items": [], "header": {}, "leftovers": [], "n": 1}}))

    def look(self, r, name, p, run, first=False):
        """See what it would write, for these lines of a preset that is looked at. An
        error is kept, and said; the look goes on with the presets. first: a program has
        just written its list."""
        o, t = self.program(), self.today
        if not o or o["why"] or name not in self.steps():
            return
        r.phase, at = "tag", time.time()
        r._tell()
        keys = t.keys_of(p)
        some = run or range(1, len(keys) + 1)
        look = {"at": at, "sha": o["sha"], "trio": bool(o.get("trio")), "say": "", "keys": [keys[n - 1] for n in some], "items": [], "header": {}, "leftovers": []}
        roots = tuple(outermost([p["rows"][n - 1]["src"] for n in some if os.path.exists(p["rows"][n - 1]["src"])]))
        try:
            if roots not in r.tag_docs:
                r.tag_docs[roots] = self._look_at(r, o, roots) if roots else {"items": []}
            if None not in r.tag_docs or first:
                r.tag_docs[None] = self.states(r)
        except (Problem, engine.Refused, OSError) as e:
            r.tag_docs.setdefault(roots, getattr(e, "key", "") or str(e)[:300])
        if r.stopping:
            return
        doc, states = r.tag_docs[roots], r.tag_docs.get(None, "")
        if isinstance(doc, str) or isinstance(states, str):
            look["say"] = doc if isinstance(doc, str) else states or "?"
        else:
            look.update(keep(doc, states, name, keys))
            gone = r.tag_docs.setdefault("absent", absent.Absent())
            for n, x in enumerate(look["items"]):
                why = gone.why(x["path"]) if x["action"] == "write" else ""
                if why:
                    look["items"][n] = {**x, "action": "review", "code": why, "reason": "an original of this name was set aside"}
            for n, x in enumerate(look["items"]):    # what the program fails at only when it writes, and the user has let pass: not offered again
                e = self._let_pass(x["at"], x["path"]) if x["action"] == "write" else None
                if e and e.get("sha") == o["sha"] and e.get("code") not in AROUND:
                    look["items"][n] = {**x, "action": "error", "code": e.get("code"), "reason": e.get("reason")}
            look.update(bad=states.bad, past=states.past, header={k: v for k, v in doc.items() if k != "items"}, leftovers=[str(x) for x in doc.get("leftovers") or []][:SHOWN])
        look["spent"] = time.time() - at
        self._store(lambda here: here.update({name: look}))

    def _look_at(self, r, o, roots):
        """Its answer over these folders, whole; a string: why there is none."""
        from . import routine
        whole = None
        for some in batches(roots):
            d = routine.new_folder(routine.looks_dir(), "origin")
            code, out = self._ask(r, origin.command(o, origin.look_words(d, some, o.get("trio"))), origin.env(), d / "screen.log", lambda ln: self._heard(r, ln))
            doc = _answer(d / "look.json")
            if r.stopping:
                return "stopped"
            if doc is None or doc.get("apply") is not False or doc.get("exit") != code or code not in (0, 1):
                return ((doc or {}).get("error") or " ".join(out[-3:]))[:300] or f"exit code {code}"
            if not doc.get("can_write"):
                return str(doc.get("cannot_write_why"))[:300]
            if whole is None:
                whole = doc
            else:                                    # (each row is its own word: a plan may hold rows of two looks)
                whole["items"] += doc["items"]
                whole["leftovers"] = (whole.get("leftovers") or []) + (doc.get("leftovers") or [])
        return whole

    def _heard(self, r, line):
        m, j = _PROGRESS.match(line), r.tag
        if m:
            r.tagged = {"label": m[1], "a": int(m[2]), "n": int(m[3])}
            if j and m[1] == "writing":
                j.a = int(m[2])
        r._tell(False)

    # -- writing

    def write(self, r, s, p, run):
        """Before this step of a run reads these lines: what the yes was for, of the TIFFs in
        them. (something was asked of the program, what ends the routine)."""
        j, t, keys = r.tag, self.today, self.today.keys_of(p)
        on = {keys[n - 1] for n in (run or range(1, len(keys) + 1))}
        left = {k: x for k, x in j.rows.items() if k not in j.did and is_jpeg(x) == (p.get("origin") == "jpeg")}
        if not left or s["name"] not in self.steps():
            return False, None
        from . import routine
        r.phase, s["state"], t0 = "tag", "first", time.monotonic()
        j.a, j.n, j.kind = 0, len(left), p["origin"]
        try:
            r.note_now()                             # before it is asked who has a JXL (at_it)
        except OSError:
            return True, routine.over("today.no_notes", step=s["name"])
        r._tell()
        o = self.program()
        if not o or o["why"] or (o["sha"], bool(o.get("trio"))) != (j.mine["sha"], bool(j.mine.get("trio"))):
            return True, routine.over("over.tag_gone", step=s["name"])
        try:
            states = self.states(r)
            if r.stopping:
                return True, None
            if isinstance(states, str):
                return True, routine.over("over.tag_ended", step=s["name"], what=states)
            # A list may have been written anew since the look: which files these lines read is asked now. Of one that nobody
            # reads any more, or that is gone, only the look can say whose it was.
            here = lambda k, x: any(q == s["name"] and n <= len(keys) and keys[n - 1] in on for q, n, _ in states.files[k]["by"]) if k in states.files else on & set(x["lines"].get(s["name"], ()))
            rows = {k: x for k, x in left.items() if here(k, x)}
            j.new |= self._unseen(s["name"], on, keys, states)
            if not rows:
                return False, None
            for k, x in list(rows.items()):          # what has got its JXL since the look, or is gone
                now = (states.files.get(k) or {}).get("s")
                if not free(x, now, j.mine.get("again")):
                    j.did[k] = "late"
                    del rows[k]
            j.n = len(rows)
            why = (r._world() or self._scripts_at(rows)) if rows else None
            if not rows or why:
                return True, why and dict(why, step=s["name"])
            d = routine.new_folder(routine.runs_dir(), "origin")
            header = self._header(rows)
            (d / "plan.json").write_text(json.dumps({**header, "items": [{k: v for k, v in x.items() if k not in ("s", "lines", "at")} for x in rows.values()]}), "utf-8")
            j.logs.append(str(d / "screen.log"))
            before = {k: _stamp(x["path"]) for k, x in rows.items()}
            soft = stopping.Stop()
            try:
                code, out = self._ask(r, origin.command(j.mine, origin.write_words(d, j.mine.get("trio"))), origin.env(), d / "screen.log", lambda ln: self._heard(r, ln), soft)
            finally:
                soft.close()
        except (Problem, engine.Refused, OSError) as e:
            return True, routine.over("over.tag_ended", step=s["name"], what=(getattr(e, "detail", "") or str(e))[:300])
        doc = _answer(d / "done.json")
        became, whole = judge(code, doc, {norm(x["path"]): x for x in rows.values()})
        became = {k: became[norm(x["path"])] for k, x in rows.items()}
        for k, x in rows.items():                    # it changed, and the program had no time to say so
            if became[k][0] == "left" and _stamp(x["path"]) not in (None, before[k]):
                became[k] = ("unsure", "", "")
        for k, (x, _, _) in became.items():          # was its disk gone? Then that is why, whatever the program made of it
            if x == "failed" and _stamp(rows[k]["path"]) is None and not os.path.isdir(os.path.splitdrive(rows[k]["path"])[0] + os.sep):
                became[k] = x, "away", ""
        bad = [{**rows[k], "code": c, "reason": w} for k, (x, c, w) in became.items() if x == "failed"]
        j.did.update({k: x for k, (x, _, _) in became.items()})
        j.failed += bad
        j.spent += time.monotonic() - t0
        self._learn(became)
        self.note(self.record(r))
        if r.stopping:
            return True, None
        if not whole:
            return True, routine.over("over.tag_ended", step=s["name"], what=((doc or {}).get("error") or " ".join(out[-3:]))[:300] or f"exit code {code}")
        new = [x for x in bad if not self._let_pass(x["at"], x["path"])]
        if new:
            were = {x["at"]: {"path": x["path"], "is": as_is(x["path"]), "code": x["code"], "reason": x["reason"], "sha": j.mine["sha"]} for x in new}
            self._wait(r, new)
            if not r.stopping:
                self._pass(were)
        return True, None

    @staticmethod
    def _scripts_at(rows):
        """Do the scripts work in the folders of these files for somebody else (a .bat, a prompt)? The JXLs they
        make are not there yet. (One that gets its photos through a pipe does not say which folders: it is not seen.)"""
        from . import routine
        now = [(pid, w) for pid, w in others.at_work() if "--serve" not in w]
        for d in {os.path.dirname(x["path"]) for x in rows.values()} if now else ():
            for one in now:
                if others.scripts_around(d, [one]):
                    return routine.over("over.others", what=next((os.path.basename(a) for a in one[1][1:] if a.lower().endswith(".py")), "jxl-photo"))
        return None

    def _unseen(self, name, on, keys, states):
        """The files in these lines that no look has seen there: their JXLs are made without the mark, and the end says so."""
        look = self.looks().get(name) or {}
        known = {x["at"] for x in look.get("items", ())} | set(look.get("bare", ()))
        return {k for k, x in states.files.items() if x["s"] in ("none", "again") and k not in known and os.path.splitext(k)[1] in TIFF + JPEG and any(p == name and n <= len(keys) and keys[n - 1] in on for p, n, _ in x["by"])}

    def _header(self, rows):
        """The head of the look these rows are of, for the program to know its own."""
        looks = self.looks()
        name = next(iter(next(iter(rows.values()))["lines"]))
        return looks[name]["header"] if name in looks else {}

    def _wait(self, r, bad):
        """Some were not written: go on to the masters? The user says, or stops."""
        r.phase, r.asks = "asks", {"n": len(bad), "items": [shown(i) for i in bad[:SHOWN]]}
        r.answer.clear()
        r._dirty.set()
        r._tell()
        while not r.stopping and not r.answer.wait(0.2):
            pass
        r.asks = None

    def _learn(self, became):
        """The looks that are kept say it, too; and what the last run did."""
        def change(here):
            for name, look in here.items():
                if isinstance(look, dict) and _sound(look):
                    look["bare"] = look.get("bare", []) + [k for x in look["items"] for k in [x["at"]] if became.get(k, ("",))[0] in ("done", "same")]
                    look["ok"] = look.get("ok", 0) + sum(became.get(x["at"], ("",))[0] in ("done", "same") for x in look["items"])
                    look["items"] = [{**x, "action": "error", "code": became[k][1], "reason": became[k][2]} if became.get(k, ("",))[0] == "failed" else x
                                     for x in look["items"] for k in [x["at"]] if became.get(k, ("",))[0] not in ("done", "same")]
        self._store(change)

    def record(self, r):
        """For the history: one for each run, of all it has done so far."""
        j = r.tag
        items = [{"state": "failed", "name": os.path.basename(i["path"]), "folder": os.path.dirname(i["path"]), "why": i["reason"][:600], "key": "tag.c." + i["code"] if i["code"] in CODES else "",
                  "class": "environment", "log": j.logs[-1], "file": i["path"], "out": "", "line": i["at"]} for i in j.failed]
        # (a photo that was named before is only solved when it was written now)
        from . import memory
        waits = {i.get("line") for x in memory.runs() if x.get("task") == NAME for i in x["items"]}
        n = {k: j.count(k) for k in ("done", "same", "late", "left", "unsure")}
        cut = bool(n["left"] or n["unsure"])
        return {"kind": "run", "task": NAME, "at": r.at, "spent": j.spent, "from": toolkit.known_as(r.folder), "folder": "", "state": "stopped" if cut else "ok",
                "say": "stopped" if cut else "look" if items else "good", "total": None, "tag": {**n, "jpegs": j.jpegs(), "failed": len(items)}, "off": 1, "tour": f"{os.getpid()}-{r.at:.3f}",
                "lines": sorted(k for k, x in j.did.items() if x in ("done", "same") and k in waits), "logs": list(j.logs), "left_out": [], "said": [], "items": items}

    # -- for the page

    def public(self):
        """None: no program is named, and the page says nothing of it."""
        o, t = self.program(), self.today
        if not o:
            return None
        looks, steps = self.looks(), self.steps()
        of = t.presets, o, self._kept[0], sorted(t.touched.items()), switches.stamp(), steps
        if self._said[0] != of or self._said[0][0] is not t.presets:
            self._said = of, self._public(o, looks, steps)
        return self._said[1]

    def _public(self, o, looks, steps):
        out = {"why": o["why"], "version": o["version"], "again": bool(o.get("again")), "trio": bool(o.get("trio")), "steps": steps, "by": {}, "offers": {}, "mark": "", "loose": 0, "bad": [], "past": [],
               **{k: [] for k in ("undecided", "alone", "failed")}}
        if o["why"]:
            return out
        # Whichever of its steps the question is about, it finds its own numbers. (With more than five only for all of them, and for one.)
        for k in range(1, len(steps) + 1) if len(steps) <= 5 else (1, len(steps)):
            for some in itertools.combinations(steps, k):
                out["offers"]["\n".join(some)] = {x: v for x, v in self.offer(some).items() if x != "rows"}
        for name in steps:
            look = looks.get(name)
            why = self.why_not(name, look)
            out["by"][name] = x = {"why": why, "file": self.today.by_name(name)["origin"], "say": look["say"] if look else "", "at": look["at"] if look else 0}
            if not why:
                mine = out["offers"][name]
                x.update(n=mine["n"], kinds=mine["kinds"], all=look.get("n", 0), folders=look.get("folders", [])[:20], leftovers=len(look["leftovers"]), **{k: look.get(k, 0) for k in ("ok", "other")})
        for r in self.rows().values():
            k = slot(r, out["again"])
            if k in out and len(out[k]) < SHOWN:
                out[k].append(shown(r))
        good = [looks[n] for n in steps if not self.why_not(n, looks.get(n))]
        read = {x["at"] for look in good for x in look["items"]}
        out["loose"] = len({k for look in good for k in look.get("loose", ())} - read)
        out["bad"] = [[n, x[1], str(x[2]), bool(x[3]), x[0]] for n, x in sorted((max(good, key=lambda look: look["at"]) if good else {}).get("bad", {}).items())]
        drive = lambda x: os.path.splitdrive(str(x))[0].lower()       # (a step whose own folder of JXLs is away says so already)
        out["past"] = [x for x in (max(good, key=lambda look: look["at"]) if good else {}).get("past", []) if not any(x[2:3] == [n] and why == "jxls" and drive(what) == drive(x[0]) for n, why, what, *_ in out["bad"])]
        if steps:
            out["mark"] = out["offers"].get("\n".join(steps), {}).get("mark", "")
        return out


CODES = ("set_aside", "aside_unread", "no_original", "needs_label", "label_contradicts", "trace_unclear", "jpeg_unreadable", "depth", "mix", "other_name", "other_origin", "comment", "archived", "archive_unclear", "xmp", "read_only", "bigtiff", "link", "mark", "unreadable",
         "changed", "originals_changed", "original_open", "open_elsewhere", "gone", "away", "check", "not_attempted", "held")


def _answer(f):
    """What the program has written; None when that is nothing of its."""
    try:
        d = json.loads(f.read_text("utf-8-sig"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and d.get("program") == NAME and d.get("format") == 1 and isinstance(d.get("items"), list) and \
        all(isinstance(i, dict) and isinstance(i.get("path"), str) for i in d["items"]) else None


def _sound(v):
    """May this kept look be used? One that somebody broke is none."""
    return type(v.get("at")) in (int, float) and isinstance(v.get("sha"), str) and isinstance(v.get("say"), str) and isinstance(v.get("items"), list) and isinstance(v.get("header"), dict) and \
        isinstance(v.get("leftovers"), list) and all(isinstance(i, dict) and isinstance(i.get("path"), str) and isinstance(i.get("at"), str) and isinstance(i.get("lines"), list) for i in v["items"])
