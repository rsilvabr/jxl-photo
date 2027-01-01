"""Settings, "Care of the archive": finished JXLs are put in order (gui/care.py, gui/in_order.py).
The scripts decide and write (test_order_list.py has their part); here it is asked

    what the look finds in each kind of file, and what a press with these ticks sends: every file in
    which something ticked was found, and for each of them every ticked mend
    that no file besides these is another afterwards, and that no picture ever is
    what is refused: a look of another sitting, other numbers than the page showed, somebody else at work
    Stop, Close, a window that is killed, a second window
    what is said of the originals, and what is kept of a press
"""
import hashlib
import itertools
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from test_gui_make import MASTERS, PACK, home, jpg  # noqa: F401
from test_gui_today import needs, until
from test_order_list import NAME, held, made, picture  # noqa: F401

import jxl_photo_common as com
from gui import (
    calls,
    care,
    engine,
    in_order,
    others,
    parts,
    paths,
    routine,
    server,
    shell,
    thumbs,
)
from gui.dev import drive
from gui.shell import EdgeShell

pytestmark = [pytest.mark.skipif(os.name != "nt", reason="Windows"), needs]

CAMERA = {"lossy, hidden.jxl", "marks, comes back.jxl", "master, hidden.jxl", "packed with XMP, hidden.jxl", "packed, hidden.jxl"}
SMALL = {"master, hidden.jxl", "master, shown.jxl", "master, shown behind.jxl"}
JPEG = {"marks, broken.jxl"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLGUI_PRESETS", "beside")
    monkeypatch.setenv("JXLPHOTO_JXL_THUMB", "1")
    monkeypatch.setattr(others, "commands", list)                                   # (other tests run beside this one)
    monkeypatch.setattr(thumbs, "state", lambda: {"state": "on", "older": False})
    a = server.App(shell.NoShell())
    yield a
    a.close()


@pytest.fixture
def kinds(made, tmp_path):  # noqa: F811
    d = tmp_path / NAME
    d.mkdir()
    for f in made.glob("*.jxl"):
        shutil.copy2(f, d / f.name)
    return d


def look(app, folder):
    app.shell.pick_folder = lambda title: str(folder)
    app.call("care", {"do": "pick"})
    app.call("care", {"do": "look"})
    until(lambda: not app.care.busy)
    s = app.call("care", {})
    assert not s["error"], s
    return s


def tick(app, *ticks):
    for m in care.MENDS:
        s = app.call("care", {"do": "tick", "what": m, "on": m in ticks})
    return s


def begin(app, *ticks):
    o = tick(app, *ticks)["order"]
    return app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})


def press(app, *ticks):
    begin(app, *ticks)
    until(lambda: not app.in_order.busy)
    return app.in_order.public()["end"]


def listed(app, end, group):
    return app.call("in_order", {"do": "names", "id": end["id"], "group": group})["names"]


def whole(d):
    return {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in Path(d).iterdir()}


def many(made, to, n, name="packed, hidden.jxl"):  # noqa: F811
    to.mkdir(parents=True)
    for i in range(n):
        shutil.copy2(made / name, to / f"{i:04}.jxl")
    return to


# --- the look -------------------------------------------------------------------------------------------------

def test_what_the_look_finds_in_each_kind_of_file(app, kinds):
    leftover = kinds / f"{'0' * 32}_gone.jxl.tmp"
    shutil.copy2(kinds / "master, shown.jxl", leftover)
    was = whole(kinds)
    s = look(app, kinds)
    found = {g: set(app.call("care", {"do": "names", "group": g})["names"]) for g in s["result"]["which"]}
    assert found == {"alone": {"marks, comes back.jxl", "packed with XMP, hidden.jxl", "packed, hidden.jxl", "packed, shown.jxl"}, "mendable": JPEG, "aged": {"marks, hopeless.jxl"}, "broken": {"broken.jxl"},
                     "exif": CAMERA, "picture": SMALL, "bare": {"no EXIF.jxl"}, "signed": {"signed.jxl"}, "lost": {leftover.name}, "aged_hidden": {"marks, hopeless.jxl"},
                     "unproven": {"lossy, hidden.jxl", "master, hidden.jxl", "master, shown.jxl", "master, shown behind.jxl", "no EXIF.jxl", "signed.jxl", "small, shown.jxl"}}
    assert whole(kinds) == was and s["result"]["whole"] and s["result"]["none"] == 7
    o = s["order"]
    assert (o["ticks"], o["n"]) == (["camera"], 5)                           # the JPEG that does not come back, and pictures, are off
    assert tick(app, "jpeg")["order"]["by"] == {"jpeg": 1, "camera": 0, "picture": 0}


@pytest.mark.parametrize("ticks", [c for n in (1, 2, 3) for c in itertools.combinations(care.MENDS, n)], ids=" ".join)
def test_a_press_sends_what_is_ticked_and_touches_nothing_else(app, kinds, monkeypatch, ticks):
    look(app, kinds)
    sent, real = {}, in_order.write
    monkeypatch.setattr(in_order, "write", lambda f, d: (sent.update({os.path.basename(x["path"]): x for x in d["files"]}) if f.name.startswith("list-") else None, real(f, d)))
    was, pictures = whole(kinds), {f.name: picture(f) for f in kinds.iterdir()}
    end = press(app, *ticks)
    want = (CAMERA if "camera" in ticks else set()) | (SMALL if "picture" in ticks else set()) | (JPEG if "jpeg" in ticks else set())
    assert set(sent) == want and all(x["may"] == list(ticks) and (x["size"], x["date"]) == (len(was[n][0]), was[n][1]) for n, x in sent.items())
    now = whole(kinds)
    assert set(now) == set(was) | ({"checksums.md5"} if (kinds / "checksums.md5").exists() else set())
    changed = {n for n in was if was[n][0] != now[n][0]}
    alone = {"master, shown behind.jxl"} if ticks in (("picture",), ("jpeg", "picture")) else set()               # its picture would hide the EXIF, and nobody ticked that
    assert changed == want - alone and {n: picture(kinds / n) for n in was} == pictures and all(now[n][1] == was[n][1] for n in was)
    assert (end["files"], end["wrote"], end["stayed"], end["n"].get("unreached", 0)) == (len(want), len(want - alone), len(alone), 0) and end["ticks"] == list(ticks)
    assert listed(app, end, "stay.hides") == sorted(alone)
    shown = {n for n in was if com._exif_place(kinds / n)[0] == "shown"}
    if "camera" in ticks:
        assert CAMERA <= shown and ("marks, broken.jxl" in shown) == ("jpeg" in ticks)
    if "jpeg" in ticks:
        assert listed(app, end, "did.jpeg") == listed(app, end, "other_jpeg") == sorted(JPEG)
    # The page's numbers go by the answers, and are those of a new look; what is left stays found.
    s = app.call("care", {})
    assert s["order"]["n"] == 0 and s["result"]["put"] == {"id": end["id"], "at": end["at"], "n": end["wrote"], "left": 0} and s["result"]["yes"]
    after = {k: v for k, v in s["result"]["counts"].items() if k not in ("alone", "same", "mended")}
    if alone:
        after["picture"] += 1
    again = look(app, kinds)["result"]["counts"]
    assert after == {k: v for k, v in again.items() if k not in ("alone", "same", "mended")}


def test_without_packed_ones_no_jpeg_is_asked_for(app, made, tmp_path, monkeypatch):  # noqa: F811
    d, asked, real = many(made, tmp_path / "x", 3, "master, hidden.jxl"), [], engine.care_cmd
    monkeypatch.setattr(engine, "care_cmd", lambda *a: (asked.append(a[3]), real(*a))[1])
    s = look(app, d)
    assert asked == [True] and s["result"]["whole"] and s["result"]["none"] == s["result"]["counts"]["exif"] == 3 and s["order"]["n"] == 3
    (d / "0001.jxl").write_bytes((d / "0001.jxl").read_bytes()[:90000])
    s = look(app, d)
    assert asked == [True, True, False] and s["result"]["counts"]["damaged"] == 1 and s["order"]["n"] == 2


def test_small_pictures_are_offered_only_where_they_are_made(app, kinds, monkeypatch):
    monkeypatch.setattr(thumbs, "state", lambda: {"state": "off", "older": False})
    s = look(app, kinds)
    assert s["pictures"] == "none" and s["result"]["counts"]["picture"] == 3
    with pytest.raises(calls.Problem, match="care.again_first"):
        app.call("care", {"do": "tick", "what": "picture", "on": True})
    monkeypatch.setattr(thumbs, "state", lambda: {"state": "on", "older": False})
    look(app, kinds)
    o = tick(app, "picture")["order"]
    app.about = {**app.about, "menu": {**(app.about.get("menu") or {}), "changed": [["jxl_recompressor", "EXPLORER_THUMBNAIL", "off", "auto"]]}}        # switched off since: the script would take them out
    was = whole(kinds)
    with pytest.raises(calls.Problem, match="ord.changed"):
        app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
    assert app.call("care", {})["pictures"] == "set" and app.call("care", {})["order"]["n"] == 0 and whole(kinds) == was and not app.in_order.busy


def test_camera_data_alone_with_small_pictures_off(app, kinds):
    """The scripts' settings say "off": that is about the small pictures, and the camera data are put in order all the same."""
    (paths.data_dir() / "off.json").write_text(json.dumps({"jxl_recompressor": {"EXPLORER_THUMBNAIL": "off"}}), "utf-8")
    real, env = paths.toolkit_env, {"JXLPHOTO_SETTINGS": str(paths.data_dir() / "off.json")}
    paths.toolkit_env = lambda *a, **k: {**real(*a, **k), **env}
    try:
        look(app, kinds)
        end = press(app, "camera")
    finally:
        paths.toolkit_env = real
    assert (end["wrote"], end["broken"], end["n"].get("unreached", 0)) == (5, "", 0), end


# --- what is refused --------------------------------------------------------------------------------------------

def test_only_a_look_of_this_sitting_and_only_what_was_shown(app, kinds):
    s = look(app, kinds)
    b = server.App(shell.NoShell())                                                       # the next window knows the numbers, and has no list
    try:
        t = b.call("care", {})
        assert t["result"]["counts"] == s["result"]["counts"] and t["order"] is None
        with pytest.raises(calls.Problem, match="ord.changed"):
            b.call("care", {"do": "press", "id": s["order"]["id"], "n": 5})
        with pytest.raises(calls.Problem, match="care.again_first"):
            b.call("care", {"do": "tick", "what": "jpeg", "on": True})
    finally:
        b.close()
    for bad in ({}, {"id": s["order"]["id"], "n": 4}, {"id": "0" * 64, "n": 5}, {"id": None, "n": 5}):
        with pytest.raises(calls.Problem, match="ord.changed"):
            app.call("care", {"do": "press", **bad})
    tick(app, "jpeg", "camera")
    with pytest.raises(calls.Problem, match="ord.changed"):                                # ticked since
        app.call("care", {"do": "press", "id": s["order"]["id"], "n": 5})
    tick(app)
    with pytest.raises(calls.Problem, match="ord.changed"):
        app.call("care", {"do": "press", "id": app.care.order()["id"], "n": 0})
    assert not app.in_order.busy and not paths.in_order_dir().exists()


@pytest.mark.parametrize("who, word", [("run", "err.run_on"), ("sync", "err.look_on"), ("quick", "err.look_on"), ("aside", "aside.on"), ("name", "rn.on"), ("programs", "prog.busy"), ("window", "aside.other_on"),
                                       ("preset", "aside.others"), ("bat", "aside.others"), ("look", "care.on"), ("away", "care.away")])
def test_beside_nobody_else(app, kinds, monkeypatch, who, word):
    look(app, kinds)
    o, was, undo = app.care.order(), whole(kinds), None

    class Busy:
        busy = on = True
    if who == "run":
        app.run = Busy()
        undo = lambda: setattr(app, "run", None)
    elif who == "sync":
        monkeypatch.setattr(app.today, "busy", True, raising=False)
    elif who == "quick":
        monkeypatch.setattr(app.today, "quick", Busy())
    elif who == "aside":
        monkeypatch.setattr(type(app.aside), "busy", property(lambda self: True))
    elif who == "name":
        app.renamed.job = Busy()
        undo = lambda: setattr(app.renamed, "job", None)
    elif who == "programs":
        monkeypatch.setattr("gui.renamed.programs.busy", lambda: True)
    elif who == "window":
        lock = routine.Lock()
        assert lock.take()
        undo = lock.free
    elif who == "preset":
        app.today.folder = str(ROOT)
        monkeypatch.setattr(others, "running", lambda *a, **k: {"pid": 1, "what": "MASTERS"})
    elif who == "bat":
        monkeypatch.setattr(others, "scripts_around", lambda folder: folder == str(kinds))
    elif who == "look":
        app.care.job = care.Look(app.care, str(kinds))
        undo = lambda: setattr(app.care, "job", None)
    elif who == "away":
        monkeypatch.setattr(in_order.os.path, "isdir", lambda p: False)
    try:
        with pytest.raises(calls.Problem, match=word):
            app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
    finally:
        if undo:
            undo()
        monkeypatch.undo()
    assert whole(kinds) == was and not app.in_order.busy and not app.in_order.holds
    free = routine.Lock()
    assert free.take()                                                                    # and the lock of Sync is nobody's
    free.free()


def test_while_it_works_nothing_else_begins(app, made, tmp_path, monkeypatch):  # noqa: F811
    b = server.App(shell.NoShell())                                                       # another window, which sees it by the lock
    look(app, many(made, tmp_path / "x", 90))
    look(b, tmp_path / "x")
    monkeypatch.setattr(care.Care, "lanes", lambda self: 1)
    begin(app, "camera")
    for name, body in (("care", {"do": "look"}), ("care", {"do": "tick", "what": "jpeg", "on": True}), ("care", {"do": "pick"}), ("care", {"do": "press", "id": 1, "n": 1}), ("run", {}), ("routine", {}), ("quick", {}), ("aside", {"do": "look"}), ("renamed", {"do": "write", "of": "sync"})):
        with pytest.raises(calls.Problem, match="ord.on"):
            app.call(name, body)
    assert app.working and app.today.held()
    try:
        o = b.care.order()
        with pytest.raises(calls.Problem, match="aside.other_on"):
            b.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
        b.in_order.cuts()                                                                 # and does not take it for one that was cut
        assert app.in_order.busy and not [r for r in b.call("history", {})["runs"] if r["kind"] == "in_order"] and not list(paths.in_order_dir().glob("*/end.json"))
    finally:
        b.close()
    until(lambda: not app.in_order.busy, 400)                                              # ninety files, one after the other: 75 s on a computer that has other work
    assert app.in_order.end["wrote"] + app.in_order.end["n"].get("stay.open", 0) == 90 and not app.working


# --- files that change, and that nobody may write ------------------------------------------------------------------

def test_what_changed_or_is_held_stays_and_is_named(app, kinds):
    look(app, kinds)
    o = tick(app, "camera")["order"]
    (kinds / "packed, hidden.jxl").write_bytes((kinds / "packed, shown.jxl").read_bytes())                # saved again since the look
    os.unlink(kinds / "lossy, hidden.jxl")
    os.chmod(kinds / "packed with XMP, hidden.jxl", 0o444)
    free = held(kinds / "master, hidden.jxl", 1)
    was = whole(kinds)
    try:
        app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
        until(lambda: not app.in_order.busy)
    finally:
        free()
        os.chmod(kinds / "packed with XMP, hidden.jxl", 0o666)
    end, now = app.in_order.end, whole(kinds)
    assert end["n"] == {"did.camera": 1, "stay.open": 1, "stay.read_only": 1, "stay.changed": 1, "stay.gone": 1} and (end["wrote"], end["stayed"]) == (1, 4)
    assert {n for n in was if was[n] != now[n]} == {"marks, comes back.jxl"} and not list(kinds.glob("*.tmp"))
    assert app.care.order()["n"] == 2                                                     # the two that somebody can set free; the others wait for a look
    end = press(app, "camera")
    assert end["n"] == {"did.camera": 2} and app.care.order()["n"] == 0


def test_what_is_known_of_these_files_is_forgotten(app, kinds, monkeypatch):
    from gui import convert
    gone = []
    monkeypatch.setattr(convert, "forget", lambda f: gone.extend(map(os.path.basename, f)))
    look(app, kinds)
    press(app, "camera")
    assert set(gone) == CAMERA


# --- Stop, Close, and a window that is killed -----------------------------------------------------------------------------

@pytest.fixture
def ended_alive(monkeypatch):
    """The commands of a press that were ended while they still worked."""
    out, real = [], engine.Child.kill
    monkeypatch.setattr(engine.Child, "kill", lambda self: (out.append(self.p.args) if self.p.poll() is None and "--only" in self.p.args else None, real(self))[1])
    return out


def test_stop_finishes_what_is_in_hand(ended_alive, app, made, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(care.Care, "lanes", lambda self: 2)
    d = many(made, tmp_path / "x", 60)
    look(app, d)
    begin(app, "camera")
    until(lambda: (app.in_order.public()["job"] or {}).get("done", 9) > 2)
    app.call("in_order", {"do": "stop"})
    assert app.in_order.public()["job"] is None or app.in_order.public()["job"]["stopping"]
    until(lambda: not app.in_order.busy)
    end = app.in_order.end
    assert not ended_alive and end["stopped"] and not end["broken"] and 2 < end["wrote"] < 60 and end["wrote"] + end["n"]["unreached"] == 60 and not list(d.glob("*.tmp"))
    assert sum(com._exif_place(f)[0] == "shown" for f in d.glob("*.jxl")) == end["wrote"]
    assert app.care.public()["result"]["put"]["left"] == end["n"]["unreached"]                              # (the page says "look again" by it)
    assert app.care.order()["n"] == 0 and look(app, d)["order"]["n"] == 60 - end["wrote"]                    # look again, and the rest is there
    assert press(app, "camera")["wrote"] == 60 - end["wrote"]
    r = app.call("history", {})["runs"]
    assert [(x["kind"], x["stopped"], x["wrote"]) for x in r] == [("in_order", False, 60 - end["wrote"]), ("in_order", True, end["wrote"])] and not app.call("history", {})["wait"]


def test_the_window_closes_in_the_middle(ended_alive, app, made, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(care.Care, "lanes", lambda self: 1)
    d = many(made, tmp_path / "x", 60)
    look(app, d)
    begin(app, "camera")
    until(lambda: (app.in_order.public()["job"] or {}).get("done", 9) > 1)
    app.clients.append(queue.Queue())
    assert app.may_close() is False                                                       # the page asks
    app.in_order.close()
    assert not ended_alive and not app.in_order.busy and app.in_order.end["stopped"] and not list(d.glob("*.tmp"))
    shown = sum(com._exif_place(f)[0] == "shown" for f in d.glob("*.jxl"))
    assert shown == app.in_order.end["wrote"] < 60
    app.in_order.closed = False


def test_stop_now_ends_it_at_once(ended_alive, app, made, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(care.Care, "lanes", lambda self: 1)
    d = many(made, tmp_path / "x", 60)
    was = {f.name: picture(f) for f in d.iterdir()}
    look(app, d)
    begin(app, "camera")
    until(lambda: (app.in_order.public()["job"] or {}).get("done", 9) > 1)
    app.call("in_order", {"do": "stop"})
    app.call("in_order", {"do": "stop_now"})
    until(lambda: not app.in_order.busy)
    assert app.in_order.end["stopped"] and app.in_order.end["n"]["unreached"] and {f.name: picture(f) for f in d.glob("*.jxl")} == was


KILLED = """
import os, sys, time
sys.path[:0] = [sys.argv[1]]
from gui import care, others, server, shell
others.commands = lambda: []
care.Care.lanes = lambda self: 2
a = server.App(shell.NoShell())
a.shell.pick_folder = lambda title: sys.argv[2]
a.call("care", {"do": "pick"}); a.call("care", {"do": "look"})
while a.care.busy: time.sleep(.02)
o = a.care.order()
a.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
while a.in_order.busy and a.in_order.job.done < int(sys.argv[3]): time.sleep(.002)
os._exit(9)
"""


def test_a_window_that_is_killed_is_told_by_the_next(app, made, tmp_path):  # noqa: F811
    d = many(made, tmp_path / "x", 40)
    was = {f.name: picture(f) for f in d.iterdir()}
    r = subprocess.run([sys.executable, "-c", KILLED, str(ROOT), str(d), "4"], capture_output=True, text=True, check=False)
    assert r.returncode == 9, r.stderr
    app.in_order.cuts()
    run, = [x for x in app.call("history", {})["runs"] if x["kind"] == "in_order"]
    end = app.call("in_order", {"do": "kept", "id": run["press"]})["end"]
    assert run["cut"] and end["cut"] and 4 <= end["wrote"] < 40 and end["wrote"] + end["n"]["unreached"] == 40
    shown = {f.name for f in d.glob("*.jxl") if com._exif_place(f)[0] == "shown"}
    assert set(listed(app, end, "did.camera")) <= shown and {f.name: picture(f) for f in d.glob("*.jxl")} == was               # (one may be written whose answer nobody heard)
    app.in_order.cuts()                                                                   # said once
    assert len(app.call("history", {})["runs"]) == 1
    s = look(app, d)
    assert s["order"]["n"] == 40 - len(shown) and press(app, "camera")["wrote"] == 40 - len(shown)


def test_a_script_that_does_not_begin_or_refuses_is_said(app, kinds, monkeypatch):
    look(app, kinds)
    was, real = whole(kinds), engine.order_cmd
    monkeypatch.setattr(engine, "order_cmd", lambda kind, *a: [sys.executable, "-c", "import sys; sys.exit('no djxl here')"] if kind == "packed" else real(kind, *a))
    end = press(app, "camera")
    assert end["broken"] == "no djxl here" and end["n"] == {"did.camera": 2, "unreached": 3} and end["log"]          # the other script had its turn
    assert {n for n in was if whole(kinds)[n] != was[n]} == {"lossy, hidden.jxl", "master, hidden.jxl"}
    monkeypatch.setattr(in_order.Press, "run", lambda self: 1 / 0)
    look(app, kinds)
    end = press(app, "camera")
    assert "ZeroDivisionError" in end["broken"] and end["wrote"] == 0 and not app.in_order.holds


def test_what_cannot_be_written_down_first_does_not_begin(app, kinds, monkeypatch):
    look(app, kinds)
    o, was = app.care.order(), whole(kinds)
    for file in ("list-other.json", "press.json"):
        def full(f, d, file=file):
            if f.name == file:
                raise OSError(28, "no space")
            f.write_text(json.dumps(d), "utf-8")
        monkeypatch.setattr(in_order, "write", full)
        with pytest.raises(calls.Problem, match="today.no_notes"):
            app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
        assert not list(paths.in_order_dir().iterdir()) and whole(kinds) == was and not app.in_order.busy and not app.in_order.holds


# --- the originals -------------------------------------------------------------------------------------------------------

def test_whose_original_is_still_there(home, monkeypatch):  # noqa: F811
    monkeypatch.setattr(care, "finds", lambda r: {"camera"})                              # (all are in order: as if each had something)
    a = home.app
    jpg(home.src / "Harbour" / "e.jpg", 5)
    jpg(home.src / "Harbour" / "f.jpg", 6)
    home.choose(on=["phone"])
    assert home.press() is None and home.run()["word"] == "good"
    at = home.lib / PACK / "Harbour"
    of = lambda: {Path(r["path"]).name: r["of"] for r in a.care.look_of().rows.values()}
    look(a, home.lib / PACK)
    assert of() == {"d.jxl": "there", "e.jxl": "there", "f.jxl": "there"}
    (home.src / "Harbour" / "d.jpg").unlink()
    jpg(home.src / "Harbour" / "e.jpg", 7)                                                 # another JPEG lies there now
    s = look(a, home.lib / PACK)
    assert of() == {"d.jxl": "gone", "e.jxl": "gone", "f.jxl": "there"} and (s["order"]["there"], s["order"]["gone"], s["order"]["unknown"]) == (1, 2, 0)
    # The masters: by the plan of the line that makes them.
    (home.src / "Harbour" / "b.tif").unlink()
    look(a, home.lib / MASTERS)
    assert of() == {"a.jxl": "there", "b.jxl": "gone", "c.jxl": "there"}
    # A folder of the photos can't be reached: nobody knows, and "the only copy" is said of none.
    home.src.rename(home.src.with_name("away"))
    look(a, home.lib / PACK)
    assert set(of().values()) == {None}
    # And where no preset writes.
    shutil.copytree(at, home.lib / "elsewhere")
    s = look(a, home.lib / "elsewhere")
    assert set(of().values()) == {None} and s["order"]["unknown"] == 3


def test_the_jpeg_beside_and_one_of_the_same_name(app):
    x = care.Look(app.care, "C:\\x")
    row = lambda **k: {**x.row("C:\\x\\a.jxl"), "packed": True, "g": "alone", **k}
    ask = lambda r, photos=(), lines=(): care.Care._original(x, r, list(photos), list(lines))
    me, there = str(ROOT / "LICENSE"), [("c:\\x\\", True)]
    assert ask(row(beside=True)) == "there" and ask(row(beside=False)) is None and ask(row(beside=False), lines=there) == "gone"
    assert ask(row(), lines=[*there, ("c:\\x\\", False)]) is None and ask(row(), lines=[*there, ("", False)]) is None and ask(row(), lines=[("c:\\y\\", True)]) is None
    assert ask(row(jpeg=x.sum(me)), [me], there) == "there" and ask(row(jpeg="0" * 32), [me], there) == "gone"               # by its sum, not by its name
    assert ask(row(g="mendable", jpeg="0" * 32, named=x.sum(me)), [me], there) == "there"  # what comes back from it is another one in any case
    assert ask(row(g="newer"), [me], there) == "gone" and ask(row(packed=False), [me], there) == "there"


# --- what the check of the first round found ------------------------------------------------------------------------------

def flipped(f, at=.5, n=40):
    """Some bytes in the middle of the picture are others."""
    b = bytearray(Path(f).read_bytes())
    i, last = 0, None
    while i < len(b):
        size = int.from_bytes(b[i:i + 4], "big") or len(b) - i
        if bytes(b[i + 4:i + 8]) in (b"jxlc", b"jxlp"):
            last = i + 8, size - 8
        i += size
    k = last[0] + int(last[1] * at)
    b[k:k + n] = bytes(x ^ 0x5A for x in b[k:k + n])
    Path(f).write_bytes(b)


def with_record(f):
    """The integrity record that the scripts put into a master (ExifTool takes no Japanese path)."""
    x = f.parent / "x.jxl"
    os.replace(f, x)
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP-dc:Relation+=" + com._codesum_token(x), str(x)], check=True)
    os.replace(x, f)


def groups(app, s):
    return {g: set(app.call("care", {"do": "names", "group": g})["names"]) for g in s["result"]["which"]}


def test_an_old_archive_opens_as_always_only_when_it_was_seen_to(app, made, tmp_path):  # noqa: F811
    d = tmp_path / "x"
    d.mkdir()
    for n in ("old", "damaged since", "filed", "filed, damaged since", "cut"):
        shutil.copy2(made / "marks, hopeless.jxl", d / f"{n}.jxl")
    shutil.copy2(made / "broken.jxl", d / "no marks.jxl")
    own = hashlib.md5((d / "filed.jxl").read_bytes()).hexdigest()
    (d / "checksums.md5").write_text(f"{own}  filed.jxl.jxl-md5\n{own}  filed, damaged since.jxl.jxl-md5\n", "utf-8")
    flipped(d / "damaged since.jxl"), flipped(d / "filed, damaged since.jxl")
    (d / "cut.jxl").write_bytes((d / "cut.jxl").read_bytes()[:20000])
    s = look(app, d)
    g = groups(app, s)
    assert g["aged"] == {"old.jxl", "filed.jxl"} and g["broken"] == {"no marks.jxl", "damaged since.jxl", "filed, damaged since.jxl"} and g["damaged"] == {"cut.jxl"}
    assert g["shut"] == {"damaged since.jxl", "filed, damaged since.jxl"} and s["result"]["counts"]["aged_hidden"] == 2


def test_nobody_could_tell_whether_it_opens(app, made, tmp_path, monkeypatch):  # noqa: F811
    d = many(made, tmp_path / "x", 2, "marks, hopeless.jxl")
    monkeypatch.setattr(engine, "sound_cmd", lambda *a: [sys.executable, "-c", "import sys; sys.exit('no')"], raising=False)
    s = look(app, d)
    assert groups(app, s) == {"unread": {"0000.jxl", "0001.jxl"}}                          # neither calmed nor called damaged


def test_a_master_is_held_against_its_own_record(app, made, tmp_path):  # noqa: F811
    d = many(made, tmp_path / "x", 4, "master, shown.jxl")
    for n in (0, 1):
        with_record(d / f"000{n}.jxl")
    flipped(d / "0001.jxl"), flipped(d / "0002.jxl")
    s = look(app, d)
    g = groups(app, s)
    assert g["rotten"] == {"0001.jxl"} and g["unproven"] | g.get("closed", set()) == {"0002.jxl", "0003.jxl"} and "0003.jxl" in g["unproven"] and s["result"]["whole"]
    assert "picture" not in g or "0001.jxl" not in g["picture"]                           # and it is no file to be put in order
    assert "0001.jxl" not in {Path(r["path"]).name for r, _ in app.care.look_of().order(care.MENDS)[1]}


def test_what_stopped_the_checking_of_pictures_is_not_called_checked(app, made, tmp_path, monkeypatch):  # noqa: F811
    d = many(made, tmp_path / "x", 3, "master, hidden.jxl")
    real = care.Look.pictures
    monkeypatch.setattr(care.Look, "pictures", lambda self: self.stop() or real(self))
    s = look(app, d)
    assert s["result"]["counts"]["unasked"] == 3 and not s["result"]["counts"]["unproven"] and s["order"]["n"] == 0        # and none of them is offered


def test_read_only_and_signed_ones_are_not_called_damaged(app, made, tmp_path):  # noqa: F811
    d = tmp_path / "x"
    d.mkdir()
    names = {"packed, hidden.jxl", "packed with XMP, hidden.jxl", "marks, comes back.jxl", "master, hidden.jxl"}
    for n in names:
        shutil.copy2(made / n, d / n)
        os.chmod(d / n, 0o444)
    x = (made / "signed.jxl").read_bytes()
    (d / "packed, signed.jxl").write_bytes((made / "packed, hidden.jxl").read_bytes() + x[x.index(b"jumb") - 4:])
    shutil.copy2(made / "packed, hidden.jxl", d / "held.jxl")
    free = held(d / "held.jxl", 1)
    try:
        s = look(app, d)
        g = groups(app, s)
        assert "odd" not in g and g["exif"] == names | {"held.jxl"} and g["signed"] == {"packed, signed.jxl"} and (s["order"]["n"], s["order"]["read_only"]) == (5, 4)
        assert press(app, "camera")["n"] == {"stay.read_only": 4, "stay.open": 1}
    finally:
        free()
        for n in names:
            os.chmod(d / n, 0o666)


def test_a_question_about_one_folder_never_writes_into_another(app, made, tmp_path):  # noqa: F811
    a, b = many(made, tmp_path / "a", 1), many(made, tmp_path / "b", 1, "marks, broken.jxl")
    look(app, b)
    tick(app, "jpeg", "camera")
    look(app, a)
    o, was = app.care.order(), whole(b)
    app.call("care", {"do": "choose", "id": care.id_of(str(b))})
    assert app.care.order()["n"] == o["n"] == 1
    with pytest.raises(calls.Problem, match="ord.changed"):
        app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
    assert whole(b) == was and not app.in_order.busy
    app.call("care", {"do": "choose", "id": care.id_of(str(a))})                          # back where it was asked: it is the same question
    assert app.care.order()["id"] == o["id"]


def test_a_file_that_is_another_since_the_look_goes_back_to_the_look(app, made, tmp_path):  # noqa: F811
    d = many(made, tmp_path / "x", 2)
    look(app, d)
    tick(app, "jpeg", "camera")
    shutil.copyfile(made / "marks, broken.jxl", d / "0000.jxl")                           # another photo, saved there under its name
    free = held(d / "0000.jxl", 0)
    try:
        assert press(app, "jpeg", "camera")["n"] == {"did.camera": 1, "stay.open": 1}
    finally:
        free()
    assert app.care.order()["n"] == 0
    s = look(app, d)
    assert s["result"]["counts"]["mendable"] == 1


def test_the_pages_of_a_scan_have_their_original(app):
    x = care.Look(app.care, "C:\\x")
    me = str(ROOT / "LICENSE")
    found, lines = {"c:\\x\\scan.jxl": [me]}, [("c:\\x\\", True)]
    of = lambda name: app.care._original(x, {**x.row(f"C:\\x\\{name}"), "packed": False}, app.care._photos(found, f"C:\\x\\{name}"), lines)
    assert [of(n) for n in ("scan.jxl", "scan_page2.jxl", "scan_page2_thumbnail.jxl", "scan_2.jxl", "other_page2.jxl")] == ["there", "there", "there", "gone", "gone"]


def test_the_jpeg_of_one_that_does_not_come_back_is_known_by_its_sum(app, tmp_path):
    x = care.Look(app.care, "C:\\x")
    me, lines = tmp_path / "a.jpg", [("c:\\x\\", True)]
    me.write_bytes(b"the original")
    r = {**x.row("C:\\x\\a.jxl"), "packed": True, "g": "mendable", "jpeg": "0" * 32}
    ask = lambda **k: app.care._original(x, {**r, **k}, [str(me)], lines)
    assert ask(named=hashlib.md5(b"the original").hexdigest()) == "there" and ask(named="1" * 32) == "gone" and ask(named=None) is None       # no line: a JPEG of that name, and nobody knows which
    subprocess.run(["attrib", "+O", str(me)], check=True)                                 # it waits in the cloud: not read, so not downloaded
    read, real = [], x.sum
    x.sum = lambda f: (read.append(f), real(f))[1]
    assert ask(named="1" * 32) is None and ask(g="alone", jpeg="1" * 32) is None and read == []
    assert app.care._original(x, {**r, "packed": False}, [str(me)], lines) == "there"        # a master's is known by its place, and is there
    subprocess.run(["attrib", "-O", str(me)], check=True)
    x.sum = lambda f: (setattr(x, "stopping", True), "")[1]
    assert ask(g="alone", jpeg="1" * 32) is None                                          # stopped while it was read: nobody knows


def test_what_lies_behind_a_link_is_left_out_and_named(app, made, tmp_path):  # noqa: F811
    import _winapi
    d, other = many(made, tmp_path / "x", 1), many(made, tmp_path / "other", 2)
    shutil.copy2(made / "marks, broken.jxl", other / "b.jxl")
    shutil.copy2(made / "master, shown.jxl", other / f"{'0' * 32}_gone.jxl.tmp")
    _winapi.CreateJunction(str(other), str(d / "link"))
    was = whole(other)
    s = look(app, d)
    g = groups(app, s)
    assert g["linked"] == {"link\\0000.jxl", "link\\0001.jxl", "link\\b.jxl"} and g["exif"] == {"0000.jxl"} and "mendable" not in g and "lost" not in g
    assert s["order"]["n"] == 1 and press(app, "jpeg", "camera")["files"] == 1 and whole(other) == was
    s = look(app, d / "link")                                                             # chosen itself, it is the folder
    assert s["order"]["n"] == 2 and not s["result"]["counts"]["linked"]


def one_bit(f):
    """Something falls over on the disk, and it does not open any more: size and date stay."""
    st, good = os.stat(f), Path(f).read_bytes()
    for at, n in ((.6, 1), (.001, 60), (.0001, 60), (0, 60)):                              # (a lossless one opens with thousands of wrong bytes in its middle, and nothing tells)
        Path(f).write_bytes(good)
        flipped(f, at, n)
        os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
        if subprocess.run(["djxl", str(f), "--disable_output"], capture_output=True, check=False).returncode:
            return
    raise AssertionError("it still opens")


@pytest.mark.parametrize("ticks", [("camera",), ("picture",), ("jpeg", "camera", "picture")], ids=" ".join)
def test_one_that_no_longer_opens_is_never_offered_and_never_written(app, made, tmp_path, ticks):  # noqa: F811
    """It has no record, so only its decoding tells. Written again it gets another size, and a backup would copy it over its good one."""
    d = tmp_path / "x"
    d.mkdir()
    for n in ("lossy, hidden.jxl", "master, hidden.jxl"):
        shutil.copy2(made / n, d / n)
        shutil.copy2(made / n, d / ("bad " + n))
        one_bit(d / ("bad " + n))
    was = whole(d)
    s = look(app, d)
    assert groups(app, s)["closed"] == {"bad lossy, hidden.jxl", "bad master, hidden.jxl"} and s["result"]["counts"]["exif"] == 2
    end = press(app, *ticks)
    now = whole(d)
    assert end["wrote"] == (1 if ticks == ("picture",) else 2) and all(now[n] == was[n] for n in was if n.startswith("bad"))


@pytest.mark.parametrize("phase", ["jpegs", "pictures"])
def test_after_a_stop_only_what_was_looked_at_is_offered(app, made, tmp_path, monkeypatch, phase):  # noqa: F811
    d = many(made, tmp_path / "x", 2, "master, hidden.jxl")
    shutil.copy2(made / "packed, hidden.jxl", d / "p.jxl")
    name = {"jpegs": "_audit", "pictures": "pictures"}[phase]
    real = getattr(care.Look, name)
    monkeypatch.setattr(care.Look, name, lambda self, *a: self.stop() or real(self, *a))
    s = look(app, d)
    assert (s["order"] or {"n": 0})["n"] == (0 if phase == "jpegs" else 1)                               # the JPEG in p.jxl came back; nobody asked whether the others open
    assert phase == "jpegs" or s["result"]["counts"]["unasked"] == 2


def test_one_that_changed_while_it_was_decoded_waits_for_the_next_look(app, made, tmp_path, monkeypatch):  # noqa: F811
    d = many(made, tmp_path / "x", 2, "master, hidden.jxl")
    real = care.Look.pictures

    def pictures(self):
        shutil.copyfile(made / "master, shown behind.jxl", d / "0000.jxl")                # saved again since the boxes were read
        real(self)
    monkeypatch.setattr(care.Look, "pictures", pictures)
    s = look(app, d)
    assert groups(app, s)["unread"] == {"0000.jxl"} and [Path(r["path"]).name for r, _ in app.care.look_of().order(care.MENDS)[1]] == ["0001.jxl"]


def test_a_tick_that_comes_in_between_is_not_pressed(app, kinds, monkeypatch):
    look(app, kinds)
    o, was, real = app.care.order(), whole(kinds), in_order.InOrder._alone

    def alone(self, folder):
        lock = real(self, folder)
        app.care.look_of().ticks.add("jpeg")                                              # a second page, right between the check and the list
        return lock
    monkeypatch.setattr(in_order.InOrder, "_alone", alone)
    with pytest.raises(calls.Problem, match="ord.changed"):
        app.call("care", {"do": "press", "id": o["id"], "n": o["n"]})
    assert whole(kinds) == was and not app.in_order.busy and not app.in_order.holds


def test_a_long_decoding_is_said_before_it_begins(app, made, tmp_path, monkeypatch):  # noqa: F811
    said = []
    monkeypatch.setattr(app, "notify", lambda e: said.append(e["job"]) if e.get("t") == "care" and e.get("job") else None)
    look(app, many(made, tmp_path / "x", 3, "master, hidden.jxl"))
    first = next(j for j in said if j["phase"] == "decoding")
    assert (first["done"], first["n"]) == (0, 3) and first["left"] > 0                     # how many and about how long, before the first one


def test_what_opens_and_has_nothing_noted_is_said_before_the_yes(app, made, tmp_path):  # noqa: F811
    d = many(made, tmp_path / "x", 3, "master, hidden.jxl")
    with_record(d / "0000.jxl")
    s = look(app, d)
    assert s["order"]["unproven"] == s["order"]["n"] - sum(Path(r["path"]).name == "0000.jxl" for r, _ in app.care.look_of().order(["camera"])[1]) == 2


# --- what is kept --------------------------------------------------------------------------------------------------------------

def answer(state, reason="", did=(), **k):
    return {"path": "C:\\x\\a.jxl", "size": 1, "date": 2, "state": state, "reason": reason, "did": list(did), **k}


@pytest.mark.parametrize("d, groups, again", [
    (None, ["unreached"], False),
    (answer("done", did=["camera"]), ["did.camera"], False),
    (answer("done", did=["jpeg", "camera"], original=True), ["did.camera", "did.jpeg", "original"], False),
    (answer("done", did=["jpeg"], original=False), ["did.jpeg", "other_jpeg"], False),
    (answer("done", did=["jpeg"], original=None), ["did.jpeg", "other_jpeg"], False),
    (answer("done", "exif", ["jpeg"], original=None), ["did.jpeg", "other_jpeg", "part.exif"], False),
    (answer("done", "open", ["jpeg"], original=None), ["did.jpeg", "other_jpeg", "part.open"], True),
    (answer("done", "small", ["camera"]), ["did.camera"], False),
    (answer("done", "lossy", ["camera"]), ["did.camera"], False),
    (answer("right"), ["right"], False),
    (answer("elsewhere", "packed"), ["stay.changed"], False),
    (answer("left", "read_only"), ["stay.read_only"], True),
    (answer("left", "marks"), ["stay.marks"], False),
    (answer("unknown", "memory"), ["stay.memory"], True),
    (answer("unknown", "differs"), ["stay.differs"], False),
    (answer("left", "a word of a later version"), ["stay.untold"], False),
    (answer("another state"), ["stay.untold"], False),
])
def test_what_an_answer_means(d, groups, again):
    assert in_order.became(d) == (groups, again)


def test_every_code_of_the_scripts_has_its_words():
    text = (ROOT / "jxl_photo_common.py").read_text("utf-8")
    table = text[text.index("# reason       left because"):text.index("ORDER_LIST_KIND = ")]
    codes = {w for m in re.finditer(r"^# ([a-z_]+(?:, [a-z_]+)*) ", table, re.MULTILINE) for w in m[1].split(", ")} - {"reason"}
    assert codes and codes <= set(in_order.WHY), codes - set(in_order.WHY)
    words = parts.words()
    keys = [*(f"ord.why.{w}" for w in in_order.WHY), *(f"ord.g.{g}" for g in in_order.GROUPS if "." not in g or g.startswith("did")), "ord.g.stay", "ord.g.part",
            *(f"care.{g}" for g in (*care.GROUPS, *care.MORE) if g != "aged_hidden"), "care.aged.camera", "care.aged.camera.all", "care.shut.all", "care.picture.none", "care.picture.set"]
    assert not [k for k in keys if not all((words.get(k) or {}).get(x) for x in ("en", "pt"))]
    js = (ROOT / "gui/web/in_order.js").read_text("utf-8")
    assert "AGAIN: " + json.dumps(list(in_order.AGAIN)) in js
    assert not [k for k, v in words.items() if k.startswith("ord.why") and (v["en"].endswith(".") or v["pt"].endswith("."))]


def test_the_list_is_opened_again_and_the_oldest_go(app, made, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(in_order, "KEPT", 2)
    d, ends = many(made, tmp_path / "x", 2), []
    for _ in range(3):
        for f in d.glob("*.jxl"):
            shutil.copy2(made / "packed, hidden.jxl", f)
        look(app, d)
        ends.append(press(app, "camera"))
        assert app.call("in_order", {"do": "seen"}) == {"job": None, "end": None}
    past = [r["press"] for r in app.call("history", {})["runs"]]
    assert past == [e["id"] for e in reversed(ends)]                                       # its line stays in History, also where the list is gone
    assert [app.call("in_order", {"do": "kept", "id": i})["end"] for i in past[:2]] == [ends[2], ends[1]]
    for bad in (past[2], None, "", "..", "..\\care", "20261229_000000_1_001_press", 5):
        with pytest.raises(calls.Problem, match="ord.kept_gone"):
            app.call("in_order", {"do": "kept", "id": bad})
    f = server.App.PLACES["in_order"].find
    assert f(app, {"id": past[0], "group": "did.camera", "n": 1}) == str(d / "0001.jxl") and [f(app, {"id": past[0], "group": g, "n": n}) for g, n in (("did.camera", 2), ("did.camera", True), ("did.camera", -1), ("x", 0), (None, 0))] == [""] * 5
    assert server.App.PLACES["in_order_log"].find(app, {"id": past[0]}).endswith("said-packed.log")


# --- the gate ------------------------------------------------------------------------------------------------------------------------

def test_the_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    mine, f = tmp_path / "data" / "in_order" / "x", tmp_path / "photos"
    mine.mkdir(parents=True), f.mkdir()
    for kind, script, word in (("packed", "jxl_jpeg_transcoder.py", "--repair-jbrd"), ("other", "jxl_recompressor.py", "--refresh-explorer-thumbnails")):
        with pytest.raises(engine.Refused):                                               # no list
            engine.order_cmd(kind, f, str(mine), 4)
        (mine / f"list-{kind}.json").write_text("{}")
        good = engine.order_cmd(kind, f, str(mine), 4)
        n = good.index(word) - 1
        assert good[n - 1].endswith(script) and good[n:] == [str(f), word, "--only", str(mine / f"list-{kind}.json"), "--answer", str(mine / f"answer-{kind}.jsonl"), "--workers", "4"]
        elsewhere = tmp_path / f"list-{kind}.json"
        elsewhere.write_text("{}")
        for bad in (good + ["--delete-source"], good[:-2], good[:n] + good[n + 1:], [x if x != "--only" else "--dry-run" for x in good], [str(elsewhere) if x.endswith(".json") else x for x in good],
                    [str(tmp_path / f"answer-{kind}.jsonl") if x.endswith(".jsonl") else x for x in good], ["0" if x == "4" else x for x in good], [str(tmp_path / "none") if x == str(f) else x for x in good],
                    [x.replace("transcoder", "x").replace("recompressor", "jpeg_transcoder") for x in good]):
            with pytest.raises(engine.Refused):
                engine.check_order(bad)
        for door in (engine.check, engine.check_care, engine.check_renamed):
            with pytest.raises(engine.Refused):
                door(good)
        (mine / f"answer-{kind}.jsonl").write_text("")
        with pytest.raises(engine.Refused):                                               # an answer that is there is never written over
            engine.check_order(good)


# --- the page ---------------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def page(made, tmp_path, monkeypatch):  # noqa: F811
    """The window itself, hidden, over a folder that an earlier one has looked at."""
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    monkeypatch.setenv("JXLPHOTO_JXL_THUMB", "1")
    monkeypatch.setenv("JXLGUI_PRESETS", "beside")
    d, data = tmp_path / NAME, tmp_path / "data"
    d.mkdir(), data.mkdir()
    for f in made.glob("*.jxl"):
        shutil.copy2(f, d / f.name)
    zero = dict.fromkeys((*care.GROUPS, *care.MORE), 0)
    (data / "care.json").write_text(json.dumps({"folders": {care.key(str(d)): {"folder": str(d), "at": time.time(), "files": 1, "done": 1, "none": 1, "whole": True, "old": False, "counts": zero, "lists": {}}}}), "utf-8")
    with drive.Session([], data=data, size=(1200, 900)) as s:
        s.folder = d
        s.js("App.state.settings.hinted = true; language('en'); Settings.open('care')")
        s.wait("$('#care-look') && !$('#care-look').disabled")
        yield s
        assert not s.log, s.log


def test_nothing_is_in_order_after_a_press_that_did_not_come_to_all(page):
    """Stopped, or broken: what it did not reach is not known any more, so that is no "Nothing to put in order"."""
    zero = dict.fromkeys((*care.GROUPS, *care.MORE), 0)
    show = lambda at, left, **k: page.js("Care.set({...Care.s, order: {id: 1, ticks: ['camera'], n: 0, size: 0, by: {}, orig: 0}, result: {...Care.s.result, at: 100, whole: true, files: 9, none: 9, which: [], put: {id: 'x', at: "
                                         + json.dumps(at) + ", n: 3, left: " + json.dumps(left) + "}, counts: " + json.dumps({**zero, **k}) + "}}); [!!$('#care-fine'), $('#care-again')?.textContent ?? null, !!$('#care-go')]")
    again = page.js("t('ord.again')")
    assert show(101, 236) == [False, again, False] and show(101, 236, picture=2) == [False, again, True]
    assert show(101, 0) == [True, None, False] and show(101, None) == [True, None, False]        # it came to all; one of an earlier version
    assert show(99, 236) == [True, None, False]                                                 # looked at again since


def test_escape_closes_the_box_and_nothing_else(page):
    page.js("InOrder.ask = {folder: 'x', result: {yes: true}, order: %s}; InOrder.render()" % json.dumps(ONE))
    assert page.js("$('#in-order').open")
    page.key("Escape", code=27)
    page.wait("!$('#in-order').open")
    assert page.js("App.screen") == "settings"
    page.js("InOrder.s = {job: {folder: 'x', done: 1, n: 3, x: .3, left: null, stopping: false}, end: null}; InOrder.render()")
    for _ in range(3):
        page.key("Escape", code=27)
        assert page.js("App.screen") == "settings"                                              # it works: only its own Stop ends it
    page.js("InOrder.s = {job: null, end: null}; InOrder.render()")
    page.key("Escape", code=27)
    page.wait("App.screen === 'photos'")


def test_nothing_is_in_order_that_was_not_looked_at(page):
    zero = dict.fromkeys((*care.GROUPS, *care.MORE), 0)
    show = lambda **k: page.js("Care.set({...Care.s, order: {id: 1, ticks: ['camera'], n: 0, size: 0, by: {}, orig: 0}, result: {...Care.s.result, whole: true, files: 9, none: 9, which: [], counts: " + json.dumps({**zero, **k}) + "}}); [$('#care-fine')?.className ?? null, !!$('#care-fine i.tick')]")
    assert show() == ["proof", True] and show(aged=2, bare=1, same=4) == ["proof", True]
    for g in ("unproven", "unasked", "unread", "cloud", "linked", "folders", "odd"):
        assert show(**{g: 1}) == ["sub", False], g
    for g in ("rotten", "closed", "broken", "damaged", "another", "differs", "lost"):
        assert show(**{g: 1}) == [None, False], g


def fits(page, css):
    return page.js(f"$$('{css}, {css} *').filter(e => e.scrollWidth > e.clientWidth + 1 && e.clientWidth && getComputedStyle(e).display !== 'inline').map(e => e.className + e.id + e.textContent.slice(0, 40))") == []


def test_from_the_look_to_the_kept_list(page):
    assert page.js("[!!$('#care-go'), $('#care-again') === null, !!$('#care-mends')]") == [False, True, False]
    page.click("#care-look")
    page.wait("Care.s.order && Care.s.order.n === 5", 60)
    assert page.js("$$('#care-mends > ul > li').map(l => [l.dataset.line, $('input', l)?.checked ?? null])")[:2] == [["mendable", False], ["exif", True]]
    text = page.js("$('#care-mends').innerText")
    assert "only that one is identical" in text and "Put 5 JXLs in order" in text and "5 files are written again" in text and "{" not in text
    assert "comes back" not in text and "backup" not in text                               # the rest is said in the question: this page is read on a small screen
    rows = page.js("$('#care-result').innerText")
    assert "This does nothing" not in rows and "It does not show its camera data in IrfanView either." in rows and "nothing tells whether" in rows
    was = whole(page.folder)
    page.click("#care-tick-jpeg")
    page.wait("Care.s.order.n === 6")
    page.click("#care-go")
    page.wait("$('#in-order').open")
    text = page.js("$('#in-order').innerText")
    for w in ("Put 6 JXLs in order?", "Camera data for IrfanView: 6", "The JPEG comes back again: 1", "only that one is identical", "Sync refuses it as another JPEG", "It is not known whether the originals are still there.", "Do you have a backup of this folder?"):
        assert w in text, (w, text)
    assert whole(page.folder) == was
    page.click("#ord-not")
    page.wait("!$('#in-order').open")
    assert whole(page.folder) == was and page.js("Care.s.order.n") == 6
    page.click("#care-go")
    for _ in range(60):                                                                  # (this window is a program of its own: it sees the scripts that other tests run beside this one, and refuses)
        page.click("#ord-go")
        page.wait("InOrder.s.end || InOrder.job || !$('#toast').hidden", 60)
        if page.js("$('#toast').hidden"):
            break
        assert "already running" in page.js("$('#toast').innerText")
        page.log.clear()
        page.js("$('#toast').hidden = true")
        time.sleep(1)
        page.wait("$('#care-go') && !$('#care-go').disabled")
        page.click("#care-go")
    page.wait("InOrder.s.end", 60)
    text = page.js("$('#in-order').innerText")
    assert "6 JXLs put in order" in text and "In 6 IrfanView shows the camera data now" in text and "not byte for byte the original" in text and "undefined" not in text and "ord." not in text
    page.click("#in-order [data-line='did.jpeg'] summary")
    page.wait("$$('#in-order [data-line=\"did.jpeg\"] li').length")
    assert page.js("$('#in-order [data-line=\"did.jpeg\"] li .out').textContent") == "marks, broken.jxl"
    page.click("#ord-close")
    page.wait("!$('#in-order').open && Care.s.result.put && !$('#care-go:not([disabled])')")
    assert "6 JXLs were put in order today" in page.js("$('#care-put').innerText")
    page.js("go('history')")
    page.wait("$('#hs [data-press]')")
    assert "6 written" in page.js("$('#hs').innerText") and str(page.folder) in page.js("$('#hs').innerText")
    page.click("#hs [data-press]")
    page.wait("$('#in-order').open")
    assert "6 JXLs put in order" in page.js("$('#in-order').innerText")
    page.js("language('pt')")
    assert "6 JXLs arrumados" in page.js("$('#in-order').innerText")
    page.click("#ord-close")
    page.wait("!$('#in-order').open")


ORDER = {"id": 3, "ticks": ["jpeg", "camera", "picture"], "n": 1240, "size": 2.1e9, "read_only": 3, "there": 900, "gone": 38, "unknown": 302, "by": {"jpeg": 12, "camera": 1200, "picture": 310}, "orig": 3, "unproven": 410, "aside": ["E:\\jxl-photo set aside\\2026-12-01 10-00"], "odd_answers": True}
ONE = {**ORDER, "ticks": ["jpeg"], "n": 1, "read_only": 1, "there": 0, "gone": 1, "unknown": 0, "by": {"jpeg": 1, "camera": 0, "picture": 0}, "orig": 1, "odd_answers": False}
END = {"id": "x", "folder": "D:\\Photos\\" + "A long name of a folder " * 4, "at": 1.7e9, "files": 99, "ticks": ["camera"], "wrote": 98, "right": 1, "stayed": 1, "stopped": True, "cut": False, "broken": "", "spent": 3, "log": True,
       "n": {g: 1 + n % 3 for n, g in enumerate(in_order.GROUPS)}}


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_every_word_of_the_box(page, lang):
    show = "InOrder.ask = {folder: 'D:\\\\Photos\\\\Travel', result: {yes: false}, order: %s}; InOrder.render()"
    page.js(f"language('{lang}')")
    for size in ((860, 700), (1200, 900), (1900, 1000)):
        page.resize(*size)
        for large in ("true", "false"):
            page.js(f"textSize({large})")
            for o in (ORDER, ONE):
                page.js(show % json.dumps(o))
                text = page.js("$('#in-order').innerText")
                assert "undefined" not in text and "ord." not in text and "care." not in text and "{" not in text and fits(page, "#in-order"), text
            page.js(f"InOrder.ask = null; InOrder.past = {json.dumps(END)}; InOrder.render()")
            text = page.js("$('#in-order').innerText")
            assert "undefined" not in text and "ord." not in text and "{" not in text and fits(page, "#in-order"), text
            assert page.js("$$('#in-order details').length") == len(in_order.GROUPS)
            page.js("InOrder.shut()")
    page.js(show % json.dumps(ONE))
    text = page.js("$('#in-order').innerText")
    assert ("The JXL may be" in text.replace("the JXL", "The JXL") and "Put 1 JXL in order" in text and "JXLs" not in text) if lang == "en" else ("Arrumar 1 JXL" in text and "JXLs" not in text), text
    page.js("InOrder.shut()")
