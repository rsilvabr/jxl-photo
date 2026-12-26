"""Before a script starts: one question, asked by every door (gui/safe.py).

| the scripts, or the settings                                       | then                                        |
|---|---|
| are set to delete, before the window opened or while it is open    | nothing starts: not the press, not Compare   |
| give film scans another distance since the page was drawn          | nothing starts; the page says it anew        |
| ... saved once more while they were being asked                    | seen at the next press                       |
| ... while a run works, before the first scan                       | the run goes on with those of the press      |
| ask for TIFFs of 8 bits while a run works, and then "Light"        | all in 16, with the time that Light gives    |
| are damaged, or there is no file                                   | the scripts' own, for the whole run          |
"""
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import calls, engine, paths, server, shell  # noqa: E402
from test_gui_ways import files, opened, photos, picture, pytestmark  # noqa: E402, F401


@pytest.fixture
def mine(tmp_path, monkeypatch):
    """A window over scripts of its own, that can be changed by hand."""
    src = tmp_path / "src"
    shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns("tests", "docs", "tools", "gui", "dist", "build", ".*", "__pycache__"))
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data")), monkeypatch.setenv("JXLPHOTO_SETTINGS", str(tmp_path / "settings.json"))
    monkeypatch.setattr(paths, "SCRIPTS_DIR", src)
    engine.probe.rest()
    a = []

    def begin():
        a.append(server.App(shell.NoShell()))
        a[0].about_known.wait(60)
        return a[0]
    begin.src, begin.settings = src, tmp_path / "settings.json"
    yield begin
    for x in a:
        x.close()
    engine.probe.rest()


def set_to_delete(src, script):
    f = src / script
    s = f.read_text("utf-8")
    new = re.sub(r"^DELETE_CONFIRM = True", "DELETE_CONFIRM = False", re.sub(r"^DELETE_SOURCE = False", "DELETE_SOURCE = True", s, flags=re.M), flags=re.M)
    assert new != s
    f.write_text(new, "utf-8")


@pytest.mark.parametrize("script", [engine.ENCODER, engine.RECOMPRESSOR])
@pytest.mark.parametrize("since", ["before it was opened", "while it is open"])
def test_scripts_that_are_set_to_delete(mine, photos, tmp_path, script, since):  # noqa: F811
    """Neither a press nor Compare; and all by the same words."""
    t = tmp_path / "Trip"
    t.mkdir()
    shutil.copy(photos / "top.tif", t / "a.tif"), shutil.copy(photos / "JXL/m0.jxl", t / "d.jxl")
    was = files(t)
    if since == "before it was opened":
        set_to_delete(mine.src, script)
    a = mine()
    opened(a, t)
    o = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1}, "way": {"n": 8}}
    light = {"task": "light", "kinds": ["jxl"], "opts": {"d": 1, "e": 1}, "way": None}
    if since == "while it is open":
        set_to_delete(mine.src, script)
    tif, jxl = (next(i.id for i in a.col.items if i.kind == k) for k in ("tiff", "jxl"))
    for name, q in (("run", o), ("run", light), ("want", {"id": tif, "d": 0.1, "e": 7}), ("open", {"id": jxl, "copy": {"long": 320, "sharpen": "none"}})):
        with pytest.raises(calls.Problem) as e:
            a.call(name, q)
        assert (e.value.key, e.value.detail) == ("err.unsafe", script[:-3] + ".DELETE_SOURCE"), name
    assert a.about["unsafe"] and a.run is None and files(t) == was and sorted(x.name for x in tmp_path.iterdir() if "Trip" in x.name) == ["Trip"]
    a.call("open", {"id": tif})                                       # a photo can still be looked at


def test_every_door_asks_the_one_question():
    """Whoever starts a script that is given the user's photos asks safe.py first; the word is read nowhere else."""
    of = lambda f: (ROOT / "gui" / f).read_text("utf-8")
    assert [f.name for f in (ROOT / "gui").glob("*.py") if re.search(r"""["']unsafe["']""", f.read_text("utf-8"))] == ["probe.py", "safe.py", "server.py"]      # (asked, judged, and empty until it is known)
    starts = {f.name for f in (ROOT / "gui").glob("*.py") if re.search(r"engine\.(Serve|run_recompressor)\(|script_command\(", f.read_text("utf-8"))}
    assert starts == {"command.py", "compare.py", "convert.py", "engine.py", "paths.py"}
    assert all("safe.ask(app)" in of(f) for f in ("command.py", "compare.py", "convert.py"))


def test_the_settings_give_scans_another_distance_since(mine, tmp_path):  # noqa: F811
    """Changed in the menu while the window is open: nothing begins at a distance the page never named."""
    t = tmp_path / "Trip"
    t.mkdir()
    tifffile.imwrite(t / "s.tif", picture(6), photometric="rgb", software="SilverFast 8")
    a = mine()
    opened(a, t)
    q = {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0, "e": 1, "verify": False}, "way": None}
    p = a.call("plan", q)
    assert p["scans"]["d"] == 0
    mine.settings.write_text(json.dumps({"jxl_tiff_encoder": {"SCAN_DISTANCE": 0.5}}), "utf-8")
    with pytest.raises(calls.Problem, match="run.changed"):
        a.call("run", {**q, "seen": p["sign"]})
    assert a.run is None and a.about["scan_distance"] == 0.5
    p = a.call("plan", q)
    assert p["scans"]["d"] == 0.5
    a.call("run", {**q, "seen": p["sign"]})
    a.run.wait(60)
    assert engine.probe.ask(op="what", file=str(tmp_path / "Trip - JXL masters" / "s.jxl"))["distance"] == 0.5


def noisy(seed):
    import numpy as np
    return np.random.default_rng(seed).integers(0, 65535, (60, 80, 3), np.uint16)


SCANS = lambda d: json.dumps({"jxl_tiff_encoder": {"SCAN_DISTANCE": d}})


def test_saved_once_more_while_they_were_asked(mine, monkeypatch):
    from gui import safe
    mine.settings.write_text(SCANS(0), "utf-8")
    a, real = mine(), engine.probe.ask
    mine.settings.write_text(SCANS(0.25), "utf-8")

    def late(**q):
        r = real(**q)
        if q["op"] == "about":
            mine.settings.write_text(SCANS(0.75), "utf-8")
        return r
    monkeypatch.setattr(engine.probe, "ask", late)
    assert safe.ask(a) is True and safe.settings() is None            # no run begins with settings nobody was told
    monkeypatch.setattr(engine.probe, "ask", real)
    assert safe.ask(a) is True and a.about["scan_distance"] == 0.75 and safe.settings() == SCANS(0.75).encode()


@pytest.mark.parametrize("now", ["another", "damaged", "none"])
def test_changed_while_a_run_works(mine, tmp_path, monkeypatch, now):
    """JPEGs first, then the scans: the encoder starts long after the press."""
    from PIL import Image
    from gui import convert
    t = tmp_path / "Trip"
    t.mkdir()
    for k in range(2):
        Image.fromarray((noisy(k) >> 8).astype("uint8")).save(t / f"a{k}.jpg", quality=95)
        tifffile.imwrite(t / f"s{k}.tif", noisy(k + 9), photometric="rgb", software="SilverFast 8")
    if now != "none":
        mine.settings.write_text(SCANS(0) if now == "another" else '{"jxl_tiff', "utf-8")
    a = mine()
    opened(a, t)
    real, n = convert.Run._one, []

    def one(self, serves, i, it, *x):
        if not n:
            mine.settings.write_text(SCANS(1), "utf-8")
        n.append(it.name)
        return real(self, serves, i, it, *x)
    monkeypatch.setattr(convert.Run, "_one", one)
    q = {"task": "masters", "kinds": ["tiff", "jpeg"], "opts": {"d": 0.1, "e": 1, "verify": False, "lanes": 1}}
    a.call("run", {**q, "seen": a.call("plan", q)["sign"]})
    a.run.wait(90)
    assert n[0].endswith(".jpg") and not a.run.failed
    out = tmp_path / "Trip - JXL masters"
    assert [engine.probe.ask(op="what", file=str(out / f"s{k}.jxl"))["distance"] for k in range(2)] == [0, 0]


def test_the_depth_stays_after_a_press_on_light(mine, tmp_path, monkeypatch):
    from gui import convert
    from test_gui_ways import go
    t = tmp_path / "Trip"
    t.mkdir()
    for k in range(3):
        tifffile.imwrite(t / f"s{k}.tif", noisy(k), photometric="rgb", software="Capture One")
    a = mine()
    opened(a, t)
    go(a, "masters", None, kinds=["tiff"], opts={"d": 0.1, "e": 1, "verify": False, "lanes": 1})
    opened(a, tmp_path / "Trip - JXL masters")
    real, n = convert.Run._one, []

    def one(self, *x):
        real(self, *x)
        n.append(1)
        if len(n) == 1:
            mine.settings.write_text(json.dumps({"jxl_tiff_decoder": {"DJXL_OUTPUT_DEPTH": 8}}), "utf-8")
            a.call("control", {"do": "pace", "how": "light"})
    monkeypatch.setattr(convert.Run, "_one", one)
    p, r = go(a, "tiff", None, kinds=["jxl"], opts={"lanes": 1})
    made = sorted(Path(r["folder"]).glob("*.tif"))
    assert len(made) == 3 and {str(tifffile.TiffFile(f).pages[0].dtype) for f in made} == {"uint16"}
    assert "DJXL_OUTPUT_DEPTH" not in (a.run.patient or "") and "DJXL_TIMEOUT" in a.run.patient
