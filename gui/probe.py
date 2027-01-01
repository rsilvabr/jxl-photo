"""A child process that asks jxl-photo's own functions, one JSON line per
question, so the window never copies a rule of the scripts. Reads only."""
import contextlib
import json
import logging
import os
import re
import sys
import tempfile
import time
from pathlib import Path


def main():
    out = sys.stdout
    sys.stdout = sys.stderr                    # nothing but answers on stdout
    sys.path.insert(0, sys.argv[1])
    sys.dont_write_bytecode = True
    import jxl_photo_common as common
    if sys.argv[2:] != ["words"]:              # (that question, and those that go with it, need no more, and the others take three seconds)
        import jxl_jpeg_transcoder as tr
        import jxl_recompressor as re_
        import jxl_tiff_decoder as de
        import jxl_tiff_encoder as en
    if __package__:
        from . import colours as cl, jxlhead, options
    else:
        import colours as cl                   # (beside this file)
        import jxlhead
        import options
    logging.disable(logging.CRITICAL)

    def runs(script):
        """The copies jxl-photo was told to run, as that script would take them."""
        choose = getattr(common, "_use_chosen_programs", None)
        why = choose(Path(sys.argv[1]).resolve(), script) if choose else None
        if why:
            raise RuntimeError(why)

    def about(q):
        unsafe = [f"{m.__name__}.{n}" for m in (en, tr, re_, de)
                  for n in ("DELETE_SOURCE", "DELETE_SKIPPED") if getattr(m, n, False)]
        unsafe += [f"{m.__name__}.OVERWRITE_GUARD" for m in (en, tr, re_, de)
                   if not getattr(m, "OVERWRITE_GUARD", True)]
        overlay, menu = en._settings_overlay_path(), options.standing((en, de, tr, re_))
        return {"version": en.TOOLKIT_VERSION, "thumb": bool(en._explorer_thumbnail_wanted(False)), "settings": str(overlay or ""), "unsafe": unsafe, "menu": menu, "scan_distance": en.SCAN_DISTANCE,
                "tiff": {"bits": int(de.DJXL_OUTPUT_DEPTH), "pack": {"uncompressed": "none"}.get(de.TIFF_COMPRESSION, de.TIFF_COMPRESSION), "preview": "yes" if de.ADD_JPEG_PREVIEW else "no"},
                "turned": tr.JPEG_ORIENTATION,
                "memory": {k: [float(m.WORKER_MEMORY_FRACTION), str(m.WORKER_MEMORY_LIMIT)] for k, m in (("masters", en), ("copies", re_))}}

    def icc(q):
        runs("jxl_tiff_encoder.py")
        en.ICC_CACHE_DIR_OVERRIDE = Path(q["cache"])
        data = Path(q["file"]).read_bytes()
        return {"embed": bool(en.should_embed_icc_in_png(data, lossy=True,
                                                         tiff_path=Path("preview"),
                                                         distance=float(q["d"])))}

    def kinds(q):
        """Per TIFF: "scan", "8bit" or "" as the encoder would treat it, and
        whether a scan is only its guess: a TIFF that names neither a program nor
        a camera. scan_distance: what it gives scans, None when that is what any
        other TIFF gets; the user's own settings file can have changed it. pages:
        the names of the JXLs it becomes, the photo's first; [] when that can't be told. touch:
        what of that is so only because the settings file says it (options.py: touched). doubt: it is taken
        for no scan because it names a program, and it names no camera: so does a scan that an editor saved again."""
        r, guess, pages, touch, doubt = [], [], [], [], []
        mine = [(n, en._SETTINGS_OVERLAY["script"][n]) for n in options.READ_BY if n in en._SETTINGS_OVERLAY["applied"] and getattr(en, n) != en._SETTINGS_OVERLAY["script"].get(n)]
        for p in q["files"]:
            it, names, by = "", [], []
            doubt.append(False)
            try:
                real, small, info = en._analyze_tiff_pages(Path(p))
                info = info or {}
                names = en._planned_page_names(Path(p).stem, real, small, page_info=info)
                by = options.touched(en, info, real, small, Path(p).stem, mine) if mine else []
                kind = en._scan_kind(info)
                if en._scan_distance_applies(kind):
                    it = "scan"
                elif kind is None and 0 < int((info.get(0) or {}).get("bits") or 0) <= 8:      # (_record_scan: never a scan)
                    it = "8bit"
                guess.append(it == "scan" and en._scan_reason(info) == "guessed")
                doubt[-1] = kind is None and bool(str((info.get(0) or {}).get("software") or "").strip()) and not (info.get(0) or {}).get("camera")
            except Exception:
                it = ""
                guess.append(False)
            r.append(it)
            pages.append(names)
            touch.append(by)
        return {"kinds": r, "guess": guess, "pages": pages, "touch": touch, "doubt": doubt, "scan_distance": en.SCAN_DISTANCE,
                "eight_bit_up_to": float(en.EIGHT_BIT_LOSSLESS_UP_TO)}

    def gone(path):
        """Does nothing lie there now? Not when nobody can say; a reader without a card holds nothing."""
        try:
            os.lstat(path)
            return False
        except (FileNotFoundError, NotADirectoryError):
            return True
        except OSError as e:
            return getattr(e, "winerror", 0) == 21

    def ours(src, photo, f):
        """Does the mark of the JXL f name this photo? "mine", "" (no), or "sum": it names the
        same path on another drive letter, and only the photo's bytes can tell. A mark is a sum
        of the photo's whole path. A library whose drive got another letter, photos and JXLs
        together, needs no reading: the JXL lies on the photo's own drive, and at the path
        it names there is nothing now. No share, and no path in another spelling. Only for what
        Convert calls "there": a routine decides about replacing (whose)."""
        if not src or src == common._source_path_id(photo):
            return "mine" if src else ""
        p, ident = os.path.normcase(os.path.abspath(photo)), getattr(common, "_norm_path_id", None)
        if not ident or not re.match(r"[a-z]:\\", p):
            return ""
        was = next((chr(c) + p[1:] for c in range(97, 123) if src == ident(chr(c) + p[1:])), "")
        return "" if not was else "mine" if os.path.normcase(os.path.abspath(f))[:2] == p[:2] and gone(was) else "sum"

    def marks_of(files):
        """What JXLs say about where they come from: {path: {"src", "srcsum", "group", "pages",
        "derived", "jpeg" (it holds a whole JPEG), "k": "" or "damaged" or "unread"}}. Read
        here; ExifTool only for those whose notes are packed."""
        out, packed = {}, []
        for f in files:
            a = out[f] = {"src": None, "srcsum": None, "group": None, "pages": None, "derived": False, "jpeg": False, "k": ""}
            p = Path(f)

            def look(t):
                return common._jbrd_box_state(p), common._header_fields(p), notes(t)
            try:
                (inside, h, got), _ = visit(p, None, look)
            except OSError:
                a["k"] = "unread"
                continue
            except Exception:
                a["k"] = "damaged"
                continue
            a["jpeg"] = inside is True
            if a["jpeg"]:
                continue
            if inside is None or h is None:
                a["k"] = "damaged"
            elif got is None:
                packed.append(f)
            else:
                try:
                    values = common._xmp_text_map([common._xmp_packet_utf8(got[0])])[0] if got[0].strip(b"\0 \t\r\n") else {}
                except ValueError:
                    a["k"] = "damaged"
                    continue
                tokens = values.get((common._DC_NS, "relation"), ())
                for t in (tokens,) if isinstance(tokens, str) else tokens:
                    t = str(t).strip()
                    if t.startswith(en.SRC_PREFIX):
                        a["src"] = t[len(en.SRC_PREFIX):]
                    elif t.startswith(en.SRCSUM_PREFIX):
                        a["srcsum"] = t[len(en.SRCSUM_PREFIX):]
                    elif t.startswith(en.MULTIPAGE_XMP_MARKER):
                        a["group"] = t[len(en.MULTIPAGE_XMP_MARKER):]
                    elif t.startswith(en.PAGES_XMP_PREFIX):
                        n = t[len(en.PAGES_XMP_PREFIX):]
                        a["pages"] = int(n) if n.isascii() and n.isdigit() else -1
                    elif t.startswith(common.DERIVED_MARK_PREFIX):
                        a["derived"] = True
        if packed:
            runs("jxl_tiff_encoder.py")
            one, two = en._read_source_markers_batch([Path(f) for f in packed]), en._read_page_markers_batch([Path(f) for f in packed])
            for f in packed:
                x, y = one.get(str(Path(f))) or {}, two.get(str(Path(f))) or {}
                out[f].update(src=x.get("src"), srcsum=x.get("srcsum"), derived=bool(x.get("derived")), group=y.get("group"), pages=y.get("pages"), k="unread" if x.get("unread") else "")
        return out

    def came_from(q):
        """Of each [TIFF, [JXLs]]: which of these the mark the decoder left in the TIFF names, or "".
        Only one that is there now and can be read as a JXL; the same path on another
        drive letter only where nothing else can be meant (ours)."""
        def good(f):
            return common._path_state(f) == common.PATH_PRESENT and common._jbrd_box_state(Path(f)) is not None and bool(common._header_fields(Path(f)))
        out = []
        for tiff, jxls in q["files"]:
            try:
                src = [t[len(en.SRC_PREFIX):] for t in en._tiff_marks(Path(tiff), [])["tokens"] if t.startswith(en.SRC_PREFIX)]
                out.append(next((f for f in jxls if any(ours(x, f, tiff) == "mine" for x in src) and good(f)), ""))
            except Exception:                  # it can't be read: then it names nobody
                out.append("")
        return {"named": out}

    def came_back(q):
        """Is this TIFF still what the decoder wrote, and are the JXLs it was made from still
        those, all of its pages? jxl: the photo's; pages: what may be a page of it there, and it
        itself. Both are proven by the scripts' own marks: the sum of the JXLs' bytes and the sum of
        the TIFF's pixels, so all of them are read whole. Without such a mark: no. What somebody
        wrote into it (a caption, a rating, turned by its tag) is found by the check of the notes
        that the decoder makes of what it writes."""
        runs("jxl_tiff_decoder.py")
        t, marks = Path(q["tiff"]), en._tiff_marks(Path(q["tiff"]), [])["tokens"]
        said = lambda start: [x[len(start):] for x in marks if x.startswith(start)]
        files = [q["jxl"]]
        if len(q["pages"]) > 1:
            norm = lambda f: os.path.normcase(str(f))
            g = next((g for g in groups({"files": q["pages"]})["groups"] if norm(q["jxl"]) in map(norm, g["files"])), None)
            if g is None or g["state"]:
                return {"same": False}
            files = g["files"]
        large = [f for f in files if not en._parse_output_page_suffix(Path(f).stem)[2]]      # (the decoder can be told to leave the small pages out)
        if not any(l and de._file_content_id([Path(f) for f in l]) in said(de.SRCSUM_PREFIX) for l in dict.fromkeys((tuple(files), tuple(large)))):
            return {"same": False}
        with de.tifffile.TiffFile(str(t)) as f:
            n = len(f.pages)
        pairs = [(Path(f), t, 0, i) for i, f in enumerate(files)] if n == len(files) else [(Path(files[0]), t, 0, 0)]
        why = common._metadata_judge(de._G, Path(files[0]), t, "jxl->tiff", pairs=pairs)
        if why and why[0] == "unexpected":           # (what a decode can't carry is no edit)
            return {"same": False}
        record = next(iter(said(de.PIXSUM_PREFIX)), None)
        real, de._read_pixsum_marker = de._read_pixsum_marker, lambda _: record      # (read above; else ExifTool is started for each)
        try:
            if de._decoded_tiff_edited(t, for_delete=True):
                return {"same": False}
        finally:
            de._read_pixsum_marker = real
        with de.tifffile.TiffFile(str(t)) as f:      # a page that came later is an edit too; the decoder itself adds a small preview at the most
            more = f.pages[int(record.split(":")[0]):]
            return {"same": all(p.is_reduced for p in more)}

    lists = {}                                 # a folder -> (its checksums.md5 as it was, {a name in it: the sum of the JPEG that went in})

    def lines_in(folder):
        """What checksums.md5 says there: the last line about a name counts, as for the scripts
        (read_md5_db). They read a name without a space at its beginning; here it has it too."""
        f = os.path.join(folder, tr.CHECKSUMS_FILENAME)
        try:
            s = os.stat(f)
            if folder in lists and lists[folder][0] == (s.st_size, s.st_mtime_ns):
                return lists[folder][1]
            out = {}
            with open(f, encoding="utf-8-sig", errors="replace") as t:
                for x in t:
                    a = x.split(None, 1)
                    if len(a) == 2 and not x.startswith("#"):
                        for name in (a[1].lstrip("*").strip(), x.rstrip("\r\n")[len(a[0]) + 2:]):
                            out[name] = a[0]
            lists[folder] = (s.st_size, s.st_mtime_ns), out
            return out
        except OSError:
            return {}

    def packed(q):
        """Is this JPEG byte for byte the one that was packed into the JXL, by the line in
        checksums.md5? "none": there is no such line. The JPEG is read whole."""
        want = lines_in(os.path.dirname(q["jxl"])).get(os.path.basename(q["jxl"]))
        return {"same": "none" if not want else tr.md5_of_file(Path(q["jpeg"])).lower() == want.lower()}

    def others(q):
        """Of each [photo, a file that was made from it, by its name]: does that one say that its
        picture was taken at another moment? The scripts' own witness for "another photo of the same
        name"; without two moments it is no."""
        out = []
        for photo, made in q["files"]:
            p = Path(made)
            says = common._jxl_says(p) if p.suffix.lower() == ".jxl" else common._image_says(p)
            out.append(bool(common._other_moment(common._picture_moments(Path(photo)), says.moment)))
        return {"others": out}

    def there(q):
        """Of each [JXL, photo of its name]: [whose it is, is a line about it in
        checksums.md5?]. "mine": it says that it was made of this very photo; "sum": that has to be
        asked of the photo's bytes (ours, same); "jpeg": it
        holds a whole JPEG; "other": it says another photo; "none": it says nothing of the
        kind; "damaged", "unread". The line is asked for JPEGs only."""
        marks, out = marks_of(list(dict.fromkeys(f for f, _ in q["files"]))), []
        for f, photo in q["files"]:
            m, line = marks[f], False
            mine = ours(m["src"], photo, f) if not m["derived"] else ""
            mine = "" if mine == "sum" and not m["srcsum"] else mine
            if m["jpeg"]:
                l, name = lines_in(os.path.dirname(f)), os.path.basename(f)
                line = name in l or name.lower() in {x.lower() for x in l}
            out.append(["jpeg" if m["jpeg"] else m["k"] or mine or ("other" if m["src"] else "none"), line])
        return {"there": out}

    def left(q):
        """Which of the photos of these [photo, the JXL of its name] stand where an original was set aside, or
        deleted for good, and are not that one? Their dates say nothing of them (_aside_left)."""
        return {"left": sorted(common._aside_not_by_date([tuple(x) for x in q["files"]]))}

    def says(q):
        """Of each [a result, a photo of its name], what the file says of itself. "own": it was made of this very
        photo, by the scripts' own marks: a master names its TIFF (ours), a TIFF that came back its JXL (came_from).
        "other": it names another one, or its picture was taken at another moment (others), or it is a copy where a
        master should be. "": nothing; a copy names nobody, be it a JXL, a JPEG or a PNG, nor does a packed JPEG."""
        a_jxl = lambda f: f.lower().endswith(".jxl")
        marks = marks_of(list(dict.fromkeys(f for f, _ in q["files"] if a_jxl(f))))
        out = []
        for (f, photo), late in zip(q["files"], others({"files": [[p, f] for f, p in q["files"]]})["others"]):
            m, own, named = marks.get(f), False, []
            if m and not a_jxl(photo):
                own, named = not m["derived"] and ours(m["src"], photo, f) == "mine", [m["src"]] if m["src"] else []
            elif f.lower().endswith((".tif", ".tiff")) and a_jxl(photo):
                own = bool(came_from({"files": [[f, [photo]]]})["named"][0])
                with contextlib.suppress(Exception):
                    named = [t[len(en.SRC_PREFIX):] for t in en._tiff_marks(Path(f), [])["tokens"] if t.startswith(en.SRC_PREFIX)]
            wrong = bool(m and m["derived"] and not a_jxl(photo)) or bool(named) and not any(ours(x, photo, f) for x in named)
            out.append("other" if late or not own and wrong else "own" if own else "")
        return {"says": out}

    def same(q):
        """Was this JXL made of these very bytes? The photo is read whole for it."""
        m = marks_of([q["jxl"]])[q["jxl"]]
        return {"same": bool(m["srcsum"]) and not m["derived"] and m["srcsum"] == en._file_content_id(Path(q["photo"]))}

    def proven(q):
        """A packed JPEG was taken out again and is the very same file: the two lines the
        scripts write about it, where a killed run did not come that far. One that is there and
        right is not written again."""
        f = Path(q["jxl"])
        a, b = tr.md5_of_file(Path(q["jpeg"])), tr.md5_of_file(f)
        return {"done": bool((tr.read_md5_db(f) == a or tr.store_md5_db(f, a)) and (tr.read_jxl_self_hash_db(f) == b or tr.store_jxl_self_hash_db(f, b)))}

    def pages(q):
        """Of each [TIFF, folder]: how do its JXLs stand there? state:
        "none"    none of them is there
        "whole"   all are, or what is missing was left out when they were made
        "finish"  the ones in `missing` are, by a run that adds them and changes no
                  other ("all": told to take the small pages too; by itself it
                  leaves out one that the photo's JXL stands there without)
        "old"     some are missing, and one that is there is older than the TIFF:
                  a run would replace it by date
        "other"   some are missing, and one that is there does not say that it was
                  made from this TIFF
        "set"     the same, but it is one of another set of pages of this TIFF
        "jpeg"    what is there is the JPEG of its name
        "damaged" one that is there can't be read as a JXL
        "unread"  it can't be told.
        lack: which pages of the TIFF are missing, counted from 1. sum: a JXL of it that names
        another drive letter, where the photo's bytes have to be asked (ours, same).
        prove: right before a page is added. Beside pages that name another drive letter
        the script gives it their number only when their sum of the TIFF's bytes is right;
        else nothing would ever join them. So that is asked here too: "other"."""
        runs("jxl_tiff_encoder.py")
        out, asked = [], {}
        for tiff, folder in q["files"]:
            t, a = Path(tiff), {"state": "unread", "names": [], "missing": [], "lack": [], "all": False}
            out.append(a)
            try:
                real, small, info = en._analyze_tiff_pages(t)
                a["names"] = names = en._planned_page_names(t.stem, real, small, page_info=info)
                there = {n: common._path_state(Path(folder) / n) for n in names}
                if not names or any(s not in (common.PATH_PRESENT, common.PATH_ABSENT) for s in there.values()):
                    continue
                a["missing"] = [n for n in names if there[n] == common.PATH_ABSENT]
                if len(a["missing"]) == len(names):
                    a["state"] = "none"
                    continue
                kept = [n for n in names if n not in a["missing"]]
                asked[len(out) - 1] = (t, [Path(folder) / n for n in kept], real, small, info)
            except Exception:
                a["state"] = "unread"
        marks = marks_of([str(f) for _, l, *_ in asked.values() for f in l]) if asked else {}
        for i, (t, there, real, small, info) in asked.items():
            a, names = out[i], out[i]["names"]
            said = [marks.get(str(f)) or {} for f in there]
            mine = [ours(m["src"], t, f) for m, f in zip(said, there)]
            a["sum"] = str(there[0]) if "sum" in mine else ""
            thumb = {n for n in names if en._parse_output_page_suffix(Path(n).stem)[2]}
            a["lack"] = sorted((en._parse_output_page_suffix(Path(n).stem)[1] or 0) + 1 for n in a["missing"])
            sets = {m.get("pages") for m in said}
            groups = {m.get("group") for m in said}
            first = [n for n in names if n not in thumb]
            if any(m["k"] == "unread" for m in said):
                a["state"] = "unread"
            elif any(m["k"] == "damaged" for m in said):
                a["state"] = "damaged"
            elif said[0]["jpeg"]:
                a["state"] = "jpeg"
            elif any(not x or m["derived"] for m, x in zip(said, mine)) or en.OVERWRITE is True:
                a["state"] = "other"
            elif not a["missing"]:
                a["state"] = "whole"
            elif len(sets) != 1 or len(groups) != 1:
                a["state"] = "set"
            elif sets == {None} and set(a["missing"]) <= thumb and len(first) == 1 or sets == {len(first)} and set(a["missing"]) == thumb:
                a["state"] = "whole"                # the small pages were left out on purpose
            elif any(os.stat(t).st_mtime > os.stat(f).st_mtime for f in there):
                a["state"] = "old"
            elif sets == {len(names)}:
                a["all"] = bool(thumb & set(a["missing"]))
                same = en._planned_page_names(t.stem, real, small, thumbnail_mode="include", page_info=info)
                a["state"] = "finish" if not a["all"] or sorted(same) == sorted(names) else "set"
            elif sets == {len(first)} and not thumb & {f.name for f in there}:
                a["state"], a["missing"] = "finish", [n for n in a["missing"] if n not in thumb]
                a["lack"] = sorted((en._parse_output_page_suffix(Path(n).stem)[1] or 0) + 1 for n in a["missing"])
            else:
                a["state"] = "set"
            if q.get("prove") and a["state"] == "finish" and any(m["src"] != common._source_path_id(t) for m in said):
                try:
                    same = {m["srcsum"] for m in said} == {en._file_content_id(t)}
                except OSError:
                    same = False
                if not same:
                    a["state"] = "other"
        return {"pages": out}

    def alone(path):
        """Can it be opened for nobody but this process? Not while any program has it open."""
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = ctypes.c_void_p
        h = k.CreateFileW(str(path), 0x80000000, 0, None, 3, 0x00200000, None)      # to read, shared with nobody, a link as itself
        if h in (None, ctypes.c_void_p(-1).value):
            return False
        k.CloseHandle(ctypes.c_void_p(h))
        return True

    def clock(folder):
        """How much later the drive's clock is than this computer's, by a file that goes
        by itself; None when none can be made there: then nothing is taken away either."""
        import uuid
        f = folder / f"{uuid.uuid4().hex}_jxl-photo.tmp"
        try:
            h = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_TEMPORARY", 0))
            try:
                d = os.fstat(h).st_mtime - time.time()
            finally:
                os.close(h)
            return d if abs(d) > 1 else 0.0
        except OSError:
            return None

    def target(q):
        """Can copies be made in the colours of this profile file? "" or why not: "icc" (it is
        none), "rgb" (for grey or for printing inks), "a2b" (a scanner's or a camera's: it only says
        what its own numbers mean, and nothing can be converted into it), "cut" (not whole, or damaged):
        its header names its length, and a small picture is converted into it as the scripts do it.
        Of a file that is cut ImageMagick may say nothing at all, and leave the colours as they were."""
        import numpy as np
        try:
            _, data = re_._resolve_output_icc(q["file"])
        except (OSError, ValueError):
            data = Path(q["file"]).read_bytes()
            return {"why": "rgb" if len(data) >= 128 and data[36:40] == b"acsp" else "icc"}
        if int.from_bytes(data[:4], "big") != len(data):
            return {"why": "cut"}
        if common._icc_a2b_only(data):
            return {"why": "a2b"}
        runs("jxl_jpeg_transcoder.py")
        x = np.linspace(0, 65535, 32).astype(np.uint16)
        small = np.stack([np.stack([x] * 3, -1), np.stack([x, x[::-1], x // 2], -1)])      # from black to white, and some colours
        with tempfile.TemporaryDirectory(dir=tr.TEMP_DIR) as t:
            a, b = Path(t) / "small.png", Path(t) / "out.png"
            a.write_bytes(common.make_png_bytes(small, re_._adobe_rgb_icc_bytes()))
            r = tr._run_captured(["magick", str(a), *tr._magick_icc_args(q["file"], [], Path(t)), "-depth", "16", *tr._MAGICK_KEEP_ICCP, f"png:{b}"], 60)
            if r.returncode or not b.exists() or common._png_iccp(b) != data:
                c = Path(t) / "other.png"            # is it the profile, or can nothing be converted now?
                r = tr._run_captured(["magick", str(a), *tr._magick_icc_args("sRGB", []), f"png:{c}"], 60)
                if r.returncode or not c.exists():
                    raise RuntimeError("magick: " + tr._stderr_tail(r.stderr))
                return {"why": "cut"}
            from PIL import Image
            with Image.open(b) as i:
                y = np.asarray(i.convert("RGB")).astype(int)[0].sum(-1)
        return {"why": "" if y.max() - y.min() > 48 else "cut"}

    def one_way(q):
        import base64
        return {"one_way": common._icc_a2b_only(base64.b64decode(q["icc"]))}

    def beside(q):
        """The original copied into the folder of its JXL, by the scripts' own function
        (compared, noted, never over a file, the original untouched): copied, there, in_place or not_sent."""
        photo = Path(q["photo"])
        state, words = common._send_original(en, photo, Path(q["folder"]) / photo.name)
        return {"state": state, "words": words}

    def sent(q):
        """[[a file, the photo it was copied from], ...]: what beside() has noted in these
        folders, as far as it is still that size and that photo is still there."""
        out = []
        for folder in q["folders"]:
            for e in common._ledger_read(folder).values():
                f = os.path.join(folder, e["name"])
                try:
                    if e["how"] == "copied" and e["source"] and os.path.getsize(f) == e["size"] and common._path_state(e["source"]) == common.PATH_PRESENT:
                        out.append([f, str(e["source"])])
                except OSError:
                    pass
        return {"sent": out}

    def sweep(q):
        """The scripts' own broom for what a run that was killed was making of these
        names in this folder. since: when it noted them; until: when this sweep began;
        last: its last sign of life. Taken is what is not older than its note, not
        younger than the sweep, open in no program, and either not later than that last
        sign or, as the scripts have it, older than an hour. A whole JXL whose own JXL is not
        there stays, as in the scripts: it may be the photo. One that was cut is none, and
        goes. n: how many went, left: how many of them are still there. By the same rule the lock beside checksums.md5 goes: a
        writer keeps it open, so Windows deletes none that is in use."""
        if not q["names"]:
            return {"n": 0, "left": 0}
        folder = Path(q["folder"])
        ahead, wanted = clock(folder), {y for x in q["names"] for y in (x, Path(x).stem)}
        newest, hour = common._newest_file_time, en._STAGING_MIN_AGE_SECONDS
        lock = tr.CHECKSUMS_FILENAME + ".lock" if tr.CHECKSUMS_FILENAME in wanted else ""

        def of_it():
            """[(the file, its newest date by this computer's clock)]"""
            with os.scandir(folder) as es:
                for e in es:
                    m = en._ORPHAN_TEMP_RE.match(e.name)
                    if (m and m.group(1) in wanted or e.name == lock) and e.is_file(follow_symlinks=False):
                        t = newest(os.stat(e.path)) - (ahead or 0)
                        if t >= q["since"]:
                            yield e, t
        good = [] if ahead is None else [e for e, t in of_it() if t <= q["until"] and (q["last"] is not None and t <= q["last"] or t < q["until"] - hour) and alone(e.path)]

        locks, good, n = [e for e in good if e.name == lock], [e for e in good if e.name != lock], 0
        for e in locks:
            try:
                os.unlink(e.path)
                n += 1
            except OSError:
                pass

        with os.scandir(folder) as es:         # the JXLs they belong to: without them the broom takes every leftover for a photo's last copy
            beside = [e for e in es if e.name.lower() in {f"{Path(x).stem}.jxl".lower() for x in q["names"]}]

        class Only:                            # (the broom looks for itself: it is shown these and no others)
            def __getattr__(self, name):
                return getattr(os, name)

            def scandir(self, _):
                return iter(good + beside)
        if good:
            common.os, en._STAGING_MIN_AGE_SECONDS = Only(), 0
            common._newest_file_time = lambda st: 0
            try:
                n += en._sweep_orphan_temps([folder / x for x in q["names"]])
            finally:
                common.os, en._STAGING_MIN_AGE_SECONDS, common._newest_file_time = os, hour, newest
                common._LONE_LEFTOVERS.clear()
            there = {e.name.lower(): e.name for e in beside}
            for e in good:
                try:
                    if os.path.lexists(e.path) and common._jxl_of_leftover_gone(e.path, there) and common._jxl_whole(e.path) is False:
                        os.unlink(e.path)
                        n += 1
                except OSError:
                    pass
        return {"n": n, "left": sum(1 for _ in of_it())}

    def groups(q):
        """Which JXLs of one folder become one TIFF, and its name, as the
        decoder itself sorts them. A scan of several pages is several JXLs."""
        runs("jxl_tiff_decoder.py")
        read, marks = de._read_multipage_markers_batch, {}

        def keep(files):
            m = read(files)
            marks.update(m)
            return m
        de._read_multipage_markers_batch = keep
        try:
            found = de.collect_multipage_groups([Path(f) for f in q["files"]])
        finally:
            de._read_multipage_markers_batch = read
        # Pages the decoder refuses to put together: nothing tells which belong.
        mixed = {marks[p]["group"] for p, _ in de._group_conflicts if p in marks}
        out = []
        for main_, entries in found.items():
            m = marks.get(str(main_)) or {}
            state = de._incomplete_groups.get(os.path.normcase(str(main_)), "")
            if m.get("group") and m["group"] in mixed:
                state = "mixed"
            elif os.path.normcase(str(main_)) in de._mpg_marker_failures:
                state = "unread"
            out.append({"files": [str(e[0]) for e in entries], "state": state, "real": sum(not e[2] for e in entries),      # (real: without its small pictures)
                        "name": de._group_naming_path(main_, entries, len(entries) > 1)
                        .with_suffix(".tif").name,
                        "copy": bool(m.get("derived")), "jpeg": bool(common.has_jbrd_box(main_))})
        return {"groups": out}

    class Visit:
        """An open file for functions that would each open it again."""

        def __init__(self, f):
            self.read, self.seek, self.tell, self.fileno = f.read, f.seek, f.tell, f.fileno

        def __enter__(self):
            self.seek(0)
            return self

        def __exit__(self, *a):
            pass

    def depth(f, header):
        """The bits of what a JXL was made of, 0 when that is not sure. The
        encoder keeps a TIFF of 8 bits in 16 and writes a mark; the rule is the
        scripts' (jxl_jpeg_transcoder._master_bits): the mark, else the header. But
        a file that has their other marks, or may have some that can't be read
        here, is never given the header's 16."""
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return header                      # no boxes, so no marks
        boxes, picture, xmp, theirs = common._jxl_boxes(f, end), False, None, False
        if not boxes or sum(boxes[-1][1::2]) != end:
            return 0                           # damaged: it may have had some
        for kind, at, head, size in boxes:
            f.seek(at + head)
            if kind in (b"jxlc", b"jxlp"):
                picture = True
            elif kind == b"brob":
                inner = f.read(4)
                if inner == b"xml ":
                    return 0
                theirs |= inner == b"Exif"
            elif kind == b"xml ":
                if picture or size > 1 << 24:
                    return 0
                xmp = f.read(size - head) if xmp is None else xmp
            elif kind == b"Exif":
                data = f.read(min(size - head, 1 << 20))
                theirs |= b"jxl-photo" in data or b"cjxl d=" in data
        if xmp is not None:
            xmp = common._xmp_packet_utf8(xmp)
            try:
                got = common._xmp_text_map([xmp])[0].get((common._DC_NS, "relation"), ())
            except ValueError:
                return 0
            for t in (got,) if isinstance(got, str) else got:
                n = t.removeprefix(common.DEPTH_MARK_PREFIX) if isinstance(t, str) else t
                if n != t:
                    return int(n) if n.isascii() and n.isdigit() and 0 < int(n) <= 64 else 0
            theirs |= b"jxlphoto-" in xmp or b"cjxl d=" in xmp
        return 0 if theirs and header > 8 else header

    def visit(p, was, look):
        """look(f) in one visit of the file, and whether it is still the file
        that was found: was = its size and date then."""
        def same():
            s = os.fstat(f.fileno())
            return not was or [s.st_size, s.st_mtime_ns] == list(was)
        try:
            with open(p, "rb") as f:
                common.open = lambda *a, **k: Visit(f)       # what the scripts' functions call `open`
                before = same()
                return look(f), before and same()
        finally:
            vars(common).pop("open", None)

    def noted(f):
        """(the photo's own profile, which the scripts write into the notes of a JXL, its
        marks): b"" when there is none, or when the notes can't be read here."""
        got = notes(f)
        if not got or not (b"ICC" in got[0] or b"iccprofile" in got[0]):
            return b"", ()
        try:
            values = common._xmp_text_map([common._xmp_packet_utf8(got[0])])[0]
        except ValueError:
            return b"", ()
        tokens = values.get((common._DC_NS, "relation"), ())
        tokens = (tokens,) if isinstance(tokens, str) else tokens
        return common._carried_icc(values.get(("http://ns.adobe.com/xap/1.0/", "CreatorTool"), ""), tokens) or b"", tokens

    def colour(f, h, inside):
        """[its name (colours.py), is it grey?]. What the header names counts, and the
        profile in the notes where it is the same one: another program can put other
        colours into the file and keep every note. [None, false]: that takes longer
        (colours): a profile lies packed in there, or the two do not agree. A packed JPEG
        has the notes of its JPEG, so they are not asked."""
        if not h:
            return ["?", False]
        if h["icc"]:
            return [None, False]
        icc = noted(f)[0] if inside is False else b""
        if not icc:
            return list(cl.of_header(h.get("colour")))
        return list(cl.of_icc(icc)) if cl.agrees(icc, h.get("colour")) else [None, False]

    named = {}                                 # a packed profile, as it lies there -> [its name, is it grey?]

    def colours(q):
        """The same of the JXLs that take longer. As many as fit into `within` seconds,
        one at the least. A packed profile is unpacked by libjxl, which has to decode the
        whole photo for it: once for each profile, and a library has few. Notes that the
        header does not bear out (the scripts leave out a profile that libjxl would spoil,
        and the header says sRGB then) count only when the file's integrity record names
        the picture that is in it now; else the header's word stands, or nobody knows."""
        import subprocess
        import tempfile

        def one(p, was):
            def look(f):
                h, packed = common._header_fields(p), None
                icc, tokens = noted(f) if common._jbrd_box_state(p) is False else (b"", ())
                if h and h["icc"]:
                    for much, most in ((jxlhead.READ, 1 << 17), (jxlhead.LONG, jxlhead.LONG)):      # (a second or two for a long one, once for each; else the whole scan would be read)
                        try:
                            packed = jxlhead.profile(common._codestream_head(p, much) or b"", most)
                            break
                        except ValueError:
                            pass
                return h, packed, icc, tokens
            try:
                (h, key, icc, tokens), same = visit(p, was, look)
            except (OSError, ValueError):
                return ["?", False]
            if not same or not h:
                return ["?", False]
            if key is not None and key not in named:
                try:
                    runs("jxl_jpeg_transcoder.py")
                    with tempfile.TemporaryDirectory(prefix="jxlgui_") as tmp:
                        out = Path(tmp) / "a.icc"
                        subprocess.run(["djxl", str(p), "-", "--output_format=ppm", "--quiet", f"--orig_icc_out={out}"], stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=300)
                        named[key] = list(cl.of_icc(out.read_bytes()))
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    key = None
            if key is not None:
                return named[key]
            state = common._codesum_problem(None, p, tokens=list(tokens), count=False)[0] if icc else ""
            if state == "ok":
                return list(cl.of_icc(icc))
            return ["?", False] if h["icc"] or state == "none" else list(cl.of_header(h.get("colour")))
        out, end = [], time.monotonic() + q["within"]
        for p, was in zip(q["files"], q["was"]):
            try:
                out.append(one(Path(p), was))
            except Exception:
                out.append(["?", False])
            if time.monotonic() > end:
                break
        return {"colours": out}

    def jpegs(q):
        """Per JXL: "jpeg" when it holds a whole JPEG that can be taken out
        again, "pixels" when it was made from pixels, "unread"; "lossy" where
        the header alone says it; whether it needs a second look (words); its
        colours (colour); and what it says of where it comes from: some of "jpeg", "png",
        "jxl" (the recompressor made it) and "copy"."""
        def word(got):
            """Of its notes. What can't be read here says nothing."""
            xmp = (got or (b"",))[0]
            origin = re.search(re.escape(common.ORIGIN_PREFIX.encode()) + rb"(jpeg|png)", xmp)
            return [*([origin[1].decode()] if origin else []), *(["jxl"] if b"jxl_recompressor" in xmp else []), *(["copy"] if common.DERIVED_MARK_PREFIX.encode() in xmp else [])]
        def one(p, was):
            def look(f):
                inside = common._jbrd_box_state(p)
                h = common._header_fields(p) if inside is not None else None
                try:
                    col = colour(f, h, inside)
                    says = ["jpeg"] if inside else word(notes(f)) if inside is False else []
                except Exception:
                    col, says = ["?", False], []
                return inside, h and inside is False and h["xyb"], col, says
            try:
                (inside, xyb, col, says), same = visit(p, was, look)
            except OSError:
                inside, xyb, col, says, same = None, None, None, [], False
            return ({True: "jpeg", False: "pixels", None: "unread"}[inside], "lossy" if xyb and same else "",
                    inside is False and xyb is False and same, col if col and same else ["?", False], says)
        got = [one(Path(p), w) for p, w in zip(q["files"], q.get("was") or [None] * len(q["files"]))]
        return dict(zip(("kinds", "stored", "look", "colours", "says"), map(list, zip(*got)))) if got else {"kinds": [], "stored": [], "look": [], "colours": [], "says": []}

    def words(q):
        """Per JXL that is neither lossy nor holds a JPEG: ["lossless" or "", not
        sure (jxlhead.py), the bits of a lossless one]. As many of them as fit
        into `within` seconds, one at the least. Nothing is said of a file that is not the one
        that was found."""
        def one(p, was):
            def look(f):
                h = common._header_fields(p)
                word = jxlhead.stored(common._codestream_head(p, jxlhead.READ) or b"") if h and h["xyb"] is False else ""
                return [word, depth(f, h["bits"]) if word else 0]
            try:
                got, same = visit(p, was, look)
            except Exception:
                same = False
            return got if same else ["", 0]
        out, end = [], time.monotonic() + q["within"]
        for p, was in zip(q["files"], q["was"]):
            out.append(one(Path(p), was))
            if time.monotonic() > end:
                break
        return {"words": out}

    def notes(f):
        """The metadata of a JXL that can be read here: (its XMP, its EXIF, does one
        of them lie behind the picture?), b"" for what it has not; None when it is
        packed or damaged: then nothing is known, not even that there is nothing."""
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            return b"", b"", False
        boxes, picture, late, got = common._jxl_boxes(f, end), False, False, {b"xml ": b"", b"Exif": b""}
        if not boxes or sum(boxes[-1][1::2]) != end:
            return None
        for kind, at, head, size in boxes:
            f.seek(at + head)
            if kind in (b"jxlc", b"jxlp"):
                picture = True
            elif kind == b"brob" and f.read(4) in got or kind in got and size > 1 << 24:
                return None
            elif kind in got and not got[kind]:
                got[kind], late = f.read(size - head), late or picture
        return got[b"xml "], got[b"Exif"], late

    def history(xmp):
        """The parameters of its History's entries, oldest first (ExifTool's
        HistoryParameters)."""
        import xml.etree.ElementTree as ET
        mm, ev = "{http://ns.adobe.com/xap/1.0/mm/}History", "{http://ns.adobe.com/xap/1.0/sType/ResourceEvent#}parameters"
        out = []
        for h in ET.fromstring(xmp.rstrip(b"\0 \t\r\n")).iter(mm):
            for li in h.iter(common._RDF + "li"):
                out += [v for e in li.iter() for v in ([e.get(ev)] if e.get(ev) is not None else [e.text or ""] if e.tag == ev else [])]
        return out

    def made(q):
        """Of a lossy JXL: [the distance of its last encode, how many with loss its
        notes name], "?" when it has such a note and nothing proves it, None
        without one. Another program can compress a photo again and keep every
        note. So a note counts only when the file's integrity record
        names the picture that is in it now: the scripts write that one
        with the note, and only right after an encode. The whole file is
        read for it."""
        p = Path(q["file"])

        def look(f):
            h = common._header_fields(p)
            if common._jbrd_box_state(p) is not False or not h or not h["xyb"]:
                return None
            got = notes(f)
            if got is None:
                return None
            xmp, exif = common._xmp_packet_utf8(got[0]), got[1]
            values = common._xmp_text_map([xmp])[0] if xmp.strip(b"\0 \t\r\n") else {}
            steps, own = history(xmp) if values else [], ""
            if len(exif) > 4:
                t = common._exif_blob_dirs(exif[4 + int.from_bytes(exif[:4], "big"):])[1]["IFD0"].get(305)
                own = bytes(t.value or b"").split(b"\0")[0].decode("utf-8", "replace") if t else ""
            desc = values.get((common._DC_NS, "description"), "")
            desc = desc if isinstance(desc, str) else next((x[10:] for x in desc if x.startswith("x-default=")), "")
            record = common._history_record(steps or None)
            chain, gen = common._merge_lineage_blocks(desc, own, record)      # as the recompressor reads it (_read_encode_params_batch)
            if not chain:
                return None
            tokens = values.get((common._DC_NS, "relation"), ())
            tokens = [tokens] if isinstance(tokens, str) else list(tokens)
            newest = next((s for s in reversed(steps) if s.startswith("jxl_")), "")
            last = common._ENCODE_TAG_RE.findall(newest)
            if got[2] or not last or not record or not float(last[-1][0]) > 0 or common._codesum_problem(None, p, tokens=tokens, count=False)[0] != "ok":
                return "?"
            origin = next((t.strip()[len(common.ORIGIN_PREFIX):] for t in tokens if t.strip().startswith(common.ORIGIN_PREFIX)), None)
            return float(last[-1][0]), max(gen, sum(float(d) > 0 for d, _ in chain)), origin
        try:
            got, same = visit(p, q["was"], look)
        except Exception:
            got = same = None
        if same and got and got != "?":
            import jxl_recompressor as rec                    # (half a second, once; never inside the visit: it reads files of its own)
            got = [got[0], got[1] + rec._hidden_generations(got[2])]
        return {"made": got if same else None}

    def distances(q):
        """Of each JXL: [the distance it was made at, is that proven?]; [None, false] when
        nothing says it, ["jpeg", true] of a packed JPEG. 0: without loss. prove: read
        them whole for the proof (made), as many as fit into `within` seconds."""
        out, end = [], time.monotonic() + q["within"]
        for f, was in zip(q["files"], q["was"]):
            p = Path(f)

            def look(f):
                h, inside = common._header_fields(p), common._jbrd_box_state(p)
                if inside is not False or not h:
                    return ["jpeg", True] if inside else [None, False]
                if h["xyb"] is False:
                    return [0, True] if jxlhead.stored(common._codestream_head(p, jxlhead.READ) or b"") else [None, False]
                got = notes(f)
                steps = history(common._xmp_packet_utf8(got[0])) if got and got[0].strip(b"\0 \t\r\n") else []
                last = common._ENCODE_TAG_RE.findall(next((s for s in reversed(steps) if s.startswith("jxl_")), ""))
                return [float(last[-1][0]), False] if last else [None, False]
            try:
                a, same = visit(p, was, look)
            except Exception:
                a, same = [None, False], True
            if same and q["prove"] and a[0] and not a[1] and time.monotonic() < end:
                m = made({"file": f, "was": was})["made"]
                a = [m[0], True] if isinstance(m, list) else a
            out.append(a if same else [None, False])
        return {"distances": out}

    def what(q):
        """What one JXL says about itself, read by the recompressor. state: is
        the picture in it the one the notes speak of? "ok", "none" (no record
        to check with), "bad" or "unread"; the whole file is read for it."""
        runs("jxl_recompressor.py")
        p = Path(q["file"])
        r = re_._read_encode_params_batch([p]).get(str(p)) or {"unread": True}
        chain = re_._merge_lineage_blocks(r.get("desc") or "", r.get("software") or "", r.get("history") or "")[0]
        label = re_._read_derived_markers_batch([p]).get(str(p))
        jpeg = common._jbrd_box_state(p) is True
        return {"unread": bool(r["unread"]) or label is False, "jpeg": jpeg, "state": "none" if jpeg else re_._codesum_problem(p, count=False)[0],
                "distance": (r.get("params") or [None])[0], "effort": (r.get("params") or [None, None])[1],
                "chain": [float(d) for d, _ in chain], "generations": int(r.get("gen") or 0),
                "before": re_._hidden_generations(r.get("origin"), r.get("unrecorded") or 0),
                "copy": label or "", "origin": r.get("origin") or "", "ours": bool(r.get("srcsum")),
                "scan": r.get("scan") or "", "page": bool(r.get("thumb") or r.get("mask"))}

    def held(f):
        """Of a file whose marks did not come: may it be a JXL all the same, to be asked again?"""
        try:
            with open(f, "rb") as t:
                return t.read(12).startswith((b"\xff\x0a", b"\0\0\0\x0cJXL "))
        except OSError:
            return True

    def whose(q):
        """Of each JXL: was it made by these scripts from one of these photos, by
        the mark that names the photo's place, on whatever drive letter, as the scripts read it
        (they refuse to replace one that names another letter, photo by photo)? "jpeg": it holds a JPEG, which no
        run of theirs replaces; "copy": a smaller or sRGB copy of theirs; "unread":
        it can't be read now; "" when nothing says so. files: [[JXL, [photos of its name]], ...]"""
        marks, out = en._read_source_markers_batch([Path(f) for f, _ in q["files"]]), []
        for f, photos in q["files"]:
            m = marks.get(str(Path(f))) or {}
            out.append("mine" if m.get("src") and any(common._record_names_path((m["src"],), p) for p in photos) and not m.get("derived") else
                       "copy" if m.get("derived") else "jpeg" if common.has_jbrd_box(Path(f)) else "unread" if m.get("unread") and held(f) else "")
        return {"whose": out}

    def lanes(q):
        """How the scripts themselves reckon the memory of a photo, in bytes a pixel, at this distance and
        effort: a master at the distance and one without loss (a copy begins as such a one, made quickly);
        copy: the smaller picture, side: the steps beside the encoder. unknown: the pixels of a photo that
        does not say them. share: how much of the free memory they use, [of RAM and paging file, of RAM],
        0 where they do not look at it. share, which in the question: in the place of their settings."""
        copies, d, e, share = q["task"] in ("srgb", "phone", "light"), float(q["d"]), int(q["e"]), [0.0, 0.0]
        for m in (en, re_) if copies else (en,):
            part, which = float(q.get("share") or m.WORKER_MEMORY_FRACTION), q.get("which") or m.WORKER_MEMORY_LIMIT
            for k, other in enumerate(("physical", "commit")):
                if part > 0 and which != other:
                    share[k] = min(share[k] or part, part)
        first = lambda d, e: en._cjxl_bytes_per_pixel(d, e, en.CJXL_BUFFERING, bool(en.CJXL_MODULAR)) + en._python_bytes_per_pixel(4)
        return {"share": share, "unknown": en._UNKNOWN_IMAGE_PIXELS, "lossy": first(d, e), "lossless": first(0, 1 if copies else e),
                "copy": re_._cjxl_bytes_per_pixel(d, e, re_.CJXL_BUFFERING) + re_._FAST_PNG_BYTES_PER_PIXEL if copies else 0,
                "side": re_._SIDE_STEP_BYTES_PER_PIXEL if copies else 0}

    def patience(q):
        """The user's settings of the scripts as they stand (held: as they stood when the run began), with so many times the time
        one step of a photo may take (cjxl, djxl, magick; ExifTool's follows). A time that
        he has set himself stays. None: they can't be read, or are set to a file that is not there."""
        path = common._settings_overlay_path(en)
        try:
            data = json.loads(q["held"]) if "held" in q else json.loads(path.read_text("utf-8-sig")) if path and path.is_file() else None if path and (os.environ.get(en._SETTINGS_OVERLAY_ENV) or "").strip() else {}
            for m, name in ((en, "CJXL_TIMEOUT"), (re_, "CJXL_TIMEOUT"), (de, "DJXL_TIMEOUT"), (tr, "CODEC_TIMEOUT")):
                mine = data.setdefault(m.__name__, {})
                mine.setdefault(name, int(getattr(m, name)) * int(q["times"]))
        except (OSError, ValueError, AttributeError, TypeError):
            return {"settings": None}
        return {"settings": data}

    def aside(q):
        """The folder in which older JXLs of this one would be kept apart."""
        return {"folder": os.path.join(common._aside_base(common._plain_path(q["folder"]) or q["folder"]), common.ASIDE_FOLDER)}

    ops = {"aside": aside, "patience": patience, "target": target, "one_way": one_way, "beside": beside, "sent": sent, "lanes": lanes, "whose": whose, "about": about, "icc": icc, "kinds": kinds, "pages": pages, "there": there, "says": says, "named": came_from, "came_back": came_back, "packed": packed, "others": others, "left": left, "same": same, "proven": proven, "sweep": sweep, "groups": groups, "jpegs": jpegs, "words": words, "colours": colours, "made": made, "distances": distances, "what": what}
    for line in sys.stdin:
        try:
            q = json.loads(line)
            a = ops[q["op"]](q)
        except Exception as e:
            a = {"error": f"{type(e).__name__}: {e}"}
        out.write(json.dumps(a) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
