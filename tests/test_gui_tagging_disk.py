"""photo-origin-tag as a step of Sync: a file is written only when it is known that nothing
becomes stale by it. The JXLs that no preset makes (gui/on_disk.py), the presets that can't
be asked, one file under two names, and what the user has let pass; with the real scripts,
and the last part with the stand-ins of test_gui_tagging.py."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import memory, paths, tagging  # noqa: E402
from test_gui_lines import lib  # noqa: E402,F401
from test_gui_order import FOUR, four  # noqa: E402,F401
from test_gui_routine import app, jxls, kit, look, play, real, until  # noqa: E402,F401
from test_gui_switches import switch  # noqa: E402
from test_gui_tagging import ALL6, Two, back, drive, et, exports, marked, mine, numbers, of4, offer, press, said, tag, their, with_it  # noqa: E402,F401
from test_gui_tagging import jpegs as lay_jpegs  # noqa: E402
from test_gui_today import job, needs, write_list  # noqa: E402

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows")]


# --- asked of the scripts alone: which JXL on the disk counts ------------------------------------------------------

class Asks:
    """A library of its own, and what masters_of.py says of it. One preset, for a folder of JXLs nobody has."""

    def __init__(self, kit, tmp):
        self.kit, self.lib = kit, tmp / "L"
        self.kit.presets = {}

    def preset(self, name, src, dst="", mode=7, sub="", to="NOBODY", kind="tiff", **k):
        f = self.kit.folder / f"{name}.csv"
        d, how = {"tiff": ("tiff2jxl", "jxl_tiff_encoder"), "jpeg": ("jpeg2jxl", "transcode_lossless"), "jxl": ("jxl2jxl", "jxl_recompressor")}[kind]
        write_list(f, [(src, dst, mode, d, sub, to)])
        self.kit.presets[name] = job(kind, "jxl", f, how, **k)
        self.kit.save()

    def file(self, rel, age=100, data=b"some photo"):
        f = self.lib / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        os.utime(f, (time.time() - age,) * 2)
        return f

    def tiff(self, rel, age=100):
        import numpy as np
        f = self.file(rel)
        tifffile.imwrite(f, np.full((8, 8, 3), len(rel), np.uint16), photometric="rgb")
        os.utime(f, (time.time() - age,) * 2)
        return f

    def says(self):
        out = subprocess.run([sys.executable, str(ROOT / "gui" / "masters_of.py"), str(self.kit.folder)], capture_output=True, env=paths.toolkit_env(paths.logs_dir(), str(self.kit.folder)))
        d = json.loads(out.stdout.decode("utf-8").splitlines()[-1])
        assert "files" in d, d
        self.bad, self.past = d["bad"], d["past"]
        self.doubt = {os.path.normcase(str(Path(p).relative_to(self.lib))): x["doubt"] for x in d["files"].values() for p in x["paths"] if os.path.normcase(p).startswith(os.path.normcase(str(self.lib)))}
        return {os.path.normcase(str(Path(p).relative_to(self.lib))): x["s"] for x in d["files"].values() for p in x["paths"] if os.path.normcase(p).startswith(os.path.normcase(str(self.lib)))}


@pytest.fixture
def asks(kit, tmp_path, monkeypatch):                # noqa: F811
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    return Asks(kit, tmp_path)


T = "2024/Kyoto/_EXPORT/T_TIFF"
# Where the modes put the JXL of T/deep/NAME.tif, and where nobody looks for it.
OF_A_TIFF = {"0 and 8": f"{T}/deep/m08.jxl", "1": f"{T}/deep/converted_jxl/m1.jxl", "2, from its folder": f"{T}/m2.jxl", "2, from the library": "m2b.jxl", "3": f"{T}/deep/JXL_16bits/m3.jxl",
             "4": f"{T}/deep_JXL/m4.jxl", "5": f"{T}/JXL_16bits/m5.jxl", "6 and 7": "2024/Kyoto/_EXPORT/16B_JXL/deep/m6.jxl", "6, own name": "2024/Kyoto/_EXPORT/my masters/deep/m6b.jxl", "capitals": f"{T}/deep/CAPS.JXL",
             "a page": f"{T}/deep/pages_page1.jxl"}


@needs
def test_a_jxl_that_no_preset_makes(asks):
    asks.preset("MASTERS", asks.lib / "2024", mode=6)
    for f in OF_A_TIFF.values():
        name = Path(f).stem.replace("_page1", "")
        asks.tiff(f"{T}/deep/{name}.tif")
        asks.file(f, 50)
    asks.tiff(f"{T}/deep/older.tif"), asks.file(f"{T}/deep/older.jxl", 200)                      # older than its TIFF: stale already
    asks.tiff(f"{T}/deep/packed.tif"), asks.file(f"{T}/deep/packed.jxl", 50, b"\0\0\0\x0cJXL \r\n\x87\n\0\0\0\x08jbrd")      # a JPEG's
    asks.tiff(f"{T}/deep/far.tif"), asks.file("2025/Osaka/_EXPORT/T_TIFF/deep/far.jxl", 50)           # another photo's
    asks.tiff(f"{T}/deep/none.tif")
    got = asks.says()
    want = {Path(f).stem.replace("_page1", "").lower(): "lone" for f in OF_A_TIFF.values()} | dict.fromkeys(("older", "packed", "far", "none"), "none")
    assert {Path(k).stem: v for k, v in got.items()} == want and asks.bad == {}


@needs
def test_a_jxl_of_any_jpeg_in_the_same_export(asks):
    j = "2024/Kyoto/_EXPORT/JPG_only"
    asks.preset("JPEG", asks.lib / "2024/Kyoto/_EXPORT/JPG_only", asks.lib / "2024/Kyoto/_EXPORT/NEW", mode=2, to="", kind="jpeg")
    for name, at in {"beside": f"{j}/a b/beside.jxl", "flat": "2024/Kyoto/_EXPORT/JXL_jpeg/flat.jxl", "deep": "2024/Kyoto/_EXPORT/x/y/z/deep.JXL", "older": f"{j}/older.jxl", "above": "2024/above.jxl"}.items():
        asks.file(f"{j}/a b/{name}.jpg")
        asks.file(at, 200 if name == "older" else 50)
    asks.file(f"{j}/a b/far.jpg"), asks.file("2025/Osaka/_EXPORT/JXL_jpeg/far.jxl", 50)
    asks.file(f"{j}/a b/none.JPEG")
    assert {Path(k).stem: v for k, v in asks.says().items()} == {**dict.fromkeys(("beside", "flat", "deep", "older", "above"), "lone"), "far": "none", "none": "none"}


@needs
def test_what_presets_make_is_theirs(asks):
    """Its own JXL is "there" (the option may reach it), the copies of it say nothing of the TIFF."""
    asks.preset("MASTERS", asks.lib / "2024", mode=6, to="MASTERS_JXL")
    asks.preset("COPIES", asks.lib / "2024", mode=7, sub="MASTERS_JXL", to="COPIES_JXL", kind="jxl")
    e = "2024/Kyoto/_EXPORT"
    asks.tiff(f"{T}/made.tif"), asks.file(f"{e}/MASTERS_JXL/made.jxl", 50), asks.file(f"{e}/COPIES_JXL/made.jxl", 40)
    asks.tiff(f"{T}/copy.tif"), asks.file(f"{e}/COPIES_JXL/copy.jxl", 40)
    asks.tiff(f"{T}/both.tif"), asks.file(f"{e}/MASTERS_JXL/both.jxl", 50), asks.file(f"{T}/both.jxl", 50)      # and one that nobody makes again
    assert {Path(k).stem: v for k, v in asks.says().items()} == {"made": "there", "copy": "none", "both": "lone"}
    letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
    asks.preset("AWAY", asks.lib / "2024/Kyoto/_EXPORT/T_TIFF", f"{letter}:\\out", mode=2, to="")      # one that nobody can tell of beside it: its master is there all the same, but the option must not reach it
    assert {Path(k).stem: v for k, v in asks.says().items()} == {"made": "there", "copy": "unknown", "both": "lone"} and asks.bad == {"AWAY": ["tiff", "jxls", f"{letter}:"]}
    assert {Path(k).stem: v for k, v in asks.doubt.items()} == {"made": True, "copy": True, "both": True}      # (tagging.py: _kept_by)


@needs
def test_a_folder_on_the_way_that_nobody_can_read(asks, tmp_path):
    """A folder of JXLs beside the photos that leads to a disk that is away."""
    import _winapi
    asks.preset("MASTERS", asks.lib / "2024", mode=6)
    asks.preset("JPEG", asks.lib / "2024/Kyoto/_EXPORT/JPG_only", asks.lib / "2024/Kyoto/_EXPORT/NEW", mode=2, to="", kind="jpeg")
    asks.tiff(f"{T}/a.tif"), asks.file("2024/Kyoto/_EXPORT/JPG_only/j.jpg")
    asks.tiff("2024/Osaka/_EXPORT/T_TIFF/b.tif")
    assert set(asks.says().values()) == {"none"}
    (tmp_path / "disk").mkdir()
    _winapi.CreateJunction(str(tmp_path / "disk"), str(asks.lib / "2024" / "Kyoto" / "_EXPORT" / "elsewhere"))
    (tmp_path / "disk").rmdir()
    assert {Path(k).stem: v for k, v in asks.says().items()} == {"a": "unknown", "j": "unknown", "b": "none"}
    (asks.lib / "2024/Kyoto/_EXPORT/x/y").mkdir(parents=True)                                   # deeper no mode puts it, but of a JPEG any place in the export folder counts
    os.rename(asks.lib / "2024/Kyoto/_EXPORT/elsewhere", asks.lib / "2024/Kyoto/_EXPORT/x/y/elsewhere")
    assert {Path(k).stem: v for k, v in asks.says().items()} == {"a": "none", "j": "unknown", "b": "none"}


@needs
def test_one_file_with_two_names(asks):
    """A hard link: by its number on the disk it is one file, and the worse of both states holds."""
    asks.preset("MASTERS", asks.lib / "2024", mode=6, to="M")
    f = asks.tiff(f"{T}/a.tif")
    g = asks.lib / "2024/Osaka/_EXPORT/T_TIFF/other name.tif"
    g.parent.mkdir(parents=True)
    os.link(f, g)
    assert set(asks.says().values()) == {"none"}
    asks.file("2024/Kyoto/_EXPORT/M/a.jxl", 50)
    assert set(asks.says().values()) == {"there"}


def test_two_ways_that_only_the_disk_knows(tmp_path):
    """Two places with one number and one name (a share whose other name nobody can follow) become one."""
    from gui import masters_of
    f = tmp_path / "a.tif"
    f.write_bytes(b"x")
    files = {str(f): {"s": "none", "by": [["A", 1, "none"]], "paths": [str(f)]}, "\\\\nas\\a.tif": {"s": "there", "by": [["B", 1, "there"]], "paths": [str(tmp_path / "." / "a.tif")]}}
    made = {"\\\\nas\\a.tif": {"M"}}
    masters_of.by_number(files, made)
    assert files == {str(f): {"s": "there", "by": [["A", 1, "none"], ["B", 1, "there"]], "paths": [str(f), str(tmp_path / "a.tif")], "doubt": False}} and made == {str(f): {"M"}}


# --- in the window, with the real program: packed JPEGs, wherever and by whomever -----------------------------------------

@pytest.fixture
def two(mine, kit, tmp_path):                        # noqa: F811
    return Two(mine, kit, tmp_path)


class Packed:
    """Three JPEGs of a RAW, packed by the preset PACK; then JPEG is to read them, into another folder."""

    def __init__(self, a, kit, tmp):                 # noqa: F811
        from PIL import Image
        self.app, self.kit, self.tmp, self.e = a, kit, tmp, kit.lib / "2024" / "Kyoto [final]" / "_EXPORT"
        shutil.rmtree(self.e / "JPG_only")
        self.jpegs = [self.e / "JPG_only" / n for n in ("p1.jpg", "p2.JPG", "sub 写真/p3.jpeg")]
        for n, f in enumerate(self.jpegs):
            f.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (64, 48), (n * 60, 90, 200)).save(f, "JPEG", quality=92)
            (self.e.parent / f"{f.stem}.raf").write_bytes(b"raw")
        self.steps = ["PACK", "JPEG"]
        self.kit.presets = {}
        self.list("JPEG", self.e / "JPG_only", self.e / "JXL_new")

    def list(self, name, src, dst, mode=2):
        write_list(self.kit.folder / f"{name}.csv", [(src, dst, mode, "jpeg2jxl", "", "")])
        self.kit.presets[name] = job("jpeg", "jxl", self.kit.folder / f"{name}.csv", "transcode_lossless")
        self.read()

    def read(self):
        self.kit.save()
        (self.kit.folder / "today_steps.json").write_text(json.dumps({"schema": 1, "steps": [{"preset": n} for n in self.steps if n in self.kit.presets]}), "utf-8")
        self.app.today.read()
        self.app.today.settle()

    def pack(self, dst, mode=2):
        self.list("PACK", self.e / "JPG_only", dst, mode)
        look(self.app, ("PACK",))
        assert press(self.app, ("PACK",), yes=False)["word"] == "good"
        self.made = {f: next(j for d in (self.kit.lib, self.tmp / "disk") if d.exists() for j in d.rglob("*.jxl") if j.stem == f.stem) for f in self.jpegs}

    def look_and_press(self):
        look(self.app, ("JPEG",))
        t = tag(self.app)
        return t, press(self.app, ("JPEG",))

    def still_of_them(self):
        """Each JXL gives back exactly the JPEG there is, byte for byte, by djxl."""
        return all(back(j, self.tmp) == f.read_bytes() for f, j in self.made.items())


@pytest.fixture
def packed(mine, kit, tmp_path):                     # noqa: F811
    return Packed(mine, kit, tmp_path)


@needs
@with_it
@pytest.mark.parametrize("how", ["by Convert, beside", "by Convert, another folder of the export", "list gone, a step", "list gone, no step", "off", "drive away", "junction"])
def test_a_packed_jpeg_is_never_written(packed, kit, tmp_path, how):                            # noqa: F811
    letter = None
    try:
        if how == "drive away":
            letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
            (tmp_path / "disk").mkdir()
            drive(letter, tmp_path / "disk")
        packed.pack(*{"by Convert, beside": ("", 8), "drive away": (f"{letter}:\\packed", 2)}.get(how, (packed.e / "PACKED", 2)))
        if letter:
            drive(letter)
        elif how.startswith("by Convert"):
            del kit.presets["PACK"]
        elif how.startswith("list gone"):
            (kit.folder / "PACK.csv").unlink()
            packed.steps = ["PACK", "JPEG"] if how.endswith("a step") else ["JPEG"]
        elif how == "junction":
            import _winapi
            _winapi.CreateJunction(str(packed.e.parent), str(tmp_path / "way"))
            packed.list("JPEG", tmp_path / "way" / "_EXPORT" / "JPG_only", packed.e / "JXL_new")
        packed.read()
        if how == "off":
            switch(packed.app, "PACK")
        was = {f: f.read_bytes() for f in packed.jpegs}
        packed.app.call("origin", {"do": "options", "again": True})
        t, r = packed.look_and_press()
        assert t["mark"] == "" and t["by"]["JPEG"]["n"]["write"] == t["by"]["JPEG"]["n"]["redo"] == 0 and sum(t["by"]["JPEG"]["n"].values()) == 3, t
        assert {f: f.read_bytes() for f in packed.jpegs} == was and packed.still_of_them()
        assert [b[1:2] + b[3:4] for b in t["bad"]] == {"list gone, a step": [["list", True]], "list gone, no step": [["list", False]], "drive away": [["jxls", True]]}.get(how, [])
    finally:
        if letter and os.path.exists(letter + ":\\"):
            drive(letter)


@needs
@with_it
def test_a_jxl_that_came_beside_a_jpeg_after_the_look(packed, kit):                             # noqa: F811
    look(packed.app, ("JPEG",))
    assert offer(packed.app, ("JPEG",))["jpegs"] == 3
    f = packed.jpegs[0]
    subprocess.run([paths.tool("cjxl"), str(f), str(f.with_suffix(".jxl")), "--lossless_jpeg=1"], check=True, capture_output=True)
    was = f.read_bytes()
    r = press(packed.app, ("JPEG",))
    assert (r["tag"]["done"], r["tag"]["late"]) == (2, 1) and f.read_bytes() == was, r


# --- TIFFs: a preset that is no step, and a master that nobody makes again ---------------------------------------------

Y = ("2024", "2025")


@needs
@with_it
@pytest.mark.parametrize("how", ["no step", "off", "a line off", "refused"])
def test_the_option_reaches_no_master_that_no_run_makes_again(two, kit, how):                   # noqa: F811
    """It says that those JXLs are made again: true only of steps and lines that are on."""
    two.lay([(kit.lib / y, "", 7, "TIFF16", "16B_JXL") for y in Y], [(kit.lib / y, "", 7, "TIFF16", "SECOND_JXL") for y in Y])
    two.made()
    two.app.call("origin", {"do": "options", "again": True})
    look(two.app, ("SECOND",))
    assert tag(two.app)["by"]["SECOND"]["n"]["redo"] == 3
    if how == "no step":
        two.to("SECOND")
    elif how == "refused":
        kit.presets["MASTERS"]["last_expert_flags"] = "--delete-source"
        kit.save()
        two.to("MASTERS", "SECOND")
    else:
        switch(two.app, "MASTERS", *(["2025"] if how == "a line off" else []))
    look(two.app, ("SECOND",))
    n = tag(two.app)["by"]["SECOND"]["n"]
    assert (n["there"], n["redo"]) == ((1, 2) if how == "a line off" else (3, 0)), n


@needs
@with_it
@pytest.mark.parametrize("how", ["list", "drive"])
def test_an_old_preset_does_not_hold_the_others_back(two, kit, how):                             # noqa: F811
    """MASTERS is no step any more, and its list is gone, or its library was on a drive that is no more. The
    masters it left in 2024 are found on the disk; 2025 is written."""
    two.lay([(kit.lib / "2024", "", 7, "TIFF16", "16B_JXL")], [(kit.lib / y, "", 7, "TIFF16", "SECOND_JXL") for y in Y])
    two.made()
    made = jxls(kit)
    assert len(made) == 2
    if how == "list":
        (kit.folder / "MASTERS.csv").unlink()
    else:
        letter = next(c for c in "RQPONM" if not os.path.exists(c + ":\\"))
        write_list(kit.folder / "MASTERS.csv", [(f"{letter}:\\2024", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    two.to("SECOND")
    two.app.call("origin", {"do": "options", "again": True})                                   # not even then: nobody makes them again
    look(two.app, ("SECOND",))
    t = tag(two.app)
    assert t["bad"] == [["MASTERS", "list" if how == "list" else "away", "MASTERS.csv" if how == "list" else f"{letter}:", False, "tiff"]], t
    assert {k: v for k, v in t["by"]["SECOND"]["n"].items() if v} == {"there": 2, "write": 1}, t
    r = press(two.app, ("SECOND",))
    a, b, c = exports(kit)
    assert r["tag"]["done"] == 1 and said(c) and not said(a) and not said(b) and all(jxls(kit)[k] == v for k, v in made.items())
    two.to("MASTERS", "SECOND")                                                                 # the same preset as a step: nothing at all
    a.unlink(), next(kit.lib.rglob("16B_JXL/a.jxl")).unlink()
    assert two.nothing_for("SECOND")["bad"][0][3] is True


@needs
@with_it
def test_a_master_with_a_new_date_only_that_no_preset_makes(two, kit):                          # noqa: F811
    """A library copied back: the bytes of the TIFF are the old ones, so its master is up to date, by the sum in it."""
    two.lay([(kit.lib / y, "", 7, "TIFF16", "16B_JXL") for y in Y], [(kit.lib / y, "", 7, "TIFF16", "SECOND_JXL") for y in Y])
    two.made()
    del kit.presets["MASTERS"]
    kit.save()
    two.to("SECOND")
    a, b, c = exports(kit)
    os.utime(a, (time.time() + 9,) * 2)
    tifffile.imwrite(b, tifffile.imread(b) + 7, photometric="rgb", software="Capture One")
    os.utime(b, (time.time() + 9,) * 2)
    look(two.app, ("SECOND",))
    assert {k: v for k, v in tag(two.app)["by"]["SECOND"]["n"].items() if v} == {"there": 2, "write": 1}
    r = press(two.app, ("SECOND",))
    assert r["word"] == "good" and r["tag"]["done"] == 1, r
    assert [bool(said(f)) for f in (a, b, c)] == [False, True, False]


# --- an error that the look could not foresee ---------------------------------------------------------------------------

def waits(their):
    r = of4(their)
    return r["asks"] and [i["name"] for i in r["asks"]["items"]]


def goes(their, do="tag_go"):
    their.app.call("routine", {"do": do})
    until(lambda: not their.app.today.busy)
    return their.app.today.public()["routine"]


def test_what_was_let_pass_is_not_asked_about_again(their, play):                               # noqa: F811
    their.say(fail=["a2025.tif"], why="check")
    assert waits(their) == ["a2025.tif"]
    goes(their, "stop")                                                                         # that is no yes
    look(their.app, FOUR)
    assert waits(their) == ["a2025.tif"] and goes(their)["word"] == "look"
    look(their.app, FOUR)
    t = tag(their.app)
    assert t["by"]["MASTERS"]["n"]["failed"] == 1 and [(i["name"], i["code"]) for i in t["failed"]] == [("a2025.tif", "check")] and t["by"]["MASTERS"]["n"]["write"] == 5
    r = of4(their)
    assert not r["asks"] and r["word"] == "good" and r["tag"]["n"] == r["tag"]["done"] == 5      # what is said is what is written
    f = next(play.lib.rglob("a2025.tif"))
    f.write_bytes(b"exported anew")                                                             # another file now: once more, from the beginning
    look(their.app, FOUR)
    assert tag(their.app)["by"]["MASTERS"]["n"]["write"] == 6 and waits(their) == ["a2025.tif"]
    goes(their)


def test_what_may_go_the_next_time_is_tried_again_without_a_question(their):
    """Open in another program: it is offered again, and when it fails again only the end says it."""
    their.say(fail=["a2025.tif"])
    assert waits(their) == ["a2025.tif"]
    goes(their)
    look(their.app, FOUR)
    assert tag(their.app)["by"]["MASTERS"]["n"]["write"] == 6
    their.say(fail=["a2025.tif", "b2026.tif"])
    assert waits(their) == ["b2026.tif"]                                                        # a new one is asked about
    r = goes(their)
    assert r["tag"]["failed"] == 2 and r["word"] == "look"
    their.say()
    look(their.app, FOUR)
    r = of4(their)
    assert r["tag"]["done"] == 6 and r["word"] == "good" and not memory.public()["wait"]


def test_another_program_may_write_what_this_one_could_not(their, play):                         # noqa: F811
    their.say(fail=["a2025.tif"], why="check")
    waits(their), goes(their)
    their.file.write_text(their.file.read_text("utf-8") + "# newer", "utf-8")
    their.app.call("origin", {"do": "allow", "sha": their.app.call("origin", {})["sha"]})
    look(their.app, FOUR)
    assert tag(their.app)["by"]["MASTERS"]["n"]["write"] == 6


@pytest.mark.parametrize("text", [3, {"passed": 3}, {"passed": {"x": 3}}, {"passed": {"x": {"path": 1}}}])
def test_a_kept_word_that_nobody_can_read_is_none(their, text):
    f = tagging.file()
    d = json.loads(f.read_text("utf-8"))
    for here in d["folders"].values():
        here[""] = text
    f.write_text(json.dumps(d), "utf-8")
    assert their.app.today.tag.passed() == {}
    their.say(fail=["a2025.tif"], why="check")
    assert waits(their) == ["a2025.tif"] and goes(their)["word"] == "look" and len(their.app.today.tag.passed()) == 1


def test_written_and_nobody_says_so(their, play):                                                 # noqa: F811
    """Its answer can't be used: what has changed is told from what was not reached."""
    their.say(mute=True)
    look(their.app, FOUR)
    their.say()
    look(their.app, FOUR)
    their.say(mute=True)
    r = of4(their)
    assert r["over"]["key"] == "over.tag_ended" and (r["tag"]["unsure"], r["tag"]["left"], r["tag"]["done"]) == (6, 0, 0) and their.written() == sorted(ALL6)
    h = next(x for x in memory.public()["runs"] if x["task"] == tagging.NAME)
    assert h["tag"]["unsure"] == 6 and h["state"] == "stopped"


# --- which files, and what it costs ---------------------------------------------------------------------------------------

def test_the_names_behind_the_number(their, play):                                                # noqa: F811
    lay_jpegs(their, "j2024.jpg")
    their.states["a2024.tif"] = "there"
    look(their.app, FOUR)
    for names in (FOUR, ("MASTERS",), ("JPEG",), ("SRGB",)):
        got, o = their.app.call("tag_names", {"steps": list(names)}), offer(their.app, names)
        assert len(got["items"]) == (o["tiffs"] + o["jpegs"] if o else 0) and got["mark"] == (o["mark"] if o else "")
    got = their.app.call("tag_names", {"steps": list(FOUR)})
    of4(their)
    assert sorted(i["name"] for i in got["items"]) == sorted(their.written() + marked(their)) and got["items"][0]["why"] == "Source: RAW"
    assert their.app.call("tag_names", {})["items"] == []


def test_three_thousand_rows_are_worked_out_once(their, monkeypatch):
    t = their.app.today.tag
    row = t.looks()["MASTERS"]["items"][0]
    t._store(lambda here: here["MASTERS"].update(items=[{**row, "path": f"D:\\{n:04}.tif", "at": f"d:\\{n:04}.tif"} for n in range(3000)]))
    asked, offers = [], tagging.Tag.offer
    monkeypatch.setattr(tagging.Tag, "offer", lambda s, names=None: (asked.append(1), offers(s, names))[1])
    first = tag(their.app)
    n = len(asked)
    assert first["by"]["MASTERS"]["n"]["write"] == 3000 and n and len(json.dumps(first)) < 60000
    for _ in range(20):
        assert tag(their.app) == first
    assert len(asked) == n
    their.app.call("origin", {"do": "options", "again": True})                                    # and anew as soon as something is another
    assert tag(their.app)["again"] and len(asked) > n
