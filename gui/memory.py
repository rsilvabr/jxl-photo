"""What was done before: a short list of past runs and what in them needs a
look. One small file of this program's own (history.json), on this computer
only. Clearing it touches no photo and no log, and not what the window knows of
the folders into which JXLs were put (jxl_places.py): that is another file.
"""
import os
import time
import uuid

from . import jxl_places, paths
from .calls import Call, Place, Problem
from .summary import COUNTED, left_out

RUNS, ITEMS, SEEN, PICKED = 200, 200, 3000, 2000
# What the user can do about it. The scripts' own classes (jxl_photo_common.py)
# decide; a photo of the window's own finding carries one of them too.
AGAIN = {"environment", "pixels"}
NOTHING = {"picture_left_out", "metadata_left_out", "policy"}
THROUGH = ("good", "some", "left", "look", "said", "nothing")                  # every folder that was on was gone through
UNFIT = {"why.kind", "why.one_way", "why.marks", "why.mixed", "why.page_old", "why.page_other", "why.page_set", "why.pages_unread", "why.there_jpeg", "why.there_tiff", "why.there_damaged", "why.too_long", "why.name_too_long", "why.no_look"}


def _copies(r):
    """Were JXLs made that are copies and no masters? What Convert said then is in the record, with the border it went by. A
    record of an older version does not say it, or says it by a border of 0.1 that it does not name: then the distances it
    was made with decide, as far as it names them."""
    from . import convert

    o, said = r.get("opts") or {}, r.get("above_any")
    if r.get("task") == "masters" and _number(r.get("border")) and isinstance(said, bool):
        return said
    if r.get("task") != "masters" or said is False or "tiff" not in ((r.get("asked") or {}).get("kinds") or ["tiff"]):
        return False
    d, scan = (x if _number(x) else None for x in (o.get("d"), o.get("scan")))
    if d is None or max(d, scan or 0) > convert.MASTERS:
        return bool(said) if d is None else True
    return bool(said) and scan is None and d <= convert.FREES      # (then only its film scans were above it, by the settings of that day)


def file():
    return paths.data_dir() / "history.json"


def _runs(d):
    """The entries that can be shown. One that is odd is passed over: it would keep the whole page from opening."""
    runs = d.get("runs")
    return [r for r in (runs if isinstance(runs, list) else []) if isinstance(r, dict) and _number(r.get("at")) and 0 <= r["at"] < 1e11
            and isinstance(r.get("id"), str) and isinstance(r.get("task"), str) and r.get("kind") in ("convert", "look", "run", "aside", "in_order", "event")
            and isinstance(r.get("items"), list) and all(isinstance(i, dict) and _fits(i, ITEM) for i in r["items"]) and _fits(r, RUN)
            and (r["kind"] != "convert" or isinstance(r.get("folder"), str) and isinstance(r.get("ok"), int))]


def _number(x):
    return isinstance(x, (int, float)) and x == x and abs(x) != float("inf")


WORD, WORDS = (lambda x: isinstance(x, str)), (lambda x: isinstance(x, list) and all(isinstance(i, str) for i in x))
ITEM = {**dict.fromkeys(("name", "folder", "why", "key", "class", "state", "log", "file", "out", "line"), WORD), "n": _number, "names": WORDS}
RUN = {**dict.fromkeys(("folder", "state", "say", "full", "a", "b", "why"), WORD), **dict.fromkeys(("logs", "folders", "said", "noted", "lines"), WORDS),
       **dict.fromkeys(("spent", "end", "ok", "failed", "kept", "skipped", "left", "proven", "in", "out", "unread", "more", "folders_n", "of_rows", *COUNTED), _number), "opts": lambda x: isinstance(x, dict), "left_out": lambda x: isinstance(x, list)}


def _fits(d, kinds):
    """Is what is there of the kind it has to be? (None is as good as nothing.)"""
    return all(d.get(k) is None or f(d[k]) for k, f in kinds.items())


def _seen(d):
    return [s for s in d["seen"] if isinstance(s, str)] if isinstance(d.get("seen"), list) else []


def runs():
    return _runs(paths.read_json(file()))


def add(run):
    """One that has a number already takes the place of what was said of it before; when the
    history was cleared since, it stays away."""
    new = not run.get("id")
    run = dict(run, id=run.get("id") or uuid.uuid4().hex[:12], items=run["items"][:ITEMS], more=max(0, len(run["items"]) - ITEMS))

    def put(d):                                      # (of a step that goes folder by folder there is one record, of all it has done so far)
        same = lambda r: run.get("tour") and (r.get("tour"), r.get("task")) == (run["tour"], run["task"])
        d["runs"] = ([r for r in _runs(d) if not same(r)] + [run])[-RUNS:] if new else [run if r["id"] == run["id"] else r for r in _runs(d)]
    jxl_places.start()                               # (the first time it takes over what stands here, before anything leaves)
    done = paths.update_json(file(), put)
    if run.get("kind") == "convert":
        bare = jxl_places.made_nothing(run)
        if not (run.get("put") and jxl_places.end(run["put"], run.get("end"), look=bare)) and not bare:
            jxl_places.add(jxl_places.of_run(run))   # of an earlier version's window, or it could not be written when it began
    if not done:
        raise OSError(f"{file()} could not be written")
    return run["id"]


def of_convert(r):
    """The record of a finished conversion."""
    p, items, moved = r.plan, [], r.plan.moved()
    if moved:                                        # one line for all of them: else nothing else had room
        items.append({"state": "failed", "name": ", ".join(i.name for i in moved[:3]), "folder": os.path.dirname(moved[0].path), "why": "", "key": "why.there_other_many", "a": len(moved),
                      "n": len(moved), "names": [i.name for i in moved[:500]], "class": "damaged", "log": "", "file": moved[0].path, "out": ""})
    for it, why in p.rest():                         # what could not even be begun
        if why in UNFIT:
            items.append({"state": "failed", "name": it.name, "folder": os.path.dirname(it.path), "why": "", "key": why, "a": p.lack.get(it.id, ""), "class": "environment" if why == "why.no_look" else "damaged",
                          "log": "", "file": it.path, "out": ""})
    old = [("why.older", [i for i, w in p.old if w == "why.older"]), ("why.differs", [i for i, w in p.old if w == "why.differs"])]
    for key, l in old:                               # its name is there, and the file does not hold it as it is now
        if len(l) > 3:
            items.append({"state": "failed", "name": ", ".join(i.name for i in l[:3]), "folder": os.path.dirname(l[0].path), "why": "", "key": key + "_many", "a": len(l),
                          "n": len(l), "names": [i.name for i in l[:500]], "class": "damaged", "log": "", "file": l[0].path, "out": ""})
        else:
            items += [{"state": "failed", "name": i.name, "folder": os.path.dirname(i.path), "why": "", "key": key, "a": "", "class": "damaged", "log": "", "file": i.path, "out": ""} for i in l]
    for it, other in p.clash:                        # two photos, and neither was made
        if it.id in p.apart:
            items.append({"state": "failed", "name": it.name, "folder": os.path.dirname(it.path), "why": "", "key": "why.same_name", "a": other, "class": "damaged",
                          "log": "", "file": it.path, "out": ""})
    same = [(i, other) for i, other in p.clash if i.id not in p.apart]      # another form of the photo was made, a TIFF beside its JPEG: nothing to do, but it is said which
    if len(same) > 3:
        items.append({"state": "kept", "name": ", ".join(i.name for i, _ in same[:3]), "folder": os.path.dirname(same[0][0].path), "why": "", "key": "why.same_name_many", "a": len(same),
                      "n": len(same), "names": [i.name for i, _ in same[:500]], "class": "", "log": "", "file": same[0][0].path, "out": ""})
    else:
        items += [{"state": "kept", "name": i.name, "folder": os.path.dirname(i.path), "why": "", "key": "why.same_name", "a": other, "class": "", "log": "", "file": i.path, "out": ""} for i, other in same]
    for state, rows in (("failed", r.failed), ("kept", r.kept), ("note", r.notes)):
        for f in rows:
            items.append({"state": state, "name": f["name"], "folder": os.path.dirname(f["path"]), "why": f["why"][:600],
                          "key": f.get("key", ""), "a": f.get("a", ""), "class": f.get("class", ""), "log": f["log"],
                          "file": f.get("path", ""), "out": f.get("out", "")})
    for f in r.beside.public()["not"] if r.beside else ():
        items.append({"state": "note", "name": f["name"], "folder": next((os.path.dirname(x["path"]) for x in r.beside.rows if x["id"] == f["id"]), ""), "why": f["why"], "key": "res.beside_" + f["state"], "class": "safety_gate", "log": "",
                      "file": next((x["path"] for x in r.beside.rows if x["id"] == f["id"]), ""), "out": ""})
    return {"kind": "convert", **_asked(p), "end": time.time(), **({"beside": r.beside.public()["n"]} if r.beside else {}), "task": p.task, "above_any": r.above_any, **_border(), "opts": {**p.opts, "lanes": r.side()}, "at": time.time() - (r.finished - r.started),
            "spent": r.finished - r.started - r.paused_for, "from": p.source, "folder": p.out, **_places(r), "total": r.total,
            "ok": len(r.ok), "failed": sum(i.get("n", 1) for i in items if i["state"] == "failed"), "kept": len(r.kept), "skipped": len(r.skipped),
            "left": len(r.queue) + len(r.cut), "proven": len(r.proven), "cancelled": r.cancelled, "in": r.in_done,
            "out": r.out_done, "items": items, "logs": r.log_files()[:20], "unread": p.unread,
            "capped": p.capped, "put": getattr(p, "place", "")}


def _border():
    """Up to which distance a JXL was called a master when this was written (_copies)."""
    from . import convert

    return {"border": convert.MASTERS}


def _asked(p):
    """What was opened, and which kinds of it: for "do it again" (again.py), and to tell of a photo
    whether that conversion made something of it (converted.py)."""
    asked = getattr(p, "asked", None) or {}
    return {"asked": {**asked, "picked": asked["picked"][:PICKED], "picked_n": len(asked["picked"])}} if asked else {}


def begun(p, at):
    """What the note of a conversion says of it (begun.py), for the case that nobody sees its end. put: its
    word in the file of places (jxl_places.py: begin); "" for one that makes no JXLs of originals."""
    return {"kind": "convert", **_asked(p), "task": p.task, "above_any": p.above_any, **_border(), "opts": p.opts, "at": at, "from": p.source, "folder": p.out, **({"way": p.way} if p.way else {}), "total": len(p.todo), "put": getattr(p, "place", "")}


def of_killed(run, said, last):
    """The record of a conversion whose program was ended in the middle, by its note. said: how far it was then."""
    n = {k: said.get(k) if _number(said.get(k)) else 0 for k in ("ok", "failed", "kept", "skipped", "proven", "in", "out")}
    return {**run, **({"end": last} if _number(last) else {}), "spent": max(0.0, last - run["at"]) if _number(last) else 0.0, **n, "left": max(0, run["total"] - n["ok"] - n["failed"] - n["kept"] - n["skipped"]), "cancelled": True, "cut": True,
            "items": [], "logs": [], "unread": 0, "capped": False}


def last_folder(task, source):
    """{"folder", "n": 2 when all went into it, else None}: where the last conversion of this kind from this
    folder went, if it went by no mode that finds its own place. None when there was none."""
    same = lambda x: isinstance(x, str) and os.path.normcase(x).rstrip("\\/") == os.path.normcase(source).rstrip("\\/")
    r = next((r for r in reversed(runs()) if r["kind"] == "convert" and r.get("task") == task and same(r.get("from"))), None)
    n = r and (r["way"].get("n") if isinstance(r.get("way"), dict) else None)
    return {"folder": r["folder"], "n": n} if r and r["folder"] and n in (None, 2) else None


def _places(r):
    """The way it went, and which folders it wrote to: so that a wrong choice can be undone by hand."""
    made = list(dict.fromkeys(os.path.dirname(f) for f in r.outputs.values()))
    return {**({"way": r.plan.way} if r.plan.way else {}), **({"folders": sorted(made)[:3], "folders_n": len(made)} if len(made) > 1 else {})}


def last_way(task):
    """The mode of the last conversion of this kind; None when it had none."""
    r = next((r for r in reversed(runs()) if r["kind"] == "convert" and r.get("task") == task), None)
    w = r and r.get("way")
    from . import ways

    try:
        return ways.clean(w) if isinstance(w, dict) and isinstance(w.get("sub"), str) else None
    except Problem:
        return None


def of_step(name, r, folder):
    """The record of one preset, looked at or run, from the result of its step."""
    named = [{"state": "failed" if i["class"] in ("damaged", "unsupported") else "note", "name": os.path.basename(i["file"]),
              "folder": os.path.dirname(i["file"]), "why": i["why"][:600], "key": i.get("key", ""), "class": i["class"], "log": i.get("log") or r["log"],
              "file": i["file"], "out": ""} for i in r["items"]]
    keys = [k for k, x in (r.get("went") or {}).items()]
    for x, i in zip(named, r["items"]):              # which line of the list it is in
        x["line"] = next((k for k, n in (r.get("went") or {}).items() if n == i.get("row")), "")
    off, through = r.get("off") or 0, r["say"] in THROUGH
    return {**({"off": off, "of_rows": r.get("of_rows", 0), "units": r.get("units")} if off else {}), **({"lines": keys} if keys and (off or not through or r["say"] == "look") else {}),
            "kind": "run" if r["ran"] else "look", "task": name, "at": r["at"], "spent": r["spent"], "from": folder, "folder": "",
            "state": r["state"], "say": r["say"], "total": r["total"] if r["ran"] or r["state"] != "stopped" else None,
            **({"tour": r["tour"]} if r.get("tour") else {}), "logs": r.get("logs") or ([r["log"]] if r["log"] else []), "left_out": r.get("missed", left_out(r, r["folders"]))[:1000] if r["say"] == "part" else [],
            **({"calm": True} if r.get("calm") else {}), "said": r["said"][-3:], "noted": (r.get("noted") or [])[:12], **({"rule": r["rule"]} if r.get("rule") else {}), **{k: r[k] for k in COUNTED if r["ran"] and r.get(k)}, "slept": r.get("slept", 0), "full": r.get("full", ""), "items": named}


def of_cut(notes, cut):
    """A run whose window went away in the middle. Which photos were under way
    is not said: the log names them before they are in their folders."""
    return {"kind": "run", "task": cut["name"], "at": notes["at"], "spent": max(0.0, notes["beat"] - notes["at"]), "from": notes["folder"],
            "folder": "", "state": "cut", "say": "cut", "total": None, "logs": [cut["log"]] if cut["log"] else [], "left_out": [], "said": [],
            "row": cut["row"], "rows": cut["rows"], "place": cut.get("place", ""), "restart": cut["restart"], "items": []}


def of_over(routine, folder):
    """A run that ended before a step: which, and why."""
    o = routine.over
    after = routine.i + (1 if routine.steps[routine.i]["result"] else 0)      # a full drive: the step ran, the next one did not
    named = "" if after > routine.i and o.get("step") == routine.steps[routine.i]["name"] else o.get("step")      # (it ran, and something came into its way: the next one did not start)
    if not named and after >= len(routine.steps):
        return None
    return {"kind": "run", "task": named or routine.steps[after]["name"], "at": time.time(), "spent": 0.0, "from": folder, "folder": "",
            "state": "not_run", "say": "not_run", "total": None, "logs": [], "left_out": [], "said": [], "over": o, "items": []}


def of_aside(r, photos, folders, log, kit):
    """Originals set aside, or put back (aside.py): how many, and by name those that
    stayed. One that lies in neither place needs a look."""
    items = [{"state": "kept" if p["is"] == "stayed" else "failed", "name": os.path.basename(p["src"]), "folder": os.path.dirname(p["src"]), "why": p["words"][:600],
              "key": f"aside.why.{p['why']}" if p["is"] == "stayed" else "aside.why.untold" if p["is"] == "untold" else "aside.why.nowhere", "class": "", "log": "", "file": p["src"], "out": ""}
             for p in sorted(photos, key=lambda p: p["is"] == "stayed") if p["is"] in ("stayed", "missing", "untold")]
    return {**({"id": r["run"]} if r.get("run") else {}), "kind": "aside", "task": "aside", "at": r["at"], "spent": r["spent"], "from": kit, "folder": folders[0] if folders else "", "folders": folders[:3], "folders_n": len(folders), "where": [[i, f] for i, f in zip(r["ids"], folders)],
            **{k: r.get(k) for k in ("do", "ids", "of", "n", "size", "kinds", "stay", "before", "already", "missing", "elsewhere", "unknown", "untold", "head", "says", "stopped", "cut", "why_not")}, "logs": [log] if log else [], "items": items}


def of_press(x):
    """Finished JXLs that were put in order (in_order.py). Its list is kept in a folder of its own, by its number."""
    return {"kind": "in_order", "task": "in_order", "at": x["at"], "spent": x["spent"], "from": x["folder"], "folder": x["folder"], "items": [], "logs": [],
            **{k: x[k] for k in ("files", "wrote", "stayed", "right", "stopped", "cut", "broken")}, "press": x["id"], "unreached": x["n"].get("unreached", 0)}


def of_event(r, kit):
    """The folders of JXLs of an event got its new name, or why not (event_name.py): one line for each press."""
    items = [{"state": "kept", "name": os.path.basename(f), "folder": os.path.dirname(f), "why": "", "key": "ev.untold_one", "class": "", "log": "", "file": f, "out": ""} for f in r.get("names") or ()]
    aside = r.get("aside") or {}
    return {"kind": "event", "task": "event", "at": r["at"], "spent": r["spent"], "from": kit, "folder": next((s["folder"] for s in r.get("steps") or () if s.get("folder")), ""), "folders": (aside.get("folders") or [])[:3],
            "aside": aside.get("n", 0), "failed_notes": (r.get("notes") or {}).get("failed", 0), **{k: r.get(k) for k in ("a", "b", "old", "new", "done", "already", "changed", "why", "path", "s", "d", "blame", "line", "same", "lone", "not_told", "unfinished", "stopped", "finish")},
            "logs": [r["log"]] if r.get("log") else [], "items": items}


def _sign(i):
    """One photo and one reason; seen once is seen until the reason changes."""
    return "|".join((os.path.normcase(i.get("file") or i.get("name", "")), i.get("class") or i.get("key", ""),
                     i.get("state", "")))


def public():
    """The runs, newest first, and the photos that wait for a look. A later run
    over the same photo has the last word. Of a preset only its last look or run
    counts, if it went through every folder: what that one no longer names is
    solved. But what a run could not do is only solved by a run: a look does
    not try it. `open`: the presets whose last one did not come that far.
    One in which lines were off speaks for the lines that were on, and for no other."""
    d = paths.read_json(file())
    runs, seen = _runs(d)[::-1], set(_seen(d))
    wait, met, left = [], set(), []
    looked, done, last, named = _Lines(), _Lines(), _Lines(), _Lines()
    for r in runs:
        if r["kind"] == "in_order":                  # it solves nothing of a run, and its own list says what stayed
            continue
        if r["kind"] == "aside":                     # it solves nothing of a conversion, and stands for itself
            wait += [{**_shown(i), "run": r["id"], "n": n, "n_all": 1, "task": r["task"], "kind": r["kind"], "at": r["at"], "do": "look"}
                     for n, i in enumerate(r["items"]) if i.get("state") == "failed" and _sign(i) not in seen and not os.path.exists(i.get("file") or "")]
            continue
        if r["kind"] == "event":
            continue
        who, kit, own = (r.get("task"), r.get("from")), r["kind"] != "convert", r.get("lines")
        solved = kit and looked.has(who, own)
        undone = r["kind"] == "run" and not done.has(who, own)       # no later run went through it all
        was = lambda i: (kit and looked.has(who, [i["line"]] if i.get("line") else own), r["kind"] == "run" and not done.has(who, [i["line"]] if i.get("line") else own))
        items = [was(i) for i in r["items"]]
        if kit:
            if r["kind"] == "look" and r.get("state") == "stopped" or r.get("state") in ("off", "held"):
                continue
            if _through(r):
                looked.add(who, r)
                if r["kind"] == "run":
                    done.add(who, r)
                if (undone or not solved) and r.get("say") == "look" and not r["items"] and not named.has(who, own):
                    named.add(who, r)
                    left.append({k: r.get(k) for k in ("id", "task", "kind", "at", "state", "say", "total")})        # it counted an error and named none
            elif not solved and not last.has(who, own) and r.get("state") not in ("stopped", "cut", "not_run") and not r.get("calm"):
                left.append({k: r.get(k) for k in ("id", "task", "kind", "at", "state", "say", "left_out")})
            if r.get("state") not in ("stopped", "cut", "not_run"):
                last.add(who, r)
        for n, i in enumerate(r["items"]):
            (solved, undone), key, power = items[n], os.path.normcase(i.get("file") or ""), i.get("key") == "why.power"
            if solved and not power and not (undone and i.get("class") not in NOTHING):
                continue                             # (power: from older versions; no later run looks at that)
            if i.get("state") == "kept" or (kit, power, key) in met:      # left alone by a rule: nothing to do
                continue
            met.add((kit, power, key))
            if i.get("state") == "failed" and i.get("out") and os.path.exists(i["out"]):
                continue                             # it is there now: made by a later run
            if _sign(i) not in seen:
                c = i.get("class", "")
                wait.append({**_shown(i), "run": r["id"], "n": n, "n_all": i.get("n", 1), "task": r["task"], "kind": r["kind"], "at": r["at"],
                             "do": "look" if power else "again" if c in AGAIN else "nothing" if c in NOTHING else "look"})
    above = _copies
    return {"runs": [dict({k: v for k, v in r.items() if k not in ("items", "logs", "opts", "asked", "put", "border")}, **({"above_any": bool(above(r))} if r["kind"] == "convert" else {}),
                          notes=len(r["items"]) + (r.get("more") or 0), log=bool(r.get("logs"))) for r in runs],
            "wait": wait[:500], "wait_n": sum(w["n_all"] for w in wait), "calm_n": sum(w["n_all"] for w in wait if w["do"] == "nothing"), "open": left}


def _through(r):
    """Did this look or run go through all its folders? One of an older version says
    it only by its state ("ok": the wizard ended with 0)."""
    return r["say"] in THROUGH if "say" in r else r.get("state") in ("ok", "said")


class _Lines:
    """Of which lines of which preset something was heard already."""

    def __init__(self):
        self.d = {}                                  # (preset, folder) -> their keys; None: all of them

    def add(self, who, r):
        own = set(r.get("lines") or []) if r.get("off") else None
        old = self.d.get(who, set())
        self.d[who] = None if own is None or old is None else old | own

    def has(self, who, own):
        """own: the lines it is about; none named: about all of the preset."""
        d = self.d.get(who, set())
        return d is None or bool(own) and set(own) <= d


def _shown(i):
    return {k: i.get(k, "") for k in ("state", "name", "folder", "why", "key", "a", "class")} | {
        "file": bool(i.get("file")), "out": bool(i.get("out")) and i.get("state") != "failed", "log": bool(i.get("log"))} | (
        {"names": i["names"]} if i.get("names") else {})


def run(id_):
    for r in _runs(paths.read_json(file())):
        if r["id"] == id_:
            return r
    return None


def items(id_):
    r = run(id_)
    return [_shown(i) for i in r["items"]] if r else []


def mark(ids):
    """Seen: these photos leave the list ([(run, n), ...]; None: all of them)."""
    def put(d):
        by = {r["id"]: r for r in _runs(d)}
        got = [i for r in by.values() for i in r["items"]] if ids is None else \
            [by[r]["items"][n] for r, n in ids if r in by and 0 <= n < len(by[r]["items"])]
        d["seen"] = list(dict.fromkeys(_seen(d) + [_sign(i) for i in got]))[-SEEN:]
    paths.update_json(file(), put)


def clear():
    if jxl_places.start():                           # else it would not be known any more where the JXLs of these runs lie
        paths.update_json(file(), lambda d: {"runs": [], "seen": []})


# --- what the page asks of it (server.py) ------------------------------------------------------

def call_history(app, b):
    do = b.get("do")
    if do == "items":
        return {"items": items(str(b.get("run")))}
    if do == "seen":
        mark(None if b.get("all") is True else [(str(r), int(n)) for r, n in b.get("which") or []])
    elif do == "clear":
        clear()
    return public()


def _past(what):
    """A place that a run of the history, or one photo of it, names."""
    def find(app, b):
        r, n = run(str(b.get("run"))) or {"items": []}, b.get("n")
        i = r["items"][n] if type(n) is int and 0 <= n < len(r["items"]) else {}
        return {"log": i.get("log") or (r.get("logs") or [""])[0], "folder": r.get("folder"), "file": i.get("file"), "out": i.get("out")}[what]
    return find


def _cut_log(app, b):
    r = next((r for r in public()["runs"] if r.get("state") == "cut"), None)
    return ((run(r["id"]) or {}).get("logs") or [""])[0] if r else ""


CALLS = (Call("history", call_history),)
PLACES = (Place("past_log", _past("log"), "log"), Place("past_folder", _past("folder")), Place("past_file", _past("file"), "mark"),
          Place("past_result", _past("out"), "photo"), Place("cut", _cut_log, "log"))
