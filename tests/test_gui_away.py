"""A drive that goes away in the middle of a conversion: pulled out, a card taken from its reader, a share that is lost
(gui/work.py: away, gui/convert.py: _drive_gone). For Sync: tests/test_gui_routine.py.

| what fails                                           | what follows                                                        |
|---|---|
| a photo, and its drive or that of its result is gone | the run ends; it and all that wait are not begun, none is "failed"  |
| the same for all that were at work                   | the same; what may lie there of them stays noted                    |
| a photo, and both drives are there                   | it failed, and the others go on                                     |
| the drive is there again, the next run               | what lies there half made goes, and the rest is made                |
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from test_gui_lanes import photos, until
from test_gui_pace_page import page  # noqa: F401
from test_gui_pace_page import pytestmark as browser

from gui import begun, convert, fits, memory, work


@pytest.fixture(autouse=True)
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(fits, "free", lambda: (80 << 30, 80 << 30))
    monkeypatch.setattr(begun.others, "at_work", list)                           # (other scripts at work on this computer put the sweep off)


def error(number):
    return OSError(22, "no", "x", number)


@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_which_answer_of_windows_is_which(tmp_path, monkeypatch):
    here = os.path.splitdrive(str(tmp_path))[0].upper()
    free = next(f"{c}:" for c in "YXWVUTSRQP" if not os.path.exists(f"{c}:\\"))
    assert work.away([tmp_path, tmp_path / "not there"]) == "" and work.away([]) == ""
    assert work.away([tmp_path, f"{free}\\photos\\a.tif", "Q:\\"]) == free
    asked, real = [], os.stat
    for number, there in ((5, True), (32, True), (2, False), (3, False), (21, False), (53, False), (64, False), (67, False), (1167, False)):      # no right to look, in use; not found, no card, the network
        monkeypatch.setattr(os, "stat", lambda p, *a, number=number, **k: (asked.append(p), (_ for _ in ()).throw(error(number)))[1] if str(p).upper().startswith(here) else real(p, *a, **k))
        assert (work.away([str(tmp_path)]) == "") is there, number
    assert set(asked) == {here + "\\"}                                              # one look at the drive, none at the photos


def test_the_run_ends_and_nothing_failed(tmp_path, monkeypatch):
    items, gone, at, half = photos(tmp_path / "in", 9), [], [], threading.Barrier(3, timeout=20)
    made = []

    def make(run, serves, lane, it, folder, names, missing, every):
        n = len(at)
        at.append(it.id)
        if n >= 3:                                   # three are done; the next three are at work when it goes
            half.wait()
            gone.append(1)
            (Path(folder) / f"{'0' * 31}{n}_{names[0]}.tmp").write_bytes(b"half")
            if n == 4:
                raise OSError("the device is not ready")
            return run._fail(it, "Error opening file", "")
        Path(folder, names[0]).write_bytes(b"whole")
        made.append(it.id)
        run.ok.append(it.id)
        run.outputs[it.id] = names[0]
    monkeypatch.setattr(convert.Run, "_make", make)
    asked = []
    monkeypatch.setattr(work, "away", lambda places: (asked.append(places), "Y:" if gone else "")[1])
    out = tmp_path / "out"
    r = convert.Run(convert.Plan(items, "masters", {"d": 0.5, "lanes": 3}, str(out)), lambda e: None)
    until(lambda: not r.busy, 40)
    x = r.public()
    assert (x["ok"], x["failed_n"], x["not_started"], x["away"], x["cancelled"], x["lost"], x["full"]) == (3, 0, 6, "Y:", True, False, None)
    assert asked and {str(p) for l in asked for p in l} <= {i.path for i in items} | {str(out)}
    assert {i.id for i, _, _ in r.queue} == {i.id for i in items} - set(made) and len(at) == 6      # each once, and none more was tried
    h = memory.of_convert(r)
    assert (h["ok"], h["failed"], h["left"], h["items"]) == (3, 0, 6, [])
    assert len(list(out.glob("*.tmp"))) == 3 and len(list(begun.place().glob("w*.json"))) == 1      # what is half made has not the name of a photo, and stays noted
    # Connected again.
    gone.clear()
    monkeypatch.setattr(convert.Run, "_make", lambda run, serves, lane, it, folder, names, *a: (Path(folder, names[0]).write_bytes(b"whole"), run.ok.append(it.id), run.outputs.update({it.id: names[0]})))
    time.sleep(1.1)
    r = convert.Run(convert.Plan(items, "masters", {"d": 0.5, "lanes": 3}, str(out)), lambda e: None)
    until(lambda: not r.busy, 40)
    assert not r.failed and not r.away and len(r.ok) + len(r.skipped) == 9
    assert sorted(f.name for f in out.iterdir()) == sorted(f"p{n:02}.jxl" for n in range(9)) and not list(begun.place().glob("w*.json"))


def test_a_photo_that_fails_by_itself_ends_nothing(tmp_path, monkeypatch):
    items = photos(tmp_path / "in", 4)
    monkeypatch.setattr(convert.Run, "_make", lambda run, s, l, it, *a: run._fail(it, "the TIFF is damaged", "") if it is items[1] else run.ok.append(it.id))
    r = convert.Run(convert.Plan(items, "masters", {"d": 0.5, "lanes": 2}, str(tmp_path / "out")), lambda e: None)
    until(lambda: not r.busy, 40)
    x = r.public()
    assert (x["ok"], x["failed_n"], x["not_started"], x["away"], x["cancelled"]) == (3, 1, 0, "", False)


@pytest.mark.parametrize("lang,says", [("en", "Drive Y is not there any more"), ("pt", "O disco Y não está mais lá")])
@browser
def test_the_page_says_which_drive_and_what_to_press(page, lang, says):  # noqa: F811
    run = {"state": "done", "total": 9, "done": 3, "proven": 0, "lanes": 1, "asked": 1, "ok": 3, "failed_n": 0, "skipped_n": 0, "kept_n": 0, "active": [], "last": [], "left": None, "spent": 3,
           "in": 5e6, "out": 1e6, "progress": 1, "cancelled": True, "task": "masters", "folder": "Y:\\x", "opts": {"d": 0.1}, "need": 0, "failed": [], "notes": [], "kept": [], "skipped": [], "unfit": [], "exists_n": 0,
           "full": None, "lost": False, "away": "Y:", "unread": 0, "capped": False, "notfor_n": 0, "not_started": 6}
    page.js(f"language('{lang}'); Convert.run = {json.dumps(run)}; Convert.showSetup = false; go('convert'); Convert.result()")
    text = page.js("$('#cv').innerText")
    press = page.js("$$('#cv-panel .foot button').map(b => b.textContent)")[1]
    assert says in text and press in page.js("$('#run-away').textContent") and "6" in text and not page.js("!!$('.fails')")
    page.js("Convert.run = null; Convert.showSetup = true; language('en'); go('photos')")
