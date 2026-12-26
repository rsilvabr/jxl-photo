"""From a list to its photos: "See photos" on a row of Sync opens what its lines
read in the page Photos, and there some or all are chosen, compared or converted
as always. It switches nothing and writes nothing; whether the row is off makes
no difference. Which photos a line reads the scripts say (photos_of.py).
"""
import json
import os
import subprocess

from . import engine, lines, paths
from .calls import Call, Problem

PATIENCE = 180


def rows_of(t, name, keys):
    """(its preset, the numbers of the lines of these units, their folders); keys None: all of them."""
    p = t.by_name(name)
    if not p:
        raise Problem("sw.gone")
    unit, folder = t.units(p)
    some = [n for n, k in enumerate(unit, 1) if keys is None or unit[k] in keys]
    if not some or keys is not None and not set(keys) <= set(unit.values()):
        raise Problem("sw.gone")
    return p, some, [folder[u] for u in dict.fromkeys(unit.values()) if keys is None or u in keys]


def root_of(p, folders):
    """The folder the photos are shown under: that of the event, not its export folder."""
    markers = {r["marker"].lower() for r in p["rows"] if r["marker"]}
    tops = []
    for f in folders:
        f = os.path.dirname(f) if f.lower().endswith(lines.PHOTO) else os.path.normpath(f)
        tops.append(os.path.dirname(f) if os.path.basename(f).lower() in markers else f)
    try:
        return os.path.commonpath(tops)
    except ValueError:                               # two drives
        return tops[0]


def photos(t, p, numbers):
    """{"files", "gone", "unread"} of these lines."""
    rows = [p["rows"][n - 1] for n in numbers]
    if all(r["src"].lower().endswith(lines.PHOTO) for r in rows):          # a list of single photos: only these, and nobody has to be asked
        there = [r["src"] for r in rows if os.path.isfile(r["src"])]
        return {"files": there, "gone": [r["src"] for r in rows if r["src"] not in there], "unread": []}
    try:
        c = engine.Child(paths.child_command("photos_of") + [t.folder, p["name"], *map(str, numbers)], env=paths.toolkit_env(paths.logs_dir(), t.folder),
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            r = json.loads(c.p.communicate(timeout=PATIENCE)[0].decode("utf-8"))
        finally:
            c.kill()
    except subprocess.TimeoutExpired:
        raise Problem("see.slow")
    except (OSError, ValueError) as e:
        r = {"error": f"{type(e).__name__}: {e}"}
    if "files" not in r:
        raise Problem("see.failed", str(r.get("error"))[:300])
    return r


def call_see(app, b):
    """{name, keys}: the photos of these units of a preset, opened in Photos as another folder is."""
    keys, t = b.get("keys"), app.today
    if keys is not None and not (isinstance(keys, list) and keys and all(isinstance(k, str) for k in keys)):
        raise ValueError("keys")
    if app.run and app.run.busy:                     # as for any other photos (App.open_paths), but before anything is asked
        raise Problem("err.run_on")
    p, numbers, folders = rows_of(t, str(b.get("name")), keys)
    r = photos(t, p, numbers)
    if not r["files"]:
        raise Problem("see.gone" if r["gone"] else "see.unread" if r["unread"] else "see.empty", (r["gone"] or r["unread"] or folders)[0])
    return {**app.open_paths(r["files"], root_of(p, folders)), "gone": len(r["gone"]), "part": len(r["unread"])}


CALLS = (Call("see", call_see),)                     # (it reads, and changes nothing: also while Sync works)
