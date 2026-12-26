""""Do it again" (gui/again.py, gui/web/more.js): from History to Convert, with the photos, the
way and the choices of then. Nothing starts by itself.

  a folder, some photos, a mode, a folder of one's own, "all in one folder", kinds, choices     as they were
  the folder is gone                     refused with its name; what is open stays open
  some of the photos are gone            the others, and how many are not there
  noted by an earlier version            the folder, and it is said
  "as the settings say"                  what they said then is noted; they say another thing now: chosen as it was, and both are said
  the profile is gone, the distance too low for this libjxl, a mode not possible, the drive of
  the results gone, what was chosen is not there any more                                       said, each by itself
"""
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import again as again_, calls, convert, memory, paths, profiles, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from test_gui_more import chosen, layered, profile  # noqa: E402
from test_gui_ways import FLAT, always_four, app, files, go, opened, picture, until  # noqa: E402, F401

pytestmark = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")
browser = pytest.mark.skipif(not shell.EdgeShell.find_browser(), reason="needs Edge")


def trip(folder):
    from PIL import Image
    (folder / "in").mkdir(parents=True)
    for n, f in enumerate(("a.tif", "in/b.tif")):
        tifffile.imwrite(folder / f, picture(n), photometric="rgb", software="Capture One")
    Image.fromarray((picture(5) >> 8).astype("uint8")).save(folder / "c.jpg", quality=92)
    return folder


def last():
    return memory.runs()[-1]


def again(app):  # noqa: F811
    r = app.call("again", {"run": last()["id"]})
    until(lambda: app.col.done)
    return r


def asked(r):
    return {k: r[k] for k in ("task", "way", "kinds", "made")}


CASES = [("masters", None, ["tiff"], {"d": 0.3, "e": 1, "verify": False, "scan": 0.1, "beside": True}),
         ("masters", {"n": 3, "sub": ""}, ["tiff", "jpeg"], {"d": 0, "e": 1, "verify": True}),
         ("phone", {"n": 2, "sub": ""}, ["tiff", "jpeg"], {"format": "png", "bits": 16, "icc": "adobe", "long": 0, "sharpen": "print"}),
         ("srgb", {"n": 5, "sub": ""}, ["jpeg"], {"format": "jpeg", "quality": 77})]


@pytest.mark.parametrize("task,way,kinds,opts", CASES)
def test_as_it_was(app, tmp_path, task, way, kinds, opts):  # noqa: F811
    t = trip(tmp_path / "Trip")
    opened(app, t)
    app.shell.pick_folder = lambda title: str(tmp_path / FLAT)
    if way and way["n"] == 2:
        app.call("out", {"task": task, "way": 2})
    p, r = go(app, task, way, kinds=kinds, opts=opts)
    assert r["ok"] == p["todo"] > 0
    was = files(tmp_path)
    opened(app, tmp_path / "Trip" / "in")                            # something else is open since
    a = again(app)
    assert asked(a) == {"task": task, "way": way, "kinds": kinds, "made": []} and a["said"] == [] and a["photos"]["root"] == str(t)
    assert {k: a["opts"][k] for k in opts} == opts and "lanes" not in a["opts"]
    # The same plan as then: all of it is there now, in the very same places.
    q = app.call("plan", {"task": a["task"], "opts": a["opts"], "kinds": a["kinds"], "made": a["made"], "way": a["way"]})
    assert q["out"] == p["out"] and q["todo"] == 0 and q["exists_n"] + q["notfor_n"] == p["todo"]
    assert not app.run.busy and {k: v for k, v in files(tmp_path).items() if "data" not in k} == {k: v for k, v in was.items() if "data" not in k}


def test_photos_that_were_picked_and_a_folder_of_ones_own(app, tmp_path):  # noqa: F811
    t = trip(tmp_path / "Trip")
    opened(app, t / "a.tif", t / "in" / "b.tif")
    app.shell.pick_folder = lambda title: str(tmp_path / "mine")
    app.call("out", {"task": "masters"})
    go(app, "masters", None, kinds=["tiff"], opts={"e": 1, "verify": False})
    a = again(app)
    assert [i["name"] for i in a["photos"]["items"]] == [] or len(app.col.items) == 2
    assert app.outs == {"masters": str(tmp_path / "mine")} and a["said"] == [] and sorted(i.name for i in app.col.items) == ["a.tif", "b.tif"]
    (t / "a.tif").unlink()
    a = again(app)
    assert a["said"] == [["again.some", {"n": 1}]] and [i.name for i in app.col.items] == ["b.tif"]


def test_what_is_gone_is_refused_and_what_is_open_stays(app, tmp_path):  # noqa: F811
    t = trip(tmp_path / "Trip")
    opened(app, t)
    go(app, "masters", None, kinds=["tiff"], opts={"e": 1, "verify": False})
    other = trip(tmp_path / "Other")
    opened(app, other)
    shutil.move(t, tmp_path / "Moved")
    with pytest.raises(calls.Problem) as e:
        again(app)
    assert (e.value.key, e.value.detail) == ("again.gone", str(t)) and app.col.root == str(other)
    with pytest.raises(calls.Problem, match="err.gone"):
        app.call("again", {"run": "nothing"})


def change(**more):
    """The last run as another version, or another time, would have noted it."""
    def put(d):
        r = d["runs"][-1]
        for k, v in more.items():
            r.pop(k) if v is None else r.update({k: {**r[k], **v} if isinstance(v, dict) and isinstance(r.get(k), dict) else v})
    paths.update_json(memory.file(), put)


def test_what_is_not_possible_any_more_is_said(app, tmp_path, monkeypatch):  # noqa: F811
    t = trip(tmp_path / "Trip")
    icc = chosen(app, tmp_path, profile())["icc"]
    opened(app, t)
    go(app, "phone", None, kinds=["tiff"], opts={"icc": icc, "e": 1, "format": "jpeg"})
    shutil.rmtree(profiles.home())
    a = again(app)
    assert a["said"] == [["again.profile", {}]] and a["opts"]["icc"] == "srgb"
    change(asked=None, opts={"icc": "srgb"})
    a = again(app)
    assert a["said"] == [["again.old", {}]] and a["kinds"] == [] and len(app.col.items) == 3
    go(app, "masters", None, kinds=["tiff"], opts={"e": 1, "verify": False})
    monkeypatch.setattr(convert.programs, "fine", lambda: False)
    change(opts={"d": 0.02, "scan": 0.01})
    assert again(app)["said"] == [["again.d", {"a": 0.02, "b": 0.05}], ["again.scan", {"a": 0.01, "b": 0.05}]]
    drive_, gone = again_._drive, []
    monkeypatch.setattr(again_, "_drive", lambda f: drive_(f) if not f.startswith("Q:") else gone.append(f))      # (somebody may have a Q: here)
    change(opts={"d": 0.1, "scan": None}, folder=r"Q:\Gone\Trip - JXL masters")
    a = again(app)
    assert a["said"] == [["again.out", {"a": r"Q:\Gone\Trip - JXL masters"}]] and not app.outs
    change(task="tiff", opts={"d": 0.1}, folder=str(tmp_path / "x"), way={"n": 4, "sub": ""})
    a = again(app)
    assert a["said"] == [["again.way", {"n": "4"}]] and a["way"] is None
    change(task="phone", opts={"long": "wide"}, way={"n": 7, "sub": "../x"})
    a = again(app)
    assert a["said"][0] == ["again.opts", {}] and a["way"] is None and a["opts"]["long"] == 3072
    assert all(k in json.loads((ROOT / "gui/web/strings/more.json").read_text("utf-8")) for k in ("again.some", "again.many", "again.old", "again.profile", "again.opts", "again.d", "again.scan", "again.way", "again.out"))


def test_what_the_settings_said_then(app, tmp_path):  # noqa: F811
    t = trip(tmp_path / "Trip")
    tifffile.imwrite(t / "s.tif", picture(6), photometric="rgb", software="SilverFast 8")
    opened(app, t)
    go(app, "masters", None, kinds=["tiff"], opts={"d": 0.1, "e": 1, "verify": False})
    assert last()["asked"]["used"] == {"scan": 0}
    about = app.about
    a = again(app)
    assert a["said"] == [] and a["opts"]["scan"] is None                 # the settings say the same: nothing to choose
    app.about = {**about, "scan_distance": 0.5}
    a = again(app)
    assert a["said"] == [["again.scan_set", {"a": 0, "b": 0.5}]] and a["opts"]["scan"] == 0
    shutil.rmtree(tmp_path / "Trip - JXL masters")
    assert app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": a["opts"]})["scans"] == {"n": 1, "guess": False, "d": 0, "chosen": True}
    app.about = {**about, "scan_distance": None}                         # "as the other photos": 0.1
    assert again(app)["said"] == [["again.scan_set", {"a": 0, "b": 0.1}]]
    change(asked={"kinds": ["jpeg"]})
    assert again(app)["said"] == []                                      # no scans among them
    change(asked={"kinds": ["tiff"], "used": {"scan": "x"}})
    assert again(app)["said"] == []
    # Lighter copies follow the settings too, and there is nothing to choose there: said all the same.
    change(asked={"used": {"scan": 0}}, task="light", opts={**convert.DEFAULTS["light"], "scan": None})
    a = again(app)
    assert a["said"] == [["again.scan_other", {"a": 0, "b": 1.0}]] and "scan" not in a["opts"]
    change(task="tiff", opts={"bits": 0, "pack": ""}, asked={"kinds": ["jxl"], "used": {"bits": 16, "pack": "zip"}})
    app.about = {**about, "tiff": {"bits": 8, "pack": "lzw"}}
    a = again(app)
    assert a["said"] == [["again.bits_set", {"a": 16, "b": 8}], ["again.pack_set", {"a": "zip", "b": "lzw"}]] and (a["opts"]["bits"], a["opts"]["pack"]) == (16, "zip")
    change(opts={"bits": 8, "pack": "lzw"}, asked={"used": {"bits": 8, "pack": "lzw"}})
    app.about = about
    assert again(app)["said"] == []                                      # chosen by hand then: it is chosen now
    words = json.loads((ROOT / "gui/web/strings/more.json").read_text("utf-8"))
    assert all(k in words for k in ("again.scan_set", "again.scan_other", "again.bits_set", "again.pack_set"))


def test_nobody_else_is_told_what_was_picked(app, tmp_path):  # noqa: F811
    t = trip(tmp_path / "Trip")
    opened(app, t)
    go(app, "masters", None, kinds=["tiff"], opts={"e": 1, "verify": False})
    r = memory.public()["runs"][0]
    assert not {"asked", "opts", "items"} & r.keys() and last()["asked"]["picked"] == [str(t)] and last()["asked"]["picked_n"] == 1


# --- the page ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("page")
    trip(d / "Trip"), trip(d / "Other"), layered(d / "Trip" / "layers.tif", 3)
    with drive.Session([d / "Trip"], data=d / "data", size=(1200, 860), env={"JXLPHOTO_SETTINGS": ""}) as s:
        s.dir = d
        s.wait("App.photos?.done && App.about")
        s.js("App.state.settings.hinted = true; language('en')")
        yield s
        assert not [x for x in s.log if "409" not in x and "status of 400" not in x], s.log


READY = "Convert.plan && !Convert.waiting && !Convert.plan.reading && App.photos.done"


@browser
def test_from_history_to_the_button(page):
    s = page
    s.js("go('convert')")
    s.wait(READY)
    s.js("App.kinds = new Set(['tiff']); App.byHand = new Set(['tiff']); App.kindsTouched = true; Object.assign(Convert.opts.masters, { d: 0.5, e: 1, verify: false, beside: true }); Convert.touched = true; Convert.render(); Ways.pick(5)")
    s.js("new Promise(r => setTimeout(r, 200))")
    s.wait(READY + " && Convert.plan.way?.n === 5")
    assert s.js("Convert.plan.todo") == 3 and "the original is copied beside it" in s.js("$('#cv-panel').innerText")
    s.js("$('#cv-go').click()")
    s.wait("Convert.run?.state === 'done'", 90)
    text = s.js("$('#cv').innerText")
    assert "1 original lies beside its JXL now" in text and "save a preset in the JXL Photo menu" in text
    s.wait("History.m.runs.length")                                   # (written down a moment after the end)
    s.js("emit('collection', App.photos); Convert.opts.masters.d = 0.1; go('history')")
    assert "1 original beside its JXL" in s.js("$('#hs').innerText")
    s.js("$('#hs [data-again]').click()")
    s.wait("App.screen === 'convert' && " + READY)
    assert s.js("[Convert.task, Convert.opts.masters.d, Convert.opts.masters.beside, Ways.way.n, [...App.kinds].join(), Convert.busy || false, !!$('#cv-again')]") == ["masters", 0.5, True, 5, "tiff", False, True]
    said = s.js("$('#cv-again').innerText")
    assert said.startswith("As today at ") and "Nothing has started" in said and s.js("$('#cv-again').children.length") == 1
    assert s.js("Convert.plan.exists_n") == 3 and s.js("$('#cv-go').disabled") is True
    # Other photos: it is over.
    s.js("post('again', {run: History.m.runs[0].id}).then(a => Photos.set(a.photos))")
    s.wait("!$('#cv-again') || App.photos.done")
    s.js("go('photos'); go('convert')")
    s.wait(READY)
    assert s.js("$('#cv-again')") is None and s.js("Convert.opts.masters.beside") is True


@browser
def test_what_is_not_there_is_said_on_the_page(page):
    s = page
    s.js("go('history')")
    if not s.js("!!$('#hs [data-again]')"):                          # (the other test has not run here)
        s.js("App.kinds = new Set(['tiff']); App.kindsTouched = true; Object.assign(Convert.opts.masters, { e: 1, verify: false }); go('convert')")
        s.wait(READY)
        s.js("$('#cv-go').click()")
        s.wait("Convert.run?.state === 'done'", 90)
        s.js("go('history')")
        s.wait("$('#hs [data-again]')")
    for f in (s.dir / "Trip").rglob("*.tif"):
        f.rename(f.with_suffix(".was"))
    for lang, words in (("en", "None of the kinds of photos chosen then (TIFF) is there any more."), ("pt", "Nenhum dos tipos de foto escolhidos daquela vez (TIFF) está mais lá.")):
        s.js(f"language('{lang}'); go('history')")
        s.js("$('#hs [data-again]').click()")
        s.wait(f"App.screen === 'convert' && App.photos.done && $('#cv-again')?.innerText.includes({json.dumps(words)})")
    s.js("language('en'); go('history')")
    os.rename(s.dir / "Trip", s.dir / "Trip2")
    s.js("$('#hs [data-again]').click()")
    s.wait("!$('#toast').hidden")
    assert "Is their drive plugged in?" in s.js("$('#toast').innerText") and s.js("App.screen") == "history"
    s.js("$('#toast').hidden = true")
    os.rename(s.dir / "Trip2", s.dir / "Trip")
    for f in (s.dir / "Trip").rglob("*.was"):
        f.rename(f.with_suffix(".tif"))
