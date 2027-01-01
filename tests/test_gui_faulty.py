"""When a run says that this computer may be at fault (gui/faulty.py): the words are those of the logs of 26 December 2026.

| what failed                                                           | said          |
|---|---|
| three photos of two kinds or more, by the check of what was written   | yes           |
| three of one kind; two of two kinds                                   | no            |
| damaged originals, however many; checks that could not be made        | no            |
| a TIFF that could be read, and not a moment later                     | yes, by name  |
| the same photos as in an earlier run                                  | no            |
"""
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

from test_gui_lanes import photos, until
from test_gui_pace_page import page  # noqa: F401
from test_gui_pace_page import pytestmark as browser
from test_gui_routine import app, counted, go, play  # noqa: F401

from gui import convert, faulty, fits, memory

LOSSY = "round-trip verification FAILED on page 0: mean ratio 1.000, PSNR 38.9 dB, but a part of the picture is not the same (its worst part 18.9 dB, below the 23.0 dB floor of a part)"
PNG = "the pixel check failed (the JXL is not this picture: a lossless JXL that does not decode to the same pixels): the source is kept"
OWN = "the new JXL fails its own integrity record: its picture data does not match its integrity record"
BACK = "djxl: Failed to decode image | Error: could not decode losslessly to JPEG. | jbrd reconstruction failed"
TWICE = "round-trip verification FAILED on page 0: could not verify: libdeflate_zlib_decompress returned 'LIBDEFLATE_BAD_DATA'"
CUT = "the TIFF is damaged or cut short (page 1: strip/tile 3 does not inflate (Error -3 while decompressing data: incorrect data check))"
UNSURE = "round-trip verification FAILED on page 0: could not verify: djxl was stopped after 900 s"
f = lambda name, why, key="": {"file": "D:\\in\\" + name, "why": why, "key": key}
A, B, C, D = f("a.tif", LOSSY), f("b.png", PNG), f("c.jpg", BACK, "fail.unproven"), f("d.png", OWN)


@pytest.mark.parametrize("rows,said", [
    ([A, B, C], {"n": 3}), ([A, B, C, D, f("e.tif", CUT)], {"n": 4}), ([A, B, f("c.jpg", "MD5 FAIL (output deleted)", "fail.unproven")], {"n": 3}),
    ([A, B], None), ([], None), ([A, f("a2.tif", LOSSY), f("a3.TIFF", LOSSY)], None),                   # too few; one kind
    ([A, B, f("c.jpg", "no proof in the log", "fail.unproven")], None),                                  # nobody compared it
    ([A, B, f("c.jpg", "Error writing to C:\\x: no space left", "fail.unproven")], None),
    ([f(f"{k}.{e}", CUT) for k in range(9) for e in ("tif", "png")], None), ([A, B, f("e.tif", UNSURE)], None),
    ([A, B, f("m.jxl", "MD5 FAIL (output deleted)")], None),                                             # an archive that may be damaged for years
    ([f("m.tif", TWICE)], {"a": "m.tif"}), ([A, B, f("m.tif", TWICE)], {"n": 3}), ([A, A, B], None),     # one photo is one, in however many steps it failed
])
def test_the_rule(rows, said):
    assert faulty.of(rows) == said


def test_what_failed_before_is_the_photo():
    assert faulty.of([A, B, C], [{"items": [dict(B, file="d:\\IN\\B.png")]}]) is None
    assert faulty.of([A, B, C, D], [{"items": [B]}]) == {"n": 3}
    assert faulty.of([A, B, C], [{"items": [f("a.tif", "the disk is full"), {"why": LOSSY}]}]) == {"n": 3}
    assert faulty.of([f("m.tif", TWICE)], [{"items": [f("m.tif", TWICE)]}]) is None


def test_the_words_are_still_those_of_the_scripts():
    has = lambda n, s: s in (ROOT / n).read_text("utf-8")
    assert has("jxl_tiff_encoder.py", 'f"round-trip verification FAILED on page "') and has("jxl_recompressor.py", 'f"round-trip verification failed: ')
    assert re.search(r'_NO_VERDICT = \("could not verify", "the check itself failed", "source page "\)', (ROOT / "jxl_tiff_encoder.py").read_text("utf-8"))
    assert has("jxl_jpeg_transcoder.py", 'f"the pixel check failed (') and has("jxl_photo_common.py", 'f"the new JXL fails its own integrity record: ') and has("jxl_jpeg_transcoder.py", "MD5 FAIL")


def test_at_the_end_of_a_conversion(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(fits, "free", lambda: (80 << 30, 80 << 30))
    items = photos(tmp_path / "in", 4)
    for i, end in zip(items, (".png", ".tif", ".jpg", ".tif")):                        # (only the name says here what it is)
        i.path = i.path[:-4] + end
        Path(i.path).write_bytes(b"x")
        i.size, i.date = 1, os.stat(i.path).st_mtime_ns
    why = dict(zip([i.id for i in items], (PNG, LOSSY, PNG)))
    monkeypatch.setattr(convert.Run, "_make", lambda run, s, l, it, *a: run._fail(it, why[it.id], "") if it.id in why else run.ok.append(it.id))

    def run():
        r = convert.Run(convert.Plan(items, "masters", {"d": 0.1, "lanes": 2, "verify": False}, str(tmp_path / "out")), lambda e: None)
        until(lambda: not r.busy, 40)
        return r
    r = run()
    assert len(r.failed) == 3 and r.public()["faulty"] == {"n": 3}
    memory.add(memory.of_convert(r))
    assert run().public()["faulty"] is None                                            # the same ones again: it is they


@pytest.mark.parametrize("d,scan,treat,above", [(0.1, None, "", False), (0.2, None, "", False), (0.3, None, "", False), (0.31, None, "", True), (0.5, None, "", True), (0.5, 0, "scan", False), (0, 0.5, "scan", True), (0, 0.5, "", False)])
def test_whether_a_run_makes_masters(tmp_path, monkeypatch, d, scan, treat, above):
    """(convert.py: above_any) What the page and History call it."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(fits, "free", lambda: (80 << 30, 80 << 30))
    items = photos(tmp_path / "in", 2)
    items[1].treat = treat
    p = convert.Plan(items if above == bool(d) or not d else items[1:], "masters", {"d": d, "scan": scan, "verify": False}, str(tmp_path / "out"))
    assert p.public()["above_any"] is above
    monkeypatch.setattr(convert.Run, "_make", lambda run, s, l, it, *a: run.ok.append(it.id))
    r = convert.Run(p, lambda e: None)
    until(lambda: not r.busy, 40)
    assert r.public()["above_any"] is above
    memory.add(memory.of_convert(r))
    old = {k: v for k, v in memory.runs()[0].items() if k not in ("above_any", "id")}       # as an older version wrote it: by its distance alone
    memory.add(old)
    assert [x["above_any"] for x in memory.public()["runs"]] == [d > 0.3 or (scan or 0) > 0.3, above]          # (the newest first)


def test_two_borders_that_are_not_one(tmp_path, monkeypatch):
    """Up to 0.3 it is called a master; only up to 0.1 may it stand for its TIFF, as the scripts have it. What an older version
    noted by a border of 0.1 is called by today's."""
    import importlib
    import re
    from pathlib import Path

    from gui import aside, compare
    assert (convert.MASTERS, convert.FREES) == (0.3, 0.1) and aside.MASTER == convert.FREES == importlib.import_module("jxl_tiff_encoder").MASTER_MAX_DISTANCE
    core = (Path(convert.__file__).parent / "web/core.js").read_text("utf-8")
    assert re.search(r"const MASTER = ([\d.]+), FREES = ([\d.]+);", core).groups() == ("0.3", "0.1") and convert.DEFAULTS["masters"]["d"] == 0.1
    assert convert.MASTERS in compare.STOPS and 0.2 not in compare.STOPS + compare.REDUCED
    items = photos(tmp_path / "in", 1)
    for d, word, free in ((0, False, False), (0.1, False, False), (0.11, False, True), (0.2, False, True), (0.3, False, True), (0.31, True, True)):
        p = convert.Plan(items, "masters", {"d": d, "verify": False}, str(tmp_path / "out"))
        assert (p.above_any, p.past_free) == (word, free), d
        assert aside.kind_of({"dest": "jxl", "origin": "tiff", "distance": d}) == ("" if free else "tiff")
    rec = lambda said, **o: memory._copies({"task": "masters", "opts": o, **({} if said is None else {"above_any": said})})
    assert [rec(True, d=0.2), rec(True, d=0.5), rec(False, d=0.5, scan=0), rec(None, d=0.2), rec(None, d=0.5), rec(True, d=0.1, scan=None), rec(True, d=0, scan=0.5), rec(True, d=0.1, scan=0.2)] == \
        [False, True, False, False, True, True, True, False]


def test_at_the_end_of_a_sync(app, play):  # noqa: F811
    counted(app, play)
    items = [["pixels", x["file"], x["why"]] for x in (A, B, f("c.jpg", "MD5 FAIL (output deleted) | c.jpg"))]
    play.play(MASTERS={"rows": [["ok", 2, 0, 0, 0, 3]], "exit": 1, "items": items})
    assert go(app)["faulty"] == {"n": 3}
    assert go(app)["faulty"] is None


@browser
def test_the_page_says_it_without_a_fright(page):  # noqa: F811
    run = {"state": "done", "total": 9, "done": 9, "proven": 0, "lanes": 1, "asked": 1, "ok": 6, "failed_n": 0, "skipped_n": 0, "kept_n": 0, "active": [], "last": [], "left": None, "spent": 3,
           "in": 5e6, "out": 1e6, "progress": 1, "cancelled": False, "task": "masters", "folder": "D:\\x", "opts": {"d": 0.1}, "need": 0, "failed": [], "notes": [], "kept": [], "skipped": [], "unfit": [], "exists_n": 0,
           "full": None, "lost": False, "away": "", "unread": 0, "capped": False, "notfor_n": 0, "not_started": 0}
    for lang, x, says in (("en", {"n": 3}, "Your originals were not touched. But 3 photos of different kinds"), ("pt", {"a": "m.tif"}, "m.tif abriu bem na primeira leitura"), ("en", None, None)):
        page.js(f"language('{lang}'); Convert.run = {json.dumps({**run, 'faulty': x})}; Convert.showSetup = false; go('convert'); Convert.result()")
        said = page.js("$('#cv .faulty')?.textContent")
        assert says in said if says else said is None
    page.js("Convert.run = null; Convert.showSetup = true; language('en'); go('photos')")
