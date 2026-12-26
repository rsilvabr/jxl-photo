"""Lossless JPEG both ways (gui/): packed and taken out by the transcoder only,
into folders of their own, and "the very same file" only on its word."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from gui import convert, engine, library, memory, paths, server, shell  # noqa: E402

needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))), reason="needs the tools")


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    yield a
    a.close()


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.01)


def picture(seed, shape=(240, 320, 3)):
    y, x = np.mgrid[0:shape[0], 0:shape[1]]
    a = np.stack([x * 255 // shape[1], y * 255 // shape[0], (x * y + seed * 40) % 256], -1).astype(np.uint8)
    return a if len(shape) == 3 else np.ascontiguousarray(a[..., 0])


def sums(folder):
    return {f.relative_to(folder).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in Path(folder).rglob("*") if f.is_file()}


def go(app, folder, task, kinds, **opts):
    app.open_paths([str(folder)])
    until(lambda: app.col.done)
    app.about_known.wait(60)
    q = {"task": task, "kinds": kinds, "opts": opts}
    plan = app.call("plan", q)
    if plan["todo"]:
        app.call("run", q)
        app.run.wait(120)
    return plan, app.run.public() if app.run else None


def test_the_commands_never_choose_by_themselves():
    """The script's automatic choice would make a lossy JPEG of a master."""
    assert "--force-transcode" in engine.jpeg_back_opts() and "--decode" in engine.jpeg_back_opts()
    assert "--force-transcode" in engine.jpeg_master_opts(7)
    for c in (engine.jpeg_back_opts(), engine.jpeg_master_opts(7)):
        assert engine.check(c) and "--force-convert" not in c and "--no-verify" not in c and "--no-md5" not in c


def test_what_cannot_come_back_is_told_apart_before(tmp_path):
    it = []
    for n, treat in (("a.jxl", "jpeg"), ("b.jxl", "pixels"), ("c.jxl", "unread"), ("d.jpg", "")):
        i = library.Item(n, str(tmp_path / n), "", 1)
        i.treat = treat
        it.append(i)
    p = convert.Plan(it, "jpeg", {}, str(tmp_path / "out"))
    assert [n for _, _, n in p.todo] == ["a.jpg"]
    assert [w for _, w in p.notfor] == ["why.no_jpeg", "why.marks", "why.not_jxl"]
    it[0].treat = ""                                                   # not looked into yet
    assert convert.Plan(it, "jpeg", {}, str(tmp_path / "out")).public()["reading"]


@pytest.mark.parametrize("there", ["a.jpg", "A.JPG", "a.jpeg"])
def test_a_jpeg_that_is_there_is_left_alone(tmp_path, there):
    f = tmp_path / "a.jxl"
    f.write_bytes(b"x")
    i = library.Item("1", str(f), "", 1, f.stat().st_mtime_ns)
    i.treat = "jpeg"
    out = tmp_path / "out"
    out.mkdir()
    (out / there).write_bytes(b"mine")
    p = convert.Plan([i], "jpeg", {}, str(out))
    assert not p.todo and p.exists == [i]


def test_never_beside_its_jxl(tmp_path):
    (tmp_path / "a.jxl").write_bytes(b"x")
    i = library.Item("1", str(tmp_path / "a.jxl"), "", 1)
    i.treat = "jpeg"
    p = convert.Plan([i], "jpeg", {}, str(tmp_path))
    assert not p.todo and p.notfor[0][1] == "why.beside_jpeg"


@needs
def test_there_and_back_byte_for_byte(app, tmp_path):
    d = tmp_path / "写真 [a] 100%"
    (d / "sub").mkdir(parents=True)
    (d / "one.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(1), level=90) + b"something after the end")
    (d / "two.JPEG").write_bytes(imagecodecs.jpeg8_encode(picture(2), level=60))
    (d / "sub" / "grey.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(3, (240, 320)), level=80))
    (d / "png.jpg").write_bytes(imagecodecs.png_encode(picture(4)))     # not a JPEG, whatever its name
    before = sums(d)
    plan, r = go(app, d, "pack", ["jpeg"])
    assert r["ok"] == r["proven"] == 3, r
    assert r["failed_n"] + plan["notfor_n"] == 1
    assert [w["name"] for w in memory.public()["wait"]] == ["png.jpg"]  # said before, and remembered
    packed = Path(r["folder"])
    assert packed == d.parent / f"{d.name} - JPEGs as JXL"
    assert sums(d) == before and not list(packed.rglob("*.jpg"))
    # among them a master, which holds no JPEG
    (packed / "master.jxl").write_bytes(imagecodecs.jpegxl_encode(picture(5).astype(np.uint16) * 257, lossless=True))
    held = sums(packed)
    plan, r = go(app, packed, "jpeg", ["jxl"])
    assert plan["todo"] == 3 and [(n["name"], n["why"]) for n in plan["notfor"]] == [("master.jxl", "why.no_jpeg")]
    assert r["ok"] == r["proven"] == 3 and not r["notes"], r
    out = Path(r["folder"])
    assert out == packed.parent / f"{packed.name} - JPEGs"
    got = sums(out)
    assert got == {"one.jpg": before["one.jpg"], "two.jpg": before["two.JPEG"], "sub/grey.jpg": before["sub/grey.jpg"]}
    assert sums(packed) == held
    plan, _ = go(app, packed, "jpeg", ["jxl"])                         # and again: nothing is redone
    assert plan["todo"] == 0 and plan["exists_n"] == 3 and sums(out) == got


@needs
def test_no_record_is_no_proof(app, tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "a.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(1), level=90))
    (d / "b.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(2), level=90))
    _, r = go(app, d, "pack", ["jpeg"], verify=False)
    assert r["ok"] == 2 and r["proven"] == 0                          # nobody took it out again: nothing is claimed
    packed = Path(r["folder"])
    (packed / "checksums.md5").unlink()
    _, r = go(app, packed, "jpeg", ["jxl"])
    assert (r["ok"], r["proven"], r["failed_n"]) == (2, 0, 0) and {n["key"] for n in r["notes"]} == {"why.unproven"}


@needs
def test_another_jpeg_than_the_record_is_not_kept(app, tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    for n in ("a", "b"):
        (d / f"{n}.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(ord(n)), level=90))
    _, r = go(app, d, "pack", ["jpeg"])
    packed = Path(r["folder"])
    (packed / "b.jxl").replace(packed / "a.jxl")                      # a's record, b's picture
    _, r = go(app, packed, "jpeg", ["jxl"])
    assert (r["ok"], r["failed_n"]) == (0, 1) and "MD5" in r["failed"][0]["why"], r
    assert not list(Path(r["folder"]).rglob("*.jpg"))
    assert json.loads(json.dumps(r))


@needs
def test_a_pack_that_does_not_come_back_is_said(app, tmp_path, monkeypatch):
    d = tmp_path / "p"
    d.mkdir()
    (d / "a.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(1), level=90))
    monkeypatch.setattr(engine.Serve, "said", lambda s: "OK (no MD5 stored)")
    _, r = go(app, d, "pack", ["jpeg"])
    assert (r["ok"], r["proven"], r["failed_n"]) == (0, 0, 1) and r["failed"][0]["key"] == "fail.unproven"
    assert (d / "a.jpg").exists()


@needs
def test_what_a_file_says_about_itself(app, tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    tifffile.imwrite(d / "a.tif", picture(1).astype(np.uint16) * 257, photometric="rgb", software="Capture One")
    (d / "b.jpg").write_bytes(imagecodecs.jpeg8_encode(picture(2), level=90))
    _, r = go(app, d, "masters", ["tiff", "jpeg"], d=0.1)
    assert r["ok"] == 2 and r["proven"] == 1, r                       # the JPEG among them is checked too
    app.open_paths([r["folder"]])
    until(lambda: app.col.done)
    by = {i.name: i.id for i in app.col.items}
    a, b = (app.call("what", {"id": by[n]}) for n in ("a.jxl", "b.jxl"))
    assert (a["jpeg"], a["distance"], a["effort"], a["generations"], a["copy"], a["ours"]) == (False, 0.1, 7, 1, "", True)
    assert b["jpeg"] is True
    assert app.call("what", {"id": by["a.jxl"]})["state"] == "ok"
