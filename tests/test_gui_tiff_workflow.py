"""3.0.0-beta2: what tiff-workflow keeps or left unfinished is no photo in the window either
(the scripts: test_b2_tiff_workflow_keeps.py)."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import jxl_photo_common as common  # noqa: E402
from gui import library, paths  # noqa: E402
from gui import quick as q  # noqa: E402
from test_b2_tiff_workflow_keeps import DATED, UNFINISHED  # noqa: E402
from test_gui_aside import until  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")


def put(top, *names):
    for n in names:
        (top / n).parent.mkdir(parents=True, exist_ok=True)
        (top / n).write_bytes(b"x")


def found(*picked):
    c = library.Collection([str(p) for p in picked], lambda c: None)
    until(lambda: c.scanned)
    c.stop()
    assert (c.public()["kept"], c.public()["kept_jxl"]) == (c.kept, c.kept_jxl)
    return sorted(i.name for i in c.items), c.kept, c.kept_jxl


def test_the_names_are_those_of_the_scripts():
    assert paths.KEEPS == common.TIFF_WORKFLOW_KEEPS
    assert [r.pattern for r in paths._UNFINISHED] == [r.pattern for r in common._UNFINISHED_RE]
    for n in UNFINISHED + DATED + ["a.tif", ""]:
        assert paths.of_tiff_workflow(n) is common._unfinished_by_tiff_workflow(n)


def test_photos_does_not_list_them(tmp_path):
    """The TIFFs are tiff-workflow's, the JXLs are not: they were counted as "files of tiff-workflow" with them."""
    put(tmp_path, "T/a.tif", "T/OLD_TIFFs/b.tif", "T/old_padded/deep/c.TIFF", "J/a.jxl", "J/OLD_TIFFs/b.jxl", "T/OLD_TIFFs/d.jpg",
        "T/OLD_TIFFs of 2020/mine.tif", "T/" + UNFINISHED[0], "T/" + DATED[0])
    mine = sorted([DATED[0], "a.jxl", "a.tif", "d.jpg", "mine.tif"])
    assert found(tmp_path) == (mine, 3, 1)
    # The folder itself is opened, or it beside others: it was given.
    assert found(tmp_path / "T" / "OLD_TIFFs") == (["b.tif", "d.jpg"], 0, 0)
    assert found(tmp_path / "T" / "OLD_TIFFs", tmp_path / "J") == (["a.jxl", "b.tif", "d.jpg"], 0, 1)
    assert found(tmp_path / "T" / "OLD_TIFFs" / "b.tif", tmp_path / "T" / UNFINISHED[0]) == (sorted(["b.tif", UNFINISHED[0]]), 0, 0)
    c = library.Listing(str(tmp_path))
    assert (sorted(i.name for i in c.items), c.kept, c.kept_jxl) == (mine, 3, 1)


def test_a_jxl_of_one_is_not_called_a_jxl_without_its_photo():
    """After "Delete OLD_TIFFs", and while the unfinished file lies there: made by an earlier version, they stay unnamed."""
    import types
    was, q.TREE = q.TREE, q.Tree()
    try:
        q.TREE.dirs = {"c:\\src": ([], []), "c:\\out": (["C:\\out\\" + UNFINISHED[0][:-4] + ".jxl", "C:\\out\\gone.jxl"], ["C:\\out\\OLD_TIFFs", "C:\\out\\old"]),
                       "c:\\out\\old_tiffs": (["C:\\out\\OLD_TIFFs\\a.jxl"], []), "c:\\out\\old": (["C:\\out\\old\\a.jxl"], [])}
        assert q.left({}, [("tiff", "c:\\src", "c:\\out")]) == [["tiff", "C:\\out\\old\\a.jxl"]]
        assert ["jpeg", "C:\\out\\OLD_TIFFs\\a.jxl"] in q.left({}, [("jpeg", "c:\\src", "c:\\out")])      # tiff-workflow keeps no JPEG
        assert q.lone(types.SimpleNamespace(), {"c:\\out": ("tiff", "jxl", ())}) == [["tiff", "C:\\out\\gone.jxl"]]
    finally:
        q.TREE = was


def test_the_line_is_there_in_three_languages():
    for f, key in (("photos", "photos.kept"), ("photos", "photos.kept_jxl"), ("lists", "way.left.kept"), ("lists", "way.left.kept_jxl")):
        en = json.loads((paths.STRINGS_DIR / f"{f}.json").read_text("utf-8"))[key]
        ja = json.loads((paths.STRINGS_DIR / "ja" / f"{f}.json").read_text("utf-8"))[key]
        assert all("tiff-workflow" in x for x in (en["en"], en["pt"], ja))
        assert len({tuple(re.findall(r"{\w}", x)) for x in (en["en"], en["pt"], ja)}) == 1


def test_a_line_of_a_list_leaves_them_out_and_says_so(tmp_path):
    """Lists: neither to be done nor in "a folder that JXL Photo fills itself", which it is not."""
    from gui import lists, toolkit
    put(tmp_path / "ev" / "_EXPORT", "TIFF16/a.tif", "TIFF16/OLD_TIFFs/a.tif", "TIFF16/" + UNFINISHED[0], "OLD_TIFFs/c.tif")
    root, asks = str(tmp_path / "ev"), lists.Planner()
    try:
        ask = lambda **k: asks.ask(toolkit.own(), **k)[0]
        assert ask(op="look", root=root)["s"] == "ok"
        for row in ({"source": root, "mode": 6}, {"source": root, "mode": 3}):
            r = ask(op="plan", root=root, task="archive_tiff", row=row)
            assert [os.path.basename(a[0]) for a in r["at"]] == ["a.tif"] and sorted(why for _, why in r["left"]) == ["kept"] * 3, r
        r = ask(op="propose", root=root, task="archive_tiff")
        assert r["auto"] == [7, "TIFF16"] and list(r["subs"]) == ["TIFF16"]
        put(tmp_path / "ev2" / "_EXPORT", "16B_JXL/a.jxl", "16B_JXL/OLD_TIFFs/b.jxl")
        root = str(tmp_path / "ev2")
        assert ask(op="look", root=root)["s"] == "ok"
        r = ask(op="plan", root=root, task="derive_jxl", row={"source": root, "mode": 6})
        assert [(os.path.basename(f), why) for f, why in r["left"]] == [("b.jxl", "kept_jxl")], r      # made of one; tiff-workflow keeps no JXL
    finally:
        asks.close()
