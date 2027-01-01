"""What a run that was broken off leaves for the next one, and that a run always ends (gui/convert.py, gui/begun.py).

A JPEG that is packed with "Check every file". The script writes the JXL and its line in checksums.md5, then the window
takes the JPEG out again and compares:

| at the end of a run                                             | the next look and run                                |
|---|---|
| cut before the JXL was there                                    | makes it                                             |
| the JXL is there, no line about it                              | compares it (tests/test_gui_pages.py)                |
| the JXL and its line are there, not compared: "Stop now"        | compares it, byte for byte; then it counts as there  |
| the same after the window was killed                            | the same                                             |
| the script still answered while all was ended                   | the same                                             |
| compared before the end                                         | there                                                |
| it failed the comparison, or that could not be made             | named; compared again each time until it is right    |
| the check is off                                                | there; compared once somebody wants the check        |
| its drive has another letter since                               | the same as before                                   |
| its drive goes before the comparison, so it failed               | compared, once the drive is there again              |
| the list is full (begun.KEPT)                                   | the oldest names leave it, and the next result says how many |
| its JXL was taken away since                                    | makes it, and then nothing is owed any more          |
| another window sweeps, so nobody can look at the notes in peace | what any note says counts                            |
| the list could not be written                                   | said; this window knows it, and the note stays       |

The end of a run. "done" comes, the page hears of it, and what could not be written down is said, when this fails: closing the
note, the list, the sweep, History, telling the page, the taskbar, asking for a program, a thread that Windows does not give.
"""
import io
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import begun, convert, engine, library, memory, others, pace, paths, server, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_lanes import needs, until  # noqa: E402
from test_gui_pages import data, dead, hexed, jpg, state  # noqa: E402,F401

browser = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser(), reason="needs a browser")


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(others, "at_work", lambda: [])                                 # (whatever else runs on this computer)
    a = server.App(shell.NoShell())
    yield a
    a.close()


def ask(n=3, **o):
    return {"task": "pack", "kinds": ["jpeg"], "opts": {"e": 1, "verify": True, "lanes": n, **o}}


def look(app, d, **o):
    app.open_paths([str(d)])
    until(lambda: app.col.done)
    app.about_known.wait(60)
    p = app.call("plan", ask(**o))
    until(lambda: not (p.update(app.call("plan", ask(**o))) or p["reading"]))
    return p


def go(app, d, wait=True, **o):
    p = look(app, d, **o)
    if p["todo"]:
        app.call("run", {**ask(**o), "seen": p["sign"]})
        if wait:
            app.run.wait(120)
            assert not app.run.busy
    return p


class Held:
    """The comparison waits at its beginning until all is ended; counts what was compared to its end."""

    def __init__(self, monkeypatch):
        self.on, self.at, self.done, real = True, [], [], convert.Run._prove

        def prove(run, serves, lane, jxl, jpeg=None):
            if self.on:
                self.at.append(Path(jxl).name)
                until(lambda: run.crew.ended, 60)
            a = real(run, serves, lane, jxl, jpeg)
            self.done.append(Path(jxl).name)
            return a
        monkeypatch.setattr(convert.Run, "_prove", prove)

    def cut(self, app, n):
        until(lambda: len(self.at) == n, 60)
        app.call("control", {"do": "cancel"})
        app.call("control", {"do": "cancel_now"})
        app.run.wait(60)
        self.on = False
        return app.run.public()


def folder(tmp_path, n=3):
    d = tmp_path / "p"
    for k in range(n):
        jpg(d / f"{'abcdef'[k]}.jpg", k + 1)
    return d, tmp_path / "p - JPEGs as JXL"


lines = lambda out: (out / "checksums.md5").read_text("utf-8").splitlines()


@needs
def test_cut_between_the_jxl_and_its_comparison(app, tmp_path, monkeypatch):
    d, out = folder(tmp_path)
    held = Held(monkeypatch)
    go(app, d, wait=False)
    r = held.cut(app, 3)
    assert (r["state"], r["ok"], r["cut_n"], r["cut_there"], r["proven"], r["failed_n"], r["unsaved"]) == ("done", 0, 3, 3, 0, 0, None), r
    was, said = state(out), lines(out)
    assert sorted(x for x in was if x.endswith(".jxl")) == ["a.jxl", "b.jxl", "c.jxl"] and len(said) == 6 and not list(begun.place().glob("*.json"))
    p = look(app, d, verify=False)
    assert (p["todo"], p["exists_n"]) == (0, 3)                                         # who wants no check is not asked
    p = go(app, d)
    r = app.run.public()
    assert (p["todo"], p["prove"], p["exists_n"]) == (3, 3, 0) and (r["ok"], r["proven"], r["failed_n"]) == (3, 3, 0)
    assert sorted(held.done) == ["a.jxl", "b.jxl", "c.jxl"] and state(out) == was       # compared, and nothing written: no line twice
    p = look(app, d)
    assert (p["todo"], p["exists_n"]) == (0, 3) and not begun.owed()


@needs
def test_some_were_compared_before_it(app, tmp_path, monkeypatch):
    d, out = folder(tmp_path, 4)
    held, n = Held(monkeypatch), []
    real = convert.Run._prove
    monkeypatch.setattr(convert.Run, "_prove", lambda run, serves, lane, jxl, jpeg=None: (setattr(held, "on", len(n) >= 2), n.append(jxl), real(run, serves, lane, jxl, jpeg))[2])
    go(app, d, wait=False, n=1)
    r = held.cut(app, 1)
    assert (r["ok"], r["proven"], r["cut_n"], r["cut_there"], r["not_started"]) == (2, 2, 1, 1, 1)
    monkeypatch.undo()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    p = look(app, d)
    assert (p["todo"], p["prove"], p["exists_n"]) == (2, 1, 2)
    go(app, d)
    assert look(app, d)["exists_n"] == 4 and len(lines(out)) == 8


@needs
def test_the_script_answered_while_all_was_ended(app, tmp_path, monkeypatch):
    """No error then, only an answer without a proof: it is no more compared than without one."""
    d, _ = folder(tmp_path, 1)

    def prove(run, *a):
        until(lambda: run.killed, 60)
        return False, "djxl ended with 1", ""
    with monkeypatch.context() as m:
        m.setattr(convert.Run, "_prove", prove)
        go(app, d, wait=False)
        until(lambda: (tmp_path / "p - JPEGs as JXL" / "a.jxl").exists() and app.run.active, 60)
        app.run.cancel()
        app.run.cancel(now=True)
        app.run.wait(60)
    assert app.run.public()["cut_n"] == 1
    p = go(app, d)
    assert p["prove"] == 1 and app.run.public()["proven"] == 1


@needs
def test_the_window_was_killed_before_the_comparison(app, tmp_path):
    d, out = folder(tmp_path)
    code = f"""
import sys, time
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'tests')!r}]
from pathlib import Path
from gui import convert, library
at = []
convert.Run._prove = lambda run, serves, lane, jxl, jpeg=None: (at.append(jxl), time.sleep(600))
items = []
for f in sorted(Path({str(d)!r}).glob("*.jpg")):
    i = library.Item(f.stem, str(f), "", f.stat().st_size); i.read_facts(); items.append(i)
r = convert.Run(convert.Plan(items, "pack", {{"e": 1, "verify": True, "lanes": 3}}, {str(out)!r}), lambda e: None)
while len(at) < 3: time.sleep(.01)
print("three", flush=True)
r.wait()
"""
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    try:
        assert p.stdout.readline().strip() == "three"
        q = look(app, d)
        assert (q["prove"], q["exists_n"]) == (0, 3)                                    # that window lives: it is about to do it
    finally:
        p.kill()
        p.wait()
    was = state(out)
    until(lambda: look(app, d)["prove"] == 3, 20)
    begun.sweep()                                                                      # its note goes, what it said of them stays
    assert not list(begun.place().glob("*.json")) and look(app, d)["prove"] == 3
    go(app, d)
    r = app.run.public()
    assert (r["ok"], r["proven"], r["failed_n"]) == (3, 3, 0) and state(out) == was
    assert look(app, d)["exists_n"] == 3 and not begun.owed()


@needs
def test_one_that_fails_the_comparison_is_named_each_time(app, tmp_path, monkeypatch):
    d, out = folder(tmp_path, 2)
    with monkeypatch.context() as m:
        real = convert.Run._prove
        m.setattr(convert.Run, "_prove", lambda run, serves, lane, jxl, jpeg=None: (False, "no room", "") if jxl.endswith("a.jxl") else real(run, serves, lane, jxl, jpeg))
        go(app, d)
        assert [(f["name"], f["key"]) for f in app.run.public()["failed"]] == [("a.jpg", "fail.unproven")]
        for _ in range(2):                                                             # its line is there, all the same it is no proof
            p = go(app, d)
            assert (p["todo"], p["prove"], p["exists_n"]) == (1, 1, 1) and [(f["name"], f["key"]) for f in app.run.public()["failed"]] == [("a.jpg", "fail.unproven")]
    jpg(d / "a.jpg", 9)                                                                # another photo by now
    go(app, d)
    assert [(f["name"], f["key"]) for f in app.run.public()["failed"]] == [("a.jpg", "why.there_jpeg_other")]
    (out / "a.jxl").unlink()                                                           # made anew, and compared in the run itself
    p = go(app, d)
    assert (p["todo"], p["prove"], app.run.public()["proven"]) == (1, 0, 1) and not begun.owed()
    assert look(app, d)["exists_n"] == 2


@needs
def test_the_drive_goes_right_before_the_comparison(app, tmp_path, monkeypatch):
    """The JXL and its line are there. Of a drive that is away Windows says "not there" of every file: that is no reason to forget it."""
    d, out = folder(tmp_path, 2)
    real = convert.Run._prove
    with monkeypatch.context() as m:
        def prove(run, serves, lane, jxl, jpeg=None):
            if jxl.endswith("a.jxl"):
                m.setattr(begun, "_there", lambda f: None)
                m.setattr(begun, "_may_be_there", lambda x: False)
                m.setattr(convert, "there", lambda f, was=convert.there: False if f.endswith("a.jxl") else was(f))
                return False, "no such file", ""
            return real(run, serves, lane, jxl, jpeg)
        m.setattr(convert.Run, "_prove", prove)
        go(app, d)
        assert [(f["name"], f["key"]) for f in app.run.public()["failed"]] == [("a.jpg", "fail.unproven")]
    p = go(app, d)
    assert (p["prove"], p["exists_n"], app.run.public()["proven"]) == (1, 1, 1) and look(app, d)["exists_n"] == 2 and not begun.owed()


def test_only_a_drive_that_is_away_can_hide_a_file(tmp_path):
    free = next(c for c in "QXWVUTSRP" if not os.path.exists(c + ":\\"))
    (tmp_path / "a.jxl").write_bytes(b"x")
    assert begun.may_be_there(tmp_path, "a.jxl") and begun.may_be_there(f"{free}:\\Trip", "a.jxl")
    assert not begun.may_be_there(tmp_path, "b.jxl") and not begun.may_be_there(tmp_path / "gone", "a.jxl")


def test_the_list_says_when_names_leave_it(data, tmp_path, monkeypatch):               # noqa: F811
    monkeypatch.setattr(begun, "KEPT", 6)
    begun.keep([(tmp_path, f"{n}.jxl") for n in range(6)])
    assert begun.dropped() == 0 and len({n for _, n in begun.owed()}) == 6
    begun.keep([(tmp_path, "x.jxl"), (tmp_path, "y.jxl")])
    assert len({n for _, n in begun.owed()}) == 6 and paths.read_json(begun._uncompared())["dropped"] == 2
    begun.compared(str(tmp_path), "x.jxl")                                             # (it stays until somebody is told)
    begun.keep([(tmp_path, "z.jxl"), (tmp_path, "w.jxl")])
    assert begun.dropped() == 3 and begun.dropped() == 0


@needs
def test_the_list_is_full_and_said(app, tmp_path, monkeypatch):
    """By the result of the run that ends next, once."""
    d, out = folder(tmp_path, 2)
    monkeypatch.setattr(begun, "KEPT", len(begun._keys([(out, "x")])) * 2)
    begun.keep([(out, "old1.jxl"), (out, "old2.jxl")])
    with monkeypatch.context() as m:
        m.setattr(convert.Run, "_prove", lambda *a: (False, "no room", ""))
        go(app, d)
    r = app.run.public()
    assert (r["failed_n"], r["unsaved"]["dropped"], r["unsaved"]["what"], r["unsaved"]["lost"]) == (2, 2, [], 0)
    go(app, d)
    assert app.run.public()["unsaved"] is None


@needs
def test_a_name_that_begins_with_a_space_is_proven_once(app, tmp_path):
    """The scripts read the line about it without its space, and find none."""
    d = tmp_path / "d"
    jpg(d / " lead.jpg", 3)
    go(app, d)
    r = app.run.public()
    assert (r["ok"], r["proven"], r["failed_n"]) == (1, 1, 0), r["failed"]
    p = look(app, d)
    assert (p["todo"], p["exists_n"]) == (0, 1) and not begun.owed()


def test_a_run_whose_program_was_ended_stands_in_history(data, tmp_path):              # noqa: F811
    """By its note, once; one that came to its end by itself is not told a second time."""
    run = {"kind": "convert", "task": "masters", "opts": {}, "at": time.time() - 60, "from": "E:\\Trip", "folder": "F:\\Other", "total": 300}
    far = {"ok": 0, "failed": 1, "in": 10, "out": 5}
    n = begun.Note(run, lambda: far)
    a, b = n.begin(tmp_path, ["a.jxl"]), n.begin(tmp_path, ["b.jxl"])
    far["ok"] = 1
    n.done(a)
    n.over.set(), n.f.close()                                                           # nobody holds it any more, and it has no end
    assert b and memory.runs() == []
    for _ in range(2):
        begun.sweep()
        r, = memory.runs()
        assert (r["ok"], r["failed"], r["left"], r["cut"], r["cancelled"], r["folder"], r["total"]) == (1, 1, 298, True, True, "F:\\Other", 300)
    memory.clear()
    n = begun.Note(run, lambda: far)
    n.done(n.begin(tmp_path, ["a.jxl"]))                                                # between two photos
    n.over.set(), n.f.close()
    begun.sweep()
    assert len(memory.runs()) == 1 and not n.path.exists()
    for left_open in (False, True):
        n = begun.Note(run, lambda: far)
        k = n.begin(tmp_path, ["a.jxl"])
        if not left_open:
            n.done(k)
        n.close()
        begun.sweep()
    assert len(memory.runs()) == 1
    free = next(c for c in "BQXWVUTSRP" if not os.path.exists(c + ":\\"))
    n = begun.Note(run, lambda: far)                                                   # its drive is away: the note has to stay, the word is said once
    n.begin(f"{free}:\\Trip", ["a.jxl"])
    n.over.set(), n.f.close()
    begun.sweep(), begun.sweep()
    assert n.path.exists() and len(memory.runs()) == 2
    begun._forget(n.path), memory.clear(), memory.add({**memory.of_killed(run, {}, None)})
    n = begun.Note(run, lambda: far)                                                   # one that is alive
    n.begin(tmp_path, ["a.jxl"])
    begun.sweep()
    assert len(memory.runs()) == 1
    n.close()


@needs
def test_a_run_is_written_down_once(app, tmp_path):
    d, _ = folder(tmp_path, 2)
    go(app, d)
    until(lambda: len(memory.runs()) == 1)
    app.run.cancel(), app.run.cancel(now=True), app.close()
    assert len(memory.runs()) == 1


def test_an_odd_entry_keeps_nobody_from_history(data):                                 # noqa: F811
    good = {"id": "g", "at": 1.0, "kind": "convert", "task": "masters", "folder": "E:\\x", "ok": 1, "items": [{"state": "failed", "name": "a", "class": "damaged"}]}
    odd = [{"id": "a", "at": 1, "kind": "convert", "items": [{}]}, {"id": "b", "at": 1e18, "kind": "run", "items": []}, {"id": "c", "at": 1, "kind": "look", "items": []}, {**good, "items": [{"state": "failed", "file": 3, "class": "x"}]},
           {**good, "at": float("nan")}, {**good, "ok": "1"}, {**good, "logs": 4}, {**good, "folder": None}, {**good, "opts": 3}, {**good, "items": [{"names": [1]}]}, {**good, "spent": float("inf")}, 7, None]
    memory.file().parent.mkdir(parents=True, exist_ok=True)
    memory.file().write_text(json.dumps({"runs": [*odd, good], "seen": [[1], 4]}), "utf-8")
    p = memory.public()
    assert [r["id"] for r in p["runs"]] == ["g"] and p["wait_n"] == 1 and "NaN" not in json.dumps(p)


@needs
def test_a_master_of_a_jpeg_is_the_same(app, tmp_path, monkeypatch):
    d, _ = folder(tmp_path, 1)
    monkeypatch.setattr(convert, "FOLDERS", {**convert.FOLDERS, "masters": "JPEGs as JXL"})
    held, q = Held(monkeypatch), {"task": "masters", "kinds": ["jpeg"], "opts": {"d": 0, "e": 1, "verify": True, "lanes": 1}}
    look(app, d)
    app.call("run", {**q, "seen": app.call("plan", q)["sign"]})
    assert held.cut(app, 1)["cut_there"] == 1
    assert app.call("plan", q)["prove"] == 1


# --- the notes and the list, without a script ---------------------------------------------------------

def promised(tmp_path, *names, more=b""):
    f = dead(tmp_path, [*names, *begun.ALWAYS])
    a, b = f.read_bytes().split(b"\n", 1)
    f.write_bytes(json.dumps({**json.loads(a), "prove": names}).encode() + b"\n" + b + more)
    return f


def test_what_a_note_says_goes_to_the_list_once(data, tmp_path):                       # noqa: F811
    f = promised(tmp_path, "A.jxl", more=b'{"done": 99')                               # its last line was cut
    want = {(x, "a.jxl") for x in begun.where(tmp_path)}
    assert begun.owed() == want and f.exists() and paths.read_json(begun._uncompared())["jxls"]
    begun.compared(str(tmp_path).upper(), "a.JXL")
    assert not begun.owed()                                                            # though the note is still there
    assert begun.sweep() == 0 and not f.exists() and not begun.owed()
    promised(tmp_path, "b.jxl")
    assert begun.sweep() == 0 and begun.owed() == {(x, "b.jxl") for x in begun.where(tmp_path)}


def test_a_window_that_is_alive_owes_nothing(data, tmp_path):                          # noqa: F811
    n = begun.Note()
    a, b = n.begin(tmp_path, ["a.jxl"], prove=True), n.begin(tmp_path, ["b.jxl"], prove=True)
    assert not begun.owed()
    n._again()                                                                         # (the note written anew keeps it)
    n.done(a)
    (tmp_path / "b.jxl").write_bytes(b"x")
    n.close()
    assert begun.owed() == {(x, "b.jxl") for x in begun.where(tmp_path)} and b and (n.owed, n.lost, n.bad) == (1, 0, False)


def test_while_another_window_sweeps_every_note_counts(data, tmp_path, monkeypatch):   # noqa: F811
    promised(tmp_path, "a.jxl")
    real = begun._gate
    monkeypatch.setattr(begun, "_gate", lambda s: real(0))
    held = open(begun.place() / "gate", "a+b")
    try:
        from gui import work
        work._lock(held)
        assert begun.owed() == {(x, "a.jxl") for x in begun.where(tmp_path)}
    finally:
        held.close()


def test_the_list_cannot_be_written(data, tmp_path, monkeypatch):                      # noqa: F811
    n, f = begun.Note(), promised(tmp_path, "z.jxl")
    n.begin(tmp_path, ["a.jxl"], prove=True)
    keys = {(x, y) for x in begun.where(tmp_path) for y in ("a.jxl", "z.jxl")}
    with monkeypatch.context() as m:
        m.setattr(paths, "update_json", lambda *a: {})
        n.close()
        assert n.lost == 1 and begun.owed() == keys
        begun.sweep()
        assert f.exists() and n.path.exists() and begun.owed() == keys                 # nothing is forgotten that is nowhere else
    assert begun.owed() == keys
    begun.sweep()
    assert not list(begun.place().glob("*.json")) and begun.owed() == keys and not begun._here


def test_the_drive_got_another_letter(data, tmp_path):                                 # noqa: F811
    # Not Q to Y: other tests lend those to folders of theirs (gui_aside_helper.py), and Windows then knows them by another name.
    import ctypes
    there = ctypes.windll.kernel32.GetLogicalDrives()
    free = [x for x in "KLMNOP" if not there >> (ord(x) - 65) & 1]
    if len(free) < 3:
        pytest.skip("no three letters without a drive")
    a, b, c = (f"{x}:\\Trip\\JPEGs as JXL" for x in free[:3])
    other = free[0] + ":\\Other\\JPEGs as JXL"
    known = lambda f: any((x, "a.jxl") in begun.owed() for x in begun.where(f))
    begun.keep([(a, "a.jxl")])
    assert known(a) and known(b) and not known(other)
    begun.compared(b, "a.jxl")
    assert not known(a)
    begun.keep([(a, "a.jxl"), (b, "a.jxl")])                                           # two cards with the same folders
    begun.compared(a, "a.jxl")
    assert paths.read_json(begun._uncompared())["jxls"] == [[b.lower(), "a.jxl"]] and known(c)


@pytest.mark.parametrize("times,written", [(3, True), (99, False)])
def test_somebody_has_the_list_open_for_a_moment(data, tmp_path, monkeypatch, times, written):       # noqa: F811
    real, n = os.replace, []

    def replace(a, b):
        n.append(1)
        if len(n) <= times:
            raise PermissionError(13, "in use")
        return real(a, b)
    monkeypatch.setattr(paths.os, "replace", replace)
    assert begun.keep([(tmp_path, "a.jxl")]) is written and begun.owed() and bool(begun._here) is not written
    begun._here.clear()


@pytest.mark.parametrize("l", [None, "x", [1], [["a"]], [["a", 2]], {"a": 1}])
def test_a_list_that_makes_no_sense_is_empty(data, l):                                 # noqa: F811
    data.parent.mkdir(parents=True, exist_ok=True)
    begun._uncompared().write_text(json.dumps({"jxls": l}), "utf-8")
    assert begun.owed() == set()


# --- the lock beside checksums.md5 -------------------------------------------------------------------

@pytest.mark.parametrize("how,goes", [("left", True), ("in use", False), ("older", False), ("not noted", False), ("another name", False)])
def test_the_lock_of_a_script_that_was_ended(data, tmp_path, how, goes):               # noqa: F811
    f = tmp_path / ("x.md5.lock" if how == "another name" else "checksums.md5.lock")
    f.write_bytes(b"jxlphoto-lock 2 1.abc\n")
    dead(tmp_path, ["a.jxl"] + ([] if how == "not noted" else ["checksums.md5"]), at=time.time() + (30 if how == "older" else -2), last=0 if how != "older" else -40)
    h = open(f, "r+b") if how == "in use" else None
    try:
        assert begun.sweep() == int(goes) and f.exists() is not goes
    finally:
        if h:
            h.close()
    if how == "in use":
        assert begun.sweep() == 1 and not f.exists()                                   # its note waited for it


# --- a run always ends --------------------------------------------------------------------------------

def one(tmp_path, monkeypatch, notify=lambda e: None, n=4, lanes=2, make=None):
    """A run whose photos are made by the test."""
    d, _ = folder(tmp_path, 1)
    items = [library.Item(str(k), str(d / f"{k}.png"), "", 1) for k in range(n)]
    for i in items:
        Path(i.path).write_bytes(b"x")

    def made(run, serves, lane, it, folder, names, *a):
        if make:
            make(run, it)
        with run.cond:
            run.ok.append(it.id)
            run.outputs[it.id] = it.path
    monkeypatch.setattr(convert.Run, "_make", made)
    monkeypatch.setattr(convert, "lanes_that_fit", lambda plan, k: k)
    p = convert.Plan(items, "masters", {"lanes": lanes, "verify": False}, str(tmp_path / "out"))
    return convert.Run(p, notify)


def ends(r):
    r.wait(30)
    assert r.state == "done" and r.finished and r.left == 0 and not any(t.is_alive() for t in r.lanes)
    return r.public()


def boom(*a, **k):
    raise RuntimeError("no")


def test_the_drive_of_the_notes_is_full(data, tmp_path, monkeypatch):                  # noqa: F811
    class Raw(io.FileIO):
        full = False

        def write(self, b):
            if Raw.full:
                raise OSError(28, "No space left on device")
            return super().write(b)
    monkeypatch.setattr(begun, "open", lambda p, mode="r", *a, **k: io.BufferedRandom(Raw(p, "x+")) if mode == "x+b" else open(p, mode, *a, **k), raising=False)
    said = []
    r = one(tmp_path, monkeypatch, said.append, make=lambda run, it: setattr(Raw, "full", len(run.ok) >= 1))
    x = ends(r)
    assert x["ok"] == 4 and x["unsaved"] == {"what": ["note"], "lost": 0, "dropped": 0, "drive": os.path.splitdrive(tmp_path)[0].upper()} and said[-1]["state"] == "done" and said[-1]["unsaved"]
    assert not r.tmp.exists()
    Raw.full = False
    n = begun.Note()                                                                   # the note by itself: nothing is raised, and nothing of it stays
    k = n.begin(tmp_path, ["a.jxl"])
    Raw.full = True
    n.done(k)
    n.done(n.begin(tmp_path, ["b.jxl"]))
    n.close()
    assert n.bad and not n.path.exists()


@pytest.mark.parametrize("what,killed", [("close", False), ("sweep", True), ("rmdir", False)])
def test_a_step_after_the_last_photo_fails(data, tmp_path, monkeypatch, what, killed):  # noqa: F811
    said = []
    r = one(tmp_path, monkeypatch, said.append, make=lambda run, it: until(lambda: run.cancelled, 20) if killed else time.sleep(0.05))
    {"close": lambda: monkeypatch.setattr(r.note, "close", boom), "sweep": lambda: monkeypatch.setattr(begun, "sweep", boom),
     "rmdir": lambda: (r.made.append(str(tmp_path / "out")), monkeypatch.setattr(convert.os, "rmdir", lambda f: (_ for _ in ()).throw(ValueError("no"))))}[what]()
    if killed:
        r.cancel()
        r.cancel(now=True)
    x = ends(r)
    assert (x["unsaved"] or {}).get("what", []) == (["note"] if what == "close" else []) and said[-1]["state"] == "done"      # and the page hears of it


def test_nobody_can_be_told(data, tmp_path, monkeypatch):                              # noqa: F811
    """The page, the taskbar: photos are made and the run ends all the same."""
    x = ends(one(tmp_path, monkeypatch, notify=boom))
    assert x["ok"] == 4 and not x["failed_n"] and not x["active"]


def test_whether_a_program_is_there_cannot_be_asked(data, tmp_path, monkeypatch):      # noqa: F811
    monkeypatch.setattr(convert.Run, "_program_gone", boom)
    x = ends(one(tmp_path, monkeypatch))
    assert x["failed_n"] == 4 and not x["ok"] and not x["active"]                       # each is named


def test_windows_gives_no_other_thread(data, tmp_path, monkeypatch):                   # noqa: F811
    real, n = threading.Thread.start, []

    def start(t):
        if getattr(t, "_target", None) and getattr(t._target, "__name__", "") == "_lane":
            n.append(1)
            if len(n) > 1:
                raise RuntimeError("can't start new thread")
        return real(t)
    monkeypatch.setattr(threading.Thread, "start", start)
    assert ends(one(tmp_path, monkeypatch, lanes=3))["ok"] == 4


@pytest.mark.parametrize("fails", ["history", "bar", "call", ""])
def test_the_end_is_told_and_what_is_missing_is_said(app, tmp_path, monkeypatch, fails):
    told, stopped = [], []
    monkeypatch.setattr(app, "notify", told.append)
    monkeypatch.setattr(app.shell, "stop", lambda: stopped.append(1))
    if fails == "history":
        real = paths.update_json
        monkeypatch.setattr(paths, "update_json", lambda f, c: {} if Path(f).name == "history.json" else real(f, c))
    elif fails:
        monkeypatch.setattr(app.shell, {"bar": "progress", "call": "call"}[fails], boom)
    gate = threading.Event()
    r = app.run = one(tmp_path, monkeypatch, app._run_event, make=lambda run, it: gate.wait(20))
    app.compare.paused = app.closing = True
    gate.set()
    ends(r)
    runs = [e for e in told if e["t"] == "run" and e["state"] == "done"]
    assert runs and stopped and not app.compare.paused
    assert (runs[-1]["unsaved"] or {}).get("what") == (["history"] if fails == "history" else None)
    assert len(memory.runs()) == (0 if fails == "history" else 1)
    app.closing = False


def test_history_counts_those_that_were_broken_off(data, tmp_path, monkeypatch):       # noqa: F811
    r = one(tmp_path, monkeypatch, n=6, make=lambda run, it: (until(lambda: run.killed, 20), boom()))
    until(lambda: len(r.active) == 2)
    r.cancel()
    r.cancel(now=True)
    x = ends(r)
    assert (x["cut_n"], x["not_started"], memory.of_convert(r)["left"]) == (2, 4, 6)


# --- the page ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page(tmp_path_factory):
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1000, 640)) as s:
        s.js("App.state.settings.hinted = true; window.sent = []; window.realPost = post")
        yield s
        s.js("post = realPost; Convert.run = null; $('#closing').close()")
        assert not [x for x in s.log if "409" not in x and "404" not in x], s.log


OVER = {"t": "run", "state": "done", "task": "pack", "ok": 5, "failed_n": 0, "cancelled": True, "total": 60, "done": 5, "in": 100, "out": 80, "spent": 9, "folder": "E:\\x", "last": [], "opts": {}, "failed": [], "kept": [], "notes": [], "skipped": [],
        "unfit": [], "active": [], "progress": 0.1, "not_started": 52, "cut_n": 3, "cut_there": 0, "lanes": 3, "asked": 3, "pace": {"why": "", "drive": ""}, "unsaved": None}


@browser
@pytest.mark.parametrize("lang", ["pt", "en"])
def test_the_result_says_what_was_not_compared_and_not_written(page, lang):
    def says(**k):
        page.js(f"App.lang = '{lang}'; go('convert'); Convert.showSetup = false; Convert.run = {json.dumps({**OVER, **k})}; Convert.result()")
        return page.js("$('#cv').innerText")
    pt = lang == "pt"
    assert ("3 foram interrompidas. A próxima vez as faz." if pt else "3 were broken off. The next run makes them.") in says()
    assert not page.js("$('#run-unsaved')")
    assert ("2 delas já têm o seu JXL, mas ele não foi comparado com o JPEG: a próxima vez faz isso." if pt else "2 of them have their JXL already, but it was not compared with the JPEG: the next run does that.") in says(cut_there=2)
    assert ("Um JXL já está lá" if pt else "One JXL is there already") in says(cut_there=1)
    a = says(unsaved={"what": ["history"], "lost": 0, "drive": "C:"})
    assert ("não ficou no Histórico: o programa não conseguiu gravar no disco C." if pt else "not in History: the program could not write to drive C.") in a
    a = says(unsaved={"what": ["note"], "lost": 0, "drive": "C:"})
    assert ("no disco C em quais fotos" if pt else "drive C which photos") in a
    a = says(unsaved={"what": [], "lost": 0, "dropped": 1000, "drive": "C:"})
    assert ("está cheia: 1.000 nomes saíram dela" if pt else "is full: 1,000 names left it") in a
    a = says(unsaved={"what": ["note", "history"], "lost": 2, "drive": "C:"}, cut_there=2)
    assert ("2 JXLs não foram comparados" if pt else "2 JXLs were not compared") in a and ("Histórico" if pt else "History") in a and ("2 delas" if pt else "2 of them") not in a       # (not "the next run does that", for it could not be noted)
    # Why there were fewer at a time than asked.
    a = says(lanes=3, asked=5, pace={"why": "room", "drive": "E:"})
    assert ("3 fotos por vez, não 5: pouco espaço no disco E" if pt else "3 photos at a time, not 5: too little room on drive E") in a and "mem" not in a
    a = says(lanes=1, asked=5, pace={"why": "room", "drive": "E:"})
    assert ("Uma foto por vez, não 5: pouco espaço" if pt else "One photo at a time, not 5: too little room") in a
    assert ("3 fotos por vez, não 5: a memória livre" if pt else "3 photos at a time, not 5: the free memory") in says(lanes=3, asked=5)
    assert "{" not in a


@browser
@pytest.mark.parametrize("sync", [False, True])
def test_stop_now_is_in_reach_while_the_window_waits_to_close(page, sync):
    """The question lies over the page: with a program that hangs it would stay for ever."""
    page.js("window.soon = window.soon || setTimeout; window.asleep = []; setTimeout = (f, ms, ...a) => ms === 900 ? asleep.push(f) : soon(f, ms, ...a)")      # (the page's own second is not the test's: on a busy computer three clicks take longer)
    page.js("App.lang = 'pt'; sent.length = 0; post = async (p, b) => { if (b?.do) sent.push([p, b]); return {}; }; window.was = window.was || Object.getOwnPropertyDescriptor(Go, 'writes'); Object.defineProperty(Go, 'writes', { get: () => %s, configurable: true }); emit('closing', { t: 'closing', finishing: false })" % json.dumps(sync))
    assert page.js("$('#closing').open && $('#closing-cut').hidden")
    box = page.js("(() => { const r = $('#closing-go').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
    for _ in range(3):                                                                 # a double click, and one more: never the second word
        page.down(*box)
        page.up(*box)
    page.key("Enter", code=13)
    assert page.js("sent.map(x => x[1].do)") == ["finish"] and page.js("$('#closing-now').disabled && !$('#closing-cut').hidden")
    page.key("Escape", code=27)
    assert page.js("$('#closing').open")                                               # it still waits
    assert page.js("asleep.length") == 1 and page.js("(setTimeout = soon, asleep[0](), !$('#closing-now').disabled)")
    r = page.js("(() => { const r = $('#closing-now').getBoundingClientRect(); return [r.top, r.bottom, innerHeight, $('#closing').scrollHeight - $('#closing').clientHeight]; })()")
    assert 0 < r[0] < r[1] < r[2] and r[3] <= 0
    page.click("#closing-now")
    page.wait("sent.length > 1", 3)
    assert page.js("sent[1]") == (["routine", {"do": "stop_now"}] if sync else ["control", {"do": "cancel_now"}]) and page.js("$('#closing-now').disabled")
    page.js("post = realPost; $('#closing').close(); Object.defineProperty(Go, 'writes', was)")
