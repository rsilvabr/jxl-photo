"""A child process: what each line of a list that is being made would do, by names
and dates, as the scripts say it.

    rows.py FOLDER      JSON, one line for each question, one for each answer

The questions come from lists.py. A folder is listed once ("look"); then the scripts
are asked over that listing (quick.py: Listed) what Auto Mode finds in it ("propose")
and what one line takes and where to ("plan"). A line's answer is made from that
line's own command: the list of this one line, as `jxl_photo.py list --json` would
write it, goes through the wizard up to the command it would start. So what the page
has no word for counts too, and no rule of the scripts is written here.

"replaced" asks the same of a saved preset: which files that are there are older than
the photo they would be made from (whose.py). "room" says of a folder that new files may
go to what lies there, and by which one name it is known however it is written.

It writes nothing but the list of the one line, in a folder for passing files. For the
marks of JXLs in the modes 6 and 7 a program (ExifTool) is started.
"""
import contextlib
import importlib
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

if not __package__:                                  # from the sources: not this folder, whose names are the window's
    _here = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != _here] + [os.path.dirname(_here)]

from gui import paths, where  # noqa: E402

ANSWER = 10                                          # seconds a drive has to say anything at all
SILENT = 60                                          # and for so long one that said nothing is not asked again
SUMS = "checksums.md5"                               # beside packed JPEGs, by the scripts


class Rows(where.Answers):
    def __init__(self, folder):
        import jxl_tiff_decoder as de
        import jxl_tiff_encoder as en
        was = [(m, m.EXCLUDE_FOLDERS) for m in (en, de)]
        super().__init__(folder)
        for m, names in was:                         # the wizard names them on each line's command, so here they count
            m.EXCLUDE_FOLDERS = names
        self.w.RICH_AVAILABLE, self.w.console = False, None          # as `list --json` has it: nobody reads what the wizard says here
        self.config, self.listed, self.silent = self.w._KeptConfig(), {}, {}
        self.roots, self.six, self.base, self.heads, self.records = [], "", None, {}, {}

    def _names(self, who, ns):                       # (where.py: _subs) the folder of results below the export folder
        return {"6": self.six}

    # -- one folder

    def look(self, q):
        """{"root", "again"}: lists it, unless it is known. {"s": ok, gone or unread; "n":
        {kind: photos}; "part": some folder in it can't be read}."""
        root, k = q["root"], self.quick.norm(q["root"])
        if q.get("again") or k not in self.listed:
            tree = self.quick.Tree()
            why = "" if self._answers(root) else "unread"
            why = why or ("" if not os.path.exists(root) or os.path.isdir(root) else "gone")      # (a photo is no folder)
            self.quick.TREE = tree
            self.quick._paged.clear()
            self.listed[k] = why or tree.add(root), tree
        s, tree = self.listed[k]
        return {"s": s or "ok", "n": {} if s else {kind: self._count(tree, root, kind) for kind in where.KINDS}, "part": bool(tree.bad) and not s}

    def room(self, q):
        """{"folders"}: of each, which is there or may be made: {"at": its real place, as the wizard tells
        it (_place), "s": "away" (its drive or share is not here now), "free" (not there, or nothing in it
        that these scripts could have written), "full" (also when nobody can say)}."""
        out = []
        self.w._place.cache_clear()                  # the folders as they are now
        photos = set().union(*where.KINDS.values())
        for f in q["folders"]:
            drive = os.path.splitdrive(f)[0] + os.sep
            if not self._answers(drive) or not os.path.isdir(drive):
                out.append({"at": self.quick.norm(f), "s": "away"})
                continue
            bad = []
            files = (n.lower() for _, _, names in os.walk(f, onerror=bad.append) for n in names)
            full = any(n == SUMS or os.path.splitext(n)[1] in photos for n in files) or any(not isinstance(e, FileNotFoundError) for e in bad)
            out.append({"at": self.w._place(f), "s": "full" if full else "free"})
        return {"rooms": out}

    def _answers(self, root):
        drive, said = os.path.splitdrive(root)[0].upper(), []
        if time.monotonic() - self.silent.get(drive, -SILENT) < SILENT:
            return False
        t = threading.Thread(target=lambda: said.append(os.path.exists(root)), daemon=True)
        t.start()
        t.join(ANSWER)
        if not said:
            self.silent[drive] = time.monotonic()
        return bool(said)

    def _count(self, tree, root, kind):
        tree.want = where.KINDS[kind]
        return sum(1 for _ in tree.under(root))

    def each(self, q):
        """{"root", "task"}: the folders right inside, [[path, photos of this kind]], and how many lie loose."""
        a = self.look({**q, "again": True})
        if a["s"] != "ok":
            return a
        tree, kind = self.listed[self.quick.norm(q["root"])][1], self._of(q["task"])[0]
        here, below = tree.dirs[self.quick.norm(q["root"])]
        n = [[b, self._count(tree, b, kind)] for b in sorted(below, key=str.lower)]
        return {**a, "each": n, "loose": sum(os.path.splitext(f)[1].lower() in where.KINDS[kind] for f in here)}

    # -- one line

    def _of(self, task):
        """(from, to) of a kind of work."""
        return self.w._TASK_BY_ID[task][2:4]

    def propose(self, q):
        """{"root", "task"}: what the ways are called for this work, how many photos lie in which
        folder of the export folders, and what Auto Mode says of those: [6, ""], [7, folder] or None.
        "leaves": the folders the scripts leave out by themselves; "back": those in which TIFFs that
        came back from JXLs lie."""
        w, (o, d), marker = self.w, self._of(q["task"]), self.config.config.export_marker
        tree = self.listed[self.quick.norm(q["root"])][1]
        one, three = w._dest_folder_names(o, d)
        old, new, five = w._mode45_names(o, d)
        out = {"names": {"1": one, "3": three, "4": [old, new], "5": five, "6": w._export_folder_name(o, d), "marker": marker},
               "leaves": [n for n in w._own_exclusion(o, d).split(";") if n], "back": sorted({*w._dest_folder_names("jxl", "tiff"), w._mode45_names("jxl", "tiff")[2], w._export_folder_name("jxl", "tiff")}), "subs": {}, "auto": None}
        if not any(w._marker_matches(part.lower(), marker.lower()) for d_ in (q["root"], *tree.real.values()) for part in d_.split(os.sep)):
            return out                               # no export folder in it, nor around it
        p = self._plan({"task": q["task"], "row": {"source": q["root"], "mode": 6}}, tree)
        if "pairs" in p:
            self.six = out["names"]["6"]
            self._subs(p["pairs"], "", None, out["subs"])
        self.quick.TREE, tree.want = tree, where.KINDS[o]
        was = w.Path, w._walk_photos
        w.Path, w._walk_photos = self.Here, self._walk
        try:
            r = w.FolderAnalyzer(self.Here(q["root"]), o, d, marker).analyze()
            if r["recommended_mode"] in (6, 7) and p.get("pairs"):
                out["auto"] = [r["recommended_mode"], self._one_sub(r, o) if r["recommended_mode"] == 7 else ""]
        finally:
            w.Path, w._walk_photos = was
        return out

    def plan(self, q):
        """{"task", the recipe's words, "row": a line in the words of `list --json`}: {"at":
        [[photo, folder, 1 when its file is there already, 2 when that is older than the photo, else 0]], "has": [[which of these, the files that are
        there]], "left": [[photo, why]]}, or {"refused": what the wizard says of this one line}. With "first" also how many
        of the results are the very files that the list which was opened makes of these photos ("first")."""
        root = q.get("root") or q["row"]["source"]
        s, tree = self.listed[self.quick.norm(root)]
        if s:
            return {"refused": s}
        p = self._plan(q, tree)
        if "pairs" not in p:
            return p
        if q.get("first"):
            its = lambda some: {(os.path.normcase(a), self.w._place(os.path.dirname(b)), os.path.normcase(os.path.basename(b))) for a, b in some}
            same = len(its(p["pairs"]) & its(self._plan({**q, "row": {"n": q["row"]["n"]}}, tree).get("pairs", ())))
        none = {os.path.normcase(a) for a, _ in p["pairs"] if self._no_jpeg(a)} if q.get("task") == "recover_jpeg" or q.get("gives") == "recover_jpeg" else set()
        some = [(a, b, self._files(p["child"], b) or []) for a, b in p["pairs"] if os.path.normcase(a) not in none]
        ruled = self._ruled_out(p, [a for a, _, files in some if not files]) if p["who"] == where.REC else set()
        some = [x for x in some if x[0] not in ruled]
        out = [[a, os.path.dirname(b), self._there(a, files)] for a, b, files in some]
        taken = {os.path.normcase(a) for a, _ in p["pairs"]}
        tree.want = where.KINDS[p["from"]]
        left = [f for f in tree.under(root) if os.path.normcase(f) not in taken]
        names = {n.strip().lower() for n in (p["ns"].exclude_folders or "").split(";")} - {"", "-"} if hasattr(p["ns"], "exclude_folders") else set()
        named = [f for f in left if names & set(os.path.relpath(os.path.dirname(f), root).lower().split(os.sep))]
        rest = [f for f in left if f not in set(named)]
        kept = [f for f in rest if p["who"] != where.DEC and p["from"] in ("tiff", "jxl") and paths.of_tiff_workflow(os.path.basename(f), os.path.relpath(os.path.dirname(f), root))]
        rest = [f for f in rest if f not in set(kept)]
        return {**({"first": same} if q.get("first") else {}), "at": out, "has": [[i, files] for i, (_, _, files) in enumerate(some) if files], "left": [[a, "rule"] for a, _ in p["pairs"] if a in ruled] + [[a, "no_jpeg"] for a, _ in p["pairs"] if os.path.normcase(a) in none] + [[f, "named"] for f in named] + [[f, "kept" if p["from"] == "tiff" else "kept_jxl"] for f in kept] + self._why({"mode": p["ns"].mode}, root, (p["who"], []), p["child"], p["ns"], rest)}

    def _plan(self, q, tree):
        """The script's own plan for the command that the wizard would start for a list of this line."""
        w, quick = self.w, self.quick
        try:
            d = w._list_request({"schema": 1, "do": "check", "rows": [dict(q["row"])], **{k: v for k, v in q.items() if k not in ("op", "row", "root", "gives", "ours", "first")}, **({"lists": str(self.folder)} if "like" in q else {})})
            if "like" in d:                          # of a list that is there: with every cell it has, and the job as it was saved
                b = self._opened(d["like"], d["was"])
                run, preset = b.run, b.saved
                new = {k: d[k] for k in w._LIST_RECIPE if k in d and k not in w._LIST_CELLS}
                if "size" in d and q.get("ours") and run.task == "derive_jxl":
                    new.update(w._policies_of_size(run, d["size"]))      # (as the save will do it)
                preset = w._preset_with(preset, new) if new else preset
                old = w._whole_paths(b.whole, getattr(b, "folder", None) or Path(b.path).parent.absolute(), run)       # (a copy: it is changed)
            else:
                preset, old = w._preset_v2(w._preset_session_of({**d, "source": d["rows"][0]["source"]}, Path("list.csv"))), None
                run = w._ListRun(w._preset_session(preset), self.config)
            table = w._list_of(d, old, run)[0]
            text = w._list_anew(w._whole_paths(table, w.SCRIPT_DIR, run))
        except w._PresetRefused as e:
            return {"refused": e.key}
        with tempfile.TemporaryDirectory(prefix="jxlphoto_line_") as tmp:
            f = Path(tmp) / "list.csv"
            f.write_bytes(text.encode("utf-8-sig"))
            with w._flags_read_once():               # (most of a line's time)
                jobs = quick.jobs(w, self.config, {**w._preset_session(preset), "last_manifest_path": str(f)})
        if not jobs or len(jobs[2]) != 1:
            return {"refused": "wizard"}
        return self._pairs(jobs, 0, tree)

    def _opened(self, name, was):
        if self.base is None or self.base[0] != (name, was):
            s = self.w._ListSession(None, None)
            config, presets = s._presets()
            self.base = (name, was), s._base(config, presets, name, was)
        return self.base[1]

    def makes(self, q):
        """{"task", "rows"}: {"makes": [[folder, ""] or [folder, the one folder below its export folders]]}:
        where the results of these lines lie, for a list that reads them."""
        w, (o, d), out = self.w, self._of(q["task"]), []
        for r in q["rows"]:
            src, mode = r["source"], r["mode"]
            if mode in (6, 7):
                out.append([src, r.get("folder") or w._export_folder_name(o, d)])
            elif mode == 2:
                out.append([r["output"], ""])
            else:                                    # in the folder itself, and beside it
                out += [[src, ""]] + ([[w._row_destination(o, d, src, mode), ""]] if mode in (4, 5) else [])
        return {"makes": out}

    def _pairs(self, jobs, n, tree):
        w, quick, (o, d, rows, menu) = self.w, self.quick, jobs
        src, dst, mode, wf, adv = rows[n]
        who = w._child_module(o, d)
        child = importlib.import_module(who)
        quick.TREE, tree.want = tree, where.KINDS[o]
        ns = w._child_plan_args(child, menu.build_child_cmd(os.path.join(self.folder, who + ".py"), o, d, src, dst, mode, 1, wf, adv, manifest=True, quiet=True))
        if ns is None:
            return {"refused": "wizard"}
        ns.input = quick.Listed(ns.input)
        with self._as_run(child, ns, who):
            return {"pairs": [(str(a), str(b)) for a, b in child._planned_pairs(ns, read_markers=True)], "child": child, "ns": ns, "who": who, "from": o}

    @contextlib.contextmanager
    def _as_run(self, child, ns, who):
        o, d = where.NAMED.get(who) or (("jxl", "jpeg") if ns.decode else ("jpeg", "jxl"))
        with self.quick.as_listed(), self.w._with_child_marker(child, *self.w._child_plan_globals(ns, self.w._direction(o, d))):
            yield

    def _files(self, child, out):
        """The files that are there for this result: itself, or the pages of its scan. None: its folder can't be read."""
        t, k, folder = self.quick.TREE, os.path.normcase(out), os.path.dirname(out)
        if not t.look(folder):
            return None
        return [t.files[k] and out] if k in t.files else self.quick._pages(child, folder).get(self.quick._stem(k), [])

    def _there(self, photo, files):
        t = self.quick.TREE.files
        return 0 if not files else 2 if any(t[os.path.normcase(photo)].st_mtime_ns > t[os.path.normcase(f)].st_mtime_ns for f in files) else 1

    def _ruled_out(self, p, photos):
        """Which of these JXLs the recompressor leaves without a file by its own rules, for what they have lost
        already: its own questions, in the order in which its run asks them. Their records are read for it; not
        where the command says that all of them are made (smaller copies: jxl_photo.py, _SMALLER_COPY)."""
        child, ns = p["child"], p["ns"]
        said = {n: getattr(ns, n.lower(), None) or getattr(child, n) for n in ("ON_DOWNGRADE", "ON_REGENERATION", "ON_UNKNOWN", "JBRD_POLICY")}
        if not photos or set(said.values()) == {"convert"}:
            return set()
        d, e = (getattr(child, n) if v is None else v for n, v in (("CJXL_DISTANCE", ns.distance), ("CJXL_EFFORT", ns.effort)))
        s = self.quick.TREE.files
        k = {f: (os.path.normcase(f), s[os.path.normcase(f)].st_size, s[os.path.normcase(f)].st_mtime_ns) for f in photos}
        new = [f for f in photos if k[f] not in self.records]
        if new:
            read = child._read_encode_params_batch([Path(f) for f in new])
            self.records.update({k[f]: read[str(Path(f))] for f in new if not read[str(Path(f))].get("unread")})
        copy = bool(ns.output_icc or any(getattr(ns, f"resize_{x}", None) for x in ("long", "short", "percent")) or (ns.sharpen or "none") != "none")
        was, out = {n: getattr(child, n) for n in said}, set()
        vars(child).update(said)
        try:
            for f in photos:
                r = self.records.get(k[f])
                if r is None:                        # (it can't be read now: the run says so itself)
                    continue
                does = child._policy_action(child._classify(r["params"], d, e, gen=r["gen"])[0], child._jbrd_box_state(Path(f)))
                more = child._regeneration_action(r["gen"], d, r["origin"], r.get("unrecorded", 0))
                does = child._more_conservative(does, more) if more else does
                if does in ("ask", "skip") or does == "copy" and copy or copy and (r.get("thumb") or r.get("mask")):       # ("ask": nobody is there to answer)
                    out.add(f)
        finally:
            vars(child).update(was)
        return out

    def _no_jpeg(self, f):
        """Is it certain that this JXL holds no JPEG to give back? (Its first bytes say so.) One that can't be read is not."""
        s = self.quick.TREE.files[os.path.normcase(f)]
        k = os.path.normcase(f), s.st_size, s.st_mtime_ns
        if k not in self.heads:
            try:
                self.heads[k] = self.w._common._jbrd_box_state(Path(f)) is False
            except Exception:
                return False
        return self.heads[k]

    # -- a saved list

    def replaced(self, q):
        """{"preset", "numbers": lines from 1}: {"files": [[a result, [photos]]] that are older than
        a photo of theirs, "unread": a folder nobody can say it of}."""
        with open(self._presets(), encoding="utf-8-sig") as f:
            saved = json.load(f)["presets"][q["preset"]]
        jobs, out = self.quick.jobs(self.w, self.config, self.w._preset_session(saved)), {}
        if not jobs:
            raise ValueError("the wizard does not run this list")
        self.quick._paged.clear()
        for n in q["numbers"]:
            src, tree = jobs[2][n - 1][0], self.quick.Tree()
            self.quick.TREE = tree
            s = tree.add(src) if self._answers(src) else "unread"
            if s == "gone":
                continue
            bad = tree.bad and next(iter(tree.bad.values()))
            p = {} if s or bad else self._pairs(jobs, n - 1, tree)
            if "pairs" not in p:
                return {"files": [], "unread": bad or src}
            for a, b in p["pairs"]:
                files = self._files(p["child"], b)
                if files is None:
                    return {"files": [], "unread": os.path.dirname(b)}
                for f in files:
                    if tree.files[os.path.normcase(a)].st_mtime_ns > tree.files[os.path.normcase(f)].st_mtime_ns:
                        out.setdefault(f, []).append(a)
        return {"files": list(map(list, out.items())), "unread": ""}

    def _presets(self):
        from gui import toolkit
        return toolkit.presets_file(self.folder)


def main():
    out, folder = sys.stdout, os.path.abspath(sys.argv[1])
    sys.stdout = sys.stderr                          # nothing but answers on stdout
    sys.dont_write_bytecode = True
    sys.path.insert(0, folder)

    def say(r):
        out.write(json.dumps(r) + "\n")
        out.flush()
    try:
        a = Rows(folder)
        say({"ready": where.settings_of(folder)})
    except BaseException as e:
        return say({"error": f"{type(e).__name__}: {e}"[:400]})
    for line in sys.stdin:
        try:
            q = json.loads(line)
            r = {"look": a.look, "each": a.each, "propose": a.propose, "plan": a.plan, "replaced": a.replaced, "makes": a.makes, "room": a.room}[q["op"]](q)
        except (Exception, SystemExit) as e:
            r = {"error": f"{type(e).__name__}: {e}"[:400]}
        say(r)
    if a.silent:
        os._exit(0)                                  # a thread still waits for that drive


if __name__ == "__main__":
    main()
