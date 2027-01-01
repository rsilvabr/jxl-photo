"""A child process: the quick look of Sync, by names and dates only.

    quick.py FOLDER PRESET ...      JSON, a line for each word; the last one is {"result": ...}

Each folder of the library is listed once. Which photos a line of a preset
takes, where each result goes, and whether it is older than its photo: all that
is asked of the jxl-photo folder's own wizard and scripts, for the command the
wizard would start. They are handed paths that answer from the listing
(`Listed`), so there is no second copy of their rules here.

It opens no photo and writes nothing, whoever asks for it (`Door`). A line that
can't be answered without opening a photo is left to the complete look.
"""
import contextlib
import importlib
import json
import logging
import os
import re
import stat
import sys
import time
from pathlib import Path

PHOTOS = {".tif", ".tiff", ".jxl", ".jpg", ".jpeg", ".jfif", ".jpe", ".png"}
# What Capture One makes for itself inside a folder "CaptureOne". Beside it only the folders of
# originals set aside are passed over (paths.is_aside).
QUIET = re.compile(r"cache|settings\d*", re.I)
MOST = 200                                           # paths that are named
LINK = 0x20000000                                    # the bit of a reparse tag that says: this name stands for another place
_stat = os.stat                                      # the disk's own answer, also while as_listed() is at it


# --- the door --------------------------------------------------------------------------

class Closed(BaseException):
    """Somebody wanted to open a photo, or to change something. Not an Exception:
    no "except Exception" on the way may take it for a photo that can't be read."""


class Door:
    """Refuses, for this whole process: to open a photo, to write, delete, rename
    or date anything, and to start a program."""
    ACTS = {"os.chflags", "os.chmod", "os.chown", "os.link", "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.symlink", "os.truncate",
            "os.utime", "os.setxattr", "os.removexattr", "os.startfile", "os.startfile/2", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
            "subprocess.Popen", "tempfile.mkstemp", "tempfile.mkdtemp", "sqlite3.connect"}
    WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def __init__(self):
        self.shut, self.refused = False, []

    def close(self):
        self.shut = True
        sys.addaudithook(self._hear)

    def _hear(self, event, args):
        if self.shut and (event in self.ACTS or event.startswith(("shutil.", "_winapi.")) or event == "open" and self._bad(*args[:3])):
            self.refused.append(f"{event} {args[:1]}"[:300])
            raise Closed(event)

    def _bad(self, path, mode, flags):
        if isinstance(path, int):
            return False
        name = os.path.basename(os.fsdecode(path)).split(":")[0].rstrip(". ")            # Windows takes "a.tif." and "a.tif::$DATA" for a.tif
        return bool(set(mode or "") & set("wax+")) or bool((flags or 0) & self.WRITES) or \
            os.path.splitext(name)[1].lower() in PHOTOS


DOOR = Door()


# --- the listing -------------------------------------------------------------------------

def norm(p):
    return os.path.normcase(os.path.normpath(p))


def _paths():
    from gui import paths                            # (from the sources only main() puts it within reach)
    return paths


class Tree:
    """The folders as they were listed, each once: photos with their dates, the
    folders below, and what could not be listed."""

    def __init__(self, news=lambda: None):
        self.files, self.dirs = {}, {}               # {photo: its stat}, {folder: (photos, folders)}; keys as norm()
        self.bad, self.quiet, self.links, self.promised, self.absent = {}, set(), set(), set(), set()
        self.real, self.want, self.news = {}, PHOTOS, news
        self.linked = set()                          # the folders that are links themselves, as norm(): modes 6 and 7 enter none
        self.signs = {}                              # {folder: the symbolic links in it that are no photos}: no mode enters one, and the modes 6 and 7 name them

    def add(self, root):
        """A folder and all below it, or the folder of one photo: "" when it is
        listed, else "gone" or "unread"."""
        root = str(Path(root))                       # as the scripts write it: with a doubled separator left in it no photo would be found
        try:
            if _paths().in_aside(os.path.realpath(root)):
                return ""                            # originals set aside are no photos of the library
            if stat.S_ISREG(os.stat(root).st_mode):
                return "" if self.look(os.path.dirname(root)) else "unread"
        except (FileNotFoundError, NotADirectoryError):
            return "gone"
        except (OSError, ValueError):
            return "unread"
        todo = [(root, os.path.realpath(root))]
        while todo:
            d, real = todo.pop()
            if norm(d) in self.dirs or norm(d) in self.bad:
                continue
            todo += reversed([(b, r) for b, r in self._list(d, real) if r])          # in the order the scripts walk
        return "unread" if norm(root) in self.bad else ""

    def look(self, folder):
        """One folder, and not below it: where results go outside the lists' own
        folders. False when nobody can say what is in it."""
        k = norm(folder)
        if k not in self.dirs and k not in self.bad and k not in self.absent:
            try:
                os.stat(folder)
            except (FileNotFoundError, NotADirectoryError):
                self.absent.add(k)
            except (OSError, ValueError):
                self.bad[k] = folder
            else:
                self._list(folder, os.path.realpath(folder))
        return k not in self.bad

    def _list(self, d, real):
        """The folders below d: [(path, real path)]; no real path where one is not entered."""
        k, here, below, signs, inside = norm(d), [], [], [], os.path.basename(d).lower() == "captureone"
        try:
            with os.scandir(os.path.join(d, "")) as it:      # (as the scripts do: jxl_photo_common.py, _listed_below)
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        if inside and QUIET.fullmatch(e.name):
                            self.quiet.add(norm(e.path))
                            continue
                        if _paths().is_aside(e.path):
                            continue
                        r = os.path.join(real, e.name)
                        if e.stat(follow_symlinks=False).st_reparse_tag & LINK:
                            self.linked.add(norm(e.path))
                        if e.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                            r = os.path.realpath(e.path)                             # a junction; one to a folder around it is a circle
                            r = "" if _paths().in_aside(r) or (norm(real) + os.sep).startswith(norm(r).rstrip(os.sep) + os.sep) else r
                        below.append((e.path, r))
                    elif os.path.splitext(e.name)[1].lower() in PHOTOS:
                        link = e.is_symlink()
                        if link and not e.is_file():
                            signs.append(e.path)
                            continue
                        f = os.path.normcase(e.path)
                        self.files[f] = e.stat(follow_symlinks=link)
                        here.append(e.path)
                        if link:
                            self.links.add(f)
                    elif e.is_symlink():
                        signs.append(e.path)
        except OSError:                              # also half a listing is none
            for f in here:
                self.files.pop(os.path.normcase(f), None)
            self.bad[k] = d
            return []
        self.dirs[k], self.real[k] = (here, [b for b, r in below if r]), real
        if signs:
            self.signs[k] = signs
        self.news()
        return below

    def under(self, root):
        todo = [norm(root)]
        while todo:
            here, below = self.dirs.get(todo.pop(), ((), ()))
            yield from (f for f in here if os.path.splitext(f)[1].lower() in self.want)
            todo += [norm(b) for b in reversed(below)]

    def promise(self, path):
        """A result that is still to be made: for the lines that will read it."""
        f, d, way = os.path.normcase(path), os.path.dirname(path), []
        if f in self.files:
            return
        self.files[f] = os.stat_result((stat.S_IFREG | 0o666, 0, 0, 1, 0, 0, 0, *[int(time.time())] * 3))
        self.promised.add(f)
        while norm(d) not in self.dirs:              # and its folder, where that is to be made too
            way, d = way + [d], os.path.dirname(d)
            if way[-1] == d:
                return                               # outside all that was listed: nobody reads it there
        for new in reversed(way):
            self.dirs[norm(d)][1].append(new)
            self.dirs[norm(new)], self.real[norm(new)], d = ([], []), new, new
        self.dirs[norm(d)][0].append(path)


TREE = Tree()


class Listed(type(Path())):
    """A path that answers from the listing. Everything else in it is an ordinary path."""

    def rglob(self, pattern, **k):
        return map(Listed, TREE.under(str(self))) if pattern == "*" else super().rglob(pattern, **k)

    def glob(self, pattern, **k):
        if pattern != "*":
            return super().glob(pattern, **k)
        return (Listed(f) for f in TREE.dirs.get(norm(str(self)), ((), ()))[0] if os.path.splitext(f)[1].lower() in TREE.want)

    def listed_below(self):
        """(folders, photos, links) right in it: what the scripts' search asks in modes 6 and 7."""
        k = norm(str(self))
        if k in TREE.bad:
            raise PermissionError(13, "not in the listing", str(self))      # (behind a link that counts: _RunLinks._look)
        here, below = TREE.dirs.get(k, ((), ()))
        some = [f for f in here if os.path.splitext(f)[1].lower() in TREE.want]
        return ([b for b in below if norm(b) not in TREE.linked], [f for f in some if os.path.normcase(f) not in TREE.links],
                [b for b in below if norm(b) in TREE.linked] + [f for f in some if os.path.normcase(f) in TREE.links] + TREE.signs.get(k, []))

    def is_file(self):
        return os.path.normcase(str(self)) in TREE.files

    def is_dir(self):
        return norm(str(self)) in TREE.dirs

    def exists(self, **k):
        return self.is_file() or self.is_dir()

    def resolve(self, strict=False):
        f = str(self)
        if norm(f) in TREE.real:
            return Listed(TREE.real[norm(f)])
        d = TREE.real.get(norm(os.path.dirname(f)))
        return Listed(os.path.join(d, os.path.basename(f))) if d and os.path.normcase(f) not in TREE.links else super().resolve(strict)


@contextlib.contextmanager
def as_listed(dates=False):
    """For a script that asks for a photo by its name: one that is still to be
    made is there. dates: every photo has the date of the listing. (Not while the
    script makes its plan: a listing gives no file numbers, and by those it knows
    one photo under two names.)"""
    was = os.stat, os.lstat

    def answer(real, link):
        def ask(path, *a, **k):
            if isinstance(path, (str, os.PathLike)) and not a and set(k) <= {"follow_symlinks"} and k.get("follow_symlinks", True):
                f = os.path.normcase(os.fspath(path))
                if f in (TREE.files if dates else TREE.promised) and not (link and f in TREE.links):
                    return TREE.files[f]
                if dates and isinstance(f, str) and os.path.splitext(f)[1] in PHOTOS and (os.path.dirname(f) in TREE.dirs or os.path.dirname(f) in TREE.absent) and f not in TREE.dirs:
                    raise FileNotFoundError(2, "not in the listing", f)
            return real(path, *a, **k)
        return ask
    os.stat, os.lstat = answer(was[0], False), answer(was[1], True)
    try:
        yield
    finally:
        os.stat, os.lstat = was


# --- what the wizard would start -------------------------------------------------------------

def jobs(w, manager, session):
    """(from, to, [(source, destination, mode, workflow, options)], its menu): every
    line of a preset as the wizard itself would run it, asked for a simulation;
    None when it refuses the preset."""
    class Menu(w.InteractiveMenu):
        got = None

        def execute_workflow(self, workflow, status):
            self.got = workflow
            return True
    menu = Menu(manager, None)
    menu._run_saved_session(session, {}, answers={"overwrite": False, "dry_run": True})
    wf = menu.got
    if not wf or w._job_gates(menu, wf, "common"):
        return None
    o, d, adv = wf["origin_format"], wf["dest_format"], wf.get("advanced_options") or {}
    if wf["mode"] != 99:
        return o, d, [(wf["input_dir"], (wf.get("mode_config") or {}).get("output_dir") if wf["mode"] == 2 else None, wf["mode"], wf, adv)], menu
    rows = wf["manifest_entries"]
    own = wf.get("manifest_row_options") or [None] * len(rows)
    made = lambda: [w._row_effective_options(wf, adv, x, o, d) for x in own]
    marks = [(x.get("mode_config") or {}).get("export_marker") or manager.config.export_marker for x, _ in made()]
    rows = [(a, b, w.FolderAnalyzer(Path("."), o, d, k).detect_mode_for_entry(a, b, original_mode=m)) for (a, b, m), k in zip(rows, marks)]
    if not menu._manifest_step_mode7_subfolder(wf, rows, own, marks):
        return None
    return o, d, [(*r, *x) for r, x in zip(rows, made())], menu


# --- one line --------------------------------------------------------------------------------

FULL = {"s": "full"}                                 # only the complete look can tell


def pairs(w, child, ns, direction):
    """[(photo, its result)] of the run with these arguments, by the script's own plan."""
    ns.input = Listed(ns.input)
    with w._with_child_marker(child, *w._child_plan_globals(ns, direction)):
        return [(str(a), str(b)) for a, b in child._planned_pairs(ns, read_markers=True)]


def line(w, folder, menu, o, d, job, seen, kept):
    """What the dates say of one line. seen: {folder of results: (from, to, {results})}, for lone().
    kept: of each line that keeps the folders below one, [(from, that folder, where they are kept)], for left()."""
    src, dst, mode, wf, adv = job
    child = importlib.import_module(w._child_module(o, d))
    if d == "tiff":                                  # the pages of one scan are known by their marks
        return FULL
    TREE.want = {"tiff": {".tif", ".tiff"}, "jxl": {".jxl"}}.get(o, PHOTOS)
    ns = w._child_plan_args(child, menu.build_child_cmd(os.path.join(folder, child.__name__ + ".py"), o, d, src, dst, mode, 1, wf, adv,
                                                        manifest=wf["mode"] == 99, quiet=True))
    if ns is None or not ns.sync:                    # not "make what is newer": dates say nothing about it
        return FULL
    if ns.mode in (6, 7) and Listed(ns.input).is_file():         # these want a folder: the run refuses the line, and its plan is only empty
        return FULL
    if d == "jxl" and ns.mode == 2 and getattr(ns, "keep_folders", False) and Listed(ns.input).is_dir():
        kept.append((o, norm(src), norm(dst)))
    n, was = len(DOOR.refused), getattr(child, "OVERWRITE", None)
    try:
        with as_listed():
            all_ = pairs(w, child, ns, w._direction(o, d))
        waits = getattr(child, "_LINKS", None) and child._LINKS.waiting().get("links")      # the run ends with code 1 for these
        if was is not None:
            child.OVERWRITE = "smart"                # as its main() takes --sync
        with as_listed(dates=True):
            return FULL if len(DOOR.refused) > n else {**_judge(child, ns, all_, seen, o, d), **({"links": len(waits)} if waits else {})}
    except Closed:
        return FULL
    finally:
        if was is not None:
            child.OVERWRITE = was


def _judge(child, ns, all_, seen, o, d):
    fresh = child._would_skip if hasattr(child, "_would_skip") else lambda a, b: not child.should_process(a, b, ns.sync, ns.overwrite)
    r, outs, new, old = {"s": "told", "n": 0, "new": 0, "again": 0, "dim": 0}, {os.path.normcase(b) for _, b in all_}, [], []
    for a, b in all_:
        f, at = os.path.normcase(b), os.path.dirname(b)
        listed = TREE.look(at)
        seen.setdefault(norm(at), (o, d, set()))[2].add(f)
        if os.path.normcase(a) in TREE.promised:
            continue                                 # it comes from another line, and is counted there
        r["n"] += 1
        there = [f] if f in TREE.files and f not in TREE.promised else [x for x in _pages(child, at).get(_stem(f), ()) if x not in outs]
        if not listed:
            r["dim"] += 1
        elif not there:
            r["new"] += 1
            new.append(b)
        elif not all(fresh(Path(a), Path(x)) for x in there):
            r["again"] += 1
        else:                                        # a photo written by its other name (a hard link) has its old date in the listing
            try:
                now = _stat(a)
            except OSError:
                r["dim"] += 1
                continue
            if now.st_mtime_ns != TREE.files[os.path.normcase(a)].st_mtime_ns:
                TREE.files[os.path.normcase(a)] = now
                r["again"] += not all(fresh(Path(a), Path(x)) for x in there)
            old += [(a, x) for x in there]
    # Another file under the name of an original that was set aside, or deleted for good: with an older date it is perhaps
    # not in the JXL there either: only a look into that one tells. (A jxl-photo of the user's own may not know how to say it.)
    ask = getattr(sys.modules.get("jxl_photo_common"), "_aside_not_by_date", None)
    for b in new:
        TREE.promise(b)
    if old and ask:
        r["dim"] += len(ask(old))                    # (that photo alone: the rest of the line is told)
    return r


def _stem(f):
    return os.path.splitext(os.path.basename(f))[0]


_paged = {}


def _pages(child, folder):
    """{name: the results in this folder that are pages of it}. A TIFF whose
    first page is a small picture leaves only photo_page1.jxl."""
    parse, k = getattr(child, "_parse_output_page_suffix", None), norm(folder)
    if not parse:
        return {}
    if k not in _paged:
        _paged[k] = {}
        for f in map(os.path.normcase, TREE.dirs.get(k, ((), ()))[0]):
            stem = parse(_stem(f))[0]
            if f.endswith(".jxl") and stem != _stem(f):
                _paged[k].setdefault(stem, []).append(f)
    return _paged[k]


def lone(w, seen):
    """[[the format it was made from, path]]: JXLs in a folder of results whose
    photo is not there any more, nor on its way."""
    import jxl_tiff_encoder as enc
    error, out = getattr(sys.modules.get("jxl_photo_common"), "ERROR_SUFFIX", "_jxlphoto-error"), []
    for k, (o, d, outs) in seen.items():
        stems = {_stem(f) for f in outs}
        for p in TREE.dirs.get(k, ((), ()))[0] if d == "jxl" else ():
            f = os.path.normcase(p)
            if f.endswith(".jxl") and f not in outs and f not in TREE.promised and not _stem(f).endswith(error.lower()) and not _paths().of_tiff_workflow(os.path.basename(f)) and \
                    not (o == "tiff" and enc._parse_output_page_suffix(_stem(f))[0] in stems):
                out.append([o, p])
    return out


def left(seen, kept, sources=()):
    """The same of whole folders of JXLs: no photo goes there any more, for the folder their
    photos lay in is gone (it got another name, or went). Only below a folder that could be
    listed: what can't be read now is not gone. The format is "" where two kinds lay there.
    sources: the folders photos come from; one that lies among the results holds originals, not results."""
    error, out = getattr(sys.modules.get("jxl_photo_common"), "ERROR_SUFFIX", "_jxlphoto-error").lower(), []
    below = lambda d, top: d.startswith(top.rstrip(os.sep) + os.sep)
    for k, (here, _) in TREE.dirs.items():
        was = [(o, os.path.normpath(os.path.join(src, os.path.relpath(k, dst)))) for o, src, dst in kept if below(k, dst) and not any((k == s or below(k, s)) and below(s, dst) for s in sources)]
        if not was or k in seen or any(d in TREE.dirs or any(d == b or below(d, b) for b in TREE.bad) for _, d in was):
            continue
        # JXLs an earlier version made of what tiff-workflow keeps: that it deleted these since makes no photo gone.
        if all(o != "jpeg" for o, _ in was) and any(below(k, dst) and _paths().of_tiff_workflow("", os.path.relpath(k, dst)) for _, _, dst in kept):
            continue
        o = was[0][0] if len({o for o, _ in was}) == 1 else ""
        out += [[o, p] for p in here if p.lower().endswith(".jxl") and os.path.normcase(p) not in TREE.promised and not _stem(p).lower().endswith(error)]
    return out


# --- the whole ----------------------------------------------------------------------------------

def run(folder, names, say):
    import jxl_photo as w

    from gui import lines, presets, toolkit
    from gui.engine import FORBIDDEN
    logging.disable(logging.CRITICAL)
    for m in ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_recompressor", "jxl_jpeg_transcoder"):
        importlib.import_module(m)
    DOOR.close()
    manager = w.ConfigManager()
    with open(toolkit.presets_file(folder), encoding="utf-8-sig") as f:
        config = json.load(f)
    saved = {n: p for n, p in (config.get("presets") or {}).items() if isinstance(p, dict)}
    facts = {n: presets._preset(w, folder, config, n, p, FORBIDDEN) for n, p in saved.items()}
    out, plan, state, last = {}, {}, {}, [0.0]
    blind = [facts[n].get("dest") for n in facts if n not in names or facts[n]["why"]]      # formats that somebody else writes too

    def news():
        if time.monotonic() - last[0] > 0.3:
            last[0] = time.monotonic()
            say(at="list", folders=len(TREE.dirs), photos=len(TREE.files))
    TREE.news = news
    for n in names:
        p = facts.get(n)
        if not p or p["why"]:
            out[n] = {"why": p["why"] if p else ["today.why.unread"]}
            continue
        plan[n] = None
        with contextlib.suppress(Exception, Closed):
            plan[n] = jobs(w, manager, w._preset_session(saved[n]))
        keys = lines.keys(p["rows"])
        out[n] = {"lines": {k: FULL for k in keys}}
        if plan.get(n) and [norm(j[0]) for j in plan[n][2]] != [norm(r["src"]) for r in p["rows"]]:
            plan[n] = None                           # its list was written anew this instant
    for x in filter(None, plan.values()):
        for j in x[2]:
            for root in [j[0]] + ([j[1]] if j[1] and j[2] in (0, 2) else []):
                state[root] = state.get(root) or TREE.add(root)
    seen, kept = {}, []
    for n, x in plan.items():
        if not x:
            blind.append(facts[n].get("dest"))
            continue
        say(at="plan", name=n, folders=len(TREE.dirs), photos=len(TREE.files))
        o, d, rows, menu = x
        for k, j in zip(out[n]["lines"], rows):
            if state[j[0]]:
                r = {"s": state[j[0]]}
            else:
                try:
                    r = line(w, folder, menu, o, d, j, seen, kept)
                except Exception as e:
                    r = dict(FULL, why=f"{type(e).__name__}: {e}"[:200])
                below = norm(j[0]).rstrip(os.sep) + os.sep
                if r["s"] == "told" and any((b + os.sep).startswith(below) for b in TREE.bad):
                    r["part"] = True
            if r["s"] in ("full", "unread") or r.get("dim") or r["s"] == "gone" and j[2] in (0, 2):
                blind.append(d)
            out[n]["lines"][k] = r
    alone = lone(w, seen) + left(seen, kept, {norm(j[0]) for x in plan.values() if x for j in x[2]}) if "jxl" not in blind else None
    return {"presets": out, "lone": alone and alone[:MOST], "lones": None if alone is None else len(alone), "quiet": len(TREE.quiet),
            "bad": sorted(TREE.bad.values())[:MOST], "bads": len(TREE.bad), "folders": len(TREE.dirs), "photos": len(TREE.files) - len(TREE.promised),
            "refused": DOOR.refused[:5]}


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but the answer on stdout
    sys.dont_write_bytecode = True
    if not __package__:                              # from the sources: not this folder, whose names are the window's
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here] + [os.path.dirname(here)]
    sys.path.insert(0, folder)

    def say(**k):
        out.write(json.dumps(k) + "\n")
        out.flush()
    try:
        say(result=run(folder, sys.argv[2:], say))
    except (Exception, Closed) as e:
        say(error=f"{type(e).__name__}: {e}"[:400])


if __name__ == "__main__":
    main()
