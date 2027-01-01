"""Originals that a jxl-photo has set aside (a folder "jxl-photo set aside" with
its journal) are no photos of the library: the window's own searches pass over
them as the scripts do."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("numpy")

from gui import library, paths, quick  # noqa: E402
from test_gui_today import until  # noqa: E402

DAY = "2026-12-24"


def make(top, journal="top", name="jxl-photo set aside"):
    """top/a.jpg, and top/<name>/DAY/x/b.jpg. journal: in the folder itself, in that of the day, or none."""
    d = top / name / DAY / "x"
    d.mkdir(parents=True)
    for f in (top / "a.jpg", d / "b.jpg"):
        f.write_bytes(b"no photo")
    if journal:
        (top / name / (DAY if journal == "day" else "") / paths.ASIDE_JOURNAL).write_text("{}\n", "utf-8")
    return d


def found(*picked):
    c = library.Collection(picked, lambda c: None)
    until(lambda: c.scanned)
    c.stop()
    return [i.name for i in c.items], c.aside


def listed(root):
    t = quick.Tree()
    t.add(str(root))
    return sorted(os.path.basename(f) for f in t.files)


def test_the_name_and_the_journal_are_those_of_the_scripts():
    text = (ROOT / "jxl_photo_common.py").read_text("utf-8")
    said = {t.id: n.value.value for n in ast.parse(text).body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) for t in n.targets if isinstance(t, ast.Name)}
    assert (said["ASIDE_FOLDER"], said["ASIDE_JOURNAL"]) == (paths.ASIDE, paths.ASIDE_JOURNAL)


@pytest.mark.parametrize("journal,name,passed", [
    ("top", "jxl-photo set aside", True), ("day", "jxl-photo set aside", True), ("day", "JXL-Photo Set Aside", True),
    ("", "jxl-photo set aside", False),                      # somebody's own folder of that name
    ("top", "set aside", False)])
def test_photos_and_the_quick_look_pass_over_it(tmp_path, journal, name, passed):
    make(tmp_path, journal, name)
    want = ["a.jpg"] if passed else ["a.jpg", "b.jpg"]
    assert found(str(tmp_path)) == (want, int(passed))
    assert listed(tmp_path) == want


def test_a_search_that_begins_in_it_or_comes_by_another_way(tmp_path):
    d = make(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    (other / "c.jpg").write_bytes(b"x")
    assert found(str(d)) == ([], 1) and found(str(d), str(other)) == (["c.jpg"], 1)
    assert listed(d) == []
    if subprocess.run(["cmd", "/c", "mklink", "/J", str(other / "way"), str(d)], capture_output=True).returncode == 0:
        assert found(str(other)) == (["c.jpg"], 1) and listed(other) == ["c.jpg"]
    # A photo that somebody names is taken, as by the scripts.
    assert found(str(d / "b.jpg")) == (["b.jpg"], 0)


def test_no_other_search_of_the_window_goes_through_folders():
    """Whoever adds one has to think of these folders too."""
    walks = {(f.name, n.name) for f in (ROOT / "gui").glob("*.py") for n in ast.walk(ast.parse(f.read_text("utf-8"))) if isinstance(n, ast.FunctionDef)
             for c in ast.walk(n) if isinstance(c, ast.Attribute) and c.attr in ("scandir", "walk", "rglob")}
    right = {
        ("library.py", "_walk"): "passes over them", ("quick.py", "_list"): "passes over them", ("make.py", "_distances"): "passes over them",
        ("library.py", "again"): "the folders of photos that are known",
        ("quick.py", "rglob"): "the listing of _list, not the disk", ("make.py", "_lying"): "passes over them",
        ("rows.py", "room"): "is there anything in a folder of results: with originals in it, too, it is not free",
        ("whose.py", "all_of"): "is all in a folder of results of these photos: with originals in it, too, it is not",
        ("where.py", "rglob"): "the photos the page has as its listing, not the disk",
        ("where.py", "_walk"): "the same listing, for Auto Mode", ("where.py", "_one_sub"): "the same listing", ("where.py", "__init__"): "holds that rglob",
        ("make.py", "state"): "is there anything at all in a result folder",
        ("whose.py", "older"): "only folders a routine fills, beside those of its photos",
        ("absent.py", "_of"): "these very folders: which originals were set aside", ("aside.py", "inside"): "one dated folder of originals set aside: what lies in it", ("aside.py", "_dated"): "the dated folders in such a folder", ("exported.py", "newer"): "passes over them", ("aside.py", "days"): "the same, to find one photo by its name",
        ("reach.py", "_export_below"): "passes over them",
        ("begun.py", "_there"): "can one folder be opened? It reads no name",
        ("convert.py", "_look"): "can one folder be opened? It reads no name",
        ("convert.py", "_names"): "the one folder a photo's file goes to, not those in it: is its name there already",
        ("probe.py", "sweep"): "the one folder a killed run noted, not those in it, and only the scripts' own half files of the names it noted",
        ("jxl_places.py", "_empty"): "is there a JXL in a folder of results: originals set aside are none", ("jxl_places.py", "newest"): "the dates of the JXLs in one folder of results",
        ("converted.py", "_sums"): "the lists of sums beside JXLs, in folders of results",
        ("event_name.py", "_with_jxls"): "a folder of results: JXLs set aside in it only have one step more asked", ("several_save.py", "_photos_in"): "the one folder a comparison is saved in, by names: is it one of photos",
        ("probe.py", "of_it"): "a part of sweep", ("probe.py", "main"): "holds sweep",
    }                                                                                  # (work.py: its own folders)
    assert {w for w in walks if w[0] != "work.py"} == set(right)


def test_masters_set_aside_are_not_counted_as_there(tmp_path, monkeypatch):
    """The sentence on masters at another distance (gui/make.py) speaks of those that are in use."""
    from gui import engine
    from gui.make import Draft
    d = make(tmp_path)
    (tmp_path / "x.jxl").write_bytes(b"x")
    (d / "y.jxl").write_bytes(b"x")
    asked = []
    monkeypatch.setattr(engine.probe, "ask", lambda **q: (asked.extend(q["files"]), {"distances": [[0.5, True]] * len(q["files"])})[1])
    m = object.__new__(Draft)
    m.source, m.col = str(tmp_path), type("C", (), {"items": []})
    assert m._distances(str(tmp_path), 0.1, False) == {"n": 1, "d": 0.5} and [os.path.basename(f) for f in asked] == ["x.jxl"]
