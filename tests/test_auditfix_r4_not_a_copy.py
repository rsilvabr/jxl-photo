#!/usr/bin/env python3
"""R4 of the 2026-11-30 audit fixes (2.31.1-dev7), part A: only a faithful
copy proves an archive, and a file of another origin is never written over.

  A-001  encoder: --provenance adopt (with or without --no-adopt-scan) took a
         lossless JPEG archive (jbrd) for the TIFF's master, wrote XMP into it
         (the JPEG no longer rebuilt) and deleted the 16-bit TIFF behind it.
  #8     encoder: an output adopted this run is compared at ADOPT_MIN_PSNR in
         the delete gate, never at the 20 dB floor.
  A-003  decoder: a reduced TIFF (--depth 8, --matrix, --basic, an A2B
         approximation) said nothing; a later --delete-skipped deleted the
         master behind it. Now jxlphoto-reduced, plus depth/A2B/profile checks
         for the TIFFs written before it.
  #6     decoder: --overwrite --delete-source never replaces an original TIFF.
  A-059  decoder: --overwrite over a retouched decode says so.
  A-005  transcoder: a JXL without the toolkit's mark was replaced by the
         JPEG/PNG exported from it, and the export deleted.
  A-006  transcoder: an existing jbrd archive judged by a marker before its
         checksum line.
  #10    transcoder: a lineless archive whose reconstruction could not run is
         refused.
  A-020  transcoder: the keep reasons decided by the file's name.
  #5     transcoder: JXL -> 16-bit PNG + delete keeps a page of a multi-page
         TIFF and a master with an IR channel.
  A-050, A-051  transcoder auto mode over its own output.
  A-010  recompressor: a source of the run is never another item's output.
  A-142  transcoder: the T19 protection gets its test.

Real codecs and ExifTool, in folders named with Japanese, [ ], a space (and
"100%off %d" where the path reaches ExifTool/ImageMagick). Pre-fix proof: the
whole base commit extracted beside this file.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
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
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool", "jxlinfo")),
    reason="needs cjxl, djxl, jxlinfo and exiftool")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
FIXTURES = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
# The decoder's token (its REDUCED_PREFIX, checked in the control test): a
# literal here, so a pre-fix run fails on the behaviour, not on the name.
REDUCED = "jxlphoto-reduced:"


# ----------------------------------------------------------------- helpers
def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _env():
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0"}


def _script(name, *args):
    r = subprocess.run([sys.executable, str(REPO / name), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(), stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _et(*args):
    """exiftool through a UTF-8 argfile (its command line is ANSI)."""
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".args", delete=False) as f:
        f.write("-charset\nfilename=utf8\n-charset\nUTF8\n")
        for a in args:
            f.write(str(a) + "\n")
        af = f.name
    try:
        r = subprocess.run(["exiftool", "-@", af], capture_output=True, timeout=300,
                           stdin=subprocess.DEVNULL)
    finally:
        os.unlink(af)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def _relation(p) -> list:
    rc, out, _ = _et("-j", "-XMP-dc:Relation", p)
    data = json.loads(out or "[{}]")[0]
    rel = data.get("Relation")
    return [] if rel is None else [str(v) for v in (rel if isinstance(rel, list) else [rel])]


def _page(seed: int, h: int = 96, w: int = 128, grain: int = 512) -> np.ndarray:
    """A smooth 16-bit page with a little grain (lesson L5)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    base = np.stack([xx * 300 + 8000 + seed * 900, yy * 380 + 9000, (xx + yy) * 150 + 10000],
                    axis=-1)
    return (base + rng.integers(0, grain, base.shape)).clip(0, 65535).astype(np.uint16)


def _tiff(path: Path, arrays, icc=None, extrasamples=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(str(path)) as w:
        for a in arrays:
            kw = {"photometric": "rgb", "metadata": None}
            if icc is not None:
                kw["iccprofile"] = icc
            if extrasamples is not None:
                kw["extrasamples"] = extrasamples
            w.write(a, **kw)
    return path


def _png16(path: Path, a: np.ndarray):
    import struct
    import zlib
    h, w, c = a.shape
    raw = b"".join(b"\x00" + a[y].astype(">u2").tobytes() for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2 if c == 3 else 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def _cjxl(src: Path, dst: Path, *flags):
    """cjxl through a plain scratch folder (the test's own tool, not the
    script under test), then moved to `dst`."""
    plain = Path(tempfile.mkdtemp(prefix="r4cjxl_"))
    try:
        a = plain / ("in" + src.suffix)
        shutil.copyfile(src, a)
        b = plain / "out.jxl"
        r = subprocess.run(["cjxl", str(a), str(b), *flags], capture_output=True, timeout=300)
        assert r.returncode == 0, r.stderr[-2000:]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(b), str(dst))
    finally:
        shutil.rmtree(plain, ignore_errors=True)
    return dst


def _jpeg(path: Path, arr8: np.ndarray, quality=95):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr8).save(path, quality=quality)
    return path


def _older(p: Path, seconds=3600):
    t = time.time() - seconds
    os.utime(p, (t, t))


def _newer(p: Path, seconds=60):
    t = time.time() + seconds
    os.utime(p, (t, t))


# ================================================= item 1 — A-001 (encoder)
def _adopt_jbrd_layout(root: Path):
    src, out = root / "src", root / "out"
    a16 = _page(1)
    tif = _tiff(src / "foto (1).tif", [a16])
    jpg = _jpeg(root / "export 写真.jpg", (a16 >> 8).astype(np.uint8))
    jxl = _cjxl(jpg, out / "foto (1).jxl", "--lossless_jpeg=1", *tr._jpeg_archive_flags())
    _older(tif)
    assert tr._jbrd_box_state(jxl) is True
    return src, out, tif, jpg, jxl


@real
@pytest.mark.parametrize("scan", [True, False], ids=["scan", "no-adopt-scan"])
def test_a001_adopt_never_takes_a_jbrd_archive(tmp_path, scan):
    root = tmp_path / HOSTILE
    src, out, tif, jpg, jxl = _adopt_jbrd_layout(root)
    before = jxl.read_bytes()
    rc, log = _script("jxl_tiff_encoder.py", src, out, "--mode", "2", "--sync",
                      "--delete-source", "--delete-skipped", "--provenance", "adopt",
                      "--delete-confirm-off", "--workers", "1",
                      *([] if scan else ["--no-adopt-scan"]))
    assert tif.exists(), log[-3000:]
    assert jxl.read_bytes() == before, "the jbrd archive was rewritten"
    assert tr._jxl_reconstruct_md5(jxl) == _md5(jpg), "the archive no longer rebuilds its JPEG"
    assert "lossless JPEG archive" in log, log[-3000:]
    assert "ADOPTED without proof" not in log


@real
def test_a001_a_jbrd_is_never_stamped_nor_proves_a_tiff(tmp_path):
    root = tmp_path / HOSTILE
    src, out, tif, jpg, jxl = _adopt_jbrd_layout(root)
    enc.setup_logger()
    before = jxl.read_bytes()
    why = enc._rewrite_master_relation(jxl, ["-XMP-dc:Relation+=jxlphoto-src:0123"], "0123")
    assert why and "jbrd" in why, why
    assert jxl.read_bytes() == before
    assert enc._jxl_is_lossless(jxl) is None, "a jbrd is lossless of a JPEG, not of a TIFF"
    # The markers of the v2.0 era written into it, naming THIS TIFF: still no proof.
    rc, _o, err = _et("-overwrite_original",
                      f"-XMP-dc:Relation+=jxlphoto-src:{enc._source_path_id(tif)}",
                      f"-XMP-dc:Relation+=jxlphoto-srcsum:{enc._file_content_id(tif)}", jxl)
    assert rc == 0, err
    assert tr._jbrd_box_state(jxl) is True
    proof = enc._skipped_archive_proof([(tif, jxl)])
    assert proof == {(os.path.normcase(str(tif)), os.path.normcase(str(jxl))): False}


# ================================================= item 2 — decision #8
def _lossy_unmarked_output(root: Path, sigma: int):
    src, out = root / "src", root / "out"
    # More grain than the noise put on it below: an archive that shows another
    # grain than its TIFF's is another photo's (3.0.0-beta2, _parts_differ).
    a16 = _page(2, grain=2048)
    tif = _tiff(src / "DSC_0001 (2).tif", [a16])
    rng = np.random.default_rng(7)
    noisy = (a16.astype(np.int64) + rng.normal(0, sigma, a16.shape).round()).clip(0, 65535)
    png = root / "noisy 写真.png"
    _png16(png, noisy.astype(np.uint16))
    jxl = _cjxl(png, out / "DSC_0001 (2).jxl", "-d", "0.1", "-e", "3", "--container=1")
    # An older master's record (dc:Description): MASTER_MAX_DISTANCE reads 0.05.
    rc, _o, err = _et("-overwrite_original", "-XMP-dc:Description=cjxl d=0.05 e=7", jxl)
    assert rc == 0, err
    # Round 124: an archive that holds its TIFF's tags (a bare cjxl output
    # holds none: its TIFF is then kept for the metadata it left out, not by
    # the PSNR floor this test is about). ExifTool expands a '%' in a
    # -tagsfromfile name (#550): the tags come from a plain-named copy.
    plain = Path(tempfile.mkdtemp(prefix="d8tags_")) / "t.tif"
    shutil.copy2(tif, plain)
    rc, _o, err = _et("-overwrite_original", "-api", "NoMandatory=1", "-ExifByteOrder=II",
                      "-tagsfromfile", plain, "-exif:all", "-unsafe",
                      "-IFD0:XResolution", "-IFD0:YResolution", "-IFD0:ResolutionUnit",
                      "-IFD0:Software", jxl)
    shutil.rmtree(plain.parent, ignore_errors=True)
    assert rc == 0, err
    _older(tif)
    return src, out, tif, jxl


@real
@pytest.mark.parametrize("sigma,kept", [(2600, True), (380, False)], ids=["28dB", "45dB"])
def test_d8_an_adopted_output_is_compared_at_adopt_min_psnr(tmp_path, sigma, kept):
    root = tmp_path / HOSTILE
    src, out, tif, jxl = _lossy_unmarked_output(root, sigma)
    rc, log = _script("jxl_tiff_encoder.py", src, out, "--mode", "2", "--sync",
                      "--delete-source", "--delete-skipped", "--provenance", "adopt",
                      "--no-adopt-scan", "--delete-confirm-off", "--workers", "1",
                      "--distance", "0.1")
    assert "ADOPTED without proof" in log, log[-3000:]
    assert tif.exists() is kept, log[-3000:]
    if kept:
        assert f"below the {enc.ADOPT_MIN_PSNR} dB floor" in _flat(log), log[-3000:]


# ================================================= item 3 — A-003 (decoder)
def _decoded_master(root: Path, *decode_flags, icc=True, enc_flags=("--distance", "0")):
    src = root / "TIFF"
    _tiff(src / "foto [1].tif", [_page(3)], icc=rec._adobe_rgb_icc_bytes() if icc else None)
    jxld = root / "JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, jxld, "--mode", "0", *enc_flags,
                      "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    jxl = jxld / "foto [1].jxl"
    back = root / "BACK"
    rc, log = _script("jxl_tiff_decoder.py", jxld, back, "--mode", "0", "--workers", "1",
                      *decode_flags)
    assert rc == 0, log[-3000:]
    tif = back / "foto [1].tif"
    assert tif.exists(), log[-3000:]
    return jxl, tif, back


def _second_run_delete_skipped(jxl: Path, back: Path):
    return _script("jxl_tiff_decoder.py", jxl.parent, back, "--mode", "0", "--workers", "1",
                   "--delete-source", "--delete-skipped", "--delete-confirm-off")


def _strip_reduced(tif: Path):
    for t in _relation(tif):
        if t.startswith(REDUCED):
            rc, _o, err = _et("-overwrite_original", f"-XMP-dc:Relation-={t}", tif)
            assert rc == 0, err
    assert not any(t.startswith(REDUCED) for t in _relation(tif))


@real
@pytest.mark.parametrize("flags,codes,enc_flags", [
    (("--depth", "8"), {"depth8"}, ("--distance", "0")),
    # A lossy master: since 2.31.1-dev9 (A-033) --matrix refuses a lossless
    # one, which djxl does not decode into the linear space asked for.
    (("--matrix", "--target-icc", "sRGB"), {"matrix", "target-icc"}, ("--distance", "1")),
], ids=["depth8", "matrix"])
@pytest.mark.parametrize("token", ["token", "token-removed"])
def test_a003_a_reduced_tiff_never_deletes_its_master(tmp_path, flags, codes, enc_flags, token):
    pytest.importorskip("PIL.ImageCms")
    root = tmp_path / HOSTILE
    jxl, tif, back = _decoded_master(root, *flags, enc_flags=enc_flags)
    assert any(t.startswith("jxlphoto-src:") for t in _relation(tif))     # still ours
    if token == "token":
        got = {t[len(REDUCED):] for t in _relation(tif) if t.startswith(REDUCED)}
        assert got == codes, _relation(tif)
    else:
        _strip_reduced(tif)                 # a TIFF written before the token
    _older(jxl)
    rc, log = _second_run_delete_skipped(jxl, back)
    assert jxl.exists(), log[-3000:]
    assert "KEPT" in log, log[-3000:]


@real
@pytest.mark.parametrize("token", ["token", "token-removed"])
def test_a003_basic_keeps_the_master(tmp_path, token):
    """A lossy master whose profile is in XMP only (the cautious strategy's
    "skip"): --basic attaches djxl's profile instead — not a copy."""
    root = tmp_path / HOSTILE
    jxl, tif, back = _decoded_master(root, "--basic", enc_flags=(
        "--distance", "0.5", "--icc-png-strategy", "skip"))
    rel = _relation(tif)
    if token == "token":
        assert REDUCED + "basic" in rel, rel
    else:
        _strip_reduced(tif)
    _older(jxl)
    rc, log = _second_run_delete_skipped(jxl, back)
    assert jxl.exists(), log[-3000:]


@real
def test_a003_depth8_of_a_master_without_a_depth_record_keeps_it(tmp_path):
    """The review's: a master with no jxlphoto-depth (written before that
    mark, or another program's) decoded at --depth 8 by a version without the
    token. The run itself calls that decode reduced ("unrecorded bit depth"),
    so a later --delete-skipped must too: "cannot tell" is not "8 bits"."""
    root = tmp_path / HOSTILE
    src = root / "TIFF"
    _tiff(src / "foto [1].tif", [_page(3)], icc=rec._adobe_rgb_icc_bytes())
    jxld = root / "JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, jxld, "--mode", "0", "--distance", "0",
                      "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    jxl = jxld / "foto [1].jxl"
    depth = [t for t in _relation(jxl) if t.startswith("jxlphoto-depth:")]
    assert depth, _relation(jxl)
    rc, _o, err = _et("-overwrite_original", *[f"-XMP-dc:Relation-={t}" for t in depth], jxl)
    assert rc == 0, err
    assert not any(t.startswith("jxlphoto-depth:") for t in _relation(jxl))
    back = root / "BACK"
    rc, log = _script("jxl_tiff_decoder.py", jxld, back, "--mode", "0", "--workers", "1",
                      "--depth", "8")
    assert rc == 0, log[-3000:]
    tif = back / "foto [1].tif"
    with tifffile.TiffFile(str(tif)) as t:
        assert t.pages[0].bitspersample == 8
    _strip_reduced(tif)                     # a TIFF written before the token
    _older(jxl)
    rc, log = _second_run_delete_skipped(jxl, back)
    assert jxl.exists(), log[-3000:]
    assert "KEPT" in log and "records no bit depth" in _flat(log), log[-3000:]


@real
def test_a003_control_a_faithful_decode_still_deletes(tmp_path):
    root = tmp_path / HOSTILE
    jxl, tif, back = _decoded_master(root)
    assert not any(t.startswith(REDUCED) for t in _relation(tif))
    _older(jxl)
    rc, log = _second_run_delete_skipped(jxl, back)
    assert rc == 0, log[-3000:]
    assert not jxl.exists(), log[-3000:]


@real
def test_a003_the_token_never_reaches_a_master(tmp_path):
    assert getattr(dec, "REDUCED_PREFIX", None) == REDUCED
    root = tmp_path / HOSTILE
    jxl, tif, back = _decoded_master(root, "--depth", "8")
    assert any(t.startswith(REDUCED) for t in _relation(tif))
    out = root / "again"
    rc, log = _script("jxl_tiff_encoder.py", back, out, "--mode", "0", "--distance", "0",
                      "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    master = out / "foto [1].jxl"
    assert not any(t.startswith(REDUCED) for t in _relation(master))


_A2B = FIXTURES / "TIFF_scans_varied" / "rgb16_sfproft_linear__0005.tif"


@real
@pytest.mark.skipif(not _A2B.is_file(), reason="needs the A2B scan fixture")
@pytest.mark.parametrize("token", ["token", "token-removed"])
def test_a003_an_a2b_approximation_never_deletes_its_master(tmp_path, token):
    root = tmp_path / HOSTILE
    src = root / "TIFF"
    src.mkdir(parents=True)
    shutil.copy2(_A2B, src / "scan (1).tif")
    jxld = root / "JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, jxld, "--mode", "0", "--distance", "1",
                      "--scan-distance", "1", "--eight-bit-distance", "1", "--workers", "1",
                      "--icc-png-strategy", "always")
    assert rc == 0, log[-3000:]
    back = root / "BACK"
    rc, log = _script("jxl_tiff_decoder.py", jxld, back, "--mode", "0", "--workers", "1")
    tif = back / "scan (1).tif"
    assert tif.exists(), log[-3000:]
    if token == "token":
        assert REDUCED + "a2b" in _relation(tif), log[-3000:]
    else:
        _strip_reduced(tif)
    for j in jxld.glob("*.jxl"):
        _older(j)
    jxls = sorted(jxld.glob("*.jxl"))
    rc, log = _script("jxl_tiff_decoder.py", jxld, back, "--mode", "0", "--workers", "1",
                      "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert all(j.exists() for j in jxls), log[-3000:]


# ================================================= item 4 — decision #6
@real
@pytest.mark.parametrize("mode", ["0", "1", "3", "8"])
def test_d6_overwrite_delete_never_replaces_an_original_tiff(tmp_path, mode):
    root = tmp_path / HOSTILE / "lib"
    src = root / "t"
    _tiff(src / "DSC_0001 (2).tif", [_page(4)])
    rc, log = _script("jxl_tiff_encoder.py", src, root / "m", "--mode", "0", "--distance", "0",
                      "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    lib = root / "m"
    jxl = lib / "DSC_0001 (2).jxl"
    rc, log = _script("jxl_tiff_decoder.py", lib, "--mode", mode, "--workers", "1")
    assert rc == 0, log[-3000:]
    tifs = list(lib.rglob("*.tif"))
    assert len(tifs) == 1, (tifs, log[-2000:])
    tif = tifs[0]
    # The "original master": a TIFF without its own jxlphoto-src marker.
    rc, _o, err = _et("-overwrite_original", "-XMP-dc:Relation=", tif)
    assert rc == 0, err
    assert not any(t.startswith("jxlphoto-src:") for t in _relation(tif))
    before = _md5(tif)
    rc, log = _script("jxl_tiff_decoder.py", lib, "--mode", mode, "--workers", "1",
                      "--overwrite", "--delete-source", "--delete-confirm-off")
    assert jxl.exists(), log[-3000:]
    assert _md5(tif) == before, "the original TIFF was replaced"
    assert "refusing to overwrite" in _flat(log), log[-3000:]


@real
def test_d6_overwrite_without_delete_still_replaces_it(tmp_path):
    root = tmp_path / HOSTILE / "lib"
    _tiff(root / "t" / "a (1).tif", [_page(5)])
    rc, log = _script("jxl_tiff_encoder.py", root / "t", root / "m", "--mode", "0",
                      "--distance", "0", "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    rc, log = _script("jxl_tiff_decoder.py", root / "m", "--mode", "0", "--workers", "1")
    tif = root / "m" / "a (1).tif"
    _et("-overwrite_original", "-XMP-dc:Relation=", tif)
    before = _md5(tif)
    rc, log = _script("jxl_tiff_decoder.py", root / "m", "--mode", "0", "--workers", "1",
                      "--overwrite")
    assert rc == 0, log[-3000:]
    assert _md5(tif) != before, "--overwrite without a delete is as documented"


# ================================================= item 5 — A-059
def _retouch(tif: Path):
    """New pixels, the same XMP (marker and pixel record included). The copy
    ExifTool reads with -tagsfromfile sits in a plain folder: it expands a
    '%' in that name (#550)."""
    plain = Path(tempfile.mkdtemp(prefix="r4retouch_"))
    orig = plain / "orig.tif"
    shutil.copy2(tif, orig)
    a = tifffile.imread(str(tif)).copy()
    a[:8, :8] = 0
    tifffile.imwrite(str(tif), a, photometric="rgb", metadata=None)
    rc, _o, err = _et("-overwrite_original", "-tagsfromfile", orig, "-all:all", tif)
    assert rc == 0, err
    shutil.rmtree(plain, ignore_errors=True)
    assert any(t.startswith("jxlphoto-pixsum:") for t in _relation(tif))


@real
def test_a059_overwrite_says_it_replaced_an_edited_tiff(tmp_path):
    root = tmp_path / HOSTILE
    jxl, tif, back = _decoded_master(root)
    _retouch(tif)
    rc, log = _script("jxl_tiff_decoder.py", jxl.parent, back, "--mode", "0", "--workers", "1",
                      "--overwrite")
    assert rc == 0, log[-3000:]
    assert tifffile.imread(str(tif))[:8, :8].any(), "--overwrite replaces it (as documented)"
    flat = _flat(log)
    assert "replaced an edited TIFF: foto [1].tif" in flat, log[-3000:]
    assert "Edited TIFFs replaced (1):" in flat, log[-3000:]
    assert not any(l.startswith("ERROR") and "edited" in l.lower() for l in log.splitlines())


@real
def test_a059_an_untouched_decode_replaced_says_nothing(tmp_path):
    root = tmp_path / HOSTILE
    jxl, tif, back = _decoded_master(root)
    rc, log = _script("jxl_tiff_decoder.py", jxl.parent, back, "--mode", "0", "--workers", "1",
                      "--overwrite")
    assert rc == 0, log[-3000:]
    assert "Edited TIFFs replaced" not in log and "replaced an edited" not in log


# ================================================= item 6 — A-005, A-006
def _master_and_export(folder: Path, fmt: str):
    """A lossless JXL with no toolkit mark (another program's) + the export
    the transcoder made of it (its jxlphoto-src names the JXL)."""
    folder.mkdir(parents=True, exist_ok=True)
    png = folder.parent / "m16 写真.png"
    _png16(png, _page(6))
    jxl = _cjxl(png, folder / "DSC_0001 (2).jxl", "-d", "0", "-e", "3")
    png.unlink()
    _older(jxl)
    extra = ["--format", "png", "--bit-depth", "16"] if fmt == "png" else ["--format", "jpeg"]
    rc, log = _script("jxl_jpeg_transcoder.py", jxl, "--force-convert", "--decode", "--mode", "0",
                      "--workers", "1", *extra)
    exp = jxl.with_suffix("." + ("png" if fmt == "png" else "jpg"))
    assert exp.exists(), log[-3000:]
    return jxl, exp


@real
@pytest.mark.parametrize("how", [
    ("jpeg", ["--force-transcode"]),
    ("jpeg", ["--force-convert", "--from-jpeg"]),
    ("png", ["--force-convert"]),
    ("png", ["--force-convert", "--overwrite"]),
    ("jpeg", []),                                              # auto
], ids=["transcode", "convert-jpeg", "convert-png", "convert-png-overwrite", "auto"])
def test_a005_an_export_never_comes_back_over_its_master(tmp_path, how):
    fmt, flags = how
    d = tmp_path / HOSTILE / "01_Z7"
    jxl, exp = _master_and_export(d, fmt)
    before = _md5(jxl)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "0", "--workers", "1", *flags,
                      "--sync", "--delete-source", "--delete-confirm-off")
    assert _md5(jxl) == before, log[-3000:]
    assert exp.exists(), log[-3000:]
    if not flags:
        assert rc == 2, log[-3000:]


@real
def test_a005_convert_replaces_an_unmarked_jxl_only_with_overwrite(tmp_path):
    d = tmp_path / HOSTILE / "c"
    d.mkdir(parents=True)
    png = d / "shot (1).png"
    _png16(png, _page(8))
    other = d.parent / "other 写真.png"
    _png16(other, _page(9))
    jxl = _cjxl(other, d / "shot (1).jxl", "-d", "0", "-e", "3")     # unmarked, not an export
    _older(jxl)
    before = _md5(jxl)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--force-convert", "--mode", "0",
                      "--workers", "1", "--sync")
    assert _md5(jxl) == before, log[-3000:]
    assert "no jxlphoto-src marker" in _flat(log), log[-3000:]
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--force-convert", "--mode", "0",
                      "--workers", "1", "--overwrite")
    assert rc == 0, log[-3000:]
    assert _md5(jxl) != before, "--overwrite typed replaces it"


@real
def test_a005_control_a_sync_over_own_outputs_is_not_refused(tmp_path):
    d = tmp_path / HOSTILE / "own"
    d.mkdir(parents=True)
    png = d / "shot (2).png"
    _png16(png, _page(10))
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--force-convert", "--mode", "0",
                      "--workers", "1")
    assert rc == 0, log[-3000:]
    jxl = d / "shot (2).jxl"
    assert jxl.exists()
    _newer(png)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--force-convert", "--mode", "0",
                      "--workers", "1", "--sync")
    assert rc == 0, log[-3000:]
    assert "RECONVERT" in log and "REFUSING" not in log, log[-3000:]


def _v20_archive(d: Path):
    """Auto mode 1 archives a JPEG; then the v2.0.0-2.0.3 markers naming the
    JPEG's path are written into the archive (as those versions did)."""
    x = d / "DSC_0001 (2).jpg"
    _jpeg(x, (_page(11) >> 8).astype(np.uint8), quality=90)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    arch = d / tr.CONVERTED_JXL_FOLDER / "DSC_0001 (2).jxl"
    assert arch.exists(), log[-3000:]
    st = arch.stat()
    rc, _o, err = _et("-overwrite_original",
                      f"-XMP-dc:Relation+=jxlphoto-src:{tr._source_path_id(x)}",
                      "-XMP-dc:Relation+=jxlphoto-srcsum:0123456789abcdef", arch)
    assert rc == 0, err
    os.utime(arch, ns=(st.st_atime_ns, st.st_mtime_ns))
    return x, arch


@real
def test_a006_a_jbrd_is_judged_by_its_checksum_not_its_marker(tmp_path):
    d = tmp_path / HOSTILE / "a6"
    d.mkdir(parents=True)
    x, arch = _v20_archive(d)
    before = _md5(arch)
    data = x.read_bytes()
    x.write_bytes(data[:2] + b"\xff\xfe\x00\x0bedited!!!" + data[2:])
    _newer(x, 120)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "1", "--workers", "1", "--sync")
    assert _md5(arch) == before, log[-3000:]
    assert "REFUSING" in log and "DIFFERENT JPEG" in _flat(log), log[-3000:]


@real
def test_a006_an_export_archive_with_overwrite_is_never_another_source(tmp_path):
    d = tmp_path / HOSTILE / "b6"
    d.mkdir(parents=True)
    png = d / "c (1).png"
    _png16(png, _page(12))
    rc, log = _script("jxl_jpeg_transcoder.py", png, "--force-convert", "--mode", "0",
                      "--workers", "1")
    assert rc == 0, log[-3000:]
    png.unlink()
    rc, log = _script("jxl_jpeg_transcoder.py", d / "c (1).jxl", "--force-convert", "--decode",
                      "--format", "jpeg", "--mode", "0", "--workers", "1")
    assert (d / "c (1).jpg").exists(), log[-3000:]
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "1", "--workers", "1", "--from-jpeg")
    arch = d / tr.CONVERTED_JXL_FOLDER / "c (1).jxl"
    assert arch.exists(), log[-3000:]
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "1", "--workers", "1", "--from-jpeg",
                      "--overwrite")
    assert "different source" not in log, log[-3000:]
    assert rc == 0, log[-3000:]


# ================================================= item 7 — decision #10
@real
def test_d10_a_lineless_archive_whose_rebuild_fails_is_refused(tmp_path, monkeypatch):
    d = tmp_path / HOSTILE / "d10"
    jpg = _jpeg(d / "p (1).jpg", (_page(13) >> 8).astype(np.uint8))
    other = _jpeg(d.parent / "other.jpg", (_page(14) >> 8).astype(np.uint8))
    jxl = _cjxl(other, d / "p (1).jxl", "--lossless_jpeg=1", *tr._jpeg_archive_flags())
    assert tr.read_md5_db(jxl) is None
    tr.setup_logger()

    def timeout(*a, **k):
        raise subprocess.TimeoutExpired("djxl", 1)
    monkeypatch.setattr(tr, "_run_to_memory", timeout)
    why = tr._lineless_archive_refusal(jxl, jpg, False)
    assert why and "could not rebuild" in why, why
    kept, refused = tr._foreign_overwrite_filter([(jpg, jxl)], False, lambda s, o: True,
                                                 lossless_route=True)
    assert kept == [] and refused, refused
    # A dry run runs no subprocess and refuses nothing for it.
    calls = []
    monkeypatch.setattr(tr, "_run_to_memory", lambda *a, **k: calls.append(a))
    kept, refused = tr._foreign_overwrite_filter([(jpg, jxl)], False, lambda s, o: True,
                                                 dry_run=True, lossless_route=True)
    assert calls == [] and kept == [(jpg, jxl)] and refused == []


# ================================================= item 8 — A-020
_ULTRA = FIXTURES / "JPEG_varied" / "mpo_pixel7a_gainmap_urniso__PXL_20250111_150408169~2.jpg"


@real
@pytest.mark.skipif(not _ULTRA.is_file(), reason="needs the Ultra HDR JPEG fixture")
def test_a020_an_ultra_hdr_jpeg_named_png_keeps_its_gain_map(tmp_path):
    d = tmp_path / HOSTILE / "e6"
    d.mkdir(parents=True)
    src = d / "ultrahdr named.png"
    shutil.copy2(_ULTRA, src)
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--force-convert", "--distance", "1",
                      "--mode", "0", "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert src.exists(), log[-3000:]
    assert "gain map" in _flat(log), log[-3000:]


def test_a020_the_keep_reasons_read_the_content(tmp_path, monkeypatch):
    d = tmp_path / HOSTILE / "e6b"
    src = _jpeg(d / "x.jpg", np.zeros((16, 16, 3), np.uint8))
    named = d / "x named.png"
    src.rename(named)
    out = d / "x named.jxl"
    out.write_bytes(b"\xff\x0a" + b"\0" * 32)                  # a bare codestream: no jbrd
    monkeypatch.setattr(tr, "_jpeg_gain_map", lambda p: "Ultra HDR (test)")
    monkeypatch.setattr(tr, "_jpeg_trailer_reason", lambda p: "a Motion Photo's video")
    assert "gain map" in tr._gain_map_keep_reason(named, out)
    assert "Motion Photo" in tr._jpeg_trailer_keep_reason(named, out)
    assert tr._is_jpeg_file(named) is True
    png = d / "real.png"
    _png16(png, np.zeros((4, 4, 3), np.uint16))
    assert tr._gain_map_keep_reason(png, out) is None
    assert tr._is_jpeg_file(png) is False


# ================================================= item 9 — decision #5
def _png16_decode_delete(jxl: Path):
    return _script("jxl_jpeg_transcoder.py", jxl.parent, "--force-convert", "--decode",
                   "--format", "png", "--bit-depth", "16", "--mode", "0", "--workers", "1",
                   "--delete-source", "--delete-confirm-off")


@real
@pytest.mark.parametrize("kind", ["two-pages", "rgb+ir", "control"])
def test_d5_png16_delete_keeps_a_page_or_an_ir_master(tmp_path, kind):
    root = tmp_path / HOSTILE
    src = root / "TIFF"
    if kind == "two-pages":
        _tiff(src / "scan (1).tif", [_page(15), _page(16)])
    elif kind == "rgb+ir":
        a = _page(17)
        ir = _page(18)[..., :1]
        _tiff(src / "scan (1).tif", [np.concatenate([a, ir], axis=-1)], extrasamples=(0,))
    else:
        _tiff(src / "scan (1).tif", [_page(19)])
    jxld = root / "JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, jxld, "--mode", "0", "--distance", "0",
                      "--scan-distance", "0", "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    main = jxld / "scan (1).jxl"
    assert main.exists(), log[-3000:]
    for j in list(jxld.glob("*.jxl")):
        if j != main:
            j.unlink()                          # judge the main page alone
    rc, log = _png16_decode_delete(main)
    assert main.with_suffix(".png").exists(), log[-3000:]
    if kind == "control":
        assert not main.exists(), log[-3000:]
    else:
        assert main.exists(), log[-3000:]
        assert ("multi-page TIFF" if kind == "two-pages" else "infrared") in _flat(log)


# ================================================= item 10 — A-050, A-051
@real
def test_a050_auto_three_times_over_its_own_png_output(tmp_path):
    d = tmp_path / HOSTILE / "png"
    d.mkdir(parents=True)
    _png16(d / "shot (3).png", _page(20))
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "0", "--workers", "1")
    assert rc == 0, log[-3000:]
    after1 = sorted(p.name for p in d.iterdir())
    for _ in range(2):
        rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "0", "--workers", "1")
        assert rc == 0, log[-3000:]
        assert sorted(p.name for p in d.iterdir()) == after1, log[-3000:]


@real
def test_a050_mode3_does_not_decode_its_own_archives(tmp_path):
    root = tmp_path / HOSTILE / "lib"
    _jpeg(root / "ev 1" / "p (1).jpg", (_page(21) >> 8).astype(np.uint8))
    rc, log = _script("jxl_jpeg_transcoder.py", root, "--mode", "3", "--workers", "1")
    assert rc == 0, log[-3000:]
    files1 = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    rc, log = _script("jxl_jpeg_transcoder.py", root, "--mode", "3", "--workers", "1")
    assert rc == 0, log[-3000:]
    files2 = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    assert files2 == files1, (files1, files2)


@real
def test_a051_auto_three_times_over_a_jpeg_extension(tmp_path):
    d = tmp_path / HOSTILE / "jpeg"
    _jpeg(d / "photo (1).jpeg", (_page(22) >> 8).astype(np.uint8))
    for i in range(3):
        rc, log = _script("jxl_jpeg_transcoder.py", d, "--mode", "0", "--workers", "1")
        assert rc == 0, (i, log[-3000:])
        assert not (d / "photo (1).jpg").exists(), (i, log[-3000:])
    assert (d / "photo (1).jxl").exists()


# ================================================= item 11 — A-010
@real
def test_a010_a_source_of_the_run_is_never_another_items_output(tmp_path):
    root = tmp_path / HOSTILE
    src = root / "TIFF"
    _tiff(src / "DSC_0001 (2).tif", [_page(23)])
    lib = root / "16B_JXL"
    rc, log = _script("jxl_tiff_encoder.py", src, lib, "--mode", "0", "--distance", "0",
                      "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    other_png = root / "other.png"
    _png16(other_png, _page(24))
    foreign = _cjxl(other_png, lib / "from_lightroom" / "DSC_0001 (2).jxl", "-d", "1")
    _older(foreign)
    before = _md5(foreign)
    rc, log = _script("jxl_recompressor.py", lib, lib / "from_lightroom", "--mode", "2",
                      "--distance", "1", "--on-unknown", "skip", "--workers", "1")
    assert rc == 2, log[-3000:]
    assert _md5(foreign) == before, "the other program's JXL was overwritten"
    assert "another source of this run" in _flat(log), log[-3000:]


# ================================================= item 12 — A-142 (T19)
@real
def test_a142_a_skipped_output_of_another_photo_never_deletes_the_jpeg(tmp_path):
    d = tmp_path / HOSTILE / "t19"
    jpg = _jpeg(d / "photo (1).jpg", (_page(25) >> 8).astype(np.uint8))
    elsewhere = tmp_path / HOSTILE / "elsewhere"
    _jpeg(elsewhere / "photo (1).jpg", (_page(26) >> 8).astype(np.uint8))
    rc, log = _script("jxl_jpeg_transcoder.py", elsewhere, "--force-convert", "--from-jpeg",
                      "--mode", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    made = elsewhere / tr.CONVERTED_JXL_FOLDER / "photo (1).jxl"
    assert made.exists(), log[-3000:]
    target = d / tr.CONVERTED_JXL_FOLDER / "photo (1).jxl"
    target.parent.mkdir(parents=True)
    shutil.copy2(made, target)          # its marks name ANOTHER file; srcsum not this one
    rc, log = _script("jxl_jpeg_transcoder.py", d, "--force-convert", "--from-jpeg",
                      "--mode", "1", "--workers", "1", "--delete-source", "--delete-skipped",
                      "--delete-confirm-off")
    assert jpg.exists(), log[-3000:]
    # Until 3.0.0-beta1 a SKIP, exit 0: its JPEG was in no JXL, and nobody said so.
    assert rc == 1 and "NOT ARCHIVED: 1 file(s)" in log, log[-3000:]
