"""3.0.0-beta2: modes 6 and 7 go through no link (a junction, a symbolic link, a disk in a folder) by themselves.

What a run takes is what it would take in the same library without its links; every link is named, one that nobody has
answered ends the run with exit code 1; and right before a source goes or a result lands the scripts ask Windows once
more. In every other mode all of it sleeps."""
import contextlib
import ctypes
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import jxl_jpeg_transcoder as tra
import jxl_photo as w
import jxl_photo_common as common
import jxl_recompressor as rec
import jxl_tiff_decoder as dec
import jxl_tiff_encoder as enc

pytestmark = pytest.mark.skipif(os.name != "nt", reason="junctions of Windows")
real = pytest.mark.skipif(any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool", "magick")), reason="needs the codecs")
HID = getattr(subprocess, "CREATE_NO_WINDOW", 0)
M = "m 吾妻山公園 [FINAL] 5%"                  # the event in the middle: the search meets a before it, z after it


LONG = "\\\\?\\"                                      # the long form of a path: every name in it means itself


def link(at, to):
    import _winapi
    at.parent.mkdir(parents=True, exist_ok=True)
    _winapi.CreateJunction(str(to), str(at))


def raw_link(at, to):
    """A junction to a place that need not be there now, such as a disk that is away: its record written by itself."""
    import struct
    from ctypes import wintypes as t
    at.mkdir(parents=True)
    sub, shown = ("\\??\\" + to).encode("utf-16-le"), to.encode("utf-16-le")
    body = struct.pack("<HHHH", 0, len(sub), len(sub) + 2, len(shown)) + sub + b"\0\0" + shown + b"\0\0"
    data, n = struct.pack("<IHH", 0xA0000003, len(body), 0) + body, t.DWORD()
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype, k.CreateFileW.argtypes = t.HANDLE, [t.LPCWSTR, t.DWORD, t.DWORD, ctypes.c_void_p, t.DWORD, t.DWORD, t.HANDLE]
    k.DeviceIoControl.argtypes, k.CloseHandle.argtypes = [t.HANDLE, t.DWORD, ctypes.c_void_p, t.DWORD, ctypes.c_void_p, t.DWORD, ctypes.c_void_p, ctypes.c_void_p], [t.HANDLE]
    h = k.CreateFileW(str(at), 0x40000000, 0, None, 3, 0x02200000, None)
    done = k.DeviceIoControl(h, 0x000900A4, data, len(data), None, 0, ctypes.byref(n), None)
    k.CloseHandle(h)
    assert done


def as_typed(line):
    """The words a program gets of a command line, as Windows cuts it."""
    f, n = ctypes.windll.shell32.CommandLineToArgvW, ctypes.c_int()
    f.restype, f.argtypes = ctypes.POINTER(ctypes.c_wchar_p), [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    words = f("x.exe " + line, ctypes.byref(n))
    return [words[i] for i in range(1, n.value)]


def put(top, *names):
    for n in names:
        f = top / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")


# {name: (script, kind of photo, words, the setting of mode 7's folder)}
JOBS = {"encoder": (enc, ".tif", [], "EXPORT_TIFF_SUBFOLDER"), "decoder": (dec, ".jxl", [], "EXPORT_JXL_SUBFOLDER"), "recompressor": (rec, ".jxl", [], "EXPORT_JXL_SUBFOLDER"),
        "pack": (tra, ".jpg", ["--force-transcode"], "EXPORT_JPEG_SUBFOLDER"), "back": (tra, ".jxl", ["--force-transcode", "--decode"], "EXPORT_JPEG_SUBFOLDER"),
        "convert": (tra, ".png", ["--force-convert"], "EXPORT_JPEG_SUBFOLDER"), "copies": (tra, ".jxl", ["--force-convert", "--decode"], "EXPORT_JPEG_SUBFOLDER"), "auto": (tra, ".jpg", [], "EXPORT_JPEG_SUBFOLDER")}


class Plan:
    """What a run of one job would take, by the script's own plan, and what it says of links."""

    def __init__(self, job, monkeypatch, caplog):
        self.mod, self.ext, self.words, self.sub = JOBS[job]
        self.job, self.patch, self.log = job, monkeypatch, caplog
        monkeypatch.setattr(self.mod.logger, "propagate", True)
        monkeypatch.setattr(self.mod.logger, "disabled", False)

    def __call__(self, top, *a, mode=6, sub="", out=()):
        self.log.clear()
        self.patch.setattr(self.mod, self.sub, sub)
        ns = self.mod.build_parser().parse_args([str(top), *map(str, out), "--mode", str(mode), *self.words, *map(str, a)])
        with self.log.at_level("INFO"):
            found = [(str(x), str(y)) for x, y in self.mod._planned_pairs(ns, read_markers=False)]
        self.said = [r.getMessage() for r in self.log.records if r.name == self.mod.logger.name]
        return found

    @property
    def waits(self):
        return {Path(at).name: (state, n) for at, _to, state, n in self.mod._LINKS.waiting().get("links", ())}

    @property
    def code(self):
        return int(common._links_wait(self.mod._G))


@pytest.fixture
def plan(monkeypatch, caplog):
    return lambda job: Plan(job, monkeypatch, caplog)


def without_links(top):
    """Takes the junctions of a tree away, and nothing behind them."""
    for d, dirs, _files in os.walk(LONG + str(top)):
        for x in list(dirs):
            p = os.path.join(d, x)
            if os.lstat(p).st_reparse_tag & 0x20000000:
                os.rmdir(p)
                dirs.remove(x)


# --- 4 and 5: the list is that of the library without its links ------------------------------------------

def library(top, ext):
    put(top / "lib", *(n + ext for n in ("a/orig/oa", "a/_EXPORT/X/ea", "a/_EXPORT/Print/pa", f"{M}/orig/om", f"{M}/_EXPORT/X/em", "z/orig/oz", "z/_EXPORT/X/ez")))
    put(top / "disk", "tiffs/x1" + ext, "whole/X/x2" + ext, "year/ev/_EXPORT/X/y1" + ext)
    return top / "lib"


ALL = ["a/_EXPORT/Print/pa", "a/_EXPORT/X/ea", f"{M}/_EXPORT/X/em", "z/_EXPORT/X/ez"]
# Each of these made one of the three rules before this one take, hide or write over the wrong photo; the last word: what is not answered.
STATES = [
    ("Best", "lib/m/_EXPORT/X", None), ("Best", "lib/m/_EXPORT", None), ("zz best", "lib/m/_EXPORT/X", None), ("m/Best", "lib/m/_EXPORT/X", None), ("Best", "lib/m", None),
    ("n/_EXPORT", "lib/z/orig", None), ("n/_EXPORT/X", "lib/a/orig", None), ("b/_EXPORT/X", "lib/z/orig", None), ("b/_EXPORT/X", "lib/z/_EXPORT/X", None), ("n/_EXPORT/X", "lib/a/_EXPORT/Print", None),
    ("m/_EXPORT/first", "lib/a", None), ("m/_EXPORT/next", "lib/z", None), ("m/_EXPORT/own", "lib/m/orig", None), ("m/_EXPORT/up", "lib/m", None), ("m/_EXPORT/all", "lib", None),
    ("m/_EXPORT/around", ".", None), ("m/_EXPORT/again", "lib/m/_EXPORT/X", None), ("m/_EXPORT/X/first", "lib/a", None),
    ("Best", "disk/tiffs", None), ("n/_EXPORT", "disk/whole", 1), ("n/_EXPORT/X", "disk/tiffs", 1), ("m/_EXPORT/more", "disk/tiffs", 1), ("m/_EXPORT/X/more", "disk/tiffs", 1), ("2024", "disk/year", 1)]


def place(top, name):
    return top.joinpath(*(M if x == "m" else x for x in name.split("/"))) if name != "." else top


@pytest.mark.parametrize("job", ["encoder", "decoder", "recompressor", "pack"])
def test_the_list_is_that_of_the_library_without_the_link(tmp_path, plan, job):
    p = plan(job)
    lib = library(tmp_path, p.ext)
    want = sorted(str(lib / (n + p.ext)) for n in ALL)
    for at, to, behind in STATES:
        here = place(lib, at)
        link(here, place(tmp_path, to))
        for mode, sub in ((6, ""), (7, "X"), (7, "")):
            for takes in ([], ["--delete-source"]):
                case = (job, at, to, mode, sub, takes)
                assert [x for x, _ in p(lib, *takes, mode=mode, sub=sub)] == [x for x in want if not sub or "Print" not in x], case
                assert len([s for s in p.said if s.startswith("Link, not gone through: " + str(here))]) == 1, (case, p.said)
                named = behind and not (sub and at in ("m/_EXPORT/more",))
                assert p.waits == ({here.name: ("open", behind)} if named else {}) and p.code == bool(named), (case, p.waits, p.said)
        os.rmdir(here)
        for d in ("n", "b"):
            shutil.rmtree(lib / d, ignore_errors=True)


def test_a_library_whose_years_are_links(tmp_path, plan):
    """Nothing lies below the input itself: it is said, with the photos in each, and the link itself can be run."""
    p = plan("encoder")
    lib = library(tmp_path, ".tif")
    top = tmp_path / "input"
    for d in list(lib.iterdir()):
        link(top / d.name, d)
    assert p(top) == [] and p.code == 1 and p.waits == {"a": ("open", 2), M: ("open", 1), "z": ("open", 1)}
    assert [Path(x).name for x, _ in p(top / "a")] == ["pa.tif", "ea.tif"] and p.code == 0 and not p.said      # the input itself: as ever, by the name it was given
    assert all(x.startswith(str(top / "a")) for x, _ in p(top / "a"))


PARTS = ["_EXPORT", "_EXPORT", "_EXPORT", "_export", "Trip_Export", "X", "X", "x", "Print", "16B_TIFF", "16B_JXL", "16B_JXL_small", "JXL_jpeg", "JPEG_recovered", "OLD_TIFFs", "orig", "250101 旅 [a] 5%", "deep"]


def grow(r, d, depth, files):
    d.mkdir()
    for _ in range(r.randint(0, 2)):
        f = d / (r.choice(["same", f"p{len(files)}", "a_page1", "x_jxlphoto-error"]) + r.choice([".tif", ".TIFF", ".jxl", ".jpg", ".png"]))
        if not f.exists():
            f.write_bytes(b"II*\0")
            files.append(f)
    if depth:
        for n in {x.lower(): x for x in r.sample(PARTS, r.randint(1, 3))}.values():
            grow(r, d / n, depth - 1, files)


def test_random_trees(tmp_path, plan):
    """None answered: the list, its order and the places of the results are those of the tree without its links; and
    where there never were any, those of the search of before, with its log. (300 trees, a fixed seed.)"""
    r, plans = random.Random(261231), {j: plan(j) for j in JOBS}
    seen = {"links": 0, "photos": 0, "left out": 0}
    for n in range(300):
        top, files = tmp_path / f"t{n}", []
        top.mkdir()
        grow(r, top / "lib", r.randint(2, 4), files)
        grow(r, top / "disk", r.randint(1, 3), files)
        dirs = [Path(d) for d, _, _ in os.walk(top)]
        for i in range(r.randint(0, 5)):
            at = r.choice([d for d in dirs if d == top / "lib" or top / "lib" in d.parents]) / r.choice([f"l{i}", "X", "16B_JXL", "_EXPORT", "Print"])
            if not at.exists():
                link(at, r.choice(dirs))
                seen["links"] += 1
        given = r.choice([top / "lib", top / "lib", r.choice([d for d in dirs if top / "lib" in d.parents] or [top / "lib"])])
        mode, sub = r.choice([(6, ""), (7, "X"), (7, "")])
        got, results = {}, {}
        for j, p in plans.items():
            got[j] = p(given, mode=mode, sub=sub)
            results[j] = {str(x).lower() for x in p.mod._LINKS.out}
        without_links(top / "lib")
        for j, p in plans.items():
            want = p(given, mode=mode, sub=sub)
            said = [s for s in p.said if "Scan" not in s]
            assert got[j] == [x for x in want if x[0].lower() not in results[j]], (n, j, given, mode, sub)
            assert not [s for s in said if "ink" in s] and p.code == 0
            with pytest.MonkeyPatch.context() as m:
                m.setattr(common, "_walk_of", lambda g, t: t.rglob("*"))
                assert p(given, mode=mode, sub=sub) == want and [s for s in p.said if "Scan" not in s] == said, (n, j)
            seen["photos"] += len(want)
            seen["left out"] += len(results[j])
    assert seen["links"] > 400 and seen["photos"] > 1500 and seen["left out"] > 0, seen


# --- names that end in a space or a dot: Windows opens some of them only by the long form ------------------

@pytest.fixture
def odd(tmp_path):
    """Makes folders with such names, and takes them away again."""
    def make(*names):
        for n in names:
            f = LONG + str(tmp_path / "lib") + "\\" + n.replace("/", "\\")
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, "wb") as x:
                x.write(b"x")
        return tmp_path / "lib"
    yield make
    without_links(tmp_path)
    shutil.rmtree(LONG + str(tmp_path / "lib"))


@pytest.mark.parametrize("job", ["encoder", "decoder", "recompressor", "pack"])
def test_a_folder_whose_name_ends_in_a_space(odd, plan, job):
    """Without any link: the photos in it are found, as by every version before; beside the name without the space as well."""
    p = plan(job)
    names = ["Trip /_EXPORT/X/d", "a/_EXPORT/X /e", "a/_EXPORT/X/k", "dots../_EXPORT/X/f"]
    lib = odd(*(n + p.ext for n in names))
    for sub, some in (("", names), ("X", [n for n in names if "/X/" in n])):
        found = p(lib, "--delete-source", mode=7 if sub else 6, sub=sub)
        assert sorted(a for a, _ in found) == sorted(str(lib) + "\\" + n.replace("/", "\\") + p.ext for n in some)
        assert p.code == 0 and not [s for s in p.said if "Link" in s]
    if sys.version_info[:2] == (3, 13):
        return                                        # (its rglob passes over them)
    with pytest.MonkeyPatch.context() as m:
        want = p(lib)
        m.setattr(common, "_walk_of", lambda g, t: t.rglob("*"))
        assert p(lib) == want


def test_the_same_name_without_the_space_or_the_dot_is_a_link(odd, tmp_path, plan):
    """"Trip " is not the link "Trip"; and for "2024." Windows opens the link "2024": nobody goes through it by that name."""
    p, lib = plan("encoder"), odd("Trip /_EXPORT/X/d.tif", "2024./_EXPORT/X/y.tif", "a/_EXPORT/16B_JXL /other.jxl", "a/_EXPORT/X/k.tif")
    put(tmp_path / "disk", "_EXPORT/X/far.tif")
    link(lib / "Trip", tmp_path / "disk")
    link(lib / "2024", tmp_path / "disk")
    assert sorted(a for a, _ in p(lib)) == sorted([str(lib) + "\\Trip \\_EXPORT\\X\\d.tif", str(lib / "a/_EXPORT/X/k.tif")])
    assert p.waits == {"Trip": ("open", 1), "2024": ("open", 1)} and p.code == 1
    run = enc._LINKS
    assert run.not_the_librarys(str(lib) + "\\Trip \\_EXPORT\\X\\d.tif") is None
    assert "behind a link" in run.not_the_librarys(str(lib) + "\\2024.\\_EXPORT\\X\\far.tif")          # what is asked for there is the far one


@real
def test_an_original_in_a_folder_whose_name_ends_in_a_space_goes_as_ever(run, odd):
    run.pic("a/_EXPORT/X/d.tif")
    os.rename(run.lib / "a", LONG + str(run.lib / "Trip "))
    assert run(enc, "--mode", "6", *DELETE)[:2] == (["Trip /_EXPORT/X/d.tif"], ["Trip /_EXPORT/16B_JXL/d.jxl"])


@pytest.mark.parametrize("mode", [1, 2, 3, 4, 5, 8])
def test_no_other_mode_knows_of_links(tmp_path, plan, mode):
    lib = library(tmp_path, ".tif")
    link(lib / "2024", tmp_path / "disk" / "year")
    p = plan("encoder")
    found = p(lib, "--link", "leave", lib / "2024", tmp_path / "disk/year", mode=mode, out=[tmp_path / "out"] if mode == 2 else [])
    assert enc._LINKS is None and not [s for s in p.said if "ink" in s] and p.code == 0
    assert mode == 1 or any("2024" in x for x, _ in found)


# --- 6 and 9: what can't be told, and the answers ----------------------------------------------------------

def test_dead_shut_and_windows_own_links(tmp_path, plan):
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    x, who = lib / M / "_EXPORT", os.environ["USERNAME"]
    for n in ("dead", "shut", "Videos"):
        (tmp_path / n).mkdir()
        link(x / n, tmp_path / n)
    put(x, "Closed/c.tif")
    (tmp_path / "dead").rmdir()
    ctypes.windll.kernel32.SetFileAttributesW(str(x / "Videos"), 6)
    shut = [str(tmp_path / "shut"), str(x / "Closed")]
    for d in shut:
        subprocess.run(["icacls", d, "/deny", f"{who}:(RD)"], check=True, capture_output=True, creationflags=HID)
    try:
        assert len(p(lib)) == 4                       # a folder that can't be listed is passed over, as ever
        assert p.waits == {"dead": ("gone", 0), "shut": ("shut", 0)} and p.code == 1
        assert [s for s in p.said if "Videos" in s and "Windows' own" in s]
        assert len(p(lib, "--link", "leave", x / "dead", tmp_path / "dead", "--link", "leave", x / "shut", tmp_path / "shut")) == 4 and p.code == 0
        assert len([s for s in p.said if "was left out, as answered" in s]) == 2
        p(lib, mode=7, sub="X")                       # beside the folder that was named: nothing of this run could lie there
        assert p.code == 0
    finally:
        for d in shut:
            subprocess.run(["icacls", d, "/remove:d", who], check=True, capture_output=True, creationflags=HID)


def test_a_closed_folder_behind_a_link_counts(tmp_path, plan):
    """What lies in it nobody can say, so the link waits: not "no photo of this run lies behind it"."""
    p, lib, who = plan("encoder"), library(tmp_path, ".tif"), os.environ["USERNAME"]
    put(tmp_path / "far", "in/f.tif", "System Volume Information/x.dat")
    link(lib / "a/_EXPORT/next", tmp_path / "far")
    own = tmp_path / "far/System Volume Information"          # hidden and system, on every disk: no photo of anybody's
    ctypes.windll.kernel32.SetFileAttributesW(str(own), 6)
    for d, waits in ((own, {"next": ("open", 1)}), (tmp_path / "far/in", {"next": ("open", 0)})):
        subprocess.run(["icacls", str(d), "/deny", f"{who}:(RD)"], check=True, capture_output=True, creationflags=HID)
    try:
        assert len(p(lib)) == 4 and p.waits == {"next": ("open", 0)} and p.code == 1
        assert [s for s in p.said if "behind it: 0 photo(s) of this run, 1 more link(s) or unread folder(s)" in s]
        p(lib, "--link", "leave", lib / "a/_EXPORT/next", tmp_path / "far")
        assert p.code == 0
        subprocess.run(["icacls", str(tmp_path / "far/in"), "/remove:d", who], check=True, capture_output=True, creationflags=HID)
        assert len(p(lib)) == 4 and p.waits == {"next": ("open", 1)} and [s for s in p.said if "(behind it: 1 photo(s) of this run)" in s]
        (tmp_path / "far/in/f.tif").unlink()
        p(lib)
        assert p.code == 0                            # nothing but what Windows keeps there
    finally:
        for d in (own, tmp_path / "far/in"):
            subprocess.run(["icacls", str(d), "/remove:d", who], check=True, capture_output=True, creationflags=HID)


def test_the_printed_way_out_of_a_link_to_a_whole_disk(tmp_path, plan, capsys):
    """Windows takes the end of "B:\\" for a quote: it is printed so that it can be typed, and typed without care it is understood or refused."""
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    at = lib / "a/_EXPORT/next"
    # (B: no other test makes a disk of that letter.)
    raw_link(at, "B:\\")
    p(lib)
    assert p.waits == {"next": ("gone", 0)} and p.code == 1
    way = enc._LINKS.last_words()[-1].split("leave it out: ", 1)[1]
    for line in (way, f'--link leave "{at}" "B:\\"', f'--link leave "{at}" B:\\', f'--link leave "{at}" b:', f'{way} --effort 1'):
        p(lib, *as_typed(line))
        assert p.code == 0, line
    p(lib, "--link", "leave", str(at) + "\\", "B:\\\\")      # as PowerShell hands on what is printed
    assert p.code == 0
    p(lib, "--link", "leave", at, "R:\\")
    assert p.code == 1
    for mod in (enc, dec, rec, tra):                 # the words behind it became a part of the place: refused, never a run in another mode
        with pytest.raises(SystemExit) as x:
            mod.build_parser().parse_args([str(lib), *as_typed(f'--link leave "{at}" "B:\\" --mode 6 --effort 1')])
        assert x.value.code == 2 and "a quote stands within" in capsys.readouterr().err


def test_a_line_that_is_handed_on_keeps_its_answers(tmp_path):
    """Free up space and the note of a renamed folder hand the command line on: two answers, a place that ends in a
    backslash, a file; from another folder too."""
    for mod in (enc, dec, rec, tra):
        parser = mod.build_parser()
        a = parser.parse_args([str(tmp_path), "--mode", "6", "--link", "leave", "one 写", "Q:\\", "--link", "leave", str(tmp_path / "two"), "F:\\far", "--links", "l.json"])
        line = common._aside_argv(parser, a)
        b = parser.parse_args(as_typed(subprocess.list2cmdline(line)))
        assert b.link == a.link == [("leave", os.path.abspath("one 写"), "Q:\\"), ("leave", str(tmp_path / "two"), "F:\\far")]
        assert b.links == os.path.abspath("l.json") and b.mode == 6 and str(b.input) == str(tmp_path)
        assert common._aside_argv(parser, b) == line


def test_a_link_that_leads_to_itself(tmp_path, plan):
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    x = lib / "a" / "_EXPORT"
    (x / "two").mkdir()
    link(x / "one", x / "two")
    (x / "two").rmdir()
    link(x / "two", x / "one")
    assert len(p(lib)) == 4 and p.code == 0 and len([s for s in p.said if "leads to itself" in s]) == 2


def test_links_behind_a_link(tmp_path, plan):
    """They are counted, not entered; one that leads back is none of them."""
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    d = tmp_path / "disk" / "empty"
    (d / "sub").mkdir(parents=True)
    link(lib / "a/_EXPORT/more", d)
    p(lib)
    assert p.code == 0                                # nothing at all behind it
    link(d / "sub" / "up", d)
    link(d / "lib", lib)
    p(lib)
    assert p.code == 0
    link(d / "on", tmp_path / "disk" / "tiffs")
    p(lib)
    assert p.waits == {"more": ("open", 0)} and p.code == 1 and [s for s in p.said if "1 more link(s)" in s]


def test_an_answer_holds_for_the_link_as_it_is(tmp_path, plan):
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    at, to = lib / "n/_EXPORT/X", tmp_path / "disk/tiffs"
    link(at, to)
    p(lib, "--link", "leave", str(at).upper(), str(to).swapcase())
    assert p.code == 0
    f = tmp_path / "links.json"
    many = [{"at": str(lib / f"e{i}/_EXPORT/X"), "to": str(to), "what": "leave"} for i in range(500)]
    f.write_text(json.dumps({"answers": [*many, {"at": str(at), "to": str(to), "what": "read"}]}), "utf-8")
    p(lib, "--links", f)
    assert p.code == 1                                # another answer than this one says nothing here
    f.write_text(json.dumps({"answers": [*many, {"at": str(at), "to": str(to), "what": "leave"}]}), "utf-8")
    p(lib, "--links", f)
    assert p.code == 0
    p(lib / "n", "--links", f)                        # asked from another folder around it
    assert p.code == 0
    os.rmdir(at)
    link(at, tmp_path / "disk/whole/X")               # it leads elsewhere now
    p(lib, "--links", f)
    assert p.code == 1
    f.write_text("{", "utf-8")
    p(lib, "--links", f)
    assert p.code == 1 and [s for s in p.said if "can't be read as answers" in s]


def test_only_leave_is_an_answer(capsys):
    for mod in (enc, dec, rec, tra):
        with pytest.raises(SystemExit) as x:
            mod.build_parser().parse_args(["x", "--link", "read", "a", "b"])
        assert x.value.code == 2 and "'leave'" in capsys.readouterr().err


# --- 7: the folder of the results is a link ----------------------------------------------------------------

@pytest.mark.parametrize("job, folder", [("encoder", "16B_JXL"), ("decoder", "16B_TIFF"), ("recompressor", "16B_JXL_small"), ("pack", "JXL_jpeg"), ("copies", "JPEG_recovered"), ("auto", "JXL_jpeg")])
@pytest.mark.parametrize("inside", [False, True])
def test_no_result_lies_behind_a_link(tmp_path, plan, job, folder, inside):
    p = plan(job)
    lib = library(tmp_path, p.ext)
    to = lib / "results" if inside else tmp_path / "disk" / "results"
    to.mkdir()
    at = lib / M / "_EXPORT" / folder
    link(at, to)
    assert [Path(x).stem for x, _ in p(lib)] == ["pa", "ea", "ez"]
    assert p.waits == {folder: ("results", 1)} and p.code == 1
    assert [s for s in p.said if "their results would lie behind the link " + str(at) in s]
    assert p(lib / M / "_EXPORT" / "X") == [] and p.code == 1          # beside the input
    assert len(p(lib, "--link", "leave", at, to)) == 3 and p.code == 0


def test_a_folder_in_the_folder_of_results_that_is_a_link(tmp_path, plan):
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    put(lib, "a/_EXPORT/X/sub/s.tif")
    (tmp_path / "disk/far").mkdir()
    link(lib / "a/_EXPORT/16B_JXL/sub", tmp_path / "disk/far")
    assert len(p(lib)) == 4 and p.waits == {"sub": ("results", 1)}


# --- 1, 2, 3: the locks ------------------------------------------------------------------------------------

DELETE = ["--delete-source", "--delete-confirm-off"]
# The search of before, put back into a script that runs: nothing but the locks is left between it and the photos.
# (Sorted, for the order of rglob is another one from Python 3.13 on: so the way through the link is met first.)
OLD_SEARCH = """import runpy, sys
sys.path.insert(0, {top!r})
import jxl_photo_common as c
c._walk_of = lambda g, top: iter(sorted(top.rglob("*")))
c._RunLinks.settle = lambda self, groups, takes, in_place=False: [photos for photos, _ in groups]
{more}
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class Runs:
    def __init__(self, top):
        self.top, self.lib = top, top / "lib"

    def pic(self, *names, size=(40, 56)):
        import numpy as np
        import tifffile
        for i, n in enumerate(names):
            f = Path(os.path.normpath(self.lib / n))
            f.parent.mkdir(parents=True, exist_ok=True)
            a = np.random.default_rng(len(n) * 7 + i).integers(0, 65535, (*size, 3), np.uint16)
            if f.suffix == ".tif":
                tifffile.imwrite(f, a, photometric="rgb")
            else:
                from PIL import Image
                Image.fromarray((a >> 8).astype("uint8")).save(f, quality=92)
            os.utime(f, (f.stat().st_mtime - 5000,) * 2)

    def files(self):
        out, top = {}, LONG + str(self.top)
        for d, ds, fs in os.walk(top):
            ds[:] = [x for x in ds if not os.lstat(os.path.join(d, x)).st_reparse_tag]
            out.update({os.path.join(d, f)[len(top) + 1:].replace("\\", "/").removeprefix("lib/"): (Path(d) / f).read_bytes() for f in fs if f.endswith((".tif", ".jpg", ".jxl"))})
        return out

    def __call__(self, mod, *a, code=0, given=None, old=False, more="", over=()):
        """(what is gone, what is new, what was said); nothing but `over` is written over."""
        was = self.files()
        args = [mod.__file__, str(given or self.lib), *map(str, a), *(["--effort", "1"] if mod in (enc, rec) else []), "--workers", "1"]
        if old:
            boot = self.top / "old_search.py"
            boot.write_text(OLD_SEARCH.format(top=str(Path(mod.__file__).parent), more=more), "utf-8")
            args = [str(boot), *args]
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300, check=False, creationflags=HID)
        assert r.returncode == code, r.stdout[-3000:] + r.stderr[-2000:]
        now = self.files()
        assert [n for n in now if n in was and now[n] != was[n]] == list(over), r.stdout[-3000:]
        return sorted(set(was) - set(now)), sorted(set(now) - set(was)), r.stdout


@pytest.fixture
def run(tmp_path):
    return Runs(tmp_path)


@real
@pytest.mark.parametrize("old", [False, True], ids=["whole", "locks alone"])
@pytest.mark.parametrize("ext, mod, folder, more", [("tif", enc, "16B_JXL", []), ("jpg", tra, "JXL_jpeg", ["--force-transcode"]), ("jpg", tra, "JXL_jpeg", ["--force-convert"])], ids=["TIFF", "JPEG", "convert"])
def test_the_originals_of_another_event_stay(run, old, ext, mod, folder, more):
    """By a link in an export folder every version up to v3.0.0-beta1 took those of a later event."""
    run.pic(f"m/_EXPORT/X/k.{ext}", f"z/originals/sea.{ext}")
    link(run.lib / "m/_EXPORT/next", run.lib / "z")
    gone, made, said = run(mod, "--mode", "6", *DELETE, *more, old=old)
    assert gone == [f"m/_EXPORT/X/k.{ext}"] and f"m/_EXPORT/{folder}/k.jxl" in made
    assert ("behind a link" in said) if old else made == [f"m/_EXPORT/{folder}/k.jxl"]


@real
@pytest.mark.parametrize("old", [False, True], ids=["whole", "locks alone"])
@pytest.mark.parametrize("mod, more", [(dec, []), (rec, ["--distance", "0.1", "--on-downgrade", "convert"])], ids=["decoder", "recompressor"])
def test_the_masters_of_another_event_stay(run, old, mod, more):
    run.pic("m/_EXPORT/X/k.tif", "z/orig/sea.tif")
    run(enc, "--mode", "0", "--distance", "0", given=run.lib / "m/_EXPORT/X")
    run(enc, "--mode", "0", "--distance", "0", given=run.lib / "z/orig")
    for n in ("m/_EXPORT/X/k.tif", "z/orig/sea.tif"):
        (run.lib / n).unlink()
    link(run.lib / "m/_EXPORT/next", run.lib / "z")
    gone, _made, said = run(mod, "--mode", "6", *DELETE, *more, old=old)
    assert gone == ["m/_EXPORT/X/k.jxl"] and ("behind a link" in said) == old, said[-3000:]


@real
@pytest.mark.parametrize("old", [False, True], ids=["whole", "locks alone"])
def test_no_master_is_written_over_by_a_photo_behind_a_link(run, old):
    """Its own TIFF was moved away by hand, and the guard is off."""
    run.pic("m/_EXPORT/X/p.tif")
    run(enc, "--mode", "6")
    (run.lib / "m/_EXPORT/X/p.tif").unlink()
    run.pic("z/originals/p.tif")
    link(run.lib / "m/_EXPORT/from", run.lib / "z/originals")
    gone, made, said = run(enc, "--mode", "6", "--overwrite", "--no-overwrite-guard", old=old, code=int(old))
    assert (gone, made) == ([], []) and ("REFUSED" in said) == old


@real
@pytest.mark.parametrize("mod, ext, folder, more", [(enc, "tif", "16B_JXL", []), (enc, "tif", "16B_JXL", ["--staging"]), (tra, "jpg", "JXL_jpeg", ["--force-transcode"])], ids=["encoder", "staging", "transcoder"])
def test_nothing_lands_behind_a_link(run, mod, ext, folder, more):
    run.pic(f"m/_EXPORT/X/p.{ext}")
    (run.top / "disk").mkdir()
    link(run.lib / "m/_EXPORT" / folder, run.top / "disk")
    more = [*more, run.top / "staged"] if more == ["--staging"] else more
    assert run(mod, "--mode", "6", *DELETE, *more, code=1)[:2] == ([], [])
    gone, made, said = run(mod, "--mode", "6", *DELETE, *more, old=True, code=1)
    assert gone == [] and not [m for m in made if not m.startswith("staged/")] and "lies behind a link" in said


@real
def test_a_folder_that_becomes_a_link_while_the_run_goes_on(run):
    """The search was right; the lock is what notices it."""
    run.pic("m/_EXPORT/X/p.tif", "../disk/X/p.tif")
    more = """was = c._let_source_go
def let(g, source, finals):
    import os, _winapi
    top = os.path.dirname(os.path.dirname(source))
    os.rename(top + r"\\X", top + r"\\moved")
    _winapi.CreateJunction(os.path.join(os.path.dirname(sys.argv[1]), "disk", "X"), top + r"\\X")
    return was(g, source, finals)
c._let_source_go = let"""
    gone, made, said = run(enc, "--mode", "6", *DELETE, old=True, more=more)
    assert "disk/X/p.tif" not in gone and "m/_EXPORT/moved/p.tif" in made and "it lies behind a link" in said


def _admin_share(path):
    p = Path(r"\\localhost") / (path.drive[0] + "$") / Path(*path.parts[1:])
    return p if p.is_dir() else None


def test_a_share_of_another_computer(tmp_path, plan, monkeypatch):
    """There a link to another disk of that computer resolves to its own path: only its tag says that it is one."""
    share, away = _admin_share(tmp_path), Path(os.environ["SystemRoot"]) / "Web"
    if share is None or away.drive.lower() == tmp_path.drive.lower():
        pytest.skip("no share of this computer's own, or no second disk")
    monkeypatch.setattr(common, "_local_side_of_share", lambda p: None)      # as if it were another computer's
    p = plan("encoder")
    library(tmp_path, ".tif")
    link(tmp_path / "lib/a/_EXPORT/far", away)
    lib = share / "lib"
    assert len(p(lib)) == 4 and p.waits == {"far": ("mute", 0)} and p.code == 1
    run = enc._LINKS
    assert run.not_the_librarys(lib / "a/_EXPORT/far/Screen/x.tif") and run.not_the_librarys(lib / "a/_EXPORT/X/ea.tif") is None
    p(lib, "--link", "leave", lib / "a/_EXPORT/far", away)
    assert p.code == 0


def test_the_input_that_leads_elsewhere_meanwhile(tmp_path, plan):
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    link(tmp_path / "in", lib)
    assert len(p(tmp_path / "in")) == 4 and p.code == 0
    f = tmp_path / "in/a/_EXPORT/X/ea.tif"
    assert enc._LINKS.not_the_librarys(f) is None
    os.rmdir(tmp_path / "in")
    link(tmp_path / "in", tmp_path / "disk/whole")
    assert "leads elsewhere" in enc._LINKS.not_the_librarys(f) and "leads elsewhere" in common._landing_problem(enc._G, tmp_path / "in/a/_EXPORT/16B_JXL/ea.jxl")


def test_a_held_folder_stays_where_it_is(tmp_path):
    put(tmp_path, "a/b/p.tif")
    held = common._HeldFolder(tmp_path / "a/b")
    try:
        for x in (tmp_path / "a/b", tmp_path / "a"):
            with pytest.raises(OSError):
                x.rename(tmp_path / "moved")
        (tmp_path / "a/b/p.tif").unlink()
    finally:
        held.close()
    (tmp_path / "a/b").rename(tmp_path / "moved")


def test_a_photo_leaves_a_held_folder_by_every_way_there_is(tmp_path, plan):
    """The three ways a source goes: by its name, and deleted or renamed through a handle that is held."""
    p, lib = plan("encoder"), library(tmp_path, ".tif")
    link(lib / "a/_EXPORT/far", tmp_path / "disk/tiffs")
    p(lib)
    own, far = lib / "a/_EXPORT/X/ea.tif", lib / "a/_EXPORT/far/x1.tif"

    def rename(f):
        h = common._HeldFile(f, delete=True)
        try:
            h.rename_to(str(tmp_path / "away.tif"))
        finally:
            h.close()

    def delete(f):
        h = common._HeldFile(f, delete=True)
        try:
            h.delete()
        finally:
            h.close()
    for act in (rename, delete, os.unlink):
        with pytest.raises(OSError, match="behind a link"), common._source_held(enc._G, far):
            act(far)
        if not own.exists():
            own.write_bytes(b"x")
        with common._source_held(enc._G, own):
            act(own)
        assert far.exists() and not own.exists(), act


@real
@pytest.mark.parametrize("mode", [2, 3, 4, 5, 8])
def test_the_other_modes_delete_over_a_linked_year_as_ever(run, mode):
    run.pic("../disk/2024/ev/photos/a.tif")
    link(run.lib / "2024", run.top / "disk/2024")
    gone, made, _said = run(enc, *([run.top / "out"] if mode == 2 else []), "--mode", mode, *DELETE)
    assert gone == ["disk/2024/ev/photos/a.tif"] and len(made) == 1


@real
def test_the_other_scripts_delete_over_a_linked_year_as_ever(run):
    run.pic("../disk/2024/ev/a.jpg", "../disk/2025/ev/b.tif")
    link(run.lib / "2024", run.top / "disk/2024")
    assert run(tra, "--mode", "8", "--force-transcode", *DELETE)[:2] == (["disk/2024/ev/a.jpg"], ["disk/2024/ev/a.jxl"])
    os.rmdir(run.lib / "2024")
    link(run.lib / "2025", run.top / "disk/2025")
    run(enc, "--mode", "8", "--distance", "0", *DELETE)
    assert run(rec, "--mode", "3", "--distance", "0.1", "--on-downgrade", "convert", *DELETE)[0] == ["disk/2025/ev/b.jxl"]
    assert run(dec, "--mode", "8", *DELETE)[1] == ["disk/2025/ev/JXL_recompressed/b.tif"]


@real
def test_a_job_that_writes_in_place_takes_the_librarys_own(run):
    run.pic("m/_EXPORT/X/own.tif", "../disk/far.tif", size=(1100, 1500))
    for d in (run.lib / "m/_EXPORT/X", run.top / "disk"):
        run(enc, "--mode", "0", given=d)
    link(run.lib / "m/_EXPORT/more", run.top / "disk")
    link(run.lib / "m/_EXPORT/16B_JXL_small", run.top / "disk")
    job = lambda on, **k: run(rec, "--mode", "6", "--refresh-explorer-thumbnails", "--explorer-thumbnail", on, over=["m/_EXPORT/X/own.jxl"], **k)[2]
    for on in ("on", "off"):
        said = job(on)
        assert "NOT CONVERTED" not in said and "is not looked into by this job" in said
    os.rmdir(run.lib / "m/_EXPORT/16B_JXL_small")
    assert "it lies behind a link" in job("on", old=True, code=1)


# --- what a run says at its end ----------------------------------------------------------------------------

@real
def test_the_last_lines_and_the_exit_code(run):
    run.pic("m/_EXPORT/X/k.tif", "../disk/x1.tif", "../disk/x2.tif")
    link(run.lib / "n/_EXPORT/X", run.top / "disk")
    at, to = str(run.lib / "n/_EXPORT/X"), str(run.top / "disk")
    gone, made, said = run(enc, "--mode", "6", *DELETE, "--summary-json", code=1)
    assert (gone, made) == (["m/_EXPORT/X/k.tif"], ["m/_EXPORT/16B_JXL/k.jxl"])
    last = [x for x in said.splitlines() if x.strip()]
    assert "NOT CONVERTED: 2 photo(s) behind 1 link(s)" in last[-2] and f'--link leave "{at}" "{to}"' in last[-2]
    s = json.loads(last[-1].split("##JXLSUM##", 1)[1])
    assert s["links"] == {"photos": 2, "links": [[at, to, "open", 2]]} and s["extras"][common.SUMMARY_BEHIND_LINKS] == 2 and s["errors"] == 0
    assert "NOT CONVERTED" in run(enc, "--mode", "6", "--dry-run")[2]             # says the same, and ends with 0
    assert "NOT CONVERTED" not in run(enc, "--mode", "6", "--link", "leave", at, to)[2]
    # the advice: the link itself, as the input
    assert run(enc, "--mode", "6", *DELETE, given=at)[:2] == (["disk/x1.tif", "disk/x2.tif"], ["n/_EXPORT/16B_JXL/x1.jxl", "n/_EXPORT/16B_JXL/x2.jxl"])


@real
@pytest.mark.parametrize("mod, ext, words", [(enc, "tif", []), (dec, "jxl", []), (rec, "jxl", ["--distance", "1"]), (tra, "jpg", []), (tra, "jpg", ["--force-transcode"]), (tra, "jpg", ["--force-convert"])],
                         ids=["encoder", "decoder", "recompressor", "auto", "transcode", "convert"])
def test_a_run_that_finds_nothing_but_links(run, mod, ext, words):
    """Its early end has the exit code and the last line too."""
    put(run.top / "disk", f"a.{ext}")
    link(run.lib / "n/_EXPORT/X", run.top / "disk")
    assert "NOT CONVERTED: 1 photo(s)" in run(mod, "--mode", "6", *words, "--summary-json", code=1)[2]
    assert "NOT CONVERTED: 1 photo(s)" in run(mod, "--mode", "6", *words, "--dry-run")[2]
    run(mod, "--mode", "6", *words, "--link", "leave", run.lib / "n/_EXPORT/X", run.top / "disk")


@real
def test_photos_that_a_link_hid_are_converted_where_they_lie(run):
    run.pic("m/_EXPORT/X/k.tif")
    link(run.lib / "Best", run.lib / "m/_EXPORT/X")
    a = ("--mode", "7", "--export-subfolder", "X", "--sync")
    assert run(enc, *a)[1] == ["m/_EXPORT/16B_JXL/k.jxl"] and run(enc, *a)[:2] == ([], [])


@real
def test_free_up_space_leaves_what_lies_behind_links(run):
    """The look and the press go by the same search, and take the answers for links as they are."""
    run.pic("m/_EXPORT/X/k.tif", "../disk/far.tif")
    link(run.lib / "m/_EXPORT/more", run.top / "disk")
    run(enc, "--mode", "6", "--link", "leave", run.lib / "m/_EXPORT/more", run.top / "disk")
    f = run.top / "links.json"
    f.write_text(json.dumps({"answers": [{"at": str(run.lib / "m/_EXPORT/more"), "to": str(run.top / "disk"), "what": "leave"}]}), "utf-8")
    here = f"""import runpy, sys
sys.path.insert(0, {str(Path(enc.__file__).parent)!r})
import jxl_photo_common as c
c._aside_base = lambda f: {str(run.top)!r}            # never at the top of a drive
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
    (run.top / "base.py").write_text(here, "utf-8")

    def job(*a):
        r = subprocess.run([sys.executable, str(run.top / "base.py"), enc.__file__, *map(str, a)], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, creationflags=HID, check=False)
        assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
    for n, words in enumerate((["--link", "leave", run.lib / "m/_EXPORT/more", run.top / "disk"], ["--links", f])):
        out = run.top / f"look{n}.json"
        job(run.lib, "--mode", "6", *words, "--set-aside-look", out)
        assert "k.tif" in out.read_text("utf-8") and "far.tif" not in out.read_text("utf-8")
        job("--set-aside", out)
        now = run.files()
        assert "disk/far.tif" in now and "m/_EXPORT/X/k.tif" not in now and [n for n in now if n.startswith("jxl-photo set aside/") and n.endswith("k.tif")]
        job("--set-aside-back", max((run.top / "jxl-photo set aside").iterdir()))
        assert "m/_EXPORT/X/k.tif" in run.files()


# --- 10: the menu ------------------------------------------------------------------------------------------

def test_auto_mode_makes_no_row_of_a_link(tmp_path):
    lib = library(tmp_path, ".tif")
    link(lib / "n/_EXPORT/Print", lib / "a/orig")
    link(lib / "b/_EXPORT", tmp_path / "disk/whole")
    link(lib / "2024", tmp_path / "disk/year")
    link(lib / "Best", lib / "a")
    fa = w.FolderAnalyzer(lib, "tiff", "jxl", "_EXPORT")
    found = fa.analyze()
    assert found["recommended_mode"] == 6 and sorted(found["export_marker_links"]) == [str(lib / "2024"), str(lib / "b/_EXPORT")]
    assert any("go through no link" in x and str(lib / "2024") in x for x in found["reasoning"])
    want = {str(lib / "a/_EXPORT"): 2, str(lib / M / "_EXPORT"): 1, str(lib / "z/_EXPORT"): 1}
    assert {r[0]: r[2] for r in fa.generate_manifest(found, 6)} == want == {r[0]: r[2] for r in fa.compute_folder_mappings(found, 6)}
    assert not [r for r in fa.generate_manifest(found, 7) if "2024" in r[0] or r[0].startswith((str(lib / "n"), str(lib / "b")))]
    # the other modes go through links, and their rows with them, as ever
    assert any("2024" in r[0] for r in fa.generate_manifest(found, 3))


def test_a_row_that_the_outer_row_leaves_out_is_no_overlap(tmp_path):
    lib = library(tmp_path, ".tif")
    link(lib / "2024", tmp_path / "disk/year")
    link(lib / "again", lib / "a")
    rows = lambda inner, mode: w._overlapping_rows([(str(lib), str(lib), mode), (str(lib / inner), str(lib / inner), 6)])
    assert rows("2024", 6) == rows("2024", 7) == [] and rows("2024/ev", 6) == []
    assert rows("2024", 3) == rows("2024", None) == [(1, 0, False)]               # those go through it
    assert rows("again", 6) == rows("a", 6) == [(1, 0, False)]                    # its photos lie in the library too
    assert w._overlapping_rows([(str(lib / "again"), "", 6), (str(lib / "a"), "", 6)]) == [(0, 1, True)]


def test_a_list_with_the_library_and_a_link_in_it(tmp_path, monkeypatch):
    """The outer line never reads what the other one makes behind the link; the documents say so. One that it does read is still refused."""
    lib, menu = library(tmp_path, ".tif"), _menu(monkeypatch, tmp_path)
    link(lib / "2024", tmp_path / "disk/year")
    link(lib / "again", lib / "a")

    def fed(inner, mode=6, own=6):
        rows, sink = [(str(lib), str(lib), mode), (str(lib / inner), str(lib / inner), own)], {}
        menu._manifest_output_collisions(rows, {".tif"}, origin="tiff", dest="jxl", export_marker="_EXPORT", cross_sink=sink, conversion_type="jxl_tiff_encoder")
        assert sink[1], "the inner line makes something"
        return [Path(b) == lib for _a, b, _out in menu._manifest_output_source_collisions(rows, sink)]
    assert fed("2024") == fed("2024/ev") == fed("2024", 7) == []
    assert fed("2024", 3) and fed("again") and fed("a")


def test_a_typed_link_into_an_export_folder_is_its_place(tmp_path, monkeypatch):
    """`Best`, a link to m\\_EXPORT\\X: by that name it holds nothing for modes 6 and 7, so the place counts, as before."""
    lib, menu = library(tmp_path, ".tif"), _menu(monkeypatch, tmp_path)
    x = lib / M / "_EXPORT"
    link(lib / "Best", x / "X")
    link(tmp_path / "desk", x)
    link(lib / "n/_EXPORT", x)
    link(lib / "2024", tmp_path / "disk/year")
    seen = []
    monkeypatch.setattr(menu, "_job_pick_task", lambda *a: "archive_tiff")
    monkeypatch.setattr("builtins.input", lambda *a: "")
    monkeypatch.setattr(menu, "_wizard_mode_specific_config", lambda wf: seen.append(wf["input_dir"]))
    for typed, want in ((lib / "Best", x / "X"), (tmp_path / "desk", x), (tmp_path / "desk/X", x / "X"), (lib / "n/_EXPORT", None), (lib / "2024", None), (lib / "2024/ev", None)):
        monkeypatch.setattr(menu, "_ask_folder", lambda *a, t=typed, **k: str(t))
        for mode in (6, 7):
            monkeypatch.setattr(menu, "_wizard_select_mode", lambda wf, m=mode: wf.update(mode=m) or True)
            menu.new_job_flow({})
            assert os.path.normcase(seen[-1]) == os.path.normcase(str(want or typed)), typed
            wf = {"origin_format": "tiff", "dest_format": "jxl", "input_dir": seen[-1], "conversion_type": "tiff_to_jxl", "workers": 1, "advanced_options": {}}
            assert menu._count_origin_files(wf, mode) == 1, typed


def test_a_folder_typed_by_its_link_stays_as_typed(tmp_path):
    lib = library(tmp_path, ".tif")
    link(lib / "b/_EXPORT", tmp_path / "disk/whole")
    assert w._by_its_link(str(lib / "b/_EXPORT")) == str(lib.resolve() / "b/_EXPORT")
    assert w._by_its_link(str(lib / "b/_EXPORT/X")) == str(lib.resolve() / "b/_EXPORT/X")
    assert w._by_its_link(str(lib)) is None and w._by_its_link(str(lib / "a/_EXPORT")) is None


def _menu(monkeypatch, tmp_path):
    monkeypatch.setattr(w, "SCRIPT_DIR", tmp_path / "menu")
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    (tmp_path / "home").mkdir()
    return w.InteractiveMenu(w.ConfigManager(), None)


def test_the_menu_counts_and_hands_the_answers_on(tmp_path, monkeypatch):
    lib, menu = library(tmp_path, ".tif"), _menu(monkeypatch, tmp_path)
    link(lib / "b/_EXPORT", tmp_path / "disk/whole")
    wf = {"origin_format": "tiff", "dest_format": "jxl", "input_dir": str(lib), "conversion_type": "tiff_to_jxl", "workers": 1, "advanced_options": {}}
    assert menu._count_origin_files(wf, 6) == 4
    assert menu._count_origin_files({**wf, "input_dir": str(lib / "b/_EXPORT")}, 6) == 1            # `_EXPORT` as the folder
    cmd = lambda mode: menu.build_child_cmd("x.py", "tiff", "jxl", str(lib), None, mode, 1, wf, {}, manifest=False, quiet=True)
    assert "--links" not in cmd(6)
    f = tmp_path / "home/.jxl_photo_links.json"
    f.write_text('{"answers": []}', "utf-8")
    assert cmd(6)[cmd(6).index("--links") + 1] == str(f) and "--links" in cmd(7) and "--links" not in cmd(3)
    ns = enc.build_parser().parse_args(cmd(6)[2:])
    assert ns.links == str(f)


def test_the_menu_keeps_the_link_in_modes_6_and_7_alone(tmp_path, monkeypatch):
    lib, menu = library(tmp_path, ".tif"), _menu(monkeypatch, tmp_path)
    link(lib / "b/_EXPORT", tmp_path / "disk/whole")
    typed, seen = str(lib / "b/_EXPORT"), []
    monkeypatch.setattr(menu, "_job_pick_task", lambda *a: "archive_tiff")
    monkeypatch.setattr(menu, "_ask_folder", lambda *a, **k: typed)
    monkeypatch.setattr("builtins.input", lambda *a: "")
    monkeypatch.setattr(menu, "_wizard_mode_specific_config", lambda wf: seen.append(wf["input_dir"]))
    for mode in (6, 7, 3):
        monkeypatch.setattr(menu, "_wizard_select_mode", lambda wf, m=mode: wf.update(mode=m) or True)
        menu.new_job_flow({})
    assert [os.path.normcase(x) for x in seen] == [os.path.normcase(x) for x in (typed, typed, str((tmp_path / "disk/whole").resolve()))]


def test_the_menus_words_for_code_1_without_a_failed_file(tmp_path, monkeypatch):
    menu, said = _menu(monkeypatch, tmp_path), []
    monkeypatch.setattr(menu, "_print_error", said.append)
    wf = {"origin_format": "tiff", "mode": 6, "input_dir": "x"}
    menu._last_child_summary = {"errors": 0, "failures": [], "extras": {common.SUMMARY_BEHIND_LINKS: 2}}
    assert menu._say_direct_result(wf, "x.py", 1, 1) is False and "no file failed" in said[-1]
    menu._last_child_summary["errors"] = 1
    menu._say_direct_result(wf, "x.py", 1, 1)
    assert "some files failed" in said[-1]
    s = {**dict.fromkeys(("ok", "overwritten", "skipped", "unreadable", "errors"), 0), "extras": {}, "failures": [], "unreadable_files": [], "log": "", "dry_run": False, "failures_truncated": False}
    lines = [x for x, _ in menu._build_manifest_summary_lines([{"index": 1, "mode": 6, "source": "x", "state": "failed", "summary": s}], s, {common.SUMMARY_BEHIND_LINKS: 2, common.SUMMARY_LINKS_UNTOLD: 1}, [], [], [], 0, 0, 1, False, False)]
    from gui import summary
    r = summary.read_summary("\n".join(lines))
    assert r["behind"] == 2 and r["links_untold"] == 1
    assert summary.say({**r, "state": "partly", "exit": 1, "rows": [{"n": 1, "state": "failed", **dict.fromkeys(summary.COLUMNS, 0)}], "total": dict.fromkeys(summary.COLUMNS, 0)}, 1) == "look"      # never "empty"


# --- 11: the window ----------------------------------------------------------------------------------------

WINDOW = """import json, os, sys
from pathlib import Path
top, what, L = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.path[:0] = [str(top)]
import logging
from gui import where, quick
if what == "convert":
    from gui import library
    c = library.Listing(L)
    a = where.Answers(str(top))
    a.list({"roots": [[L, [[i.path, i.size, i.date] for i in c.items if i.name != "hidden.tif"], c.linked]]})
    r = a.place({"kinds": ["tiff"], "mode": 6, "work": "masters"})
    out = {"at": sorted(p for p, _ in r["at"]), "left": sorted(r["left"]), "auto": a.auto({"kinds": ["tiff"], "work": "masters"})["auto"]}
elif what == "copies":
    from gui import library
    c, a, out = library.Listing(L), where.Answers(str(top)), []
    a.list({"roots": [[L, [[i.path, i.size, i.date] for i in c.items], c.linked]]})
    for work, kind in (("copy:jpeg", "tiff"), ("copy:png", "tiff"), ("copy:jxl", "tiff"), ("copy:jpeg", "jpeg"), ("copy:jxl", "jpeg"), ("copy:jpeg", "jxl")):
        for mode, sub in ((6, ""), (7, "X")):
            r = a.place({"kinds": [kind], "mode": mode, "sub": sub, "work": work})
            out.append([work, kind, mode, sorted(r["at"]), sorted(r["left"]), r["subs"]])
else:
    import jxl_photo as w, jxl_tiff_encoder as enc
    logging.disable(50)
    q = quick.TREE
    q.add(L)
    q.want = {".tif", ".tiff"}
    q.promise(os.path.join(L, "ev", "_EXPORT", "X", "coming.tif"))
    ns = enc.build_parser().parse_args([L, "--mode", "6", "--sync"])
    out = {"at": sorted(p for p, _ in quick.pairs(w, enc, ns, "tiff2jxl")), "waits": enc._LINKS.waiting()["links"]}
print("##" + json.dumps(out))
"""


def _ask_window(tmp_path, what, lib):
    f = tmp_path / "window.py"
    f.write_text(WINDOW, "utf-8")
    r = subprocess.run([sys.executable, str(f), str(Path(enc.__file__).parent), what, str(lib)], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=HID, cwd=tmp_path, check=False,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert "##" in r.stdout, r.stderr[-3000:]
    return json.loads(r.stdout.split("##", 1)[1])


@pytest.mark.skipif(sys.version_info < (3, 12), reason="the window needs Python 3.12")
def test_convert_and_sync_announce_what_the_run_takes(tmp_path, plan):
    lib = tmp_path / "lib"
    x = lib / "ev/_EXPORT"
    put(x, "X/own.tif", "X/hidden.tif")
    put(lib, "zz/_EXPORT/X/out.tif")
    put(tmp_path, "disk/far.tif")
    (tmp_path / "jxls").mkdir()
    link(x / "more", tmp_path / "disk")
    link(x / "again", x / "X")
    link(lib / "zz/_EXPORT/16B_JXL", tmp_path / "jxls")
    run = [a for a, _ in plan("encoder")(lib)]
    assert run == [str(x / "X/hidden.tif"), str(x / "X/own.tif")]
    r = _ask_window(tmp_path, "convert", lib)
    assert r["at"] == [str(x / "X/own.tif")]                    # what the page left out stays out
    assert dict(r["left"]) == {str(x / "again/own.tif"): "link", str(x / "more/far.tif"): "link", str(lib / "zz/_EXPORT/X/out.tif"): "link_results"}
    assert r["auto"] == [[7, "X"]]
    r = _ask_window(tmp_path, "sync", lib)
    assert r["at"] == [str(x / "X/coming.tif"), *run]           # with one that an earlier step is still to make
    assert {Path(a).name: s for a, _, s, _ in r["waits"]} == {"more": "open", "16B_JXL": "results"}


@pytest.mark.skipif(sys.version_info < (3, 12), reason="the window needs Python 3.12")
@pytest.mark.parametrize("folder", ["16B_JXL", "JXL_jpeg", "JPEG_recovered", "16B_JXL_small"])
def test_a_copy_goes_by_the_folder_it_goes_to(tmp_path, folder):
    """Convert makes a copy of a TIFF or a JPEG by two scripts: only where the copies go counts, not where a master would."""
    lib = tmp_path / "lib"
    put(lib, *(f"{ev}/_EXPORT/X/p{e}" for ev in ("ev", "zz") for e in (".tif", ".jpg", ".jxl")))
    (tmp_path / "res").mkdir()
    link(lib / "ev/_EXPORT" / folder, tmp_path / "res")
    to = {"copy:jpeg": "JPEG_recovered", "copy:png": "JPEG_recovered", "copy:jxl": "16B_JXL_small"}
    ends = {"tiff": ".tif", "jpeg": ".jpg", "jxl": ".jxl"}
    rows = _ask_window(tmp_path, "copies", lib)
    assert len(rows) == 12
    for work, kind, mode, at, left, subs in rows:
        photo = {ev: str(lib / ev / "_EXPORT/X" / ("p" + ends[kind])) for ev in ("ev", "zz")}
        out = to[work] == folder
        assert at == [[photo[ev], str(lib / ev / "_EXPORT" / to[work])] for ev in (("zz",) if out else ("ev", "zz"))], (work, kind, mode)
        assert left == ([[photo["ev"], "link_results"]] if out else []), (work, kind, mode)
        if mode == 6 and kind != "jxl":
            assert subs == {"X": 2}                   # what lies in which folder is said of all of them


def test_the_windows_listing_has_symbolic_links_too(tmp_path, monkeypatch, plan):
    """The rights to make one are not everybody's: here Windows is asked as ever, and says of two junctions that they are symbolic links."""
    from gui import quick
    lib = library(tmp_path, ".tif")
    link(lib / "2023", tmp_path / "disk/year")
    link(lib / "2024", tmp_path / "disk/year")
    link(lib / "a/_EXPORT/more", tmp_path / "disk/tiffs")
    signs, scan = {"2024", "more"}, os.scandir

    class Entry:
        def __init__(self, e):
            self.e, self.sign = e, e.name in signs
            self.name, self.path = e.name, e.path

        def is_symlink(self):
            return self.sign or self.e.is_symlink()

        def is_dir(self, follow_symlinks=True):
            return self.e.is_dir(follow_symlinks=follow_symlinks) and not (self.sign and not follow_symlinks)

        def is_file(self, follow_symlinks=True):
            return self.e.is_file(follow_symlinks=follow_symlinks)

        def stat(self, follow_symlinks=True):
            return self.e.stat(follow_symlinks=follow_symlinks)

    class Scan:
        def __init__(self, *a):
            self.it = scan(*a)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.it.close()

        def __iter__(self):
            return map(Entry, self.it)

        close = property(lambda self: self.it.close)
    monkeypatch.setattr(os, "scandir", Scan)
    p = plan("encoder")
    run, waits = p(lib), p.waits
    assert waits == {"2023": ("open", 1), "2024": ("open", 1), "more": ("open", 1)}
    tree = quick.Tree()
    monkeypatch.setattr(quick, "TREE", tree)
    assert tree.add(str(lib)) == "" and not [d for d in tree.dirs if "2024" in d or "more" in d]
    tree.want = {".tif"}
    ns = enc.build_parser().parse_args([str(lib), "--mode", "6", "--sync"])
    assert quick.pairs(w, enc, ns, "tiff2jxl") == run and p.waits == waits
    ns = enc.build_parser().parse_args([str(lib), "--mode", "3", "--sync"])          # the other modes go through a junction alone, as Python's own search does
    assert not [a for a, _ in quick.pairs(w, enc, ns, "tiff2jxl") if "2024" in a]


def test_a_closed_folder_behind_a_link_counts_in_the_windows_look_too(tmp_path, plan, monkeypatch):
    from gui import quick
    p, lib, who, far = plan("encoder"), library(tmp_path, ".tif"), os.environ["USERNAME"], tmp_path / "far/in"
    put(far, "f.tif")
    link(lib / "a/_EXPORT/next", tmp_path / "far")
    subprocess.run(["icacls", str(far), "/deny", f"{who}:(RD)"], check=True, capture_output=True, creationflags=HID)
    try:
        run = p(lib)
        tree = quick.Tree()
        monkeypatch.setattr(quick, "TREE", tree)
        tree.add(str(lib))
        tree.want = {".tif"}
        ns = enc.build_parser().parse_args([str(lib), "--mode", "6", "--sync"])
        assert quick.pairs(w, enc, ns, "tiff2jxl") == run and p.waits == {"next": ("open", 0)}
    finally:
        subprocess.run(["icacls", str(far), "/remove:d", who], check=True, capture_output=True, creationflags=HID)


def test_a_second_run_in_one_process_begins_without_links(tmp_path, monkeypatch):
    """Also one that ends before its search."""
    lib = library(tmp_path, ".tif")
    put(lib, "a/_EXPORT/X/j.jxl", "a/_EXPORT/X/j.jpg")
    link(lib / "n/_EXPORT/X", tmp_path / "disk/tiffs")
    for mod in (enc, dec, rec, tra):
        def go(*a, mod=mod):
            monkeypatch.setattr(sys, "argv", [mod.__file__, *map(str, a)])
            with contextlib.suppress(SystemExit):
                mod.main()
        monkeypatch.setattr(mod, "_LINKS", None)
        mod._LINKS = common._RunLinks(mod._G, mod.build_parser().parse_args([str(lib), "--mode", "6"]))      # as a run of these modes leaves it
        go(tmp_path / "not there", "--mode", "3")
        assert mod._LINKS is None, mod.__name__


def test_an_answer_makes_a_count_of_the_window_out_of_date(tmp_path, monkeypatch):
    from gui import routine
    monkeypatch.setenv("JXLGUI_PRESETS", "")
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert routine._links(str(tmp_path / "x")) == {}
    f = tmp_path / ".jxl_photo_links.json"
    f.write_text("{}", "utf-8")
    a = routine._links(str(tmp_path / "x"))
    f.write_text('{"answers": []}', "utf-8")
    b = routine._links(str(tmp_path / "x"))
    assert a != b and routine.differences(a, b) == [{"k": "links"}] and routine.hard(routine.differences(a, b))
