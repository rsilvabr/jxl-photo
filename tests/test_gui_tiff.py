"""JXL back to TIFF (gui/): only by the decoder, into a folder of its own,
never beside a master, never over anything."""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, library, paths, server, shell  # noqa: E402

needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))), reason="needs the tools")


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    yield a
    a.close()


def item(path, n="1"):
    return library.Item(n, str(path), "", 1)


def group(*files, name="a.tif", state="", main="1"):
    return {"files": [str(f) for f in files], "name": name, "state": state, "copy": False, "jpeg": False,
            "main": main}


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.01)


# --- where it goes ----------------------------------------------------------------

def test_a_folder_of_its_own(app, tmp_path, monkeypatch):
    d = tmp_path / "Kyoto"
    d.mkdir()
    (d / "a.jxl").write_bytes(b"x")
    app.open_paths([str(d)])
    assert convert.default_out(app.col, "tiff") == str(tmp_path / "Kyoto - TIFFs")
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(d), raising=False)       # the masters' own
    assert app.call("out", {"task": "tiff"})["out"] == str(d / "Kyoto - TIFFs")
    assert app.call("out", {"task": "masters"})["out"] == str(d)


def test_never_beside_its_master(tmp_path):
    f = tmp_path / "a.jxl"
    f.write_bytes(b"x")
    p = convert.Plan([item(f)], "tiff", {}, str(tmp_path), {"1": group(f)})
    assert not p.todo and p.notfor[0][1] == "why.beside"
    other = tmp_path / "other"                                       # another JXL of its name lies there
    other.mkdir()
    (other / "A.JXL").write_bytes(b"y")
    p = convert.Plan([item(f)], "tiff", {}, str(other), {"1": group(f)})
    assert not p.todo and p.notfor[0][1] == "why.beside"


@pytest.mark.parametrize("there", ["a.tif", "A.TIF", "a.tiff"])
def test_a_tiff_that_is_there_is_left_alone(tmp_path, there):
    f = tmp_path / "a.jxl"
    f.write_bytes(b"x")
    out = tmp_path / "out"
    out.mkdir()
    (out / there).write_bytes(b"the original")
    i, s = item(f), f.stat()
    i.size, i.date = s.st_size, s.st_mtime_ns
    p = convert.Plan([i], "tiff", {}, str(out), {"1": group(f)})
    assert not p.todo and p.exists == [i] and not p.old                # (whether it holds this very photo: tests/test_gui_held.py)


def test_what_does_not_fit_is_named(tmp_path):
    it = [item(tmp_path / n, str(i)) for i, n in enumerate(("a.tif", "b.jxl", "c.jxl", "d.jxl"))]
    p = convert.Plan(it, "tiff", {}, str(tmp_path / "out"),
                     {"1": group(tmp_path / "b.jxl", name="b.tif", main="1", state="mixed"),
                      "3": group(tmp_path / "d.jxl", name="d.tif", main="3")})
    assert [w for _, w in p.notfor] == ["why.not_jxl", "why.mixed", "why.marks"]
    assert [n for _, _, n in p.todo] == ["d.tif"]
    assert convert.Plan(it, "tiff", {}, str(tmp_path / "out")).public()["reading"]          # not known yet


def test_only_the_known_kinds():
    assert convert.clean_options("tiff", {"kind": "--overwrite", "d": 3}) == {"bits": 0, "pack": "", "preview": "", "lanes": convert.lanes_default()}
    assert engine.decoder_opts() == ["--mode", "0", "--workers", "1"]          # full quality needs no option


def test_a_disk_is_never_filled(app, tmp_path, monkeypatch):
    f = tmp_path / "a.jxl"
    f.write_bytes(b"x")
    p = convert.Plan([item(f)], "tiff", {}, str(tmp_path / "out"), {"1": group(f)})
    monkeypatch.setattr(convert, "room", lambda d: 100 << 20)
    monkeypatch.setattr(engine, "Serve", lambda *a, **k: pytest.fail("the decoder was started"))
    r = convert.Run(p, lambda ev: None)
    r.wait(20)
    assert "no space left" in r.failed[0]["why"] and not (tmp_path / "out" / "a.tif").exists()


# --- for real ------------------------------------------------------------------------

def encode(app, folder, d=0):
    app.open_paths([str(folder)])
    until(lambda: app.col.done)
    app.about_known.wait(60)
    app.call("run", {"task": "masters", "kinds": ["tiff"], "opts": {"d": d, "e": 1}})
    app.run.wait(120)
    r = app.run.public()
    assert not r["failed_n"], r
    return Path(r["folder"])


def back(app, folder, **opts):
    app.open_paths([str(p) for p in folder] if isinstance(folder, list) else [str(folder)])
    until(lambda: app.col.done)
    app.call("plan", {"task": "tiff", "kinds": ["jxl"], "opts": opts})
    until(lambda: app.col.tiffs is not None)
    assert not app.col.tiffs_error, app.col.tiffs_error
    plan = app.call("plan", {"task": "tiff", "kinds": ["jxl"], "opts": opts})
    if plan["todo"]:
        app.call("run", {"task": "tiff", "kinds": ["jxl"], "opts": opts})
        app.run.wait(120)
    return plan, app.run.public()


def photo(seed=1, shape=(300, 400, 3), kind=np.uint16):
    return np.random.default_rng(seed).integers(0, np.iinfo(kind).max, shape, kind)


def sums(folder):
    return {f: hashlib.sha256(f.read_bytes()).hexdigest() for f in Path(folder).rglob("*") if f.is_file()}


@needs
def test_the_first_tiffs_pixels_come_back(app, tmp_path):
    d = tmp_path / "写真 [a] 100%"
    (d / "sub").mkdir(parents=True)
    tifffile.imwrite(d / "one.tif", photo(1), photometric="rgb", software="Capture One")
    tifffile.imwrite(d / "sub" / "two.tif", photo(2), photometric="rgb", software="Capture One")
    with tifffile.TiffWriter(d / "scan.tif") as t:                     # two pages: two JXLs, one TIFF
        t.write(photo(3), photometric="rgb", software="SilverFast")
        t.write(photo(4, (300, 400)), photometric="minisblack")
    masters = encode(app, d)
    assert sorted(f.name for f in masters.rglob("*.jxl")) == ["one.jxl", "scan.jxl", "scan_page1.jxl", "two.jxl"]
    before = sums(d) | sums(masters)
    plan, r = back(app, masters)
    assert (plan["todo"], plan["tiff"]["scans"], plan["notfor_n"]) == (3, 1, 0)
    assert (r["ok"], r["failed_n"]) == (3, 0), r
    out = Path(r["folder"])
    assert out == masters.parent / f"{masters.name} - TIFFs"
    assert sorted(f.relative_to(out).as_posix() for f in out.rglob("*") if f.is_file()) == \
        ["one.tif", "scan.tif", "sub/two.tif"]
    for n in ("one.tif", "sub/two.tif", "scan.tif"):
        a, b = tifffile.TiffFile(d / n), tifffile.TiffFile(out / n)
        with a, b:
            for p, q in zip(a.pages, b.pages):
                assert np.array_equal(p.asarray(), q.asarray()) and q.dtype == p.dtype, n
            assert n != "scan.tif" or len(b.pages) == 2
    assert before == sums(d) | sums(masters)                          # only read
    made = sums(out)
    plan, _ = back(app, masters)                                      # and again: nothing is redone
    assert plan["todo"] == 0 and plan["exists_n"] == 3 and made == sums(out)


@needs
def test_a_page_that_is_missing_is_said(app, tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    with tifffile.TiffWriter(d / "scan.tif") as t:
        t.write(photo(3), photometric="rgb", software="SilverFast")
        t.write(photo(4, (300, 400)), photometric="minisblack")
    masters = encode(app, d)
    plan, _ = back(app, [masters / "scan.jxl"])                       # picked alone: its page lies beside it
    assert plan["tiff"]["short_n"] == 0 and plan["tiff"]["scans"] == 1
    moved = tmp_path / "alone"
    moved.mkdir()
    (moved / "scan.jxl").write_bytes((masters / "scan.jxl").read_bytes())
    plan, r = back(app, moved)
    assert plan["tiff"]["short_n"] == 1
    assert r["ok"] == 1 and r["notes"][0]["key"] == "why.short"


@needs
def test_there_is_no_reduced_kind(app, tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    tifffile.imwrite(d / "a.tif", photo(1), photometric="rgb", software="Capture One")
    masters = encode(app, d)
    _, r = back(app, masters, kind="8bit")
    assert r["ok"] == 1 and r["opts"] == {"bits": 0, "pack": "", "preview": "", "lanes": r["opts"]["lanes"]}
    assert tifffile.imread(Path(r["folder"]) / "a.tif").dtype == np.uint16


@needs
def test_a_scan_names_its_masters_as_its_source(app, tmp_path):
    """Its pages went through a passing folder once, and the TIFF named that
    one: a later run over the masters then refused it."""
    d = tmp_path / "p"
    d.mkdir()
    for n in ("scan", "other"):
        with tifffile.TiffWriter(d / f"{n}.tif") as t:
            t.write(photo(3), photometric="rgb", software="SilverFast")
            t.write(photo(4, (300, 400)), photometric="minisblack")
    tifffile.imwrite(d / "one.tif", photo(1), photometric="rgb", software="Capture One")
    masters = encode(app, d)
    plan, r = back(app, [masters / "scan.jxl"])                       # one scan of a folder that holds more
    assert (plan["todo"], r["ok"], r["failed_n"]) == (1, 1, 0), r
    out = Path(r["folder"])
    assert [f.name for f in out.rglob("*.tif")] == ["scan.tif"]
    again = subprocess.run(paths.script_command(engine.DECODER) + [str(masters), str(out), "--mode", "0", "--sync",
                                                                   "--workers", "1", "--summary-json"],
                           capture_output=True, text=True, encoding="utf-8", env=paths.child_env())
    s = json.loads(again.stdout.split("##JXLSUM## ")[1].splitlines()[0])
    assert (s["ok"], s["skipped"], s["errors"]) == (2, 1, 0) and "KEEP" not in again.stdout, again.stdout


@needs
@pytest.mark.skipif(not paths.tool("magick"), reason="needs magick")
def test_a_photo_the_script_leaves_alone_is_shown_with_its_reason(app, tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    y, x = np.mgrid[0:400, 0:500]
    tifffile.imwrite(d / "a.tif", np.stack([x * 100, y * 120, (x + y) * 60], -1).astype(np.uint16),
                     photometric="rgb", software="Capture One")
    masters = encode(app, d, d=2)
    app.open_paths([str(masters)])
    until(lambda: app.col.done)
    app.call("run", {"task": "srgb", "kinds": ["jxl"], "opts": {"format": "jxl", "d": 1}})
    app.run.wait(60)
    r = json.loads(json.dumps(app.run.public()))
    assert (r["ok"], r["failed_n"], r["kept_n"], r["done"]) == (0, 0, 1, 1)
    assert "already lossy at d=2.0" in r["kept"][0]["why"]
