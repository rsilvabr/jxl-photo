#!/usr/bin/env python3
"""R8a of the 2026-11-30 audit fixes (2.31.1-dev11): gates, deletes, overwrites
and what photo-backup reads.

  #13 / A-112  encoder: a TIFF with no readable page is an ERROR, exit 1
               (`-k unreadable_tiff`; its serve job in test_serve.py).
  30/11        recompressor: an output folder inside the input — a file there
               that its marks prove to be the output of this run's own source
               is not a source (`-k own_output`).
  R3-S1        recompressor: unread group marks hold by group, not the run
               (`-k held_by_group`).
  R3-S3        recompressor: the early check of djxl for a run that only
               deletes (`-k tools_early`).
  A-1          the file name is never the tool's message (`-k name_is_not_the_message`).
  R2-rev       "Corrupted PNG image" is "cannot tell" (`-k corrupted_png`).
  R6-S1        _iccp_refused asks for both lines, without the paths (`-k iccp_refused`).
  A-088        the staging folder / TEMP_DIR inside the input: exit 2 (`-k staging_inside`).
  A-089        staging sweep: a real uuid4 and the newest date (`-k clean_staging`).
  A-097        orphan sweep: the newest date against the minimum age (`-k orphan`).
  R3-S5        _promote_from_staging undoes on any exception (`-k promote_undo`).
  A-092        a second Ctrl+C between two tools starts no tool (`-k between_tools`).
  A-055        the recovery passes --output_format=jpeg to every djxl (`-k djxl_011`).
  A-056        a checksums.md5 made by md5sum (`-k md5sum_db`).
  A-057        --resize-* on an encode is no derivative (`-k resize_encode`).
  R7 review    the box rewrites are atomic (`-k atomic_boxes`).

Real codecs and ExifTool, in folders named with Japanese, [ ], a space and
"100%off %d". Pre-fix proof: the whole base commit (v2.31.1-dev10) extracted
beside this file.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
import uuid
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_photo_common as common  # noqa: E402
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_recompressor as rec  # noqa: E402
import jxl_tiff_decoder as dec  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")
windows = pytest.mark.skipif(os.name != "nt", reason="Windows file times / console")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
SCRIPTS = (enc, dec, tr, rec)


# ----------------------------------------------------------------- helpers
def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _env(tmp_path):
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "APPDATA": str(tmp_path / "appdata"),
            "PYTHONIOENCODING": "utf-8"}


def _script(tmp_path, name, *args, cwd=None):
    r = subprocess.run([sys.executable, str(REPO / name), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(tmp_path), stdin=subprocess.DEVNULL,
                       cwd=None if cwd is None else str(cwd))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _main(mod, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", [mod.__name__ + ".py", *map(str, args)])
    try:
        mod.main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (1 if e.code else 0)
    return 0


def _flat(text: str) -> str:
    return " ".join(text.split())


def _summary(text: str) -> dict:
    line = next(ln for ln in text.splitlines() if ln.startswith(common.SUMMARY_PREFIX))
    return json.loads(line[len(common.SUMMARY_PREFIX):])


def _page(seed: int, h: int = 96, w: int = 128) -> np.ndarray:
    """A smooth 16-bit page with a little grain (lesson L5)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    base = np.stack([xx * 300 + 8000 + seed * 900, yy * 380 + 9000, (xx + yy) * 150 + 10000],
                    axis=-1)
    return (base + rng.integers(0, 512, base.shape)).clip(0, 65535).astype(np.uint16)


# ExifTool's harmless warning ("Invalid PrintIM header", the review of R2).
_PRINTIM = (50341, 7, 28, b"not a PrintIM block at all..", True)


def _xmp_packet(caption: str) -> bytes:
    return ("<?xpacket begin='\ufeff' id='W5M0MpCehiHzreSzNTczkc9d'?>"
            "<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF "
            "xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
            "<rdf:Description rdf:about='' xmlns:dc='http://purl.org/dc/elements/1.1/'>"
            f"<dc:title><rdf:Alt><rdf:li xml:lang='x-default'>{caption}</rdf:li></rdf:Alt>"
            "</dc:title></rdf:Description></rdf:RDF></x:xmpmeta>"
            "<?xpacket end='w'?>").encode("utf-8")


def _tiff(path: Path, arrays, xmp=None, printim=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    extra = []
    if xmp is not None:
        extra.append((700, 1, len(xmp), xmp, True))
    if printim:
        extra.append(_PRINTIM)
    with tifffile.TiffWriter(str(path)) as w:
        for a in arrays:
            w.write(a, photometric="rgb", metadata=None, software="", extratags=extra)
    return path


def _break_xmp(path: Path):
    """One byte changed in the XMP packet: ExifTool can no longer parse it."""
    data = bytearray(Path(path).read_bytes())
    s = bytes(data).find(b"<x:xmpmeta")
    assert s >= 0, f"no XMP packet in {path}"
    data[s:s + 10] = b"<x:xmpmet!"
    Path(path).write_bytes(bytes(data))


def _encode(tmp_path, src, out, *flags):
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0", "--effort", "1",
                      "--workers", "1", *flags)
    assert rc == 0, log[-3000:]
    return log


def _state(*folders) -> dict:
    out = {}
    for folder in folders:
        for p in sorted(Path(folder).rglob("*")):
            if p.is_file():
                st = p.stat()
                out[str(p)] = (st.st_size, st.st_mtime_ns, _md5(p))
    return out


def _age(p: Path, seconds: float):
    """Every date of `p` `seconds` in the past: modification AND creation
    (os.utime cannot move the creation date, which A-089/A-097 read)."""
    t = time.time() - seconds
    os.utime(p, (t, t))
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                wintypes.HANDLE]
    k32.SetFileTime.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                ctypes.c_void_p]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k32.CreateFileW(str(p), 0x100, 7, None, 3, 0x02000000, None)
    assert h not in (None, wintypes.HANDLE(-1).value), ctypes.get_last_error()
    ft = int((t + 11644473600) * 10 ** 7)
    f = wintypes.FILETIME(ft & 0xFFFFFFFF, ft >> 32)
    try:
        assert k32.SetFileTime(h, ctypes.byref(f), ctypes.byref(f), ctypes.byref(f))
    finally:
        k32.CloseHandle(h)


# ===================================================== 1.1 — #13 / A-112
def _unreadable_layout(tmp_path):
    src = tmp_path / HOSTILE / "TIFF"
    _tiff(src / "DSC_0001 (2).tif", [_page(1)])
    bad = src / "broken 写真 [1].tif"
    bad.write_bytes(b"II*\x00\x00\x00\x00\x00")          # a header, no page at all
    return src, bad, tmp_path / HOSTILE / "JXL"


@real
def test_unreadable_tiff_is_an_error_exit_1(tmp_path):
    src, bad, out = _unreadable_layout(tmp_path)
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0", "--effort",
                      "1", "--workers", "1", "--summary-json")
    assert rc == 1, log[-3000:]
    assert (out / "DSC_0001 (2).jxl").exists()
    assert not list(out.glob("broken*")), "a JXL claims a TIFF it could not read"
    assert any("| ERROR | UNREADABLE (not converted)" in ln for ln in log.splitlines()), log
    s = _summary(log)
    assert s["errors"] == 1 and s["unreadable"] == 1, s
    assert all("broken" not in f["file"] for f in s["failures"]), s
    # The end block stays a WARNING (the per-file ERROR line already said it).
    assert any("| WARNING | Corrupt: 1 file(s)" in ln for ln in log.splitlines()), log


@real
def test_unreadable_tiff_dry_run_counts_it_and_exits_0(tmp_path):
    src, bad, out = _unreadable_layout(tmp_path)
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0", "--effort",
                      "1", "--workers", "1", "--summary-json", "--dry-run")
    assert rc == 0, log[-3000:]
    s = _summary(log)
    assert s["errors"] == 1 and s["unreadable"] == 1 and s["dry_run"], s


# ===================================================== 3.1 — the 30/11 exception
_SMALL = ("--mode", "2", "--distance", "1", "--effort", "1", "--workers", "1",
          "--on-downgrade", "skip", "--on-scan", "convert")


def _library(tmp_path, n=4, *flags):
    """`n` masters in 16B_JXL (the encoder) and the output folder of free
    name inside it."""
    root = tmp_path / HOSTILE
    tif = root / "TIFF"
    for i in range(n):
        _tiff(tif / f"DSC_000{i} ({i}) 写真.tif", [_page(10 + i)])
    lib = root / "16B_JXL"
    _encode(tmp_path, tif, lib, *flags)
    return root, tif, lib, lib / "small copies"


@real
def test_own_output_sync_runs_twice_and_writes_nothing(tmp_path):
    """T1: the scheduled sync, the same line twice and a third time."""
    root, tif, lib, small = _library(tmp_path)
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
    assert rc == 0, log[-3000:]
    assert len(list(small.glob("*.jxl"))) == 4
    before = _state(lib)
    for _ in range(2):
        rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
        assert rc == 0, log[-3000:]
        assert ("4 file(s) in the output folder are outputs of this run's own sources"
                in _flat(log)), log[-3000:]
        assert _state(lib) == before, "a file of either folder changed"
    assert not (small / "small copies").exists()


@real
def test_own_output_sync_redoes_only_the_changed_master(tmp_path):
    """T2: a TIFF with other pixels, encoded again: only its copy is redone."""
    root, tif, lib, small = _library(tmp_path)
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
    assert rc == 0, log[-3000:]
    changed = tif / "DSC_0001 (1) 写真.tif"
    _tiff(changed, [_page(99)])
    t = time.time() + 30
    os.utime(changed, (t, t))
    _encode(tmp_path, tif, lib)
    copies = {p.name: _md5(p) for p in small.glob("*.jxl")}
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
    assert rc == 0, log[-3000:]
    now = {p.name: _md5(p) for p in small.glob("*.jxl")}
    assert [n for n in now if now[n] != copies[n]] == ["DSC_0001 (1) 写真.jxl"], (copies, now)


@real
def test_own_output_sync_delete_then_rerun(tmp_path):
    """T3: the masters deleted by the gate, the copies intact; then the same
    line without the deletes writes nothing."""
    root, tif, lib, small = _library(tmp_path)
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
    assert rc == 0, log[-3000:]
    copies = {p.name: _md5(p) for p in small.glob("*.jxl")}
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL, "--delete-source",
                      "--delete-skipped", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert not list(lib.glob("*.jxl")), "the masters were not deleted"
    assert {p.name: _md5(p) for p in small.glob("*.jxl")} == copies
    before = _state(lib)
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
    assert rc == 0, log[-3000:]
    assert _state(lib) == before


@real
def test_own_output_verbatim_copy_is_proven(tmp_path):
    """T4: a verbatim copy (the policy's "copy") is the same record with the
    same srcsum: rule 3(ii)."""
    root, tif, lib, small = _library(tmp_path, 2, "--distance", "0.05",
                                     "--scan-distance", "0.05")
    line = ("--mode", "2", "--distance", "0.05", "--effort", "1", "--workers", "1",
            "--on-downgrade", "copy", "--on-scan", "copy", "--on-regeneration", "copy")
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *line)
    assert rc == 0, log[-3000:]
    assert {p.name: _md5(p) for p in small.glob("*.jxl")} == {
        p.name: _md5(p) for p in lib.glob("*.jxl")}, "not verbatim copies"
    before = _state(lib)
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *line)
    assert rc == 0, log[-3000:]
    assert _state(lib) == before


@real
@pytest.mark.parametrize("case", ["foreign", "unreadable", "other_master", "encode_tag_off"])
def test_own_output_unproven_fails_closed(tmp_path, case):
    """T5: anything the marks do not prove stays a source: exit 2, nothing
    written, the reason in the log."""
    if case == "other_master":
        root = tmp_path / HOSTILE
        tif = root / "TIFF"
        _tiff(tif / "DSC_0007 (7) 写真.tif", [_page(7)])
        lib = root / "16B_JXL"
        small = lib / "small copies"
        _encode(tmp_path, tif, lib, "--distance", "0.05", "--scan-distance", "0.05")
        _encode(tmp_path, tif, small, "--distance", "0", "--scan-distance", "0")
        reason = "its encode record is not this file's record plus a later encode"
    else:
        root, tif, lib, small = _library(tmp_path, 2)
        extra = ("--encode-tag", "off") if case == "encode_tag_off" else ()
        rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL, *extra)
        assert rc == 0, log[-3000:]
        victim = sorted(small.glob("*.jxl"))[0]
        if case == "foreign":
            png = root / "other.png"
            from PIL import Image
            Image.fromarray((_page(55) >> 8).astype(np.uint8)).save(png)
            plain = Path(os.environ.get("TEMP", str(tmp_path))) / f"r8a_{uuid.uuid4().hex}"
            plain.mkdir()
            try:
                shutil.copyfile(png, plain / "in.png")
                r = subprocess.run(["cjxl", str(plain / "in.png"), str(plain / "o.jxl"), "-d",
                                    "1"], capture_output=True, timeout=300)
                assert r.returncode == 0, r.stderr
                shutil.copyfile(plain / "o.jxl", victim)
            finally:
                shutil.rmtree(plain, ignore_errors=True)
            reason = "it carries no marks naming the same source"
        elif case == "unreadable":
            _break_xmp(victim)
            reason = "its marks could not be read"
        else:
            reason = "its encode record is not this file's record plus a later encode"
        t = time.time() + 60
        os.utime(victim, (t, t))
    before = _state(lib)
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *_SMALL)
    assert rc == 2, log[-3000:]
    assert _state(lib) == before, "something was written"
    assert reason in _flat(log), log[-3000:]


def _info(chain, src="s:1", srcsum="abc", unread=False):
    hist = "" if chain is None else ("gen=1 | " + " | ".join(f"cjxl d={d} e={e}" for d, e in chain))
    return {"desc": "", "software": "", "history": hist, "src": src, "srcsum": srcsum,
            "unread": unread}


@pytest.mark.parametrize("out, src, proven", [
    (_info([(0, 1), (1, 1)]), _info([(0, 1)]), True),                       # a later encode
    (_info([(0, 1)]), _info([(0, 1)]), True),                               # verbatim, same srcsum
    (_info([(0, 1)], srcsum="zzz"), _info([(0, 1)]), False),                # same, other srcsum
    (_info([(0, 1)], srcsum=None), _info([(0, 1)], srcsum=None), False),    # same, no srcsum
    (_info([(0, 1)]), _info([(0, 1), (1, 1)]), False),                      # shorter
    (_info([(0.05, 1), (1, 1)]), _info([(0, 1)]), False),                   # diverging
    (_info([(1, 1)]), _info(None), False),                                  # empty source record
    (_info([(0, 1), (1, 1)], src=None, srcsum=None), _info([(0, 1)]), False),  # no marks
    (_info([(0, 1), (1, 1)], src="s:2", srcsum="x"), _info([(0, 1)]), False),  # other photo
    (_info([(0, 1), (1, 1)], unread=True), _info([(0, 1)]), False),         # unreadable
    (_info([(0, 1), (1, 1)]), _info([(0, 1)], unread=True), False),
    (None, _info([(0, 1)]), False),
])
def test_own_output_proof_table(out, src, proven, monkeypatch):
    """T6."""
    monkeypatch.setattr(rec, "PROVENANCE_CHECK", "path")
    assert (rec._own_output_proof(out, src) is None) is proven


def test_own_output_no_pair_reads_nothing(tmp_path, monkeypatch):
    """Control: an output folder outside the input — no read at all."""
    calls = []
    monkeypatch.setattr(rec, "_read_encode_params_batch", lambda p: calls.append(p) or {})
    a, b = tmp_path / "in" / "a.jxl", tmp_path / "in" / "b.jxl"
    items = [{"src": a, "final": tmp_path / "out" / "a.jxl", "in_place": False},
             {"src": b, "final": tmp_path / "out" / "b.jxl", "in_place": False}]
    kept, unproven = rec._drop_own_outputs_from_sources(items)
    assert kept == items and unproven == {} and calls == []


# ===================================================== 3.2 — R3-S1
_IN_PLACE = ("--mode", "8", "--distance", "1", "--effort", "1", "--workers", "1",
             "--no-keep-smaller", "--on-downgrade", "convert", "--on-regeneration",
             "convert", "--on-unknown", "convert", "--on-scan", "convert",
             "--delete-confirm-off")


def _in_place_masters(tmp_path, singles, group_pages=0):
    root = tmp_path / HOSTILE
    tif = root / "TIFF"
    for i in range(singles):
        _tiff(tif / f"single {i} 写真.tif", [_page(30 + i)], printim=True)
    if group_pages:
        _tiff(tif / "scan [3p] 写真.tif", [_page(60 + k) for k in range(group_pages)],
              printim=True)
    out = root / "JXL"
    _encode(tmp_path, tif, out, "--distance", "0", "--scan-distance", "0")
    return out


@real
def test_held_by_group_a_lone_unreadable_file_holds_only_itself(tmp_path, monkeypatch,
                                                                capsys):
    masters = _in_place_masters(tmp_path, 7)
    files = sorted(masters.glob("*.jxl"))
    bad = files[3]
    _break_xmp(bad)
    md5s = {p: _md5(p) for p in files}
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    out = capsys.readouterr().out
    assert rc == 1, out[-3000:]
    assert _md5(bad) == md5s[bad]
    assert all(_md5(p) != md5s[p] for p in files if p != bad), "a readable file was held"
    assert bad.name in out, out[-3000:]


@real
def test_held_by_group_an_unreadable_page_holds_its_group(tmp_path, monkeypatch):
    masters = _in_place_masters(tmp_path, 4, group_pages=3)
    pages = sorted(p for p in masters.glob("*.jxl") if p.name.startswith("scan"))
    singles = sorted(p for p in masters.glob("*.jxl") if p.name.startswith("single"))
    assert len(pages) == 3 and len(singles) == 4
    _break_xmp(pages[1])
    md5s = {p: _md5(p) for p in pages + singles}
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    assert rc == 1
    assert all(_md5(p) == md5s[p] for p in pages), "a page was replaced without its group"
    assert all(_md5(p) != md5s[p] for p in singles)


@real
def test_held_by_group_a_whole_group_is_replaced_beside_an_unreadable_file(tmp_path,
                                                                           monkeypatch):
    masters = _in_place_masters(tmp_path, 1, group_pages=3)
    pages = sorted(p for p in masters.glob("*.jxl") if p.name.startswith("scan"))
    single = next(p for p in masters.glob("*.jxl") if p.name.startswith("single"))
    _break_xmp(single)
    md5s = {p: _md5(p) for p in pages + [single]}
    rc = _main(rec, monkeypatch, masters, *_IN_PLACE)
    assert rc == 1
    assert _md5(single) == md5s[single]
    assert all(_md5(p) != md5s[p] for p in pages), "a complete group was held"


# ===================================================== 3.3 — R3-S3
@real
def test_tools_early_a_run_that_only_deletes_needs_djxl(tmp_path, monkeypatch, capsys):
    root = tmp_path / HOSTILE
    tif = root / "TIFF"
    for i in range(2):
        _tiff(tif / f"DSC_000{i} 写真.tif", [_page(40 + i)])
    masters = root / "JXL"
    _encode(tmp_path, tif, masters)
    small = root / "small"
    line = (masters, small, "--mode", "0", "--distance", "1", "--effort", "1", "--workers",
            "1", "--on-scan", "convert", "--on-downgrade", "skip")
    assert _main(rec, monkeypatch, *line) == 0
    capsys.readouterr()
    real_which = shutil.which
    monkeypatch.setattr(shutil, "which",
                        lambda n, *a, **k: None if str(n).lower().startswith("djxl")
                        else real_which(n, *a, **k))
    rc = _main(rec, monkeypatch, *line, "--delete-source", "--delete-skipped",
               "--delete-confirm-off")
    out = capsys.readouterr().out
    assert rc == 2, out[-3000:]
    assert len(list(masters.glob("*.jxl"))) == 2
    assert "KEEP" not in out, out[-3000:]


# ===================================================== 4.1 — A-1
_PHRASE_NAMES = ["truncated scan.tif", "error reading (1).tif", "empty xmp.tif", "plain.tif",
                 "[minor] note.tif"]


@real
@pytest.mark.parametrize("where", ["names", "folder", "relative"])
def test_name_is_not_the_message(tmp_path, where):
    """T1: TIFFs without XMP whose name (or folder) holds one of the phrases."""
    folder = ("truncated 写真 [error reading] 100%off %d" if where == "folder"
              else "写真 [x] 100%off %d")
    top = tmp_path / folder
    src = top / "TIFF"
    for i, n in enumerate(_PHRASE_NAMES):
        _tiff(src / n, [_page(70 + i)])
    out = top / "JXL"
    if where == "relative":
        rc, log = _script(tmp_path, "jxl_tiff_encoder.py", "TIFF", "JXL", "--mode", "0",
                          "--effort", "2", "--workers", "1", cwd=top)
    else:
        rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                          "--effort", "2", "--workers", "1")
    assert rc == 0, log[-3000:]
    assert len(list(out.glob("*.jxl"))) == 5


@real
@pytest.mark.parametrize("folder", ["plain 写真 [x]", "[minor] scans 写真"])
def test_name_is_not_the_message_control_a_cut_xmp_is_still_an_error(tmp_path, folder):
    """T2: a TIFF whose XMP packet ExifTool cannot parse stays an error —
    also inside a folder named "[minor] scans"."""
    src = tmp_path / folder / "TIFF"
    tif = _tiff(src / "DSC_0001 (2).tif", [_page(80)], xmp=_xmp_packet("写真"))
    _break_xmp(tif)
    out = tmp_path / folder / "JXL"
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0", "--effort",
                      "2", "--workers", "1")
    assert rc == 1, log[-3000:]
    assert not list(out.glob("*.jxl")) if out.exists() else True


@pytest.mark.parametrize("path, text", [
    (r"C:\a b\写真 [x]\truncated scan.tif", "Warning: No writable tags set from "
                                           "C:/a b/写真 [x]/truncated scan.tif"),
    (r"C:\a b\写真 [x]\truncated scan.tif", "Warning: x - c:\\A B/写真 [x]\\truncated scan.tif"),
    (r"\\?\C:\long (1)\100%off %d\error reading+.tif",
     "Error: C:/long (1)/100%off %d/error reading+.tif"),
    (r"C:\long (1)\100%off %d\error reading+.tif",
     "Error: \\\\?\\C:\\long (1)\\100%off %d\\error reading+.tif"),
])
def test_name_is_not_the_message_without_paths_takes_every_spelling(path, text):
    """T3."""
    left = common._without_paths(text, path)
    assert "truncated" not in left.lower() and "error reading" not in left.lower(), left
    assert common._exiftool_unreadable(left) is None


def test_name_is_not_the_message_without_paths_relative_and_untouched(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rel = os.path.join("TIFF 写真", "empty xmp.tif")
    absolute = os.path.abspath(rel).replace("\\", "/")
    assert "empty xmp" not in common._without_paths(f"Warning: from {absolute}", rel).lower()
    assert "empty xmp" not in common._without_paths(f"Warning: from {rel}", rel).lower()
    msg = "Warning: XMP format error (no closing tag) - other.tif"
    assert common._without_paths(msg, r"C:\x\a.tif") == msg
    assert common._without_paths(b"XMP format error", "a.tif") == "XMP format error"
    # never a file name alone, never a folder alone
    assert common._without_paths("xmp format error", r"C:\xmp") == "xmp format error"
    assert common._exiftool_unreadable(
        common._without_paths("Warning: XMP format error - C:/xmp/a.tif", r"C:\xmp\a.tif"))


def test_name_is_not_the_message_minor_only_at_the_start():
    assert common._exiftool_unreadable("Warning: [minor] Truncated maker notes") is None
    assert common._exiftool_unreadable("[Minor] Error reading PreviewImage") is None
    assert common._exiftool_unreadable(
        "Warning: XMP format error - C:/[minor] scans/a.tif")


def test_name_is_not_the_message_static_every_call_takes_the_paths_out():
    """(d): every _exiftool_unreadable call on a tool's text goes through
    _without_paths (a JSON Warning has no path), and no `.replace(str(` is
    left beside a phrase."""
    bad = []
    for name in ("jxl_tiff_encoder.py", "jxl_tiff_decoder.py", "jxl_jpeg_transcoder.py",
                 "jxl_recompressor.py", "jxl_photo_common.py", "jxl_photo.py"):
        for no, line in enumerate((REPO / name).read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s.startswith("#") or "def _exiftool_unreadable" in s:
                continue
            if "_exiftool_unreadable(" in s and not (
                    "_without_paths(" in s or "Warning" in s or "_said" in s):
                bad.append(f"{name}:{no}: {s}")
            if ".replace(str(" in s and re.search(
                    r"unreadable|Nothing to write|Error opening|minor|maker", s):
                bad.append(f"{name}:{no}: {s}")
    assert not bad, "\n".join(bad)


# ===================================================== 4.2 — R2-rev
@real
def test_corrupted_png_export_is_refused_not_overwritten(tmp_path):
    root = tmp_path / HOSTILE
    tif = root / "TIFF"
    _tiff(tif / "A 写真 [1].tif", [_page(90)], xmp=_xmp_packet("写真 A"))
    masters = root / "JXL"
    _encode(tmp_path, tif, masters)
    out = root / "PNG"
    args = ("jxl_jpeg_transcoder.py", masters, out, "--mode", "0", "--workers", "1",
            "--format", "png", "--from-jxl", "--bit-depth", "16")
    rc, log = _script(tmp_path, *args)
    assert rc == 0, log[-3000:]
    export = next(out.glob("*.png"))
    whole = export.read_bytes()
    at = whole.find(b"XML:com.adobe.xmp")
    assert 0 < at < whole.find(b"IDAT"), "the XMP chunk is not before the image data"
    cut = whole[:at + 200]                         # inside the iTXt chunk
    export.write_bytes(cut)
    # The reader: "cannot tell", never "answered, no mark" (the R2 review measured
    # Relation=None, unread=None).
    marks = tr._read_source_markers_batch([export])[str(export)]
    assert marks.get("unread") is True, marks
    rc, log = _script(tmp_path, *args, "--overwrite")
    assert rc != 0, log[-3000:]
    assert export.read_bytes() == cut, "the export was written over"


def test_corrupted_png_is_in_the_list():
    assert common._exiftool_unreadable("Warning: Corrupted PNG image")
    assert common._exiftool_unreadable(["Invalid PrintIM header", "Corrupted PNG image"])
    assert common._exiftool_unreadable("Truncated PNG image") is None


# ===================================================== 4.3 — R6-S1
class _R:
    def __init__(self, stderr, rc=1):
        self.returncode, self.stderr = rc, stderr


_ICCP_REAL = ("JPEG XL encoder v0.13.0 5a7da83 [_AVX2_,SSE4,SSE2] {Clang 22.1.3}\n"
              "libpng warning: iCCP: profile 'ICC Profile': 'Lab ': invalid ICC profile "
              "color space\nGetting pixel data failed.\n")


@pytest.mark.parametrize("stderr, paths, expected", [
    (_ICCP_REAL, (), True),
    ("libpng warning: iCCP: known incorrect sRGB profile\nNo space left on device\n", (),
     False),
    ("Getting pixel data failed.\nfailed to write C:\\out\\iccp test\\DSC (1).jxl\n",
     (r"C:\out\iccp test\DSC (1).jxl",), False),
])
def test_iccp_refused_needs_both_lines_without_the_paths(stderr, paths, expected):
    assert enc._iccp_refused(_R(stderr), False, b"icc", paths) is expected


# ===================================================== group 5 — staging
def _tif_jpg_jxl(folder: Path, kind: str):
    folder.mkdir(parents=True, exist_ok=True)
    if kind == "tif":
        _tiff(folder / "DSC_0001 (2).tif", [_page(1)])
    else:
        from PIL import Image
        jpg = folder / "DSC_0001 (2).jpg"
        Image.fromarray((_page(1) >> 8).astype(np.uint8)).save(jpg, quality=90)
        if kind == "jxl":
            plain = Path(os.environ.get("TEMP", str(folder))) / f"r8a_{uuid.uuid4().hex}"
            plain.mkdir()
            try:
                shutil.copyfile(jpg, plain / "a.jpg")
                subprocess.run(["cjxl", str(plain / "a.jpg"), str(plain / "a.jxl"),
                                "--lossless_jpeg=1"], check=True, capture_output=True)
                shutil.copyfile(plain / "a.jxl", folder / "DSC_0001 (2).jxl")
            finally:
                shutil.rmtree(plain, ignore_errors=True)
            jpg.unlink()


@real
@pytest.mark.parametrize("script, kind, flags", [
    ("jxl_tiff_encoder.py", "tif", ()),
    ("jxl_tiff_decoder.py", "jxl", ()),
    ("jxl_jpeg_transcoder.py", "jpg", ("--force-transcode",)),
    ("jxl_recompressor.py", "jxl", ("--distance", "1")),
])
def test_staging_inside_the_input_is_refused(tmp_path, script, kind, flags):
    """A-088."""
    src = tmp_path / HOSTILE / "in 写真"
    _tif_jpg_jxl(src, kind)
    before = sorted(p.name for p in src.rglob("*"))
    out = tmp_path / HOSTILE / "out"
    rc, log = _script(tmp_path, script, src, out, "--mode", "0", "--workers", "1",
                      "--staging", src / "_stg", *flags)
    assert rc == 2, log[-3000:]
    assert "inside the input folder" in _flat(log), log[-3000:]
    assert sorted(p.name for p in src.rglob("*")) == before
    assert not out.exists() or not any(out.iterdir())


def test_staging_inside_the_input_helper():
    root = REPO / "tests"
    assert common._work_dir_in_input_problem(root, ("staging", root / "x" / "_stg"))
    assert common._work_dir_in_input_problem(root, ("TEMP_DIR", root))
    assert common._work_dir_in_input_problem(root, ("staging", REPO / "testsX")) is None
    assert common._work_dir_in_input_problem(root, ("staging", None), ("TEMP_DIR", "")) is None
    assert common._work_dir_in_input_problem(root / "conftest.py", ("s", root)) is None


@windows
@pytest.mark.parametrize("mod", [enc, dec, tr, rec], ids=["enc", "dec", "tr", "rec"])
def test_clean_staging_takes_only_a_real_uuid4_and_the_newest_date(mod, tmp_path):
    """A-089."""
    stg = tmp_path / HOSTILE / "staging"
    stg.mkdir(parents=True)
    other = stg / f"{hashlib.md5(b'x').hexdigest()}_x.jxl"      # 32 hex, not a uuid4
    other.write_bytes(b"o" * 100)
    _age(other, 2 * 86400)
    src = tmp_path / "copied 写真.jxl"
    src.write_bytes(b"c" * 100)
    _age(src, 86400)
    copied = stg / f"{uuid.uuid4().hex}_copied.jxl"
    shutil.copy2(src, copied)                                  # mtime of yesterday, created now
    assert copied.stat().st_mtime < time.time() - 3600
    left = stg / f"{uuid.uuid4().hex}_left.jxl"
    left.write_bytes(b"l" * 100)
    _age(left, 2 * 86400)
    removed, _ = mod._clean_staging(str(stg))
    assert other.exists(), "another program's file was swept"
    assert copied.exists(), "a copy made now was swept"
    assert not left.exists() and removed == 1


@windows
@pytest.mark.parametrize("mod", [enc, dec, tr, rec], ids=["enc", "dec", "tr", "rec"])
def test_orphan_sweep_leaves_a_young_temp(mod, tmp_path, monkeypatch):
    """A-097: the decoder ran in the folder where the recompressor has a live
    temp (2 s old): the temp stays; an old one goes."""
    folder = tmp_path / HOSTILE / "JXL"
    folder.mkdir(parents=True)
    live = folder / f"{uuid.uuid4().hex}_DSC_0001 (2).tmp"
    live.write_bytes(b"x" * 100)
    old = folder / f"{uuid.uuid4().hex}_DSC_0001 (2).tif.tmp"
    old.write_bytes(b"y" * 100)
    _age(old, 2 * mod._STAGING_MIN_AGE_SECONDS)
    lines = []
    monkeypatch.setattr(mod.logger, "info", lambda m, *a: lines.append(str(m)))
    removed = mod._sweep_orphan_temps([folder / "DSC_0001 (2).tif"])
    assert live.exists(), "a live temp of another run was removed"
    assert not old.exists() and removed == 1
    assert any("may belong to a run in progress" in ln for ln in lines), lines


@pytest.mark.parametrize("route", ["rename", "copy"])
@pytest.mark.parametrize("exc", [RuntimeError, KeyboardInterrupt])
def test_promote_undo_on_any_exception(tmp_path, monkeypatch, route, exc):
    """R3-S5."""
    stg = tmp_path / HOSTILE / "staging"
    dst = tmp_path / HOSTILE / "out 写真"
    stg.mkdir(parents=True)
    dst.mkdir(parents=True)
    staged = stg / f"{uuid.uuid4().hex}_DSC (1).jxl"
    staged.write_bytes(b"s" * 5000)
    final = dst / "DSC (1).jxl"
    if route == "copy":
        real_rename = os.rename

        def rename(a, b, *r, **k):
            if os.path.normcase(str(a)) == os.path.normcase(str(staged)):
                raise OSError(17, "not the same device (test)")
            return real_rename(a, b, *r, **k)
        monkeypatch.setattr(os, "rename", rename)

    def checker(_p):
        raise exc("the checker raised")
    with pytest.raises(exc):
        enc._promote_from_staging(staged, final, changed=checker)
    monkeypatch.undo()
    assert not list(dst.glob("*.tmp")), "a temp was left in the destination folder"
    assert staged.exists() and staged.read_bytes() == b"s" * 5000
    assert not final.exists()


# ===================================================== group 6 — A-092
_BETWEEN = r'''
import ctypes, json, os, sys, threading, time
ctypes.windll.kernel32.SetConsoleCtrlHandler(None, 0)
RESULT, SCRIPTS, MARK = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, SCRIPTS)
import jxl_tiff_encoder as enc
from concurrent.futures import ThreadPoolExecutor
t0 = time.monotonic()
ev = []

def press():
    ctypes.windll.kernel32.GenerateConsoleCtrlEvent(0, 0)

def work():
    time.sleep(2.0)                      # the worker's Python part
    ev.append(("tool", round(time.monotonic() - t0, 2)))
    r = enc._run_captured([sys.executable, "-c",
                           "import sys, time; time.sleep(15); open(sys.argv[1], 'w').write('x')",
                           MARK], 60, text=True)
    ev.append(("tool rc %s" % r.returncode, round(time.monotonic() - t0, 2)))

def presser():
    time.sleep(0.3)
    press()
    until = time.monotonic() + 20
    while not enc._interrupted() and time.monotonic() < until:
        time.sleep(0.02)
    time.sleep(0.2)
    ev.append(("second press", round(time.monotonic() - t0, 2)))
    press()

enc._reset_abort()
caught = None
try:
    with enc._ctrl_c_finishes_the_run():
        threading.Thread(target=presser, daemon=True).start()
        with ThreadPoolExecutor(max_workers=1) as ex:
            futs = [ex.submit(work)]
            for f in enc._as_completed(futs):
                try:
                    f.result()
                except Exception as e:
                    ev.append(("worker " + repr(e), round(time.monotonic() - t0, 2)))
except KeyboardInterrupt:
    caught = "KeyboardInterrupt"
with open(RESULT, "w", encoding="utf-8") as fh:
    json.dump({"caught": caught, "total": round(time.monotonic() - t0, 2), "ev": ev}, fh)
'''


@windows
def test_between_tools_a_second_press_starts_no_tool(tmp_path):
    base = tmp_path / HOSTILE / "second press"
    base.mkdir(parents=True)
    helper = base / "helper.py"
    helper.write_text(textwrap.dedent(_BETWEEN), encoding="utf-8")
    result, mark = base / "result.json", base / "tool ran to its end.txt"
    with open(base / "out.txt", "wb") as o, open(base / "err.txt", "wb") as e:
        subprocess.run([sys.executable, str(helper), str(result), str(REPO), str(mark)],
                       stdin=subprocess.DEVNULL, stdout=o, stderr=e, timeout=120,
                       creationflags=subprocess.CREATE_NO_WINDOW,
                       env=dict(_env(tmp_path)))
    assert result.exists(), (base / "err.txt").read_text(encoding="utf-8", errors="replace")
    r = json.loads(result.read_text(encoding="utf-8"))
    time.sleep(1)
    assert r["caught"] == "KeyboardInterrupt", r
    assert r["total"] < 8, r
    assert not mark.exists(), "the tool started after the second press ran to its end"


# ===================================================== group 7 — transcoder
def _jbrd(folder: Path, name="DSC_0001 (2)", seed=1):
    from PIL import Image
    folder.mkdir(parents=True, exist_ok=True)
    jpg = folder / f"{name}.jpg"
    Image.fromarray((_page(seed) >> 8).astype(np.uint8)).save(jpg, quality=90)
    plain = Path(os.environ.get("TEMP", str(folder))) / f"r8a_{uuid.uuid4().hex}"
    plain.mkdir()
    try:
        shutil.copyfile(jpg, plain / "a.jpg")
        subprocess.run(["cjxl", str(plain / "a.jpg"), str(plain / "a.jxl"), "--lossless_jpeg=1",
                        *tr._jpeg_archive_flags()], check=True, capture_output=True)
        shutil.copyfile(plain / "a.jxl", folder / f"{name}.jxl")
    finally:
        shutil.rmtree(plain, ignore_errors=True)
    return jpg, folder / f"{name}.jxl"


@real
@pytest.mark.parametrize("version, expected", [
    ((0, 11), None),
    ((0, 13), ["djxl", "--output_format=jpeg", "--reconstruct_jpeg"]),   # the base's command
])
def test_djxl_011_gets_output_format(tmp_path, monkeypatch, version, expected):
    """A-055."""
    folder = tmp_path / HOSTILE / "arch"
    jpg, jxl = _jbrd(folder)
    jpg.unlink()
    seen = []

    def fake_run(cmd, timeout, *a, **k):
        seen.append([str(c) for c in cmd])
        return subprocess.CompletedProcess(cmd, 1, b"", b"stub")
    monkeypatch.setattr(tr, "_tool_at_least",
                        lambda tool, a, b=0, *r: version >= (a, b))
    monkeypatch.setattr(tr, "_run_captured", fake_run)
    monkeypatch.setattr(tr, "AUTO_REPAIR_JBRD", False)
    final = folder / "DSC_0001 (2).jpg"
    tr.decode_one_transcode(jxl, final, final, False, False, False)
    assert seen, "djxl was not called"
    cmd = seen[0]
    if expected is None:
        assert "--output_format=jpeg" in cmd, cmd
        assert "--reconstruct_jpeg" not in cmd
    else:
        assert cmd[:3] == expected and cmd[3] == str(jxl) and cmd[4].endswith(".tmp"), cmd


def _md5sum_star(folder: Path):
    with open(folder / "checksums.md5", "w", encoding="utf-8", newline="\n") as f:
        for p in sorted(folder.iterdir()):
            if p.is_file() and p.name != "checksums.md5":
                f.write(f"{_md5(p)} *{p.name}\n")


@real
def test_md5sum_db_decode_recovers_and_keeps_the_archive(tmp_path):
    """A-056, C2: only the archives and another program's checksums.md5."""
    folder = tmp_path / HOSTILE / "JPG only"
    origs = {}
    for i in range(2):
        jpg, jxl = _jbrd(folder, f"IMG_{i} 写真", seed=20 + i)
        origs[jpg.name] = _md5(jpg)
        jpg.unlink()
    _md5sum_star(folder)
    rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", folder, "--decode", "--mode", "0",
                      "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert "MD5 FAIL" not in log
    assert "a file made by md5sum, not by jxl-photo" in _flat(log), log[-3000:]
    for name, m in origs.items():
        assert _md5(folder / name) == m
        assert (folder / name).with_suffix(".jxl").exists(), "an archive was deleted"


@real
def test_md5sum_db_decode_skip_keeps_the_archive(tmp_path):
    """A-056, C4: the JPEG and its archive side by side under md5sum *."""
    folder = tmp_path / HOSTILE / "skip"
    jpg, jxl = _jbrd(folder, "IMG_9 写真", seed=29)
    _md5sum_star(folder)
    rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", folder, "--decode", "--mode", "0",
                      "--workers", "1", "--delete-source", "--delete-skipped",
                      "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert jxl.exists()
    assert "checksum mismatch" not in log


@real
def test_resize_encode_is_no_derivative(tmp_path):
    """A-057: JPEGs already archived, the same auto line with --resize-long,
    twice: nothing is an error, nothing changes."""
    from PIL import Image
    folder = tmp_path / HOSTILE / "JPG"
    folder.mkdir(parents=True)
    for i in range(2):
        Image.fromarray((_page(50 + i) >> 8).astype(np.uint8)).save(
            folder / f"IMG_{i} 写真 (1).jpg", quality=90)
    # A PNG too: its JXL (a lossy convert, no jbrd) is the pair F1-3-06 refused.
    Image.fromarray((_page(53) >> 8).astype(np.uint8)).save(folder / "b 吾妻 [2].png")
    rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", folder, "--mode", "0",
                      "--workers", "1")
    assert rc == 0, log[-3000:]
    before = _state(folder)
    for _ in range(2):
        rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", folder, "--mode", "0",
                          "--workers", "1", "--resize-long", "2048")
        assert rc == 0, log[-3000:]
        assert "not a derivative" not in log
        assert _state(folder) == before


# ===================================================== R7 review — atomic box rewrites
_SIG = b"\x00\x00\x00\x0cJXL \r\n\x87\n"


def _box(t: bytes, payload: bytes) -> bytes:
    return (8 + len(payload)).to_bytes(4, "big") + t + payload


_FTYP = _box(b"ftyp", b"jxl \x00\x00\x00\x00jxl ")

_KILLER = r'''
import builtins, os, sys
sys.path.insert(0, sys.argv[1])
import jxl_photo_common as common
real_open = builtins.open
LIMIT = int(sys.argv[3])

class W:
    def __init__(self, f):
        self.f, self.n = f, 0
    def write(self, b):
        b = bytes(b)
        room = LIMIT - self.n
        self.f.write(b[:max(0, room)])
        self.n += len(b)
        if self.n >= LIMIT:
            self.f.flush()
            os._exit(9)                  # killed in the middle of the write
        return len(b)
    def __enter__(self):
        return self
    def __exit__(self, *a):
        self.f.close()

def fake_open(file, mode="r", *a, **k):
    f = real_open(file, mode, *a, **k)
    return W(f) if "w" in mode and "b" in mode else f

builtins.open = fake_open
from pathlib import Path
if sys.argv[2] == "reorder":
    common.reorder_jxl_boxes(Path(sys.argv[4]))
else:
    import logging
    g = common.Script({"logger": logging.getLogger("r8a")})
    common._carry_source_boxes(g, Path(sys.argv[5]), Path(sys.argv[4]))
'''


@pytest.mark.parametrize("which", ["reorder", "carry"])
def test_atomic_boxes_a_kill_never_leaves_a_part(tmp_path, which):
    folder = tmp_path / HOSTILE / "JXL"
    folder.mkdir(parents=True)
    cs = _box(b"jxlc", b"\xff\x0a" + os.urandom(200000))
    if which == "reorder":
        data = _SIG + _FTYP + cs + _box(b"Exif", b"\x00\x00\x00\x00II*\x00" + b"e" * 64)
        dst = folder / "DSC (1).jxl"
        dst.write_bytes(data)
        args = ["reorder", "120000", str(dst)]
    else:
        src = folder / "source (1).jxl"
        src.write_bytes(_SIG + _FTYP + cs + _box(b"uuid", b"\x11" * 16 + b"u" * 5000))
        data = _SIG + _FTYP + cs
        dst = folder / "DSC (1).jxl"
        dst.write_bytes(data)
        args = ["carry", "120000", str(dst), str(src)]
    helper = tmp_path / "killer.py"
    helper.write_text(_KILLER, encoding="utf-8")
    r = subprocess.run([sys.executable, str(helper), str(REPO), *args[:2], *args[2:]],
                       capture_output=True, timeout=120)
    assert r.returncode == 9, r.stderr.decode("utf-8", "replace")[-2000:]
    assert dst.exists() and dst.read_bytes() == data, "the final name holds a part of a file"


# ===================================================== the review of R8a
@real
def test_review_own_output_one_unproven_file_and_none_is_taken_out(tmp_path):
    """All or nothing: a file of the output folder that cannot be proven,
    whose own master does not write (its marks cannot be read: skip_unread),
    was left as an ordinary source once the proven ones were taken out —
    A-010's abort only looks at items that write — and re-encoded IN PLACE
    under --delete-confirm-off. The run exits 2 as it did before the
    exception, and names the file and the reason."""
    root, tif, lib, small = _library(tmp_path, 3)
    line = ("--mode", "2", "--distance", "1", "--effort", "1", "--workers", "1",
            "--on-downgrade", "convert", "--on-regeneration", "convert", "--on-scan",
            "convert", "--on-unknown", "convert", "--no-keep-smaller")
    rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *line)
    assert rc == 0, log[-3000:]
    master = sorted(lib.glob("*.jxl"))[0]
    _break_xmp(master)
    before = _state(lib)
    for flags in (("--delete-confirm-off",),
                  ("--delete-source", "--delete-skipped", "--delete-confirm-off")):
        rc, log = _script(tmp_path, "jxl_recompressor.py", lib, small, *line, *flags)
        assert rc == 2, log[-3000:]
        assert _state(lib) == before, "a file was written, replaced or deleted"
        flat = _flat(log)
        assert "Not proven to be the output of one of this run's sources" in flat, log[-3000:]
        assert master.name in flat and "its marks could not be read" in flat, log[-3000:]
        assert "are outputs of this run's own sources" not in flat


def test_review_own_output_all_or_nothing_unit(monkeypatch):
    """One unproven pair: the list comes back whole, with the reason."""
    a1, a2 = Path("in") / "a1.jxl", Path("in") / "a2.jxl"
    b1, b2 = Path("in") / "out" / "a1.jxl", Path("in") / "out" / "a2.jxl"
    items = [{"src": a1, "final": b1, "in_place": False},
             {"src": a2, "final": b2, "in_place": False},
             {"src": b1, "final": b1, "in_place": True},
             {"src": b2, "final": b2, "in_place": True}]
    good = {str(a1): _info([(0, 1)]), str(b1): _info([(0, 1), (1, 1)]),
            str(a2): _info([(0, 1)], src="s:2"), str(b2): _info([(0, 1), (1, 1)], src="s:2")}
    monkeypatch.setattr(rec, "PROVENANCE_CHECK", "path")
    monkeypatch.setattr(rec, "_read_encode_params_batch", lambda paths: dict(good))
    kept, unproven = rec._drop_own_outputs_from_sources(items)
    assert [it["src"] for it in kept] == [a1, a2] and unproven == {}
    bad = dict(good)
    bad[str(b2)] = _info([(0, 1), (1, 1)], src="s:9")          # another photo's marks
    monkeypatch.setattr(rec, "_read_encode_params_batch", lambda paths: dict(bad))
    kept, unproven = rec._drop_own_outputs_from_sources(items)
    assert kept == items, "a proven file was taken out beside an unproven one"
    assert unproven == {os.path.normcase(str(b2)): "it carries no marks naming the same source"}


def test_review_box_temp_is_no_longer_than_the_write_path(tmp_path, monkeypatch):
    """The atomic box rewrite of a write path that is already a temp
    ('<uuid>_<name>.tmp', 37 characters longer than the final name) uses a temp
    of the SAME length, in the form the orphan sweep knows — not 37 more."""
    import jxl_photo_common as common
    folder = tmp_path / HOSTILE / "JXL 写真"
    folder.mkdir(parents=True)
    seen = []
    real_replace = os.replace

    def replace(a, b, *r, **k):
        seen.append((Path(a).name, Path(b).name))
        return real_replace(a, b, *r, **k)
    monkeypatch.setattr(os, "replace", replace)
    data = _SIG + _FTYP + _box(b"jxlc", b"\xff\x0a" + b"c" * 500) + _box(
        b"Exif", b"\x00\x00\x00\x00II*\x00" + b"e" * 64)
    final = "DSC_0001 (2) 写真.jxl"
    for name in (f"{uuid.uuid4().hex}_{final}.tmp", final):
        seen.clear()
        p = folder / name
        p.write_bytes(data)
        common.reorder_jxl_boxes(p)
        (tmp_name, to), = seen
        assert to == name and tmp_name != name
        m = enc._ORPHAN_TEMP_RE.match(tmp_name)
        assert m and m.group(1) == final, tmp_name
        assert len(tmp_name) == len(f"{uuid.uuid4().hex}_{final}.tmp"), tmp_name
        assert p.read_bytes() != data and len(p.read_bytes()) == len(data)   # reordered
        assert [x.name for x in folder.iterdir()] == [name]
        p.unlink()
