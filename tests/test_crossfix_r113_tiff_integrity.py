#!/usr/bin/env python3
"""Round 113 of the cross-review fixes (2.31.1-dev14): a damaged TIFF at the
encoder's input and at the decoder's output.

  U-01  encoder: a TIFF cut short, with a strip of no bytes or outside the
        file, a Deflate strip that does not inflate, or a strip tifffile only
        LOGS about (LZW/PackBits) is an ERROR — no JXL, the TIFF kept, exit 1
        (the owner's decision D-2). tifffile padded such strips with zeros, the
        round-trip check read the same zeros ("pixel-identical") and the TIFF
        was deleted (`-k encoder_damaged`, `-k strict_read`, `-k workers`).
  U-11  encoder: a chain of pages whose next IFD lies outside the file —
        tifffile returned fewer pages, no exception: two pages of three were
        archived and the TIFF deleted (`-k chain`).
  U-05  decoder: the TIFF it writes is read back whole and compared with the
        pixel sum computed before the write, in the worker and again in the
        delete gate (`-k decoder`).
  U-32  `_canon_for_compare` compares uint8/uint16 only (`-k canon`).
  The reader that is not tifffile: `_tiff_structure_problem` on 16 sound
  forms and their damages, the real fixtures, and a fuzz that no exception
  escapes (`-k structure`); tifffile's logger tied to the thread that reads
  (`-k strict_watch`).
  The checker's corrections: a Shift-JIS text tag is not damage (`-k b1`),
  a JPEG strip cut short is (`-k b2`), nested strict blocks (`-k m1`), the
  decoder's read-back one page at a time (`-k m2`), pages counted from 1
  (`-k m4`).

Real codecs and ExifTool, in folders named with Japanese, [ ], a space and
"100%off %d". Pre-fix proof: the base commit (ed31c3b, v2.31.1-dev13)
extracted with this file in its tests folder.
"""

import hashlib
import logging
import os
import shutil
import struct
import subprocess
import sys
import threading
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


@pytest.fixture(autouse=True)
def tifffile_speaks():
    """The window's modules hush tifffile's log for their whole process, and another
    test of this worker may have loaded them. The scripts never run in that process."""
    lg = logging.getLogger("tifffile")
    was, off = lg.level, logging.root.manager.disable
    lg.setLevel(logging.NOTSET)
    logging.disable(logging.NOTSET)
    yield
    lg.setLevel(was)
    logging.disable(off)

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
FIXTURES = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
DAMAGED = "damaged or cut short"


# ----------------------------------------------------------------- helpers
def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _env(tmp_path):
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "APPDATA": str(tmp_path / "appdata"),
            "PYTHONIOENCODING": "utf-8"}


def _script(tmp_path, name, *args):
    r = subprocess.run([sys.executable, str(REPO / name), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(tmp_path), stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _main(mod, monkeypatch, tmp_path, *args):
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setattr(sys, "argv", [mod.__name__ + ".py", *map(str, args)])
    try:
        mod.main()
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (1 if e.code else 0)
    return 0


def _flat(text: str) -> str:
    return " ".join(text.split())


def _img(h=64, w=80, seed=1, gray=False, dtype=np.uint16):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    a = np.stack([(xx * 200 + yy * 3) % 60000, (yy * 250) % 60000,
                  ((xx + yy) * 100) % 60000], -1) + rng.integers(0, 50, (h, w, 3))
    a = a.astype(np.uint16)
    if gray:
        a = a[:, :, 0]
    if dtype == np.uint8:
        a = (a >> 8).astype(np.uint8)
    return np.ascontiguousarray(a)


_PACK = {2: "H", 4: "I", 8: "Q"}
_TYPE_SIZE = {3: 2, 4: 4, 16: 8}


def _layout(p, page=0):
    """(byteorder, offsets, counts, where the offsets are stored, their element
    size, where the counts are stored, their element size)."""
    with tifffile.TiffFile(str(p)) as t:
        pg = t.pages[page]
        tiled = pg.is_tiled
        otag = pg.tags[324 if tiled else 273]
        ctag = pg.tags[325 if tiled else 279]
        return (t.byteorder, list(pg.dataoffsets), list(pg.databytecounts),
                otag.valueoffset, _TYPE_SIZE[int(otag.dtype)],
                ctag.valueoffset, _TYPE_SIZE[int(ctag.dtype)])


def _put(p, at, size, bo, value):
    with open(p, "r+b") as f:
        f.seek(at)
        f.write(struct.pack(bo + _PACK[size], value))


def damage(p, kind):
    """Damage the TIFF at `p` in place (its first page)."""
    bo, offs, cnts, o_at, o_sz, c_at, c_sz = _layout(p)
    k = len(offs) // 2
    size = Path(p).stat().st_size
    if kind == "zerocount":
        _put(p, c_at + c_sz * k, c_sz, bo, 0)
    elif kind == "past_eof":
        _put(p, o_at + o_sz * k, o_sz, bo, size + 1000)
    elif kind == "halfcount":                       # inside the file, half the bytes
        _put(p, c_at + c_sz * k, c_sz, bo, max(1, cnts[k] // 2))
    elif kind == "truncated":
        last = max(range(len(offs)), key=lambda i: offs[i] + cnts[i])
        with open(p, "r+b") as f:
            f.truncate(offs[last] + cnts[last] // 2)
    elif kind == "zeroed":
        with open(p, "r+b") as f:
            f.seek(offs[k])
            f.write(bytes(cnts[k]))
    elif kind == "flip":
        at = offs[k] + cnts[k] // 2
        with open(p, "r+b") as f:
            f.seek(at)
            b = f.read(1)
            f.seek(at)
            f.write(bytes([b[0] ^ 0x55]))
    else:
        raise AssertionError(kind)


def cut_chain(p, after_page=1, bigtiff=False):
    """The next-IFD pointer of page `after_page` pointed past the end."""
    with tifffile.TiffFile(str(p)) as t:
        bo = t.byteorder
        off = t.pages[after_page].offset
    with open(p, "rb") as f:
        f.seek(off)
        n = struct.unpack(bo + ("Q" if bigtiff else "H"), f.read(8 if bigtiff else 2))[0]
    at = off + (8 + 20 * n if bigtiff else 2 + 12 * n)
    _put(p, at, 8 if bigtiff else 4, bo, Path(p).stat().st_size + 5000)


# 16 sound forms: 4 layouts x 4 compressions (the tiff-workflow round 37 set).
FORMS = {
    "strips-II-partial": dict(rowsperstrip=7),
    "tiles-MM": dict(tile=(32, 32), byteorder=">"),
    "bigtiff-planar2": dict(bigtiff=True, planarconfig="separate", rowsperstrip=16),
    "gray8": dict(rowsperstrip=10, gray=True, dtype=np.uint8),
}
COMPS = (None, "zlib", "lzw", "packbits")


def make_form(p, form, comp):
    kw = dict(FORMS[form])
    gray = kw.pop("gray", False)
    dtype = kw.pop("dtype", np.uint16)
    a = _img(gray=gray, dtype=dtype)
    if kw.get("planarconfig") == "separate":
        a = np.ascontiguousarray(np.moveaxis(a, -1, 0))
    if comp:
        kw["compression"] = comp
        if comp in ("zlib", "lzw"):
            kw["predictor"] = True
    tifffile.imwrite(str(p), a, photometric="minisblack" if gray else "rgb", **kw)
    return p


# ------------------------------------------------- the reader (structure)
@pytest.mark.parametrize("comp", COMPS, ids=lambda c: c or "none")
@pytest.mark.parametrize("form", list(FORMS))
def test_structure_sound_forms_have_no_problem(tmp_path, form, comp):
    p = make_form(tmp_path / "s.tif", form, comp)
    assert common._tiff_structure_problem(p) is None
    assert common._tiff_structure_problem(p, inflate=False) is None


@pytest.mark.parametrize("kind", ["zerocount", "past_eof", "truncated"])
@pytest.mark.parametrize("comp", COMPS, ids=lambda c: c or "none")
@pytest.mark.parametrize("form", list(FORMS))
def test_structure_damage_is_a_sentence(tmp_path, form, comp, kind):
    p = make_form(tmp_path / "s.tif", form, comp)
    damage(p, kind)
    why = common._tiff_structure_problem(p)
    assert isinstance(why, str) and why, why
    # The cheap form (the encoder's planning) sees every one of these too.
    assert common._tiff_structure_problem(p, inflate=False)


@pytest.mark.parametrize("form", list(FORMS))
def test_structure_deflate_strip_flipped_does_not_inflate(tmp_path, form):
    p = make_form(tmp_path / "s.tif", form, "zlib")
    damage(p, "flip")
    why = common._tiff_structure_problem(p)
    assert why and ("inflate" in why or "no end" in why), why
    # The cheap form reads no pixel byte: convert_one's full check is the one.
    assert common._tiff_structure_problem(p, inflate=False) is None


def test_structure_uncompressed_strip_short(tmp_path):
    p = make_form(tmp_path / "s.tif", "strips-II-partial", None)
    damage(p, "halfcount")
    assert "expected" in common._tiff_structure_problem(p, inflate=False)


@pytest.mark.parametrize("bigtiff", [False, True])
def test_structure_chain_cut(tmp_path, bigtiff):
    p = tmp_path / "three.tif"
    with tifffile.TiffWriter(str(p), bigtiff=bigtiff) as w:
        for k in range(3):
            w.write(_img(seed=k), photometric="rgb", rowsperstrip=16)
    assert common._tiff_structure_problem(p) is None
    cut_chain(p, 1, bigtiff)
    with tifffile.TiffFile(str(p)) as t:      # what tifffile says: two pages, no error
        assert len(t.pages) == 2
    why = common._tiff_structure_problem(p, inflate=False)
    assert why and "chain of pages is cut" in why, why


@pytest.mark.parametrize("what", ["1bit", "jpeg", "deflate32946", "ycbcr-jpeg-tiles"])
def test_structure_other_sound_forms(tmp_path, what):
    p = tmp_path / "o.tif"
    if what == "1bit":
        tifffile.imwrite(str(p), _img(gray=True) > 30000, photometric="minisblack",
                         rowsperstrip=9)
    elif what == "jpeg":
        tifffile.imwrite(str(p), _img(dtype=np.uint8), photometric="rgb",
                         compression="jpeg", rowsperstrip=16)
    elif what == "deflate32946":
        tifffile.imwrite(str(p), _img(), photometric="rgb", compression="deflate",
                         rowsperstrip=16)
    else:
        tifffile.imwrite(str(p), _img(dtype=np.uint8), photometric="ycbcr",
                         compression="jpeg", tile=(32, 32))
    assert common._tiff_structure_problem(p) is None


def test_structure_not_a_tiff_is_a_sentence(tmp_path):
    for name, data in (("empty.tif", b""), ("text.tif", b"hello, not a tiff"),
                       ("header.tif", b"II*\x00\x08\x00\x00\x00")):
        p = tmp_path / name
        p.write_bytes(data)
        assert common._tiff_structure_problem(p)
    assert common._tiff_structure_problem(tmp_path / "missing.tif")


def test_structure_fuzz_no_exception_escapes(tmp_path):
    """Fail closed: a byte changed anywhere in the headers and strip tables
    gives None or a sentence, never another exception."""
    src = make_form(tmp_path / "src.tif", "tiles-MM", "zlib")
    data = bytearray(src.read_bytes())
    head = list(range(0, 64)) + list(range(len(data) - 64, len(data)))
    with tifffile.TiffFile(str(src)) as t:
        ifd = t.pages[0].offset
    head += list(range(ifd, min(len(data), ifd + 400)))
    rng = np.random.default_rng(113)
    p = tmp_path / "f.tif"
    for i in range(300):
        d = bytearray(data)
        at = head[int(rng.integers(0, len(head)))]
        d[at] = int(rng.integers(0, 256))
        p.write_bytes(bytes(d))
        r = common._tiff_structure_problem(p)
        assert r is None or isinstance(r, str)


def _fixture_tiffs(*folders):
    out = []
    for name in folders:
        root = FIXTURES / name
        if root.is_dir():
            out += sorted(q for q in root.rglob("*") if q.suffix.lower() in (".tif", ".tiff"))
    return out


def test_structure_real_fixtures_have_no_problem():
    files = _fixture_tiffs("TIFF16_varied", "TIFF_scans_varied")
    if not files:
        pytest.skip("no real TIFF fixtures (JXLPHOTO_FIXTURES / E:\\TESTE)")
    bad = {str(q): common._tiff_structure_problem(q) for q in files}
    bad = {k: v for k, v in bad.items() if v}
    assert not bad, bad
    assert len(files) >= 60, len(files)


# ------------------------------------------------- tifffile's logger
def test_strict_watch_ties_a_record_to_its_thread():
    lg = logging.getLogger("tifffile")
    before = common._tifffile_unattributed()
    ready = threading.Event()
    done = threading.Event()
    other = []

    def elsewhere():
        with common._tifffile_strict() as box:
            ready.set()
            done.wait(5)
        other.extend(box)

    t = threading.Thread(target=elsewhere)
    t.start()
    ready.wait(5)
    with common._tifffile_strict() as mine:
        lg.error("<tifffile.TiffPage 0 @8> truncated strip @ (0,) padded")
    stray = threading.Thread(target=lambda: lg.error("from a pool thread"))
    stray.start()
    stray.join()
    done.set()
    t.join()
    assert mine == ["truncated strip @ (0,) padded"]
    assert other == []
    # The pool thread was in no block while another one was open: counted.
    assert common._tifffile_unattributed() == before + 1
    assert common._TIFFFILE_WATCH not in lg.handlers      # removed when unused


@pytest.mark.parametrize("comp", ["lzw", "packbits"])
def test_strict_read_raises_where_tifffile_only_logs(tmp_path, comp):
    p = tmp_path / "h.tif"
    tifffile.imwrite(str(p), _img(256, 320), photometric="rgb", compression=comp,
                     rowsperstrip=32)
    damage(p, "halfcount")
    assert common._tiff_structure_problem(p) is None       # inside the file: not structural
    with tifffile.TiffFile(str(p)) as t:
        try:
            t.pages[0].asarray()                            # tifffile: padded, no exception
        except tifffile.TiffFileError:                      # 2026.6.1, as in the Windows program, refuses it by itself
            return
        with pytest.raises(common._TifffileLogged, match="tifffile: .*truncated"):
            common._page_array_strict(t, 0)


# ------------------------------------------------- U-32
@pytest.mark.parametrize("dtype", [np.float32, np.int16, np.uint32])
def test_canon_for_compare_refuses_other_dtypes(dtype):
    with pytest.raises(TypeError):
        enc._canon_for_compare(np.zeros((4, 4, 3), dtype=dtype))
    assert enc._canon_for_compare(np.ones((4, 4, 1), np.uint8)).dtype == np.uint16


def test_canon_float_tiff_is_never_pixel_identical(tmp_path, monkeypatch):
    """A float page of values below 1 cast to uint16 was all zeros: it matched a
    black JXL "pixel-identical" (the adopt scan, --delete-skipped)."""
    p = tmp_path / HOSTILE / "f.tif"
    p.parent.mkdir(parents=True)
    tifffile.imwrite(str(p), (_img() / 65535.0).astype(np.float32), photometric="rgb")
    monkeypatch.setattr(enc, "_decode_jxl_for_verify",
                        lambda *a, **k: np.zeros((64, 80, 3), np.uint16))
    ok, detail = enc._verify_roundtrip_page(p, 0, tmp_path / "x.jxl", 0)
    assert ok is False and detail.startswith("could not verify"), detail
    assert not enc._is_verdict(detail)
    monkeypatch.setattr(rec, "_decode_jxl_for_verify",
                        lambda *a, **k: np.zeros((8, 8, 3), np.float32))
    ok, detail = rec._verify_roundtrip_jxl(tmp_path / "a.jxl", tmp_path / "b.jxl", 0, 0)
    assert ok is False and detail.startswith("could not verify"), detail


# ------------------------------------------------- encoder (U-01, U-11)
def _damaged_set(folder):
    """The five of the cross-review's mk_damaged.py, a Deflate strip with a
    bit flipped, LZW and PackBits strips tifffile only logs about, and a
    chain of pages cut — plus one sound TIFF. Returns (damaged, sound)."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for name, comp, kind in (("truncated_lzw", "lzw", "truncated"),
                             ("truncated_packbits", "packbits", "truncated"),
                             ("zerocount_strip_zlib", "zlib", "zerocount"),
                             ("zerocount_strip_none", None, "zerocount"),
                             ("offset_past_eof_lzw", "lzw", "past_eof"),
                             ("bitflip_strip_zlib", "zlib", "flip"),
                             ("halfcount_lzw", "lzw", "halfcount"),
                             ("halfcount_packbits", "packbits", "halfcount")):
        p = folder / f"{name} (2).tif"
        kw = dict(photometric="rgb", rowsperstrip=32)
        if comp:
            kw["compression"] = comp
        if comp in ("zlib", "lzw"):
            kw["predictor"] = True
        tifffile.imwrite(str(p), _img(256, 320), **kw)
        damage(p, kind)
        out.append(p)
    chain = folder / "chain_cut 松田山.tif"
    with tifffile.TiffWriter(str(chain)) as w:
        for k in range(3):
            w.write(_img(seed=k), photometric="rgb", rowsperstrip=16,
                    compression="zlib")
    cut_chain(chain, 1)
    out.append(chain)
    sound = folder / "sound [ok].tif"
    tifffile.imwrite(str(sound), _img(seed=9), photometric="rgb", compression="zlib")
    return out, sound


@real
@pytest.mark.parametrize("multipage", ["split", "ignore"])
def test_encoder_damaged_tiffs_are_errors_and_kept(tmp_path, multipage):
    folder = tmp_path / HOSTILE / "TIFF16"
    damaged, sound = _damaged_set(folder)
    before = {p: _md5(p) for p in damaged}
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--delete-source",
                      "--delete-confirm-off", "--verify-roundtrip", "--workers", "4",
                      "--multipage-mode", multipage)
    assert rc == 1, log[-3000:]
    for p in damaged:
        assert p.exists() and _md5(p) == before[p], f"{p.name} deleted or changed"
        assert not list(folder.glob(f"{p.stem[:8]}*.jxl")), f"a JXL claims {p.name}"
        assert any(p.name in ln and (DAMAGED in ln or "corrupted strip" in ln) and "| ERROR |" in ln
                   for ln in log.splitlines()), (p.name, log[-4000:])
    # The sound TIFF of the same run: archived and deleted as before.
    assert (folder / "sound [ok].jxl").exists()
    assert not sound.exists()


@real
def test_encoder_chain_cut_alone_writes_no_page(tmp_path):
    """U-11: before, pages 0 and 1 were archived, 'OK', and the TIFF deleted."""
    folder = tmp_path / HOSTILE
    folder.mkdir(parents=True)
    p = folder / "scan 100%.tif"
    with tifffile.TiffWriter(str(p)) as w:
        for k in range(3):
            w.write(_img(seed=k), photometric="rgb", rowsperstrip=16)
    cut_chain(p, 1)
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--delete-source",
                      "--delete-confirm-off", "--workers", "1")
    assert rc == 1, log[-3000:]
    assert p.exists()
    assert not list(folder.glob("*.jxl")), list(folder.iterdir())
    assert "chain of pages is cut" in _flat(log)


@real
def test_encoder_workers_one_damaged_among_sound(tmp_path):
    """--workers 8: a TIFF only tifffile's logger calls damaged, among twelve
    sound ones — the sound ones are archived, the damaged one is an error."""
    folder = tmp_path / HOSTILE
    folder.mkdir(parents=True)
    for i in range(12):
        tifffile.imwrite(str(folder / f"ok {i:02d}.tif"), _img(seed=i), photometric="rgb",
                         compression="lzw", rowsperstrip=8)
    bad = folder / "ok 05b.tif"
    tifffile.imwrite(str(bad), _img(seed=50), photometric="rgb", compression="lzw",
                     rowsperstrip=8)
    damage(bad, "halfcount")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--workers", "8")
    assert rc == 1, log[-3000:]
    assert len(list(folder.glob("ok ??.jxl"))) == 12
    assert not (folder / "ok 05b.jxl").exists()
    errors = [ln for ln in log.splitlines() if "| ERROR |" in ln]
    assert errors and all("ok 05b.tif" in ln for ln in errors), errors


@real
def test_encoder_twice_then_delete_skipped_is_unchanged(tmp_path):
    """Encode, decode, then encode again with --delete-skipped: the sound
    files of every step go as before (a real fixture when there is one)."""
    folder = tmp_path / HOSTILE / "TIFF16"
    folder.mkdir(parents=True)
    real_files = _fixture_tiffs("TIFF16_varied")
    if real_files:
        src = min(real_files, key=lambda q: q.stat().st_size)
        p = folder / ("real " + src.name)
        shutil.copy2(src, p)
    else:
        p = folder / "synthetic.tif"
        tifffile.imwrite(str(p), _img(seed=3), photometric="rgb", compression="zlib")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--workers", "2")
    assert rc == 0, log[-3000:]
    jxl = p.with_suffix(".jxl")
    first = _md5(jxl)
    out = tmp_path / HOSTILE / "back [出]"
    rc, log = _script(tmp_path, "jxl_tiff_decoder.py", folder, out, "--mode", "0",
                      "--workers", "1")
    assert rc == 0, log[-3000:]
    assert (out / (p.stem + ".tif")).exists()
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--workers", "2",
                      "--delete-source", "--delete-confirm-off", "--delete-skipped",
                      "--verify-roundtrip")
    assert rc == 0, log[-3000:]
    assert DAMAGED not in log
    assert _md5(jxl) == first
    assert not p.exists(), "the skipped TIFF proven by its archive is deleted as before"


# ------------------------------------------------- decoder (U-05)
def _master(tmp_path, comp="zlib"):
    src = tmp_path / HOSTILE / "src"
    src.mkdir(parents=True)
    t = src / "DSC_0001 (2).tif"
    tifffile.imwrite(str(t), _img(96, 128, seed=4), photometric="rgb", compression=comp,
                     rowsperstrip=16)
    jxl_dir = tmp_path / HOSTILE / "jxl [一時]"
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, jxl_dir, "--mode", "0",
                      "--distance", "0", "--effort", "1", "--workers", "1")
    assert rc == 0, log[-3000:]
    master = jxl_dir / "DSC_0001 (2).jxl"
    assert master.exists()
    return master, jxl_dir


# The damages of B\corrupt\gate_test.py that _verify_tiff_integrity let
# through, by the decoder's --compression.
DEC_CASES = [("zip", "zerocount"), ("lzw", "zerocount"), ("lzw", "past_eof"),
             ("lzw", "flip"), ("none", "zeroed"), ("none", "flip")]


@real
@pytest.mark.parametrize("comp,kind", DEC_CASES)
def test_decoder_worker_reads_back_what_it_wrote(tmp_path, monkeypatch, comp, kind):
    master, jxl_dir = _master(tmp_path)
    out = tmp_path / HOSTILE / "decoded [出] 100%"
    real_copy = dec.copy_metadata

    def then_damaged(main_jxl, write_path, *a, **k):
        r = real_copy(main_jxl, write_path, *a, **k)
        damage(Path(write_path), kind)          # a disk, an antivirus, after the write
        return r

    monkeypatch.setattr(dec, "copy_metadata", then_damaged)
    _main(dec, monkeypatch, tmp_path, jxl_dir, out, "--mode", "0", "--workers", "1",
          "--compression", comp, "--delete-source", "--delete-confirm-off")
    assert master.exists(), "the JXL was deleted on a TIFF that is not what was written"
    assert not list(out.glob("*.tif")) if out.exists() else True


@real
@pytest.mark.parametrize("staging", [False, True])
def test_decoder_gate_reads_back_the_final_tiff(tmp_path, monkeypatch, staging):
    master, jxl_dir = _master(tmp_path)
    out = tmp_path / HOSTILE / "decoded [出]"
    real_gate = dec._delete_decoded_sources
    hit = []

    def damaged_before_the_gate(results, tasks, moved_finals, use_staging):
        for task in tasks:
            f = Path(task["final_tiff"])
            if f.exists():
                # A bad sector: the bytes change, the size and the date do not
                # (a changed date is A-015's KEEP, another rule).
                st = f.stat()
                damage(f, "zeroed")
                os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
                hit.append(f)
        return real_gate(results, tasks, moved_finals, use_staging)

    monkeypatch.setattr(dec, "_delete_decoded_sources", damaged_before_the_gate)
    args = [jxl_dir, out, "--mode", "0", "--workers", "1", "--compression", "none",
            "--delete-source", "--delete-confirm-off"]
    if staging:
        args += ["--staging", tmp_path / "staging [一時] 100%"]
    _main(dec, monkeypatch, tmp_path, *args)
    assert hit, "the gate was not reached"
    assert master.exists(), "the JXL was deleted on a TIFF damaged after the decode"


@real
def test_decoder_sound_run_deletes_as_before(tmp_path, monkeypatch):
    master, jxl_dir = _master(tmp_path)
    out = tmp_path / HOSTILE / "decoded [出]"
    _main(dec, monkeypatch, tmp_path, jxl_dir, out, "--mode", "0", "--workers", "1",
          "--delete-source", "--delete-confirm-off")
    assert not master.exists()
    assert (out / "DSC_0001 (2).tif").exists()


def test_decoder_written_record_is_by_final_path(tmp_path):
    a = tmp_path / HOSTILE / "A.tif"
    a.parent.mkdir(parents=True)
    tifffile.imwrite(str(a), _img(), photometric="rgb", compression="zlib")
    with tifffile.TiffFile(str(a)) as t:
        s = dec._pixel_sum([t.pages[0].asarray()])
    assert dec._written_tiff_problem(a, None)          # no record proves nothing
    assert dec._written_tiff_problem(a, s) is None
    assert dec._written_tiff_problem(a, "1:" + "0" * 32)
    dec._note_written_pixsum(a, s)
    try:
        assert dec._written_pixsum(Path(str(a).upper())) == s   # normcase (Windows)
        assert dec._written_pixsum(a.with_name("B.tif")) is None
    finally:
        with dec._written_pixsums_lock:
            dec._written_pixsums.clear()


# ------------------------------------------------- transcoder
@pytest.mark.parametrize("comp,kind", [(None, "zerocount"), ("lzw", "past_eof"),
                                       ("zlib", "flip")])
def test_transcoder_integrity_sees_a_damaged_tiff(tmp_path, comp, kind):
    p = tmp_path / HOSTILE / "x.tif"
    p.parent.mkdir(parents=True)
    kw = dict(photometric="rgb", rowsperstrip=8)
    if comp:
        kw["compression"] = comp
    tifffile.imwrite(str(p), _img(), **kw)
    assert tr._verify_file_integrity(p) is True
    damage(p, kind)
    assert tr._verify_file_integrity(p) is False


# ------------------------------------------------- the checker's corrections
SJIS_DESC = "松田山の写真 フィルムスキャン".encode("shift_jis")    # "松" starts with 0x8F


def _sjis_tiff(p, comp="zlib"):
    """A sound TIFF whose ImageDescription is Shift-JIS: tifffile reads it
    with 'coercing invalid ASCII to bytes' on its logger (0x8F is not cp1252)."""
    tifffile.imwrite(str(p), _img(seed=7), photometric="rgb", compression=comp,
                     rowsperstrip=16, metadata=None,
                     extratags=[(270, "s", 0, SJIS_DESC, True)])
    return p


class _Grab(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


def _tifffile_says(p):
    """What tifffile logs while it opens `p` and reads its first page."""
    lg = logging.getLogger("tifffile")
    h = _Grab()
    lg.addHandler(h)
    try:
        with tifffile.TiffFile(str(p)) as t:
            t.pages[0].asarray()
    finally:
        lg.removeHandler(h)
    return h.lines


def test_b1_sjis_text_is_not_damage(tmp_path):
    p = _sjis_tiff(tmp_path / "sjis.tif")
    assert any("coercing invalid ASCII" in m for m in _tifffile_says(p))   # the trigger
    assert common._tiff_structure_problem(p) is None
    with common._tifffile_strict() as said, tifffile.TiffFile(str(p)) as t:
        n = len(t.pages)
        common._page_array_strict(t, 0, compression=5)      # the strict path
    assert n == 1 and said == [], said
    # Any other record still counts (the exception list is explicit).
    with common._tifffile_strict() as said:
        logging.getLogger("tifffile").warning("<tifffile.TiffTag 270 @8> something else")
    assert said == ["something else"]


@real
def test_b1_sjis_tiff_encodes_and_decodes_with_delete(tmp_path):
    """Checker B-1: a sound TIFF with a Shift-JIS description was refused by
    the encoder ("damaged or cut short", exit 1), and a JXL carrying that text
    no longer decoded ("output TIFF failed the integrity check")."""
    folder = tmp_path / HOSTILE / "TIFF16"
    folder.mkdir(parents=True)
    src = _sjis_tiff(folder / "松田山 scan (1).tif", comp="lzw")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--workers", "1",
                      "--verify-roundtrip", "--delete-source", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert DAMAGED not in log
    jxl = folder / "松田山 scan (1).jxl"
    assert jxl.exists() and not src.exists()
    out = tmp_path / HOSTILE / "back [出] 100%"
    rc, log = _script(tmp_path, "jxl_tiff_decoder.py", folder, out, "--mode", "0",
                      "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert "integrity check" not in log, log[-3000:]
    back = out / "松田山 scan (1).tif"
    assert back.exists() and not jxl.exists()
    # The decoded TIFF carries the same text: the decoder's strict read saw
    # the line and did not count it.
    assert any("coercing invalid ASCII" in m for m in _tifffile_says(back))


def _jpeg_tiff(p, rgb):
    if rgb:     # RGB stored as RGB (photometric 2), not YCbCr
        tifffile.imwrite(str(p), _img(256, 320, dtype=np.uint8), photometric="rgb",
                         compression="jpeg", rowsperstrip=32,
                         compressionargs={"outcolorspace": "RGB"})
    else:
        tifffile.imwrite(str(p), _img(256, 320, gray=True, dtype=np.uint8),
                         photometric="minisblack", compression="jpeg", rowsperstrip=32)
    return p


@pytest.mark.parametrize("kind", ["halfcount", "truncated"])
@pytest.mark.parametrize("rgb", [False, True], ids=["gray", "rgb"])
def test_b2_jpeg_strip_cut_is_damage(tmp_path, rgb, kind):
    p = _jpeg_tiff(tmp_path / "j.tif", rgb)
    with tifffile.TiffFile(str(p)) as t:
        assert int(t.pages[0].photometric) == (2 if rgb else 1)
    assert common._tiff_structure_problem(p) is None
    assert common._tiff_structure_problem(p, inflate=False) is None
    damage(p, kind)
    if kind == "halfcount":     # what the checker measured: no record, other pixels
        assert not _tifffile_says(p)
    why = common._tiff_structure_problem(p, inflate=False)
    assert why and ("JPEG strip" in why or "outside the file" in why), why


@real
def test_b2_jpeg_strip_cut_is_an_error_not_a_delete(tmp_path):
    """Checker B-2: a JPEG TIFF with a strip cut in half was 'OK' and
    'DELETED source' with --verify-roundtrip --delete-source."""
    folder = tmp_path / HOSTILE
    folder.mkdir(parents=True)
    bad = [_jpeg_tiff(folder / "jgray_half.tif", False),
           _jpeg_tiff(folder / "jrgb_half [x].tif", True)]
    for p in bad:
        damage(p, "halfcount")
    before = {p: _md5(p) for p in bad}
    sound = _jpeg_tiff(folder / "jgray_ok.tif", False)
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "8",
                      "--distance", "0", "--effort", "1", "--workers", "2",
                      "--verify-roundtrip", "--delete-source", "--delete-confirm-off")
    assert rc == 1, log[-3000:]
    for p in bad:
        assert p.exists() and _md5(p) == before[p], p.name
        assert not p.with_suffix(".jxl").exists(), p.name
        assert any(p.name in ln and DAMAGED in ln for ln in log.splitlines()), (
            p.name, log[-3000:])
    assert (folder / "jgray_ok.jxl").exists() and not sound.exists()


def test_m1_nested_strict_blocks_keep_the_outer_one():
    lg = logging.getLogger("tifffile")
    with common._tifffile_strict() as outer:
        with common._tifffile_strict() as inner:
            pass                                   # equal lists: [] == []
        lg.error("<tifffile.TiffPage 0 @8> after the inner block")
    assert inner == [] and outer == ["after the inner block"]
    assert threading.get_ident() not in common._TIFFFILE_WATCH.boxes
    assert common._TIFFFILE_WATCH not in lg.handlers


def test_m2_read_back_is_one_page_at_a_time(tmp_path):
    import inspect
    assert inspect.isgeneratorfunction(dec._read_pages_strict)
    p = tmp_path / "three.tif"
    with tifffile.TiffWriter(str(p)) as w:
        for k in range(3):
            w.write(_img(seed=k), photometric="rgb", compression="lzw")
    pages = dec._read_pages_strict(p)
    first = next(pages)
    assert first.shape == (64, 80, 3)
    pages.close()
    assert threading.get_ident() not in common._TIFFFILE_WATCH.boxes
    with pytest.raises(RuntimeError, match="3 page"):
        list(dec._read_pages_strict(p, 4))


def test_m4_pages_are_counted_from_one(tmp_path):
    p = tmp_path / "three.tif"
    with tifffile.TiffWriter(str(p)) as w:
        for k in range(3):
            w.write(_img(seed=k), photometric="rgb", rowsperstrip=16)
    cut_chain(p, 1)                                # the 2nd page's next pointer
    assert common._tiff_structure_problem(p).startswith("page 2: ")
    q = make_form(tmp_path / "z.tif", "strips-II-partial", None)
    damage(q, "zerocount")
    assert common._tiff_structure_problem(q).startswith("page 1: ")
