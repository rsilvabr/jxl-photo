"""The two borders of a master, each where it counts (gui/convert.py: MASTERS, FREES; gui/aside.py: MASTER).

  0.3, the word        History says of a conversion what Convert said of it: the record holds the border it went by. A record
                       without one is of an older version, and is judged by its distances
  0.1, the TIFF goes   Free up space never takes a TIFF whose JXL is above it, whatever the encoder's own limit says:
                       MASTER_MAX_DISTANCE as shipped, or raised by hand     0, 0.05 and 0.1 go; 0.11 and 0.3 stay, with the reason
                       lowered by hand                                       that one counts
                       the last step, deleting for good                      the same for what lies in a dated folder
                       an answer without a distance                          stays

The photos are drawn, on a letter of the test's own (gui_aside_helper.py), by a copy of the scripts whose folder of originals
has another name than the real one.
"""
import datetime
import json
import os
import re
import shutil
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")

import gui_aside_helper as h  # noqa: E402
from _kept_bytecode import keep  # noqa: E402
from gui import aside, convert, engine, memory, others, paths  # noqa: E402
from test_gui_aside_page import Lab  # noqa: E402
from test_gui_command import mine  # noqa: E402, F401
from test_gui_today import needs  # noqa: E402
from test_gui_ways import go, opened, picture  # noqa: E402

# --- 0.3: what History calls it ---------------------------------------------------------------------------


@needs
@pytest.mark.parametrize("d,scans,copies", [(0.2, 0.5, True), (0.3, 1, True), (0.2, 0.3, False), (0.3, 0, False), (0.5, 0, True)])
def test_history_says_what_convert_said(mine, tmp_path, d, scans, copies):  # noqa: F811
    """The distance of the scans is that of the scripts' settings: no choice of the page names it."""
    t = tmp_path / "Trip"
    t.mkdir()
    for n, soft in (("a", "Capture One"), ("s", "SilverFast 8")):
        tifffile.imwrite(t / f"{n}.tif", picture(len(soft)), photometric="rgb", software=soft)
    mine.settings.write_text(json.dumps({"jxl_tiff_encoder": {"SCAN_DISTANCE": scans}}), "utf-8")
    app = mine()
    opened(app, t)
    p, r = go(app, "masters", None, kinds=["tiff"], opts={"d": d, "e": 1, "verify": False})
    shown = lambda: app.call("history", {})["runs"][0]
    assert p["above_any"] is r["above_any"] is shown()["above_any"] is copies and "border" not in shown()
    run = memory.runs()[-1]
    assert run["border"] == convert.MASTERS and run["opts"]["scan"] is None
    assert memory.begun(app.run.plan, 1.0)["border"] == convert.MASTERS                # (what is left of a run that was killed says it too)


@pytest.mark.parametrize("d,scan,said,copies", [(0.2, None, True, False), (0.3, None, True, False), (0.5, None, True, True), (0.05, None, True, True), (0.2, 0.5, True, True), (0.2, None, False, False)])
def test_a_record_without_the_border_is_judged_by_its_distances(d, scan, said, copies):
    old = {"task": "masters", "above_any": said, "opts": {"d": d, "scan": scan}, "asked": {"kinds": ["tiff"]}}
    assert memory._copies(old) is copies
    for bad in (None, "0.3", True, float("nan")):
        assert memory._copies({**old, "border": bad}) is copies or bad is True
    assert memory._copies({**old, "border": 0.3}) is said


# --- 0.1: which TIFFs may go ------------------------------------------------------------------------------

NAME, FILES = "border test set aside", {"f0": 0.0, "f0.05": 0.05, "f0.1": 0.1, "f0.11": 0.11, "f0.3": 0.3}
SHIPPED = "\nMASTER_MAX_DISTANCE = 0.1\n"


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("borders")
    if not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))):
        pytest.skip("needs the tools")
    with h.drive(tmp / "top") as d:
        kit, lib = h.make_kit(tmp / "kit"), d.top / "Fotos"
        c = kit / "jxl_photo_common.py"
        s = c.read_text("utf-8")
        assert s.count(f'ASIDE_FOLDER = "{paths.ASIDE}"') == 1 and (kit / engine.ENCODER).read_text("utf-8").count(SHIPPED) == 1
        c.write_text(s.replace(f'ASIDE_FOLDER = "{paths.ASIDE}"', f'ASIDE_FOLDER = "{NAME}"'), "utf-8")
        keep(c)
        one = {}
        for i, (n, x) in enumerate(FILES.items()):
            h._tif(lib / n / "_EXPORT" / "TIFF16" / f"{n}.tif", i)
            h.write_list(kit / f"{n}.csv", h.rows_of([lib / n]))
            one[n] = h.masters(kit / f"{n}.csv", x)
        h.save(kit, one)
        h.convert(kit, tmp, *one)
        h.write_list(kit / "all.csv", h.rows_of([lib / n for n in FILES]))
        shutil.copytree(lib, tmp / "ready")
        yield types.SimpleNamespace(tmp=tmp, drive=d, top=tmp / "top", kit=kit, lib=lib, ready=tmp / "ready", encoder=(kit / engine.ENCODER).read_text("utf-8"))


@pytest.fixture
def lab(made, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(paths, "ASIDE", NAME)
    monkeypatch.setattr(others, "commands", lambda: [])
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    h.only_there(monkeypatch, made.drive)
    for d in (made.lib, made.top / NAME):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(made.ready, made.lib)
    h.save(made.kit, {"ALL": h.masters(made.kit / "all.csv", 0.1)})
    x = []

    def begin(limit=0.1):
        (made.kit / engine.ENCODER).write_text(made.encoder.replace(SHIPPED, f"\nMASTER_MAX_DISTANCE = {limit}\n"), "utf-8")
        x.append(Lab(made, tmp_path / "data", monkeypatch))
        return x[0]
    yield begin
    for y in x:
        y.app.close()
    (made.kit / engine.ENCODER).write_text(made.encoder, "utf-8")


names = lambda photos: {Path(p["src"]).stem: p["why"] for p in photos}
gone = lambda made: {f.stem for f in (made.top / NAME).rglob("*.tif")}


@needs
@pytest.mark.parametrize("limit,go_,stay", [(0.1, {"f0", "f0.05", "f0.1"}, {"f0.11", "f0.3"}), (0.3, {"f0", "f0.05", "f0.1"}, {"f0.11", "f0.3"}), (0.05, {"f0", "f0.05"}, {"f0.1", "f0.11", "f0.3"}), (None, {"f0", "f0.05", "f0.1"}, {"f0.11", "f0.3"})])
def test_which_of_them_go(lab, made, limit, go_, stay):
    x = lab(limit)
    k = x.look()
    why = lambda n: "above_free" if n in ("f0.11", "f0.3") else "above_limit"              # (up to 0.3 it is a master, for which this page takes no TIFF)
    assert set(names(x.a.look.go)) == go_ and names(x.a.look.stay) == {n: why(n) for n in stay}
    assert (k["n"], k["stay"]) == (len(go_), len(stay)) and dict(k["why"]) == {w: sum(why(n) == w for n in stay) for w in {why(n) for n in stay}} and max(w["d"] or 0 for w in k["ways"]) <= 0.1
    said = {Path(p["src"]).stem: p["words"] for p in x.a.look.stay}
    assert all(f"(distance {FILES[n]:g})" in w for n, w in said.items())
    on = {Path(p["source"]).stem for y in x.a.look.lists for r in y["list"]["runs"] for p in r["photos"]}
    assert on == go_                                                                    # only they are handed to the scripts
    e = x.press(k)
    assert e["n"] == len(go_) and gone(made) == go_ and {f.stem for f in made.lib.rglob("*.tif")} == stay
    assert {Path(n).stem for n in x.whole()} == go_                                     # every photo is whole in one of its places


@needs
def test_deleting_for_good_goes_by_the_same_border(lab, made, monkeypatch):
    """TIFFs that a window without this border set aside, with the limit raised in the encoder: put back they can be, not deleted here."""
    x = lab(0.3)
    monkeypatch.setattr(aside, "MASTER", 25)
    assert x.press(x.look())["n"] == 5 and gone(made) == set(FILES)
    monkeypatch.undo()
    monkeypatch.setattr(paths, "ASIDE", NAME)
    monkeypatch.setattr(others, "commands", lambda: [])
    monkeypatch.setenv("JXLGUI_DATA", str(x.data))
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(x.data.parent / "logs"))
    h.only_there(monkeypatch, made.drive)
    f = next((made.top / NAME).glob("*/" + paths.ASIDE_JOURNAL))
    when = datetime.datetime.fromtimestamp(time.time() - 8 * 86400).isoformat(timespec="seconds")
    f.write_text("".join(json.dumps({**e, "when": when} if e["at"] == "start" else e, ensure_ascii=False) + "\n" for e in map(json.loads, f.read_text("utf-8").splitlines())), "utf-8", newline="\n")
    x.ask()
    x.ask(do="erase_look", folder=x.a.folders[0]["id"], kind="tiff")
    x.over()
    q = x.a.public()["erase"]
    assert (q["n"], q["stay"], q["why"]) == (3, 2, [["above_free", 2]])
    x.ask(do="erase", look=q["id"], typed="3")
    x.over()
    assert gone(made) == {"f0.11", "f0.3"} and x.a.public()["end"]["n"] == 3


@pytest.mark.parametrize("d,why", [(0, ""), (0.1, ""), (0.10000001, "above_free"), (0.3, "above_free"), (0.31, "above_limit"), (1, "above_limit"), (None, "distance_unknown"), ("0.05", "distance_unknown"), (True, "distance_unknown"), (float("nan"), "distance_unknown")])
def test_one_answer(d, why):
    p = {"source": "x.tif", "why": "", "words": "", "distance": d}
    assert aside.bounded([p], engine.ENCODER)[0]["why"] == why and p["why"] == ""
    assert aside.bounded([{**p, "why": "no_marks"}], engine.ENCODER)[0]["why"] == "no_marks"       # (its own reason stays)
    said = {**p, "why": "above_limit", "distance": None, "words": f"its JXL is a smaller copy, not an archive of it (distance {d:g})" if type(d) in (int, float) else "x"}      # (as the scripts say it by their own limit)
    assert d == 0.10000001 or aside.bounded([said], engine.ENCODER)[0]["why"] == ("above_free" if why == "above_free" else "above_limit")      # (that one they round)
    assert aside.bounded([p], engine.TRANSCODER) == [p]                                 # a JPEG has no distance
    text = json.loads((ROOT / "gui/web/strings/aside.json").read_text("utf-8"))
    assert not why or f"aside.why.{why}" in text


def test_the_border_of_the_page_is_the_one_that_is_said():
    assert aside.MASTER == convert.FREES == 0.1 and re.search(r"MASTER = 0\.3, FREES = 0\.1", (ROOT / "gui/web/core.js").read_text("utf-8"))
