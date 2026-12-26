"""The lines of the folder lists (gui/lines.py, today.py, web/lines.js): the
state table, a test per row, on the stand-in for the wizard; whose result is
whose when the list changes; and what the page makes of it. No line may ever
look done because its step is over."""
import contextlib
import ctypes
import itertools
import json
import os
import random
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import lines, parts, paths, progress, reveal, routine, server, shell, today  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_routine import app, allow, go, look, play, until  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
GOOD, NONE = ["ok", 6, 0, 40, 0, 0], ["ok", 0, 0, 5, 0, 0]
TICKED = ("made", "none")                            # the only two the page may show as done, but for "empty" and "idle"


@pytest.fixture
def lib(app, play, monkeypatch):                     # noqa: F811
    """Folders for MASTERS and SRGB, really there; SRGB reads what MASTERS makes."""
    read = today.Today.read

    def chained(t, folder=None):
        read(t, folder)
        for p in t.presets:
            for r in p["rows"] if p["name"] == "SRGB" else ():
                r["from"] = "MASTERSx"
    monkeypatch.setattr(today.Today, "read", chained)

    def use(*names, presets=("MASTERS", "SRGB")):
        out = []
        for n in names:
            (play.lib / n).mkdir(exist_ok=True)
            out.append(str(play.lib / n))
        for p in presets:
            play.src[p] = out
        app.today.read()
        return out
    return use


def told(a, name="MASTERS", which="was"):
    p = next(p for p in a.today.public()["presets"] if p["name"] == name)
    return [x[which] for x in p["lines"]]


def words(a, name="MASTERS", which="was"):
    return [x["s"] for x in told(a, name, which)]


# --- one row of the toolkit's summary ------------------------------------------------------------

TABLE = [                                            # (the row, the state after a look, after a run, more of it)
    (["ok", 40, 4, 100, 0, 0], "todo", "made", {"todo": 40, "over": 4}),
    (["ok", 0, 0, 100, 0, 0], "none", "none", {"same": 100}),
    (["ok", 0, 0, 0, 0, 0], "empty", "empty", {}),
    (["ok", 44, 0, 5, 0, 1], "look", "look", {"todo": 44, "need": 1}),
    (["ok", 44, 0, 5, 2, 2], "look", "look", {"need": 2}),
    (["failed", 44, 0, 5, 0, 1], "look", "look", {"need": 1}),
    (["failed", 0, 0, 0, 0, 0], "look", "look", {}),                      # it failed: never "empty"
    (["source not found"], "gone", "gone", {}),
    (["rejected"], "word", "word", {"w": "rejected"}),
    (["aborted", 3, 0, 0, 0, 9], "word", "word", {"w": "aborted", "todo": 3}),
    (["killed"], "word", "word", {"w": "killed"}),
    (["failed"], "word", "word", {"w": "failed"}),
    (["cancelled"], "word", "word", {"w": "cancelled"}),
    (["ok"], "unknown", "unknown", {}),
]


@pytest.mark.parametrize("row,dry,ran,more", TABLE, ids=[" ".join(map(str, r[0])) for r in TABLE])
def test_the_table_row_by_row(app, play, lib, row, dry, ran, more):                    # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE, row], "src": src, "exit": 0 if row[0] == "ok" else 1})
    look(app, ["MASTERS"])
    first, x = told(app)
    assert first["s"] == "none" and x["s"] == dry and more.items() <= x.items() and not x["ran"] and x["at"] == app.today.results["MASTERS"]["at"]
    r = app.today.public()["presets"][0]
    if r["counted"] and not r["uncounted"]:
        go(app, ["MASTERS"])
        assert words(app, which="now") == words(app) == ["none", ran] and more.items() <= told(app)[1].items() and told(app)[1]["ran"]


def test_a_photo_that_is_only_named_is_a_look_too(app, play, lib):                      # noqa: F811
    src = lib("2024", "2025")
    for kind, state in (("pixels", "look"), ("metadata_left_out", "todo"), ("policy", "todo")):
        play.play(MASTERS={"rows": [NONE, GOOD], "src": src, "items": [[kind, "E:\\x\\a.tif", "why"]] * 2, "item_row": 2})
        look(app, ["MASTERS"])
        assert words(app) == ["none", state]
    play.play(MASTERS={"rows": [GOOD, GOOD], "src": src, "items": [["pixels", "E:\\x\\a.tif", "why"]] * 2, "item_row": 2})
    look(app, ["MASTERS"])
    assert told(app)[1]["need"] == 1                                                    # one photo, named twice


# --- what is known of a line before and after ------------------------------------------------------

def test_never_new_and_changed(app, play, lib):                                          # noqa: F811
    src = lib("2024", "2025")
    assert told(app) == [{"s": "never", "fresh": False}] * 2
    play.play(MASTERS={"rows": [GOOD, NONE], "src": src})
    look(app, ["MASTERS"])
    assert words(app) == ["todo", "none"]
    src = lib("2023", "2024", "2025")                                                    # a line more, before the others
    assert told(app)[0] == {"s": "never", "fresh": True} and words(app)[1:] == ["todo", "none"]
    play.presets["MASTERS"]["d"] = 0.5
    play.save()
    app.today.read()
    assert words(app) == ["never", "changed", "changed"] and told(app)[1]["at"] > 0
    play.presets["MASTERS"]["d"] = 0.1
    play.save()
    app.today.read()
    assert words(app)[1:] == ["todo", "none"]                                            # as it was: the count holds
    play.why["MASTERS"] = ["today.why.deletes"]
    app.today.read()
    assert words(app) == ["menu"] * 3


def test_the_settings_of_one_line_are_its_own(app, play, lib, monkeypatch):              # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, GOOD], "src": src})
    look(app, ["MASTERS"])
    p = app.today.by_name("MASTERS")
    app.today.presets = [{**q, "rows": [q["rows"][0], {**q["rows"][1], "size": "long:2048"}]} if q is p else q for q in app.today.presets]
    assert words(app) == ["todo", "changed"]


def test_seen_before_the_last_run(app, play, lib):                                       # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, NONE], "src": src}, SRGB={"rows": [NONE, NONE], "src": src})
    look(app)
    assert words(app, "SRGB") == ["none", "none"] and [x.get("after") for x in told(app, "SRGB")] == ["MASTERS", None]
    time.sleep(0.05)
    go(app, ["MASTERS"])
    assert words(app) == ["made", "none"] and words(app, "SRGB") == ["stale", "stale"]    # nobody knows what is new in it
    go(app, ["SRGB"])
    assert words(app, "SRGB") == ["none", "none"] and not told(app, "SRGB")[0].get("after")


def test_a_look_without_an_answer(app, play, lib):                                       # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, NONE], "src": src})
    look(app, ["MASTERS"])
    for bad in ({"rows": [], "exit": 2}, {"rows": [], "exit": 1}, {"rows": [], "exit": 0, "say": [f"[1/2] 7 | {src[0]} → x"]}):
        play.play(MASTERS=bad)
        look(app, ["MASTERS"])
        assert set(words(app)) <= {"unknown", "stopped"}, bad                             # an older count says nothing about today
    play.play(MASTERS={"rows": [GOOD, ["killed"]], "src": src, "exit": 1})
    look(app, ["MASTERS"])
    assert words(app) == ["todo", "word"]                                                # one of the two did answer


def test_a_drive_that_is_away(app, play, lib):                                           # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, NONE], "src": src})
    look(app, ["MASTERS"])
    app.today.around = {**app.today.around, "disks": {d: "" for d in app.today.around["disks"]}}
    assert told(app) == [{"s": "gone"}] * 2


def test_exported_again_is_not_said_when_the_recipe_changed(app, play, lib):             # noqa: F811
    src = lib("2024")
    play.play(MASTERS={"rows": [["ok", 9, 4, 5, 0, 0]], "src": src})
    look(app, ["MASTERS"])
    assert not told(app)[0].get("recipe")
    play.presets["MASTERS"]["d"] = 0.5
    play.save()
    look(app, ["MASTERS"])
    assert told(app)[0]["recipe"]
    look(app, ["MASTERS"])                                                               # looked at twice: the reason is still the same
    assert told(app)[0]["recipe"]
    go(app, ["MASTERS"])
    look(app, ["MASTERS"])
    assert not told(app)[0].get("recipe")


@pytest.mark.parametrize("rows,after", [([], ["todo", "none", "none"]), ([["ok", 1, 0, 1, 0, 0], ["cancelled"], ["not started"]], ["todo", "none", "none"])])
def test_a_look_that_was_stopped_takes_nothing_away(app, play, lib, rows, after):         # noqa: F811
    src = lib("2024", "2025", "2026")
    play.play(MASTERS={"rows": [GOOD, NONE, NONE], "src": src})
    look(app, ["MASTERS"])
    old = told(app)
    play.play(MASTERS={"rows": rows, "src": src, "wait": 60, "say": [f"[1/3] 7 | {src[0]} → x", f"[2/3] 7 | {src[1]} → x"]})
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: play.listening and words(app, which="now")[1] == "check")
    app.today.stop()
    until(lambda: not app.today.busy)
    assert words(app) == after and told(app)[2] == old[2] and told(app)[0]["todo"] == (1 if rows else 6)


def test_the_users_program_found_nothing(app, play, lib):                                # noqa: F811
    lib("a", "b", presets=["JPEG"])
    play.play(first=10)
    look(app, ["JPEG"])
    assert words(app, "JPEG") == ["idle", "idle"]
    play.play(first=1)
    look(app, ["JPEG"])
    assert words(app, "JPEG") == ["unknown", "unknown"]


# --- while it works ------------------------------------------------------------------------------------

LOG = "  10:00:00 | INFO | "


def test_every_state_of_a_run_that_is_stopped(app, play, lib):                           # noqa: F811
    src = lib("2023", "2024", "2025", "2026")
    play.play(MASTERS={"rows": [GOOD, ["ok", 45, 0, 5, 0, 0], GOOD, GOOD], "src": src}, SRGB={"rows": [NONE] * 4, "src": src})
    look(app)
    say = [f"[1/4] 7 | {src[0]} → x", LOG + "Files found: 6", *(LOG + f"[{i}/6] OK | {i}" for i in range(1, 7)),
           f"[2/4] 7 | {src[1]} → x", LOG + "Files found: 50", *(LOG + f"[{i}/45] OK | {i}" for i in range(1, 33))]
    play.play(MASTERS={"say": say, "wait": 60, "src": src, "rows": [GOOD, ["interrupted", 32, 0, 0, 0, 0], ["not started"], ["not started"]]})
    go(app, wait=False)
    until(lambda: play.listening and told(app, which="now")[1].get("a") == 32)
    now = told(app, which="now")
    assert now[0] == {"s": "through", "a": 6, "need": 0}                                 # gone through; the result comes at the end
    assert now[1] == {"s": "work", "kind": "made", "a": 32, "n": 45} and now[2:] == [{"s": "wait"}] * 2
    assert words(app, "SRGB", "now") == ["wait"] * 4 and words(app, "OTHER") == ["never"] and "now" not in app.today.public()["presets"][-1]["lines"][0]
    app.today.stop()
    until(lambda: app.today.public()["routine"]["stopping"])
    if app.today.busy and app.today.look.state != "done":
        assert set(words(app, which="now")[2:]) <= {"later", "notbegun"}
    until(lambda: not app.today.busy)
    now = told(app, which="now")
    assert now[0]["s"] == "made" and (now[1]["s"], now[1]["a"], now[1]["n"]) == ("stopped", 32, 45) and [x["s"] for x in now[2:]] == ["notbegun"] * 2
    assert words(app, "SRGB", "now") == ["notbegun"] * 4
    # And put away: what each line is known by, with its time. The run never came to the last two: their count holds.
    assert words(app) == ["made", "stopped", "todo", "todo"] and told(app)[2]["at"] < told(app)[0]["at"]
    assert words(app, "SRGB") == ["stale"] * 4


def test_the_check_of_a_folder(app, play, lib):                                          # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE] * 2, "src": src, "wait": 2, "say": [f"[1/2] Mode 7 | {src[0]} → x", LOG + "Files found: 3837", LOG + "  Provenance markers: 800/3837 read (12s, ~1 min left)"]})
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: told(app, which="now")[0].get("a") == 800)
    assert told(app, which="now") == [{"s": "check", "a": 800, "n": 3837}, {"s": "wait"}]
    until(lambda: not app.today.busy)


def test_a_missing_folder_is_never_done(app, play, lib, monkeypatch):                     # noqa: F811
    """Planted: the step is over, and with it all its lines."""
    src = lib("2024", "2025", "2026")
    play.play(MASTERS={"rows": [NONE] * 3, "src": src})
    look(app, ["MASTERS"])
    say = [f"[1/3] 7 | {src[0]} → x", f"✗ Source not found: {src[0]} — this entry is skipped, the others run.", f"[2/3] 7 | {src[1]} → x",
           "✗ Entry REJECTED by jxl_tiff_encoder.py: --mode 7 needs a folder. This entry never started", f"[3/3] 7 | {src[2]} → x"]
    play.play(MASTERS={"rows": [["source not found"], ["rejected"], GOOD], "src": src, "exit": 1, "say": say, "wait": 1.5})
    go(app, ["MASTERS"], wait=False)
    until(lambda: words(app, which="now")[2] == "check")
    assert words(app, which="now")[:2] == ["gone", "word"]                                 # said at once, not only at the end
    until(lambda: not app.today.busy)
    for which in ("now", "was"):
        x = told(app, which=which)
        assert [y["s"] for y in x] == ["gone", "word", "made"] and x[1]["w"] == "rejected" and "needs a folder" in x[1]["why"]
    assert not {"gone", "word", "lost", "unknown", "through"} & set(TICKED)


@pytest.mark.parametrize("end,first,second", [
    ({"rows": [], "exit": 1}, "through", "stopped"), ({"rows": [], "exit": 0}, "through", "stopped"),                  # it ended by itself: no summary
    ({"rows": [], "exit": 0, "last": "Manifest complete: 2 entries"}, "unknown", "unknown")])                          # its log could not be written
def test_an_end_without_a_summary_is_no_result(app, play, lib, end, first, second):       # noqa: F811
    src = lib("2024", "2025", "2026")
    play.play(MASTERS={"rows": [NONE] * 3, "src": src})
    look(app, ["MASTERS"])
    say = [f"[1/3] 7 | {src[0]} → x", LOG + "[1/2] OK | a", LOG + "[2/2] OK | b", f"[2/3] 7 | {src[1]} → x", LOG + "[1/9] OK | a"]
    play.play(MASTERS={**end, "say": say + ([end["last"]] if "last" in end else [])})
    go(app, ["MASTERS"])
    now = told(app, which="now")
    assert now[0]["s"] == "unknown" and now[1]["s"] == second and not set(words(app)[:2]) & {"made", "none", "todo", "empty"}
    assert now[2]["s"] == ("unknown" if "last" in end else "notbegun")
    if second == "stopped":
        assert (now[1]["a"], now[1]["n"]) == (1, 9)


def stopped_in_the_first(app, play, src):                                                 # noqa: F811
    n = play.listening
    play.play(MASTERS={"rows": [["interrupted", 1, 0, 0, 0, 0]] + [["not started"]] * (len(src) - 1), "src": src, "wait": 60, "say": [f"[1/{len(src)}] 7 | {src[0]} → x", LOG + "[1/6] OK | a"]})
    go(app, ["MASTERS"], wait=False)
    until(lambda: play.listening > n and words(app, which="now")[0] == "work")
    app.today.stop()
    until(lambda: not app.today.busy)


def test_a_run_cut_dead_and_then_one_that_was_stopped(app, play, lib):                      # noqa: F811
    """What the dead one did in the second folder nobody knows; that the next one did not come to it changes nothing."""
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE, NONE], "src": src})
    look(app, ["MASTERS"])
    app.today.touch("MASTERS", time.time())                                                # all that a run leaves whose window dies
    assert words(app) == ["stale", "stale"]
    for _ in range(2):
        stopped_in_the_first(app, play, src)
        assert words(app) == ["stopped", "stale"]
    play.play(MASTERS={"rows": [NONE, NONE], "src": src})
    look(app, ["MASTERS"])
    stopped_in_the_first(app, play, src)
    assert words(app) == ["stopped", "none"] and "upto" in app.today.lines["MASTERS"][app.today._facts()["MASTERS"]["keys"][1]]      # seen, and never touched since


def test_another_window_ran_meanwhile(app, play, lib):                                      # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE, NONE], "src": src})
    look(app, ["MASTERS"])
    b = again(play)
    try:
        play.play(MASTERS={"rows": [GOOD, ["ok", 3, 0, 1, 0, 2]], "src": src})
        go(b, ["MASTERS"])
        assert words(b) == ["made", "look"]
        play.play(MASTERS={"rows": [NONE, NONE], "src": src})
        stopped_in_the_first(app, play, src)                                               # at once, before this window has looked around
        assert words(app) == ["stopped", "look"] and told(app)[1]["need"] == 2
        c = again(play)
        assert words(c) == ["stopped", "look"]
        c.close()
        play.play(MASTERS={"rows": [GOOD, GOOD], "src": src})
        go(app, ["MASTERS"])
        assert words(b) == ["made", "look"]
        b.today._look_around()                                                             # as every five seconds
        assert words(b) == ["made", "made"] and b.today.public()["results"]["MASTERS"]["total"]["todo"] == 12          # its card too
    finally:
        b.close()


@contextlib.contextmanager
def held(file):
    """Another program has it and lets nobody in."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(str(file), 0x80000000, 0, None, 3, 0, None)
    assert h and h != ctypes.c_void_p(-1).value
    try:
        yield
    finally:
        k.CloseHandle(ctypes.c_void_p(h))


def test_what_could_not_be_written_is_not_forgotten(app, play, lib, monkeypatch):            # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE, NONE], "src": src})
    look(app, ["MASTERS"])
    b = again(play)
    try:
        with monkeypatch.context() as m:                                                     # a full disk
            m.setattr(paths, "update_json", lambda file, change: {})
            play.play(MASTERS={"rows": [GOOD, ["ok", 3, 0, 1, 0, 2]], "src": src})
            go(app, ["MASTERS"])
        look(b, ["OTHER"])                                                                   # and room again: another window writes
        app.today._look_around()
        assert words(app) == ["made", "look"] and app.today.public()["results"]["MASTERS"]["say"] == "look" and "OTHER" in app.today.results
        with monkeypatch.context() as m:
            m.setattr(paths, "update_json", lambda file, change: {})
            play.play(MASTERS={"rows": [], "exit": 2})
            look(app, ["MASTERS"])
        look(b, ["OTHER"])
        assert go(app, ["MASTERS"])["over"] == {"key": "over.uncounted", "step": "MASTERS"}    # never from the older count
        play.play(MASTERS={"rows": [NONE, GOOD], "src": src})
        look(b, ["MASTERS"])
        app.today._look_around()
        assert words(app) == ["none", "todo"] and not app.today.uncounted("MASTERS")          # what is newer counts, whoever knows it
    finally:
        b.close()


def test_a_file_held_for_an_instant_drops_nothing(app, play, lib):                            # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE, GOOD], "src": src})
    look(app, ["MASTERS"])
    b, f = again(play), paths.data_dir() / "counts.json"
    try:
        look(b, ["OTHER"])
        with held(f):
            app.today._look_around()
            assert words(app) == ["none", "todo"] and "MASTERS" in app.today.counts and "OTHER" not in app.today.counts
            look(app, ["JPEG"])                                                               # what it learns now can't be written
        assert set(app.today.counts) == {"MASTERS", "JPEG"}
        app.today._look_around()                                                              # and is read again as soon as it can be
        assert set(app.today.counts) == {"MASTERS", "JPEG", "OTHER"} and words(app) == ["none", "todo"]
        kept = next(iter(json.loads(f.read_text("utf-8")).values()))
        assert set(kept["counts"]) == {"MASTERS", "OTHER"}
    finally:
        b.close()
    with held(f):                                                                             # held while a window opens
        c = again(play)
        assert not c.today.counts
    c.today._look_around()
    assert set(c.today.counts) == {"MASTERS", "OTHER"}
    c.close()


def test_a_file_that_cant_be_read_is_not_an_empty_one(tmp_path, monkeypatch):
    """Held while it is read, free again when it is written: what is in it must stay."""
    f = tmp_path / "x.json"
    paths.update_json(f, lambda d: {"old": 1})
    real = Path.read_text

    def no(p, *a, **k):
        if p == f:
            raise PermissionError(13, "held")
        return real(p, *a, **k)
    monkeypatch.setattr(Path, "read_text", no)
    assert paths.update_json(f, lambda d: d.update(new=2)) == {}
    monkeypatch.undo()
    assert paths.read_json(f) == {"old": 1} and paths.update_json(f, lambda d: d.update(new=2)) == {"old": 1, "new": 2}
    f.write_text("{ broken", "utf-8")
    assert paths.update_json(f, lambda d: d.update(new=2)) == {"new": 2}                      # one that is broken begins anew, as before


def test_a_drive_that_is_away_is_no_change_of_settings(app, play, lib):                       # noqa: F811
    src = lib("2024", "2025")
    play.src["MASTERS"] = src = [src[0], "Q:\\2025"]
    app.today.read()
    play.play(MASTERS={"rows": [["ok", 3, 0, 1, 0, 2], ["source not found"]], "src": src, "exit": 1})
    look(app, ["MASTERS"])
    assert words(app, which="now") == ["look", "gone"]
    go(app, ["MASTERS"])
    assert words(app, which="now") == words(app) == ["look", "gone"]
    app.today.around = {**app.today.around, "disks": {d: "" for d in app.today.around["disks"]}}          # and the other one goes too
    assert words(app, which="now") == ["look", "gone"] and words(app) == ["gone", "gone"]


def test_a_line_that_does_not_say_whether_it_ran(app, play, lib):                             # noqa: F811
    src = lib("2024")
    play.play(MASTERS={"rows": [["killed"]], "src": src, "exit": 1}, SRGB={"rows": [NONE], "src": src})
    look(app, ["MASTERS", "SRGB"])
    f = paths.data_dir() / "counts.json"
    d = json.loads(f.read_text("utf-8"))
    for x in next(iter(d.values()))["lines"].values():
        for y in x.values():
            y.pop("ran", None)
    f.write_text(json.dumps(d), "utf-8")
    b = again(play)
    assert words(b, "SRGB") == ["none"] and told(b, "SRGB")[0]["after"] == "MASTERS"
    b.close()


FEEDERS = [                                          # what is known of the folder in MASTERS, and whether its copies wait for it: (after a look at both, after a run of SRGB that came later)
    (GOOD, True, True), (["ok", 44, 0, 5, 0, 1], True, True), (["ok", 0, 0, 5, 0, 1], True, True), (NONE, False, False), (["ok", 0, 0, 0, 0, 0], False, False),
    (["killed"], True, False), (["rejected"], True, False), (["ok"], True, False), (["source not found"], False, False)]


@pytest.mark.parametrize("row,looked,ran", FEEDERS, ids=[" ".join(map(str, f[0])) for f in FEEDERS])
def test_the_copies_wait_for_the_folder_they_are_made_of(app, play, lib, row, looked, ran):     # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [row, NONE], "src": src, "exit": 0 if row[0] == "ok" else 1}, SRGB={"rows": [NONE, NONE], "src": src})
    look(app, ["MASTERS", "SRGB"])
    assert [x.get("after") for x in told(app, "SRGB")] == ["MASTERS" if looked else None, None]
    go(app, ["SRGB"])
    assert [x.get("after") for x in told(app, "SRGB")] == ["MASTERS" if ran else None, None]


def test_copies_that_were_made_wait_for_new_photos(app, play, lib):                          # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, ["ok", 5, 0, 1, 0, 1]], "src": src}, SRGB={"rows": [GOOD, GOOD], "src": src})
    look(app, ["MASTERS", "SRGB"])
    go(app, ["MASTERS", "SRGB"])
    assert words(app, "SRGB") == ["made", "made"] and not any(x.get("after") for x in told(app, "SRGB"))              # one failed before it; this one is through
    play.play(MASTERS={"rows": [GOOD, NONE], "src": src})
    look(app, ["MASTERS"])
    assert [(x["s"], x.get("after")) for x in told(app, "SRGB")] == [("made", "MASTERS"), ("made", None)]


def test_the_settings_changed_before_the_end_is_put_away(app, play, lib):                    # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, GOOD], "src": src})
    look(app, ["MASTERS"])
    go(app, ["MASTERS"])
    app.today.presets = [{**p, "rows": [p["rows"][0], {**p["rows"][1], "size": "long:2048"}]} if p["name"] == "MASTERS" else p for p in app.today.presets]
    assert words(app, which="now") == words(app) == ["made", "changed"]


def test_a_table_nobody_knows_ticks_no_line(app, play, lib):                                 # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, NONE], "src": src})
    look(app, ["MASTERS"])
    play.play(MASTERS={"rows": [GOOD, ["source not found"]], "src": src, "head": "  #  mode folder   OK  kept  ovw  skip corrupt  err"})
    go(app, ["MASTERS"])
    assert words(app, which="now") == words(app) == ["unknown", "gone"]


# --- whose result is it --------------------------------------------------------------------------------

def test_the_list_changed_under_the_run(app, play, lib):                                  # noqa: F811
    """Planted: results given by their number. The wizard reads the list after the window did."""
    a, b, c = lib("2024", "2025", "2026")
    play.play(MASTERS={"rows": [NONE] * 3, "src": [a, b, c]})
    look(app, ["MASTERS"])
    turned = {"src": [c, a, b], "rows": [["source not found"], ["ok", 7, 0, 1, 0, 0], NONE], "exit": 1,
              "say": [f"[1/3] 7 | {c} → x", f"[2/3] 7 | {a} → x", LOG + "[1/7] OK | x"], "wait": 1.5}
    play.play(MASTERS=turned)
    go(app, ["MASTERS"], wait=False)
    until(lambda: words(app, which="now")[0] == "work")
    assert words(app, which="now") == ["work", "wait", "through"] and app.today.public()["routine"]["now"]["folder"] == a
    until(lambda: not app.today.busy)
    assert words(app, which="now") == words(app) == ["made", "none", "gone"] and told(app)[0]["todo"] == 7
    lib("2026", "2025", "2024")                                                           # and turned once more
    assert words(app) == ["gone", "none", "made"]


def test_a_line_more_and_a_line_less_under_the_run(app, play, lib):                        # noqa: F811
    a, b = lib("2024", "2025")
    play.play(MASTERS={"rows": [NONE] * 2, "src": [a, b]})
    look(app, ["MASTERS"])
    new = str(play.lib / "2023")
    play.play(MASTERS={"src": [new, a], "rows": [["ok", 9, 0, 0, 0, 0], NONE], "say": [f"[1/2] 7 | {new} → x", LOG + "[1/9] OK | x"], "wait": 1.5})
    go(app, ["MASTERS"], wait=False)
    until(lambda: play.listening)
    until(lambda: words(app, which="now") == ["lost", "lost"])                             # nine photos of a folder nobody here knows
    assert app.today.public()["routine"]["now"]["folder"] == ""
    until(lambda: not app.today.busy)
    assert words(app, which="now") == words(app) == ["none", "lost"]                       # 2025 was not in it
    lib("2023", "2024", "2025")
    assert words(app) == ["never", "none", "lost"] and told(app)[0]["fresh"]


ROWS = [{"src": s, "dst": d, "mode": 2, "marker": "_EXPORT", "from": "", "to": ""} for s, d in (("E:\\a", "E:\\x"), ("E:\\a", "E:\\y"), ("E:\\b\\", "E:\\x"))]


def test_whose_result_two_lines_of_one_folder():
    said = lambda *src: [{"n": i, "src": s, "todo": i} for i, s in enumerate(src, 1)]
    got = lambda x: {n: y["todo"] for n, y in lines.pair(x, ROWS).items()}
    assert got(said("E:\\A", "E:\\a", "e:\\b")) == {1: 1, 2: 2, 3: 3}
    assert got(said("E:\\b", "E:\\a", "E:\\a")) == {3: 1}                                  # another order: which of the two is which?
    assert got(said("E:\\a", "E:\\b")) == {3: 2} and got(said("E:\\c")) == {}
    assert got([{"n": 1, "todo": 5}, {"n": 2, "todo": 6}, {"n": 3, "todo": 7}]) == {1: 5, 2: 6, 3: 7}      # no names at all
    assert got([{"n": 1, "todo": 5}]) == {} and lines.pair(["x", {"n": "1"}, {}], ROWS) == {}
    assert len(set(lines.keys(ROWS + ROWS))) == 6 and lines.keys(ROWS)[0] == lines.keys([{**ROWS[0], "src": "e:/A/", "size": "long:9", "sharpen": "print"}])[0]


def test_which_line_the_wizard_has_begun():
    rows = [{"src": f"D:\\2024\\{e}\\01_Z7B\\_EXPORT\\JPG_only"} for e in ("240101_first event", "240202_second event")] + [{"src": "D:\\2024"}]
    cut = lambda p: p[:18] + "..." + p[-17:]                                               # as jxl_photo.py shortens them
    for i, r in enumerate(rows, 1):
        for text in (f"{r['src']} → E:\\x", f"{r['src']} -> E:\\x", f"{cut(r['src'])} → " if i < 3 else "D:\\2024 → "):
            assert lines.find(rows, i, 3, text) == i, text
            assert lines.find(rows, 1, 9, text) == i                                       # another list, but a folder that is known
    assert lines.find(rows, 3, 3, rows[0]["src"]) == 1 and lines.find(rows, 1, 3, "D:\\2023 → x") == 0
    alike = [{"src": f"D:\\2024\\240101_a long {n}\\_EXPORT\\JPG_only"} for n in "ab"]
    assert lines.find(alike, 2, 2, cut(alike[1]["src"])) == 2 and lines.find(alike, 2, 3, cut(alike[1]["src"])) == 0       # both would fit


def test_the_folder_the_script_names_has_the_last_word(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    rows = [{"src": f"D:\\2024\\240101_a long {n}\\_EXPORT\\JPG_only", "dst": "", "mode": 2} for n in "ab"]
    s = routine.Step(str(tmp_path), {"name": "A", "rows": rows, "list": {}}, lambda s: 0, False)
    for broken in (["Input: D:\\2024\\240101_a long b\\_EXPORT", "\\JPG_only"], ["Input: D:\\2024\\240101_a", "long", "b\\_EXPORT\\JPG_only"], ["Input:", "D:\\2024\\240101_a long b\\_EXPORT\\JPG_only"], ["Input: D:/2024/240101_a long b/_EXPORT/JPG_only"]):
        s._news("[1/2] 2 | D:\\2024\\240101_a...\\_EXPORT\\JPG_only → ")
        assert s.line == 1
        for n, x in enumerate(broken):
            s._news(x if n else LOG + x)
        s._news(LOG + "Files found: 3")
        assert s.line == 2 and [x["s"] for x in s.lines().values()][1] == "check", broken
    s.stop_.close()


def test_a_folder_inside_another_is_not_that_one(tmp_path, monkeypatch):
    """The list got ...\\JPG_only between the two readings; the window knows ...\\JPG_only\\AdobeRGB only."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    e = "D:\\2024\\240101_event\\_EXPORT\\JPG_only"
    s = routine.Step(str(tmp_path), {"name": "A", "rows": [{"src": e + "\\AdobeRGB", "dst": "", "mode": 2}, {"src": "D:\\2025", "dst": "", "mode": 2}], "list": {}}, lambda s: 0, False)
    for x in ("[1/3] 2 | D:\\2024\\240101_e...\\_EXPORT\\JPG_only → ", LOG + "Input: " + e, LOG + "Files found: 2", LOG + "[1/2] OK | a"):
        s._news(x)
    assert s.line == 0 and [x["s"] for x in s.lines().values()] == ["lost", "lost"]
    for x in ("[2/3] 2 | " + e + "\\AdobeRGB → ", LOG + "Input: " + e + "\\AdobeRGB", LOG + "Files found: 2"):
        s._news(x)
    assert s.line == 1
    s.stop_.close()

def test_the_feeding_lines_are_those_of_the_bar():
    g = random.Random(4)
    names = ["E:\\a", "E:\\a\\b", "E:\\a\\b\\c", "E:\\ab", "E:\\a\\b\\x.jxl", "F:\\"]
    row = lambda: g.choice([{"src": g.choice(names), "dst": g.choice(names), "mode": 2, "from": "", "to": ""},
                            {"src": g.choice(names), "dst": "", "mode": 7, "from": g.choice("PQ"), "to": g.choice("PQ")}])
    for _ in range(300):
        before, rows = [row() for _ in range(6)], [row() for _ in range(6)]
        want = {i: {j for j, q in enumerate(before) if lines.feeds_into(q, r) is not False} for i, r in enumerate(rows)}
        assert {i: set(v) for i, v in lines.feeds(before, rows).items()} == {i: v for i, v in want.items() if v}


# --- kept --------------------------------------------------------------------------------------------------

def again(play):                                                                          # noqa: F811
    b = server.App(shell.NoShell())
    until(lambda: b.today.presets)
    return b


def test_the_lines_are_there_the_next_time(app, play, lib):                                # noqa: F811
    src = lib("2024", "2025")
    play.play(MASTERS={"rows": [GOOD, ["source not found"]], "src": src, "exit": 1})
    look(app, ["MASTERS"])
    was = told(app)
    b = again(play)
    assert told(b) == was
    b.close()
    f = paths.data_dir() / "counts.json"                                                  # from a version that kept no lines
    d = json.loads(f.read_text("utf-8"))
    kept = [x.pop("lines") for x in d.values()]
    f.write_text(json.dumps(d), "utf-8")
    b = again(play)
    assert kept and told(b) == was
    b.close()
    for bad in ("x", [], {"MASTERS": 3}, {"MASTERS": {"k": 1, "l": {"s": "made"}, "m": {"s": "nonsense", "at": 1}}}, {"MASTERS": {k: {**v, "upto": "x"} for k, v in kept[0]["MASTERS"].items()}},
                {"MASTERS": {k: {**v, "todo": None} for k, v in kept[0]["MASTERS"].items()}}):
        f.write_text(json.dumps({k: {**v, "lines": bad} for k, v in d.items()}), "utf-8")
        b = again(play)
        assert set(words(b)) <= {"todo", "gone", "never"}, bad
        b.close()


def test_which_cards_are_open_is_remembered(app, play):                                    # noqa: F811
    app.call("settings", {"open": ["MASTERS", "MASTERS", 3, "", "x" * 300, "SRGB"]})
    b = again(play)
    assert b.settings["open"] == ["MASTERS", "SRGB"]
    b.close()
    for bad in ("MASTERS", None, {"a": 1}):
        app.call("settings", {"open": bad})
    assert app.settings["open"] == ["MASTERS", "SRGB"]


def test_only_a_folder_of_the_lists_is_opened(app, play, lib, monkeypatch):                # noqa: F811
    src, opened = lib("2024", "a,b [c]"), []
    monkeypatch.setattr(reveal.subprocess, "Popen", lambda c, **k: opened.append(c))
    key = [x["key"] for x in app.today.public()["presets"][0]["lines"]]
    for k in key:
        app.call("reveal", {"what": "line", "name": "MASTERS", "key": k})
    assert [c if isinstance(c, str) else c[-1] for c in opened] == [f'explorer.exe "{s}"' for s in src]
    for bad in ({"name": "MASTERS", "key": "c:\\windows|"}, {"name": "NO", "key": key[0]}, {}, {"name": "MASTERS", "key": str(play.lib)}):
        with pytest.raises(server.Problem):
            app.call("reveal", {"what": "line", **bad})
    assert len(opened) == 2


def test_two_steps_that_begin_in_one_second_have_a_folder_each(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path))
    monkeypatch.setattr(routine.time, "strftime", lambda *a: "20261223_120000")
    p = {"name": "A b", "rows": [{"src": "E:\\x", "dst": "", "mode": 7}], "list": None}
    s = [routine.Step(str(tmp_path), p, lambda s: 0) for _ in range(5)]
    assert len({x.dir for x in s}) == 5 and all(x.dir.is_dir() and x.dir.name.endswith("_A_b") for x in s)
    for x in s:
        x.stop_.close()


# --- the page ------------------------------------------------------------------------------------------------

EVENTS = ["240310_梅まつりの朝と公園の散歩道_Plum blossoms [FINAL]", "240518_港の夜景_Harbour fireworks and the long way home", "250302_古い町並み_Old town", "250811_海辺の夕焼けと灯台_Lighthouse at sunset"]
YEARS = [{"src": f"D:\\{y}", "dst": "", "mode": 7, "marker": "_EXPORT", "from": "TIFF16", "to": "16B_JXL", "size": "", "sharpen": "", "icc": ""} for y in (2024, 2025, 2026, 2027)]
JPEGS = [{"src": f"D:\\20{e[:2]}\\{e}\\{c}\\_EXPORT\\JPG_only", "dst": f"D:\\20{e[:2]}\\{e}\\{c}\\_EXPORT\\JXL_jpeg", "mode": 2, "marker": "_EXPORT", "from": "", "to": "", "size": "", "sharpen": "", "icc": ""}
         for e in EVENTS for c in ("01_CamA", "02_CamB")] + [{**YEARS[0], "src": f"D:\\2025\\{EVENTS[2]}\\03\\_EXPORT\\JPG_only\\AdobeRGB", "dst": f"D:\\2025\\{EVENTS[2]}\\03\\_EXPORT\\JXL_jpeg", "mode": 2, "from": "", "to": ""}]
PHONE = [{**r, "from": "sRGB", "to": "JXL_mobile", "size": "long:3072" if i != 1 else "long:2048", "sharpen": "screen", "icc": "sRGB"} for i, r in enumerate(YEARS)]
FIVE = {"MASTERS": YEARS, "JPEG": JPEGS, "SRGB": [{**r, "from": "16B_JXL", "to": "sRGB", "icc": "sRGB"} for r in YEARS], "MOBILE": PHONE, "JPEG_MOBILE": [{**r, "size": "long:3072"} for r in JPEGS]}
AT = 1_800_000_000


def public(presets=None, now=None, i=0, busy=True, was=None, made=(), dry=False, word="", at=AT, here=("made", 32, 45), done=()):
    """What the server says of Sync. presets: {name: rows}; now: {name: [states]} in a run at its step i."""
    presets = presets or FIVE
    names, live = list(presets), now is not None
    steps = [{"name": n, "first": "jpeg_sem_tiff.py" if n.startswith("JPEG") else None, "last": None, "state": "good" if k < i or word else "waiting",
              "result": {"state": "ok", "say": "good", "total": {"todo": 3, "over": 0, "same": 9, "corrupt": 0, "err": 0}, "spent": 9, "said": [], "left_out": []} if k < i or word else None} for k, n in enumerate(names)]
    bar = {"kind": "photos", "a": 1240, "n": 3500, "sure": True, "x": 0.35, "made": 1240, "here": here, "check": False, "row": 2, "rows": len(presets[names[i]]), "rate": 42.3, "left": 4800, "scope": "step",
           "steady": True, "name": names[i]}
    l = {"name": names[i], "state": "running", "dry": dry, "row": 2, "rows": len(presets[names[i]]), "folder": presets[names[i]][min(1, len(presets[names[i]]) - 1)]["src"], "found": 9, "step": None, "photo": [32, 45], "errors": 0, "need": 0, "spent": 9}
    r = {"bar": bar, "dry": dry, "whole": True, "done": bool(word), "i": i, "phase": "running", "stopping": False, "killed": False, "at": at, "spent": 600, "word": word, "now": None if word else l, "over": None,
         "covers": ["2024"], "gaps": [], "others": [], "steps": steps} if live else None
    keys = {n: lines.keys(rows) for n, rows in presets.items()}
    ps = [{"name": n, "why": [], "asks": "", "rows": rows, "after": ["MASTERS"] if n == "SRGB" else ["SRGB"] if n == "MOBILE" else ["JPEG"] if n == "JPEG_MOBILE" else [], "of": n, "counted": at, "changes": [], "again": False,
           "uncounted": False, "pace": None, "first": "jpeg_sem_tiff.py" if n.startswith("JPEG") else "", "list": {"name": n + ".csv", "at": at, "by": "", "path": ""} if len(rows) > 1 else None, "said": "", "origin": "jxl" if "MOB" in n or n == "SRGB" else "tiff",
           "dest": "jxl", "how": "", "distance": 0.7, "tag": False, "guard": False, "swaps": {"n": 0, "of": 0, "seen": False},
           "lines": [{"n": k + 1, "key": keys[n][k], "was": ((was or {}).get(n) or [{"s": "none", "same": 9, "at": at, "ran": True}] * 9999)[k], **({"now": ((now.get(n) or [{"s": "wait"}] * 9999)[k])} if live else {})}
                     for k in range(len(rows))]} for n, rows in presets.items()]
    return {"folder": "E:\\kit", "version": "9", "problem": "", "reading": False, "error": "", "busy": live and not word, "presets": ps, "results": {}, "look": l if live and not word else None,
            "waiting": names[i + 1:] if live and not word else [], "steps": names, "steps_problem": None, "gaps": [], "programs": [], "routine": r, "other": None, "cut": None}


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1440, 1100)) as s:
        s.js("App.state.settings.hinted = true; go('today'); window.wasToday = Today.s")
        yield s
        s.js("Today.set(wasToday)")
        assert not [x for x in s.log if "409" not in x and "400" not in x], s.log


def show(s, lang="en", opened=(), left=False, **k):
    s.js("App.lang = '%s'; App.state.settings.open = %s; Lines.left = %s; Lines.shut = {at: 0, names: new Set()}; Go.seen = 0; Today.set(%s)" % (lang, json.dumps(list(opened)), json.dumps(left), json.dumps(public(**k))))


def rows_of(s, name):
    return s.js("$$('[data-card=%s] .ln > li').map(li => [$('.nm', li).textContent, $('.df', li).textContent, [...$('.st', li).childNodes].map(x => x.textContent).filter(Boolean).join(' '), !!$('.tick', li)])" % name)


STATES = {                                                                                # every word of lines.py, as the page says it
    "never": ({"s": "never"}, "Not looked at yet Look", "Ainda não vista Ver"),
    "new": ({"s": "never", "fresh": True}, "New in the list, not looked at yet Look", "Nova na lista, ainda não vista Ver"),
    "changed": ({"s": "changed", "at": AT}, "Changed since it was looked at Look", "Mudou depois de vista Ver"),
    "stale": ({"s": "stale", "at": AT}, "Looked at before the last run Look", "Vista antes da última rodada Ver"),
    "unknown": ({"s": "unknown", "at": AT}, "Ended without a result Look", "Terminou sem resultado Ver"),
    "lost": ({"s": "lost", "at": AT}, "The list changed meanwhile: result not known Look", "A lista mudou no meio: resultado desconhecido Ver"),
    "todo": ({"s": "todo", "todo": 40, "over": 4, "at": AT}, "36 new, 4 exported again", "36 novas, 4 exportadas de novo"),
    "not told apart": ({"s": "todo", "todo": 40, "over": 0, "at": AT}, "40 to make", "40 para fazer"),
    "one": ({"s": "todo", "todo": 2, "over": 1, "at": AT}, "1 new, 1 exported again", "1 nova, 1 exportada de novo"),
    "recipe": ({"s": "todo", "todo": 4, "over": 4, "recipe": True, "at": AT}, "4 to make again", "4 para refazer"),
    "more": ({"s": "todo", "todo": 4, "over": 0, "after": "SRGB", "at": AT}, "4 to make, perhaps more after SRGB", "4 para fazer, talvez mais depois de SRGB"),
    "none": ({"s": "none", "at": AT}, "Nothing new", "Nada novo"),
    "after": ({"s": "none", "after": "SRGB", "at": AT}, "Counted after SRGB", "Conta depois de SRGB"),
    "empty": ({"s": "empty", "at": AT}, "Empty so far", "Vazia ainda"),
    "made": ({"s": "made", "ran": True, "todo": 45, "over": 4, "at": AT}, "✓45 made, 4 of them again", "✓45 feitas, 4 delas de novo"),
    "remade": ({"s": "made", "ran": True, "todo": 1, "over": 1, "at": AT}, "✓1 made again", "✓1 feita de novo"),
    "remade all": ({"s": "made", "ran": True, "todo": 7, "over": 7, "at": AT}, "✓7 made again", "✓7 feitas de novo"),
    "made after": ({"s": "made", "ran": True, "todo": 6, "over": 0, "after": "MASTERS", "at": AT}, "6 made, perhaps more after MASTERS", "6 feitas, talvez mais depois de MASTERS"),
    "stopped need": ({"s": "stopped", "ran": True, "a": 3, "n": 6, "need": 1, "at": AT}, "Stopped at 3 of 6, 1 needs a look", "Parada em 3 de 6, 1 precisa de um olhar"),
    "aborted need": ({"s": "word", "w": "aborted", "todo": 3, "over": 0, "need": 2, "at": AT}, "Stopped by a safety check, 3 made, 2 need a look Look", "Parada por uma verificação de segurança, 3 feitas, 2 precisam de um olhar Ver"),
    "ran none": ({"s": "none", "ran": True, "at": AT}, "✓Nothing new", "✓Nada novo"),
    "look": ({"s": "look", "ran": True, "todo": 44, "over": 0, "need": 1, "at": AT}, "44 made, 1 needs a look", "44 feitas, 1 precisa de um olhar"),
    "look dry": ({"s": "look", "todo": 3, "over": 0, "need": 2, "at": AT}, "3 to make, 2 need a look", "3 para fazer, 2 precisam de um olhar"),
    "look none": ({"s": "look", "ran": True, "todo": 0, "over": 0, "need": 0, "at": AT}, "Something needs a look", "Algo precisa de um olhar"),
    "gone": ({"s": "gone", "at": AT}, "Folder not found Look", "Pasta não encontrada Ver"),
    "gone after": ({"s": "gone", "after": "JPEG", "at": AT}, "Counted after JPEG", "Conta depois de JPEG"),
    "refused": ({"s": "word", "w": "rejected", "at": AT}, "Refused Look", "Recusada Ver"),
    "aborted": ({"s": "word", "w": "aborted", "todo": 3, "at": AT}, "Stopped by a safety check, 3 made Look", "Parada por uma verificação de segurança, 3 feitas Ver"),
    "stopped": ({"s": "stopped", "ran": True, "a": 32, "n": 45, "at": AT}, "Stopped at 32 of 45", "Parada em 32 de 45"),
    "stopped0": ({"s": "stopped", "ran": True, "at": AT}, "Stopped in the middle", "Parada no meio"),
    "idle": ({"s": "idle", "at": AT}, "No photo for this step", "Nenhuma foto para esta etapa"),
    "off": ({"s": "off"}, "Off", "Desligada"),
    "menu": ({"s": "menu"}, "Only from JXL Photo's own menu", "Só no menu do JXL Photo"),
}
LIVE = {
    "wait": ({"s": "wait"}, "Waiting its turn", "Esperando a vez"), "later": ({"s": "later"}, "Left for the next run", "Fica para a próxima vez"),
    "notbegun": ({"s": "notbegun"}, "Did not start", "Não começou"), "check": ({"s": "check"}, "Checking", "Conferindo"),
    "check n": ({"s": "check", "a": 800, "n": 3837}, "Checking 800 of 3,837", "Conferindo 800 de 3.837"), "work": ({"s": "work", "kind": "made", "a": 32, "n": 45}, "32 of 45", "32 de 45"),
    "passed": ({"s": "work", "kind": "passed", "a": 1500, "n": 3000}, "1,500 of 3,000 gone through", "1.500 de 3.000 percorridas"),
    "through": ({"s": "through", "a": 38, "need": 0}, "Gone through: 38 photos", "Percorrida: 38 fotos"), "through 1": ({"s": "through", "a": 38, "need": 1}, "Gone through: 38 photos, 1 needs a look", "Percorrida: 38 fotos, 1 precisa de um olhar"),
    "through 0": ({"s": "through", "a": 0, "need": 0}, "Gone through", "Percorrida"), "gone": ({"s": "gone"}, "Folder not found", "Pasta não encontrada"), "lost": ({"s": "lost"}, "The list changed meanwhile: result not known", "A lista mudou no meio: resultado desconhecido"),
}


def test_every_state_has_its_words():
    said = {s["s"] for s, _, _ in [*STATES.values(), *LIVE.values()]}
    named = set(re.findall(r"^    ([a-z, ]+?)(?:  .*)?$", lines.__doc__.split("belong to it}:")[1].split("Where nothing")[0], re.M))
    assert said == {w for n in named for w in n.split(", ")} and set(lines.LAST) < said


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_what_the_page_says_of_each(page, lang):
    n = 1 + (lang == "pt")
    for table, live in ((STATES, False), (LIVE, True)):
        presets = {"MASTERS": [{**YEARS[0], "src": f"D:\\{k}"} for k in range(len(table))]}
        states = {"MASTERS": [v[0] for v in table.values()]}
        show(page, lang, opened=["MASTERS"], presets=presets, **({"now": states} if live else {"was": states}))
        got = rows_of(page, "MASTERS")
        for (name, v), (_, _, text, tick) in zip(table.items(), got):
            want, when = v[n], page.js(f"when({AT})") if v[0].get("at") else ""
            assert text == f"{want.lstrip('✓')} {when}".strip() and tick == want.startswith("✓"), name
        assert len(got) == len(table) and "undefined" not in str(got)
        assert page.js("$$('[data-card] .ln > li').every(li => $('.st', li).title)")


@pytest.mark.parametrize("size,scale", [((1440, 1100), 1), ((1000, 640), 1), ((960, 540), 2), ((1440, 900), "large")])
def test_no_line_moves_or_grows(page, size, scale):
    page.resize(*size)
    page.js("document.documentElement.style.setProperty('--t', %s)" % (2 if scale == "large" else 1))
    try:
        seen, cut = {"en": set(), "pt": set()}, []
        for lang, table in itertools.product(("en", "pt"), (STATES, LIVE)):
            for name, (state, *_) in table.items():
                show(page, lang, now={"MASTERS": [state] * 4, "JPEG": [state] * 9}, i=1)
                seen[lang].add(str(page.js("(() => { const top = $('#td-cards').getBoundingClientRect().top; return $$('#td-cards li, #td-cards .pcard').map(e => { const r = e.getBoundingClientRect(); return [Math.round((r.top - top) * 2) / 2, Math.round(r.height * 2) / 2]; }); })()")))
                cut += page.js("$$('#td-cards li').filter(li => li.scrollWidth > li.clientWidth + 1 || $('.st', li).getBoundingClientRect().right > $('.ico', li).getBoundingClientRect().left + 1).map(li => li.textContent)")
        assert [len(v) for v in seen.values()] == [1, 1] and not cut, (cut[:3], seen)
    finally:
        page.js("document.documentElement.style.removeProperty('--t')")
        page.resize(1440, 1100)


def test_what_all_lines_share_stands_once(page):
    show(page, "pt", opened=list(FIVE))
    r = rows_of(page, "MOBILE")
    assert [x[:2] for x in r] == [["2024", "3072 px"], ["2025", "2048 px"], ["2026", "3072 px"], ["2027", "3072 px"]]
    assert page.js("$('[data-card=MOBILE] .common').textContent") == "Em D:\\  ·  nitidez para tela" and page.js("$('[data-card=MOBILE] .what').textContent") == "Cópias em JXL, sRGB, distância 0,7"
    assert [x[1] for x in rows_of(page, "MASTERS")] == [""] * 4 and page.js("$('[data-card=MASTERS] .way').textContent") == "TIFF16 → 16B_JXL"
    j = rows_of(page, "JPEG")
    assert j[0][:2] == [f"2024\\{EVENTS[0]}\\01_CamA", "JPG_only → JXL_jpeg"] and j[8][:2] == [f"2025\\{EVENTS[2]}\\03", "JPG_only\\AdobeRGB → JXL_jpeg"] and len({x[0] for x in j}) == 9
    assert "lista escrita pelo jpeg_sem_tiff.py" in page.js("$('[data-card=JPEG] .common').textContent")
    # A long name keeps its beginning, and the folder of the camera behind it.
    page.resize(1000, 640)
    box = page.js("(() => { const s = $$('[data-card=JPEG] .ln li:nth-child(4) .nm span'), w = s.map(e => [e.scrollWidth > e.clientWidth, getComputedStyle(e).textOverflow, e.clientWidth]); return [s.map(e => e.textContent), w]; })()")
    page.resize(1440, 1100)
    assert box[0] == ["2024", "\\" + EVENTS[1], "\\02_CamB"] and [w[0] for w in box[1]] == [False, True, False] and box[1][1][2] > 80
    two = {"A": [{**YEARS[0], "src": "D:\\2024"}, {**YEARS[0], "src": "E:\\2024"}, {**YEARS[0], "src": "\\\\nas\\photos\\2024"}]}
    show(page, opened=["A"], presets=two)
    assert [x[0] for x in rows_of(page, "A")] == ["D:\\2024", "E:\\2024", "\\\\nas\\photos\\2024"]


def test_a_card_opens_and_stays_so(page):
    show(page)
    shut = page.js("[$$('.ln').length, $('[data-open=MASTERS]').textContent, $('[data-open=MASTERS]').getAttribute('aria-expanded')]")
    assert shut == [0, "4 folders", "false"]
    page.js("window.kept = null; window.realPost ??= post; post = async (p, b) => { if (p === 'settings') { kept = b; return {}; } return realPost(p, b); }")
    try:
        page.click("[data-open=MASTERS]")
        assert page.js("kept") == {"open": ["MASTERS"]} and len(rows_of(page, "MASTERS")) == 4 and page.js("$('[data-open=MASTERS]').getAttribute('aria-expanded')") == "true"
        page.click("[data-open=MASTERS]")
        assert page.js("kept") == {"open": []} and page.js("$$('.ln').length") == 0
    finally:
        page.js("post = realPost")


def test_the_card_at_work_opens_by_itself(page):
    opened = "$$('.pcard.open').map(e => e.dataset.card)"
    show(page, now={}, i=0)
    assert page.js(opened) == ["MASTERS"]
    show(page, now={}, i=2)
    assert page.js(opened) == ["MASTERS", "JPEG", "SRGB"] and page.js("$$('.pcard').map(e => e.dataset.card)") == list(FIVE)       # in the order of the run
    page.js("post = async () => ({}); Lines.toggle('SRGB'); Today.set(Today.s)")
    assert page.js(opened) == ["MASTERS", "JPEG"]                                          # closed by hand: it stays closed
    page.js("post = window.realPost || post")
    show(page, now={}, i=4, word="good")
    assert len(page.js(opened)) == 5                                                       # the end stays until it is put away
    page.click("#end-close")
    assert page.js(opened) == [] and page.js("$$('.chain').length") == 2


def test_the_line_at_work_comes_into_view_until_somebody_scrolls(page):
    page.resize(1000, 640)
    try:
        at = lambda n: {"MASTERS": [{"s": "through", "a": 1}] * 4, "JPEG": [{"s": "through", "a": 1}] * n + [{"s": "work", "kind": "made", "a": 1, "n": 9}] + [{"s": "wait"}] * (8 - n)}
        seen = "(() => { const b = $('#td').getBoundingClientRect(), r = $('.ln li.at').getBoundingClientRect(); return r.top >= b.top && r.bottom <= b.bottom + 1; })()"
        page.js("$('#td').scrollTop = 0")
        for n in (0, 5, 8):
            show(page, now=at(n), i=1, at=AT + 1)
            assert page.js(seen), n
        page.wheel(300, 500, -900)
        page.wait("Lines.moved === %d" % (AT + 1))
        page.wait("$('#td').scrollTop < 300")
        time.sleep(0.5)
        top = page.js("$('#td').scrollTop")
        for n in (2, 6):
            show(page, now=at(n), i=1, at=AT + 1)
        assert page.js("$('#td').scrollTop") == top
        show(page, now=at(7), i=1, at=AT + 2)                                              # another run
        assert page.js(seen)
    finally:
        page.resize(1440, 1100)


def test_only_what_is_left(page):
    was = {"MASTERS": [{"s": "none", "at": AT}, {"s": "todo", "todo": 3, "over": 0, "at": AT}, {"s": "never"}, {"s": "empty", "at": AT}], "SRGB": [{"s": "none", "after": "MASTERS", "at": AT}, {"s": "made", "ran": True, "todo": 3, "over": 0, "at": AT}, {"s": "gone", "at": AT}, {"s": "look", "ran": True, "todo": 3, "over": 0, "need": 1, "at": AT}],
           "MOBILE": [{"s": x, "at": AT} for x in ("stale", "unknown", "lost", "changed")]}
    show(page, opened=["MASTERS", "SRGB", "MOBILE", "JPEG"], was=was)
    page.click("[data-left=MASTERS]")
    assert [[x[0] for x in rows_of(page, n)] for n in ("MASTERS", "SRGB", "MOBILE", "JPEG")] == [["2025", "2026"], ["2024", "2026", "2027"], ["2024", "2025", "2026", "2027"], []]
    assert page.js("$('[data-card=MASTERS] .hid').textContent") == "2 folders are hidden: done, or nothing new" and page.js("$('[data-left=SRGB]').getAttribute('aria-pressed')") == "true"
    page.click("[data-left=SRGB]")
    assert len(rows_of(page, "JPEG")) == 9


def test_the_keyboard_stays_in_the_list_when_its_line_is_hidden(page):
    now = lambda *s: {"MASTERS": [{"s": x, **({"ran": True, "todo": 1, "over": 0} if x == "made" else {})} for x in s]}
    at = "(() => { const li = document.activeElement.closest('li'); return li ? $('.nm', li).textContent : document.activeElement.dataset.left || document.activeElement.tagName; })()"
    show(page, now=now("wait", "wait", "wait", "wait"), left=True)
    page.js("$$('[data-card=MASTERS] .ico')[1].focus()")
    for states, where in ((("made", "made", "wait", "wait"), "2026"), (("made", "made", "made", "wait"), "2027"), (("made",) * 4, "MASTERS")):
        page.js("Today.set(%s)" % json.dumps(public(now=now(*states))))
        assert page.js(at) == where, states


def test_two_counts_and_not_five(page):
    show(page, "pt", now={}, i=0)
    top = "['.step b', '.step span', 'h1 u', 'h1 span', '.time'].map(q => $('#td-now ' + q).textContent)"
    assert page.js(top) == ["MASTERS", "2025, mais umas 28 pastas depois desta", "32", "de 45 fotos", "Faltam cerca de 1 h 20 min nesta etapa"]
    assert page.js("parseFloat($('#td-now .track i').style.width)") == 35 and "1.240 de 3.500" in page.js("$('#td-panel').textContent")          # the step's bar, and its number beside it
    assert "etapa 1" not in page.js("$('#td-now').textContent") and page.js("$('#td-now .step span').textContent").count("depois") == 1
    show(page, "en", now={}, i=4)
    assert page.js(top)[1] == EVENTS[0][:25] + "…\\02_CamB, 7 more folders after this one"
    called = lambda *src: page.js("(() => { const old = Today.s; Today.s = { presets: [{ name: 'A', rows: %s }] }; Today.s.presets[0].lines = Today.s.presets[0].rows.map((r, i) => ({ n: i + 1, key: r.src, was: { s: 'none' } })); try { return Lines.called({ name: 'A', folder: Today.s.presets[0].rows[0].src }); } finally { Today.s = old; } })()"
                                  % json.dumps([{"src": x, "dst": "", "marker": "_EXPORT"} for x in src]))
    assert [called("D:\\2024"), called("D:\\"), called("D:\\Photos\\2024", "D:\\Photos\\2025"), called("D:\\2024\\an event\\CamA", "D:\\2025\\b")] == ["2024", "D:\\", "2024", "an event\\CamA"]
    show(page, "en", presets={"A": YEARS[:2]}, now={}, i=0)
    assert page.js(top)[1] == "2025, the last folder"


def test_one_preset_with_one_folder_has_todays_page(page):
    for k in ({}, {"now": {}}, {"now": {}, "word": "good"}):
        show(page, presets={"MASTERS": YEARS[:1]}, opened=["MASTERS"], **k)
        assert page.js("[$$('.opener:not(.one), .folders, .ln, .column, .pcard.wide, .pcard.many').length, $$('.preset').length, $('#td-cards').textContent.includes('folder')]") == [0, 1, False]
    show(page, presets={"MASTERS": YEARS[:1]}, now={}, here=("made", 7, 9))
    assert page.js("[$('#td-now h1 u').textContent, $('#td-now h1 span').textContent, $('#td-now .step span').textContent]") == ["1,240", "of 3,500 photos", ""]


def test_three_hundred_lines(page):
    many = {"MASTERS": [{**YEARS[0], "src": f"D:\\Photos\\{n:03}_an event with a name that is rather long and goes on\\cam"} for n in range(300)], "SRGB": [{**YEARS[0], "src": f"D:\\{n}"} for n in range(300)]}
    show(page, presets=many)
    assert page.js("$$('.ln li').length") == 0                                             # closed: only how many
    now = lambda n: {"MASTERS": [{"s": "through", "a": 1}] * n + [{"s": "work", "kind": "made", "a": 1 + n % 9, "n": 45}] + [{"s": "wait"}] * (299 - n)}
    show(page, presets=many, now=now(100))
    page.js("window.first = $('.ln li'); window.all = $$('.ln li'); window.said = $$('.ln .st b'); $('#td').scrollTop = 4000")
    for n in (101, 102, 150):
        show(page, presets=many, now=now(n))
    assert page.js("$$('.ln li').length") == 300 and page.js("$$('.ln li').every((li, i) => li === all[i])") and page.js("$$('.ln .at').length") == 1
    assert page.js("$$('.ln .st b').filter((b, i) => b !== said[i]).length") == 51         # only the lines something new was said of
    took = page.js("(async () => { const s = JSON.parse(JSON.stringify(Today.s)), t = performance.now(); for (let i = 0; i < 20; i++) { s.presets[0].lines[150].now.a = i; Today.set(s); $('#td').offsetHeight; } return (performance.now() - t) / 20; })()")
    print(f"one word of the server with 600 lines: {took:.1f} ms")
    assert took < 100                                                                      # five of them come in a second


def test_a_list_is_one_stop_for_tab(page):
    show(page, opened=["MASTERS"], was={"MASTERS": [{"s": "none", "at": AT}, {"s": "never"}, {"s": "never"}, {"s": "none", "at": AT}]})
    assert page.js("$$('.ln [tabindex=\"0\"]').length") == 1
    page.js("$('.ln [tabindex=\"0\"]').focus(); window.press = k => { document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true })); const a = document.activeElement; return [a.closest('li') ? [...a.closest('ul').children].indexOf(a.closest('li')) : -1, a.className, $$('.ln [tabindex=\"0\"]').length]; }")
    walk = [page.js(f"press('{k}')") for k in ("ArrowDown", "ArrowLeft", "ArrowDown", "ArrowDown", "ArrowDown", "Home", "End", "ArrowUp")]
    assert walk == [[1, "ico", 1], [1, "link", 1], [2, "link", 1], [3, "ico", 1], [3, "ico", 1], [0, "ico", 1], [3, "ico", 1], [2, "ico", 1]]


def test_the_action_of_a_line_is_todays_look(page):
    page.js("window.sent = []; window.realPost ??= post; post = async (p, b) => { sent.push([p, b]); return p === 'look' ? Today.s : {}; }")
    try:
        show(page, opened=["SRGB"], was={"SRGB": [{"s": "never"}] * 4})
        page.click("[data-card=SRGB] .ln .link")
        page.wait("sent.length")
        assert page.js("sent") == [["look", {"names": ["SRGB"]}]]
        page.js("sent.length = 0; $('[data-card=SRGB] .ico:not(.see)').click()")
        page.wait("sent.length")
        assert page.js("sent")[0][0] == "reveal" and page.js("sent")[0][1]["key"] == lines.key(FIVE["SRGB"][0])
    finally:
        page.js("post = realPost")


def test_the_words_are_there():
    all_words = parts.words()
    text = "".join(f.read_text("utf-8") for f in paths.WEB_DIR.glob("*.js"))
    named = set(re.findall(r'"(ln\.[a-z0-9_]+)"', text)) - {"ln.sharp_"}
    made = {"ln." + s for s in ("changed", "stale", "unknown", "stopped", "stopped0", "sharp_none", "sharp_screen", "sharp_print")}
    assert named and not (named | made) - set(all_words)
    assert not {k.replace(".plain", "") for k in all_words if k.startswith("ln.")} - {x for k in named | made for x in (k, k + ".one")}
