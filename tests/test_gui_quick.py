"""The quick look (gui/quick.py, quicklook.py): that the toolkit gives the same
answers over the listing as over the disk, that no photo is opened and nothing
changed, and what the page says of it, state by state."""
import importlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import jxl_photo as wizard  # noqa: E402

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import memory, parts, paths, quick, quicklook, routine, server, shell, today, toolkit  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_routine import FIRST, app, go, look, play  # noqa: E402,F401
from test_gui_today import app as real_app, choose, job, kit, needs, until, write_list  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")


def put(f, data=b"x", age=0):
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    if age:
        os.utime(f, (time.time() - age,) * 2)
    return f


def junction(at, to):
    subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(to)], check=True, capture_output=True)


# --- the scripts' own plan, over the listing and over the disk -----------------------------------------

CASES = [("jxl_tiff_encoder", []), ("jxl_recompressor", ["--resize-long", "3072", "--output-icc", "sRGB"]), ("jxl_recompressor", ["--rename-from", "ProPhoto-g22", "--rename-to", "sRGB"]),
         ("jxl_jpeg_transcoder", ["--force-transcode"]), ("jxl_jpeg_transcoder", ["--force-transcode", "--decode"]), ("jxl_jpeg_transcoder", ["--force-convert"]), ("jxl_jpeg_transcoder", []),
         ("jxl_tiff_decoder", [])]


@pytest.fixture(scope="module")
def names(tmp_path_factory):
    """Folders and names that are hard on the scripts' rules, and two junctions:
    to a folder beside it and to one far away."""
    top = tmp_path_factory.mktemp("names")
    lib = top / "2024"
    for ev in ("a", "240706_島の写真 [x] 100%", "Sub_JXL_small"):
        for sub in ("TIFF16", "TIFF16/deep", "16B_JXL", "sRGB", "JPG_only/more", "JXL_jpeg", "16B_TIFF", "recovered_jpeg", "Photos_TIFF"):
            for m in ("_EXPORT", "C1_Export"):
                for n in ("one_ProPhoto-g22.tif", "two.TIFF", "one_ProPhoto-g22.jxl", "x_page1.jxl", "x_jxlphoto-error.jxl", "p.jpg", "p.jpeg", "q.JPG", "n.png", "note.txt"):
                    put(lib / ev / m / sub / n)
    for n in ("root.tif", "root.jxl", "root.jpg", "converted_jxl/c.jxl", "JXL_16bits/d.jxl", "JXL_recompressed/e.jxl", "tif_folder.tif/inside.tif", ".jxlphoto_x/h.jxl"):
        put(lib / n)
    far = top / "far"
    for n in ("_EXPORT/TIFF16/far.tif", "_EXPORT/16B_JXL/far.jxl", "_EXPORT/JPG_only/far.jpg"):
        put(far / n)
    junction(lib / "b_linked", lib / "a" / "_EXPORT")
    junction(lib / "far away", far)
    return top


def plans(top, tree, cases=CASES):
    """{case: (over the disk, over the listing)}"""
    out, old = {}, quick.TREE
    logging.disable(logging.CRITICAL)
    quick.TREE = tree
    try:
        for name, extra in cases:
            c = importlib.import_module(name)
            for mode in range(9):
                for sub in ((None, "TIFF16", "16B_JXL", "JPG_only") if mode == 7 else (None,)):
                    for src in ("2024", "2024/a", "2024/a/_EXPORT/TIFF16", "2024/root.tif", "2024/far away"):
                        for dst in ([], [str(top / "OUT")]) if mode in (0, 2) else ([],):
                            args = [str(top / src), *dst, "--mode", str(mode), *extra, *(["--export-subfolder", sub] if sub else [])]
                            try:
                                c.build_parser().parse_args(args)
                            except SystemExit:
                                continue
                            both = []
                            for listed in (False, True):
                                ns = c.build_parser().parse_args(args)
                                with wizard._with_child_marker(c, *wizard._child_plan_globals(ns, "jxl2jpeg" if "--decode" in extra else "x")):
                                    try:
                                        if listed:
                                            ns.input = quick.Listed(ns.input)
                                            with quick.as_listed():
                                                r = c._planned_pairs(ns, read_markers=False)
                                        else:
                                            r = c._planned_pairs(ns, read_markers=False)
                                        both.append(sorted((os.path.normcase(str(a)), os.path.normcase(str(b))) for a, b in r))
                                    except (SystemExit, Exception) as e:
                                        both.append(type(e).__name__)
                            out[name, " ".join(extra), mode, sub, src, bool(dst)] = both
    finally:
        quick.TREE = old
        logging.disable(logging.NOTSET)
    return out


def test_the_same_pairs_over_the_listing_as_over_the_disk(names, monkeypatch, capsys):
    tree = quick.Tree()
    assert tree.add(str(names / "2024")) == "" and not tree.bad
    r = plans(names, tree)
    seen = sum(len(a) for a, _ in r.values() if isinstance(a, list))
    assert len(r) > 400 and seen > 5000 and any("far.tif" in p[0] for p in r["jxl_tiff_encoder", "", 2, None, "2024", False][0])
    assert {k: (a, b) for k, (a, b) in r.items() if a != b} == {}
    with capsys.disabled():
        print(f"\n{len(r)} cases, {seen} pairs, 0 different")
    del tree.files[next(iter(k for k in tree.files if k.endswith("two.tiff")))]                  # planted: a photo the listing misses
    tree.dirs = {k: ([f for f in a if os.path.normcase(f) in tree.files], b) for k, (a, b) in tree.dirs.items()}
    assert any(a != b for a, b in plans(names, tree, CASES[:1]).values())


def test_a_junction_to_a_folder_around_it_ends(tmp_path, monkeypatch):
    """The scripts go round until Windows stops them, and keep each photo once."""
    put(tmp_path / "2024" / "ev" / "_EXPORT" / "TIFF16" / "a.tif")
    junction(tmp_path / "2024" / "ev" / "circle", tmp_path / "2024")
    tree, c = quick.Tree(), importlib.import_module("jxl_tiff_encoder")
    monkeypatch.setattr(quick, "TREE", tree)
    assert tree.add(str(tmp_path / "2024")) == "" and len(tree.files) == 1
    both = []
    for kind in (Path, quick.Listed):
        ns = c.build_parser().parse_args([str(tmp_path / "2024"), "--mode", "7", "--export-subfolder", "TIFF16"])
        ns.input = kind(ns.input)
        with wizard._with_child_marker(c, *wizard._child_plan_globals(ns, "x")):
            both.append([(os.path.realpath(a), os.path.realpath(b)) for a, b in c._planned_pairs(ns, read_markers=False)])      # (its name may go through the circle)
    assert both[0] == both[1] and len(both[0]) == 1


# --- the child: what the dates say, state by state ----------------------------------------------------------

HEAD = ("Source", "Destination", "Mode", "Direction", "ExportSubfolder", "ExportJxlFolder", "RenameFrom", "RenameTo")


class Lib:
    """A made library in the owner's shape: files of one byte with their dates."""

    def __init__(self, top):
        self.top, self.lib, self.kit = top, top / "Fotos 写真", top / "jxl-photo LOCAL"
        self.kit.mkdir(parents=True)
        copy_scripts(self.kit)
        for y in ("2024", "2025"):
            for n in ("a", "b [x] 100%"):
                self.photo(y, n)
        rows = lambda a, b, *more: [(self.lib / y, "", 7, "x2jxl", a, b, *more) for y in ("2024", "2025")]
        self.presets = {}
        self.list("MASTERS", "tiff", rows("TIFF16", "16B_JXL"), HEAD[:6])
        self.list("SRGB", "jxl", rows("16B_JXL", "sRGB", "ProPhoto", "sRGB"))
        self.list("MOBILE", "jxl", rows("sRGB", "JXL_mobile"), HEAD[:6])

    def at(self, year, sub, name):
        return self.lib / year / "Kyoto [final]" / "_EXPORT" / sub / name

    def photo(self, y, n, upto=4):
        for (sub, name), age in list(zip((("TIFF16", n + "_ProPhoto.tif"), ("16B_JXL", n + "_ProPhoto.jxl"), ("sRGB", n + "_sRGB.jxl"), ("JXL_mobile", n + "_sRGB.jxl")), (900, 800, 700, 600)))[:upto]:
            put(self.at(y, sub, name), age=age)

    def list(self, name, origin, rows, head=HEAD, dest="jxl", how=None, **more):
        rows = [(a, b, m, f"{origin}2{dest}", *x) for a, b, m, _, *x in rows]
        write_list(self.kit / f"{name}.csv", rows, head)
        how = how or {"tiff": "jxl_tiff_encoder", "jxl": "jxl_recompress"}[origin]
        self.presets[name] = job(origin, dest, self.kit / f"{name}.csv", how, last_distance=0.5, **more)
        self.save()

    def save(self):
        (self.kit / toolkit.CONFIG).write_text(json.dumps({"presets": self.presets}), "utf-8")

    def everything(self):
        """Every folder and file here and in the jxl-photo folder, with size and date."""
        out = {}
        for d, dirs, files in os.walk(self.top):
            for n in dirs + files:
                s = os.lstat(os.path.join(d, n))
                out[os.path.join(d, n)] = s.st_size if n in files else None, s.st_mtime_ns, s.st_file_attributes & 0xFFFF         # (above that NTFS has marks of its own)
        return out

    def ask(self, *names, env=None):
        """The child's answer; and each time that it has changed nothing."""
        before = self.everything()
        p = subprocess.run([sys.executable, str(ROOT / "gui" / "quick.py"), str(self.kit), *(names or self.presets)], capture_output=True, timeout=300,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", **(env or {})))
        assert self.everything() == before
        last = json.loads(p.stdout.decode("utf-8").splitlines()[-1])
        assert "result" in last, (last, p.stderr.decode("utf-8", "replace")[-800:])
        return last["result"]


@pytest.fixture
def lib(tmp_path):
    return Lib(tmp_path / "made")


def told(r, name):
    """[(new, again)] of the lines, or the word of one that gives no numbers."""
    return [(x["new"], x["again"]) if x["s"] == "told" else x["s"] for x in r["presets"][name]["lines"].values()]


def lones(r):
    return sorted((o, os.path.basename(p)) for o, p in r["lone"])


NOW = [(0, 0), (0, 0)]
STATES = {                                           # what is done to the photo a of 2024; MASTERS, SRGB, MOBILE of 2024; the lone JXLs
    "up to date": (lambda x: None, (0, 0), (0, 0), (0, 0), []),
    "new": (lambda x: x.photo("2024", "new", 1), (1, 0), (0, 0), (0, 0), []),
    "exported again": (lambda x: put(x.at("2024", "TIFF16", "a_ProPhoto.tif"), b"other"), (0, 1), (0, 0), (0, 0), []),
    "new date, same bytes": (lambda x: os.utime(x.at("2024", "TIFF16", "a_ProPhoto.tif")), (0, 1), (0, 0), (0, 0), []),
    "other bytes, old date": (lambda x: put(x.at("2024", "TIFF16", "a_ProPhoto.tif"), b"other", 900), (0, 0), (0, 0), (0, 0), []),
    "the master is gone": (lambda x: x.at("2024", "16B_JXL", "a_ProPhoto.jxl").unlink(), (1, 0), (0, 0), (0, 0), []),        # its copies wait for it: not alone
    "all masters are gone": (lambda x: shutil.rmtree(x.at("2024", "16B_JXL", "")), (2, 0), (0, 0), (0, 0), []),
    "the TIFF is gone": (lambda x: x.at("2024", "TIFF16", "a_ProPhoto.tif").unlink(), (0, 0), (0, 0), (0, 0), [("tiff", "a_ProPhoto.jxl")]),
    "both are gone": (lambda x: (x.at("2024", "TIFF16", "a_ProPhoto.tif").unlink(), x.at("2024", "16B_JXL", "a_ProPhoto.jxl").unlink()), (0, 0), (0, 0), (0, 0), [("jxl", "a_sRGB.jxl")]),
    "no photo of the folder is left": (lambda x: shutil.rmtree(x.at("2024", "TIFF16", "")), (0, 0), (0, 0), (0, 0), []),     # put away on purpose: not named one by one
    "pages": (lambda x: (x.photo("2024", "p", 1), put(x.at("2024", "16B_JXL", "p_ProPhoto_page1.jxl"), age=800), put(x.at("2024", "sRGB", "p_sRGB_page1.jxl"), age=700),
                         x.at("2024", "sRGB", "p_sRGB_page1.jxl").replace(x.at("2024", "sRGB", "p_sRGB_page1.jxl"))), (0, 0), (0, 0), (1, 0), []),
    "pages, exported again": (lambda x: (x.photo("2024", "p", 1), os.utime(x.at("2024", "TIFF16", "p_ProPhoto.tif")), put(x.at("2024", "16B_JXL", "p_ProPhoto_page1.jxl"), age=800)), (0, 1), (1, 0), (0, 0), []),
    "a photo called like a page": (lambda x: (x.photo("2024", "a_ProPhoto_page1", 1), x.at("2024", "16B_JXL", "a_ProPhoto.jxl").unlink()), (2, 0), (0, 0), (0, 0), []),
    "an encode that failed its check": (lambda x: put(x.at("2024", "16B_JXL", "a_ProPhoto_jxlphoto-error.jxl")), (0, 0), (0, 0), (0, 0), []),
    "a file that is no photo": (lambda x: put(x.at("2024", "TIFF16", "a.txt")), (0, 0), (0, 0), (0, 0), []),
}


@pytest.mark.parametrize("name", STATES)
def test_what_the_dates_say(lib, name):
    do, *want, alone = STATES[name]
    do(lib)
    r = lib.ask()
    assert [told(r, n) for n in ("MASTERS", "SRGB", "MOBILE")] == [[w, (0, 0)] for w in want]
    assert lones(r) == alone and r["lones"] == len(alone) and not r["refused"] and not r["bads"]


@pytest.mark.parametrize("how, want", [("", (0, 0)), ("another, older date", "dim"), ("the same file came home", (0, 0)), ("put back", (0, 0)), ("its JXL was made since", "dim"), ("its JXL was rated since", "dim"), ("another, newer", (0, 1)), ("deleted by hand", "dim")])
def test_another_photo_under_the_name_of_an_original_that_left(lib, how, want):
    """By its date it is up to date; its JXL is the other one's (jxl_photo_common.py: _aside_left)."""
    a, j = lib.at("2024", "TIFF16", "a_ProPhoto.tif"), lib.at("2024", "16B_JXL", "a_ProPhoto.jxl")
    line = lambda at, f: {"at": at, "source": os.path.relpath(f, lib.top), "size": f.stat().st_size, "mtime_ns": f.stat().st_mtime_ns, "sha256": "ab" * 32,
                          "outputs": [{"path": os.path.relpath(j, lib.top), "size": j.stat().st_size, "mtime_ns": j.stat().st_mtime_ns}]}
    st = os.stat(lib.top)
    says = [{"at": "start", "format": 1, "holds": "originals", "base": str(lib.top), "volume": st.st_dev, "base_id": st.st_ino, "folder": "2026-12-20 10-00"}, line("going", a), {"at": "done", "source": os.path.relpath(a, lib.top)}]
    if how == "put back":
        says.append({"at": "back", "source": says[1]["source"]})
    text, env = "".join(json.dumps(x) + "\n" for x in says), {}
    if how == "deleted by hand":
        put(lib.top / "kept" / "receipt-3.jsonl", text.encode())
        env = {"JXLPHOTO_ASIDE_RECEIPTS": str(lib.top / "kept")}
    else:
        put(lib.top / paths.ASIDE / "2026-12-20 10-00" / paths.ASIDE_JOURNAL, text.encode())
    if how and how != "the same file came home":
        put(a, b"another one", 0 if how == "another, newer" else 5000)
    if how == "its JXL was made since":
        put(j, b"new one", 100)
    if how == "its JXL was rated since":             # (no date tells it from one that was made since)
        put(j, j.read_bytes() + b"a rating", 100)
    r = lib.ask(env=env)
    lines = list(r["presets"]["MASTERS"]["lines"].values())
    dims = [x.get("dim") for x in lines]             # that photo cannot be told, the rest of its line can
    assert dims == [int(want == "dim"), 0]
    assert told(r, "MASTERS") == [(0, 0) if want == "dim" else want, (0, 0)] and told(r, "SRGB") == [(0, 1) if "since" in how else (0, 0), (0, 0)] and not r["refused"]


def test_folders_that_are_not_there_or_empty(lib):
    (lib.lib / "2027").mkdir()
    lib.list("MASTERS", "tiff", [(lib.lib / "2027", "", 7, "", "TIFF16", "16B_JXL"), (lib.lib / "2030", "", 7, "", "TIFF16", "16B_JXL"), ("Q:\\2024", "", 7, "", "TIFF16", "16B_JXL"),
                                 (lib.lib / "2024", "", 7, "", "TIFF16", "16B_JXL")], HEAD[:6])
    r = lib.ask("MASTERS")
    assert told(r, "MASTERS") == [(0, 0), "gone", "gone", (0, 0)] and next(iter(r["presets"]["MASTERS"]["lines"].values()))["n"] == 0


def deny(folder, on=True):
    who = os.environ["USERDOMAIN"] + "\\" + os.environ["USERNAME"]
    subprocess.run(["icacls", str(folder), *(["/deny", who + ":(RD)"] if on else ["/remove:d", who])], check=True, capture_output=True)


@pytest.mark.parametrize("sub,masters", [("TIFF16", {"new": 0, "again": 0, "dim": 0, "n": 0}), ("16B_JXL", {"new": 0, "again": 0, "dim": 2, "n": 2})])
def test_a_folder_that_cannot_be_listed(lib, sub, masters):
    """Neither "nothing new" without a word, nor all of its photos as new."""
    d = lib.at("2024", sub, "")
    deny(d)
    try:
        p = subprocess.run([sys.executable, str(ROOT / "gui" / "quick.py"), str(lib.kit), "MASTERS", "SRGB"], capture_output=True, timeout=300)
        r = json.loads(p.stdout.decode("utf-8").splitlines()[-1])["result"]
    finally:
        deny(d, False)
    a, b = r["presets"]["MASTERS"]["lines"].values()
    assert {k: a[k] for k in masters} == masters and a["part"] and "part" not in b and r["bads"] == 1 and r["bad"] == [str(d)]
    assert r["lones"] is None or sub == "TIFF16"


def test_what_only_the_complete_look_can_tell(lib):
    y = lib.lib / "2024"
    lib.list("SIX", "jxl", [(y, "", 6, "", "", "small")], HEAD[:6])                               # copies among the masters are known by a mark inside
    r = lib.ask()
    assert told(r, "SIX") == ["full"] and r["lones"] is None                                      # who can say what it writes there?
    lib.list("SEVEN", "jxl", [(y, "", 7, "", "", "small")], HEAD[:6])                             # no folder named: the wizard refuses it
    lib.list("BACK", "jxl", [(y, "", 7, "", "16B_JXL")], HEAD[:5], dest="tiff", how="jxl_tiff_decoder")          # the pages of one scan
    r = lib.ask()
    assert [told(r, n) for n in ("SIX", "SEVEN", "BACK")] == [["full"]] * 3 and told(r, "SRGB") == NOW
    assert r["lones"] is None and r["lone"] is None


def test_one_photo_where_the_script_wants_a_folder_is_not_empty(lib):
    lib.list("ONE", "tiff", [(lib.at("2024", "TIFF16", "a_ProPhoto.tif"), "", 7, "", "TIFF16", "16B_JXL")], HEAD[:6])
    assert told(lib.ask("ONE", "SRGB"), "ONE") == ["full"]


def test_other_modes_and_a_destination_elsewhere(lib):
    out = lib.top / "elsewhere"
    lib.list("FLAT", "tiff", [(lib.at("2024", "TIFF16", ""), out, 2, "")], HEAD[:4])
    lib.list("FOLDERS", "tiff", [(lib.at("2024", "TIFF16", ""), "", 3, "")], HEAD[:4])
    assert told(lib.ask("FLAT", "FOLDERS"), "FLAT") == [(2, 0)]
    put(out / "a_ProPhoto.jxl")
    put(lib.at("2024", "TIFF16", "JXL_16bits/a_ProPhoto.jxl"), age=1000)
    r = lib.ask("FLAT", "FOLDERS")
    assert told(r, "FLAT") == [(1, 0)] and told(r, "FOLDERS") == [(1, 1)]
    one = lib.at("2024", "TIFF16", "a_ProPhoto.tif")                                              # a photo as a line, and a preset without a list
    lib.list("ONE", "tiff", [(one, out, 2, "")], HEAD[:4])
    lib.presets["SINGLE"] = {**job("tiff", "jxl", "", "jxl_tiff_encoder"), "last_output_mode": "7", "last_input_dir": str(lib.lib / "2025"), "last_mode_config": {"export_subfolder": "TIFF16"}}
    lib.save()
    os.utime(one)
    os.utime(out / "a_ProPhoto.jxl", (1, 1))
    r = lib.ask("ONE", "SINGLE")
    assert told(r, "ONE") == [(0, 1)] and told(r, "SINGLE") == [(0, 0)]


SPELLED = {"a separator twice": "{a}\\\\2024", "at the drive": "{d}\\\\{r}\\2024", "slashes twice": "{s}//2024", "a dot": "{a}\\.\\2024", "at the end": "{a}\\2024\\", "slashes": "{s}/2024",
           "long": "\\\\?\\{a}\\2024", "capitals": "{u}\\2024", "from the list": "..\\Fotos 写真\\.\\2024"}


def spelled(lib, how, tail=""):
    a = str(lib.lib)
    return SPELLED[how].format(a=a, d=a[:2], r=a[3:], s=a.replace("\\", "/"), u=a.upper()) + tail


@pytest.mark.parametrize("how", SPELLED)
def test_a_folder_written_in_another_way_is_the_same_folder(lib, how, monkeypatch):
    """As the source of a list, as one photo of it, as a preset without a list, and as the destination."""
    if how == "from the list":                       # ".." is refused by the wizard: from the folder of the list itself
        lib.lib.joinpath("2024").rename(lib.kit / "2024")
        source, out = ".\\.\\2024", ".\\.\\out"
        at, there = lib.kit / "2024" / "Kyoto [final]" / "_EXPORT" / "TIFF16", lib.kit / "out"
    else:
        source, out = spelled(lib, how), spelled(lib, how).replace("2024", "out")
        at, there = lib.at("2024", "TIFF16", ""), lib.lib / "out"
    put(at / "new_ProPhoto.tif", age=900)
    for n in ("a_ProPhoto", "new_ProPhoto"):
        put(there / f"{n}.jxl", age=100)
    lib.list("M", "tiff", [(source, "", 7, "", "TIFF16", "16B_JXL")], HEAD[:6])
    lib.list("ONE", "tiff", [(source.rstrip("\\") + "\\Kyoto [final]\\_EXPORT\\TIFF16\\new_ProPhoto.tif", out + "2", 2, "")], HEAD[:4])
    lib.list("OUT", "tiff", [(source, out, 2, "")], HEAD[:4])
    names, r = ["M", "ONE", "OUT"], None
    if how != "from the list":
        lib.presets["SINGLE"] = {**job("tiff", "jxl", "", "jxl_tiff_encoder"), "last_output_mode": "7", "last_input_dir": source, "last_mode_config": {"export_subfolder": "TIFF16"}}
        lib.save()
        names.append("SINGLE")
    r = lib.ask(*names)
    assert told(r, "M") == [(1, 0)] and told(r, "ONE") == [(1, 0)] and told(r, "OUT") == [(1, 0)] and (len(names) < 4 or told(r, "SINGLE") == [(1, 0)])
    assert [next(iter(r["presets"][n]["lines"].values()))["n"] for n in names] == [3, 1, 3, 3][:len(names)]


def test_a_photo_written_by_its_other_name(lib):
    """Windows gives the listing of a hard link its old date until somebody asks for the file."""
    a, other = lib.at("2024", "TIFF16", "a_ProPhoto.tif"), lib.top / "the same.tif"
    os.link(a, other)
    with open(other, "r+b") as f:
        f.write(b"new bytes")
    with os.scandir(a.parent) as it:
        stale = next(e.stat().st_mtime_ns for e in it if e.name == a.name) != a.stat().st_mtime_ns
    if not stale:
        pytest.skip("this Windows keeps the listing up to date")
    assert told(lib.ask("MASTERS"), "MASTERS") == [(0, 1), (0, 0)]


def test_jpegs_are_asked_of_their_own_script(lib):
    for n, age in (("x.jpg", 900), ("y.jpeg", 900)):
        put(lib.at("2024", "JPG_only", n), age=age)
    put(lib.at("2024", "JXL_jpeg", "x.jxl"), age=1000)
    lib.list("JPEG", "jpeg", [(lib.lib / "2024", "", 7, "", "JPG_only")], HEAD[:5], how="transcode_lossless")
    assert told(lib.ask("JPEG"), "JPEG") == [(1, 1)]


def test_only_what_capture_one_makes_for_itself_is_passed_over(lib):
    c = lib.lib / "2024" / "CaptureOne"
    for d in ("Cache/Thumbnails", "Settings153", "Settings"):
        put(c / d / "_EXPORT" / "TIFF16" / "never.tif")
    put(c / "Session" / "_EXPORT" / "TIFF16" / "seen.tif")
    put(c / "Settings of mine" / "_EXPORT" / "TIFF16" / "seen too.tif")
    put(lib.lib / "2024" / "Cache" / "_EXPORT" / "TIFF16" / "and this.tif")
    r = lib.ask("MASTERS")
    assert told(r, "MASTERS")[0] == (3, 0) and r["quiet"] == 3


def test_a_newer_preset_or_a_broken_list_is_said(lib):
    lib.list("BROKEN", "tiff", [(lib.lib / "2024", "", 9.5, "", "", "")], HEAD[:6])
    r = lib.ask("BROKEN", "MASTERS", "NOT THERE")
    assert r["presets"]["BROKEN"]["why"] and r["presets"]["NOT THERE"]["why"] and told(r, "MASTERS") == NOW


# --- the door ------------------------------------------------------------------------------------------------

FAULTS = {
    "opens a photo": "open(str(t), 'rb').read(1)", "opens it by number": "os.close(os.open(str(t), os.O_RDONLY))", "writes": "open(str(t) + '.txt', 'w').close()", "deletes": "os.remove(str(t))",
    "renames": "os.replace(str(t), str(t) + 'x')", "dates": "os.utime(str(t), (1, 1))", "makes a folder": "os.mkdir(str(t) + '_d')", "starts a program": "__import__('subprocess').run(['cmd', '/c', 'exit'])",
    "copies": "__import__('shutil').copy(str(t), str(t) + '.bak')", "read-only": "os.chmod(str(t), 0o444)",
    "opens its stream": "open(str(t) + '::$DATA', 'rb').read(1)", "opens it with a dot": "open(str(t) + '.', 'rb').read(1)",
    "copies by Windows": "__import__('_winapi').CopyFile2(str(t), str(t) + '.bak', 0)", "opens it by Windows": "__import__('_winapi').CloseHandle(__import__('_winapi').CreateFile(str(t), 0x80000000, 7, 0, 3, 0, 0))"}


@pytest.mark.parametrize("name", FAULTS)
def test_a_script_that_wants_more_than_names_and_dates(lib, name):
    """Planted in the encoder, in a net that catches whatever it can: the line is left to
    the complete look, nothing is changed (Lib.ask), and the other presets have their answer."""
    f = lib.kit / "jxl_tiff_encoder.py"
    text = f.read_text("utf-8")
    end = text.rindex('if __name__ == "__main__":')
    f.write_text(text[:end] + f"_plain = _planned_output\ndef _planned_output(t, args):\n    try:\n        {FAULTS[name]}\n    except Exception:\n        pass\n    return _plain(t, args)\n\n\n" + text[end:], "utf-8")
    r = lib.ask()
    assert told(r, "MASTERS") == ["full", "full"] and told(r, "SRGB") == NOW and r["refused"]


# --- beside the toolkit's own simulation ------------------------------------------------------------------------

@needs
def test_the_same_numbers_as_the_simulation(real_app, kit):                            # noqa: F811
    """Real photos and real masters: where dates can tell, both looks say the same."""
    import numpy as np
    import tifffile
    choose(real_app)
    env = dict(os.environ, JXLPHOTO_SETTINGS="")
    for n in ("MASTERS", "SRGB"):
        subprocess.run([sys.executable, str(kit.folder / "jxl_photo.py"), "--run-preset", n], env=env, check=True, capture_output=True, cwd=kit.folder)
    d = kit.lib / "2024" / "Kyoto [final]" / "_EXPORT"

    def both():
        real_app.call("quick", {})
        until(lambda: not real_app.today.quick.on)
        assert not real_app.today.quick.error, real_app.today.quick.error
        q = {n: [(x["new"], x["again"]) for x in p["lines"].values()] for n, p in real_app.today.quick.answer["presets"].items()}
        real_app.call("look", {"names": ["MASTERS", "SRGB"]})
        until(lambda: not real_app.today.busy, 300)
        full = {n: [x["todo"] for x in real_app.today.results[n]["rows"]] for n in ("MASTERS", "SRGB")}
        assert {n: [a + b for a, b in v] for n, v in q.items()} == full
        assert real_app.today.public()["quick"]["answer"] is None                                     # the complete look has said more since
        return q
    assert both() == {"MASTERS": [(0, 0)] * 2, "SRGB": [(0, 0)] * 2}
    tifffile.imwrite(d / "TIFF16" / "new.tif", np.zeros((40, 40, 3), np.uint16) + 9, photometric="rgb")
    tifffile.imwrite(d / "TIFF16" / "a.tif", np.zeros((40, 40, 3), np.uint16) + 7, photometric="rgb")
    (d / "sRGB" / "b.jxl").unlink()
    assert both() == {"MASTERS": [(1, 1), (0, 0)], "SRGB": [(1, 0), (0, 0)]}
    assert real_app.today.took["look"]["spent"] > 0


# --- the window's side ------------------------------------------------------------------------------------------------

def said(new=0, again=0, n=5, s="told", **k):
    return {"s": s, "n": n, "new": new, "again": again, "dim": 0, **k} if s == "told" else {"s": s}


@pytest.fixture
def fast(app, play, monkeypatch):                    # noqa: F811
    """The child is played: {preset: [a line's answer]}; all else is real."""
    play.quick, play.asked, play.hold = {}, [], None
    read = today.Today.read

    def chained(t, folder=None):                     # SRGB reads what MASTERS makes
        read(t, folder)
        for p in t.presets:
            for x in p["rows"] if p["name"] == "SRGB" else ():
                x["from"] = "MASTERSx"
    monkeypatch.setattr(today.Today, "read", chained)

    def ask(self, folder, names):
        play.asked.append(names)
        while play.hold and not self.stopped:
            time.sleep(0.01)
        if play.quick == "breaks":
            raise quicklook.Cannot("qk.broken", "x")
        keys = {n: list(self.today.made_with(n)) for n in names}
        return {"presets": {n: {"lines": dict(zip(keys[n], play.quick.get(n, [said()] * len(keys[n]))))} for n in names}, "lone": [["tiff", "E:\\x.jxl"]], "lones": 1, "quiet": 2, "bad": [], "bads": 0}
    monkeypatch.setattr(quicklook.Quick, "_ask", ask)

    def start(wait=True, **k):
        play.quick = k
        r = app.call("quick", {})
        if wait:
            until(lambda: not app.today.quick.on)
        return r
    return start


def answer(a):
    return a.today.public()["quick"]["answer"]


def per(a, key="new"):
    """Of the presets of which it still says something."""
    return {x["name"]: x[key] for x in (answer(a) or {"presets": []})["presets"] if not x["all"]}


def test_it_is_kept_apart_from_everything(app, play, fast):                              # noqa: F811
    play.play(MASTERS={"rows": [["ok", 3, 0, 5, 0, 2]], "items": [["pixels", "E:\\x\\a.tif", "why"]]})
    look(app)
    files = [today.results_file(), today.counts_file(), routine.notes_file(), memory.file()]
    before, was = [f.read_bytes() for f in files], app.today.public()
    fast(MASTERS=[said(36, 4, n=50)])
    now = app.today.public()
    assert [f.read_bytes() for f in files] == before and (paths.data_dir() / "quick.json").exists()
    drop = lambda p: [{**x, "swaps": 0, "lines": [{k: v for k, v in y.items() if k != "quick"} for y in x["lines"]]} for x in p["presets"]]
    assert {**now, "quick": 0, "presets": drop(now)} == {**was, "quick": 0, "presets": drop(was)}                 # counts, results, routine, all of it
    assert now["presets"][0]["swaps"] == {**was["presets"][0]["swaps"], "n": 4, "of": 14, "seen": True}           # but for what the question says would be replaced
    a = now["quick"]["answer"]
    assert (a["new"], a["again"], a["lones"], a["quiet"]) == (36, 4, 1, 2) and a["steps"] == ["MASTERS", "SRGB"]  # and the step that reads from it
    assert play.started.count("MASTERS dry") == 1 and play.asked == [["MASTERS", "JPEG", "SRGB", "OTHER"]]
    b = server.App(shell.NoShell())                                                                               # after a restart, with its time
    try:
        until(lambda: b.today.presets and not b.today.reading)
        assert answer(b)["at"] == a["at"] and per(b) == per(app)
    finally:
        b.close()


def test_a_later_look_or_run_of_a_line_ends_its_answer(app, play, fast):                 # noqa: F811
    fast(MASTERS=[said(3)], OTHER=[said(2)])
    assert per(app) == {"MASTERS": 3, "JPEG": 0, "SRGB": 0, "OTHER": 2} and answer(app)["lones"] == 1
    assert app.today.public()["presets"][2]["lines"][0]["quick"]["after"] == "MASTERS"                            # SRGB reads what MASTERS makes
    look(app, ["OTHER"])
    assert per(app) == {"MASTERS": 3, "JPEG": 0, "SRGB": 0}
    look(app)
    assert answer(app) is None and app.today.public()["quick"]["took"] > 0                                        # its time stays, beside the button
    fast(MASTERS=[said(3)])
    play.play(MASTERS={"rows": [["ok", 3, 0, 5, 0, 0]]})
    go(app, ["MASTERS"])
    assert per(app) == {"JPEG": 0, "OTHER": 0} and answer(app)["lones"] is None                                   # SRGB too: nobody knows what is new in it


def test_what_may_come_later_goes_down_the_whole_chain(app, play, fast, monkeypatch):     # noqa: F811
    read = today.Today.read

    def longer(t, folder=None):                      # and OTHER reads what SRGB makes
        read(t, folder)
        for p in t.presets:
            if p["name"] == "OTHER":
                p["after"] = ["SRGB"]
                p["rows"][0]["from"] = "SRGBx"
    monkeypatch.setattr(today.Today, "read", longer)
    fast(MASTERS=[said(3)])
    assert per(app, "after") == {"MASTERS": "", "JPEG": "", "SRGB": "MASTERS", "OTHER": "SRGB"}
    fast()
    assert not any(per(app, "after").values())


def test_what_it_found_exported_again_needs_the_yes(app, play, fast):                      # noqa: F811
    """Counted as "nothing to do"; then all ten were exported again, and the dates say so (the re-check, 1.2)."""
    for n in ("2024", "2025"):
        (play.lib / n).mkdir()
    play.src["MASTERS"] = [str(play.lib / n) for n in ("2024", "2025")]
    app.today.read()
    app.today.settle()
    play.play(MASTERS={"rows": [["ok", 0, 0, 5, 0, 0]] * 2, "src": play.src["MASTERS"]})
    look(app, ["MASTERS"])
    p = lambda: app.today.public()["presets"][0]
    assert p()["swaps"] == {"n": 0, "of": 10, "seen": False} and p()["most"] is None
    fast(MASTERS=[said(again=5)] * 2)
    assert p()["swaps"] == {"n": 10, "of": 10, "seen": True} and p()["most"] == {"n": 10, "of": 10}
    start = lambda sure: (app.call("routine", {"steps": {"MASTERS": p()["of"]}, "switches": {}, "sure": sure}), until(lambda: not app.today.busy))
    play.play(MASTERS={"rows": [["ok", 5, 5, 0, 0, 0]] * 2, "src": play.src["MASTERS"]})
    for no in ({}, {"MASTERS": 9}):
        start(no)
        assert app.today.public()["routine"]["over"] == {"key": "over.most", "step": "MASTERS", "what": 10}
    app.call("lines", {"set": [{"name": "MASTERS", "keys": [app.today.keys_of(app.today.by_name("MASTERS"))[1]], "on": False}]})
    assert p()["swaps"]["n"] == 5                                                                                  # only of what is on
    app.call("lines", {"do": "all_on"})
    start({"MASTERS": 10})
    assert app.today.public()["routine"]["word"] == "good" and p()["swaps"] == {"n": 0, "of": 10, "seen": False}


def test_an_archive_of_another_jpeg_is_never_called_replaced(app, play, fast):          # noqa: F811
    """A JPEG exported again: its lossless archive is refused, not replaced, so no number promises it and no yes is asked."""
    (play.lib / "2024").mkdir()
    play.src["MASTERS"] = [str(play.lib / "2024")]
    app.today.read()
    app.today.settle()
    play.play(MASTERS={"rows": [["ok", 0, 0, 12, 0, 0]], "src": play.src["MASTERS"]})
    look(app, ["MASTERS"])
    fast(MASTERS=[said(again=12, n=12)])
    p = lambda: app.today.public()["presets"][0]
    assert p()["swaps"]["n"] == 12 and p()["most"]                                                                 # masters from TIFFs are
    app.today.by_name("MASTERS")["how"] = "transcode_lossless"
    assert p()["swaps"]["n"] == 0 and not p()["swaps"]["seen"] and p()["most"] is None


def test_lines_that_are_off_stand_apart(app, play, fast):                                 # noqa: F811
    """They are looked at like all others, are in no sum, and nothing offers to run them."""
    for n in ("2024", "2025"):
        (play.lib / n).mkdir()
    play.src.update({n: [str(play.lib / y) for y in ("2024", "2025")] for n in ("MASTERS", "SRGB")})
    app.today.read()
    keys = {n: list(app.today.made_with(n)) for n in ("MASTERS", "SRGB")}
    off = lambda *what: app.call("lines", {"set": [{"name": n, "keys": k, "on": False} for n, k in what]})
    off(("MASTERS", keys["MASTERS"][1:]))
    fast(MASTERS=[said(), said(12)])
    a = answer(app)
    assert play.asked[-1] == ["MASTERS", "JPEG", "SRGB", "OTHER"]
    assert (a["says"], a["new"], a["steps"], a["off"]) == ("none_on", 0, [], {"n": 1, "new": 12, "again": 0, "rest": 0, "lines": [["MASTERS", keys["MASTERS"][1]]]})
    row = a["presets"][0]
    assert (row["name"], row["new"], row["told"], row["all"], row["past"]) == ("MASTERS", 0, 1, False, [])
    srgb = [x["quick"].get("after") for x in app.today.public()["presets"][2]["lines"]]
    assert srgb == [None, None]                                                                                  # nothing comes from a line that is off
    fast(MASTERS=[said(3), said(12)])
    a = answer(app)
    assert (a["says"], a["new"], a["steps"], a["off"]["new"]) == ("some", 3, ["MASTERS", "SRGB"], 12)
    fast(MASTERS=[said(), {"s": "unread"}])
    assert answer(app)["off"]["rest"] == 1 and answer(app)["says"] == "none_on"
    off(("MASTERS", None))
    fast(MASTERS=[said(3), said(12)])
    a = answer(app)
    assert (a["says"], a["new"], a["steps"], a["off"]["new"], a["presets"][0]["all_off"]) == ("none_on", 0, [], 15, True)
    off(*((n, None) for n in ("SRGB", "JPEG", "OTHER")))
    assert answer(app)["says"] == "off"
    app.call("lines", {"do": "all_on"})
    assert (answer(app)["says"], answer(app)["new"], answer(app)["off"]) == ("some", 15, None)                      # switched on: the same look counts them


def test_another_setting_ends_it_too(app, play, fast):                                    # noqa: F811
    fast(MASTERS=[said(3)])
    play.presets["MASTERS"]["d"] = 0.5
    play.save()
    app.today.read()
    assert "MASTERS" not in per(app) and "OTHER" in per(app)


@pytest.mark.parametrize("code,old,idle", [(0, {}, False), (10, {}, True), (1, {"JPEG": "failed"}, False)])
def test_the_users_program_comes_first(app, play, fast, code, old, idle):                  # noqa: F811
    play.play(first=code)
    fast(JPEG=[said(1)])
    a = answer(app)
    assert {k: v["why"] for k, v in a["old"].items()} == old and ("JPEG" in play.asked[0]) != idle
    assert next(x for x in a["presets"] if x["name"] == "JPEG").get("idle", False) == idle and all(v["a"] == FIRST["program"] and v["at"] for v in a["old"].values())


def test_a_program_that_waits_for_a_yes_is_not_run(app, play, fast):                       # noqa: F811
    f = play.folder / FIRST["program"]
    f.write_text(f.read_text("utf-8") + "open(os.path.join(h, 'ran'), 'w')\n", "utf-8")            # other bytes than those that were allowed
    app.today.read()
    fast(JPEG=[said(1)])
    assert not (play.folder / "ran").exists() and answer(app)["old"]["JPEG"]["why"] == "asks" and per(app)["JPEG"] == 1


def test_stopped_or_broken_gives_no_answer_and_takes_none_away(app, play, fast):            # noqa: F811
    fast(MASTERS=[said(3)])
    at = answer(app)["at"]
    play.hold = True
    fast(wait=False, MASTERS=[said(9)])
    until(lambda: len(play.asked) == 2)
    with pytest.raises(server.Problem) as e:                                               # one at a time, and nothing beside it
        app.call("quick", {})
    assert e.value.key == "today.busy"
    with pytest.raises(server.Problem):
        app.call("look", {"names": ["MASTERS"]})
    app.call("quick", {"do": "stop"})
    until(lambda: not app.today.quick.on)
    q = app.today.public()["quick"]
    assert q["error"]["key"] == "qk.stopped" and q["answer"]["at"] == at and per(app)["MASTERS"] == 3
    play.hold, play.quick = None, "breaks"
    app.call("quick", {})
    until(lambda: not app.today.quick.on)
    assert app.today.public()["quick"]["error"]["key"] == "qk.broken" and answer(app)["at"] == at
    fast(MASTERS=[said(4)])
    assert not app.today.public()["quick"]["error"] and per(app)["MASTERS"] == 4
    look(app, ["MASTERS"])                                                                 # and it has let go of the lock


def test_never_beside_a_run_here_or_anywhere(app, play, fast, monkeypatch):                 # noqa: F811
    play.play(MASTERS={"wait": 60})
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: play.listening)
    with pytest.raises(server.Problem) as e:
        app.call("quick", {})
    assert e.value.key == "err.look_on"
    app.today.stop()
    until(lambda: not app.today.busy)
    lock = routine.Lock()                                                                   # another window
    assert lock.take()
    fast()
    assert app.today.quick.error["key"] == "today.other_on" and not play.asked
    lock.free()
    monkeypatch.setattr(quicklook.others, "running", lambda *a, **k: {"pid": 1, "what": "RODAR"})
    fast()
    assert app.today.quick.error == {"key": "qk.others", "what": "RODAR"} and not play.asked


@pytest.mark.parametrize("text", ["", "[]", "{", '{"KEY": 3}', '{"KEY": {"at": 1}}', '{"KEY": {"at": "x", "spent": 1, "presets": {}, "of": {}, "old": {}}}',
                                  '{"KEY": {"at": 9e9, "spent": 1, "presets": {"MASTERS": {"lines": {"a": 3}}}, "of": {}, "old": {}, "lone": null, "lones": null, "quiet": 0, "bad": [], "bads": 0}}'])
def test_a_kept_answer_somebody_broke_is_none(app, play, text):                               # noqa: F811
    (paths.data_dir() / "quick.json").write_text(text.replace("KEY", os.path.normcase(str(play.folder)).replace("\\", "\\\\")), "utf-8")
    app.today.quick.use(str(play.folder))
    assert app.today.quick.answer is None and app.today.public()["quick"]["took"] is None


def test_the_window_is_closed_in_the_middle(play, monkeypatch, tmp_path):                      # noqa: F811
    """The real child, at a library that is being listed: ended with the window, and nothing is kept."""
    a = server.App(shell.NoShell())
    monkeypatch.setattr(a.shell, "pick_folder", lambda t: str(play.folder), raising=False)
    a.call("toolkit", {})
    until(lambda: a.today.presets)
    (tmp_path / "slow.py").write_text("import time\nprint('{\"at\": \"list\", \"folders\": 1, \"photos\": 2}', flush=True)\ntime.sleep(60)", "utf-8")
    monkeypatch.setattr(paths, "child_command", lambda h: [sys.executable, str(tmp_path / "slow.py")])
    a.call("quick", {})
    until(lambda: a.today.quick.news.get("photos") == 2)
    p = a.today.quick.child.p
    a.close()
    assert p.poll() is not None and not a.today.quick.on and not (paths.data_dir() / "quick.json").exists()


# --- the page ------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1440, 1100)) as s:
        s.wait("App.about", 120)                     # (what the scripts say of themselves comes seconds later, and the page then asks something by itself: it would stand in `sent`)
        s.js("App.state.settings.hinted = true; go('today'); window.wasToday = Today.s; window.sent = []; window.realPost = post; post = async (p, b = {}) => { sent.push([p, b]); return Today.s; }")
        yield s
        s.js("post = realPost; Today.set(wasToday)")
        assert not [x for x in s.log if "409" not in x and "400" not in x], s.log


AT = 1798000000
NONE = {"s": "none", "at": AT - 900}


def shown(s, lang="en", lines=None, left=False, **k):
    """The page with two presets of three folders; lines: {preset: [(what is known, quick)]}."""
    from test_gui_lines import public
    d = public()
    d["took"] = k.pop("took", None)
    d["quick"] = {"on": False, "phase": "", "news": {}, "error": None, "took": None, "answer": None, **k}
    d["presets"] = [p for p in d["presets"] if len(p["lines"]) > 1][:2] or d["presets"][:2]
    d["steps"] = [p["name"] for p in d["presets"]]
    for p in d["presets"]:
        for x, (was, q) in zip(p["lines"], (lines or {}).get(p["name"], [(NONE, None)] * 99)):
            x.pop("now", None)
            x["was"] = was
            if q:
                x["quick"] = {"at": AT, **q}
    s.js("App.lang = '%s'; App.state.settings.open = %s; Lines.left = %s; Quick.closed = 0; Quick.choosing = false; Quick.open.clear(); Go.asked = null; sent.length = 0; Today.set(%s)" % (
        lang, json.dumps([p["name"] for p in d["presets"]]), json.dumps(left), json.dumps(d)))
    return [p["name"] for p in d["presets"]]


def an_answer(*presets, says=None, **k):
    full = [{**quicklook._ROW, "told": 1, "n": 5, **p} for p in presets]
    return {"at": AT, "spent": 45, "presets": full, "says": says or ("some" if any(p["new"] + p["again"] for p in full) else "none"), "past": any(p["past"] for p in full), "new": sum(p["new"] for p in full), "again": sum(p["again"] for p in full), "steps": [], "old": {}, "lone": [], "lones": 0, "quiet": 0, "bad": [], "bads": 0, **k}


def test_one_button_with_two_ways(page):
    shown(page, "pt", took=420)
    assert page.js("$('#look-all').textContent") == "Ver o que há de novo" and not page.js("$('#look-quick')")
    page.click("#look-all")
    assert page.js("$$('.ways button').map(b => b.innerText.replace(/\\s+/g, ' '))") == ["Rápida, só por data a mais curta", "Completa, abre as fotos 7 minutos da última vez"]
    assert page.js("document.activeElement.id") == "look-quick"
    page.key("Escape", code=27)
    assert not page.js("$('.ways')") and page.js("document.activeElement.id") == "look-all"
    page.click("#look-all")
    page.click("#look-quick")
    page.wait("sent.length")
    assert page.js("sent") == [["quick", {}]]
    names = shown(page, took=420)
    page.click("#look-all")
    page.click("#look-full")
    page.wait("sent.length")
    assert page.js("sent") == [["look", {"names": names}]]


@pytest.mark.parametrize("lang,says,lone", [("en", "36 new, 4 exported again", "2 JXLs whose TIFF is not in the folder (they stay as they are)"),
                                            ("pt", "36 novas, 4 exportadas de novo", "2 JXL cujo TIFF não está na pasta (ficam como estão)")])
def test_the_answer_in_three_numbers(page, lang, says, lone):
    a, b = shown(page, lang)
    shown(page, lang, answer=an_answer({"name": a, "new": 36, "again": 4}, {"name": b}, steps=[a, b], lone=[["tiff", "D:\\x\\1.jxl"], ["tiff", "D:\\x\\2.jxl"]], lones=2, quiet=7))
    assert page.js("$('#quick-says').textContent") == says and page.js("$('[data-fold=lone] summary').textContent") == lone
    assert not page.js("$$('#td-quick .tick').length")
    assert page.js("$('[data-fold=sees]').open") is False and "7" in page.js("$('[data-fold=sees]').textContent")
    assert page.js("$$('.preset .fast').map(e => e.textContent)") == [("pela data: " if lang == "pt" else "by date: ") + says]
    page.click("#quick-go")
    assert page.js("Go.asked") == [a, b] and says in page.js("$('#td-panel .steps').textContent")                  # today's question, and its gate
    page.js("Go.asked = null; Today.render()")
    page.click("#quick-close")
    assert page.js("$('#td-quick').hidden")


@pytest.mark.parametrize("lang,says", [("en", "1 new, 1,200 exported again"), ("pt", "1 nova, 1.200 exportadas de novo"), ("ja", "新規 1 枚、再書き出し 1,200 枚")])
def test_the_large_number_stands_where_the_sentence_has_it(page, lang, says):
    a, b = shown(page, lang)
    shown(page, lang, answer=an_answer({"name": a, "new": 1, "again": 1200}, {"name": b}, steps=[a]))
    plain = lambda s: s.replace("\u200b", "").replace("\u2060", "").replace("\u00a0", " ")             # (where a Japanese line may break)
    assert [plain(x) for x in page.js("[$('#quick-says').textContent, ...$$('#quick-says b').map(e => e.textContent)]")] == [says, "1", "1.200" if lang == "pt" else "1,200"]


def test_never_a_tick_beside_what_the_dates_found(page):
    a, b = shown(page)
    page.js("window.good = {at: %d, spent: 5, ran: false, say: 'good', state: 'ok', total: {todo: 0, over: 0, same: 5, err: 0}, rows: [], items: [], said: [], left_out: []}" % (AT - 900))
    for hit, ticks in ((0, 2), (3, 1)):
        shown(page, answer=an_answer({"name": a, "new": hit}, {"name": b}))
        page.js("Today.set({...Today.s, results: Object.fromEntries(Today.s.presets.map(p => [p.name, good]))})")
        assert page.js("$$('.preset .tick').length") == ticks


MADE = {"s": "made", "todo": 5, "over": 0, "at": AT - 900, "ran": True}
LINES = {                                            # what is known, what the dates say, and the line (en, pt)
    "nothing": (NONE, said(), "Nothing new by date", "Nada novo pela data"),
    "after a run": (MADE, said(), "Nothing new by date", "Nada novo pela data"),
    "never seen": ({"s": "never"}, said(2, 1), "2 new, 1 exported again", "2 novas, 1 exportada de novo"),
    "empty": (NONE, said(n=0), "Empty so far", "Vazia ainda"),
    "waits": (NONE, said(after="MASTERS"), "Nothing new by date, perhaps more after MASTERS", "Nada novo pela data, talvez mais depois de MASTERS"),
    "part": (NONE, said(1, part=True), "1 new, there may be more", "1 nova, pode haver mais"),
    "no answer for some": (NONE, {**said(), "dim": 2}, "Nothing new in what could be seen, 2 can't be told", "Nada novo no que deu para ver, 2 sem resposta"),
    "a part, nothing in the rest": (NONE, said(n=0, part=True), "Nothing new in what could be seen, there may be more", "Nada novo no que deu para ver, pode haver mais"),
    "gone": (NONE, {"s": "gone"}, "Folder not found", "Pasta não encontrada"),
    "unread": (NONE, {"s": "unread"}, "The folder can't be read", "Não dá para ler a pasta"),
    "as many": ({"s": "todo", "todo": 3, "over": 0, "at": AT - 900}, said(2, 1), "2 new, 1 exported again", "2 novas, 1 exportada de novo"),
    # What the complete look has said, and the dates do not see, stays:
    "more to make": ({"s": "todo", "todo": 44, "over": 0, "at": AT - 900}, said(), "44 to make", "44 para fazer"),
    "some of them": ({"s": "todo", "todo": 44, "over": 0, "at": AT - 900}, said(4), "44 to make, by date: 4 new", "44 para fazer, pela data: 4 novas"),
    "changed": ({"s": "changed", "at": AT - 900}, said(), "Changed since it was looked at", "Mudou depois de vista"),
    "a problem": ({"s": "look", "todo": 0, "over": 0, "need": 1, "ran": True, "at": AT - 900}, said(3), "by date: 3 new", "pela data: 3 novas"),
    "only the complete one": ({"s": "never"}, {"s": "full"}, "Not looked at yet", "Ainda não vista"),
}


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_every_line(page, lang):
    a, _ = shown(page, lang)
    n = page.js("Today.s.presets[0].lines.length")
    keys = list(LINES)
    for i in range(0, len(keys), n):
        some = keys[i:i + n]
        shown(page, lang, {a: [LINES[k][:2] for k in some] + [(NONE, None)] * n})
        got = page.js("$$('[data-card=%s] .ln > li').map(li => [$('.st b', li).textContent, !!$('.st .tick', li)])" % a)
        for k, (text, tick) in zip(some, got):
            want = LINES[k][2 if lang == "en" else 3]
            assert (text.endswith(want) if k == "a problem" else text == want) and not tick, (k, text)


def test_only_what_is_left_keeps_what_the_dates_found(page):
    a, _ = shown(page)
    n = page.js("Today.s.presets[0].lines.length")
    assert n >= 2
    shown(page, "en", {a: [(NONE, said(3)), (NONE, said())] + [(NONE, None)] * n}, left=True)
    assert page.js("$$('[data-card=%s] .ln > li').length" % a) == 1


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_what_is_missing_is_said(page, lang):
    a, b = shown(page, lang)
    none = {"told": 0}
    shown(page, lang, answer=an_answer({"name": a, "gone": [1], "unread": [2], **none}, {"name": b, "full": [1, 2], **none}, says="unknown", bads=3, bad=["D:\\z"],
                                       old={b: {"why": "asks", "a": "list_them.py", "at": AT}}), error={"key": "qk.stopped", "what": ""})
    text = page.js("$('#quick').innerText")
    want = ("Folder not found", "A folder can't be read", "3 folders could not be read: there may be more", "Only the complete look can tell", "still waits for your yes", "The list is of", "The dates alone give no answer here", "stopped before its end") if lang == "en" else \
        ("Pasta não encontrada", "Não dá para ler uma pasta", "3 pastas não puderam ser lidas: pode haver mais", "Só a completa sabe dizer", "ainda espera o seu sim", "A lista é de", "Só pelas datas não há resposta aqui", "parada antes do fim")
    assert not [w for w in want if w not in text], text
    assert "qk." not in text and "{" not in text and ("Nada novo" if lang == "pt" else "Nothing new") not in text


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_links_that_are_not_gone_through_are_said(page, lang):
    """Of one preset or of two, with something new or without: in the answer, and on the card."""
    a, b = shown(page, lang)
    few, one = ("2 links not gone through", "1 link leads to another folder") if lang == "en" else ("2 atalhos não seguidos", "1 atalho leva a outra pasta")
    for new in (1, 0):
        for more in ([], [{"name": b}]):
            shown(page, lang, answer=an_answer({"name": a, "new": new, "links": 2}, *more, steps=[a] if new else []))
            said_, cards = page.js("[$('#quick-links').textContent, $$('.preset .fast').map(e => e.textContent)]")
            assert said_.startswith("2 ") and "qk." not in said_ and "{" not in said_ and " log" in said_
            assert len(cards) == 1 and few in cards[0] and (("1 new" if lang == "en" else "1 nova") in cards[0]) == bool(new), cards
    shown(page, lang, answer=an_answer({"name": a, "new": 1, "links": 1}))
    assert page.js("$('#quick-links').textContent").startswith(one)
    shown(page, lang, answer=an_answer({"name": a, "new": 1}))
    assert not page.js("$('#quick-links')")


def test_while_it_works(page):
    shown(page, "pt", on=True, phase="list", news={"folders": 1234, "photos": 56789})
    assert page.js("$('#quick-now').textContent") == "Lendo os nomes e as datas nas pastas" and page.js("$('#quick-far').textContent") == "1.234 pastas, 56.789 fotos"
    page.js("window.same = $('#quick-stop'); Today.set({...Today.s, quick: {...Today.s.quick, phase: 'plan', news: {name: 'SRGB', folders: 2000, photos: 60000}}})")
    assert page.js("same === $('#quick-stop')") and "SRGB" in page.js("$('#quick-now').textContent")               # the button under the pointer stays
    assert page.js("$('#look-all').disabled && !$$('#td-panel .primary:not(:disabled)').length")
    page.click("#quick-stop")
    page.wait("sent.length")
    assert page.js("sent") == [["quick", {"do": "stop"}]]


# --- how long an answer holds: every event after it, what the server makes of it, and what the page then says -----------

NOTHING = {"en": "Nothing new by date", "pt": "Nada novo pela data"}


def edit_list(name, *folders):
    def do(a, play):                                 # noqa: F811
        for f in folders:
            (play.lib / f).mkdir(exist_ok=True)
        play.src[name] = [str(play.lib / f) for f in folders]
        a.today.read()
    return do


def edit_presets(change):
    def do(a, play):                                 # noqa: F811
        change(play.presets)
        for n in play.presets:
            play.src.setdefault(n, [str(play.lib / "2024")])
        play.save()
        a.today.read()
    return do


def plays(play, **k):                                # noqa: F811
    """Every preset with a row for each of its folders, and these others."""
    play.play(**{n: {"rows": [["ok", 0, 0, 5, 0, 0]] * len(src), "src": src, **k.get(n, {})} for n, src in play.src.items()})


def run_of(rows, **k):
    def do(a, play):                                 # noqa: F811
        plays(play)
        look(a, ["MASTERS", "JPEG", "SRGB"])
        fast_again(a, play)
        plays(play, MASTERS={"rows": rows, **k})
        go(a, ["MASTERS"])
    return do


def fast_again(a, play):                             # noqa: F811
    a.call("quick", {})
    until(lambda: not a.today.quick.on)
    assert not a.today.quick.error


def looked(*names, **k):
    def do(a, play):                                 # noqa: F811
        plays(play, **k)
        look(a, list(names))
    return do


def stopped_run(a, play):                            # noqa: F811
    plays(play)
    look(a, ["MASTERS", "JPEG", "SRGB"])
    fast_again(a, play)
    src, n = play.src["MASTERS"], play.listening
    play.play(MASTERS={"rows": [["interrupted", 1, 0, 0, 0, 0], ["not started"]], "src": src, "wait": 60, "say": [f"[1/2] 7 | {src[0]} → x", "  10:00:00 | INFO | [1/6] OK | a"]})
    go(a, ["MASTERS"], wait=False)
    until(lambda: play.listening > n)
    a.today.stop()
    until(lambda: not a.today.busy)


def refused_run(a, play):                            # noqa: F811
    with pytest.raises(server.Problem):
        a.call("routine", {"steps": {"OTHER": "x"}})
    a.call("routine", {"steps": {"MASTERS": "not the one shown"}})
    until(lambda: not a.today.busy)
    assert a.today.public()["routine"]["over"]


def another_window(a, play):                         # noqa: F811
    b = server.App(shell.NoShell())
    try:
        until(lambda: b.today.presets and not b.today.reading)
        b.today.read()
        plays(play)
        look(b, ["MASTERS"])
    finally:
        b.close()
    a.today._look_around()


def another_folder_and_back(a, play):                # noqa: F811
    a.today.use("")
    assert answer(a) is None
    a.today.use(str(play.folder))
    until(lambda: a.today.presets and not a.today.reading)
    a.today.read()


def drive_away(a, play):                             # noqa: F811
    a.today.around = {**a.today.around, "disks": {d: "" for d in a.today.around["disks"]}}


def none_of_it(a, play):                             # noqa: F811
    pass


SAW = {"rows": [["ok", 44, 0, 5, 0, 0], ["ok", 0, 0, 5, 0, 0]]}
FIVE = {n: [] for n in ("MASTERS", "JPEG", "SRGB", "OTHER")}
EVENTS = {                                           # the event, the headline, why each preset's rest holds no more; None: the block goes. MASTERS had 3 new (0 with "clean")
    "nothing": (none_of_it, "some", {}),
    "nothing, and clean": (none_of_it, "none", {}),
    "one preset looked at": (looked("MASTERS", MASTERS=SAW), "past", {"MASTERS": ["seen"]}),
    "one looked at, and clean": (looked("OTHER"), "past", {"OTHER": ["seen"]}),
    "one looked at beside the others": (looked("OTHER"), "some", {"OTHER": ["seen"]}),
    "all looked at": (looked("MASTERS", "JPEG", "SRGB", "OTHER"), None, {}),
    "a look that failed": (looked("MASTERS", MASTERS={"rows": [], "exit": 1}), "some", {}),
    "a look of which half failed": (looked("MASTERS", MASTERS={"rows": [["ok", 1, 0, 5, 0, 0], ["killed"]], "exit": 1}), "past", {"MASTERS": ["seen"]}),
    "a look in another window": (another_window, "past", {"MASTERS": ["seen"]}),
    "a run that made them": (run_of([["ok", 2, 0, 5, 0, 0], ["ok", 1, 0, 5, 0, 0]]), "past", {"MASTERS": ["ran"], "SRGB": ["before"]}),
    "a run that found nothing": (run_of([["ok", 0, 0, 5, 0, 0]] * 2), "past", {"MASTERS": ["ran"]}),
    "a run that failed": (run_of([], exit=1), "past", {"MASTERS": ["ran"], "SRGB": ["before"]}),
    "a run stopped in the middle": (stopped_run, "past", {"MASTERS": ["ran"], "SRGB": ["before"]}),
    "a run that was refused": (refused_run, "some", {}),
    "another setting": (edit_presets(lambda p: p["MASTERS"].update(d=0.5)), "past", {"MASTERS": ["changed"]}),
    "a folder more in the list": (edit_list("MASTERS", "2024", "2025", "2026"), "some", {"MASTERS": ["added"]}),
    "a folder more, and clean": (edit_list("MASTERS", "2024", "2025", "2026"), "past", {"MASTERS": ["added"]}),
    "a folder less": (edit_list("MASTERS", "2025"), "past", {"MASTERS": ["removed"]}),
    "another list": (edit_list("MASTERS", "2030"), "past", {"MASTERS": ["added", "removed"]}),
    "a preset deleted": (edit_presets(lambda p: p.pop("MASTERS")), "past", {"MASTERS": ["deleted"]}),
    "a preset renamed": (edit_presets(lambda p: p.update(TIFFS=p.pop("MASTERS"))), "past", {"MASTERS": ["deleted"], "TIFFS": ["new"]}),
    "a preset more": (edit_presets(lambda p: p.update(MORE={"d": 1})), "past", {"MORE": ["new"]}),
    "a preset that deletes now": (lambda a, play: (play.why.update(MASTERS=["today.why.deletes"]), a.today.read()), "past", {"MASTERS": ["menu"]}),
    "another folder of jxl-photo and back": (another_folder_and_back, "some", {}),
    "its drive is away": (drive_away, "past", {n: ["away"] for n in FIVE}),
}


@pytest.mark.parametrize("name", EVENTS)
def test_after_each_event(app, play, fast, page, name):                                      # noqa: F811
    do, says, why = EVENTS[name]
    clean = "clean" in name or name in ("a preset more",)
    for n in ("MASTERS", "SRGB"):
        edit_list(n, "2024", "2025")(app, play)
    fast(**{} if clean else {"MASTERS": [said(3), said()]})
    do(app, play)
    for lang in ("en", "pt"):
        page.js("App.lang = '%s'; App.state.settings.open = []; Quick.closed = 0; Go.asked = null; Go.seen = 1e12; Today.set(%s)" % (lang, json.dumps({**app.today.public(), "routine": None, "busy": False})))
        assert page.js("$('#td-quick').hidden") == (says is None)
        if says:
            head, text = page.js("[$('#quick-says').textContent, $('#quick').innerText]")
            assert (head == NOTHING[lang]) == (says == "none") and "qk." not in text and "{" not in text and "undefined" not in text
            assert set(FIVE) <= set(page.js("$$('.each b').map(b => b.textContent)"))            # nobody goes without a word
    a = answer(app)
    if says is None:
        assert a is None
    else:
        rows = {x["name"]: x for x in a["presets"]}
        assert (a["says"], {n: sorted(w["why"] for w in x["past"]) for n, x in rows.items() if x["past"]}) == (says, why)


def test_what_was_changed_and_put_back_holds_again(app, play, fast):                          # noqa: F811
    fast(MASTERS=[said(3)])
    for d, says in ((0.5, "past"), (0.1, "some")):
        edit_presets(lambda p: p["MASTERS"].update(d=d))(app, play)
        assert answer(app)["says"] == says


def test_after_a_restart_an_event_still_counts(app, play, fast):                               # noqa: F811
    fast(MASTERS=[said(3)])
    looked("MASTERS", MASTERS={"rows": [["ok", 44, 0, 5, 0, 0]]})(app, play)
    b = server.App(shell.NoShell())
    try:
        until(lambda: b.today.presets and not b.today.reading)
        b.today.read()
        assert answer(b)["says"] == "past" and answer(b) == answer(app)
    finally:
        b.close()


@pytest.mark.parametrize("first,then", [(10, "look"), (10, "run"), (0, "look")])
def test_a_preset_whose_program_found_nothing(app, play, fast, first, then):                    # noqa: F811
    look(app)
    play.play(first=first)
    fast()
    row = lambda: next(x for x in answer(app)["presets"] if x["name"] == "JPEG")
    assert row()["idle"] == (first == 10) and answer(app)["says"] == "none"
    look(app, ["JPEG"]) if then == "look" else go(app, ["JPEG"])
    assert not row()["idle"] and [w["why"] for w in row()["past"]] == ["seen" if then == "look" else "ran"] and answer(app)["says"] == "past"


UNSEEN = {"full": {"s": "full"}, "gone": {"s": "gone"}, "unread": {"s": "unread"}, "dim": {**said(), "dim": 2}, "part": said(part=True)}


@pytest.mark.parametrize("name", [*UNSEEN, "old list", "unread list", "bad"])
def test_what_could_not_be_seen_is_in_the_headline_and_goes_down_the_chain(app, play, fast, page, name, monkeypatch):          # noqa: F811
    look(app)                                                                                  # each card has its tick
    if name == "old list":
        play.play(first=1)
    if name == "unread list":
        play.why["OTHER"] = ["today.why.list_gone"]
    if name == "bad":
        ask = quicklook.Quick._ask
        monkeypatch.setattr(quicklook.Quick, "_ask", lambda *a: {**ask(*a), "bads": 1, "bad": ["E:\\\\x"]})
    fast(**({"MASTERS": [UNSEEN[name]]} if name in UNSEEN else {}))
    at = {"old list": "JPEG", "unread list": "OTHER", "bad": None}.get(name, "MASTERS")
    for lang in ("en", "pt"):
        page.js("App.lang = '%s'; Quick.closed = 0; Go.seen = 1e12; Today.set(%s)" % (lang, json.dumps({**app.today.public(), "routine": None})))
        head, said_, ticks = page.js("[$('#quick-says').textContent, Object.fromEntries($$('.each li').map(l => [l.children[0].textContent, l.children[1].textContent])), $$('.preset').filter(p => $('.tick', p)).map(p => p.dataset.preset)]")
        assert head != NOTHING[lang] and (not at or NOTHING[lang] not in said_[at])
        assert ("MASTERS" in ticks) == (name in ("full", "old list", "unread list", "bad"))    # the complete look's tick stays only where the dates have no doubt of their own
    rows = {x["name"]: x for x in answer(app)["presets"]}
    assert answer(app)["says"] == "rest" and set(rows) == set(FIVE)
    assert (rows["SRGB"]["after"] == "MASTERS") == (name in UNSEEN)
    assert [n for n, x in rows.items() if x["rest"]] == ([at] if at else [])


def test_a_long_name_leaves_room_for_the_words(page):                                           # noqa: F811
    name = "Masters of everything " + "x" * 40 + " " + "of the year " * 4
    a, b = shown(page)
    shown(page, "pt", answer=an_answer({"name": name, "new": 1}, {"name": b}, steps=[name, b]))
    page.resize(1000, 640)
    try:
        box, words, go_ = page.js("['#quick', '.each li span', '#quick-go'].map(c => { const r = $(c).getBoundingClientRect(); return [r.left, r.right, r.width]; })")
        assert words[2] > 150 and words[1] <= box[1] and go_[1] <= box[1]
    finally:
        page.resize(1440, 1100)
