"""The new name of a folder, written down in its masters from the window (gui/renamed.py):
from the end of Sync, from "Free up space" and from Convert.

A small library made by the real scripts, on a drive of the test's own (a look of "Free
up space" names a folder at the top of its drive). After every press each JXL has the
picture, the EXIF and the date it had, and only the masters of photos that are the same,
byte for byte, are other files.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import gui_aside_helper as h  # noqa: E402
from gui import convert, engine, others, paths, renamed, routine, server, shell, toolkit, whose  # noqa: E402
from gui.calls import Problem  # noqa: E402
from test_b2_renamed_records import same_but, snap  # noqa: E402
from test_gui_today import until  # noqa: E402

needs = pytest.mark.skipif(os.name != "nt" or not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))), reason="needs Windows and the tools")
OLD, NEW = "2025 Alps", "2025 Alps, 日本 [x] 5%"
PLACES = ("Fotos", "TIFFs", "JXLs")


@pytest.fixture(scope="module")
def place(tmp_path_factory):
    """MASTERS: the JXLs lie inside the event. KEPT: one folder of JXLs, the subfolders kept. SMALL: copies of the first."""
    tmp = tmp_path_factory.mktemp("renamed")
    with h.drive(tmp / "top") as d:
        kit, top = h.make_kit(tmp / "kit"), d.top
        for y, n in ((OLD, 0), ("2024 Kyoto", 20)):
            for i in range(3):
                h._tif(top / "Fotos" / y / "_EXPORT" / "TIFF16" / f"p{n + i}.tif", n + i)
        for i in range(3):
            h._tif(top / "TIFFs" / OLD / ("day 1" if i else "") / f"k{i}.tif", 40 + i)
        presets = {"MASTERS": h.masters(kit / "m1.csv"), "SMALL": h.job("jxl", "jxl", kit / "m2.csv", "jxl_recompress", last_distance=1.0, last_overwrite_guard=True),
                   "KEPT": h.masters("", last_output_mode="2", last_input_dir=str(top / "TIFFs"), last_mode_config={"output_dir": str(top / "JXLs"), "keep_folders": True})}
        h.save(kit, presets)
        lists(kit, top, OLD)
        h.convert(kit, tmp, "MASTERS", "SMALL", "KEPT")
        shutil.copytree(top, tmp / "ready")
        yield types.SimpleNamespace(tmp=tmp, drive=d, kit=kit, top=top, ready=tmp / "ready")


def lists(kit, top, name):
    events = [top / "Fotos" / "2024 Kyoto", top / "Fotos" / name]
    h.write_list(kit / "m1.csv", h.rows_of(events))
    h.write_list(kit / "m2.csv", h.rows_of(events, "16B_JXL", "small", "jxl2jxl"))


class Lab:
    """A window over that library, in which the event was renamed."""

    def __init__(self, place, data):
        self.p, self.kit, self.top, self.data = place, place.kit, place.top, data
        os.rename(self.top / "Fotos" / OLD, self.top / "Fotos" / NEW)
        os.rename(self.top / "TIFFs" / OLD, self.top / "TIFFs" / NEW)
        os.rename(self.top / "JXLs" / OLD, self.top / "JXLs" / NEW)
        lists(self.kit, self.top, NEW)
        data.mkdir()
        (data / "settings.json").write_text(json.dumps({"toolkit": str(self.kit)}), "utf-8")
        self.app = server.App(shell.NoShell())
        until(lambda: self.app.today.presets and not self.app.today.reading)

    def look(self, *names):
        self.app.call("look", {"names": list(names)})
        self.rest()
        return self.app.today.public()["results"]

    def rest(self):
        """Nothing is at work, and nothing is about to begin."""
        a = self.app
        until(lambda: not (a.renamed.busy or a.today.busy or a.aside.busy or a.aside.looking or a.renamed.thread and a.renamed.thread.is_alive()), 300)

    def write(self, **b):
        self.app.call("renamed", {"do": "write", **b})
        self.rest()
        return self.app.renamed.public()["end"]

    def snap(self):
        return snap(self.top)


@pytest.fixture
def lab(place, tmp_path, monkeypatch):
    for d in PLACES:
        shutil.rmtree(place.top / d, ignore_errors=True)
        shutil.copytree(place.ready / d, place.top / d)
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(others, "commands", lambda: [])
    h.only_there(monkeypatch, place.drive)
    x = Lab(place, tmp_path / "data")
    yield x
    x.app.close()
    assert not list(paths.renamed_dir().glob("answer-*")) and not list(place.top.rglob("*.tmp"))


# --- Sync --------------------------------------------------------------------------------

@needs
def test_from_what_a_look_of_sync_counted(lab):
    r = lab.look("MASTERS", "SMALL")
    assert (r["MASTERS"]["skip_moved"], r["MASTERS"]["skip_same"]) == (3, 3) and lab.app.today.public()["mends"] is True
    before = lab.snap()
    e = lab.write(of="sync", name="MASTERS", at=r["MASTERS"]["at"], n=3)
    assert (e["of"], e["name"], e["n"], e["lost"], e["missing"], e["stopped"], e["names"]) == ("sync", "MASTERS", {"mended": 3, "already": 3}, [], 0, False, {}), e
    after = lab.snap()
    assert {k for k in before if before[k][0] != after[k][0]} == {os.path.join("Fotos", NEW, "_EXPORT", "16B_JXL", f"p{i}.jxl") for i in range(3)}
    assert before.keys() == after.keys() and all(before[k][1:] == after[k][1:] for k in before)
    # The look ran again by itself, and names no other folder any more; the copies made of these masters are as good as they were.
    r = lab.app.today.public()["results"]
    assert "skip_moved" not in r["MASTERS"] and r["MASTERS"]["total"]["same"] == 6 and not r["MASTERS"]["total"]["todo"]
    r = lab.look("SMALL")["SMALL"]
    assert (r["total"]["same"], r["total"]["todo"], r["total"]["err"]) == (6, 0, 0)
    lab.app.call("renamed", {"do": "seen"})
    assert lab.app.renamed.public() == {"job": None, "end": None}


@needs
def test_a_folder_of_jxls_that_keeps_the_subfolders(lab):
    r = lab.look("KEPT")["KEPT"]
    before = lab.snap()
    e = lab.write(of="sync", name="KEPT", at=r["at"], n=3)
    assert e["n"] == {"mended": 3}
    same_but(before, lab.snap(), {"k0.jxl", "k1.jxl", "k2.jxl"})


@needs
def test_what_the_page_showed_is_another_by_now(lab):
    r = lab.look("MASTERS", "SMALL")
    at, before = r["MASTERS"]["at"], lab.snap()
    for b in ({"name": "MASTERS", "at": at, "n": 4}, {"name": "MASTERS", "at": at - 1, "n": 3}, {"name": "SMALL", "at": r["SMALL"]["at"], "n": r["SMALL"].get("skip_moved")}, {"name": "nobody", "at": at, "n": 3}):
        with pytest.raises(Problem, match="rn.changed"):
            lab.app.call("renamed", {"do": "write", "of": "sync", **b})
    lists(lab.kit, lab.top, "another")
    lab.app.today.read()
    with pytest.raises(Problem, match="rn.changed"):
        lab.app.call("renamed", {"do": "write", "of": "sync", "name": "MASTERS", "at": at, "n": 3})
    same_but(before, lab.snap(), ())
    assert not lab.app.renamed.busy and routine.Lock().take(0)


@needs
def test_a_preset_that_was_changed_on_the_disk(lab):
    """The wizard goes by what is there now: so does the press."""
    r, f = lab.look("KEPT")["KEPT"], lab.kit / toolkit.CONFIG
    whole = f.read_text("utf-8")
    d, other = json.loads(whole), lab.top / "Other"
    shutil.copytree(lab.p.ready / "TIFFs" / OLD, other / "t" / "event")
    shutil.copytree(lab.p.ready / "JXLs" / OLD, other / "j" / "event")
    d["presets"]["KEPT"].update(last_input_dir=str(other / "t"), last_mode_config={"output_dir": str(other / "j"), "keep_folders": True})
    f.write_text(json.dumps(d), "utf-8")
    before = lab.snap()
    try:
        with pytest.raises(Problem, match="rn.changed"):
            lab.app.call("renamed", {"do": "write", "of": "sync", "name": "KEPT", "at": r["at"], "n": r["skip_moved"]})
        lab.rest()
        same_but(before, lab.snap(), ())
    finally:
        f.write_text(whole, "utf-8")
        shutil.rmtree(other)


@needs
def test_whose_it_is_is_asked_anew(lab):
    """What a file said is kept by its size and date, and these can stay."""
    at = lab.top / "Fotos" / NEW / "_EXPORT"
    j, t = str(at / "16B_JXL" / "p0.jxl"), str(at / "TIFF16" / "p0.tif")
    r = lab.look("MASTERS")["MASTERS"]
    assert whose.ask([[j, [t]]]) != ["mine"] and whose.says([[j, t]]) == ["other"]
    lab.write(of="sync", name="MASTERS", at=r["at"], n=3)
    assert not [k for k in whose._proven if j in k]
    assert whose.ask([[j, [t]]]) == ["mine"] and whose.says([[j, t]]) == ["own"]


def test_what_a_jxl_said_is_forgotten(monkeypatch):
    monkeypatch.setattr(whose, "_proven", {("C:\\x\\a.jxl", 1, 2, ()): "other", ("says", "C:\\x\\a.jxl", 1, 2, "t", 3): "other", ("C:\\x\\b.jxl", 1, 2, ()): "mine"})
    convert.forget(["c:\\X\\A.jxl"])
    assert list(whose._proven) == [("C:\\x\\b.jxl", 1, 2, ())]


@needs
def test_a_line_that_is_off_is_left_alone(lab):
    r = lab.look("MASTERS")["MASTERS"]
    t = lab.app.today
    p = t.by_name("MASTERS")
    before = lab.snap()
    lab.app.call("lines", {"set": [{"name": "MASTERS", "keys": [t.keys_of(p)[1]], "on": False}]})
    e = lab.write(of="sync", name="MASTERS", at=r["at"], n=3)
    assert e["n"] == {"already": 3}
    same_but(before, lab.snap(), ())


@needs
def test_a_photo_that_was_saved_again_keeps_its_old_jxl(lab):
    f = lab.top / "Fotos" / NEW / "_EXPORT" / "TIFF16" / "p1.tif"
    r = lab.look("MASTERS")["MASTERS"]
    h._tif(f, 77)
    before = lab.snap()
    e = lab.write(of="sync", name="MASTERS", at=r["at"], n=3)
    assert e["n"] == {"mended": 2, "already": 3, "other_bytes": 1} and [os.path.normcase(x) for x in e["names"]["other_bytes"]] == [os.path.normcase(str(f))]
    now = lab.snap()
    assert [k for k in before if before[k][0] != now[k][0]] and all(before[k][0] == now[k][0] for k in before if "p1" in k)


# --- "Free up space" -----------------------------------------------------------------------

@needs
def test_from_the_photos_that_can_not_be_set_aside(lab):
    a = lab.app.aside
    lab.app.call("aside", {"do": "state"})
    lab.rest()
    lab.app.call("aside", {"do": "open"})
    lab.rest()
    o = next(o for o in a.offered if o["name"] == "MASTERS")
    lab.app.call("aside", {"do": "look", "of": [{"name": "MASTERS", "sum": o["sum"], "rows": [0, 1]}]})
    lab.rest()
    x = a.public()["look"]
    assert (x["n"], x["stay"], x["why"], x["renamed"]) == (3, 3, [["other_place", 3]], 3)
    # One more master of that folder names the old place: it was not in the look, so it is not touched.
    late = lab.top / "Fotos" / NEW / "_EXPORT" / "TIFF16"
    shutil.copy2(late / "p0.tif", late / "late.tif")
    shutil.copy2(late.parent / "16B_JXL" / "p0.jxl", late.parent / "16B_JXL" / "late.jxl")
    before = lab.snap()
    with pytest.raises(Problem, match="rn.changed"):
        lab.app.call("renamed", {"do": "write", "of": "aside", "id": x["id"] + 1})
    e = lab.write(of="aside", id=x["id"])
    assert (e["n"], e["missing"], e["lost"]) == ({"mended": 3}, 0, [])
    now = lab.snap()
    assert {os.path.basename(k) for k in before if before[k][0] != now[k][0]} == {"p0.jxl", "p1.jxl", "p2.jxl"} and all((before[k][1:] == now[k][1:]) for k in before)
    # It has looked again: they can go now.
    y = a.public()["look"]
    assert y["id"] != x["id"] and y["n"] == 6 and y["why"] == [["other_place", 1]] and not list((lab.top).glob(paths.ASIDE))


# --- Convert ---------------------------------------------------------------------------------

@needs
def test_from_the_photos_that_convert_leaves_out(lab):
    app, src, out = lab.app, lab.top / "TIFFs" / NEW / "day 1", lab.top / "JXLs" / NEW / "day 1"
    h._tif(src / "k9.tif", 90)
    shutil.copy2(out / "k1.jxl", out / "k9.jxl")                 # the JXL of another photo, under its name
    app.open_paths([str(src)])
    until(lambda: app.col.done)
    app.outs["masters"] = str(out)

    def plan():
        until(lambda: not app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {}})["reading"])
        return app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {}})
    p = plan()
    assert (p["todo"], p["exists_n"], p["renamed"]["n"]) == (0, 0, 3) and {x["why"] for x in p["notfor"]} == {"why.there_other"}
    old = p["renamed"]["id"] - 1
    with pytest.raises(Problem, match="rn.changed"):
        app.call("renamed", {"do": "write", "of": "convert", "id": old})
    before = lab.snap()
    e = lab.write(of="convert", id=p["renamed"]["id"])
    assert (e["n"], e["missing"], e["lost"]) == ({"mended": 2, "other_bytes": 1}, 0, [])
    same_but(before, lab.snap(), {"k1.jxl", "k2.jxl"})
    p = plan()
    assert (p["exists_n"], p["todo"], p["renamed"]["n"]) == (2, 0, 1)


def test_what_was_read_of_a_jxl_is_forgotten(monkeypatch):
    """A new note can leave the size and the date as they were."""
    a, b = "C:\\x\\a.jxl", "C:\\y\\b.jxl"
    monkeypatch.setattr(convert, "_asked", {(a, (1, 2), "C:\\t\\a.tif", None, "C"): 1, ("sum", a, (1, 2), "C:\\t\\a.tif", (3, 4)): 2, ("C:\\t\\a.tif", (3, 4), "C:\\x", (), False, "C"): 3, (b, (1, 2), "C:\\t\\b.tif", None, "C"): 4})
    convert.forget(["c:\\X\\A.jxl"])
    assert list(convert._asked.values()) == [4]


# --- stopped, cut, not alone ------------------------------------------------------------------------

@needs
def test_stop_finishes_the_master_in_hand(lab, monkeypatch):
    """The others keep their old note, and a second press does the rest."""
    r = lab.look("MASTERS")["MASTERS"]
    enc = lab.kit / engine.ENCODER
    whole = enc.read_bytes()
    slow = whole.replace(b"        reorder_jxl_boxes(tmp)", b"        reorder_jxl_boxes(tmp); time.sleep(1.5)", 1).replace(b"            reorder_jxl_boxes(tmp)", b"            reorder_jxl_boxes(tmp); time.sleep(1.5)", 1)
    assert slow != whole
    try:
        enc.write_bytes(slow)
        lab.app.today.read()
        r = lab.look("MASTERS")["MASTERS"]
        before = lab.snap()
        lab.app.call("renamed", {"do": "write", "of": "sync", "name": "MASTERS", "at": r["at"], "n": 3})
        assert lab.app.renamed.busy and lab.app.working and not routine.Lock().take(0)
        for name, b in (("run", {}), ("aside", {"do": "look", "of": []}), ("look", {"names": ["MASTERS"]}), ("renamed", {"do": "write", "of": "sync"}), ("quick", {"do": "look"})):
            with pytest.raises(Problem, match=r"rn\.on"):
                lab.app.call(name, b)
        until(lambda: lab.app.renamed.job is None or any(x == "mended" for _, x in lab.app.renamed.job.photos.values()))
        lab.app.call("renamed", {"do": "stop"})
        lab.rest()
        e = lab.app.renamed.end
        assert e["stopped"] and 1 <= e["n"]["mended"] < 3 and e["lost"], e
        now = lab.snap()
        assert sum(before[k][0] != now[k][0] for k in before) == e["n"]["mended"] and all(before[k][1:] == now[k][1:] for k in before)
    finally:
        enc.write_bytes(whole)
    lab.app.today.read()
    r = lab.look("MASTERS")["MASTERS"]
    left = r["skip_moved"]
    assert left == 3 - e["n"]["mended"] and lab.write(of="sync", name="MASTERS", at=r["at"], n=left)["n"]["mended"] == left


@needs
def test_a_child_that_dies_is_said(lab, monkeypatch):
    """Whatever its answer has no end for was not gone through: never "nothing to do"."""
    r = lab.look("MASTERS")["MASTERS"]
    real = engine.renamed_cmd
    monkeypatch.setattr(engine, "renamed_cmd", lambda *a, **k: real(*a, **k) and [paths.python_exe(), "-c", "import sys; sys.exit(3)"])
    before = lab.snap()
    e = lab.write(of="sync", name="MASTERS", at=r["at"], n=3)
    assert len(e["lost"]) == 2 and not e["n"] and not e["stopped"]
    same_but(before, lab.snap(), ())


@needs
@pytest.mark.parametrize("who", ["window", "menu", "convert", "sync"])
def test_beside_nobody_else(lab, monkeypatch, who):
    r = lab.look("MASTERS")["MASTERS"]
    before, lock = lab.snap(), routine.Lock()
    if who == "window":
        assert lock.take()
    elif who == "menu":
        monkeypatch.setattr(others, "running", lambda *a, **k: {"pid": 1, "what": "MASTERS"})
    elif who == "convert":
        lab.app.run = types.SimpleNamespace(busy=True)
    else:
        lab.app.today.busy = True
    try:
        with pytest.raises(Problem) as e:
            lab.app.call("renamed", {"do": "write", "of": "sync", "name": "MASTERS", "at": r["at"], "n": 3})
        assert e.value.key == {"window": "aside.other_on", "menu": "aside.others", "convert": "err.run_on", "sync": "err.look_on"}[who]
    finally:
        lock.free()
        lab.app.run, lab.app.today.busy = None, False
    same_but(before, lab.snap(), ())
    assert routine.Lock().take(0)


@needs
def test_this_window_is_never_another_one(lab, monkeypatch):
    """Sync looks every few seconds whether another window holds its lock: also in the moment
    before the work begins, and right after it, that is this one."""
    r, t, real, said = lab.look("MASTERS")["MASTERS"], lab.app.today, others.running, []
    routine.write_notes({"folder": "x", "steps": [], "at": 1.0, "beat": 1.0, "state": "ended"})
    monkeypatch.setattr(others, "running", lambda *a, **k: (t._look_around(), said.append(t.other), real(*a, **k))[2])
    lab.write(of="sync", name="MASTERS", at=r["at"], n=3)
    assert said and not any(x is not None for x in said) and not lab.app.renamed.holds


@needs
def test_the_window_closes_meanwhile(lab):
    r = lab.look("MASTERS")["MASTERS"]
    before = lab.snap()
    lab.app.call("renamed", {"do": "write", "of": "sync", "name": "MASTERS", "at": r["at"], "n": 3})
    lab.app.clients.append(types.SimpleNamespace(put=lambda ev: None))
    assert not lab.app.may_close()
    lab.app.clients.clear()
    lab.app.renamed.close()
    assert not lab.app.renamed.busy and routine.Lock().take(0)
    now = lab.snap()
    assert all(before[k][1:] == now[k][1:] for k in before) and before.keys() == now.keys()


# --- the gate ----------------------------------------------------------------------------------------

@pytest.fixture
def door(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    k = h.make_kit(tmp_path / "kit")
    home = paths.renamed_dir()
    home.mkdir(parents=True)
    (home / "only-1-0.json").write_text("[]", "utf-8")
    logs = paths.logs_dir() / "x"
    logs.mkdir(parents=True)
    (logs / "rows.json").write_text("{}", "utf-8")
    for d in ("a", "b"):
        (tmp_path / d).mkdir()
    return types.SimpleNamespace(kit=str(k), out=str(home / "answer-1-0.jsonl"), only=str(home / "only-1-0.json"), rows=str(logs / "rows.json"), a=str(tmp_path / "a"), b=str(tmp_path / "b"), tmp=tmp_path)


def test_the_shapes_that_pass(door):
    py, wiz = paths.python_exe(), os.path.join(door.kit, "jxl_photo.py")
    cmd = engine.renamed_cmd
    assert cmd(door.out, None, door.kit, "M") == [py, wiz, "--run-preset", "M", "--restamp-moved", door.out]
    assert cmd(door.out, door.only, door.kit, "M", door.rows) == [py, wiz, "--run-preset", "M", "--rows", door.rows, "--restamp-moved", door.out, "--only", door.only]
    assert cmd(door.out, door.only, src=door.a, dst=door.b) == [*paths.script_command(engine.ENCODER), door.a, door.b, "--mode", "0", "--restamp-moved", "--answer", door.out, "--only", door.only]


def test_nothing_else_does(door):
    py, wiz, enc = paths.python_exe(), os.path.join(door.kit, "jxl_photo.py"), paths.script_command(engine.ENCODER)[1]
    say, whole = ["--restamp-moved", door.out], [py, enc, door.a, door.b, "--mode", "0", "--restamp-moved", "--answer", door.out, "--only", door.only]
    mine = door.tmp / "answer-1-0.jsonl"
    old = h.make_kit(door.tmp / "old")
    (old / engine.ENCODER).write_bytes((old / engine.ENCODER).read_bytes().replace(b'"--answer"', b'"--other"'))
    bad = [[], [py], [py, wiz, "--run-preset", "M"], [py, wiz, "--run-preset", "--overwrite", *say], [py, wiz, "--run-preset", "M", *say, "--overwrite"], [py, wiz, "--run-preset", "M", "--overwrite", *say],
           [py, wiz, "--run-preset", "M", *say, "--only", door.out], [py, wiz, "--run-preset", "M", "--rows", door.only, *say], [py, wiz, "--run-preset", "M", "--restamp-moved", str(mine)], [py, wiz, "--run-preset", "M", "--restamp-moved", door.only],
           ["cmd", wiz, "--run-preset", "M", *say], [py, str(old / "jxl_photo.py"), "--run-preset", "M", *say], [py, str(door.tmp / "jxl_photo.py"), "--run-preset", "M", *say],
           [*whole, "--overwrite"], [*whole, "--delete-source"], whole[:-2], [py, enc, "--sync", door.b, *whole[4:]], [py, enc, "a", door.b, *whole[4:]], [py, enc, door.a, str(door.tmp / "none"), *whole[4:]],
           [*whole[:5], "8", *whole[6:]], [*whole[:6], "--restamp-then-sync", *whole[7:]], [py, os.path.join(door.kit, engine.ENCODER), *whole[2:]], [py, enc.replace("encoder", "decoder"), *whole[2:]], [*whole[:-1], str(paths.renamed_dir() / "only-2-0.json")]]
    engine.check_renamed(whole)
    for c in bad:
        with pytest.raises(engine.Refused):
            engine.check_renamed(c)
    # And nobody else's gate lets the word through.
    for c in (whole, [py, wiz, "--run-preset", "M", *say]):
        for gate in (engine.check, engine.check_preset, engine.check_aside):
            with pytest.raises(engine.Refused):
                gate(c)


def test_older_scripts_are_told_apart(door):
    assert toolkit.mends(door.kit) == "" and toolkit.mends(str(door.tmp / "none")) == "tk.not_one"
    f = Path(door.kit) / "jxl_photo.py"
    f.write_bytes(f.read_bytes().replace(b'"--restamp-moved", metavar="OUT"', b'"--x", metavar="OUT"'))
    assert toolkit.mends(door.kit) == "rn.old"


@needs
def test_what_really_starts(lab, monkeypatch):
    """A spy at the one place where programs start: a look has no such word, a press nothing but the known shape."""
    real, seen = subprocess.Popen, []

    class Spy(real):
        def __init__(self, cmd, *a, **k):
            seen.append(list(map(str, cmd)) if isinstance(cmd, list) else [cmd])
            super().__init__(cmd, *a, **k)
    monkeypatch.setattr(engine.subprocess, "Popen", Spy)
    r = lab.look("MASTERS")["MASTERS"]
    assert not [c for c in seen if any("restamp" in a for a in c)]
    seen.clear()
    lab.write(of="sync", name="MASTERS", at=r["at"], n=3)
    some = [c for c in seen if any("restamp" in a for a in c)]
    assert len(some) == 1 and not [a for c in seen for a in c if re.match(r"--(delete|overwrite|move|repair|set-aside)", a)]
    assert [a for a in some[0] if a.startswith("--")] == ["--run-preset", "--rows", "--restamp-moved"]


# --- how an answer is read -----------------------------------------------------------------------------

def test_an_answer_that_grows(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    j, f = renamed.Job("aside", 4, [], lambda: None), tmp_path / "a.jsonl"
    say = lambda photo, state, why="": json.dumps({"photo": f"D:\\{photo}.tif", "jxl": f"D:\\{photo}{state}.jxl", "state": state, "reason": why}) + "\n"
    head = json.dumps({"kind": renamed.KIND, "format": 1, "jxls": 6}) + "\n"
    assert not j._read(str(f))
    f.write_text(head + say("a", "mended")[:20], "utf-8")
    assert j._read(str(f)) and (j.sum, j.done) == (6, 0)
    # Of a photo of several pages the worst one is said.
    f.write_text(head + say("a", "mended") + say("a", "failed", "open") + say("a", "already") + say("b", "already") + say("b", "mended") + say("c", "no_jxl") + say("c", "a word of later"), "utf-8")
    assert j._read(str(f)) and j.done == 6
    e = j.result()
    assert (e["n"], e["words"], e["missing"]) == ({"failed": 1, "mended": 1, "unread": 1}, "open", 1) and not j.files[str(f)][1]
    f.write_text(json.dumps({"kind": "another"}) + "\n", "utf-8")
    with pytest.raises(ValueError):
        renamed.Job("aside", 1, [], lambda: None)._read(str(f))


def test_what_a_killed_window_left_goes_after_two_days(tmp_path):
    for n, days in (("answer-1-0.jsonl", 3), ("answer-1-0.2.jsonl", 3), ("only-1-0.json", 3), ("only-2-0.json", 0), ("mine.json", 9)):
        (tmp_path / n).write_text("", "utf-8")
        os.utime(tmp_path / n, (time.time() - 86400 * days,) * 2)
    renamed._sweep(tmp_path)
    assert {f.name for f in tmp_path.iterdir()} == {"only-2-0.json", "mine.json"}


def test_every_word_is_there():
    w = json.loads((ROOT / "gui" / "web" / "strings" / "renamed.json").read_text("utf-8"))
    for s in renamed.STATES:
        assert s in ("mended", "already") or f"rn.not.{s}" in w and f"rn.not.{s}.one" in w
    assert threading.active_count()
