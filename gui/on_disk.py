"""Which JXLs of a TIFF or a JPEG lie on the disk, whatever the presets say of them: made
by hand, in the menu, by Convert, or by a preset that is gone. Part of the child that asks
the scripts which files have one (masters_of.py). Nothing makes such a JXL again, so a
file whose JXL is up to date is not to be written, whatever the options say: "lone".

Looked for by the name of the file, wherever one of the modes 0 to 8 can have put it. The
places are the scripts' own answers (`_planned_output`), with their folders and with those
the presets name; for modes 6 and 7, whose folder anybody may name, every folder of the
export folder but those where a preset puts what it makes from something else. Of a TIFF
the scripts say whether the JXL is up to date, and one with a JPEG inside is no TIFF's. Of
a JPEG it is enough that it is there, anywhere in the same export folder.

And in the places where Convert and Sync have put them, as the window has noted them
(converted.py, jxl_places.py).

One that was made from other bytes than the JPEG has now says nothing of it: when the JPEG
is newer, and the sum in the checksums.md5 beside the JXL is another one.

What can't be read is "unknown"; of a file whose JXL of a preset is up to date it stays
"there", with a note ("doubt"): the option must not reach it. A JXL that somebody put into
another folder, or under another name, is found by nobody here.
"""
import copy
import importlib
import os
from pathlib import Path

from gui import converted

END = ".jxl"


class Search:
    def __init__(self, w, quick, reached, place, markers, named, others, known):
        """markers: the names of export folders. named: {kind: the names of folders of
        JXLs that presets use}. others: (names, places) of the folders where presets put
        JXLs that they make from no TIFF. known: where JXLs were put (converted.py)."""
        self.w, self.quick, self.reached, self.place = w, quick, reached, place
        self.markers, self.named, self.others = [m for m in markers if m], named, others
        self.child = {k: importlib.import_module(w._child_module(k, "jxl")) for k in ("tiff", "jpeg")}
        self._args, self._ways, self._in, self._whole, self._paged = {}, {}, {}, {}, {}
        self.past = converted.Past(self, place, known)

    # -- where one may lie

    def ways(self, kind, folder):
        """The folders in which a JXL of a photo in this one may lie."""
        k = kind, os.path.normcase(folder)
        if k not in self._ways:
            self._ways[k] = list({os.path.normcase(d): d for d in self._asked(kind, folder)}.values())
        return self._ways[k]

    def _goes(self, kind, folder, root, mode):
        """Where the script puts the JXL of a photo in `folder` when it is started for `root`."""
        child = self.child[kind]
        if kind not in self._args:
            self._args[kind] = child.build_parser().parse_args([folder, "--mode", "8"])
        ns = copy.copy(self._args[kind])
        ns.input, ns.mode = Path(root), mode
        f = Path(folder) / ("~x.tif" if kind == "tiff" else "~x.jpg")
        for k in ({"lossless": True}, {"lossless": False}) if kind == "jpeg" else ({},):
            x = child._planned_output(f, ns, **k)
            if x is not None:
                yield os.path.dirname(str(x))

    def _asked(self, kind, folder):
        up, roots = Path(folder), [folder]
        roots += [str(x) for x in up.parents]
        for mode in (0, 1, 3, 4, 5, 8):
            yield from self._goes(kind, folder, folder, mode)
        for r in roots:
            yield from self._goes(kind, folder, r, 2)
        for m in self.markers:                       # 6 and 7: EXPORT FOLDER\name\what lies below the folder of the photo
            with self.w._with_child_marker(self.child[kind], m, "", "~f"):
                found = {d for r in roots for d in self._goes(kind, folder, r, 6)}
            for d in found:
                at, _, rest = (d + os.sep).partition(os.sep + "~f" + os.sep)
                for name in {self.child[kind].EXPORT_JXL_FOLDER, *self.named[kind]}:
                    yield os.path.join(at, name, rest).rstrip(os.sep)
                if not self.quick.TREE.look(at):
                    yield at                         # it can't be read: then nobody can tell
                for f in self.quick.TREE.dirs.get(self.quick.norm(at), ((), ()))[1]:
                    if os.path.normcase(os.path.basename(f)) not in self.others[0] and self.place(f) not in self.others[1]:
                        yield os.path.join(f, rest).rstrip(os.sep)

    # -- what lies there

    def jxls(self, folder):
        """{name: its JXLs} of this folder; None: nobody can tell."""
        k, tree = self.quick.norm(folder), self.quick.TREE
        if k not in self._in:
            out = self._in[k] = {} if tree.look(folder) and (k in tree.dirs or self.reached(folder)) else None
            for f in tree.dirs.get(k, ((), ()))[0] if out is not None else ():
                stem, end = os.path.splitext(os.path.normcase(os.path.basename(f)))
                if end == END:
                    out.setdefault(stem, []).append(f)
        return self._in[k]

    def whole(self, export):
        """The same of a folder and all below it, and whether all of it could be read."""
        k, tree = self.quick.norm(export), self.quick.TREE
        if k not in self._whole:
            out, sure, todo, seen = {}, True, [export], set()
            while todo:
                d = todo.pop()
                if self.quick.norm(d) in seen:
                    continue
                seen.add(self.quick.norm(d))
                here = self.jxls(d)
                sure = sure and here is not None
                for stem, some in (here or {}).items():
                    out.setdefault(stem, []).extend(some)
                todo += tree.dirs.get(self.quick.norm(d), ((), ()))[1]
            self._whole[k] = out, sure
        return self._whole[k]

    def of_name(self, kind, here, f):
        """Of such a list, the JXLs of this photo; a TIFF may have one for each page."""
        stem = _stem(f)
        out = list(here.get(stem, ()))
        if kind == "tiff":
            if id(here) not in self._paged:
                by = self._paged[id(here)] = {}
                for s, some in here.items():
                    first = self.child["tiff"]._parse_output_page_suffix(s)[0]
                    if first != s:
                        by.setdefault(first, []).extend(some)
            out += self._paged[id(here)].get(stem, ())
        return out

    def lying(self, kind, folder, f):
        """The JXLs of this photo's name in this folder; None: nobody can tell."""
        here = self.jxls(folder)
        return None if here is None else self.of_name(kind, here, f)

    def exports(self, folder):
        """The outermost export folder around a photo here, if there is one."""
        parts = Path(folder).parts
        return [str(Path(*parts[:n])) for n in range(1, len(parts) + 1) if any(self.w._common._marker_matches(parts[n - 1].lower(), m.lower()) for m in self.markers)][:1]

    def found(self, kind, paths, made, has=False):
        """(the JXLs of a file with these paths that no preset makes, those that have to be asked
        whose they are, could all the places be read, and why not: converted.py). made: the folders
        where presets put its JXL. has: one of these is there, and up to date."""
        some, ask, why = self.past.found(kind, paths, None if has else made)
        sure = not why
        for f in paths:
            for d in self.ways(kind, os.path.dirname(f)):
                here = self.lying(kind, d, f)
                sure = sure and here is not None
                some += here or ()
            for e in self.exports(os.path.dirname(f)) if kind == "jpeg" else ():
                here, all_ = self.whole(e)
                sure = sure and all_
                some += self.of_name(kind, here, f)
        out = {os.path.normcase(x): x for x in some if self.place(os.path.dirname(x)) not in made}
        return list(out.values()), [x for x in ask if os.path.normcase(x) not in out and self.place(os.path.dirname(x)) not in made], sure, why


def _stem(f):
    return os.path.splitext(os.path.normcase(os.path.basename(f)))[0]


def judge(search, files, made):
    """Says it in `files` (masters_of.py). made: {place of the file: the folders where presets put its JXL}."""
    later, found = [], {}
    for at, x in files.items():
        kind = "tiff" if os.path.splitext(at)[1] in (".tif", ".tiff") else "jpeg"
        if kind == "jpeg" and x["s"] == "there":     # that is enough
            continue
        found[at] = kind, *search.found(kind, list({os.path.normcase(p): p for p in (*x["paths"], at)}.values()), made.get(at, ()), x["s"] == "there")
    for at, (kind, some, ask, _, _) in found.items():
        if kind == "jpeg":                           # it may be of the JPEG as it was before
            ask += [f for f in some if _older(f, files[at]["paths"][0])]
    said = converted.told(search.child, [(kind, files[at]["paths"][0], f) for at, (kind, _, ask, _, _) in found.items() for f in ask])
    for at, (kind, some, ask, sure, why) in found.items():
        x = files[at]
        some = [f for f in dict.fromkeys(some + ask) if said.get((x["paths"][0], f)) is not False]
        x["doubt"] = x.get("doubt") or not sure
        if kind == "jpeg":
            x["s"] = "lone" if some else x["s"]
            continue
        some = [f for f in some if search.w._common._jbrd_box_state(f) is not True]
        if some:
            later.append((x, some))
    _dates(search, later)
    for at, (*_, why) in found.items():
        if why and files[at]["s"] in ("none", "again"):
            search.past.name(why)


def _older(jxl, photo):
    try:
        return os.stat(jxl).st_mtime < os.stat(photo).st_mtime
    except (OSError, ValueError):
        return False


def _dates(search, later):
    """Which of these TIFFs has one that is up to date."""
    if not later:
        return
    child, was = search.child["tiff"], search.child["tiff"].OVERWRITE
    child.OVERWRITE = "smart"                        # is it older than its TIFF?
    try:
        fresh = lambda x, some: any(child._would_skip(Path(x["paths"][0]), Path(f)) for f in some)
        again = [(x, some) for x, some in later if not fresh(x, some)]
        if again and hasattr(child, "_mark_sync_same_bytes"):
            child._mark_sync_same_bytes([(Path(x["paths"][0]), Path(f)) for x, some in again for f in some], True)
        for x, some in later:
            if fresh(x, some):
                x["s"] = "lone"
    finally:
        child.OVERWRITE = was
