"""A child process: which TIFFs or JPEGs the presets of a jxl-photo folder read, and what
the next run of each would do with them.

    masters_of.py FOLDER      JSON: {"files": {PLACE: {"s": state, "by": [[PRESET, NUMBER, state], ...], "paths": [...], "doubt": yes or no}}, "bad": {PRESET: [origin, why, what]}, "past": [[where, when, by whom, why]]}

All presets are asked, also those that are no step, or that the window never starts:
a new date of the file would make their JXLs be made again just as well. NUMBER: the
line of its list that takes the file, from 1. PLACE is where the file really is, as the
wizard compares places (`_place`): one that two lists name in two ways (letter case, a
junction, subst, a share of this computer) is one file, and so are two that have one
number on the disk. paths: these ways. The states:

    none      nothing was made of it yet
    again     what there is is older than the TIFF: the next run makes it again
    there     what there is is up to date, and a new date of the TIFF would end that
    unknown   nobody can say: also where the folder of the JXLs can't be reached
    lone      there is one that no preset makes, so that none makes it again (on_disk.py)

Of a file that several lines read the last one of these holds, but that "there" is said of
it also when nobody can say all: its JXL is there. "doubt" then: another may lie where nobody
can look, and the option must not reach the file. bad: who can't be asked,
"list" (it is gone, or can't be read) or "away" (one of its folders is on a drive that is
not there): what these have made nobody can say, but for what lies on the disk, and
tagging.py says what follows from it. And who can't be asked of some of its files, which
are "unknown" then: "jxls" (the folder of its JXLs can't be reached) or "plan". past: where
Convert or Sync has put JXLs of some of these files, and that can't be asked now (converted.py).

The plan and the answer are the scripts' own (quick.py), also for a TIFF that is newer
but still has the bytes its JXL was made from: that one is up to date for them. While
the plan is made no photo can be opened, and nothing written; for that last question
the scripts read some.

Of a JPEG only "none", "there" and "unknown" are said, whatever the dates are: its JXL
gives back exactly the JPEG it was made from, and no later one takes its place.
"""
import contextlib
import importlib
import json
import logging
import os
import sys
from pathlib import Path

JPEG, TIFF = {".jpg", ".jpeg", ".jfif", ".jpe"}, {".tif", ".tiff"}
WORST = ("none", "again", "there", "unknown", "lone")


def run(folder):
    import jxl_photo as w

    from gui import converted, on_disk, presets, quick, toolkit
    from gui.engine import FORBIDDEN
    known = converted.known()                        # before any folder is looked into
    logging.disable(logging.CRITICAL)
    for m in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor", "jxl_jpeg_transcoder"):
        importlib.import_module(m)
    quick.DOOR.close()
    manager = w.ConfigManager()
    with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
        config = json.load(f)
    files, bad, places, made = {}, {}, {}, {}
    markers, named, others = {os.path.normcase(manager.config.export_marker or "")}, {"tiff": set(), "jpeg": set()}, (set(), set())

    def real(d):
        if d not in places:
            places[d] = w._place(d)
        return places[d]

    def place(f):
        """Where this file is; one that is a link is where it leads."""
        d, name = os.path.split(os.path.abspath(f))
        return w._common._real_key(f) if os.path.islink(f) else os.path.join(real(d), os.path.normcase(name))
    for name, saved in (config.get("presets") or {}).items():
        if not isinstance(saved, dict):
            continue
        p = presets._preset(w, folder, config, name, saved, FORBIDDEN)
        kind = p.get("origin")
        for r in p["rows"] if p.get("dest") == "jxl" else ():
            markers.add(os.path.normcase(r["marker"]))
            to = r["to"] or getattr(importlib.import_module(w._child_module(kind, "jxl")), "EXPORT_JXL_FOLDER", "")
            if r["mode"] in (6, 7) and to and kind in named:
                named[kind].add(to)
            if kind != "tiff" and r["mode"] in (6, 7):
                others[0].add(os.path.normcase(to))
            elif kind != "tiff" and r["mode"] in (0, 2) and r["dst"]:
                others[1].add(real(r["dst"]))
        if kind not in ("tiff", "jpeg", None):
            continue
        if not p["rows"]:
            if "today.why.empty" not in p["why"]:    # (an empty list reads nothing; one that is gone may have read anything)
                bad[name] = [kind, "list", (p.get("list") or {}).get("name") or ""]
            continue
        jobs = None
        with contextlib.suppress(Exception, quick.Closed):
            jobs = quick.jobs(w, manager, w._preset_session(saved))
        if jobs and [quick.norm(j[0]) for j in jobs[2]] != [quick.norm(r["src"]) for r in p["rows"]]:
            jobs = None                              # its list was written anew this instant
        for n, r in enumerate(p["rows"], 1):
            if quick.TREE.add(r["src"]):             # not there, or it can't be listed
                if not reached(r["src"]):
                    bad[name] = [kind, "away", os.path.splitdrive(r["src"])[0]]
                continue
            found = None
            with contextlib.suppress(Exception, quick.Closed):
                found = states(w, quick, folder, jobs, n - 1)
            if found is None:
                bad.setdefault(name, [kind, "plan", ""])
                found = dict.fromkeys(by_place(quick, r, kind), ("unknown", ""))
            for f, (s, to) in found.items():
                x = files.setdefault(place(f), {"s": "none", "by": [], "paths": [], "doubt": False})
                if to:
                    made.setdefault(place(f), set()).add(real(to))
                    if s == "unknown":
                        bad.setdefault(name, [kind, "jxls", to if os.path.exists(os.path.splitdrive(to)[0] + os.sep) else os.path.splitdrive(to)[0]])
                x["s"], x["doubt"] = max(x["s"], "none" if s == "unknown" else s, key=WORST.index), x["doubt"] or s == "unknown"
                x["by"].append([name, n, s])
                f = os.path.normpath(f)
                if f not in x["paths"]:
                    x["paths"].append(f)
    by_number(files, made)
    quick.DOOR.shut = False                          # what the JXLs say of themselves
    try:
        search = on_disk.Search(w, quick, reached, real, sorted(markers), named, others, known)
        on_disk.judge(search, files, made)
    finally:
        quick.DOOR.shut = True
    for x in files.values():
        if x["doubt"] and x["s"] in ("none", "again"):
            x["s"] = "unknown"
    return {"files": files, "bad": bad, "past": search.past.said()}


def by_number(files, made):
    """Two places with one number on the disk are one file: a way that nobody could follow, and
    then they become one here; or a file with two names (a hard link), and then both have the worse state."""
    same = {}
    for at, x in files.items():
        with contextlib.suppress(OSError, ValueError):
            st = os.stat(x["paths"][0])
            if st.st_ino:
                same.setdefault((st.st_dev, st.st_ino), []).append((at, st.st_nlink))
    for some in same.values():
        first, x = some[0][0], files[some[0][0]]
        worst, doubt = max((files[at]["s"] for at, _ in some), key=WORST.index), any(files[at].get("doubt") for at, _ in some)
        for at, names in some[1:]:
            if names > 1:
                files[at].update(s=worst, doubt=doubt)
                continue
            y = files.pop(at)
            x["by"] += y["by"]
            x["paths"] += y["paths"]
            made.setdefault(first, set()).update(made.pop(at, ()))
        x.update(s=worst, doubt=doubt)


_reached = {}


def reached(folder):
    """Can it be said what is in this folder? Yes when it is there, and when the way to it
    simply ends: a folder that nobody has made yet. Not on a drive or a share that is away,
    nor behind a link that leads nowhere."""
    d = os.path.abspath(folder)
    if d not in _reached:
        up = os.path.dirname(d)
        try:
            os.stat(d)
            _reached[d] = True
        except (FileNotFoundError, NotADirectoryError):
            _reached[d] = up != d and not os.path.lexists(d) and reached(up)
        except (OSError, ValueError):
            _reached[d] = False
    return _reached[d]


def states(w, quick, folder, jobs, i):
    """{file: (its state, the folder of its JXL)} of this line, by the script's own plan."""
    o, d, rows, menu = jobs
    if o == "jpeg":
        return packed(w, quick, folder, jobs, i)
    src, dst, mode, wf, adv = rows[i]
    child = importlib.import_module(w._child_module(o, d))
    quick.TREE.want = TIFF
    ns = w._child_plan_args(child, menu.build_child_cmd(os.path.join(folder, child.__name__ + ".py"), o, d, src, dst, mode, 1, wf, adv,
                                                        manifest=wf["mode"] == 99, quiet=True))
    if o != "tiff" or ns is None or ns.mode in (6, 7) and os.path.isfile(src):
        raise ValueError("no plan")
    n, was = len(quick.DOOR.refused), child.OVERWRITE
    if dst and mode in (0, 2):
        quick.TREE.add(dst)
    with quick.as_listed():
        all_ = quick.pairs(w, child, ns, w._direction(o, d))
    if len(quick.DOOR.refused) > n:
        raise ValueError("a photo would have to be opened")
    child.OVERWRITE = "smart" if ns.sync else True if ns.overwrite else was         # as its main() takes them
    try:
        outs, out, later = {os.path.normcase(b) for _, b in all_}, {}, []
        for a, b in all_:
            at = os.path.dirname(b)
            if not (quick.TREE.look(at) and reached(at)):
                out[a] = "unknown"
                continue
            there = [b] if os.path.lexists(b) else [x for x in quick._pages(child, at).get(quick._stem(os.path.normcase(b)), ()) if x not in outs]
            out[a] = _state(child, a, there)
            if out[a] == "again":
                later.append((a, there))
        if later and hasattr(child, "_mark_sync_same_bytes"):
            quick.DOOR.shut = False                  # it reads these TIFFs, and what their JXLs say of them
            try:
                child._mark_sync_same_bytes([(Path(a), Path(x)) for a, there in later for x in there], True)
            finally:
                quick.DOOR.shut = True
            out.update({a: _state(child, a, there) for a, there in later})
        return {a: (out[a], os.path.dirname(b)) for a, b in all_}
    finally:
        child.OVERWRITE = was


def packed(w, quick, folder, jobs, i):
    """The same of a line that reads JPEGs. Which of them it takes may be told only by
    marks inside them (a copy of a master is none): then the script may read these."""
    o, d, rows, menu = jobs
    src, dst, mode, wf, adv = rows[i]
    child = importlib.import_module(w._child_module(o, d))
    quick.TREE.want = JPEG
    ns = w._child_plan_args(child, menu.build_child_cmd(os.path.join(folder, child.__name__ + ".py"), o, d, src, dst, mode, 1, wf, adv,
                                                        manifest=wf["mode"] == 99, quiet=True))
    if ns is None or ns.mode in (6, 7) and os.path.isfile(src):
        raise ValueError("no plan")
    if dst and mode in (0, 2):
        quick.TREE.add(dst)
    quick.DOOR.shut = False
    try:
        with quick.as_listed():
            all_ = quick.pairs(w, child, ns, w._direction(o, d))
    finally:
        quick.DOOR.shut = True
    return {a: ("unknown" if not (quick.TREE.look(os.path.dirname(b)) and reached(os.path.dirname(b))) else "there" if os.path.lexists(b) else "none", os.path.dirname(b))
            for a, b in all_ if os.path.splitext(a)[1].lower() in JPEG}


def _state(child, a, there):
    if not there:
        return "none"
    return "there" if all(child._would_skip(Path(a), Path(x)) for x in there) else "again"


def by_place(quick, r, origin):
    """Where no plan can be made: every TIFF or JPEG of this line, too many rather than too few."""
    if os.path.isfile(r["src"]):
        return [r["src"]]
    quick.TREE.want = JPEG if origin == "jpeg" else TIFF
    return list(quick.TREE.under(r["src"]))


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but the answer on stdout
    sys.dont_write_bytecode = True
    if not __package__:                              # from the sources: not this folder, whose names are the window's
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here] + [os.path.dirname(here)]
    sys.path.insert(0, folder)
    try:
        r = run(folder)
    except BaseException as e:
        r = {"error": f"{type(e).__name__}: {e}"[:400]}
    out.write(json.dumps(r) + "\n")
    out.flush()


if __name__ == "__main__":
    main()
