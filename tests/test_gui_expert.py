"""The choices that came with round Y2 (gui/engine.py: sharpening; gui/convert.py; gui/ways.py: clean_mark; where.py: marks):
each beside what the scripts themselves make with the same words.

  own sharpening     one value, "own_RADIUS_AMOUNT_THRESHOLD": JPEG, PNG and JXL as the scripts make them, and as Compare shows it;
                     what is no number, or beyond what is offered: never handed on; "For print" after it: none of its numbers is left
  turned photos      all eight marks, in full size and smaller: upright, without a mark; else as the camera wrote them;
                     the menu's own setting holds until one of the two is chosen
  no small preview   one page instead of two, the same photo; open beside its JXL it is known as one that came back
  export folders     four names, in the modes 6 and 7, from TIFFs and from JXLs: as the scripts with --export-marker, by the page and by
                     the command; the names to choose from; what was made there is no photo; the menu's own name is heard;
                     History brings it back; a name no folder can have is refused
  a routine, a list  can carry none of them: not offered
  a scan saved again names an editor and no camera: named, where it would lose something; never where it would not
  twins              a photo left out for another of its name in its folder is in History by name, and waits for nothing
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace as N

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import calls, convert, engine, make, memory, paths, results, toolkit, ways, where  # noqa: E402
from test_gui_command import mine, only, same, shown  # noqa: E402, F401
from test_gui_more import alike, look  # noqa: E402
from test_gui_ways import FLAT, NAME, always_four, app, ask, files, go, opened, photos, picture, run, until  # noqa: E402, F401

pytestmark = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")
OWN = "own_1.2_150_4"
WORDS = ["--sharpen", "screen", "--sharpen-sigma", "1.2", "--sharpen-gain", "1.5", "--sharpen-threshold", "0.03137"]


# --- one's own sharpening ---------------------------------------------------------------------------------

@pytest.mark.parametrize("given,is_", [
    ("none", "none"), ("screen", "screen"), ("print", "print"), (OWN, OWN), ("own_0.8_60_0", "own_0.8_60_0"), ("own_3.24_77_0", "own_3.24_77_0"),
    ("own_80_60_0", "own_10_60_0"), ("own_0_0_0", "own_0.3_1_0"), ("own_1_900_99", "own_1_300_50"), ("own_1.234_60.4_2.6", "own_1.23_60_3"),
    ("own_x", "none"), ("own_1_60", "none"), ("own_1_-60_0", "none"), ("own_1_60_0_5", "none"), ("own_1_60_0\n", "none"), ("own_1e3_60_0", "none"), ("own_nan_60_0", "none"),
    ("own_1_60_0 --overwrite", "none"), ("", "none"), (None, "none"), (3, "none"), (["own_1_60_0"], "none"), ("Print", "none")])
def test_the_one_value(given, is_):
    assert engine.sharpening(given) == is_ == engine.sharpening(is_)
    assert convert.clean_options("phone", {"sharpen": given})["sharpen"] == is_
    engine.check(["x", *engine.sharpen_opts(given)])


def test_the_words_of_it():
    assert engine.sharpen_opts(OWN) == WORDS
    assert engine.sharpen_opts("print") == ["--sharpen", "print"] and engine.sharpen_opts("none") == []
    j = N(kind="jxl", w=900, h=600, treat="")
    for task, o in (("srgb", {"format": "jpeg"}), ("phone", {"format": "png"}), ("light", {"format": "jxl"})):
        words = lambda v: convert.steps(task, convert.clean_options(task, {**o, "sharpen": v}), j)[-1][1]
        assert " ".join(WORDS) in " ".join(words(OWN)) and not any("sharpen-" in x for v in ("print", "none") for x in words(v))


@pytest.mark.parametrize("o", [{"format": "jpeg", "quality": 95, "long": 0}, {"format": "png", "bits": 16, "long": 400}, {"format": "jxl", "d": 0, "e": 1, "long": 400}], ids=lambda o: o["format"])
def test_as_the_scripts_and_as_compare(app, tmp_path, o):  # noqa: F811
    rng = np.random.default_rng(1)
    a = np.clip(picture(3, shape=(420, 640, 3)).astype(int) // 2 + rng.integers(0, 9000, (420, 640, 3)), 0, 65535).astype(np.uint16)
    t = tmp_path / "t"
    t.mkdir()
    tifffile.imwrite(t / "a.tif", a, photometric="rgb", software="Capture One")
    run(engine.ENCODER, t, t / "x", "--mode", 0, "--distance", 0, "--effort", 1)
    opened(app, t / "x")
    more, size = {"kinds": ["jxl"], "opts": {**o, "sharpen": OWN}}, ["--resize-long", 400] if o["long"] else []
    f = Path(go(app, "phone", None, **more)[1]["folder"])
    if o["format"] == "jxl":
        run(engine.RECOMPRESSOR, t / "x", tmp_path / "ref", "--mode", 0, "--distance", 0, "--effort", 1, "--output-icc", "sRGB", "--jbrd-policy", "convert", "--no-preflight", "--on-downgrade", "convert", *size, *WORDS)
        p = app.compare.open(app.col.items[0], None, (400, OWN))
        shows, _ = look(p.plain)
        assert np.array_equal(shows, look(f / "a.jxl")[0]) and p.id.endswith("@400-" + OWN)
        q = app.compare.open(app.col.items[0], None, (400, "screen"))
        assert not np.array_equal(look(q.plain)[0], shows)
    else:
        run(engine.TRANSCODER, t / "x", tmp_path / "ref", "--mode", 0, "--force-convert", "--decode", "--format", o["format"], "--to-srgb",
            *(["--quality", 95] if o["format"] == "jpeg" else ["--bit-depth", 16]), *size, *WORDS)
    made, ref = next(f.glob("a.*")), next((tmp_path / "ref").glob("a.*"))
    assert alike(made, ref)
    assert memory.runs()[-1]["opts"]["sharpen"] == OWN and "Your own" not in str(memory.runs()[-1])


# --- turned photos ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("long", [0, 320])
@pytest.mark.parametrize("settings", ["original", "upright"])
def test_all_eight_turns(mine, tmp_path, long, settings):  # noqa: F811
    from PIL import Image, ImageOps
    a = Image.fromarray((picture(2, shape=(300, 480, 3)) >> 8).astype(np.uint8))
    t = tmp_path / "t"
    t.mkdir()
    for n in range(1, 9):
        x = a.getexif()
        x[274] = n
        a.save(t / f"{n}.jpg", quality=97, subsampling=0, exif=x)
    mine.settings.write_text(json.dumps({"jxl_jpeg_transcoder": {"JPEG_ORIENTATION": settings}}), "utf-8")
    app = mine()
    assert app.about["turned"] == settings
    opened(app, t)
    for turned in ("", "original", "upright"):
        o = {"format": "jpeg", "quality": 97, "long": long, "sharpen": "none", "turned": turned}
        p, r = go(app, "phone", None, kinds=["jpeg"], opts=o)
        assert r["ok"] == 8, r["failed"]
        assert [m[0] for m in p["menu"]] == (["upright"] if settings == "upright" and not turned else [])      # what is chosen here holds, and the menu's is not said
        up = (turned or settings) == "upright"
        for n in range(1, 9):
            with Image.open(Path(r["folder"]) / f"{n}.jpg") as got, Image.open(t / f"{n}.jpg") as was:
                assert got.getexif().get(274, 1) == (1 if up else n), (n, turned)
                if up:                                            # ... and nothing is left to turn
                    want = ImageOps.exif_transpose(was)
                    assert got.size == tuple(round(v * (long / max(want.size) if long else 1)) for v in want.size)
                    d = np.abs(np.asarray(got.convert("RGB")).astype(int) - np.asarray(want.convert("RGB").resize(got.size)))
                    assert d.mean() < 4, (n, d.mean())
                else:
                    assert (got.size[0] > got.size[1]) is True
        shutil.rmtree(r["folder"])


def test_only_a_jpeg_asks_for_it():
    j = N(kind="jxl", w=9, h=9, treat="")
    for f, on in (("jpeg", True), ("png", False), ("jxl", False)):
        o = convert.clean_options("phone", {"format": f, "turned": "upright"})
        assert ("--jpeg-orientation" in convert.steps("phone", o, j)[-1][1]) is on and o["turned"] == ("upright" if on else "")
    assert convert.clean_options("phone", {"format": "jpeg", "turned": "x"})["turned"] == ""


# --- the TIFF without its small preview -------------------------------------------------------------------------

def test_a_tiff_without_its_small_preview(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    shutil.copy(photos / "top.tif", t / "a.tif"), shutil.copy(photos / "TIFF/deep/scan.tif", t / "scan.tif")
    small = (picture(5, np.uint8)[::2, ::2]).copy()
    for name, soft in (("own", "Capture One"), ("three", "SilverFast 8")):
        with tifffile.TiffWriter(t / f"{name}.tif") as w:
            w.write(picture(6), photometric="rgb", software=soft)
            w.write(small, photometric="rgb", subfiletype=1)
            if name == "three":
                w.write(picture(8, shape=(90, 120)), photometric="minisblack")
    run(engine.ENCODER, t, t / "x", "--mode", 0, "--distance", 0, "--effort", 1)
    assert (t / "x/own.jxl").exists() and not list((t / "x").glob("own_*"))
    opened(app, t / "x")
    made = {}
    for v in ("", "no"):
        r = go(app, "tiff", None, kinds=["jxl"], opts={"preview": v})[1]
        assert r["ok"] == 4 and r["failed_n"] == 0
        made[v] = t / f"back{v}"
        os.replace(r["folder"], made[v])
    with tifffile.TiffFile(made[""] / "a.tif") as x, tifffile.TiffFile(made["no"] / "a.tif") as y:
        assert (len(x.pages), len(y.pages)) == (2, 1) and np.array_equal(x.pages[0].asarray(), y.pages[0].asarray())
    # The first TIFF had a small picture of its own, as Capture One writes it: the decoder makes that one anew, but not here. The
    # infrared page of a scan is no small picture; its thumbnail, a JXL of its own, is one.
    count = lambda k, n: len(tifffile.TiffFile(made[k] / f"{n}.tif").pages)
    assert [(count("", n), count("no", n)) for n in ("own", "scan", "three")] == [(2, 1), (2, 2), (3, 2)]
    # Beside its JXL it is known as one that came back; and made a JXL again, it is the same master.
    for n in ("a", "own", "three"):
        shutil.copy2(made["no"] / f"{n}.tif", t / "x")
    opened(app, t / "x")
    q = {"task": "masters", "kinds": ["tiff", "jxl"], "opts": {"d": 0, "e": 1, "verify": False}, "way": None}
    until(lambda: not app.call("plan", q)["reading"])
    assert sorted(app.col.by_id[k].name for k in results.of(app.col)) == ["a.tif", "own.tif", "three.tif"]
    run(engine.ENCODER, made["no"] / "a.tif", t / "again", "--mode", 0, "--distance", 0, "--effort", 1)
    assert np.array_equal(look(t / "again/a.jxl")[0], look(t / "x/a.jxl")[0])


def test_that_the_small_page_is_out_is_no_news(app, tmp_path):  # noqa: F811
    """What was asked for is not told as something that is missing; whatever else is missing is."""
    t = tmp_path / "l"
    t.mkdir()
    small, ir = picture(5, np.uint8)[::2, ::2].copy(), picture(8, shape=(90, 120))
    P, S, G = {"photometric": "rgb"}, {"photometric": "rgb", "subfiletype": 1}, {"photometric": "minisblack"}
    for name, soft, pages in (("own", "Capture One", [(picture(6), P), (small, S)]), ("three", "SilverFast 8", [(picture(6), P), (small, S), (ir, G)]), ("dxo", "DxO PureRAW 6", [(picture(6), P), (small, P)]),
                              ("scan", "SilverFast 8", [(picture(7), P), (ir, G)]), ("noir", "SilverFast 8", [(picture(7), P), (ir, G)]), ("both", "SilverFast 8", [(picture(7), P), (small, S), (ir, G)]), ("plain", "Capture One", [(picture(7), P)])):
        with tifffile.TiffWriter(t / f"{name}.tif") as w:
            for a, k in pages:
                w.write(a, software=soft, **k)
    run(engine.ENCODER, t, t / "x", "--mode", 0, "--distance", 0, "--effort", 1)
    (t / "x/noir_page1.jxl").unlink(), (t / "x/both_page2.jxl").unlink()              # their infrared pages are gone
    opened(app, t / "x")
    for v, names in (("no", {"noir.jxl", "both.jxl"}), ("", {"noir.jxl", "both.jxl"})):
        p, r = go(app, "tiff", None, kinds=["jxl"], opts={"preview": v})
        assert r["ok"] == 7 and {n["name"] for n in r["notes"]} == names, [(n["name"], n["why"]) for n in r["notes"]]
        assert {i["name"] for i in memory.items(memory.runs()[-1]["id"])} == names and {i["name"] for i in app.call("history", {})["wait"]} == names
        assert p["tiff"]["paged"] == 3                                    # three, scan, dxo: of these a second page stays, and the panel says so
        with tifffile.TiffFile(Path(r["folder"]) / "dxo.tif") as x:
            assert len(x.pages) == 2                                      # (nothing in it says that it is a small picture: never left out by guess)
        with tifffile.TiffFile(Path(r["folder"]) / "own.tif") as x:
            assert len(x.pages) == (1 if v else 2)
        shutil.rmtree(r["folder"])


def test_only_that_one_word_of_the_script_is_taken_back(tmp_path):
    from gui import imaging
    (tmp_path / "no.tif").write_bytes(b"no TIFF"), (tmp_path / "cut.tif").write_bytes(b"II*\x00\xff\xff\x00\x00")
    assert [imaging.pages_of(tmp_path / n) for n in ("no.tif", "cut.tif", "gone.tif")] == [0, 0, 0]      # not to be told: then the word stays
    said = "pages missing lost (a page of the group has no JXL any more (INCOMPLETE): the TIFF holds the page...)"
    assert convert.ONLY_PAGES.fullmatch(said)
    for more in (said + "; IFD0 37724 lost (layers)", "tifftag 37724 lost (x); " + said, "pages count changed (3 -> 2)", ""):
        assert not convert.ONLY_PAGES.fullmatch(more)


# --- the name of the export folders --------------------------------------------------------------------------

NAMES = ["Final", "Exportados 写真", "for print (web); x", "1.0"]


def library(t, name):
    for n, f in enumerate((f"{name}/TIFF16/a.tif", f"{name}/Print/b.tif", "RAW/c.tif", f"Day 2/{name}/Print/d.tif")):
        (t / f).parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(t / f, picture(n), photometric="rgb", software="Capture One")
    return t


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("n,sub", [(6, ""), (7, "Print")])
def test_another_name_as_the_scripts_do_it(app, tmp_path, name, n, sub):  # noqa: F811
    t = library(tmp_path / "l" / "Trip", name)
    opened(app, t)
    o, kinds = {"d": 0.1, "e": 1, "verify": False}, ["tiff"]
    way = {"n": n, "sub": sub, "mark": name}
    r = app.call("ways", {"task": "masters", "kinds": kinds, "opts": o, "mark": name, "hint": True})
    assert r["names"]["marker"] == name and r["in"] == 3 and r["subs"] == {"TIFF16": 1, "Print": 2}
    lines = shown(app, "masters", way, kinds=kinds, opts=o)
    assert f"--export-marker={name}" in only(lines)[0]
    _, p = ask(app, "masters", way, kinds=kinds, opts=o)
    assert p["todo"] == (3 if n == 6 else 2) and [x["why"] for x in p["left"]] == ["outside"] and p["way"] == way
    same(app, t.parent, tmp_path, lines, lambda: go(app, "masters", way, kinds=kinds, opts=o)[1])
    made = {f.relative_to(t).as_posix() for f in t.rglob("*.jxl")}
    assert made == {f"{name}/16B_JXL/b.jxl", f"Day 2/{name}/16B_JXL/d.jxl", *([f"{name}/16B_JXL/a.jxl"] if n == 6 else [])}
    # The next time: it is offered again, and what was made there is no photo of its own.
    app.ways.marks.clear()
    opened(app, t)
    assert {app.col.by_id[k].name for k in results.of(app.col)} == set() and all(i.kind == "tiff" or i.id for i in app.col.items)
    r = app.call("ways", {"task": "masters", "kinds": kinds, "opts": o, "hint": True})
    assert r["hint"] is None                                          # all is there: nothing to propose
    shutil.rmtree(t / name / "16B_JXL")
    opened(app, t)
    assert app.call("ways", {"task": "masters", "kinds": kinds, "opts": o, "hint": True})["hint"] == {"k": "last", **way, "in": 3 if n == 6 else 2, "of": 4}


def test_copies_in_a_folder_of_that_name_are_no_photos(app, photos, tmp_path):  # noqa: F811
    """Two names in one library, and the one that was never used is not known."""
    t = tmp_path / "Trip"
    for k in ("Final", "Web", "Other"):
        (t / k / "in").mkdir(parents=True)
        shutil.copy(photos / "JXL/m0.jxl", t / k / "in" / f"{k}.jxl")
    opened(app, t)
    o = {"format": "jpeg", "quality": 90, "long": 0, "sharpen": "none"}
    for k in ("Final", "Web"):
        r = go(app, "srgb", {"n": 6, "sub": "", "mark": k}, kinds=["jxl"], opts=o)[1]
        assert r["ok"] == 1 and memory.runs()[-1]["way"] == {"n": 6, "sub": "", "mark": k}
    app.ways.marks.clear()
    opened(app, t)
    q = {"task": "srgb", "kinds": ["jxl", "jpeg"], "opts": o, "way": None}
    until(lambda: not app.call("plan", q)["reading"])
    assert {app.col.by_id[k].name for k in results.of(app.col)} == {"Final.jpg", "Web.jpg"}
    memory.clear()                                                    # nobody knows it any more, until it is chosen again
    app.ways.marks.clear()
    assert app.ways.other_marks() == []
    app.call("ways", {"task": "srgb", "kinds": ["jxl"], "opts": o, "mark": "Final"})
    assert app.ways.other_marks() == ["Final"]


def test_the_names_to_choose_from(app, tmp_path):  # noqa: F811
    t = tmp_path / "Trip"
    for n, f in enumerate(("Kyoto Final/a.tif", "Nara Final/in/b.tif", "Nara Final/c.tif", "16B_JXL/d.tif", "2026-10-23/e.tif", "Nara Final/JXL_16bits/f.tif")):
        (t / f).parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(t / f, picture(n), photometric="rgb", software="Capture One")
    opened(app, t)
    ask_ = lambda **k: app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": {}, **k})
    r = ask_()
    assert r["in"] == 0 and r["bad"] == "" and r["marks"] == [["Final", 4], ["Nara Final", 3], ["2026-10-23", 1], ["in", 1], ["Kyoto Final", 1]]      # (not Trip, which is open)
    r = ask_(mark="Final")
    assert r["names"]["marker"] == "Final" and r["in"] == 4 and "Final" not in [x[0] for x in r["marks"]]


@pytest.mark.parametrize("bad", ["a/b", "C:\\x", "..", ".", "___", "-x", "a?", "x" * 251, "end.", "a\nb", 3, ["Final"]])
def test_a_name_that_no_folder_can_have(app, tmp_path, bad):  # noqa: F811
    opened(app, library(tmp_path / "Trip", "Final"))
    for q in (("plan", {"way": {"n": 6, "sub": "", "mark": bad}}), ("ways", {"mark": bad}), ("command", {"way": {"n": 6, "sub": "", "mark": bad}})):
        with pytest.raises(calls.Problem, match="way.bad_mark"):
            app.call(q[0], {"task": "masters", "kinds": ["tiff"], "opts": {}, **q[1]})
    assert ways.clean({"n": 3, "mark": bad}) == {"n": 3, "sub": ""}     # (in the other ways there is none)


def test_a_name_that_the_folder_of_results_has_too(app, tmp_path):  # noqa: F811
    """The scripts refuse it as well: what is made in 16B_JXL would lie in an export folder called JXL."""
    opened(app, library(tmp_path / "Trip", "Web_JXL"))
    q = {"task": "masters", "kinds": ["tiff"], "opts": {}}
    with pytest.raises(calls.Problem, match="way.mark_taken"):
        app.call("ways", {**q, "mark": "JXL"})
    with pytest.raises(calls.Problem, match="way.mark_taken"):
        app.call("plan", {**q, "way": {"n": 6, "sub": "", "mark": "JXL"}})
    r = app.call("ways", q)
    assert r["bad"] == "" and "JXL" not in [x[0] for x in r["marks"]] and "no" not in r["names"]
    assert app.call("ways", {**q, "mark": "Web_JXL"})["in"] == 3


def test_the_name_of_the_menu_is_heard(app, tmp_path, monkeypatch):  # noqa: F811
    """The menu keeps it in its own file, and hands it to every script it starts: so does Convert, and the command shows it."""
    f = tmp_path / "kit.json"
    f.write_text(json.dumps({"export_marker": "Final"}), "utf-8")
    monkeypatch.setattr(toolkit, "presets_file", lambda folder: str(f))
    t = library(tmp_path / "Trip", "Final")
    opened(app, t)
    q = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0.1, "e": 1, "verify": False}}
    r = app.call("ways", q)
    assert r["names"]["marker"] == "Final" and r["in"] == 3
    way = {"n": 6, "sub": ""}
    assert app.call("plan", {**q, "way": way})["todo"] == 3
    assert "--export-marker=Final" in only(app.call("command", {**q, "way": way})["lines"])[0]
    p = app.call("plan", {**q, "way": way})
    f.write_text(json.dumps({"export_marker": "RAW"}), "utf-8")          # changed in the menu between the page and the press
    with pytest.raises(calls.Problem, match="run.changed") as e:
        app.call("run", {**q, "way": way, "seen": p["sign"]})
    assert "mark" in e.value.detail.split(",") and app.run is None and app.call("plan", {**q, "way": way})["marker"] == "RAW"
    f.write_text(json.dumps({"export_marker": "Another"}), "utf-8")
    assert app.call("plan", {**q, "way": way})["todo"] == 0
    assert app.call("plan", {**q, "way": {**way, "mark": "Final"}})["todo"] == 3
    f.write_text(json.dumps({"export_marker": "_EXPORT"}), "utf-8")
    assert app.call("ways", q)["names"]["marker"] == "_EXPORT" and ways.usual_mark("x") == ""
    f.write_text("no json", "utf-8")
    assert ways.usual_mark("x") == ""


@pytest.fixture
def deep(tmp_path):
    """The folder that is open lies in others, and photos of it lie in no export folder."""
    return library(tmp_path / "Fotos 2024" / "My Trips" / "Kyoto", "Final")


@pytest.mark.parametrize("name", ["Kyoto", "kyoto", " KYOTO ", "Fotos 2024", "fotos", "My Trips", "Trips", "TRIPS "])
@pytest.mark.parametrize("by", ["typed", "menu", "history"])
def test_a_name_of_the_open_folder_or_of_one_above_it(app, deep, tmp_path, monkeypatch, name, by):  # noqa: F811
    """Its photos would go into that folder, outside of what is open. Wherever the name comes from, no way leads there."""
    opened(app, deep)
    q = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0.1, "e": 1, "verify": False}}
    before = files(tmp_path / "Fotos 2024")
    if by == "menu":
        f = tmp_path / "kit.json"
        f.write_text(json.dumps({"export_marker": name.strip()}), "utf-8")
        monkeypatch.setattr(toolkit, "presets_file", lambda folder: str(f))
        r = app.call("ways", {**q, "hint": True})
        assert r["bad"] == "" and r["no"][6] == r["no"][7] == "way.mark_above" and r["hint"] is None and [x[0] for x in r["marks"]] == ["Final", "Print", "Day 2", "RAW", "TIFF16"]
        assert app.call("ways", {**q, "mark": "Final"})["no"] == {} and app.call("plan", {**q, "way": {"n": 6, "sub": "", "mark": "Final"}})["todo"] == 3      # another name can be given
    way = {"n": 6, "sub": "", **({"mark": name} if by != "menu" else {})}
    if by == "history":
        go(app, "masters", {"n": 6, "sub": "", "mark": "Final"}, **{k: q[k] for k in ("kinds", "opts")})
        for f in deep.rglob("16B_JXL"):
            shutil.rmtree(f)
        d = paths.read_json(memory.file())
        d["runs"][-1]["way"]["mark"] = name
        paths.update_json(memory.file(), lambda now: now.update(d))
        opened(app, deep)
        r = app.call("ways", {**q, "hint": True})
        assert r["bad"] == "" and r["hint"] is None and r["names"]["marker"] == "_EXPORT"
        way = app.call("again", {"run": memory.runs()[-1]["id"]})["way"]
        until(lambda: app.col.done)
    if by != "menu":
        with pytest.raises(calls.Problem, match="way.mark_above"):
            app.call("ways", {**q, "mark": name})
        assert name.strip() not in app.ways.marks
    for do in ("plan", "command", "run"):
        with pytest.raises(calls.Problem, match="way.mark_above"):
            app.call(do, {**q, "way": way})
    assert {k: v for k, v in files(tmp_path / "Fotos 2024").items() if not k.endswith(".md5")} == before


def test_with_no_name_that_is_taken_anything_goes_elsewhere_unseen(app, deep):  # noqa: F811
    """The rule itself, over names of every kind: a place outside of what is open is a line of the panel that is never folded."""
    import random
    rnd, words = random.Random(5), ["Final", "Kyoto", "Trips", "My", "Fotos", "2024", "Print", "TIFF16", "Day", "2", "RAW", "_EXPORT", "_", "JXL", "16B", "Users", "Temp", "pytest", "x"]
    parts = [p for p in deep.parts[1:]]
    names = {*words, *parts, *(p.upper() for p in parts), *(rnd.choice(("", "_", " ")) + rnd.choice(("_", " ", "-")).join(rnd.sample(words + parts, rnd.randint(1, 3))) + rnd.choice(("", "_", " ", ".")) for _ in range(150))}
    opened(app, deep)
    took = 0
    for name in names:
        try:
            p = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {}, "way": {"n": 6, "sub": "", "mark": name}})
        except calls.Problem as e:
            assert e.key in ("way.bad_mark", "way.mark_above", "way.mark_taken"), name
            continue
        took += bool(p.todo)
        away = {f for _, f, _ in p.todo if not (os.path.normcase(f) + os.sep).startswith(os.path.normcase(str(deep)) + os.sep)}
        assert not away or any(x["out"] and x["new"] for x in p.public()["tree"]), (name, away)
        assert name == "_EXPORT" or not away, (name, away)
    assert took > 5


def test_what_lies_outside_is_a_line_that_is_never_folded(app, tmp_path):  # noqa: F811
    """The scripts' own _EXPORT above the open folder is taken as always; so are the folders beside it."""
    t = library(tmp_path / "Trip_EXPORT" / "Kyoto", "Final")
    opened(app, t)
    lines = lambda n: app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {}, "way": {"n": n, "sub": ""}})["tree"]
    assert sum(x["new"] for x in lines(6) if x["out"]) == 4 == sum(x["new"] for x in lines(6)) and any("16B_JXL" in x["name"] for x in lines(6) if x["out"])
    assert not any(x["out"] for x in lines(3))


def test_a_name_in_a_history_that_was_written_by_hand(app, tmp_path):  # noqa: F811
    t = library(tmp_path / "Trip", "Final")
    opened(app, t)
    go(app, "masters", {"n": 6, "sub": "", "mark": "Final"}, kinds=["tiff"], opts={"d": 0.1, "e": 1, "verify": False, "sharpen": "x"})
    d = paths.read_json(memory.file())
    for bad in ("..\\x", 3, "own"):
        d["runs"][-1]["way"]["mark"] = bad
        paths.update_json(memory.file(), lambda now, d=d: now.update(d) if isinstance(now, dict) else d)
        assert (memory.last_way("masters") or {}).get("mark", "") in ("", "own")
        assert all(where.name_of(x) for x in app.ways.other_marks())
        assert app.call("again", {"run": memory.runs()[-1]["id"]})["task"] == "masters"


# --- nobody else can carry them -------------------------------------------------------------------------------

@pytest.mark.parametrize("task,opts,way", [
    ("srgb", {"sharpen": OWN}, None), ("srgb", {"turned": "upright"}, None), ("tiff", {"preview": "no"}, None), ("srgb", {}, {"n": 6, "sub": "", "mark": "Final"}), ("tiff", {}, {"n": 6, "sub": "", "mark": "Final"})])
def test_no_list_is_offered_for_them(task, opts, way):
    p = lambda o, w: N(task=task, opts=convert.clean_options(task, o), items=[N(kind="jxl")], way=w)
    assert make.list_task(p({}, None)) and make.list_task(p({}, {"n": 6, "sub": ""})) and make.list_task(p(opts, way)) == ""


# --- "Do it again" ----------------------------------------------------------------------------------------------

def test_as_the_settings_said_then(app, tmp_path):  # noqa: F811
    t = library(tmp_path / "Trip", "Final")
    opened(app, t)
    go(app, "srgb", None, kinds=["tiff"], opts={"quality": 90, "sharpen": OWN})

    def again(about, **k):
        run_ = {**memory.runs()[-1], **k}
        paths.update_json(memory.file(), lambda d: d.update(runs=[run_]))
        app.about = about
        r = app.call("again", {"run": run_["id"]})
        until(lambda: app.col.done)
        return r["said"], r["opts"]
    about, up = app.about, {**app.about, "turned": "upright"}
    assert memory.runs()[-1]["asked"]["used"] == {"turned": "original"}
    assert again(about)[0] == [] == again(up)[0] and again(about)[1]["sharpen"] == OWN      # (TIFFs know no turn)
    asked = {**memory.runs()[-1]["asked"], "kinds": ["jpeg"]}
    said, o = again(up, asked=asked)
    assert said == [["again.turned_set.original", {}]] and o["turned"] == "original"
    said, o = again(about, opts={"sharpen": "own_x"}, asked=asked)
    assert said == [["again.sharpen", {}]] and o["sharpen"] == "none"
    no = {**about, "tiff": {**about["tiff"], "preview": "no"}}
    tiff = lambda x: {"task": "tiff", "opts": {"bits": 0, "pack": ""}, "asked": {**asked, "kinds": ["jxl"], "used": {"preview": x}}}      # (an earlier version did not know of it)
    assert again(no, **tiff("yes")) == ([["again.preview_other.yes", {}]], {"bits": 0, "pack": "", "preview": ""})
    assert again(about, **tiff("no")) == ([["again.preview_set.no", {}]], {"bits": 0, "pack": "", "preview": "no"})
    app.about = about
    words = json.loads((ROOT / "gui/web/strings/expert.json").read_text("utf-8"))
    assert all(f"again.{k}" in words for k in ("turned_set.original", "turned_set.upright", "preview_set.no", "preview_other.yes", "sharpen"))


# --- a scan that an editor saved again ----------------------------------------------------------------------------

def test_a_scan_that_was_saved_again(app, tmp_path):  # noqa: F811
    t = tmp_path / "Film"
    t.mkdir()
    kinds = {"scan": "SilverFast 8", "saved": "Adobe Photoshop 25.0 (Windows)", "photo": "Capture One", "eight": "Adobe Photoshop 25.0 (Windows)", "bare": None}
    for n, (k, soft) in enumerate(kinds.items()):
        a = picture(n)
        tifffile.imwrite(t / f"{k}.tif", (a >> 8).astype(np.uint8) if k == "eight" else a, photometric="rgb", software=soft or False, metadata=None)
    subprocess.run([paths.tool("exiftool"), "-overwrite_original", "-ExposureTime=1/125", str(t / "photo.tif")], check=True, capture_output=True)
    opened(app, t)
    assert {i.name: i.doubt for i in app.col.items} == {"scan.tif": False, "saved.tif": True, "photo.tif": False, "eight.tif": True, "bare.tif": False}
    named = lambda **o: [x["name"] for x in ask(app, "masters", None, kinds=["tiff"], opts=o)[1]["doubt"]]
    assert named(d=0.1) == ["saved.tif"] and named(d=0.3) == ["eight.tif", "saved.tif"] and named(d=0) == []      # (8 bits stay without loss up to 0.1)
    assert ask(app, "srgb", None, kinds=["tiff"], opts={})[1]["doubt_n"] == 0
    assert {x["name"] for x in app.col.public()["items"] if x["doubt"]} == {"saved.tif", "eight.tif"}


# --- twins ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("many", [2, 5])
def test_a_photo_left_out_for_its_twin_is_in_history(app, tmp_path, many):  # noqa: F811
    from PIL import Image
    t = tmp_path / "Trip"
    t.mkdir()
    for n in range(many):
        tifffile.imwrite(t / f"{n}.tif", picture(n), photometric="rgb", software="Capture One")
        Image.fromarray((picture(n) >> 8).astype(np.uint8)).save(t / f"{n}.jpg", quality=92)
    opened(app, t)
    p, r = go(app, "masters", None, kinds=["tiff", "jpeg"], opts={"d": 0.1, "e": 1, "verify": False})
    assert p["clash_n"] == many == r["ok"]
    h = app.call("history", {})
    x = memory.items(h["runs"][0]["id"])
    assert h["wait_n"] == 0 and h["runs"][0]["failed"] == 0 and h["runs"][0]["notes"] == len(x)
    if many == 2:
        assert [(i["name"], i["key"], i["a"], i["state"]) for i in x] == [("0.jpg", "why.same_name", "0.tif", "kept"), ("1.jpg", "why.same_name", "1.tif", "kept")]
    else:
        assert len(x) == 1 and x[0]["key"] == "why.same_name_many" and x[0]["names"] == [f"{n}.jpg" for n in range(many)] and x[0]["a"] == many
