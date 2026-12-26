"""Where the lines of a preset read and where they write, as the scripts and the
wizard of the jxl-photo folder say it: what Sync needs to know before anything may
change its place (lines.tied). Part of the child that reads the presets (presets.py).

No rule of the scripts is written here a second time. Each line is asked with the
command its wizard would start, about photos that do not exist (`_planned_output`): in
its folder, below it, and in an export folder below it. From the answers follow its
**regions**, each wide enough for every photo that may ever lie there:

    [folder, "", "", ""]            all that lies in this folder and below it
    [folder, name, marker, ""]      below this folder, and there only what lies in
                                    `name` in the first export folder on the way
    [folder, "", "", stem]          in this folder itself, the file of this name
                                    (without its ending), and stem_...: its pages

A folder stands there as the list has it, and, where that is another one, by its real
place as the wizard tells it (`_place`: a junction, subst, a share of this computer).
A line that can't be asked has None, and nobody may say anything of it.
"""
import contextlib
import json
import os

PHOTO = (".jxl", ".jpg", ".jpeg", ".jfif", ".jpe", ".png", ".tif", ".tiff")
KIND = {"tiff": ".tif", "jxl": ".jxl", "jpeg": ".jpg", "png": ".png"}
A, B, OTHER = "~a", "~b", "~other"                   # folders nobody has
norm = lambda p: os.path.normcase(os.path.abspath(p))


def add(w, presets_, saved):
    """Gives each preset that can be used "reach" ([{"in", "out"} or None], a line
    each) and "marks" ({marker: [the names in all these folders that are export
    folders by it]}). saved: {name: the preset as it is saved}."""
    from gui import quick
    marks, some = {}, []
    try:
        quick.DOOR.close()                           # from here on this process opens no photo and writes nothing
        manager = w.ConfigManager()
    except (Exception, quick.Closed):
        return
    for p in presets_:
        if p["why"] or not p["rows"]:
            continue
        with contextlib.suppress(Exception, quick.Closed):
            jobs = quick.jobs(w, manager, w._preset_session(saved[p["name"]]))
            if jobs and [quick.norm(j[0]) for j in jobs[2]] == [quick.norm(r["src"]) for r in p["rows"]]:
                p["reach"] = of(w, jobs, marks)
                some.append(p)
    names = {x for p in some for r in p["reach"] if r for g in (*r["in"], *r["out"]) for x in g[0].split(os.sep)}
    for m in marks:
        marks[m] = sorted(x for x in names if w._common._marker_matches(x, m))
    for p in some:
        p["marks"] = marks


def of(w, jobs, marks):
    """The regions of each line, in the order of the list. Photos of one folder that go
    the same way are asked once."""
    import importlib
    o, d, rows, menu = jobs
    child, known, out = importlib.import_module(w._child_module(o, d)), {}, []
    options = (rows[0][3].get("manifest_row_options") if rows else None) or [None] * len(rows)
    for (src, dst, mode, wf, adv), own in zip(rows, options):
        folder, name = os.path.split(src)
        stem, end = os.path.splitext(name)
        one = end.lower() in PHOTO and not os.path.isdir(src)
        key = json.dumps([folder if one else src, end.lower() if one else "", dst, mode, own], sort_keys=True, default=str)
        if one and key in known:
            out.append(known[key] and {"in": [[*g[:3], os.path.normcase(stem)] for g in known[key]["in"]], "out": [[*g[:3], os.path.normcase(stem)] for g in known[key]["out"]]})
            continue
        try:
            ns = w._child_plan_args(child, menu.build_child_cmd(child.__name__ + ".py", o, d, src, dst, mode, 1, wf, adv, manifest=wf["mode"] == 99, quiet=True))
            r = None if ns is None else ask(w, child, ns, w._direction(o, d), src, one, end if one else KIND[o], marks)
        except (Exception, SystemExit):
            r = None
        if one and not (r and (getattr(ns, "rename_from", None) or any(g[3] != os.path.normcase(stem) for g in r["out"]))):        # (with a rename in it each name goes its own way)
            known[key] = r
        out.append(r)
    return out


def ask(w, child, ns, direction, src, one, end, marks):
    """The regions of one line. ns: the script's own reading of its command."""
    import inspect

    from gui import quick
    routes = [{"lossless": True}, {"lossless": False}] if "lossless" in inspect.signature(child._planned_output).parameters else [{}]      # which way a JPEG goes only the photo itself may tell
    was, quick.TREE = quick.TREE, quick.Tree()
    if one:
        quick.TREE.files[os.path.normcase(src)] = None
    else:
        quick.TREE.dirs[quick.norm(src)] = ([], [])
    ns.input = quick.Listed(ns.input)
    both = lambda some: [[f, *g] for f, *g in dict.fromkeys((f, *g) for p, *g in some for f in (norm(p), w._place(p)))]
    try:
        with w._with_child_marker(child, *w._child_plan_globals(ns, direction)):
            marker = (getattr(child, "EXPORT_MARKER", "") or "").lower() if ns.mode in (6, 7) else ""

            def goes(folder, name="~x"):
                """The results of a photo in this folder, as the script plans them."""
                with quick.as_listed():
                    return [str(x) for x in (child._planned_output(quick.Listed(os.path.join(folder, name + end)), ns, **k) for k in routes) if x is not None]
            if one:
                folder, stem = os.path.split(os.path.splitext(src)[0])
                res = goes(folder, stem)
                if direction.endswith("2tiff"):      # the pages of one scan become one TIFF, under the name of another of them
                    return {"in": both([(folder, "", "", os.path.normcase(stem))]), "out": both((os.path.dirname(x), "", "", "") for x in res)}
                return {"in": both([(folder, "", "", os.path.normcase(stem))]) if res else [], "out": both((os.path.dirname(x), "", "", os.path.normcase(os.path.splitext(os.path.basename(x))[0])) for x in res)}
            name = _sub(w, child) if ns.mode == 7 else ""
            at = lambda *way: os.path.join(src, *way)
            # In the folder and below it, where no export folder comes on the way: one around it may count.
            plain = {x: goes(at(*x)) for x in ((), (A,), (A, B), *(((name,), (name, A), (name, A, B)) if name else ()))}
            into, outs = [], [os.path.dirname(x) for some in plain.values() for x in some]
            if any(plain[x] for x in ((), (A,), (A, B))):
                into.append((src, "", "", ""))
            elif outs:
                into.append((at(name), "", "", ""))
            written = [(os.path.commonpath(outs), "", "", "")] if outs else []
            if marker and (not outs or _export_below(w, src, marker)):
                marks.setdefault(marker, [])
                below, named = {}, set()
                for top in ((), (A,), (A, B)):
                    for x in ((), (OTHER,), (OTHER, A), *(((name,), (name, A)) if name else ())):
                        below[top, x] = goes(at(*top, marker, *x))
                        for f in below[top, x]:
                            way, base = os.path.dirname(f).split(os.sep), at(*top, marker).split(os.sep)
                            same = [os.path.normcase(z) for z in way[:len(base)]] == [os.path.normcase(z) for z in base] and len(way) > len(base)
                            named.add(os.path.normcase(way[len(base)]) if same and way[len(base)] not in (A, B, OTHER) else "")
                if any(r for (_, x), r in below.items() if x[:1] != (name,) or not name):
                    into.append((src, "", "", ""))
                elif any(below.values()):
                    into.append((src, os.path.normcase(name), marker, ""))
                written += [(src, n, marker, "") if n else (os.path.commonpath([os.path.dirname(f) for r in below.values() for f in r]), "", "", "") for n in sorted(named)]
            return {"in": both(into), "out": both(written)}
    finally:
        quick.TREE = was


def _export_below(w, src, marker):
    """Is there an export folder below this one, which lies in one itself? Then its photos
    go by that one. Asked of the disk, and what can't be read or is too much is a yes.
    Originals set aside are passed over, as the scripts pass over them."""
    from gui import paths
    seen, left, todo = 0, 50000, [src]
    while todo:
        d = todo.pop()
        if paths.is_aside(d):
            continue
        try:
            with os.scandir(d) as it:
                for e in it:
                    seen += 1
                    if e.is_dir():
                        if w._common._marker_matches(os.path.normcase(e.name), marker):
                            return True
                        todo.append(e.path)
        except FileNotFoundError:
            continue
        except OSError:
            return True
        if seen > left:
            return True
    return False


def _sub(w, child):
    """The one folder of each export folder that mode 7 takes, as the script reads it ("": all of them)."""
    return next((getattr(child, n) for n in w._CHILD_SUBFOLDER_GLOBALS if hasattr(child, n)), "") or ""
