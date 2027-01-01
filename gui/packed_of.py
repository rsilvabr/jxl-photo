"""A child process: from which photos the JXLs of a folder were made, as the presets
that make them say it.

    packed_of.py FOLDER ROOT [[PRESET, NUMBER], ...]      JSON: {"pairs": {JXL: [PHOTO, ...]}, "told": [[PRESET, NUMBER], ...]}

FOLDER: the jxl-photo folder of the presets. NUMBER: a line of its list, from 1. The
answer is that of the scripts' own plan for each line (quick.py), for the results that
lie in ROOT or below it. Two photos of one name can stand for one JXL. A line that gives
no plan names nothing, and is not in "told": only of the lines there it can be said that they
have no photo for a JXL. It writes nothing; to tell which photos a line takes the script
may have to read marks in them.
"""
import contextlib
import importlib
import json
import logging
import os
import sys


def run(folder, root, wanted):
    import jxl_photo as w
    from gui import quick, toolkit
    logging.disable(logging.CRITICAL)
    for m in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor", "jxl_jpeg_transcoder"):
        importlib.import_module(m)
    quick.DOOR.close()
    manager, out, jobs, told = w.ConfigManager(), {}, {}, []
    with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
        saved = json.load(f)["presets"]
    below = quick.norm(root).rstrip(os.sep) + os.sep
    for name, n in wanted:
        with contextlib.suppress(Exception, quick.Closed):
            if name not in jobs:
                jobs[name] = quick.jobs(w, manager, w._preset_session(saved[name]))
            found = plan(w, quick, folder, jobs[name], n - 1)
            if found is None:
                continue
            src = quick.norm(jobs[name][2][n - 1][0])
            if not any((d + os.sep).startswith(src.rstrip(os.sep) + os.sep) for d in quick.TREE.bad):     # (a folder below it can't be read: a photo may lie there)
                told.append([name, n])
            for a, b in found:
                f = os.path.normcase(os.path.abspath(b))
                if f.startswith(below) and os.path.abspath(a) not in out.setdefault(f, []):
                    out[f].append(os.path.abspath(a))
    return {"pairs": out, "told": told}


def plan(w, quick, folder, jobs, i):
    """[(photo, its JXL)] of this line; None: nobody can say, its folder can't be listed or it gives no plan."""
    o, d, rows, menu = jobs
    src, dst, mode, wf, adv = rows[i]
    child = importlib.import_module(w._child_module(o, d))
    if quick.TREE.add(src):
        return None
    quick.TREE.want = {"tiff": {".tif", ".tiff"}, "jxl": {".jxl"}}.get(o, {".jpg", ".jpeg", ".jfif", ".jpe"})
    ns = w._child_plan_args(child, menu.build_child_cmd(os.path.join(folder, child.__name__ + ".py"), o, d, src, dst, mode, 1, wf, adv,
                                                        manifest=wf["mode"] == 99, quiet=True))
    if ns is None or ns.mode in (6, 7) and os.path.isfile(src):
        return None
    quick.DOOR.shut = False
    try:
        with quick.as_listed():
            return quick.pairs(w, child, ns, w._direction(o, d))
    finally:
        quick.DOOR.shut = True


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but the answer on stdout
    sys.dont_write_bytecode = True
    if not __package__:                              # from the sources: not this folder, whose names are the window's
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here] + [os.path.dirname(here)]
    sys.path.insert(0, folder)
    try:
        r = run(folder, sys.argv[2], json.loads(sys.argv[3]))
    except BaseException as e:
        r = {"error": f"{type(e).__name__}: {e}"[:400]}
    out.write(json.dumps(r) + "\n")
    out.flush()


if __name__ == "__main__":
    main()
