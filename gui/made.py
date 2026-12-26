"""What this window keeps of the routines that were made in it, and of the
presets it may run without a steps file of the user's (routines.json):

    {"schema": 1, "folders": {folder: {
        "steps": [{"preset": NAME}],       what may run, in the form of today_steps.json. Each
                                           was put there by the user: a routine made (make.py),
                                           or "let it run from here"
        "made": {id: {"name", "source", "at", "parts": [
            {"preset", "sum", "list", "task", "output"}]}},    sum: jxl-photo's own, of the preset as it was made
        "past": [{"task", "source", "output"}],                result folders of routines that were forgotten
        "half": {id: {"name", "source", "at", "new": [folder], "parts": [
            {"preset", "sum", "list", "task", "source", "output", "recipe"}]}}}}}

"half" is a routine that is being made: noted before its first preset is written,
and only at its end moved to "steps" and "made". Whoever finds one while nobody is
at it has found a making that was cut (a kill, no power, a full disk). Nothing of it
runs, its presets are shown nowhere, and it can be forgotten. sum and list are ""
until jxl-photo has answered; what it wrote until then is known by its folders. new:
the folders that were not there. Without such a one the word is left out, as it was
before there were any.

The presets themselves are jxl-photo's: they stand in its own file, written by
its own command, and its menu shows them. A preset that is not as it was made is
the user's from then on: it is shown and asked like any other.

Without this file, or with one that can't be read, nothing of it runs: the
presets are there and are only looked at, until the user says otherwise. It is
written whole or not at all.
"""
import copy
import csv
import json
import os
import threading
import time
from pathlib import Path

from . import lines, paths, presets, toolkit

SCHEMA = 1
MOST = 60                                            # steps of one folder, twenty routines
PAST = 200
_pen = threading.Lock()


class Unread(Exception):
    """What was noted can't be told."""


class NotWritten(Exception):
    """The file could not be written: everything is as it was."""


def file():
    return paths.data_dir() / "routines.json"


def lists_dir():
    """The folder lists of the routines made here, one line each: jxl-photo's command writes them."""
    return paths.data_dir() / "lists"


def own_lists():
    """Those with many lines (lists.py), a folder of their own: each list in it is this window's by its
    place. What lies right in lists_dir() are the routines', which a making that was cut is told by."""
    return lists_dir() / "own"


# What a preset of a list does, by the word jxl-photo's command has for it.
_TASK = {("tiff", "jxl"): "archive_tiff", ("jpeg", "jxl"): "archive_jpeg", ("jxl", "jxl"): "derive_jxl"}
_WAY = {task: "2".join(way) for way, task in _TASK.items()}


def ours(p):
    """The kind of work of a preset whose list was made in this window (lists.py), else ""."""
    f = (p.get("list") or {}).get("path") or ""
    if not f or p.get("made") or lines.norm(os.path.dirname(f)) != lines.norm(str(own_lists())):
        return ""
    return _TASK.get((p.get("origin"), p.get("dest")), "other")


def _nothing():
    return {"steps": [], "made": {}, "past": [], "half": {}}


def _load():
    """{folder: its entry}, {} when there is no file."""
    try:
        d = paths.load_json(file())
    except (OSError, ValueError, RecursionError) as e:
        raise Unread(str(e)[:200])
    if not d and not file().exists():
        return {}
    if d.get("schema") != SCHEMA or type(d["schema"]) is not int or not isinstance(d.get("folders"), dict) or not all(map(_is_entry, d["folders"].values())):
        raise Unread("not a file this version knows")
    return {k: {**_nothing(), **e} for k, e in d["folders"].items()}


def _is_entry(e):
    text = lambda x, *ks: isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k] for k in ks)
    if not isinstance(e, dict) or set(e) - {"half"} != {"steps", "made", "past"} or not isinstance(e.get("half", {}), dict) or not isinstance(e["steps"], list) or not isinstance(e["made"], dict) or not isinstance(e["past"], list):
        return False
    return len(e["steps"]) <= MOST and all(text(s, "preset") and set(s) == {"preset"} and not s["preset"].startswith("-") for s in e["steps"]) and \
        all(text(r, "name", "source") and isinstance(r.get("parts"), list) and all(text(p, "preset", "sum", "list", "task", "output") for p in r["parts"]) for r in e["made"].values()) and \
        all(text(x, "task", "source", "output") for x in e["past"]) and all(map(_is_half, e.get("half", {}).values()))


def _is_half(r):
    text = lambda x, ks, empty=(): isinstance(x, dict) and all(isinstance(x.get(k), str) and (x[k] or k in empty) for k in (*ks, *empty))
    return text(r, ("name", "source")) and type(r.get("at")) in (int, float) and all(isinstance(r.get(k), list) for k in ("new", "parts")) and all(isinstance(f, str) for f in r["new"]) and \
        all(text(p, ("preset", "task", "source", "output"), ("sum", "list")) and isinstance(p.get("recipe"), dict) for p in r["parts"])


def _key(folder):
    return os.path.normcase(toolkit.known_as(folder))


def of(folder):
    """The entry of one jxl-photo folder; Unread."""
    return _load().get(_key(folder)) or _nothing()


def known(folder):
    """(the entry, ""), or (an empty one, why it can't be read)."""
    try:
        return of(folder) if folder else _nothing(), ""
    except Unread as e:
        return _nothing(), str(e) or "unread"


def steps(folder):
    """What may run by this file, as toolkit.steps() has them. Nothing that can't be read runs."""
    return [{"preset": s["preset"], "first": None} for s in known(folder)[0]["steps"]]


def change(folder, do):
    """do(entry): changes it in place. The file is read again under a lock of all
    windows. One that can't be read as such a file is put aside, under another
    name beside it, and a new one begun: only ever at a press of the user's; one
    that can't be opened now is left alone."""
    f = file()
    with _pen:
        try:
            import msvcrt
            f.parent.mkdir(parents=True, exist_ok=True)
            with open(f.with_suffix(".lock"), "a+b") as lock:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)              # waits up to 10 s
                try:
                    folders = _load()
                except Unread:
                    f.read_bytes()                   # an OSError: another program holds it, and it may be good
                    os.replace(f, _free(f.with_name(time.strftime("routines_%Y%m%d_%H%M%S_old.json"))))
                    folders = {}
                e = copy.deepcopy(folders.get(_key(folder)) or _nothing())
                do(e)
                e["past"] = e["past"][-PAST:]
                if not _is_entry(e):
                    raise ValueError("not an entry")
                plain = lambda x: {k: v for k, v in x.items() if v or k != "half"}
                _write(f, {"schema": SCHEMA, "folders": {k: plain(x) for k, x in {**folders, _key(folder): e}.items()}})
                return e
        except OSError as x:
            raise NotWritten(str(x)[:200])


def _free(f):
    n, out = 1, f
    while out.exists():
        n += 1
        out = f.with_name(f"{f.stem}_{n}{f.suffix}")
    return out


def _write(f, d):
    new = Path(f).with_suffix(f".{os.getpid()}.new")
    try:
        with open(new, "w", encoding="utf-8") as t:
            json.dump(d, t, ensure_ascii=False)
            t.flush()
            os.fsync(t.fileno())
        for n in range(20):
            try:
                return os.replace(new, f)
            except PermissionError:                  # another window reads it this instant
                if n == 19:
                    raise
                time.sleep(0.02)
    except OSError:
        new.unlink(missing_ok=True)
        raise


# --- what a making that was cut has left ---------------------------------------------------------

def written(folder, part, entry):
    """(its preset, the sum of that, its lists): what there is of one part of a
    making that was cut. As long as jxl-photo's answer was not noted the list is
    known by its one line, for nobody else has one from this folder to that one for this
    kind of work (TIFFs and JPEGs can go to one folder), and the preset by its list. ("", "", ..): there is none, or somebody has given it
    another recipe since: then it is theirs."""
    if part["sum"]:
        return part["preset"], part["sum"], [part["list"]]
    others = {lines.norm(p["list"]) for some in (entry["made"], entry["half"]) for r in some.values() for p in r["parts"]}
    ours = [str(f) for f in sorted(lists_dir().glob("*.csv")) if lines.norm(str(f)) not in others and _leads(f) in [(lines.norm(part["source"]), lines.norm(part["output"]), way) for way in (_WAY.get(part["task"]), None)]]
    try:
        with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
            saved = json.load(f).get("presets") or {}
        for n, s in saved.items():
            if lines.norm(s.get("last_manifest_path") or "") in map(lines.norm, ours):
                same = all(s.get("last_" + k) == v for k, v in part["recipe"].items())
                return (n, presets.whole(n, s), ours) if same else ("", "", [f for f in ours if lines.norm(f) != lines.norm(s["last_manifest_path"])])
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError, AttributeError) as e:
        raise Unread(str(e)[:200])
    return "", "", ours


def _leads(f):
    """(from, to, "tiff2jxl") of a list of one line, as jxl-photo's command writes it."""
    try:
        with open(f, encoding="utf-8-sig", newline="") as t:
            head, row = csv.reader(t)
        d = dict(zip(head, row))
        return lines.norm(d["Source"]), lines.norm(d["Destination"]), d.get("Direction")
    except (OSError, ValueError, KeyError, csv.Error):
        return None


def hidden(folder, entry, found):
    """The names of the presets (found: as they are read) that belong to such a making."""
    out, sums = set(), {p["name"]: p.get("sum") for p in found}
    for r in entry["half"].values():
        for part in r["parts"]:
            try:
                n, s, _ = written(folder, part, entry)
            except Unread:
                continue
            if n and sums.get(n) == s:
                out.add(n)
    return out


# --- which of the presets are of a routine -------------------------------------------------------

def mark(folder, presets, entry=None):
    """Each preset that is as this window made it gets "made": {id, name, source,
    task, output}. One that somebody has changed since is not marked."""
    e = known(folder)[0] if entry is None else entry
    at = {p["preset"]: (i, r, p) for i, r in e["made"].items() for p in r["parts"]}
    for p in presets:
        i, r, part = at.get(p["name"], ("", {}, {}))
        p["made"] = {"id": i, "name": r["name"], "source": r["source"], "task": part["task"], "output": part["output"]} if part and part["sum"] == p.get("sum") else None
    return presets
