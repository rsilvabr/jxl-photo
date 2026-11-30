#!/usr/bin/env python3
"""R1 of the 2026-11-30 audit fixes (2.31.1-dev4), part a: a jbrd box that
could not be read is "cannot tell", never "not a JPEG archive".

  A-013  recompressor: the planning read the box with has_jbrd_box, which
         answers False for a file it cannot open — a lossless JPEG archive
         held by another program for an instant was re-encoded lossy and
         replaced IN PLACE. Now: skip_unread, an error, bytes untouched. Its
         siblings: _jbrd_overwrite_refusal, _refresh_one_thumbnail.
  A-022  encoder: the overwrite guard let a run write over a jbrd archive it
         could not open. Now refused, whatever OVERWRITE_GUARD says.
  A-041  transcoder encode_to_jxl: an unreadable box let the metadata copy
         rewrite the XMP INSIDE a jbrd container (the JPEG no longer rebuilt)
         and filed its checksum line. Now an error, the output removed.
  A-042  transcoder auto mode: an unreadable box sent a JPEG archive to the
         lossy group, whose JPEG took the recovery's place. Now an error.
  A-158  decoder: a jbrd JXL whose box cannot be read is kept by the delete
         gate (#745 already did it; no test pinned it — mutation D08).
  A-149  _codestream_digest / _codestream_fingerprint answer None for jxlp
         boxes that are not a whole codestream; an intact file's
         fingerprint (jxl-thumb's) does not change by a byte.
  and a static lock: no backend DECIDES with has_jbrd_box again.

Real cjxl/djxl/exiftool, every fixture in a hostile folder (Japanese, [ ], a
space, %). The box read is made to fail two ways: a double that answers None
(what _jbrd_box_state answers for an OSError) and a REAL exclusive lock
(CreateFileW, share mode 0) held only during that one read. The doubles are
set on the script AND on the common module, so the pre-fix scripts (whose
has_jbrd_box reads the common _jbrd_box_state) meet the same failure.

Pre-fix proof: extract ba22530 whole (scripts + jxl_photo_common.py) into a
folder, copy this file into its tests/, and run it there (AI_tools plan,
Bloco A).
"""

import ast
import ctypes
import hashlib
import os
import shutil
import struct
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_photo_common as common  # noqa: E402
import jxl_recompressor as rec  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_tiff_decoder as dec  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
_REAL_STATE = common._jbrd_box_state


# ----------------------------------------------------------------- helpers
def _folder(tmp_path, *parts) -> Path:
    d = tmp_path / HOSTILE / "01_Z7"
    for p in parts:
        d = d / p
    d.mkdir(parents=True, exist_ok=True)
    return d


def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


_XMP = (b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
        b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        b'<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        b'<dc:creator><rdf:Seq><rdf:li>R1</rdf:li></rdf:Seq></dc:creator>'
        b'</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')


def _jpeg(path: Path, seed=0, xmp=False) -> Path:
    """A JPEG at `path`; with `xmp`, an XMP packet — the metadata copy into a
    jbrd container re-serialises it and djxl --reconstruct_jpeg stops giving
    the JPEG back (the v2.0.0 data-loss class)."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    arr = rng.integers(0, 255, (48, 64, 3), dtype=np.uint8)
    kw = {"xmp": _XMP} if xmp else {}
    Image.fromarray(arr).save(path, "JPEG", quality=88, **kw)
    return path


def _jbrd(path: Path, seed=0) -> tuple:
    """A lossless JPEG archive (cjxl --lossless_jpeg=1) at `path`; returns
    (jxl, md5 of its JPEG). The JPEG is made beside a plain name first."""
    tmpd = path.parent.parent / "_mk"
    tmpd.mkdir(exist_ok=True)
    jpg = _jpeg(tmpd / f"src{seed}.jpg", seed)
    out = tmpd / f"src{seed}.jxl"
    r = subprocess.run(["cjxl", str(jpg), str(out), "--lossless_jpeg=1"],
                       capture_output=True, timeout=120)
    assert r.returncode == 0, r.stderr
    want = _md5(jpg)
    shutil.move(str(out), str(path))
    jpg.unlink()
    return path, want


def _rebuilt_md5(jxl: Path):
    r = subprocess.run(["djxl", "-", "-", "--output_format", "jpeg"],
                       input=jxl.read_bytes(), capture_output=True, timeout=120)
    return hashlib.md5(r.stdout).hexdigest() if r.returncode == 0 else None


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                             wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                             wintypes.HANDLE]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def _lock(path):
    """Open `path` with share mode 0, as another program holding it would:
    every other open fails with a sharing violation."""
    h = _k32.CreateFileW(str(path), 0x80000000, 0, None, 3, 0x80, None)
    if h in (None, wintypes.HANDLE(-1).value):
        raise OSError(ctypes.get_last_error(), "CreateFileW failed")
    return h


def _box_fails(monkeypatch, module, match, times=1, lock=False):
    """The next `times` box reads of a path `match` accepts fail: a double
    answering None, or (lock=True) the real read under a real lock. Set on
    the script (where the fix reads it) and on the common module (where the
    pre-fix has_jbrd_box reads it). Returns the list of failed paths."""
    hits = []

    def state(p):
        if len(hits) < times and match(Path(p)):
            hits.append(str(p))
            if not lock:
                return None
            h = _lock(p)
            try:
                return _REAL_STATE(p)
            finally:
                _k32.CloseHandle(h)
        return _REAL_STATE(p)

    monkeypatch.setattr(module, "_jbrd_box_state", state, raising=False)
    monkeypatch.setattr(common, "_jbrd_box_state", state)
    return hits


def _run_main(monkeypatch, module, script, *argv):
    monkeypatch.setattr(sys, "argv", [script] + [str(a) for a in argv])
    try:
        module.main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return 0


# ======================================================= A-013 recompressor
@real
@pytest.mark.parametrize("lock", [False, True], ids=["double_none", "real_lock"])
def test_a013_recompressor_unreadable_box_at_planning_leaves_the_archive(
        tmp_path, monkeypatch, caplog, lock):
    folder = _folder(tmp_path, "JXL_jpeg")
    jxl, jpeg_md5 = _jbrd(folder / "IMG_1547 写真 [a].jxl")
    before = _md5(jxl)
    hits = _box_fails(monkeypatch, rec, lambda p: p == jxl, lock=lock)
    caplog.set_level("INFO", logger=rec.logger.name)
    rc = _run_main(monkeypatch, rec, "jxl_recompressor.py", folder, "--mode", "0",
                   "--delete-confirm-off", "--workers", "1", "--no-preflight",
                   "--on-unknown", "convert", "--no-keep-smaller")
    assert hits, "the planning never read the box"
    assert _md5(jxl) == before, "the JPEG archive was replaced"
    assert _REAL_STATE(jxl) is True
    assert _rebuilt_md5(jxl) == jpeg_md5
    assert rc not in (0, None), f"exit {rc}: an unreadable box must be an error"
    assert "jbrd box could not be read" in caplog.text, caplog.text


@real
def test_a013_recompressor_control_without_failure_keeps_the_archive(tmp_path, monkeypatch):
    """Control (passes before and after): the readable archive is copied
    by policy, never re-encoded."""
    folder = _folder(tmp_path, "JXL_jpeg")
    jxl, _m = _jbrd(folder / "IMG_1547 写真 [a].jxl")
    before = _md5(jxl)
    rc = _run_main(monkeypatch, rec, "jxl_recompressor.py", folder, "--mode", "0",
                   "--delete-confirm-off", "--workers", "1", "--no-preflight",
                   "--on-unknown", "convert", "--no-keep-smaller")
    assert _md5(jxl) == before
    assert rc in (0, None)


@real
def test_a013_jbrd_overwrite_refusal_refuses_an_unreadable_output(tmp_path, monkeypatch):
    folder = _folder(tmp_path, "out")
    final, _m = _jbrd(folder / "DSC_0001 (2).jxl")
    src, _m2 = _jbrd(_folder(tmp_path, "in") / "DSC_0001 (2).jxl", seed=1)
    _box_fails(monkeypatch, rec, lambda p: p == final)
    why = rec._jbrd_overwrite_refusal({"src": src, "final": final})
    assert why and "could not be read" in why, why


@real
def test_a013_refresh_thumbnail_unreadable_box_is_an_error(tmp_path, monkeypatch):
    jxl, _m = _jbrd(_folder(tmp_path) / "写真 (2).jxl")
    before = _md5(jxl)
    _box_fails(monkeypatch, rec, lambda p: p == jxl)
    status, _detail = rec._refresh_one_thumbnail(jxl, True)
    assert status == "error", (status, _detail)
    assert _md5(jxl) == before


# ========================================================== A-022 encoder
@real
def test_a022_encoder_guard_refuses_a_locked_jbrd(tmp_path):
    jxl, _m = _jbrd(_folder(tmp_path) / "DSC_0001 (2).jxl")
    tif = jxl.with_suffix(".tif")
    info = {"src": None, "srcsum": None}
    assert enc._foreign_overwrite_reason(info, tif, jxl), "readable jbrd: refused"
    h = _lock(jxl)
    try:
        why = enc._foreign_overwrite_reason(info, tif, jxl)
    finally:
        _k32.CloseHandle(h)
    assert why and "cannot tell" in why, why


@real
@pytest.mark.parametrize("guard_off", [False, True], ids=["guard_on", "guard_off"])
def test_a022_encoder_end_to_end_unreadable_box_is_refused(tmp_path, monkeypatch, guard_off):
    import tifffile
    folder = _folder(tmp_path)
    jxl, jpeg_md5 = _jbrd(folder / "DSC_0001 (2).jxl")
    tif = folder / "DSC_0001 (2).tif"
    rng = np.random.default_rng(5)
    tifffile.imwrite(str(tif), rng.integers(0, 65535, (40, 56, 3), dtype=np.uint16),
                     photometric="rgb")
    t = jxl.stat().st_mtime + 30
    os.utime(tif, (t, t))                      # the TIFF is newer: a sync writes
    before = _md5(jxl)
    _box_fails(monkeypatch, enc, lambda p: p == jxl, times=99)
    argv = [folder, "--mode", "0", "--workers", "1", "--sync"]
    if guard_off:
        argv.append("--no-overwrite-guard")
    rc = _run_main(monkeypatch, enc, "jxl_tiff_encoder.py", *argv)
    assert _md5(jxl) == before, "the jbrd archive was overwritten"
    assert _rebuilt_md5(jxl) == jpeg_md5
    assert rc not in (0, None), rc


# ===================================================== A-041 transcoder convert
@real
def test_a041_convert_d0_unreadable_box_is_an_error_and_files_no_line(tmp_path, monkeypatch):
    folder = _folder(tmp_path, "JPG only")
    src = _jpeg(folder / "IMG 写真 [1].jpg", seed=3, xmp=True)
    src_md5 = _md5(src)
    # Every read of the encode's own output (its temp beside the final name).
    _box_fails(monkeypatch, tr, lambda p: p.suffix.lower() in (".tmp", ".jxl"), times=99)
    rc = _run_main(monkeypatch, tr, "jxl_jpeg_transcoder.py", folder, "--force-convert",
                   "--from-jpeg", "--distance", "0", "--mode", "0", "--workers", "1")
    jxl = src.with_suffix(".jxl")
    db = folder / "checksums.md5"
    lines = db.read_text(encoding="utf-8").splitlines() if db.exists() else []
    assert not jxl.exists(), "an output whose box could not be checked was kept"
    assert not lines, lines
    assert not list(folder.glob("*.tmp")), list(folder.iterdir())
    assert src.exists() and _md5(src) == src_md5
    assert rc not in (0, None), rc


@real
def test_a041_convert_d0_control_rebuilds_the_jpeg(tmp_path, monkeypatch):
    """Control (passes before and after): no failure, the archive rebuilds."""
    folder = _folder(tmp_path, "JPG only")
    src = _jpeg(folder / "IMG 写真 [1].jpg", seed=3, xmp=True)
    rc = _run_main(monkeypatch, tr, "jxl_jpeg_transcoder.py", folder, "--force-convert",
                   "--from-jpeg", "--distance", "0", "--mode", "0", "--workers", "1")
    jxl = src.with_suffix(".jxl")
    assert rc in (0, None)
    assert _rebuilt_md5(jxl) == _md5(src)


# ======================================================== A-042 transcoder auto
@real
def test_a042_auto_unreadable_box_at_planning_is_an_error(tmp_path, monkeypatch):
    folder = _folder(tmp_path)
    jxl, jpeg_md5 = _jbrd(folder / "a (2).jxl")
    before = _md5(jxl)
    hits = _box_fails(monkeypatch, tr, lambda p: p == jxl)
    rc = _run_main(monkeypatch, tr, "jxl_jpeg_transcoder.py", folder, "--mode", "1",
                   "--from-jxl", "--workers", "1")
    assert hits
    recovered = list((folder / tr.RECOVERED_JPEG_FOLDER).glob("*.jpg")) \
        if (folder / tr.RECOVERED_JPEG_FOLDER).exists() else []
    assert not recovered, f"a JPEG was written for an archive it could not read: {recovered}"
    assert not list(folder.rglob("*.jpg")), list(folder.rglob("*.jpg"))
    assert _md5(jxl) == before and _rebuilt_md5(jxl) == jpeg_md5
    assert rc not in (0, None), rc
    # The next run, the box readable: the bit-exact recovery.
    rc2 = _run_main(monkeypatch, tr, "jxl_jpeg_transcoder.py", folder, "--mode", "1",
                    "--from-jxl", "--workers", "1", "--sync")
    got = list(folder.rglob("*.jpg"))
    assert rc2 in (0, None) and len(got) == 1 and _md5(got[0]) == jpeg_md5, got


# ====================================================== A-158 decoder (control)
@real
def test_a158_decoder_keeps_a_jbrd_whose_box_cannot_be_read(tmp_path, monkeypatch):
    """#745 already right; pins it (mutation D08 of the audit's F5-5)."""
    folder = _folder(tmp_path)
    jxl, _m = _jbrd(folder / "DSC_0001 (2).jxl")
    _box_fails(monkeypatch, dec, lambda p: p == jxl, times=99)
    rc = _run_main(monkeypatch, dec, "jxl_tiff_decoder.py", folder, "--mode", "0",
                   "--delete-source", "--delete-confirm-off", "--workers", "1")
    assert list(folder.glob("*.tif")), "the decode did not run"
    assert jxl.exists(), "the jbrd JXL was deleted behind a TIFF of its pixels"
    assert rc in (0, 1, None), rc


# ============================================== A-149 cut jxlp codestreams
def _boxes(data: bytes):
    out, pos = [], 0
    while pos + 8 <= len(data):
        size, typ = struct.unpack(">I4s", data[pos:pos + 8])
        out.append((typ, data[pos:pos + size]))
        pos += size
    return out


def _as_jxlp(jxlc_file: Path, parts: int) -> bytes:
    """The same file with its jxlc box split into `parts` jxlp boxes."""
    data = jxlc_file.read_bytes()
    out = b""
    for typ, box in _boxes(data):
        if typ != b"jxlc":
            out += box
            continue
        payload = box[8:]
        step = -(-len(payload) // parts)
        for i in range(parts):
            idx = i | (0x80000000 if i == parts - 1 else 0)
            chunk = payload[i * step:(i + 1) * step]
            out += struct.pack(">I4s", 12 + len(chunk), b"jxlp") + struct.pack(">I", idx) + chunk
    return out


@real
def test_a149_cut_jxlp_codestream_answers_none(tmp_path):
    from PIL import Image
    d = _folder(tmp_path)
    png = d.parent / "_p.png"
    Image.fromarray(np.random.default_rng(9).integers(0, 255, (64, 80, 3),
                                                      dtype=np.uint8)).save(png)
    whole = d / "whole (2).jxl"
    r = subprocess.run(["cjxl", str(png), str(whole), "-d", "1", "--container=1"],
                       capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert any(t == b"jxlc" for t, _b in _boxes(whole.read_bytes()))
    split = d / "split [3].jxl"
    split.write_bytes(_as_jxlp(whole, 3))
    # The same codestream: the same answers (jxl-thumb's fingerprint too).
    assert common._codestream_fingerprint(split) == common._codestream_fingerprint(whole)
    assert common._codestream_digest(split) == common._codestream_digest(whole)
    assert common._codestream_digest(whole) is not None
    # Cut right after the 2nd of 3 jxlp boxes: no "last" bit anywhere.
    raw = split.read_bytes()
    jx = [i for i in range(len(raw)) if raw[i:i + 4] == b"jxlp"]
    cut = d / "cut 100%.jxl"
    cut.write_bytes(raw[:jx[2] - 4])
    assert common._codestream_fingerprint(cut) is None
    assert common._codestream_digest(cut) is None
    # Indexes out of order: not a whole codestream either.
    bad = bytearray(raw)
    bad[jx[0] + 4:jx[0] + 8] = struct.pack(">I", 1)
    swapped = d / "swapped.jxl"
    swapped.write_bytes(bytes(bad))
    assert common._codestream_fingerprint(swapped) is None
    assert common._codestream_digest(swapped) is None


def _old_fingerprint(path):
    """_codestream_fingerprint as it was at ba22530, for the byte-identity
    check below (jxl-thumb reads this value)."""
    with open(path, "rb") as f:
        end = f.seek(0, 2)
        f.seek(0)
        if f.read(2) == b"\xff\x0a":
            f.seek(0)
            length, head = end, f.read(common._THUMB_HEAD)
        else:
            length, head, found = 0, b"", False
            for typ, pos, hdr, size in common._jxl_boxes(f, end):
                skip = {b"jxlc": 0, b"jxlp": 4}.get(typ)
                if skip is None or size - hdr < skip:
                    continue
                found = True
                payload = size - hdr - skip
                length += payload
                if len(head) < common._THUMB_HEAD:
                    f.seek(pos + hdr + skip)
                    head += f.read(min(payload, common._THUMB_HEAD - len(head)))
            if not found:
                return None
    h = 0xcbf29ce484222325
    for b in head:
        h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return f"{length}:{h:016x}"


def test_a149_intact_fingerprints_do_not_change_on_real_masters():
    root = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
    files = sorted((root / "JXL_masters").glob("*.jxl")) if root.exists() else []
    files += sorted(root.glob("**/*.jxl"))[:300] if root.exists() else []
    if not files:
        pytest.skip("no real JXL fixtures (JXLPHOTO_FIXTURES / E:\\TESTE)")
    jxlp = 0
    for f in files:
        assert common._codestream_fingerprint(f) == _old_fingerprint(f), f
        with open(f, "rb") as fh:
            end = fh.seek(0, 2)
            fh.seek(0)
            if fh.read(2) != b"\xff\x0a":
                jxlp += any(t == b"jxlp" for t, *_r in common._jxl_boxes(fh, end))
    assert jxlp, "no jxlp file among the fixtures: the check proved nothing for them"


# ============================================================= static lock
# The one place has_jbrd_box may stay: the plan of where an auto run writes
# a JXL (no write, no delete hangs on it; the run itself reads the state).
_PLAN_ONLY = {"jxl_jpeg_transcoder.py": {"_auto_jxl_output"}}


def _has_jbrd_box_uses(source: str, allowed=frozenset()) -> list:
    """(line, function) of every USE of has_jbrd_box in `source` outside the
    `allowed` functions: a call by name, a call through a module or the
    script's namespace (`_common.has_jbrd_box(p)`, `g.has_jbrd_box(p)`,
    `tr.has_jbrd_box(p)`) and the name handed on as a value
    (`filter(has_jbrd_box, files)`, `check = has_jbrd_box`). What is not a
    use: its definition, and a script's module-level binding of the common
    one (`has_jbrd_box = _common.has_jbrd_box`, kept for the tests' doubles)."""
    tree = ast.parse(source)
    binding = set()
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "has_jbrd_box"
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "has_jbrd_box"):
            binding.add(id(node.value))
    found = []

    def visit(node, fn=None):
        for child in ast.iter_child_nodes(node):
            here = (child.name if isinstance(child, (ast.FunctionDef,
                                                     ast.AsyncFunctionDef)) else fn)
            used = ((isinstance(child, ast.Name) and child.id == "has_jbrd_box"
                     and isinstance(child.ctx, ast.Load))
                    or (isinstance(child, ast.Attribute) and child.attr == "has_jbrd_box"
                        and id(child) not in binding))
            if used and fn not in allowed:
                found.append((child.lineno, fn))
            visit(child, here)
    visit(tree)
    return found


def test_no_backend_decides_with_has_jbrd_box():
    found = []
    for name in ("jxl_tiff_encoder.py", "jxl_tiff_decoder.py", "jxl_jpeg_transcoder.py",
                 "jxl_recompressor.py", "jxl_photo_common.py", "jxl_photo.py"):
        found += [f"{name}:{line} in {fn}" for line, fn in _has_jbrd_box_uses(
            (REPO / name).read_text(encoding="utf-8"), _PLAN_ONLY.get(name, set()))]
    assert not found, ("has_jbrd_box answers False for a file it cannot read; a "
                       "decision must ask _jbrd_box_state and handle None: "
                       + ", ".join(found))


@pytest.mark.parametrize("line", [
    "    if has_jbrd_box(p):\n        return 1\n",
    "    if g.has_jbrd_box(p):\n        return 1\n",                  # common, through g
    "    if _common.has_jbrd_box(p):\n        return 1\n",
    "    return [f for f in files if tr.has_jbrd_box(f)]\n",          # the wizard's way
    "    return list(filter(has_jbrd_box, files))\n",                 # handed on
    "    check = has_jbrd_box\n    return check(p)\n",
])
def test_the_static_lock_sees_every_way_to_use_it(line):
    """The lock itself (the review of R1): each of these in a function that
    decides is found; the binding and the plan-only function are not."""
    src = ("has_jbrd_box = _common.has_jbrd_box\n\n\n"
           "def _auto_jxl_output(src):\n    return has_jbrd_box(src)\n\n\n"
           "def decides(g, p, files):\n" + line)
    assert _has_jbrd_box_uses(src, {"_auto_jxl_output"}) != [], line
    assert all(fn == "decides" for _l, fn in _has_jbrd_box_uses(src, {"_auto_jxl_output"}))
    clean = ("has_jbrd_box = _common.has_jbrd_box\n\n\n"
             "def _auto_jxl_output(src):\n    return has_jbrd_box(src)\n")
    assert _has_jbrd_box_uses(clean, {"_auto_jxl_output"}) == []
