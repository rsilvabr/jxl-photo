"""What a mode brought into a folder is no photo to convert once more (gui/results.py). The
table: where the original lies, where the file, and whether it counts as made from it. The
folders' names are asked of the scripts, so a file may be empty here; only where two
folders could stand both ways the files are real ones, for then their marks decide.

What says itself what it was made from needs no such place (the last mends of round M):

| the file | what is open besides | it is |
|---|---|---|
| a TIFF whose mark names a JXL | that JXL, wherever both lie | left out |
| | that JXL, but it is gone or can't be read; another JXL of the name | a photo |
| | the JXL has another name: it was saved under a name of its own | a photo |
| a copy (its mark) | a photo of its name, and the copy's folder lies in that one's | left out |
| | ... and behind the folder of results the folders are the same | left out |
| | ... and the folder has the window's own name for it ("Trip - sRGB copies") | left out |
| | all copies in one folder, one photo right above it, the others' anywhere below | left out |
| | ... but one of the copies has no photo there; or no photo lies right above | a photo |
| | a photo of its name in a folder beside, or of another trip | a photo |
| | photos lie among the copies, or on the way to them | a photo |
| | that photo is a copy too, can't be read, is smaller, or was made from this very copy | a photo |
| a TIFF that came back, as above or in a mode's folder | its pixels or pages are others now (edited), or nothing says what they were | a photo |
| | its JXL is damaged, another photo's, was changed, or lacks a page | a photo |
| | somebody wrote into it: a caption, a rating, turned by its tag | a photo |
| | only its date is another | left out |
| a JPEG that was taken out of its JXL | it is another one now, or `checksums.md5` has no line about it | a photo |
| a JXL of a JPEG that was saved again since | that one is another JPEG by now: the JXL holds what is nowhere else | a photo |
| a copy, by its place or its name | its picture was taken at another moment than the photo's | a photo |
| | nobody has read it yet | neither: Convert says that it is being read, and begins nothing |
| any of them | it was picked, or its folder was opened itself | a photo |
| a JXL without the mark of a copy | whatever | as by its place: a photo |
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, library, paths, program, results, server, shell, toolkit  # noqa: E402

needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_SETTINGS", "")
    monkeypatch.setattr(convert, "lanes_default", lambda: 4)
    a = server.App(shell.NoShell())
    yield a
    a.close()


def opened(app, *picked):
    app.open_paths([str(p) for p in picked])
    end = time.time() + 90
    while not app.col.done:
        assert time.time() < end
        time.sleep(0.01)
    app.about_known.wait(60)


def read(app, *kinds):
    """The page's plan, again and again until the TIFFs that came back are read."""
    q = {"task": "masters", "kinds": list(kinds or ("tiff", "jpeg", "png", "jxl")), "opts": {"d": 0, "e": 1, "verify": False}}
    end = time.time() + 60
    while (p := app.call("plan", q))["reading"]:
        assert time.time() < end
        time.sleep(0.02)
    return p


def found(app, *picked):
    """{file, from the folder that was opened: the folder of the mode}"""
    opened(app, *picked)
    read(app)
    made = results.of(app.col)
    return {os.path.relpath(i.path, picked[0]).replace("\\", "/"): made[i.id] for i in app.col.items if i.id in made}


def tif(f, seed=1, **k):
    f.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(f, np.random.default_rng(seed).integers(0, 65535, (40, 60, 3), np.uint16), photometric="rgb", software="Capture One", **k)


def told(app, says, *picked):
    """The same, when the files say this of themselves: {file: what (Item.says)}; "holds": a JXL with a whole JPEG in it."""
    opened(app, *picked)
    for i in app.col.items:
        x = says.get(os.path.relpath(i.path, picked[0]).replace("\\", "/"), ())
        i.says, i.treat, i.ok = tuple(y for y in x if y != "holds" and y[0] != "="), "jpeg" if "holds" in x else "pixels" if i.kind == "jxl" else "", "bad" not in x
        i.named = None
    names = lambda f: next((os.path.normcase(picked[0] / y[1:]) for y in says.get(os.path.relpath(f, picked[0]).replace("\\", "/"), ()) if y[0] == "="), "")
    results.name(results.to_name(app.col, app.col.items), lambda op, files: {op: [next((j for j in l if os.path.normcase(j) == names(f)), "") for f, l in files]})
    app.col.results = None
    while w := {k for l in results.waiting(app.col).values() for k in l}:      # what reading them would say: test_a_tiff_that_came_back; "other": a picture of another moment
        for k in w:
            convert._asked[k] = ("other" if k[0] == "taken" else "edited") in says.get(os.path.relpath(k[1], picked[0]).replace("\\", "/"), ()) if k[0] == "taken" else "edited" not in says.get(os.path.relpath(k[1], picked[0]).replace("\\", "/"), ())
        app.col.results = None
    made = results.of(app.col)
    return {os.path.relpath(i.path, picked[0]).replace("\\", "/"): made[i.id] for i in app.col.items if i.id in made}


def empty(t, *files):
    for f in files:
        (t / f).parent.mkdir(parents=True, exist_ok=True)
        (t / f).write_bytes(b"")


HOLDS = ("holds", "jpeg")
COPY = ("copy",)


@pytest.mark.parametrize("says,want", [
    # a TIFF whose mark names a JXL that is open
    ({"a.jxl": (), "mine/a.tif": ("jxl", "=a.jxl")}, {"mine/a.tif": "mine"}),
    ({"d/a.jxl": (), "mine/Trip - TIFFs/d/a.tif": ("jxl", "=d/a.jxl")}, {"mine/Trip - TIFFs/d/a.tif": "Trip - TIFFs"}),
    ({"m/a.jxl": (), "a.tif": ("jxl", "=m/a.jxl")}, {"a.tif": "Trip 写真"}), ({"x/a.jxl": (), "y/z/a.tif": ("jxl", "=x/a.jxl")}, {"y/z/a.tif": "z"}),
    ({"a.jxl": (), "a.tif": ("jxl", "=a.jxl")}, {"a.tif": ""}), ({"scan_page1.jxl": (), "mine/scan.tif": ("jxl", "=scan_page1.jxl")}, {"mine/scan.tif": "mine"}),
    ({"a.jxl": (), "mine/a.tif": ("jxl",)}, {}), ({"a.jxl": (), "mine/a.tif": ("jxl", "=b/a.jxl")}, {}), ({"a.jxl": (), "mine/a.tif": ()}, {}),
    ({"a.jxl": (), "mine/a edited.tif": ("jxl", "=a.jxl")}, {}), ({"a.jxl": ("bad",), "mine/a.tif": ("jxl", "=a.jxl")}, {}),
    # a copy, by the folders
    ({"a.tif": (), "web/a.jpg": COPY}, {"web/a.jpg": "web"}), ({"x/a.tif": (), "x/out/Web/a.jxl": COPY}, {"x/out/Web/a.jxl": "Web"}), ({"a.png": (), "web/a.jpg": COPY}, {"web/a.jpg": "web"}),
    ({"d/a.tif": (), "mine/d/a.jpg": COPY}, {"mine/d/a.jpg": "mine"}), ({"d/e/a.jxl": (), "mine/Out/D/e/a.jxl": COPY}, {"mine/Out/D/e/a.jxl": "Out"}),
    ({"Day/a.tif": (), "Day - sRGB copies/a.jpg": COPY}, {"Day - sRGB copies/a.jpg": "Day - sRGB copies"}), ({"Day/x/a.jpg": (), "Day - Smaller copies/x/a.jxl": COPY}, {"Day - Smaller copies/x/a.jxl": "Day - Smaller copies"}),
    ({"Day/a.tif": (), "Day - web/a.jpg": COPY}, {}), ({"Day 1/a.tif": (), "Day 2 - sRGB copies/a.jpg": COPY}, {}), ({"Day/a.tif": (), "x/Day - sRGB copies/a.jpg": COPY}, {}),
    ({"Italy/a.tif": (), "Japan/for the web/a.jpg": COPY}, {}), ({"Italy/Day 1/a.tif": (), "Japan/Day 1/a.jpg": COPY}, {}), ({"x/a.tif": (), "a.jpg": COPY}, {}), ({"a.tif": (), "web/b.jpg": COPY}, {}),
    ({"a.tif": (), "web/a.jpg": ()}, {}), ({"a.tif": (), "web/a.jxl": ("jxl",)}, {}), ({"a.jpg": (), "web/a.jxl": HOLDS}, {}),
    # photos lie among them: a trip of its own, with the same numbers
    ({"a.tif": (), "Japan/a.jpg": COPY, "Japan/b.tif": ()}, {}), ({"a.tif": (), "Japan/web/a.jpg": COPY, "Japan/b.tif": ()}, {}), ({"d/a.tif": (), "Japan/d/a.jpg": COPY, "Japan/e/b.jpg": ()}, {}),
    ({"Japan/a.tif": (), "Japan/web/a.jpg": COPY, "Japan/b.tif": ()}, {"Japan/web/a.jpg": "web"}),
    ({"a.tif": (), "web/a.jpg": COPY, "web/b.tif": ("jxl",), "web/c.jxl": ("jxl",)}, {"web/a.jpg": "web"}),      # (results too)
    # all in one folder
    ({"a.tif": (), "x/b.tif": (), "y/z/c.tif": (), "all/a.jpg": COPY, "all/b.jpg": COPY, "all/c.jpg": COPY}, {"all/a.jpg": "all", "all/b.jpg": "all", "all/c.jpg": "all"}),
    ({"a.tif": (), "x/b.tif": (), "all/a.jpg": COPY, "all/b.jpg": COPY, "all/c.jpg": COPY}, {"all/a.jpg": "all"}),
    ({"x/b.tif": (), "y/c.tif": (), "all/b.jpg": COPY, "all/c.jpg": COPY}, {}),
    ({"t/a.tif": (), "x/b.tif": (), "t/all/a.jpg": COPY, "t/all/b.jpg": COPY}, {"t/all/a.jpg": "all"}),
    # what can't be its photo
    ({"a.jpg": COPY, "web/a.jpg": COPY}, {}), ({"a.tif": ("bad",), "web/a.jpg": COPY}, {}),
    ({"web/a.jxl": COPY, "a.tif": ("jxl", "=web/a.jxl")}, {"a.tif": "Trip 写真"}), ({"a.jxl": COPY, "a.tif": ("jxl", "=a.jxl")}, {"a.tif": ""}),
    ({"m/a.jxl": (), "a.tif": ("jxl", "=m/a.jxl"), "web/a.jpg": COPY}, {"a.tif": "Trip 写真", "web/a.jpg": "web"}),
    ({"e/_EXPORT/16B_JXL/a.jxl": COPY, "e/_EXPORT/16B_TIFF/a.tif": ("jxl",)}, {"e/_EXPORT/16B_TIFF/a.tif": "16B_TIFF"})])
def test_what_says_itself_what_it_was_made_from(app, tmp_path, says, want):
    t = tmp_path / "Trip 写真"
    empty(t, *says)
    assert told(app, says, t) == want


def test_a_choice_by_hand_wins_wherever_it_lies(app, tmp_path):
    t = tmp_path / "Trip"
    empty(t, "a.jxl", "mine/a.tif", "b.tif", "mine/b.jpg")
    says = {"mine/a.tif": ("jxl", "=a.jxl"), "mine/b.jpg": COPY}
    assert told(app, says, t) == {"mine/a.tif": "mine", "mine/b.jpg": "mine"}
    assert told(app, says, t, t / "mine/a.tif") == {"mine/b.jpg": "mine"} and told(app, says, t, t / "mine/b.jpg") == {"mine/a.tif": "mine"}
    assert told(app, says, t, t / "mine") == {}                        # its folder was opened itself
    q = {"task": "masters", "kinds": ["tiff", "jpeg"], "opts": {}}
    told(app, says, t)
    for i in app.col.items:
        i.ok = True
    plan = lambda *made: convert.plan_of(app, {**q, "made": list(made)})
    assert [len(plan(*x).todo) for x in ((), ("tiff",), ("tiff", "jpeg"))] == [1, 2, 3] and plan("tiff", "jpeg").made is None and plan().made == {"n": 2, "a": ["mine"], "beside": False}


def test_a_copy_is_no_larger_than_its_photo_and_nobody_guesses(app, tmp_path):
    t = tmp_path / "Trip"
    empty(t, "a.tif", "web/a.jpg")
    assert told(app, {"web/a.jpg": COPY}, t)
    i = {x.name: x for x in app.col.items}

    def now(**k):
        for x, v in k.items():
            for n, y in v.items():
                setattr(i[n], x, y)
        app.col.results = None
        return len(results.of(app.col))
    big, small = {"a.tif": 60, "a.jpg": 40}, {"a.tif": 40, "a.jpg": 60}
    assert now(w=big, h=big) == 1 and now(w=small, h=small) == 0 and now(w=big, h=big) == 1
    assert now(_thumb={"a.tif": b""}) == 0 and now(_thumb={"a.tif": None}) == 1      # its picture can't be read: the copy may be all there is
    assert now(says={"a.tif": None}) == 0                              # not read yet
    app.col.done = False
    assert results.unknown(app.col, [i["a.jpg"]]) and not results.unknown(app.col, [i["a.tif"]])


def test_only_what_may_be_a_copy_by_its_place_has_to_be_read(app, tmp_path):
    """Cameras count from 1 in every folder: two trips do not wait for each other."""
    t = tmp_path / "Trip"
    empty(t, "Italy/a.jpg", "Japan/a.jpg", "Italy/web/a.jpg", "m/c.jxl", "c.tif", "d.tif")
    opened(app, t)
    i = {os.path.relpath(x.path, t).replace("\\", "/"): x for x in app.col.items}
    for x in i.values():
        x.ok, x.says = True, None
    app.col.done = False
    assert {n for n, x in i.items() if results.unknown(app.col, [x])} == {"Italy/web/a.jpg", "c.tif", "m/c.jxl"}
    i["c.tif"].says = ("jxl",)                                         # which one?
    assert results.unknown(app.col, [i["c.tif"]])
    i["c.tif"].named = ""
    assert not results.unknown(app.col, [i["c.tif"]])


@pytest.mark.parametrize("photo,file,says,folder", [
    # a TIFF that came back: the decoder's mark
    ("x/a.jxl", "x/TIFF_16bits/a.tif", ("jxl",), "TIFF_16bits"), ("a.jxl", "converted_tiff/a.tif", ("jxl",), "converted_tiff"), ("x/a.jxl", "TIFF_16bits/a.tif", ("jxl",), "TIFF_16bits"),
    ("e/_EXPORT/16B_JXL/d/a.jxl", "e/_EXPORT/16B_TIFF/d/a.tif", ("jxl",), "16B_TIFF"), ("x/A.JXL", "x/tiff_16BITS/a.TIF", ("jxl",), "tiff_16BITS"),
    ("x/a.jxl", "x/TIFF_16bits/a.tif", (), None),
    # copies
    ("x/a.tif", "x/recovered_jpeg/a.jpg", ("copy",), "recovered_jpeg"), ("x/y/a.tif", "x/JPEG_recovered/a.jpg", ("copy",), "JPEG_recovered"), ("x/a.png", "x/recovered_jpeg/a.jpg", ("copy",), "recovered_jpeg"),
    ("x/a.tif", "x/recovered_jpeg/a.jpg", (), None), ("x/a.jxl", "x/JXL_recompressed/a.jxl", ("copy",), "JXL_recompressed"),
    # lighter ones
    ("x/a.jxl", "x/JXL_recompressed/a.jxl", ("jxl",), "JXL_recompressed"), ("x/y/a.jxl", "x/JXL_recompressed/a.jxl", ("jxl",), "JXL_recompressed"),
    # JXLs of a JPEG or a PNG
    ("a.jpg", "converted_jxl/a.jxl", HOLDS, "converted_jxl"), ("JPEG/a.jpg", "JXL/a.jxl", ("jpeg",), "JXL"), ("a.png", "converted_jxl/a.jxl", ("png",), "converted_jxl"),
    # masters whose TIFFs are gone, beside a JPEG or a PNG of their name; and those that say nothing
    ("a.jpg", "converted_jxl/a.jxl", (), None), ("JPEG/a.jpg", "JXL/a.jxl", (), None), ("a.png", "converted_jxl/a.jxl", (), None), ("a.png", "converted_jxl/a.jxl", ("jpeg",), None), ("Day 1/a.jpg", "Day 1_JXL/a.jxl", (), None),
    # a master of a TIFF that is here is never called made here
    ("x/a.tif", "x/JXL_16bits/a.jxl", (), None), ("e/_EXPORT/16B_TIFF/a.tif", "e/_EXPORT/16B_JXL/a.jxl", (), None),
    # it says so, and lies in another place, or under another name
    ("b.jxl", "x/TIFF_16bits/a.tif", ("jxl",), None), ("x/a.jxl", "x/y/TIFF_16bits/a.tif", ("jxl",), None), ("x/a.jxl", "x/TIFFs/a.tif", ("jxl",), None), ("x/a.jxl", "x/TIFF_16bits/ab.tif", ("jxl",), None),
    # a copy beside its photo, and one beside nobody
    ("x/a.tif", "x/a.jpg", ("copy",), ""), ("x/a.tif", "x/a.jpg", (), None), ("Italy/a.tif", "Japan/a.jpg", ("copy",), None)])
def test_the_place_and_what_the_file_says(app, tmp_path, photo, file, says, folder):
    t = tmp_path / "Trip 写真"
    empty(t, photo, file)
    assert told(app, {file: says}, t) == ({file: folder} if folder is not None else {})


def test_a_jpeg_that_was_taken_out(app, tmp_path):
    """It is the camera's own file and has no mark: then its JXL has to hold a JPEG; and where the
    JXL could have been made from it just as well, nobody can say."""
    t = tmp_path / "Trip"
    empty(t, "x/a.jxl", "x/recovered_jpeg/a.jpg")
    assert told(app, {"x/a.jxl": HOLDS}, t) == {"x/recovered_jpeg/a.jpg": "recovered_jpeg"}
    assert told(app, {}, t) == {}                                      # (a master, and somebody's JPEG in a folder of that name)
    empty(tmp_path / "Two", "x/JPEG_recovered/b.jpg", "x/JXL_jpeg/b.jxl")
    assert told(app, {"x/JXL_jpeg/b.jxl": HOLDS}, tmp_path / "Two") == {}


def test_nobody_has_read_yet_what_it_says(app, tmp_path):
    t = tmp_path / "Trip"
    empty(t, "x/a.jxl", "x/TIFF_16bits/a.tif", "x/b.tif", "x/b.jpg", "c.tif")
    opened(app, t)
    i = {f"{i.rel}/{i.name}": i for i in app.col.items}
    for x in i.values():
        x.ok, x.says = True, None
    app.col.done = False
    dim = lambda *n: results.unknown(app.col, [i[x] for x in n])
    assert dim("x\\TIFF_16bits/a.tif") and dim("x/b.jpg") and not dim("/c.tif", "x/b.tif")
    i["x/b.jpg"].says = ()
    assert not dim("x/b.jpg", "/c.tif")


def test_what_was_opened_or_picked_itself_is_a_photo(app, tmp_path):
    t = tmp_path / "Trip"
    empty(t, "a.jxl", "TIFF_16bits/a.tif")
    says = {"TIFF_16bits/a.tif": ("jxl",), "a.tif": ("jxl",), ".": ("jxl",)}
    assert told(app, says, t) == {"TIFF_16bits/a.tif": "TIFF_16bits"}
    assert told(app, says, t / "TIFF_16bits") == {}                    # the folder itself
    assert told(app, says, t / "TIFF_16bits", t) == {}                 # it, beside others
    assert told(app, says, t / "TIFF_16bits/a.tif", t / "a.jxl") == {}      # by hand
    assert told(app, says, t, t / "TIFF_16bits/a.tif") == {}           # by hand, and with its folder


def test_the_photo_has_to_have_that_name_in_that_place(app, tmp_path):
    t = tmp_path / "Trip"
    empty(t, "x/b.jxl", "z/b.tif", "z/a.jxl", "x/TIFF_16bits/a.tif")
    assert told(app, {"x/TIFF_16bits/a.tif": ("jxl",)}, t) == {}


def test_the_counts_of_the_ways_leave_them_out_too(app, tmp_path):
    t = tmp_path / "Trip"
    empty(t, "_EXPORT/P/b.tif", "_EXPORT/P/c.tif", "_EXPORT/Q/b.jxl", "x_JPEG/b.jpg", "x/b.tif", "_EXPORT/JPEG_recovered/c.jpg")
    made = told(app, {"_EXPORT/JPEG_recovered/c.jpg": ("copy",)}, t)
    assert made["_EXPORT/JPEG_recovered/c.jpg"] == "JPEG_recovered"
    subs = lambda **k: app.call("ways", {"task": "masters", "kinds": ["tiff", "jpeg"], "opts": {}, **k})["subs"]
    assert "JPEG_recovered" not in subs() and subs()["P"] == 2 and subs(made=["jpeg"]).get("JPEG_recovered", 1) == 1


def test_by_the_names_the_scripts_have_now(app, tmp_path, monkeypatch):
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"schema": 1, "jxl_tiff_decoder": {"TIFF_FOLDER_NAME": "Back"}}), "utf-8")
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f))
    t = tmp_path / "Trip"
    empty(t, "a.jxl", "Back/a.tif", "TIFF_16bits/a.tif")
    says = {"Back/a.tif": ("jxl",), "TIFF_16bits/a.tif": ("jxl",)}
    assert told(app, says, t) == {"Back/a.tif": "Back"}
    monkeypatch.setattr(app.ways, "folder", lambda: str(tmp_path / "gone"))       # nobody can say: then all are photos
    app.ways.rest()
    assert told(app, says, t) == {}


def path_id(p):
    import hashlib
    return hashlib.sha256(os.path.normcase(os.path.abspath(p)).encode()).hexdigest()[:16]


def by_script(script, *w):
    subprocess.run(paths.script_command(script) + [str(x) for x in w], capture_output=True, env=paths.child_env(), check=True)


@needs
def test_what_the_scripts_make_says_so(app, tmp_path):
    """Real files, each kind by the script that makes it, and masters whose TIFFs are gone beside JPEGs and PNGs of their names."""
    from PIL import Image
    t, src = tmp_path / "Trip", tmp_path / "src"
    tif(src / "a.tif")
    for d, e in (("p/", "png"), ("j/", "jpg"), ("JPEG/", "jpg"), ("n/", "png")):
        (t / d).mkdir(parents=True)
        Image.fromarray(np.random.default_rng(5).integers(0, 255, (40, 60, 3), np.uint8)).save(t / d / f"a.{e}")
    for d in ("m", "JXL", "n/converted_jxl"):                          # the only masters there are
        (t / d).mkdir(parents=True)
        by_script(engine.ENCODER, src / "a.tif", t / d, "--mode", 0, "--distance", 0, "--effort", 1)
    by_script(engine.TRANSCODER, t / "p", "--mode", 3, "--force-convert", "--distance", 0, "--effort", 1)
    by_script(engine.TRANSCODER, t / "j", "--mode", 3, "--force-transcode", "--effort", 1)
    by_script(engine.DECODER, t / "m", "--mode", 3)
    by_script(engine.RECOMPRESSOR, t / "m", "--mode", 3, "--distance", 1, "--effort", 1, "--no-preflight")
    made = found(app, t)
    assert made == {"p/converted_jxl/a.jxl": "converted_jxl", "j/converted_jxl/a.jxl": "converted_jxl", "m/TIFF_16bits/a.tif": "TIFF_16bits", "m/JXL_recompressed/a.jxl": "JXL_recompressed"}
    # Copied whole, for it would not get smaller: the same file once more.
    (t / "m/JXL_recompressed/a.jxl").write_bytes((t / "m/a.jxl").read_bytes())
    assert found(app, t) == made
    b = bytearray((t / "m/a.jxl").read_bytes())
    b[-100] ^= 1
    (t / "m/JXL_recompressed/a.jxl").write_bytes(b)
    assert "m/JXL_recompressed/a.jxl" not in found(app, t)


@needs
def test_which_jxl_a_tiff_names(app, tmp_path):
    """By the decoder's own mark, read by the scripts. The JXL has to be there, and to be one."""
    t, src = tmp_path / "Trip", tmp_path / "src"
    tif(src / "a.tif"), tif(src / "b.tif", 2)
    (t / "m").mkdir(parents=True)
    by_script(engine.ENCODER, src, t / "m", "--mode", 0, "--distance", 0, "--effort", 1)
    by_script(engine.DECODER, t / "m", tmp_path / "back", "--mode", 0)
    (t / "far/away").mkdir(parents=True)
    f, j, k = t / "far/away/a.tif", t / "m/a.jxl", t / "m/b.jxl"
    f.write_bytes((tmp_path / "back/a.tif").read_bytes())
    ask = lambda tiff=f, l=(j, k): engine.probe.ask(op="named", files=[[str(tiff), [str(x) for x in l]]])["named"][0]
    assert ask() == ask(l=(k, j)) == str(j) and ask(l=(k,)) == "" and ask(src / "a.tif") == "" and ask(l=(str(j).upper(),)) == str(j).upper()
    assert ask(t / "gone.tif") == "" and found(app, t) == {"far/away/a.tif": "away"}
    q = {"task": "masters", "kinds": ["tiff", "jxl"], "opts": {}}
    assert app.call("plan", q)["todo"] == 0 and app.call("plan", {**q, "made": ["tiff"]})["todo"] == 1
    # The same path on another drive letter: only when nothing lies there now, as for a JXL and its photo.
    free = next(c for c in "qxwvutsrp" if not os.path.exists(c + ":\\"))
    old = f.read_bytes()
    subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", "-XMP-dc:Relation=jxlphoto-src:" + path_id(free + str(j)[1:]), str(f)], check=True, capture_output=True)
    assert ask() == str(j)
    subprocess.run(["subst", free + ":", str(tmp_path / "back")], check=True)
    try:
        assert ask() == str(j)
        there = Path(free + str(j)[1:])
        there.parent.mkdir(parents=True)
        there.write_bytes(b"another one")
        assert ask() == ""
    finally:
        subprocess.run(["subst", free + ":", "/d"], check=True)
    f.write_bytes(old)
    good = j.read_bytes()
    j.write_bytes(b"\0" * 100)
    assert ask() == "" and found(app, t) == {}
    assert engine.probe.ask(op="came_back", tiff=str(f), jxl=str(j), pages=[str(j)]) == {"same": False}
    j.unlink()
    assert ask() == "" and found(app, t) == {}
    j.write_bytes(good)
    assert found(app, t) == {"far/away/a.tif": "away"}


def notes(f):
    return tifffile.TiffFile(f).pages[0].tags[700].value


def edit(f, pages=None, **k):
    """As somebody saves it under its name: other pixels, the notes kept, the decoder's marks among them."""
    with tifffile.TiffFile(f) as t:
        xmp, a = t.pages[0].tags[700].value, [p.asarray() for p in t.pages]
    a = pages(a) if pages else [a[0] // 2 + 9, *a[1:]]
    with tifffile.TiffWriter(f) as t:
        for n, x in enumerate(a):
            t.write(x, photometric="rgb" if x.ndim == 3 else "minisblack", software="Adobe Photoshop", extratags=[(700, 1, len(xmp), xmp, True)] if not n else [], **k)


def relation(f, change):
    r = json.loads(subprocess.run([paths.tool("exiftool"), "-j", "-XMP-dc:Relation", str(f)], capture_output=True, check=True).stdout)[0]["Relation"]
    subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", *(f"-XMP-dc:Relation={x}" for x in change(r)), str(f)], capture_output=True, check=True)


def note(f, *w):
    subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", *w, str(f)], capture_output=True, check=True)


def hole(f):
    b = bytearray(f.read_bytes())
    b[len(b) // 2:len(b) // 2 + 200] = bytes(200)
    f.write_bytes(b)


def another(t):
    """Another photo of that name was made into a JXL there."""
    (t / "m/a.jxl").unlink()
    tif(t.parent / "other/a.tif", 77)
    by_script(engine.ENCODER, t.parent / "other", t / "m", "--mode", 0, "--distance", 0, "--effort", 1)


SINCE = {"nothing": (lambda t, f: None, True), "its date": (lambda t, f: os.utime(f), True), "a keyword": (lambda t, f: subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", "-XMP-dc:Subject=Lisbon", str(f)], check=True), False), "a caption": (lambda t, f: note(f, "-XMP-dc:Description=Three evenings"), False),
         "a rating": (lambda t, f: note(f, "-XMP:Rating=5"), False), "turned": (lambda t, f: note(f, "-n", "-Orientation=6"), False),
         "edited": (lambda t, f: edit(f), False), "one pixel": (lambda t, f: edit(f, lambda a: [np.where(np.arange(a[0].size).reshape(a[0].shape) == 50, a[0] ^ 1, a[0]), *a[1:]]), False),
         "a page more": (lambda t, f: edit(f, lambda a: [*a, a[0]]), False), "no sum of its pixels": (lambda t, f: relation(f, lambda r: [x for x in r if "pixsum" not in x]), False),
         "no sum of its JXL": (lambda t, f: relation(f, lambda r: [x for x in r if "srcsum" not in x]), False), "cut": (lambda t, f: f.write_bytes(f.read_bytes()[:9000]), False),
         "another photo's JXL": (lambda t, f: another(t), False), "a JXL cut short": (lambda t, f: (t / "m/a.jxl").write_bytes((t / "m/a.jxl").read_bytes()[:5000]), False), "a JXL with a hole": (lambda t, f: hole(t / "m/a.jxl"), False)}


@needs
@pytest.mark.parametrize("since", SINCE)
@pytest.mark.parametrize("where", ["mine", "a mode's folder"])
def test_a_tiff_that_came_back_and_what_became_of_it(app, tmp_path, where, since):
    """An edited one is the very thing one brings it back for: the edit is nowhere else."""
    t, (do, out) = tmp_path / "Trip", SINCE[since]
    tif(tmp_path / "src/a.tif")
    (t / "m").mkdir(parents=True)
    by_script(engine.ENCODER, tmp_path / "src", t / "m", "--mode", 0, "--distance", 0, "--effort", 1)
    by_script(engine.DECODER, t / "m", *([t / "mine", "--mode", 0] if where == "mine" else ["--mode", 1]))
    f = next(t.rglob("*.tif"))
    do(t, f)
    opened(app, t)
    was = app.col.public()["items"]
    p = read(app, "tiff")
    assert {i["name"]: i.get("from") for i in app.col.public()["items"]} == {"a.jxl": None, "a.tif": f.parent.name if out else None}
    assert not any("from" in i for i in was)                           # (nobody says it before it is known)
    if since != "cut":                                                 # (that one can't be converted at all)
        assert p["todo"] == (not out)


class Lazy:
    """Sums that never knows, and counts who asks."""
    asked = 0

    def of(self, keys, turn, wait=3):
        self.asked += 1
        return [None] * len(keys)


def many(n, copies=False):
    import types
    c = types.SimpleNamespace(turn=0, sent={}, items=[], made_in={}, results=None, near=None, told={}, done=True, picked=["D:\\F"], is_folder=True, root="D:\\F", _given="")
    for k in range(n):
        a = library.Item(f"a{k}", f"D:\\F\\d{k // 500}\\p{k}.{'tif' if copies else 'jxl'}", "", 1)
        b = library.Item(f"b{k}", f"D:\\F\\mine\\d{k // 500}\\p{k}.{'jpg' if copies else 'tif'}", "", 1)
        a.says, b.says, b.named = (), ("copy",) if copies else ("jxl",), None if copies else a.path.lower()
        c.items += [a, b]
    return c


def under_two_seconds(work, copies):
    """`work` with 20,000 photos, new ones each time (what was found is kept). Of this process's own processor, not of the
    clock: other programs at work are no fault of it. They slow the processor too, so one good time of five is enough."""
    took = []
    for _ in range(5):
        c = many(20000, copies)
        start = time.process_time()
        work(c)
        took.append(round(time.process_time() - start, 2))
        if took[-1] < 2:
            return
    raise AssertionError(took)


@pytest.mark.parametrize("copies", [False, True])
def test_all_of_them_are_looked_at_once_for_a_plan(monkeypatch, copies):
    """And not once for each photo: 20,000 took three minutes after every choice on the page."""
    looks, real = [], results._find
    monkeypatch.setattr(results, "_find", lambda *a: (looks.append(1), real(*a))[1])
    waits, wait = [], results.waiting
    monkeypatch.setattr(results, "waiting", lambda c: (waits.append(1), wait(c))[1])
    said = []
    for n in (50, 20000):
        c, s = many(n, copies), Lazy()
        looks.clear(), waits.clear()
        assert results.prove(c, c.items, s, 1) == n
        said.append((len(looks), len(waits), s.asked))
        assert len(waits) <= 2 and len(looks) <= 1, said
    assert said[0] == said[1] and said[1][1] <= 2, said
    under_two_seconds(lambda c: results.prove(c, c.items, Lazy(), 1), copies)
    # The same when all is known: nothing is waited for, and all of them are left out.
    monkeypatch.setattr(convert.Sums, "known", staticmethod(lambda k: k[0] != "taken"))
    c = many(20000, copies)
    assert results.prove(c, c.items, Lazy(), 1) == 0 and len(results.of(c)) == 20000
    under_two_seconds(lambda c: (results.prove(c, c.items, Lazy(), 1), results.of(c)), copies)


def test_the_look_of_a_routine_asks_once_too(monkeypatch):
    waits, wait = [], results.waiting
    monkeypatch.setattr(results, "waiting", lambda c: (waits.append(1), wait(c))[1])
    monkeypatch.setattr(convert.Sums, "ask", staticmethod(lambda probe, keys: keys))
    c = many(3000)
    results._read_now(c, c.items)
    assert len(waits) <= 2


def moment(f, when):
    subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", f"-DateTimeOriginal={when}", str(f)], check=True, capture_output=True)


def jpg(f, seed=1, when="2024:05:01 10:00:00"):
    from PIL import Image
    f.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.random.default_rng(seed).integers(0, 255, (40, 60, 3), np.uint8)).save(f, quality=90)
    moment(f, when)


@needs
@pytest.mark.parametrize("mode", [3, 5])
def test_a_jpeg_that_was_taken_out_and_edited(app, tmp_path, mode):
    """Its JXL lies there, but the edit is nowhere else. The sum in checksums.md5 tells."""
    t, src = tmp_path / "Trip", tmp_path / "src"
    for n, x in enumerate("abc"):
        jpg(src / f"{x}.jpg", n)
    by_script(engine.TRANSCODER, src, t / "Day", "--mode", 0, "--force-transcode", "--effort", 1)
    by_script(engine.TRANSCODER, t, "--mode", mode, "--force-transcode", "--decode")
    back = sorted(t.rglob("*.jpg"))
    folder = back[0].parent.name
    left = lambda: {Path(k).name for k, v in found(app, t).items() if v == folder}
    assert len(back) == 3 and left() == {"a.jpg", "b.jpg", "c.jpg"}
    jpg(back[1], 50)                                                   # the same moment, other pixels
    os.utime(back[2])                                                  # (a date proves nothing)
    assert left() == {"a.jpg", "c.jpg"}
    assert read(app, "jpeg")["todo"] == 1
    (t / "Day/checksums.md5").unlink()                                 # nothing says it any more: they are photos
    convert._asked.clear()
    assert left() == set()


@needs
def test_a_jxl_whose_jpeg_was_saved_again_holds_the_first_one(app, tmp_path):
    t = tmp_path / "Card"
    jpg(t / "a.jpg", 1), jpg(t / "b.jpg", 2)
    by_script(engine.TRANSCODER, t, "--mode", 3, "--force-transcode", "--effort", 1)
    assert found(app, t) == {"converted_jxl/a.jxl": "converted_jxl", "converted_jxl/b.jxl": "converted_jxl"}
    jpg(t / "a.jpg", 9)
    later = time.time() + 5
    os.utime(t / "a.jpg", (later, later)), os.utime(t / "b.jpg", (later, later))
    assert found(app, t) == {"converted_jxl/b.jxl": "converted_jxl"}


@needs
@pytest.mark.parametrize("where", ["from Anna", "recovered_jpeg", "."])
def test_a_copy_that_shares_only_its_number(app, tmp_path, where):
    """Somebody else's DSC_0001: the scripts' own witness is the moment the picture was taken."""
    t, src = tmp_path / "Italy", tmp_path / "src"
    for n in (1, 2, 3):
        tif(src / f"DSC_{n}.tif", n)
        moment(src / f"DSC_{n}.tif", f"2024:05:0{n} 10:00:00")
    opened(app, src)
    app.outs["srgb"] = str(t / where)
    q = {"task": "srgb", "kinds": ["tiff"], "opts": {"format": "jpeg"}}
    app.call("run", {**q, "seen": app.call("plan", q)["sign"]})
    app.run.wait(60)
    for n in (1, 2, 3):
        tif(t / f"DSC_{n}.tif", 40 + n)
    moment(t / "DSC_1.tif", "2021:01:01 08:00:00"), moment(t / "DSC_2.tif", "2024:05:02 10:00:00")      # another photo; the same; and one that names none
    assert {Path(x).name for x in found(app, t)} == {"DSC_2.jpg", "DSC_3.jpg"}


@needs
@pytest.mark.parametrize("small", [False, True])
def test_a_scan_that_came_back_needs_all_of_its_pages(app, tmp_path, small):
    from test_gui_pages import scan
    t = tmp_path / "Trip"
    scan(tmp_path / "src/s.tif", small=small)
    (t / "m").mkdir(parents=True)
    by_script(engine.ENCODER, tmp_path / "src", t / "m", "--mode", 0, "--distance", 0, "--effort", 1, *(["--thumbnail-mode", "include"] if small else []))
    pages = sorted((t / "m").glob("*.jxl"))
    assert len(pages) == 2 + small
    by_script(engine.DECODER, t / "m", t / "mine", "--mode", 0)
    by_script(engine.DECODER, t / "m", t / "large", "--mode", 0, "--thumbnail-handling", "ignore")
    assert found(app, t) == {"mine/s.tif": "mine", "large/s.tif": "large"}
    for f in pages:
        b = f.read_bytes()
        f.unlink()
        assert found(app, t) == {}
        f.write_bytes(b)
    edit(t / "mine/s.tif", lambda a: [*a[:-1], a[-1] ^ 1])             # its last page alone
    assert found(app, t) == {"large/s.tif": "large"}


@needs
def test_until_they_are_read_convert_says_so_and_begins_nothing(app, tmp_path, monkeypatch):
    import threading
    t = tmp_path / "Trip"
    tif(tmp_path / "src/a.tif"), tif(tmp_path / "src/b.tif", 2)
    (t / "m").mkdir(parents=True)
    by_script(engine.ENCODER, tmp_path / "src", t / "m", "--mode", 0, "--distance", 0, "--effort", 1)
    by_script(engine.DECODER, t / "m", t / "mine", "--mode", 0)
    edit(t / "mine/b.tif")
    tif(t / "new.tif", 5)
    gate, real, begun, heard = threading.Event(), engine.Probe.ask, [], []

    def ask(self, **q):
        if q["op"] == "came_back":
            begun.append(os.path.basename(q["tiff"]))
            while not gate.is_set() and not self.ended:
                time.sleep(0.01)
            if self.ended:
                raise RuntimeError("the probe ended")
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", ask)
    monkeypatch.setattr(app, "notify", lambda ev: heard.append(ev["t"]))
    opened(app, t)
    assert not begun                                                   # nobody has asked for them
    q = lambda *kinds, **k: {"task": "masters", "kinds": list(kinds), "opts": {"d": 0, "e": 1, "verify": False}, **k}
    p = app.call("plan", q("tiff"))
    assert (p["reading"], p["proving"], p["todo"], p["comparing"]) == (True, 2, 0, 0) and len(begun) == 1
    with pytest.raises(convert.Problem, match="err.nothing"):
        app.call("run", {**q("tiff"), "seen": p["sign"]})
    assert app.call("plan", q("jxl"))["proving"] == 0 and app.sums.probe is None      # other photos: that ends it
    p = app.call("plan", q("tiff", made=["tiff"]))                     # by hand, or "Include": nothing to be read
    assert (p["reading"], p["proving"], p["todo"]) == (False, 0, 3) and len(begun) == 1
    assert app.call("plan", q("tiff"))["proving"] == 2
    del heard[:]
    gate.set()
    assert read(app, "tiff")["todo"] == 2                              # the new one, and the one that was edited
    end = time.time() + 20
    while not ("photos" in heard and "compared" in heard):             # the page hears of both
        assert time.time() < end
        time.sleep(0.01)
    n = len(begun)
    opened(app, t)
    assert read(app, "tiff")["todo"] == 2 and len(begun) == n          # once each


@needs
@pytest.mark.parametrize("task,way", [("tiff", None), ("srgb", None), ("srgb", 2), ("phone", 2), ("tiff", 2)])
def test_results_in_a_folder_inside_the_photos_own(app, tmp_path, task, way):
    """The checker's third look: chosen by hand, made, opened again. The photos are the same ones as before."""
    t, back = tmp_path / "Trip", task == "tiff"
    tif(t / "top.tif"), tif(t / "a/one.tif", 2), tif(t / "b/two.tif", 3)
    if back:
        by_script(engine.ENCODER, t, "--mode", 8, "--distance", 0, "--effort", 1)
        for f in t.rglob("*.tif"):
            f.unlink()
    (t / "mine").mkdir()
    app.shell.pick_folder = lambda title: str(t / "mine")
    kinds = ["jxl" if back else "tiff"]
    opened(app, t)
    app.call("out", {"task": task, **({"way": 2} if way else {})})
    q = {"task": task, "kinds": kinds, "opts": {"format": "jpeg"} if not back else {}, "way": {"n": 2} if way else None}
    while (p := app.call("plan", q))["reading"]:
        time.sleep(0.02)
    app.call("run", {**q, "seen": p["sign"]})
    app.run.wait(60)
    assert len(app.run.ok) == 3 and not app.run.failed
    made = found(app, t)
    assert len(made) == 3 and all(f.startswith("mine/") for f in made)
    photos = [i["name"] for i in app.col.public()["items"] if "from" not in i]
    assert sorted(photos) == sorted(f"{n}.{'jxl' if back else 'tif'}" for n in ("one", "top", "two"))


@needs
def test_the_look_of_a_routine_finds_them_too(app, tmp_path):
    """It lists the folder by itself (in_routine): TIFFs that name their JXL, and copies, in folders of any name."""
    t, src = tmp_path / "Trip", tmp_path / "src"
    tif(src / "a.tif")
    by_script(engine.ENCODER, src / "a.tif", t, "--mode", 0, "--distance", 0, "--effort", 1)
    by_script(engine.DECODER, t / "a.jxl", t / "mine", "--mode", 0)
    tif(t / "d/b.tif", 2)
    by_script(engine.ENCODER, t / "d/b.tif", tmp_path / "m", "--mode", 0, "--distance", 0, "--effort", 1)
    by_script(engine.TRANSCODER, tmp_path / "m/b.jxl", t / "web/d", "--mode", 0, "--force-convert", "--decode", "--format", "jpeg", "--to-srgb")
    look = lambda task: results.in_routine(app, {"made": {"task": task}, "rows": [{"src": str(t), "dst": str(tmp_path / "out")}]})
    assert found(app, t) == {"mine/a.tif": "mine", "web/d/b.jpg": "web"}
    assert look("archive_tiff") == {"n": 1, "a": ["mine"], "beside": False} and look("archive_jpeg") in (None, {"n": 1, "a": ["web"], "beside": False})
    assert (look("archive_jpeg") is None) == (not results.taken_too(app, app.col, ("jpeg",)))      # (what the scripts pass over by themselves is no news)


@needs
def test_the_owner_s_exports_and_what_came_back(app, tmp_path):
    """His exports lie in 16B_TIFF, their masters in 16B_JXL. A TIFF that came back says so itself."""
    t = tmp_path / "Trip"
    a, b = t / "_EXPORT/16B_TIFF", t / "_EXPORT/16B_JXL"
    tif(a / "a.tif")
    b.mkdir()
    by_script(engine.ENCODER, a, b, "--mode", 0, "--distance", 0, "--effort", 1)
    assert found(app, t) == {}
    (a / "a.tif").unlink()
    by_script(engine.DECODER, b, a, "--mode", 0)
    assert found(app, t) == {"_EXPORT/16B_TIFF/a.tif": "16B_TIFF"}


@needs
def test_a_copy_beside_its_photo_says_so_itself(app, tmp_path):
    t = tmp_path / "Trip"
    tif(t / "a.tif"), tif(t / "b.tif", 2)
    opened(app, t)
    q = {"task": "srgb", "kinds": ["tiff"], "opts": {"format": "jpeg"}, "way": {"n": 8}}
    app.call("run", {**q, "seen": app.call("plan", q)["sign"]})
    app.run.wait(60)
    from PIL import Image
    Image.fromarray(np.zeros((40, 60, 3), np.uint8)).save(t / "c.jpg")
    tif(t / "c.tif", 3)                                                # a camera's JPEG beside its TIFF says nothing of the kind
    assert found(app, t) == {"a.jpg": "", "b.jpg": ""}
    (t / "a.tif").unlink()
    assert found(app, t) == {"b.jpg": ""}                              # its photo is not here: then it is one


@needs
@pytest.mark.parametrize("n", [1, 3, 5])
def test_tiffs_that_came_back_and_their_masters(app, tmp_path, n):
    """The folder opened again: the masters are what is there to work on, and nobody makes masters of the TIFFs."""
    t = tmp_path / "Trip" / "Day"
    tif(t / "a.tif"), tif(t / "b.tif", 2)
    subprocess.run(paths.script_command(engine.ENCODER) + [str(t), "--mode", "8", "--distance", "0", "--effort", "1"], capture_output=True, env=paths.child_env(), check=True)
    for f in t.glob("*.tif"):
        f.unlink()
    top = t if n == 1 else t.parent
    opened(app, top)
    q = {"task": "tiff", "kinds": ["jxl"], "opts": {}, "way": {"n": n}}
    while (p := app.call("plan", q))["reading"]:
        time.sleep(0.02)
    app.call("run", {**q, "seen": p["sign"]})
    app.run.wait(60)
    assert len(app.run.ok) == 2
    opened(app, top)
    read(app)
    assert {i["name"]: i.get("from") for i in app.col.public()["items"]} == {"a.jxl": None, "b.jxl": None, **dict.fromkeys(("a.tif", "b.tif"), {1: "converted_tiff"}.get(n, "TIFF_16bits"))}
    plan = lambda **k: app.call("plan", {"task": "masters", "kinds": ["tiff", "jxl"], "opts": {}, **k})
    assert plan()["todo"] == 0 and plan(made=["tiff"])["todo"] == 2      # "Include"
    assert plan(way={"n": 3})["todo"] == 0 and plan(way={"n": 3})["left_n"] == 0 and plan(way={"n": 3}, made=["tiff"])["todo"] == 2


def test_the_built_program_can_ask_where_the_photos_go(tmp_path, monkeypatch, capsys):
    """Its own scripts and those of the chosen folder; nobody else's."""
    from gui import where
    ran = []
    monkeypatch.setattr(where, "main", lambda: ran.append(sys.argv[1:]))
    argv = sys.argv[:]
    try:
        assert program.child(["--child", "where", str(paths.SCRIPTS_DIR)]) == 0 and ran == [[str(paths.SCRIPTS_DIR)]]
        assert program.child(["--child", "where", str(tmp_path)]) == 2 and len(ran) == 1
    finally:
        sys.argv[:] = argv
    assert "not the chosen" in capsys.readouterr().err


def test_the_menu_is_that_of_the_chosen_folder(tmp_path, monkeypatch):
    from gui import menu
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    kit = tmp_path / "My jxl-photo é"
    kit.mkdir()
    for n in toolkit.SCRIPTS:
        (kit / n).write_bytes((ROOT / n).read_bytes())
    own = paths.menu_command()
    monkeypatch.setattr(toolkit, "chosen", lambda: str(kit))
    assert paths.menu_command() == [own[0], str(kit / "jxl_photo.py")]
    monkeypatch.setattr(paths, "FROZEN", True)
    assert paths.menu_command() == [str(paths.APP_DIR / "jxl-photo-cui.exe"), str(kit / "jxl_photo.py")]
    # The built menu runs it, and it alone, with its own scripts and the tools as at a prompt.
    ran, was, folders = [], os.environ["PATH"], sys.path[:]
    monkeypatch.setattr(menu.runpy, "run_path", lambda f, **k: ran.append((f, sys.path[0], os.environ["PATH"].startswith(was), "JXLPHOTO_LOG_DIR" in os.environ)))
    monkeypatch.delenv("JXLPHOTO_LOG_DIR", raising=False)
    argv = sys.argv[:]
    try:
        assert menu.main([str(kit / "jxl_photo.py")]) == 0 and ran == [(str(kit / "jxl_photo.py"), str(kit), True, False)]
        monkeypatch.setattr(toolkit, "chosen", lambda: "")
        assert menu.main([str(kit / "jxl_photo.py")]) == 1 and len(ran) == 1
    finally:
        os.environ["PATH"], sys.path[:], sys.argv[:] = was, folders, argv


def test_a_script_that_ends_without_a_word_leaves_its_code(tmp_path):
    s = engine.Serve(engine.ENCODER, engine.encoder_opts(0.1, 1))
    s._line()                                                          # it is ready
    s.ready = True
    s.child.p.kill()
    with pytest.raises(RuntimeError, match=r"jxl_tiff_encoder.py ended \(exit code 1\)"):
        s.job(tmp_path / "a.tif", tmp_path)
    s.child.done()
