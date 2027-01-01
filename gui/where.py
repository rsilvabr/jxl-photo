"""A child process: where each photo goes in the modes 0 to 8, as the scripts say it.

    where.py FOLDER      JSON, one line for each question, one for each answer

The questions come from ways.py. First the photos the page has, with size and
date ("list"): they are the listing the scripts get in place of the disk
(quick.py: Tree, Listed), so nobody walks over the folders a second time. Then,
for a kind of work and a mode: which photos it takes and into which folder each
goes ("place"), and what the folders are called ("names"). No rule of the scripts
is written here a second time; the ones asked are those of FOLDER, with the names
at the top of its scripts and in its settings file. The name of the export folders comes with
the question ("marker"): the user's own, or the one the menu has; without it that of the scripts.

Which photos a mode takes says the script that reads their kind. Into which folder
a copy goes says the script that writes it, asked for NAME.jxl in the same place:
that is what the window hands to it.

It writes nothing. Only for the marks of JXLs in the modes 6 and 7 is a program
(ExifTool) started.
"""
import contextlib
import importlib
import json
import logging
import os
import re
import stat
import sys

ENC, DEC, TRA, REC = "jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder", "jxl_recompressor"
KINDS = {"tiff": {".tif", ".tiff"}, "jxl": {".jxl"}, "jpeg": {".jpg", ".jpeg", ".jpe", ".jfif"}, "png": {".png"}}
PACK, PIXELS = ["--force-transcode"], ["--force-convert"]
READS = {"tiff": (ENC, []), "jpeg": (TRA, PACK), "png": (TRA, PIXELS)}                    # who takes a photo of this kind
COPIES = {"jpeg": (TRA, [*PIXELS, "--decode", "--format", "jpeg"]), "png": (TRA, [*PIXELS, "--decode", "--format", "png"]), "jxl": (REC, [])}       # who writes a copy of this kind
# What of a kind can be made from a photo of another: which works do it (ways.py knows these pairs too).
MADE = {**{(k, "jxl"): ["masters", "copy:jxl"] for k in ("tiff", "png", "jpeg")}, **{(k, "jpeg"): ["copy:jpeg"] for k in ("tiff", "png", "jpeg")}, **{(k, "png"): ["copy:png"] for k in ("tiff", "png", "jpeg", "jxl")},
        ("jxl", "tiff"): ["tiff"], ("jxl", "jpeg"): ["back", "copy:jpeg"], ("jxl", "jxl"): ["copy:jxl"]}
NAMED = {ENC: ("tiff", "jxl"), DEC: ("jxl", "tiff"), REC: ("jxl", "jxl")}                  # as the wizard calls it


USUAL = "_EXPORT"                                    # what the export folders are called where nobody says another name (jxl_photo.py: ToolConfig)
MOST = 200                                           # so many names of folders are looked at


def name_of(mark):
    """The name of an export folder as it can be used: one plain name with a letter or a digit in it; "" for anything else."""
    mark = mark.strip() if isinstance(mark, str) else ""
    return mark if 0 < len(mark) <= 250 and mark[0] != "-" and mark[-1] != "." and any(c.isalnum() for c in mark) and not any(c in '\\/:*?"<>|' or ord(c) < 32 for c in mark) else ""


def jobs(work, kind):
    """(who reads photos of this kind, its words), (who writes, its words) or None when it is the same one."""
    if work == "tiff":
        return (DEC, []), None
    if work == "back":
        return (TRA, [*PACK, "--decode"]), None
    if work == "masters":
        return READS[kind], None
    w = COPIES[work.partition(":")[2]]
    return (w, None) if kind == "jxl" else (READS[kind], w)


class Answers:
    def __init__(self, folder):
        import jxl_photo as w

        from gui import quick
        logging.disable(logging.CRITICAL)
        self.w, self.quick, self.folder, self.marker = w, quick, folder, ""      # marker: of the question that is being answered
        self.mod = {m: importlib.import_module(m) for m in (ENC, DEC, REC, TRA)}
        for m in self.mod.values():
            if not callable(getattr(m, "_planned_pairs", None)) or not callable(getattr(m, "_planned_output", None)):
                raise RuntimeError(f"{m.__name__} is too old: it can't say where a photo goes")
            if hasattr(m, "EXCLUDE_FOLDERS"):
                m.EXCLUDE_FOLDERS = ()               # as its main() begins: only --exclude-folders names some, never the script's setting

        class Here(quick.Listed):
            """The same, with the folders in it: what Auto Mode of the wizard walks over."""

            def iterdir(self):
                here, below = quick.TREE.dirs.get(quick.norm(str(self)), ((), ()))
                return (Here(p) for p in (*below, *here))

            def rglob(self, pattern, **k):
                for p in self.iterdir():
                    yield p
                    if quick.norm(str(p)) in quick.TREE.dirs:
                        yield from p.rglob(pattern)
        self.Here = Here

    # -- the photos

    def list(self, q):
        """{"roots": [[folder, [[path, size, date], ...]], ...]}: each folder that was
        opened, or that a picked photo lies in, with the photos that count for it. As the third
        of these, where there are some: the folders below it, and photos, that are links."""
        self.roots = []
        for root, files, *links in q["roots"]:
            t = self.quick.Tree()
            t.linked.update(self.quick.norm(x) for x in (links[0] if links else ()))
            t.links.update(os.path.normcase(x) for x in (links[0] if links else ()))
            self._folder(t, root)
            for path, size, date in files:
                d = os.path.dirname(path)
                self._folder(t, d, root)
                t.files[os.path.normcase(path)] = os.stat_result((stat.S_IFREG | 0o666, 0, 0, 1, 0, 0, size, *[date // 10 ** 9] * 3))
                t.dirs[self.quick.norm(d)][0].append(path)
            self.roots.append((root, t))
        return {}

    def _folder(self, t, d, root=None):
        """d and the folders between it and the root, as they are spelled."""
        k = self.quick.norm(d)
        if k in t.dirs:
            return
        t.dirs[k], t.real[k] = ([], []), d
        up = os.path.dirname(d)
        if root is not None and up != d:
            self._folder(t, up, root)
            t.dirs[self.quick.norm(up)][1].append(d)

    # -- one kind of work in one mode

    def _args(self, who, words, mode, root, out, sub):
        child = self.mod[who]
        ns = child.build_parser().parse_args([str(root), *([str(out)] if out else []), "--mode", str(mode), *words, *(["--export-subfolder", sub] if mode == 7 else []), *([f"--export-marker={self.marker}"] if self.marker else [])])
        ns.input = self.quick.Listed(ns.input)
        return child, ns

    @contextlib.contextmanager
    def _as_run(self, child, ns, who):
        """As its main() would have it: the marker and the folder names of this run."""
        o, d = NAMED.get(who) or (("jxl", "jpeg") if ns.decode else ("jpeg", "jxl"))
        with self.quick.as_listed(), self.w._with_child_marker(child, *self.w._child_plan_globals(ns, self.w._direction(o, d))):
            yield

    def place(self, q):
        """{"at": [[path, folder], ...], "left": [[path, why], ...], "subs": {the folder
        below the export folder: how many}} for work, mode, out (mode 2), sub (mode 7)
        and the kinds that were chosen. why: "sub" (it lies deeper than the mode
        looks), "outside" (of the export folders, or of the one that was named), "copy"
        (marked as one), "own" (it lies in a folder that jxl-photo itself fills)."""
        names = self.names(q) if q["mode"] in (6, 7) else {"marker": "", "no": ""}
        out = {"at": [], "left": [], "subs": {}, "marker": names["marker"]}
        if names["no"]:
            return {**out, "refused": names["no"]}
        for root, tree in self.roots:
            self.quick.TREE = tree
            for kind in q["kinds"]:
                tree.want = KINDS[kind]
                if any(True for _ in tree.under(root)):
                    self._kind(q, root, tree, kind, out)
        return out

    def _kind(self, q, root, tree, kind, out):
        mode, (reads, writes) = q["mode"], jobs(q["work"], kind)
        child, ns = self._args(*reads, mode, root, q.get("out"), q.get("sub"))
        ns.results_elsewhere = bool(writes)          # which folder must not lie behind a link then says the one that writes
        with self._as_run(child, ns, reads[0]):
            pairs = [(str(a), str(b)) for a, b in child._planned_pairs(ns, read_markers=True)]
        taken = {os.path.normcase(a) for a, _ in pairs}
        left = [f for f in tree.under(root) if os.path.normcase(f) not in taken]
        out["left"] += self._why(q, root, reads, child, ns, left)
        if mode == 6:
            self._subs(pairs, reads[0], ns, out["subs"])
        if writes:
            c, n = self._args(*writes, mode, root, q.get("out"), q.get("sub"))
            with self._as_run(c, n, writes[0]):
                pairs = [(a, str(c._planned_output(self.quick.Listed(os.path.splitext(a)[0] + ".jxl"), n) or "")) for a, _ in pairs]
                run = self.w._common._RunLinks(c._G, n) if mode in (6, 7) and hasattr(self.w._common, "_RunLinks") else None
                behind = run.results_behind([a for a, _ in pairs], lambda f, to=dict(pairs): to[f] or None) if run else {}
            out["left"] += [[a, "link_results"] for a in behind]
            pairs = [(a, b) for a, b in pairs if a not in behind]
        for a, b in pairs:
            if b:
                out["at"].append([a, os.path.dirname(b)])
            else:
                out["left"].append([a, "outside"])

    def _why(self, q, root, reads, child, ns, left):
        """Why a mode leaves these out, by asking again without the marks. In the modes 6 and 7 first
        what links leave out: a photo behind one, and one whose new file would lie behind one."""
        if not left:
            return []
        if q["mode"] in (0, 1):
            top = self.quick.norm(root)
            return [[f, "sub" if self.quick.norm(os.path.dirname(f)) != top else "own"] for f in left]
        out, rest = [], []
        with self._as_run(child, ns, reads[0]):
            for f in left:
                p = child._planned_output(self.quick.Listed(f), ns)
                (rest.append(f) if p is not None else out.append([f, "outside"]))
        run = getattr(child, "_LINKS", None)
        if q["mode"] in (6, 7) and run is not None:
            why = {f: "link" if self._linked(f, root) else "link_results" if os.path.normcase(f) in run.out else "" for f in rest}
            out += [[f, w] for f, w in why.items() if w]
            rest = [f for f in rest if not why[f]]
        if rest:
            with self._as_run(child, ns, reads[0]):
                now = {os.path.normcase(str(a)) for a, _ in child._planned_pairs(ns, read_markers=False)}
            out += [[f, "copy"] for f in rest if os.path.normcase(f) in now]
            rest = [f for f in rest if os.path.normcase(f) not in now]
        return out + [[f, "own"] for f in rest]

    def _linked(self, f, root):
        """Does a photo lie behind a link that stands below the root, or is it one?"""
        t, top, d = self.quick.TREE, self.quick.norm(root), self.quick.norm(os.path.dirname(f))
        if os.path.normcase(f) in t.links:
            return True
        while d != top and os.path.dirname(d) != d:
            if d in t.linked:
                return True
            d = os.path.dirname(d)
        return False

    def _subs(self, pairs, who, ns, subs):
        """Which folder below the export folder each photo lies in: the export folder
        is where the folder of results begins."""
        name = self._names(who, ns)["6"].lower()
        for a, b in pairs:
            way = os.path.dirname(b).split(os.sep)
            for n in range(len(way) - 1, 0, -1):
                top = os.sep.join(way[:n]) + os.sep
                if way[n].lower() == name and os.path.normcase(a).startswith(os.path.normcase(top)):
                    rest = a[len(top):].split(os.sep)
                    if len(rest) > 1:
                        k = next((x for x in subs if x.lower() == rest[0].lower()), rest[0])
                        subs[k] = subs.get(k, 0) + 1
                    break

    # -- which photos were made from another one of them

    def made(self, q):
        """Of each [folder, a kind of photo in it]: [[kind, folder, the folder of the mode],
        ...]: where the modes that make folders (7 writes where 6 does) put what they make
        of such photos. It hangs on the folder alone, so nobody asks for each photo. markers:
        the other names of export folders that were ever used here."""
        out, by, norm, usual = [[] for _ in q["dirs"]], {}, self.quick.norm, self.marker
        for n, (_, kind) in enumerate(q["dirs"]):
            for (a, to), works in MADE.items():
                for work in works if a == kind else ():
                    by.setdefault((work, kind, to), []).append(n)
        for (work, kind, to), l in by.items():
            reads, writes = jobs(work, kind)
            who, words = writes or reads
            end = ".jxl" if writes else {"tiff": ".tif", "jpeg": ".jpg"}.get(kind, "." + kind)
            for mode, self.marker in [(m, usual) for m in (1, 3, 4, 5, 6)] + [(6, m) for m in q.get("markers", ()) if m != usual]:
                child, ns = self._args(who, words, mode, self.roots[0][0], None, "")
                name = self._names(who, ns)["6"].lower()
                with self._as_run(child, ns, who):
                    for n in l:
                        d = q["dirs"][n][0]
                        ns.input = self.quick.Listed(next((r for r, _ in self.roots if (norm(d) + os.sep).startswith(norm(r) + os.sep)), d))
                        f = child._planned_output(self.quick.Listed(os.path.join(d, "x" + end)), ns)
                        if f is None:
                            continue
                        way = os.path.dirname(str(f)).split(os.sep)
                        if mode == 6:                # the folder of results, below which the photos keep theirs
                            way = way[:next((i + 1 for i in range(len(way) - 1, 0, -1) if way[i].lower() == name), len(way))]
                        out[n].append([to, os.path.dirname(str(f)), os.sep.join(way)])
        return {"into": out}

    # -- what the page calls the ways

    def names(self, q):
        """The names of the folders for this work, from the photos of the first kind."""
        reads, writes = jobs(q["work"], q["kinds"][0])
        who, words = writes or reads
        _, ns = self._args(who, words, 3, self.roots[0][0], None, "")
        names = self._names(who, ns)
        return {**names, "no": self._no_name(names)}

    def _names(self, who, ns):
        w = self.w
        o, d = NAMED.get(who) or (("jxl", "jpeg") if ns.decode else ("jpeg", "jxl"))
        one, three = w._dest_folder_names(o, d)
        old, new, five = w._mode45_names(o, d)
        return {"1": one, "3": three, "4": [old, new], "5": five, "6": w._export_folder_name(o, d), "marker": self._mark(who)}

    def _mark(self, who):
        return self.marker or getattr(self.mod[who], "EXPORT_MARKER", "_EXPORT")

    def _no_name(self, names):
        """Why the export folders can't have that name here, "" when they can.
          taken   the folder of the results has it as well. The scripts refuse it: what is made there would be taken for an
                  export folder the next time
          above   the folder that is open has it, or one above it. A photo that lies in no other one would go there, beside or
                  outside of what is open, and nobody who typed the name of a folder he sees means that
        The scripts' own _EXPORT is as it always was: whoever opens a folder in there means it."""
        mark = names["marker"]
        if mark.lower() == USUAL.lower():
            return ""
        if self.marker and self.w._common._validate_export_folder_name(names["6"], self.marker, ""):
            return "taken"
        return "above" if any(self._above(mark, root) for root, _ in self.roots) else ""

    def _above(self, mark, root):
        """By the rule of the scripts, and as Windows reads a name: no matter the capitals, no spaces and dots at its end."""
        bare = lambda x: x.rstrip(" .").lower()
        return any(bare(x) == bare(mark) or self.w._common._marker_matches(x.lower(), mark.lower()) or self.w._common._marker_matches(bare(x), bare(mark))
                   for x in os.path.abspath(str(root)).split(os.sep) if x and not x.endswith(":"))

    def marks(self, q):
        """{"marks": [[a name, how many photos lie in such folders], ...]}: what the export folders here may be called. These are the
        folders the photos lie in, and a word with which the names of two of them begin or end ("Kyoto Final",
        "Nara Final"). Not the names of the folders that the scripts fill, which are no place of photos."""
        reads, writes = jobs(q["work"], q["kinds"][0])
        who, match = (writes or reads)[0], self.w._common._marker_matches
        names = self.names(q)
        taken = {str(x).lower() for x in (names["1"], names["3"], *names["4"], names["5"], names["6"]) if x}
        want, own, words = set().union(*(KINDS[k] for k in q["kinds"])), {}, {}
        for root, tree in self.roots:
            tree.want = want
            r = os.path.normpath(str(root))
            for f in tree.under(root):
                d = os.path.dirname(f)
                k = (os.path.basename(r), *(x for x in os.path.normpath(d)[len(r):].split(os.sep) if x))
                own[k] = own.get(k, 0) + 1
        said = {}                                    # in small letters -> as it is spelled first
        for k in own:
            for x in k:
                said.setdefault(x.lower(), x)
        for low, x in list(said.items()):
            parts = [p for p in re.split(r"[_\- ]+", x) if len(p) > 2 and not p.isdigit()]
            for p in {parts[0], parts[-1]} if len(parts) > 1 else parts:
                words.setdefault(p.lower(), (p, set()))[1].add(low)
        for low, (p, l) in words.items():
            if len(l) > 1:
                said.setdefault(low, p)
        now, met, out = self._mark(who).lower(), {}, []

        def takes(mark):
            def hit(x):
                if (x, mark) not in met:
                    met[x, mark] = match(x, mark)
                return met[x, mark]
            return sum(n for k, n in own.items() if any(hit(x.lower()) for x in k))
        some = sorted(said, key=lambda x: -sum(n for k, n in own.items() if x in {y.lower() for y in k}))[:MOST]
        for low in some:
            if low == now or low in taken or self.w._common._validate_export_folder_name(names["6"], low, "") or not name_of(said[low]) or any(self._above(low, root) for root, _ in self.roots):
                continue
            out.append([said[low], takes(low)])
        return {"marks": sorted(out, key=lambda x: (-x[1], x[0].lower()))}

    def auto(self, q):
        """What the wizard's Auto Mode says of the photos of each kind: [[mode, the
        folder for mode 7], ...], a kind and a folder each, where some of them lie in
        an export folder. (Of the others it can only guess: nobody asks.)"""
        out, w = [], self.w
        for root, tree in self.roots:
            self.quick.TREE = tree
            for kind in q["kinds"]:
                reads, _ = jobs(q["work"], kind)
                marker = self._mark(reads[0])
                was = w.Path, w._walk_photos
                w.Path, w._walk_photos = self.Here, self._walk
                try:
                    a = w.FolderAnalyzer(self.Here(root), kind, "jxl" if q["work"] in ("masters", "copy:jxl") else "tiff" if q["work"] == "tiff" else "jpeg", marker)
                    r = a.analyze()
                    inside = lambda: any(self.quick.norm(f).startswith(self.quick.norm(e) + os.sep) for e in r["export_marker_paths"] for f in tree.under(root))
                    if r["recommended_mode"] in (6, 7) and inside():
                        out.append([r["recommended_mode"], self._one_sub(r, kind) if r["recommended_mode"] == 7 else ""])
                finally:
                    w.Path, w._walk_photos = was
        return {"auto": out}

    def _walk(self, folder, links=True):
        """The wizard's _walk_photos, over the listing."""
        return self.Here(folder).rglob("*") if links else self.w._common._walk_unlinked(self.Here(folder))

    def _one_sub(self, r, kind):
        """The one folder that mode 7 was recommended for."""
        from gui import paths
        for e in r["export_marker_paths"]:
            for d in self.Here(e).iterdir():
                if d.is_dir() and self.quick.norm(str(d)) not in self.quick.TREE.linked and d.name.lower() not in paths.KEEPS and any(os.path.splitext(str(f))[1].lower() in KINDS[kind] for f in d.rglob("*")):
                    return d.name
        return ""


def settings_of(folder):
    """The settings file of these scripts ("" when there is none by choice)."""
    import jxl_tiff_encoder as enc
    p = enc._settings_overlay_path() if hasattr(enc, "_settings_overlay_path") else None
    return str(p) if p else ""


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but answers on stdout
    sys.dont_write_bytecode = True
    if not __package__:                              # from the sources: not this folder, whose names are the window's
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != here] + [os.path.dirname(here)]
    sys.path.insert(0, folder)

    def say(r):
        out.write(json.dumps(r) + "\n")
        out.flush()
    try:
        a = Answers(folder)
        say({"settings": settings_of(folder)})
    except BaseException as e:
        return say({"error": f"{type(e).__name__}: {e}"[:400]})
    for line in sys.stdin:
        try:
            q = json.loads(line)
            a.marker = q.get("marker") or ""
            r = {"list": a.list, "place": a.place, "names": a.names, "auto": a.auto, "made": a.made, "marks": a.marks}[q["op"]](q)
        except (Exception, SystemExit) as e:
            r = {"error": f"{type(e).__name__}: {e}"[:400]}
        say(r)


if __name__ == "__main__":
    main()
