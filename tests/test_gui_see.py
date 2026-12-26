"""From a row of Sync to its photos (gui/see.py, photos_of.py): exactly those
the row's lines read, by the rules of the user's own scripts, opened in Photos.
Nothing is switched, written or run."""
import json
import os
import shutil
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import lines, paths, see, server, switches  # noqa: E402
from test_gui_switches import key_of  # noqa: E402
from test_gui_today import app, choose, job, kit, needs, sums, until, write_list  # noqa: E402,F401

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]
EV = "Kyoto [final]"


def shown(app):                                                                           # noqa: F811
    until(lambda: app.col.scanned)
    return sorted(os.path.join(i.rel, i.name) for i in app.col.items)


def ask(app, name, *places, keys=None):                                                    # noqa: F811
    """The rows at these places of a list; none: all of it."""
    p = app.today.by_name(name)
    unit = app.today.units(p)[0]
    app.call("see", {"name": name, "keys": keys or ([list(unit.values())[n] for n in places] if places else None)})
    return shown(app)


@pytest.fixture
def lib(kit):                                                                             # noqa: F811
    """Around the TIFFs of the lists: what no line reads."""
    d = kit.lib / "2024" / EV
    for f in ("loose.tif", "_EXPORT\\other\\x.tif", "_EXPORT\\TIFF16\\note.txt", "_EXPORT\\16B_JXL\\a.jxl", "_EXPORT\\16B_JXL\\deeper\\b.jxl", "_EXPORT\\sRGB\\a.jxl"):
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_bytes(b"not a photo")
    kit.presets["BACK"] = job("jxl", "tiff", kit.folder / "m3.csv", "jxl_tiff_decoder")
    write_list(kit.folder / "m3.csv", [(kit.lib / "2024", "", 7, "jxl2tiff", "16B_JXL")], ("Source", "Destination", "Mode", "Direction", "ExportSubfolder"))
    kit.presets["GONE"] = {**job("tiff", "jxl", kit.folder / "m1.csv", "jxl_tiff_encoder"), "last_advanced_options": {"delete_source": True}}
    kit.save()
    return kit.lib


def test_only_what_the_line_reads(app, kit, lib):                                         # noqa: F811
    choose(app)
    before, off = sums(kit.lib), switches.file().read_bytes() if switches.file().exists() else b""
    here = lambda *fs, sub="_EXPORT\\TIFF16": [f"{EV}\\{sub}\\{f}" for f in fs]
    assert ask(app, "MASTERS", 0) == here("a.tif", "b.tif") and app.col.root == str(lib / "2024") and app.col.public()["label"] == "2024"
    assert ask(app, "MASTERS", 1) == here("c.tif")
    assert ask(app, "MASTERS") == ["2024\\" + x for x in here("a.tif", "b.tif")] + ["2025\\" + x for x in here("c.tif")] and app.col.root == str(lib)
    assert ask(app, "SRGB", 0) == here("a.jxl", "deeper\\b.jxl", sub="_EXPORT\\16B_JXL")            # (no JXL can be read there: its name is enough)
    assert ask(app, "BACK") == here("a.jxl", "deeper\\b.jxl", sub="_EXPORT\\16B_JXL")
    assert app.today.why(app.today.by_name("GONE")) and ask(app, "GONE", 0) == here("a.tif", "b.tif")     # a preset that never runs from here
    assert sums(kit.lib) == before and (switches.file().read_bytes() if switches.file().exists() else b"") == off and not app.today.busy
    assert app.settings["recent"] == []                                                   # it is no folder the user has picked


def test_it_works_for_what_is_off_and_changes_no_switch(app, kit, lib):                   # noqa: F811
    choose(app)
    k = key_of(app, "MASTERS", "2025")
    app.call("lines", {"set": [{"name": "MASTERS", "keys": [k], "on": False}]})
    was = switches.file().read_bytes()
    assert ask(app, "MASTERS", 1) == [f"{EV}\\_EXPORT\\TIFF16\\c.tif"] and switches.file().read_bytes() == was
    assert next(x for x in app.today.public()["presets"] if x["name"] == "MASTERS")["off"] == 1
    # And from there it goes on as with any photos: Convert writes where it says.
    until(lambda: app.col.done)
    p = app.call("plan", {"task": "masters", "opts": {}, "kinds": ["tiff"]})
    assert p["todo"] == 1 and p["out"] == str(lib / "2025 - JXL masters")


def test_a_list_of_single_photos_gives_these_and_no_others(app, kit, lib, monkeypatch):   # noqa: F811
    d = lib / "2024" / EV / "_EXPORT" / "TIFF16"
    write_list(kit.folder / "m1.csv", [(d / "a.tif", lib / "out", 2, "tiff2jxl", "", ""), (d / "went.tif", lib / "out", 2, "tiff2jxl", "", "")])
    choose(app)
    monkeypatch.setattr(see.engine, "Child", None)                                        # nobody has to be asked
    r = app.call("see", {"name": "MASTERS", "keys": None})
    assert shown(app) == ["a.tif"] and r["gone"] == 1 and r["part"] == 0


def test_never_an_empty_page_without_a_word(app, kit, lib, monkeypatch):                  # noqa: F811
    empty = lib / "2026"
    empty.mkdir()
    write_list(kit.folder / "m1.csv", [(lib / "2024", "", 7, "tiff2jxl", "TIFF16", "16B_JXL"), (empty, "", 7, "tiff2jxl", "TIFF16", "16B_JXL"), (lib / "2027", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    choose(app)
    ask(app, "MASTERS", 0)
    col = app.col

    def refused(*places, **k):
        with pytest.raises(server.Problem) as e:
            ask(app, "MASTERS", *places, **k)
        assert app.col is col                                                             # what was open stays open
        return e.value.key, e.value.detail
    assert refused(1) == ("see.empty", str(empty)) and refused(2) == ("see.gone", str(lib / "2027"))
    r = app.call("see", {"name": "MASTERS", "keys": None})                                # one of three is gone: the others are shown, and it is said
    assert r["gone"] == 1 and len(shown(app)) == 2
    col = app.col
    assert refused(keys=["no such line"])[0] == "sw.gone"
    monkeypatch.setattr(see, "PATIENCE", 0.01)
    assert refused(0)[0] == "see.slow"
    monkeypatch.setattr(see, "PATIENCE", 60)
    monkeypatch.setattr(see.paths, "child_command", lambda n: [sys.executable, "-c", "print('{}')"])
    assert refused(0)[0] == "see.failed"
    app.run = type("R", (), {"busy": True, "public": lambda s, final=False: {}, "cancel": lambda s: None, "wait": lambda s, t: None})()
    try:
        assert refused(0)[0] == "err.run_on"                                              # as for another folder in Photos
    finally:
        app.run = None


@pytest.mark.parametrize("folders,marker,want", [
    (["E:\\2025\\Harbour\\_EXPORT"], "_EXPORT", "E:\\2025\\Harbour"), (["E:\\2025\\Harbour\\_EXPORT\\a.tif"], "_EXPORT", "E:\\2025\\Harbour"), (["E:\\2025"], "_EXPORT", "E:\\2025"),
    (["E:\\2025\\a", "E:\\2025\\b"], "", "E:\\2025"), (["E:\\a.tif"], "", "E:\\"), (["E:\\a", "F:\\b"], "", "E:\\a")])
def test_the_folder_they_are_shown_under(folders, marker, want):
    assert see.root_of({"rows": [{"marker": marker}]}, folders) == want


def test_photos_of_two_drives_never_leave_the_folder_of_the_results(tmp_path):
    """What lies outside the folder all are shown under keeps a place of its own below it."""
    from gui import convert, library
    c = library.Collection.__new__(library.Collection)
    c.root, c._given = "E:\\a", "E:\\a"
    rel = {f: c._rel(f) for f in ("E:\\a\\x.tif", "E:\\a\\b\\x.tif", "E:\\ab\\x.tif", "F:\\b\\x.tif", "\\\\nas\\s\\b\\x.tif")}
    assert rel == {"E:\\a\\x.tif": "", "E:\\a\\b\\x.tif": "b", "E:\\ab\\x.tif": "E\\ab", "F:\\b\\x.tif": "F\\b", "\\\\nas\\s\\b\\x.tif": "nas\\s\\b"}
    assert all(lines._inside(lines.norm(os.path.join("E:\\out", r)), "e:\\out") for r in rel.values()) and convert


def test_the_program_runs_it_for_the_chosen_folder_only(tmp_path):
    from gui import program
    shutil.copy2(ROOT / "jxl_photo.py", tmp_path)
    assert program.child(["--child", "photos_of", str(tmp_path), "MASTERS", "1"]) == 2
