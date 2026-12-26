"""A success is only said when it was one (gui/): a folder that is missing, a
script that was killed, a photo that was never tried."""
import itertools
import os
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, memory, routine, server, summary  # noqa: E402
from test_gui_today import app, choose, data, kit, needs, past, until, waiting, write_list  # noqa: E402,F401

ZERO = dict.fromkeys(summary.COLUMNS, 0)


def row(n, state="ok", **c):
    return {"n": n, "state": state, "src": f"E:\\{n}", **({**ZERO, **c} if c is not None and "bare" not in c else {})}


def result(*rows, exit=0, state="ok", total=None):
    t = {c: sum(r.get(c, 0) for r in rows) for c in summary.COLUMNS} if total is None else total
    return {"rows": list(rows), "exit": exit, "state": state, "total": t or None, "items": []}


def test_only_a_run_that_proved_it_is_good():
    say = lambda r, n=2: summary.say(r, n)
    ok = result(row(1, same=4), row(2, todo=3))
    assert say(ok) == "good"
    assert say(ok, 3) == "part" == say(ok, 1) == say(ok, 0)                       # another number of folders than the list has
    for state in ("source not found", "killed", "not started", "aborted", "rejected", "interrupted", "cancelled", "failed", "ok", ""):
        bare = {"n": 2, "state": state, "src": "E:\\2"}                           # no numbers at all
        for code, first in itertools.product((0, 1, 2, 130, None), (row(1, same=4), {"n": 1, "state": state})):
            r = result(first, bare, exit=code, state="partly" if code else "ok")
            assert say(r) == "part", (state, code)
            assert [x["n"] for x in summary.left_out(r, 2)][-1] == 2
        if state not in ("ok", "failed"):                                         # numbers, and yet it did not end
            assert say(result(row(1, same=4), row(2, state, same=4), exit=1, state="partly")) == "part"
    assert say(result(row(1, same=4), row(2, "failed", same=1, err=1), exit=1, state="partly")) == "look"
    assert say(result(row(1, same=4), row(2, "failed", same=1), exit=1, state="partly")) == "look"       # it failed and does not say why
    assert say(result(row(1, same=4), row(2, same=1, err=1))) == "look"           # a dry run ends with 0 all the same
    assert say(result(row(1, same=4), row(2, same=1, corrupt=1))) == "look"
    assert say(dict(ok, total=dict(ok["total"], same=5))) == "part"               # the parts do not add up
    assert say(dict(ok, total=None)) == "part" == say(dict(ok, rows=[row(2), row(1)])) == say(dict(ok, rows=[row(1), row(1)]))
    assert say(result(row(1), row(2))) == "empty"
    refused = lambda kind: dict(result(row(1), row(2)), items=[{"class": kind, "file": "a.tif", "why": ""}])
    assert say(refused("safety_gate")) == "look" and say(refused("policy")) == "empty"      # its only photo was refused: it is in no number, and it is there
    for state in ("refused", "failed", "stopped", "said"):
        assert say(dict(ok, state=state)) == state
    assert say(dict(ok, state="nonsense")) == "failed" == say({})
    assert summary.left_out(result(row(1)), 3) == [{"n": 2, "src": "", "state": ""}, {"n": 3, "src": "", "state": ""}]


def test_every_tick_on_the_page_stands_behind_good():
    """The page draws one for a preset only where the server said "good", and
    no line of it was off, fed by one that is off, or unknown to that result."""
    web = ROOT / "gui" / "web"
    ticks = [ln for ln in (web / "today.js").read_text("utf-8").splitlines() if "tick()" in ln]
    assert len(ticks) == 1 and ticks[0].count("tick()") == 1 and 'tic = () => (r.say === "good" && !part && r.whole !== false ? tick() : null);' in ticks[0], ticks
    text = (web / "routine.js").read_text("utf-8")
    assert "tick()" in text
    assert text.count("tick()") == 2 == text.count('r.word === "good" ? tick()') + text.count("r && this.fine(r) ? tick()")
    assert 'fine: r => (r.say === "good" || r.say === "nothing") && !r.off && !r.dry && !r.lost,' in text


@needs
@pytest.mark.parametrize("gone", ["all", "one"])
def test_a_look_at_a_drive_that_is_gone_is_no_count(app, kit, gone):
    """G4 drew a green tick here: the wizard's total is all zeros."""
    choose(app)
    memory.add(past("look", "MASTERS", 1.0, [("failed", "old.tif", "damaged", "")], **{"from": str(kit.folder)}))
    away = kit.lib.with_name("away")
    (kit.lib if gone == "all" else kit.lib / "2025").rename(away)
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: not app.today.busy)
    r = app.today.public()["results"]["MASTERS"]
    assert r["say"] == "part" and r["left_out"][-1]["state"] == "source not found" and len(r["left_out"]) == (2 if gone == "all" else 1)
    m = memory.public()
    assert [o["task"] for o in m["open"]] == ["MASTERS"] and m["runs"][0]["say"] == "part"
    assert waiting() == ["old.tif"]                                               # it was not looked at again: not solved
    away.rename(kit.lib if gone == "all" else kit.lib / "2025")
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: not app.today.busy)
    assert app.today.public()["results"]["MASTERS"]["say"] == "good"
    assert memory.public()["open"] == [] == waiting()


@needs
def test_an_empty_folder_is_not_up_to_date(app, kit):
    (kit.lib / "2027").mkdir()
    write_list(kit.folder / "m1.csv", [(kit.lib / "2027", "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    choose(app)
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: not app.today.busy)
    assert app.today.public()["results"]["MASTERS"]["say"] in ("empty", "part")


@needs
def test_a_wizard_that_is_killed_counts_nothing(app, kit):
    choose(app)
    app.call("look", {"names": ["MASTERS"]})
    until(lambda: app.today.look and app.today.look.row == 1)
    app.today.look.child.p.kill()                                                 # the wizard alone; its script goes with the job
    look = app.today.look
    until(lambda: not app.today.busy, 60)
    assert look.result["say"] == "cut" and look.child.job.running() == 0


@needs
def test_a_look_goes_on_without_its_own_notes(app, kit, monkeypatch):
    """A full system disk, or an error on the way to the page, is no reason to
    end what is running, and never leaves it waiting on a full pipe."""
    choose(app)
    real = open

    def full(f, *a, **k):
        if str(f).endswith("screen.log") and "w" in (a[0] if a else ""):
            raise OSError(28, "No space left on device")
        return real(f, *a, **k)
    monkeypatch.setattr(routine, "open", full, raising=False)
    app.today.start(["MASTERS"])
    monkeypatch.setattr(app.shell, "progress", lambda *a: 1 / 0 if app.today.look and app.today.look.state != "done" else None)
    until(lambda: not app.today.busy)
    assert app.today.look and app.today.look.result["say"] == "good" and app.today.look.result["total"]["todo"] == 3


def test_what_an_older_version_kept(data):
    memory.add(past("look", "M", 1.0, [("failed", "a.tif", "damaged", "")], state="partly"))
    assert waiting() == ["a.tif"] and memory.public()["open"][0]["task"] == "M"
    memory.add(past("look", "M", 2.0, state="ok"))
    assert waiting() == [] == memory.public()["open"]


# --- a conversion ----------------------------------------------------------------------------

class Script:
    """A script in serve mode, as the window sees one."""
    alive, script = True, "x"

    def __init__(self, act):
        self.act = act
        self.child = type("C", (), {"p": type("P", (), {"pid": 1})})

    def job(self, src, out):
        return {"exit": 0, "outputs": [], "error": "", "not_perfect": [], **self.act(src, out)}

    log = said = lambda self: ""

    def close(self):
        pass


def converted(tmp_path, monkeypatch, act):
    from test_gui_tiff import item
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))        # (a run notes there what it is making)
    f = tmp_path / "in" / "a.tif"
    f.parent.mkdir()
    f.write_bytes(b"x")
    p = convert.Plan([item(f)], "masters", {}, str(tmp_path / "out"))
    monkeypatch.setattr(engine, "Serve", lambda *a, **k: Script(act))
    r = convert.Run(p, lambda ev: None)
    r.wait(20)
    return r


def test_a_file_that_came_from_elsewhere_is_no_success(tmp_path, monkeypatch):
    def act(src, out):
        Path(out, "a.jxl").write_bytes(b"another program's")
        return {}                                                                 # the script saw it there, and left it
    r = converted(tmp_path, monkeypatch, act)
    assert not r.ok and len(r.skipped) == 1 and not r.outputs


def test_a_photo_that_failed_and_left_a_file_is_not_solved_by_it(tmp_path, monkeypatch, data):
    def act(src, out):
        Path(out, "a.jxl").write_bytes(b"half")
        return {"exit": 1, "error": "it broke", "outputs": ["a.jxl"]}
    r = converted(tmp_path, monkeypatch, act)
    assert len(r.failed) == 1 and not r.ok
    memory.add(memory.of_convert(r))
    assert waiting() == ["a.tif"]


def test_folders_that_could_not_be_read_are_said(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    import tifffile
    import numpy as np
    for d in ("a", "b"):
        (tmp_path / "in" / d).mkdir(parents=True)
        tifffile.imwrite(tmp_path / "in" / d / "x.tif", np.zeros((8, 8, 3), np.uint16), photometric="rgb")
    real, hold = os.scandir, threading.Event()

    def scan(f):
        hold.wait(20)
        if str(f).endswith("b"):
            raise PermissionError(13, "Access is denied")
        return real(f)
    monkeypatch.setattr(os, "scandir", scan)
    from gui import shell
    a = server.App(shell.NoShell())
    try:
        a.about_known.wait(60)
        a.open_paths([str(tmp_path / "in")])
        with pytest.raises(server.Problem) as e:                                  # it would do a part and call it all
            a.call("run", {"task": "masters", "kinds": ["tiff"], "opts": {}})
        assert e.value.key == "err.scanning"
        hold.set()
        until(lambda: a.col.done)
        assert a.call("plan", {"task": "masters", "kinds": ["tiff"]})["unread"] == 1
        a.call("run", {"task": "masters", "kinds": ["tiff"], "opts": {}})
        until(lambda: not a.run.busy)
        until(lambda: memory.public()["runs"])                                    # (it is written an instant after the end)
        assert a.run.public()["unread"] == 1 and memory.public()["runs"][0]["unread"] == 1
    finally:
        hold.set()
        a.close()
