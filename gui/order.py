"""In which order Sync does its work, where the user has changed that: the steps,
the lines of a list, and folder by folder instead of step by step. The window's
own file (order.json), by jxl-photo folder; today_steps.json and the lists are
never written.

    {"schema": 1, "folders": {folder: {
        "steps": {"file": [presets], "order": [presets]},     file: what today_steps.json said when a step was moved
        "lines": {preset: {"list": [units], "order": [units]}},     list: the order its list had then
        "by_folder": false, "places": [folders]}}}           all of one folder, then the next; and which first

An order changes when something is made, never what: nothing can be moved past
another that it needs (`arranged`, and today.py: `must`). So a file that can't be
read costs nothing: then the order is that of the steps file and the lists.
"""
import os

from . import paths

SCHEMA = 1


class NotWritten(Exception):
    """The file could not be written: everything is as it was."""


def file():
    return paths.data_dir() / "order.json"


def stamp():
    try:
        s = os.stat(file())
        return s.st_mtime_ns, s.st_size, s.st_ino
    except OSError:
        return None


def _names(x):
    return x if isinstance(x, list) and all(isinstance(n, str) for n in x) and len(set(x)) == len(x) else None


def _pair(x, was):
    ok = isinstance(x, dict) and _names(x.get(was)) is not None and _names(x.get("order")) is not None
    return {was: x[was], "order": x["order"]} if ok else None


def _entry(e):
    """What of an entry can be used; the rest is left out."""
    e = e if isinstance(e, dict) else {}
    some = {n: _pair(x, "list") for n, x in e["lines"].items()} if isinstance(e.get("lines"), dict) else {}
    return {"steps": _pair(e.get("steps"), "file"), "lines": {n: x for n, x in some.items() if x},
            "by_folder": e.get("by_folder") is True, "places": _names(e.get("places")) or []}


def read(folder):
    """What the user has changed for this jxl-photo folder."""
    try:
        d = paths.load_json(file())
    except (OSError, ValueError, RecursionError):
        d = {}
    here = d.get("folders") if d.get("schema") == SCHEMA else None
    return _entry(here.get(os.path.normcase(folder)) if isinstance(here, dict) else None)


def change(folder, do):
    """do(entry): changes it in place. All of it is written, or nothing. A file
    of a later version is left as it is."""
    later = []

    def put(d):
        if d.get("schema") not in (None, SCHEMA):
            later.append(1)
            return d
        folders = d.get("folders") if isinstance(d.get("folders"), dict) else {}
        e = _entry(folders.get(os.path.normcase(folder)))
        do(e)
        return {"schema": SCHEMA, "folders": {**folders, os.path.normcase(folder): e}}
    if not paths.update_json(file(), put) or later:
        raise NotWritten()


# --- nothing here reads or writes a file ---------------------------------------------------------

def merged(now, order):
    """These names in the user's order. One the user never saw comes right after
    the one it stands behind of itself."""
    out = [n for n in order if n in set(now)]
    for i, n in enumerate(now):
        if n not in out:
            out.insert(out.index(now[i - 1]) + 1 if i else 0, n)
    return out


def same_way(now, was):
    """Do those that are in both stand in the same order?"""
    both = set(now) & set(was)
    return [n for n in now if n in both] == [n for n in was if n in both]


def arranged(wanted, must):
    """These names in the wanted order, as far as that is allowed. must: pairs
    (a, b): a comes before b. None: they need each other."""
    out, left = [], list(wanted)
    first = {}
    for a, b in must:
        if a != b:
            first.setdefault(b, set()).add(a)
    while left:
        n = next((n for n in left if not first.get(n, set()) & set(left)), None)
        if n is None:
            return None
        left.remove(n)
        out.append(n)
    return out


def broken(order, must):
    """The first of the pairs (a, b, ..) that this order turns round, or None."""
    at = {n: i for i, n in enumerate(order)}
    return next((m for m in must if m[0] in at and m[1] in at and at[m[0]] > at[m[1]]), None)
