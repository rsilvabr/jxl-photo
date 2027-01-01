"""An event got another name, and the window gives its JXL folders the new one (gui/event_name.py):
what jxl-photo's own command is asked, how long its answer holds, and whole ways with the real
scripts. What the command itself does with the files is in test_b2_renamed_give.py.

    what is asked                          so
    every step, on or off                  in "steps"
    every other line, also of a preset     in "others"; one that can't be read: no offer, and the
      that only the menu runs, of another    page says which
      jxl-photo folder, of a routine that
      was forgotten, one that left its list
    the answer                             holds until the next look or run, another list, a switch,
                                             a press in another window
    a press                                one at a time, under the lock of Sync; what was asked is
                                             built anew, and has to be the same
"""
import ctypes
import json
import os
import shutil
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
import jxl_photo as wizard  # noqa: E402
from gui import convert, engine, event_name, jxl_places, made, others, paths, routine, toolkit, whose  # noqa: E402
from gui.calls import Problem  # noqa: E402
from gui_event_helper import ASIDE, NEW, OLD, STEPS, Library, Window, cut, kept, tone, until, within  # noqa: E402
from test_gui_make import home  # noqa: E402,F401

needs = pytest.mark.skipif(os.name != "nt" or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs Windows and the tools")
COAST, SEA = "2025 Coast", "2025 Coast and sea"


@pytest.fixture(scope="module")
def made_library(tmp_path_factory):
    return Library(tmp_path_factory.mktemp("event"))


@pytest.fixture
def lib(made_library, tmp_path, monkeypatch):
    made_library.reset()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(others, "commands", list)
    yield made_library
    assert not list(made_library.lib.rglob("*.tmp"))


@pytest.fixture
def win(lib, tmp_path):
    w = Window(lib, tmp_path / "data")
    yield w
    w.close()
    assert routine.Lock().take(0), "the lock of Sync is still held"


def all_there(lib):
    """Every picture the library had is still there, somewhere below it."""
    return len(list(lib.lib.rglob("*.jxl")))


# --- whole ways -------------------------------------------------------------------------------------------

@needs
def test_an_event_got_another_name(win, lib):
    lib.rename()
    n = all_there(lib)
    id_, o = win.offer()
    assert (o["a"], o["b"], o["photos"], o["lone"], o["unfinished"], o["off"], o["beside"]) == (OLD, NEW, 6, 0, False, [], [])
    assert [(s["name"], s["kind"], s["jxls"], s["named"]) for s in o["steps"]] == [("MASTERS", "masters", 5, False), ("PACKED", "packed", 1, False), ("COPIES", "copies", 5, False)]
    assert "old" not in o and "new" not in o                 # the page has no path of it to send back
    d = win.press(id_, o["k"])
    assert (d["done"], d["changed"], d["same"], d["lone"], d["aside"]["n"], d["notes"], d["unfinished"], d["finish"]) == (True, True, 6, 0, 0, {"mended": 10}, "", False), d
    assert not any((x / OLD).exists() for x in (lib.m, lib.p, lib.c)) and len(lib.names(lib.m / NEW)) == 5 and all_there(lib) == n
    # It has looked again by itself: nothing is open any more, and nothing new.
    s = win.t.public()
    assert win.e.public()["offers"] == [] and s["quick"]["answer"]["says"] == "none" and s["quick"]["answer"]["lones"] == 0
    assert lib.sync() == 0
    r, = win.runs()
    assert (r["a"], r["b"], r["done"], r["same"], r["from"]) == (OLD, NEW, True, 6, str(lib.kit)) and r["logs"] and os.path.isfile(r["logs"][0])
    assert "open" not in event_name.notes(win.e.kit())
    win.app.call("event", {"do": "seen"})
    assert win.e.public()["did"] is None


@needs
def test_an_edit_long_after_the_press(win, lib):
    """Its master and its copy are made anew, and no other: the copies have the note of the new place, too."""
    lib.rename()
    id_, o = win.offer()
    win.press(id_, o["k"])
    tone(lib.s / NEW / "I_3.tif", 0.8)
    was = {f: f.read_bytes() for d in (lib.m, lib.c) for f in d.rglob("*.jxl")}
    assert lib.sync() == 2 and sorted(f for f in was if f.read_bytes() != was[f]) == sorted([lib.c / NEW / "I_3.jxl", lib.m / NEW / "I_3.jxl"])
    win.look(*STEPS)
    assert all(not x["total"]["err"] and not x["total"]["todo"] for x in win.t.public()["results"].values())


@needs
def test_photos_saved_again_deleted_and_new(win, lib):
    at = lib.rename()
    tone(at / "I_1.tif")
    (at / "I_2.tif").unlink()
    h._tif(at / "I_9.tif", 93, days=0)
    n = all_there(lib)
    id_, o = win.offer(*STEPS)                              # after the complete look, too
    assert o["lone"] == 2 and {s["name"]: s["lone"] for s in o["steps"]} == {"MASTERS": 1, "PACKED": 0, "COPIES": 1}
    d = win.press(id_, o["k"])
    assert (d["done"], d["lone"], d["aside"]["n"], d["aside"]["jxls"], d["not_told"]) == (True, 1, 1, 2, 0), d
    assert lib.aside == ["I_1.jxl", "I_1.jxl"] and all(ASIDE in f for f in d["aside"]["folders"]) and all_there(lib) == n
    r = win.t.public()["results"]                           # the same look ran again
    assert r["MASTERS"]["total"]["todo"] == 2 and lib.sync() == 4
    assert win.app.PLACES["event_aside"].find(win.app, {}) == d["aside"]["folders"][0]


@needs
def test_two_events_one_after_the_other(win, lib):
    lib.rename()
    lib.rename(COAST, SEA)
    x = win.look()
    assert {o["a"]: o["b"] for o in x["offers"]} == {OLD: NEW, COAST: SEA}
    first = next(o for o in x["offers"] if o["a"] == COAST)
    assert win.press(x["id"], first["k"])["done"]
    y = win.e.public()
    assert [o["a"] for o in y["offers"]] == [OLD] and y["id"] != x["id"]
    with pytest.raises(Problem, match="rn.changed"):         # the number of the look before
        win.press(x["id"], y["offers"][0]["k"])
    assert win.press(y["id"], y["offers"][0]["k"])["done"] and win.e.public()["offers"] == [] and lib.sync() == 0
    assert [(r["a"], r["done"]) for r in win.runs()] == [(COAST, True), (OLD, True)]


@needs
def test_one_step_is_off(win, lib):
    lib.rename()
    win.app.call("lines", {"set": [{"name": "PACKED", "keys": None, "on": False}]})
    id_, o = win.offer()
    assert (o["off"], o["menu"]) == (["PACKED"], []) and [s["name"] for s in o["steps"]] == ["MASTERS", "COPIES"]
    assert win.press(id_, o["k"])["done"]
    assert (lib.p / OLD).is_dir() and not (lib.p / NEW).exists() and (lib.m / NEW).is_dir()
    # On again: what is left is said as begun, and finished.
    win.app.call("lines", {"set": [{"name": "PACKED", "keys": None, "on": True}]})
    id_, o = win.offer()
    assert o["unfinished"] and [(s["name"], s["named"]) for s in o["steps"]] == [("MASTERS", True), ("PACKED", False), ("COPIES", True)]
    d = win.press(id_, o["k"])
    assert d["done"] and d["finish"] and (lib.p / NEW).is_dir() and lib.sync() == 0


@needs
def test_copies_that_are_off_are_left_for_good(win, lib):
    """They say nothing of their photo, so no later look finds them: the page says before the yes that they are made anew."""
    lib.rename()
    win.app.call("lines", {"set": [{"name": "COPIES", "keys": None, "on": False}]})
    id_, o = win.offer()
    assert o["off"] == ["COPIES"] and win.press(id_, o["k"])["done"]
    win.app.call("lines", {"set": [{"name": "COPIES", "keys": None, "on": True}]})
    assert win.look()["offers"] == [] and lib.sync() == 5 and len(lib.names(lib.c / OLD)) == 5


@needs
def test_a_jxl_is_open_elsewhere(win, lib):
    lib.rename()
    id_, o = win.offer()
    before = lib.names(lib.lib)
    with open(lib.c / OLD / "I_1.jxl", "rb"):
        d = win.press(id_, o["k"])
    assert (d["done"], d["changed"], d["why"]) == (False, False, "in_use") and d["s"] == "COPIES", d
    assert lib.names(lib.lib) == before
    x = win.e.public()                                      # the question is still there, and the same press does it now
    assert x["id"] == id_ and [y["k"] for y in x["offers"]] == [o["k"]]
    assert win.press(id_, o["k"])["done"] and lib.sync() == 0
    assert [(r["done"], r["why"]) for r in win.runs()] == [(False, "in_use"), (True, "")]


@needs
@pytest.mark.parametrize("at", ["names", "notes"])
def test_a_press_that_was_cut_is_finished(win, lib, at):
    lib.rename()
    n = all_there(lib)
    id_, o = win.offer()
    # Its program ends hard: after the first folder has its name, or before the first note.
    cut(lib.kit, "                done.append((s, a, b))\n" if at == "names" else "            before = notes.pop(\"failed\", 0)\n")
    try:
        d = win.press(id_, o["k"])
    finally:
        cut(lib.kit, "")
    assert (d["done"], d["why"], d["changed"]) == (False, "ended", True) and all_there(lib) == n
    x = win.e.public()                                      # it has looked again
    o, = x["offers"]
    assert o["unfinished"] and bool(o.get("notes")) is (at == "notes") and o["b"] == NEW
    with pytest.raises(Problem, match="rn.changed"):         # "They are other photos" is no answer to that
        win.app.call("event", {"do": "no", "id": x["id"], "k": o["k"]})
    d = win.press(x["id"], o["k"])
    assert d["done"] and d["finish"] and d["notes"].get("mended") == {"names": 10, "notes": 5}[at] and win.e.public()["offers"] == [] and lib.sync() == 0


@needs
def test_two_windows(win, lib):
    lib.rename()
    id_, o = win.offer()
    other = Window(lib, win.data)
    try:
        jd, p = other.offer()
        lock = routine.Lock()
        assert lock.take()                                  # the first one is at it
        with pytest.raises(Problem, match="aside.other_on"):
            other.press(jd, p["k"])
        lock.free()
        assert win.press(id_, o["k"])["done"]
        assert other.e.public()["offers"] == []             # what it asked was answered there
        with pytest.raises(Problem, match="rn.changed"):
            other.press(jd, p["k"])
        assert other.look()["offers"] == [] and lib.sync() == 0
    finally:
        other.close()


@needs
def test_a_press_that_another_window_has_done(win, lib, monkeypatch):
    """Its notes could not be written: the command itself finds that there is nothing to do."""
    lib.rename()
    id_, o = win.offer()
    f = win.e.found
    assert win.press(id_, o["k"])["done"]
    event_name.note(win.e.kit(), lambda e: e.pop("did"))
    win.e.found = {**f, "at": time.time()}
    d = win.press(f["id"], o["k"])
    assert d["done"] and d["already"] and not d["changed"]


@needs
def test_a_routine_made_in_the_window(home):  # noqa: F811
    """The program's own scripts, lists of one line, and a folder below the one that is kept up to date."""
    within(home.own, home.lib)
    a = home.app
    assert home.choose(on=("phone",)) and home.press() is None
    home.run()
    os.rename(home.src / "Harbour", home.src / "Port")
    home.look()

    def rests():
        return not (a.today.busy or a.events.on or a.renamed.busy or any(t and t.is_alive() for t in (a.renamed.thread, a.events.thread)))
    until(lambda: rests() and a.events.public()["offers"], 120)
    x = a.events.public()
    o, = x["offers"]
    assert (o["a"], o["b"], [s["kind"] for s in o["steps"]]) == ("Harbour", "Port", ["masters", "packed", "copies"]), o
    a.call("renamed", {"do": "write", "of": "event", "id": x["id"], "k": o["k"]})
    until(lambda: a.events.did, 120)
    until(lambda: a.today.busy, 30)
    until(rests, 300)
    assert a.events.did["done"] and a.events.public()["offers"] == [] and all(t == (0, 0, t[2], 0) and t[2] for t in home.totals().values()), home.totals()


# --- they are other photos ------------------------------------------------------------------------------------

@needs
def test_they_are_other_photos(win, lib):
    lib.rename()
    lib.rename(COAST, SEA)
    x = win.look()
    k = next(o for o in x["offers"] if o["a"] == OLD)["k"]
    s = win.app.call("event", {"do": "no", "id": x["id"], "k": k})
    assert [o["a"] for o in s["offers"]] == [COAST] and [(n["a"], n["b"]) for n in s["no"]] == [(OLD, NEW)]
    other = Window(lib, win.data)                            # kept, for every window and the next start
    try:
        assert [o["a"] for o in other.look()["offers"]] == [COAST]
        back = other.app.call("event", {"do": "ask", "old": s["no"][0]["old"].upper(), "new": s["no"][0]["new"]})
        assert back["no"] == [] and {o["a"] for o in back["offers"]} == {OLD, COAST}
    finally:
        other.close()
    win.e.watched()
    assert {o["a"] for o in win.e.public()["offers"]} == {OLD, COAST}


# --- every other line -----------------------------------------------------------------------------------------------

def asked(win):
    a = event_name.ask_of(win.t)
    return a, {(os.path.basename(s["source"]), os.path.basename(s["output"]), s["kind"], s["on"]) for s in a["steps"]}, {(event_name.norm(o["source"]), event_name.norm(o["output"]) if o["output"] else "") for o in a["others"]}


@needs
def test_every_line_is_named(win, lib, tmp_path):
    """A list of events, a preset that only the menu runs, a JPEG made of the masters, one photo; and what the window remembers."""
    n = event_name.norm
    x = tmp_path / "x"
    for d in ("list/E1", "list/E2", "menu", "gone", "cut", "left", "late"):
        (x / d).mkdir(parents=True)
    h.write_list(lib.kit / "l.csv", [(x / "list" / "E1", "", 7, "tiff2jxl", "TIFF16", "16B_JXL"), (x / "list" / "E2", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    menu = kept("tiff", "jxl_tiff_encoder", x / "menu", x / "menu_out")
    menu["last_advanced_options"] = {**menu["last_advanced_options"], "move_originals": True}
    lib.presets(LIST=h.masters(lib.kit / "l.csv"), MENU=menu, IN_PLACE=kept("jxl", "jxl_recompress", lib.m, lib.m, last_output_mode="0", last_mode_config={}, last_distance=1.0), JPEGS={**kept("jxl", "", lib.m, x / "jpegs"), "last_dest_format": "jpeg", "last_quality": 90})
    made.change(str(lib.kit), lambda e: (e["past"].append({"task": "archive_tiff", "source": str(x / "gone"), "output": str(lib.m)}), e["past"].append({"task": "archive_tiff", "source": str(x / "not there"), "output": str(lib.m)}),
                                         e["past"].append({"task": "archive_tiff", "source": str(lib.s), "output": str(lib.m)}),
                                         e["half"].update(h1={"name": "H", "source": str(x / "cut"), "at": 1.0, "new": [], "parts": [{"preset": "H", "sum": "", "list": "", "task": "archive_tiff", "source": str(x / "cut"), "output": str(lib.p), "recipe": {}}]})))
    jxl_places.add(jxl_places.of_line(["tiff"], "MASTERS", str(x / "left"), str(lib.m), 2, 1.0, 2.0) + jxl_places.of_line(["tiff"], "", str(x / "late"), str(lib.m), 2, 1.0, 2.0) + jxl_places.of_line(["tiff"], "MASTERS", str(lib.s / OLD), str(lib.m / OLD), 2, 1.0, 2.0))
    win.t.read()
    a, steps, others_ = asked(win)
    assert a["unknown"] is None
    assert steps == {("Travel", "M", "masters", True), ("Travel", "P", "packed", True), ("M", "C", "copies", True), ("menu", "menu_out", "masters", False)}
    assert others_ == {(n(str(x / "list" / "E1")), n(str(x / "list" / "E1"))), (n(str(x / "list" / "E2")), n(str(x / "list" / "E2"))), (n(str(lib.m)), n(str(x / "jpegs"))), (n(str(lib.m)), ""),
                       (n(str(x / "gone")), n(str(lib.m))), (n(str(x / "cut")), n(str(lib.p))), (n(str(x / "left")), n(str(lib.m)))}
    # (not: a source that is not there any more, the very line of a step, one that goes the same way, and what Convert has made once)
    assert a["blame"][n(str(x / "list" / "E1"))] == ["LIST"] and a["beside"][n(str(lib.m))] == ["JPEGS"]
    lib.rename()
    assert win.look()["not"][0]["why"] == "other_line"       # the routine that was forgotten put its JXLs there, too


@needs
def test_the_presets_of_another_folder(win, lib, tmp_path):
    """The window knows a second jxl-photo folder by its own notes: its lines count, and when they can't be read there is no offer."""
    kit = h.make_kit(tmp_path / "second")
    (tmp_path / "theirs").mkdir()
    h.save(kit, {"X": kept("tiff", "jxl_tiff_encoder", tmp_path / "theirs", lib.m), "SAME": kept("tiff", "jxl_tiff_encoder", lib.s, lib.m)})
    made.change(str(kit), list)
    n = event_name.norm
    assert asked(win)[2] == {(n(str(tmp_path / "theirs")), n(str(lib.m)))}
    (kit / toolkit.CONFIG).write_text("{", "utf-8")
    assert asked(win)[0]["unknown"] == {"key": "ev.unknown.kit", "what": str(kit).lower()}
    shutil.rmtree(kit)
    assert asked(win)[2] == set()


@needs
def test_a_line_that_cannot_be_read_is_no_offer(win, lib):
    lib.presets(LIST=h.masters(lib.kit / "nowhere.csv"))
    win.t.read()
    x = win.look()
    assert x["offers"] == x["not"] == x["rest"] == []       # no event has a new name: then nobody needs to hear of it
    lib.rename()
    x = win.look()
    r, = x["not"]
    assert x["offers"] == [] and (r["key"], r["what"], r["a"], r["b"]) == ("ev.unknown.list", "LIST", OLD, NEW)
    # Also when it becomes so between the look and the press.
    lib.presets()
    win.t.read()
    id_, o = win.offer()
    before = lib.names(lib.lib)
    paths.data_dir().joinpath("routines.json").write_text("{", "utf-8")
    with pytest.raises(Problem, match="ev.unknown.notes"):
        win.press(id_, o["k"])
    assert lib.names(lib.lib) == before and not win.app.renamed.holds


@needs
def test_a_list_that_names_the_event(win, lib):
    """Beside a folder with all events a list has a line for this one: it does not follow the event."""
    lib.rename()
    h.write_list(lib.kit / "one.csv", [(lib.s / OLD, lib.m / OLD, 2, "tiff2jxl", "", "")])
    lib.presets(ONE={**h.masters(lib.kit / "one.csv"), "last_mode_config": {"keep_folders": True}})
    win.t.read()
    x = win.look()
    r, = x["not"]
    assert x["offers"] == [] and (r["why"], r["names"], r["a"], r["b"]) == ("other_line", ["ONE"], OLD, NEW)


@needs
def test_a_preset_changed_since_the_look(win, lib):
    lib.rename()
    id_, o = win.offer()
    before = lib.names(lib.lib)
    lib.presets(COPIES=kept("jxl", "jxl_recompress", lib.m, lib.lib / "C2", last_distance=1.0))
    with pytest.raises(Problem, match="rn.changed"):
        win.press(id_, o["k"])
    assert lib.names(lib.lib) == before and win.e.public()["offers"] == []


# --- how long an answer holds -----------------------------------------------------------------------------------------

@needs
def test_it_never_holds_up_a_look_and_goes_with_it(win, lib, monkeypatch):
    lib.rename()
    real, slow, began = engine.event_cmd, threading.Event(), []

    def cmd(folder, do):
        began.append(do)
        return real(folder, do) if slow.is_set() else [paths.python_exe(), "-c", "import time; time.sleep(60)"]
    monkeypatch.setattr(engine, "event_cmd", cmd)
    win.app.call("quick", {})
    until(lambda: began and win.e.child)
    assert not win.t.quick.on and win.e.public()["on"] and routine.Lock().take(0)       # the look is over, and nobody holds anything
    first = win.e.child
    slow.set()
    t0 = time.monotonic()
    win.app.call("quick", {})                                # another look: the first question is thrown away
    until(lambda: first.p.poll() is not None)
    assert time.monotonic() - t0 < 5 and win.e.found is None
    win.rest()
    assert len(win.e.public()["offers"]) == 1 and win.e.public()["id"] == 1


@needs
def test_a_run_ends_it_and_a_switch_asks_anew(win, lib):
    lib.rename()
    id_, o = win.offer()
    assert o["off"] == []
    win.app.call("lines", {"set": [{"name": "PACKED", "keys": None, "on": False}]})
    win.rest()
    x = win.e.public()
    assert x["id"] != id_ and x["offers"][0]["off"] == ["PACKED"]
    win.t.touched["MASTERS"] = time.time()                   # a run went through, of this window or another
    assert win.e.public()["offers"] == []
    win.e.recheck()
    assert not win.e.on
    win.t.anew()
    assert win.e.found is None


@needs
def test_a_folder_that_was_never_renamed_says_nothing(win, lib):
    x = win.look()
    assert not x["offers"] and not x["not"] and not x["rest"]


@needs
@pytest.mark.parametrize("renamed_too", [False, True])
def test_it_never_waits_for_sync_with_its_own_lock_held(win, lib, renamed_too):
    """Sync holds its lock when it comes to say that a look or a run begins: the other way round both would wait for ever."""
    bad, real = [], win.e._mark
    win.e._mark = lambda: (bad.append(1) if win.e.lock._is_owned() else None, real())[1]
    if renamed_too:
        lib.rename()
    x = win.look()
    if renamed_too:
        win.app.call("event", {"do": "no", "id": x["id"], "k": x["offers"][0]["k"]})
        s = win.app.call("event", {"do": "ask", "old": win.e.public()["no"][0]["old"], "new": win.e.public()["no"][0]["new"]})
        assert win.press(s["id"], s["offers"][0]["k"])["done"]
    win.app.call("event", {"do": "look"})
    win.e.watched()
    win.rest()
    assert not bad


@needs
def test_a_look_that_failed_and_one_that_was_stopped(win, lib, monkeypatch):
    lib.rename()
    win.offer()
    # Stopped, or refused: what was asked before is asked again, or a run would begin without a word of it.
    lock = routine.Lock()
    assert lock.take()
    assert len(win.look()["offers"]) == 1 and win.t.quick.error["key"] == "today.other_on"
    with pytest.raises(engine.Refused):
        win.t.run({"MASTERS": "x"})
    assert len(win.e.public()["offers"]) == 1
    lock.free()
    # The command itself did not answer: said quietly, and the look of Sync is as good as ever.
    monkeypatch.setattr(engine, "event_cmd", lambda *a: [paths.python_exe(), "-c", "import sys; sys.exit(3)"])
    x = win.look()
    assert x["offers"] == [] and [r["key"] for r in x["rest"]] == ["ev.unknown.broken"] and win.t.quick.error is None and win.t.quick.answer


@needs
def test_another_line_since_the_look(win, lib, tmp_path):
    """Not in a preset, so nothing here looks otherwise: the press finds it, and it is asked anew."""
    lib.rename()
    id_, o = win.offer()
    (tmp_path / "s2").mkdir()
    made.change(str(lib.kit), lambda e: e["past"].append({"task": "archive_tiff", "source": str(tmp_path / "s2"), "output": str(lib.m)}))
    before = lib.names(lib.lib)
    with pytest.raises(Problem, match="rn.changed"):
        win.press(id_, o["k"])
    assert lib.names(lib.lib) == before and win.e.public()["offers"] == [] and "open" not in event_name.notes(win.e.kit())
    win.e.watched()
    win.rest()
    x = win.e.public()
    assert x["offers"] == [] and x["not"][0]["why"] == "other_line" and x["not"][0]["names"] == [] and x["not"][0]["c"] == str(tmp_path / "s2")


def test_an_older_jxl_photo_is_not_asked(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    kit = h.make_kit(tmp_path / "kit")
    assert toolkit.names_events(str(kit)) and engine.event_cmd(str(kit), "look") == [paths.python_exe(), str(kit / "jxl_photo.py"), "renamed", "--json", "--do", "look"]
    for do in ("back", "give --x", "", None):
        with pytest.raises(engine.Refused):
            engine.event_cmd(str(kit), do)
    for gate in (engine.check, engine.check_preset, engine.check_aside, engine.check_renamed):
        with pytest.raises(engine.Refused):
            gate(engine.event_cmd(str(kit), "give"))
    f = kit / "jxl_photo.py"
    f.write_bytes(f.read_bytes().replace(b"def _renamed_main(", b"def _was_main("))
    assert not toolkit.names_events(str(kit))
    with pytest.raises(engine.Refused):
        engine.event_cmd(str(kit), "look")


# --- a press, and nobody else -----------------------------------------------------------------------------------------

SLEEP = "import time; time.sleep(1.5)"


@needs
def test_nothing_else_beside_it_and_stop_before_the_names(win, lib):
    lib.rename()
    id_, o = win.offer()
    before = lib.names(lib.lib)
    cut(lib.kit, "            hit = next((p for p in photos if self._made_of(s, jxl, p)), None)\n".replace("            ", "                ", 1), SLEEP)
    try:
        win.app.call("renamed", {"do": "write", "of": "event", "id": id_, "k": o["k"]})
        until(lambda: win.app.renamed.job and win.app.renamed.job.phase == "compare")
        assert win.app.working and win.app.renamed.holds and not routine.Lock().take(0) and "open" in event_name.notes(win.e.kit())
        for name, b in (("run", {}), ("aside", {"do": "look", "of": []}), ("look", {"names": ["MASTERS"]}), ("renamed", {"do": "write", "of": "event", "id": id_, "k": o["k"]}), ("quick", {}), ("routine", {"steps": {}})):
            with pytest.raises(Problem, match="rn.on_event"):
                win.app.call(name, b)
        win.app.clients.append(types.SimpleNamespace(put=lambda ev: None))
        assert not win.app.may_close()
        win.app.clients.clear()
        win.app.call("renamed", {"do": "stop"})
        win.rest()
    finally:
        cut(lib.kit, "")
    d = win.e.public()["did"]
    assert (d["done"], d["why"], d["changed"], d["stopped"]) == (False, "stopped", False, True) and lib.names(lib.lib) == before
    assert win.press(id_, o["k"])["done"]                   # the question stood all the time


@needs
@pytest.mark.parametrize("how", ["stop", "close"])
def test_stop_or_close_after_the_names(win, lib, how):
    """All folders have the name then; the notes that are left are offered."""
    lib.rename()
    id_, o = win.offer()
    cut(lib.kit, "            before = notes.pop(\"failed\", 0)\n", SLEEP)
    try:
        win.app.call("renamed", {"do": "write", "of": "event", "id": id_, "k": o["k"]})
        until(lambda: (lib.c / NEW).is_dir() and not (lib.c / OLD).exists())
        if how == "close":
            win.app.renamed.close()
            assert not win.app.renamed.busy and routine.Lock().take(0)
            win.app.renamed.closed = False
        else:
            win.app.call("renamed", {"do": "stop"})
        win.rest()
    finally:
        cut(lib.kit, "")
    d = win.e.public()["did"]
    assert d["done"] and d["unfinished"] and not (lib.m / OLD).exists() and not (lib.p / OLD).exists(), d
    x = win.look()
    o, = x["offers"]
    assert o["notes"] and o["b"] == NEW and win.press(x["id"], o["k"])["done"] and lib.sync() == 0


@needs
def test_a_window_that_went_away_is_in_history_once(win, lib):
    kit = win.e.kit()
    event_name.note(kit, lambda e: e.update(open={"old": "D:\\a", "new": "D:\\b", "a": "a", "b": "b", "at": 5.0, "run": "999999-1-dead"}))
    win.e.cut()
    win.e.cut()
    r, = win.runs()
    assert (r["why"], r["done"], r["a"], r["b"], r["at"]) == ("cut", False, "a", "b", 5.0) and "open" not in event_name.notes(kit)
    event_name.note(kit, lambda e: e.update(open={"old": "D:\\a", "new": "D:\\b", "a": "a", "b": "b", "at": 5.0, "run": jxl_places.new_run()}))
    win.e.cut()                                             # one that is at work now is none
    assert len(win.runs()) == 1


@needs
def test_its_notes_cannot_be_written(win, lib, monkeypatch):
    lib.rename()
    id_, o = win.offer()
    before = lib.names(lib.lib)
    monkeypatch.setattr(paths, "update_json", lambda *a, **k: {})
    with pytest.raises(Problem, match="rn.no_notes"):
        win.press(id_, o["k"])
    with pytest.raises(Problem, match="rn.no_notes"):
        win.app.call("event", {"do": "no", "id": id_, "k": o["k"]})
    assert lib.names(lib.lib) == before and not win.app.renamed.holds


@needs
def test_what_the_press_alone_knows(win, lib):
    """Another photo came under the name: the look has not seen it, the press refuses, and it is not offered once more."""
    at = lib.rename()
    id_, o = win.offer()
    h._tif(at / "I_2.tif", 77)
    before = lib.names(lib.lib)
    d = win.press(id_, o["k"])
    assert (d["done"], d["changed"], d["why"], os.path.basename(d["path"])) == (False, False, "other_photo", "I_2.tif") and lib.names(lib.lib) == before
    assert win.e.public()["offers"] == []
    # The way on that the page names: that JXL into a folder of one's own.
    (lib.home / "mine").mkdir(exist_ok=True)
    for n, d in enumerate((lib.m, lib.c)):
        shutil.move(d / OLD / "I_2.jxl", lib.home / "mine" / f"{n}.jxl")
    id_, o = win.offer()
    assert win.press(id_, o["k"])["done"] and len(list((lib.home / "mine").iterdir())) == 2
    shutil.rmtree(lib.home / "mine")
    assert lib.sync() == 2 and lib.aside == []


# --- words, and what is kept ---------------------------------------------------------------------------------------------

def test_every_reason_of_the_command_has_words():
    w = json.loads((ROOT / "gui" / "web" / "strings" / "event.json").read_text("utf-8"))
    assert event_name.WHY == set(wizard.RENAMED_WHY) and not set(event_name.WAY) & set(event_name.QUIET)
    assert not [k for k in (*event_name.WHY - {"stopped", "other_line"}, "ended", "failed", "other_line.own", "other_line.reads", "other_line.other", "away0", "shared0") if f"ev.why.{k}" not in w]
    assert not [k for k in event_name.PART if f"ev.at.{k}" not in w] and not [k for k in ("masters", "packed", "copies") if f"ev.k.{k}" not in w]
    keys = set(__import__("re").findall(r'"(ev\.unknown\.\w+)"', (ROOT / "gui" / "event_name.py").read_text("utf-8")))
    assert keys and keys <= set(w)
    for k, v in w.items():                                  # and none says that something is gone for good, or blames anybody
        assert not __import__("re").search(r"\b(lost|perdid[oa]s?|fault|culpa|wrong name)\b", v["en"] + " " + v["pt"], __import__("re").I), k


@pytest.mark.parametrize("raw", ["", "{", "[]", '{"folders": 3}', '{"folders": {"k": {"no": [3, {"old": "a"}], "open": {"new": 1}, "did": "x", "rate": -1}}}'])
def test_a_file_somebody_broke(tmp_path, monkeypatch, raw):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    paths.events_file().write_text(raw, "utf-8")
    assert event_name.notes("k") == {"no": []}
    event_name.note("k", lambda e: e["no"].append({"old": "D:\\a", "new": "D:\\b", "at": 1.0}))
    assert len(event_name.notes("k")["no"]) == 1


def test_a_source_that_is_not_there(tmp_path, monkeypatch):
    assert not event_name._gone(str(tmp_path)) and event_name._gone(str(tmp_path / "x"))
    kind = {}
    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(kernel32=types.SimpleNamespace(GetDriveTypeW=lambda d: kind["n"])))
    kind["n"] = 1
    assert event_name._gone("Q:\\x")                        # no such letter now
    kind["n"] = 4
    assert not event_name._gone("Q:\\x") and not event_name._gone("\\\\nas\\x")       # a drive of the network is not asked


def test_two_lines_that_go_the_same_way():
    same = event_name._same_way
    assert same(("d:\\s", "d:\\m"), ("d:\\s", "d:\\m")) and same(("d:\\s\\a", "d:\\m\\a"), ("d:\\s", "d:\\m")) and same(("d:\\s", "d:\\m"), ("d:\\s\\a", "d:\\m\\a")) and same(("d:\\", "e:\\m"), ("d:\\a", "e:\\m\\a"))
    assert not same(("d:\\s\\a", "d:\\m\\b"), ("d:\\s", "d:\\m")) and not same(("d:\\s2", "d:\\m"), ("d:\\s", "d:\\m")) and not same(("d:\\s", ""), ("d:\\s", "d:\\m")) and not same(("d:\\sa", "d:\\ma"), ("d:\\s", "d:\\m"))


def test_what_was_read_below_a_folder_is_forgotten(monkeypatch):
    monkeypatch.setattr(whose, "_proven", {("C:\\m\\a\\x.jxl", 1, 2, ()): "other", ("says", "C:\\m\\a\\x.jxl", 1, 2, "t", 3): "other", ("C:\\m\\ab\\y.jxl", 1, 2, ()): "mine"})
    monkeypatch.setattr(convert, "_asked", {("C:\\M\\a\\x.jxl", (1, 2)): 1, ("C:\\t\\a.tif", (3, 4), "C:\\m\\a", (), "C"): 2, ("C:\\m\\ab\\y.jxl", (1, 2)): 3})
    convert.forget([], ["c:\\M\\A"])
    assert list(whose._proven) == [("C:\\m\\ab\\y.jxl", 1, 2, ())] and list(convert._asked.values()) == [3]
