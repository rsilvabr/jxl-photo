"""A child process: which photos some lines of a preset read.

    photos_of.py FOLDER PRESET NUMBER ...      JSON: {"files": [...], "gone": [...], "unread": [...]}

NUMBER: a line of its list, from 1. The answer is that of the jxl-photo folder's
own scripts, for the command its wizard would start (quick.py): a line that reads
one folder of each export folder gives these photos, and no others. Whether the
line is switched off, or its photos have their JXL already, makes no difference.
It opens no photo and writes nothing (quick.Door).
"""
import contextlib
import importlib
import json
import logging
import os
import sys


def run(folder, name, numbers):
    import jxl_photo as w

    from gui import lines, presets, quick, toolkit
    from gui.engine import FORBIDDEN
    logging.disable(logging.CRITICAL)
    for m in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor", "jxl_jpeg_transcoder"):
        importlib.import_module(m)
    quick.DOOR.close()
    manager = w.ConfigManager()
    with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
        config = json.load(f)
    saved = config["presets"][name]
    p = presets._preset(w, folder, config, name, saved, FORBIDDEN)
    jobs = None
    with contextlib.suppress(Exception, quick.Closed):
        jobs = quick.jobs(w, manager, w._preset_session(saved))
    if jobs and [quick.norm(j[0]) for j in jobs[2]] != [quick.norm(r["src"]) for r in p["rows"]]:
        jobs = None                                  # its list was written anew this instant
    out = {"files": [], "gone": [], "unread": []}
    for n in numbers:
        if not 0 < n <= len(p["rows"]):
            raise ValueError(f"no line {n}")
        r = p["rows"][n - 1]
        why = quick.TREE.add(r["src"])
        if why:
            out[why].append(r["src"])
            continue
        if any((b + os.sep).startswith(quick.norm(r["src"]).rstrip(os.sep) + os.sep) for b in quick.TREE.bad):
            out["unread"].append(r["src"])           # a part of it: what could be read is there all the same
        found = None
        for marks in (True, False) if jobs else ():  # with what the photos themselves say, where that needs no photo opened
            with contextlib.suppress(Exception, quick.Closed):
                found = planned(w, quick, folder, jobs, n - 1, marks)
                break
        out["files"] += by_place(lines, quick, p, r) if found is None else found
    out["files"] = list(dict.fromkeys(out["files"]))
    return out


def planned(w, quick, folder, jobs, i, marks):
    """The photos of the script's own plan for this line."""
    o, d, rows, menu = jobs
    src, dst, mode, wf, adv = rows[i]
    child = importlib.import_module(w._child_module(o, d))
    quick.TREE.want = {"tiff": {".tif", ".tiff"}, "jxl": {".jxl"}}.get(o, quick.PHOTOS)
    ns = w._child_plan_args(child, menu.build_child_cmd(os.path.join(folder, child.__name__ + ".py"), o, d, src, dst, mode, 1, wf, adv,
                                                        manifest=wf["mode"] == 99, quiet=True))
    if ns is None:
        raise ValueError("no plan")
    ns.input, n = quick.Listed(ns.input), len(quick.DOOR.refused)
    with quick.as_listed(), w._with_child_marker(child, *w._child_plan_globals(ns, w._direction(o, d))):
        found = [str(a) for a, _ in child._planned_pairs(ns, read_markers=marks)]
    if marks and len(quick.DOOR.refused) > n:
        raise ValueError("a photo would have to be opened")
    return found


def by_place(lines, quick, p, r):
    """Where the wizard makes no plan (a preset only for its own menu): the
    photos of its kind below the folder, in an export folder only those the line names."""
    quick.TREE.want = {"tiff": {".tif", ".tiff"}, "jxl": {".jxl"}, "jpeg": {".jpg", ".jpeg", ".jfif", ".jpe"}, "png": {".png"}}.get(p.get("origin"), quick.PHOTOS)
    inside = lambda f: r["mode"] != 7 or lines._in_export(quick.norm(f), lines.norm(r["marker"]), lines.norm(r["from"])) is True
    if os.path.isfile(r["src"]):
        return [r["src"]]
    return [f for f in quick.TREE.under(r["src"]) if inside(f)]


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but the answer on stdout
    sys.dont_write_bytecode = True
    if not __package__:                              # from the sources: not this folder, whose names are the window's
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here] + [os.path.dirname(here)]
    sys.path.insert(0, folder)
    try:
        r = run(folder, sys.argv[2], [int(n) for n in sys.argv[3:]])
    except BaseException as e:
        r = {"error": f"{type(e).__name__}: {e}"[:400]}
    out.write(json.dumps(r) + "\n")
    out.flush()


if __name__ == "__main__":
    main()
