"""Round 128 (2.31.3-dev1), #1115: before the only copy of a picture is
replaced in place, the new file is on the disk, not only in the cache (#617's
rule, which held in the delete gates and the move only). For every in-place
rewrite: the recompressor (one file, a group, with and without staging), the
thumbnail refresh, the restamp and the two JPEG-archive repairs. REAL cjxl,
djxl and ExifTool in a hostile folder; the runs are in this process, so the
order of flush and replace can be seen. Every test fails against v2.31.2
(JXLPHOTO_SCRIPTS_UNDER_TEST)."""
import ast
import hashlib
import os
import subprocess
from pathlib import Path

import imagecodecs
import numpy as np
import pytest
import tifffile

import _r128_helpers as h
from _r128_helpers import HOSTILE, needs_tools

STEM = "写真 [1] 5%"
REC = ["--mode", "8", "--distance", "0.5", "--effort", "1", "--on-downgrade", "convert",
       "--on-regeneration", "convert", "--on-unknown", "convert", "--no-keep-smaller",
       "--no-preflight", "--delete-confirm-off", "--workers", "1"]


@pytest.fixture
def place(tmp_path, monkeypatch):
    d = tmp_path / HOSTILE
    d.mkdir()
    (tmp_path / "appdata").mkdir()
    for k, v in {"JXLPHOTO_LOG_DIR": tmp_path / "logs", "APPDATA": tmp_path / "appdata",
                 "JXLPHOTO_JXL_THUMB": "0"}.items():
        monkeypatch.setenv(k, str(v))
    return d


def _main(name, monkeypatch, capsys, *argv):
    capsys.readouterr()
    monkeypatch.setattr("sys.argv", [f"{name}.py", *[str(a) for a in argv]])
    try:
        h.load(name).main()
        rc = 0
    except SystemExit as e:
        rc = e.code or 0
    got = capsys.readouterr()
    return rc, got.out + got.err


def _masters(place, monkeypatch, capsys, pages=1, size=(120, 180)):
    t = place / f"{STEM}.tif"
    with tifffile.TiffWriter(t) as w:
        for i in range(pages):
            w.write(h.picture(i + 1, *size), photometric="rgb", metadata=None)
    h.dated(t, -9999)
    rc, log = _main("jxl_tiff_encoder", monkeypatch, capsys, place, "--mode", "8", "--distance",
                    "0", "--effort", "1", "--no-preflight", "--workers", "1")
    js = sorted(place.glob("*.jxl"))
    assert rc == 0 and len(js) == pages, log[-3000:]
    for j in js:
        h.dated(j, -5000)
    return t, js


def _broken_archive(place, repair):
    """A lossless JPEG archive --repair-jbrd rewrites: its markers taken out
    (v2.0.0-v2.0.3 wrote them), or its metadata laid out again (#562)."""
    tr = h.load("jxl_jpeg_transcoder")
    p = place / "src.jpg"
    p.write_bytes(imagecodecs.jpeg_encode((h.picture(3) >> 8).astype(np.uint8), level=90))
    h.tag(p, "-Make=NIKON", "-XMP-xmp:CreatorTool=Capture One", "-XMP-dc:Title=x")
    j = place / f"{STEM}.jxl"
    subprocess.run(["cjxl", str(p), str(place / "x.jxl"), "--lossless_jpeg=1", "--effort", "1",
                    *(["--compress_boxes=0"] if repair else [])], check=True, capture_output=True)
    (place / "x.jxl").rename(j)
    if repair:
        h.tag(j, "-XMP-dc:Relation+=jxlphoto-src:0123456789abcdef")
    tr.reorder_jxl_boxes(j)
    tr.store_md5_db(j, tr.md5_of_file(p))
    p.unlink()
    h.dated(j, -5000)
    return [j]


CASES = ["one", "one_staging", "group", "group_staging", "thumbnail", "restamp", "repair",
         "relayout"]


def _run(case, place, tmp_path, monkeypatch, capsys, watch):
    """The in-place rewrite of `case`: (exit code, log, its files, their bytes
    before). `watch` is entered right before the run under test."""
    staging = ["--staging", tmp_path / "stg"] if case.endswith("staging") else []
    if case.startswith(("one", "group")):
        _t, js = _masters(place, monkeypatch, capsys, 2 if case.startswith("group") else 1)
        argv = ("jxl_recompressor", place, *REC, *staging)
    elif case == "thumbnail":
        _t, js = _masters(place, monkeypatch, capsys, size=(1500, 2100))
        rc, log = _main("jxl_recompressor", monkeypatch, capsys, place, "--mode", "8",
                        "--refresh-explorer-thumbnails", "--explorer-thumbnail", "off",
                        "--workers", "1")
        assert rc == 0 and "1 removed" in log, log[-3000:]
        argv = ("jxl_recompressor", place, "--mode", "8", "--refresh-explorer-thumbnails",
                "--explorer-thumbnail", "on", "--workers", "1")
    elif case == "restamp":
        _t, js = _masters(place, monkeypatch, capsys)
        z = place.with_name(place.name + " moved")
        place.rename(z)
        js = [z / js[0].name]
        argv = ("jxl_tiff_encoder", z, "--mode", "8", "--restamp-moved")
    else:
        js = _broken_archive(place, case == "repair")
        argv = ("jxl_jpeg_transcoder", place, "--repair-jbrd")
    before = [j.read_bytes() for j in js]
    with monkeypatch.context() as m:
        watch(m, h.load(argv[0]))
        rc, log = _main(argv[0], m, capsys, *argv[1:])
    return rc, log, js, before


def _md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


@needs_tools
@pytest.mark.parametrize("case", CASES)
def test_the_new_bytes_are_flushed_before_the_replace(place, tmp_path, monkeypatch, capsys, case):
    events = []

    def watch(m, mod):
        real_flush, real_replace = mod._flush_to_disk, os.replace

        def flush(p):
            events.append(("flush", _md5(p)))
            return real_flush(p)

        def replace(a, b, **k):
            if str(b).endswith(".jxl") and Path(b).exists():
                events.append(("replace", _md5(a)))
            return real_replace(a, b, **k)
        m.setattr(mod, "_flush_to_disk", flush)
        m.setattr(os, "replace", replace)
    rc, log, js, before = _run(case, place, tmp_path, monkeypatch, capsys, watch)
    assert rc == 0, log[-3000:]
    assert all(j.read_bytes() != b for j, b in zip(js, before)), log[-3000:]
    replaced = [i for i, e in enumerate(events) if e[0] == "replace"]
    assert len(replaced) == len(js), events
    flushed = [e[1] for e in events[:replaced[0]] if e[0] == "flush"]
    for i in replaced:              # in a group: every page before the first swap
        assert events[i][1] in flushed, events
    # The rewrites that keep the file's date still do.
    if case in ("thumbnail", "restamp", "repair", "relayout"):
        import time
        assert js[0].stat().st_mtime < time.time() - 4000


@needs_tools
@pytest.mark.parametrize("case", CASES)
def test_a_flush_that_fails_keeps_the_original(place, tmp_path, monkeypatch, capsys, case):
    """A volume that cannot flush: nothing is replaced in place there."""
    def watch(m, _mod):
        def broken(_fd):
            raise OSError(5, "no flush")
        m.setattr(os, "fsync", broken)
    rc, log, js, before = _run(case, place, tmp_path, monkeypatch, capsys, watch)
    # A layout that could not be changed is a warning, whatever the cause (the
    # archive rebuilds its JPEG as it is); every other rewrite is an error.
    assert rc == (0 if case == "relayout" else 1), log[-3000:]
    assert "could not be flushed to the disk" in log, log[-3000:]
    assert [j.read_bytes() for j in js] == before
    left = [p.name for p in js[0].parent.rglob("*") if p.is_file()
            and p.suffix not in (".tif", ".jxl", ".md5") and p.name != "jxlphoto_not_perfect.txt"]
    assert not left, left
    stg = tmp_path / "stg"
    assert not stg.exists() or not [p for p in stg.rglob("*") if p.is_file()]
    if case == "repair":            # A-086: no line names bytes that did not arrive
        tr = h.load("jxl_jpeg_transcoder")
        assert len((js[0].parent / tr.CHECKSUMS_FILENAME).read_text(
            encoding="utf-8").strip().splitlines()) == 1


@needs_tools
def test_one_page_that_cannot_be_flushed_holds_its_group(place, tmp_path, monkeypatch, capsys):
    def watch(m, mod):
        real, n = mod._flush_to_disk, []

        def second_fails(p):
            n.append(p)
            return real(p) if len(n) == 1 else False
        m.setattr(mod, "_flush_to_disk", second_fails)
    rc, log, js, before = _run("group", place, tmp_path, monkeypatch, capsys, watch)
    assert rc == 1 and [j.read_bytes() for j in js] == before, log[-3000:]
    assert "GROUP HELD IN PLACE" in log


# Every function that replaces an existing master by a rewritten copy.
_IN_PLACE = {"jxl_recompressor.py": ("_replace_in_place", "_swap_group_in_place",
                                     "_refresh_one_thumbnail"),
             "jxl_tiff_encoder.py": ("_rewrite_master_relation",),
             "jxl_jpeg_transcoder.py": ("_repair_one_jbrd", "_relayout_one_jbrd")}


@pytest.mark.parametrize("script", sorted(_IN_PLACE))
def test_every_in_place_rewrite_asks_for_the_flush(script):
    tree = ast.parse((h.SCRIPTS / script).read_text(encoding="utf-8"))
    found = {}
    for f in ast.walk(tree):
        if isinstance(f, ast.FunctionDef) and f.name in _IN_PLACE[script]:
            found[f.name] = any(isinstance(n, ast.Call) and getattr(n.func, "id", "")
                                == "_flush_to_disk" for n in ast.walk(f))
    assert found == dict.fromkeys(_IN_PLACE[script], True)
