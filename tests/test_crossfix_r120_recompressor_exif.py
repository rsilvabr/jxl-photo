"""Round 120 (U-18, the cross-review's B-2a; part of U-28, the owner's D-8):
the recompressor carries its source's EXIF as ONE block, AS STORED
(`-api NoMandatory=1 -Exif<=<block>`, the block read from the source JXL in
Python), never through ExifTool's tag-by-tag copy (`-exif:all#`), which
moved Adobe Camera Raw's IFD0 tags 65000+ over the camera's ExifIFD tags of
the same names (OwnerName, SerialNumber, Contrast...), rewrote rationals
and dropped what it does not know. In place that copy was the only one.

- A JXL whose EXIF holds ACR's IFD0 tags next to the camera's ExifIFD ones
  (the cross-review's B\\acr\\mk.py, here as a raw block): after a
  recompression at d=1 and at d=0 the ExifIFD keeps the camera's values and
  the IFD0 keeps ACR's, the block byte for byte.
- _metadata_diff(master, new, "jxl->jxl") has nothing in the EXIF groups on
  the direct route, the PNG route, a master with no Exif box, a Brotli Exif
  box, a big-endian block, in place, a codestream orientation (#623: the
  reset is a declared change) and a --resize-long derivative; on the
  owner's real masters (Nikon, Fuji, Olympus, SilverFast) when present.
- --exiftool-ignore-minor: refused with --delete-source and in place.

Synthetic files in a hostile folder (Japanese, [ ], a space, %, a path past
260 characters), REAL cjxl, djxl and exiftool. The block tests fail at
8c1c23c (v2.31.1-dev20: -exif:all#).
"""
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crossfix_r117_metadata_verifier import (  # noqa: E402
    A, L, R, S, SR, U, HOSTILE, OWNER, _TOOLS, _W, _diff, _load, _run, build_tiff,
    needs_tools)

LONG = "long folder name for the recompressor " * 4      # past 260 with the rest

_EXIF_GROUPS = ("IFD0", "ExifIFD", "GPS", "Interop", "MakerNotes", "EXIF")


def _rec():
    return _load("jxl_recompressor")


def _c():
    return _rec()._common


# ----------------------------------------------------------------- the files
def _exif_block(ifd, exif=None, gps=None, bigendian=False):
    """A raw EXIF block (TIFF header first) with the exact tags asked."""
    w = _W()
    tags = dict(ifd)
    if exif:
        tags[34665] = L(w.ifd(exif)[0])
    if gps:
        tags[34853] = L(w.ifd(gps)[0])
    off, _nxt = w.ifd(tags)
    struct.pack_into("<I", w.buf, 4, off)
    blob = bytes(w.buf)
    return _to_big_endian(blob) if bigendian else blob


def _to_big_endian(blob):
    """The same block in MM: every IFD entry and value swapped (the r117
    builder writes II only)."""
    out = bytearray(blob)
    out[0:2] = b"MM"
    struct.pack_into(">H", out, 2, 42)
    first = struct.unpack_from("<I", blob, 4)[0]
    struct.pack_into(">I", out, 4, first)
    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 4, 7: 1, 8: 2, 9: 4, 10: 4, 11: 4, 12: 8}

    def walk(off):
        n = struct.unpack_from("<H", blob, off)[0]
        struct.pack_into(">H", out, off, n)
        for i in range(n):
            e = off + 2 + 12 * i
            code, typ, cnt = struct.unpack_from("<HHI", blob, e)
            struct.pack_into(">HHI", out, e, code, typ, cnt)
            unit = sizes[typ]
            size = unit * cnt * (2 if typ in (5, 10) else 1)
            if size <= 4:
                vpos = e + 8
            else:
                vpos = struct.unpack_from("<I", blob, e + 8)[0]
                struct.pack_into(">I", out, e + 8, vpos)
            if unit > 1:
                fmt = {2: "H", 4: "I", 8: "d"}[unit]
                for k in range(size // unit):
                    v = struct.unpack_from("<" + fmt, blob, vpos + k * unit)[0]
                    struct.pack_into(">" + fmt, out, vpos + k * unit, v)
            if code in (34665, 34853, 40965):
                walk(struct.unpack_from("<I", blob, e + 8)[0])
        nxt = off + 2 + 12 * n
        struct.pack_into(">I", out, nxt, struct.unpack_from("<I", blob, nxt)[0])

    walk(first)
    return bytes(out)


def _acr_block(**kw):
    """The cross-review's B\\acr\\mk.py as an EXIF block: ACR's private IFD0
    tags 65000+ beside the camera's ExifIFD tags of the same ExifTool names,
    plus values ExifTool rewrites (10/2500, a SRATIONAL, unknown tags)."""
    return _exif_block(
        {271: A("NIKON CORPORATION"), 272: A("NIKON D700"),
         305: A("Adobe Photoshop Camera Raw 4.6"),
         65000: A("ACR owner"), 65001: A("ACR-serial-999"), 65002: A("24.0-70.0 mm f/2.8"),
         65102: A("As Shot"), 65108: A("+25"), 65109: A("0"), 65110: A("25"),
         20000: A("unknown low tag")},
        {36864: U(b"0221"), 36867: A("2009:05:01 10:11:12"), 33434: R((10, 2500)),
         37377: SR((7965784, 1000000)), 0xa403: S(1), 0xa408: S(2), 0xa409: S(1),
         0xa40a: S(2), 0xa430: A("Camera Owner"), 0xa431: A("2123456"), 0x9999: S(77)},
        {1: A("N"), 2: R((35, 1), (20, 1), (1234567, 100000))}, **kw)


def _exiftool(args, stdin_args=True):
    text = "\n".join(["-charset", "filename=utf8", *map(str, args)]) + "\n"
    r = subprocess.run(["exiftool", "-@", "-"], input=text.encode("utf-8"),
                       capture_output=True)
    return r


def _picture(h=48, w=64, seed=1):
    y, x = np.mgrid[0:h, 0:w]
    return np.stack([(x * 3 + seed) % 255, (y * 5) % 255, (x + y) % 255], -1).astype(np.uint8)


def _jxl_with_exif(folder, name, blob, distance="1", tmp=None):
    """A container JXL from cjxl, its EXIF the block given, written as it is
    (`-Exif<=`, plain box)."""
    # Made in a short folder (cjxl and a bare exiftool call cannot open a
    # path past 260 characters), then moved into the hostile one.
    mk = Path(tmp) / "mk"
    mk.mkdir(parents=True, exist_ok=True)
    png = mk / f"{name}.png"
    Image.fromarray(_picture()).save(png)
    jxl = mk / f"{name}.jxl"
    r = subprocess.run(["cjxl", str(png), str(jxl), "-d", distance, "--container=1"],
                       capture_output=True)
    assert r.returncode == 0, r.stderr
    png.unlink()
    if blob is not None:
        # The block's own file in a folder without '%' (ExifTool expands it
        # in a <= name, #550).
        bfile = Path(tmp) / f"{name}.exif.bin"
        bfile.write_bytes(blob)
        r = _exiftool(["-overwrite_original", "-api", "Compress=0", f"-Exif<={bfile}", jxl])
        assert r.returncode == 0, r.stderr
        assert _block(jxl) == blob
    folder.mkdir(parents=True, exist_ok=True)
    return Path(shutil.move(str(jxl), str(folder / jxl.name)))


def _block(path):
    return _c()._exif_blob_of(_rec()._G, str(path), "jxl")


_POINTERS = (34665, 34853, 40965)


def _same_tags(a, b):
    """Two EXIF blocks hold the same tags with the same type, count and bytes
    (the pointers' values aside): ExifTool lays the Exif box out again at
    every later write of the file -- an XMP edit too (measured, 13.59) --,
    so the block's bytes move while every value stays."""
    bo_a, da = _c()._exif_blob_dirs(a)
    bo_b, db = _c()._exif_blob_dirs(b)
    assert bo_a == bo_b
    for k in da:
        ta = {c: (t.type, t.count, t.value) for c, t in da[k].items() if c not in _POINTERS}
        tb = {c: (t.type, t.count, t.value) for c, t in db[k].items() if c not in _POINTERS}
        assert ta == tb, (k, set(ta) ^ set(tb),
                          [c for c in ta if c in tb and ta[c] != tb[c]])
    return True


def _read(path, *tags):
    short = Path(os.environ.get("TEMP", ".")) / f"r120_read_{os.getpid()}.jxl"
    shutil.copyfile(path, short)
    try:
        return _read_short(short, *tags)
    finally:
        short.unlink()


def _read_short(path, *tags):
    r = subprocess.run(["exiftool", "-charset", "filename=utf8", "-G1", "-s", "-n",
                        *tags, "-@", "-"], input=(str(path) + "\n").encode("utf-8"),
                       capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def _recompress(root, src, out, *extra):
    return _run(root, "jxl_recompressor.py", src, out, "--mode", "0", "--workers", "2",
                "--no-keep-smaller", "--on-downgrade", "convert",
                "--on-regeneration", "convert", *extra)


def _exif_diffs(src, dst, route="jxl->jxl"):
    return [x for x in _diff(src, dst, route, mod=_rec()) if x[0] in _EXIF_GROUPS]


@pytest.fixture
def hostile(tmp_path):
    root = tmp_path / HOSTILE / LONG.strip()
    # Longer still where the temp folder is a short one.
    more = 265 - len(str(root / "out" / "ACR_conflict.jxl"))
    root = root.with_name(root.name + "x" * max(0, more))
    root.mkdir(parents=True)
    assert len(str(root / "out" / "ACR_conflict.jxl")) > 260
    return root


# ----------------------------------------------------------------- B-2a
@needs_tools
@pytest.mark.parametrize("distance", ["1", "0"])
def test_B_2a_acr_ifd0_tags_never_replace_the_camera_s_exififd_values(hostile, tmp_path,
                                                                    distance):
    blob = _acr_block()
    src = _jxl_with_exif(hostile / "in", "ACR_conflict", blob, tmp=tmp_path)
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", distance)
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "ACR_conflict.jxl"
    assert out.is_file(), log[-3000:]
    said = _read(out, "-ExifIFD:OwnerName", "-ExifIFD:SerialNumber", "-ExifIFD:Contrast",
                 "-ExifIFD:Saturation", "-ExifIFD:Sharpness")
    assert "Camera Owner" in said and "2123456" in said, said
    assert re.search(r"Contrast\s*:\s*2\b", said), said
    assert re.search(r"Saturation\s*:\s*1\b", said), said
    assert re.search(r"Sharpness\s*:\s*2\b", said), said
    assert "ACR" not in said, said
    # ACR's own tags stay in IFD0, and the block is the source's byte for
    # byte: no edit of this run reaches the EXIF, so it is written last.
    assert _block(out) == blob
    assert not _exif_diffs(src, out)
    assert "metadata check: 0 difference(s) (jxl->jxl)" in log, log[-3000:]


# ----------------------------------------------------------------- the routes
def _jpeg_with_exif(path, blob, orientation=None):
    import io
    buf = io.BytesIO()
    Image.fromarray(_picture()).save(buf, "JPEG", quality=92, exif=b"Exif\x00\x00" + blob)
    Path(path).write_bytes(buf.getvalue())
    return Path(path)


@needs_tools
def test_a_big_endian_block_keeps_its_byte_order_and_every_tag(hostile, tmp_path):
    blob = _acr_block(bigendian=True)
    assert blob[:2] == b"MM"
    src = _jxl_with_exif(hostile / "in", "mm", blob, tmp=tmp_path)
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1")
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "mm.jxl"
    got = _block(out)
    assert got[:2] == b"MM"
    assert _same_tags(got, blob)
    assert not _exif_diffs(src, out)


@needs_tools
def test_a_brotli_exif_box_arrives_as_a_plain_block_with_every_tag(hostile, tmp_path):
    """cjxl's default for the EXIF it copies from a JPEG is a `brob` box: read
    through ExifTool (`-b -Exif`), written plain (IrfanView, #562)."""
    blob = _acr_block()
    mk = tmp_path / "mk"
    mk.mkdir()
    jpg = _jpeg_with_exif(mk / "b.jpg", blob)
    jxl = mk / "brob.jxl"
    r = subprocess.run(["cjxl", str(jpg), str(jxl), "-d", "1", "--lossless_jpeg=0",
                        "--compress_boxes=1"], capture_output=True)
    assert r.returncode == 0, r.stderr
    assert b"brob" in jxl.read_bytes()[:4096]
    (hostile / "in").mkdir()
    src = Path(shutil.move(str(jxl), str(hostile / "in" / jxl.name)))
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1")
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "brob.jxl"
    head = out.read_bytes()
    assert b"Exif" in head[:head.find(b"jxlc") if b"jxlc" in head else 4096]
    assert _same_tags(_block(out), _block(src))
    assert not _exif_diffs(src, out)


@needs_tools
def test_a_master_without_an_exif_box_gets_none(hostile, tmp_path):
    src = _jxl_with_exif(hostile / "in", "noexif", None, tmp=tmp_path)
    assert _block(src) is None
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1")
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "noexif.jxl"
    assert _block(out) is None
    assert not _exif_diffs(src, out)


def _table_curve_master(root, tmp_path, name="skip"):
    """A lossless master whose profile has no native JXL form (a table
    curve): the recompressor decodes it in its own space and encodes a PNG
    (the "skip" route), so cjxl writes no EXIF and the block alone brings it."""
    from _icc_fixtures import romm_toe_icc
    page = dict(ifd={271: A("NIKON CORPORATION"), 272: A("NIKON D700"),
                     34675: U(romm_toe_icc()), 280: S(10), 333: A("RGB"),
                     20000: A("unknown low tag")},
                exif={33434: R((10, 2500)), 37377: SR((7965784, 1000000)),
                      36867: A("2009:05:01 10:11:12"), 0x9999: S(77),
                      0xa430: A("Camera Owner")},
                gps={1: A("N"), 2: R((35, 1), (20, 1), (1234567, 100000))})
    syn = tmp_path / "syn"
    syn.mkdir(exist_ok=True)
    build_tiff(syn / f"{name}.tif", [page])
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", syn, tmp_path / "masters", "--mode", "0",
                   "--workers", "1", "--distance", "0", "--scan-distance", "same")
    assert rc == 0, log[-3000:]
    (root / "in").mkdir(parents=True, exist_ok=True)
    return Path(shutil.move(str(tmp_path / "masters" / f"{name}.jxl"),
                            str(root / "in" / f"{name}.jxl")))


@needs_tools
def test_the_png_route_carries_the_master_s_block(hostile, tmp_path):
    src = _table_curve_master(hostile, tmp_path)
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1")
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "skip.jxl"
    assert _same_tags(_block(out), _block(src))
    assert not _exif_diffs(src, out)
    assert "metadata check: 0 difference(s) (jxl->jxl)" in log, log[-3000:]


@needs_tools
def test_a_codestream_orientation_is_reset_and_nothing_else_changes(hostile, tmp_path):
    """#623: a JXL made from a rotated JPEG holds its orientation in the
    codestream; the re-encode turns the pixels upright and resets the EXIF
    Orientation to 1 (a declared change). Every other tag is the source's."""
    blob = _exif_block({271: A("Cam"), 274: S(6), 65000: A("ACR owner")},
                       {33434: R((10, 2500)), 0xa430: A("Camera Owner"),
                        40962: S(64), 40963: S(48)})
    mk = tmp_path / "mk"
    mk.mkdir()
    jpg = _jpeg_with_exif(mk / "r.jpg", blob)
    jxl = mk / "turned.jxl"
    r = subprocess.run(["cjxl", str(jpg), str(jxl), "-d", "1", "--lossless_jpeg=0",
                        "--compress_boxes=0"], capture_output=True)
    assert r.returncode == 0, r.stderr
    (hostile / "in").mkdir()
    src = Path(shutil.move(str(jxl), str(hostile / "in" / jxl.name)))
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1")
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "turned.jxl"
    _bo, d = _c()._exif_blob_dirs(_block(out))
    assert struct.unpack("<H", d["IFD0"][274].value[:2])[0] == 1
    assert d["IFD0"][65000].value == b"ACR owner\x00"
    assert d["ExifIFD"][0xa430].value == b"Camera Owner\x00"
    assert d["ExifIFD"][33434].value == struct.pack("<II", 10, 2500)
    assert not _exif_diffs(src, out)


@needs_tools
def test_a_resized_derivative_changes_only_its_size(hostile, tmp_path):
    blob = _acr_block()
    src = _jxl_with_exif(hostile / "in", "der", blob, tmp=tmp_path)
    rc, log = _run(hostile, "jxl_recompressor.py", hostile / "in", hostile / "out",
                   "--mode", "0", "--workers", "1", "--distance", "1",
                   "--resize-long", "32")
    assert rc == 0, log[-3000:]
    out = hostile / "out" / "der.jxl"
    assert not _exif_diffs(src, out, "jxl->jxl:derived")
    _bo, d = _c()._exif_blob_dirs(_block(out))
    assert d["IFD0"][65000].value == b"ACR owner\x00"
    assert d["ExifIFD"][0xa430].value == b"Camera Owner\x00"


# ----------------------------------------------------------------- in place
def _in_place(root, folder, *extra):
    return _run(root, "jxl_recompressor.py", folder, "--mode", "8", "--workers", "2",
                "--no-keep-smaller", "--on-downgrade", "convert",
                "--on-regeneration", "convert", "--on-scan", "convert", "--delete-confirm-off",
                "--distance", "1",
                *extra)


@needs_tools
def test_in_place_the_only_copy_keeps_every_tag(hostile, tmp_path):
    blob = _acr_block()
    src = _jxl_with_exif(hostile / "lib", "ACR_conflict", blob, tmp=tmp_path)
    before = tmp_path / "before.jxl"
    shutil.copyfile(src, before)
    rc, log = _in_place(hostile, hostile / "lib")
    assert rc == 0, log[-3000:]
    assert src.read_bytes() != before.read_bytes(), "not replaced"
    assert _same_tags(_block(src), blob)
    assert not _exif_diffs(before, src)
    # The check reads the new file before it takes the source's place.
    at_check = log.find("metadata check: 0 difference(s) (jxl->jxl)")
    at_swap = log.find("REPLACED (in place) | ACR_conflict.jxl")
    assert 0 <= at_check < at_swap, log[-3000:]


@needs_tools
def test_in_place_a_group_with_an_unreadable_exif_page_is_kept_whole(hostile, tmp_path):
    """A 2-page master whose page 1 holds an Exif box that cannot be read as
    stored: that page is the file's error ("cannot tell" is never "no
    EXIF"), and the group is replaced all or nothing -- both pages stay."""
    syn = tmp_path / "syn"
    syn.mkdir()
    build_tiff(syn / "grp.tif", [
        dict(ifd={271: A("Cam")}, exif={36867: A("2025:01:01 00:00:00")}),
        dict(ifd={270: A("page one")}, exif={36867: A("2025:01:02 00:00:00")})])
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", syn, tmp_path / "m", "--mode", "0",
                   "--workers", "1", "--distance", "1", "--scan-distance", "same")
    assert rc == 0, log[-3000:]
    lib = hostile / "lib"
    lib.mkdir()
    pages = sorted((tmp_path / "m").glob("*.jxl"))
    assert len(pages) == 2, pages
    for p in pages:
        shutil.copyfile(p, lib / p.name)
    p1 = next(p for p in sorted(lib.glob("*.jxl")) if "page1" in p.name)
    data = bytearray(p1.read_bytes())
    i = data.find(b"Exif")
    assert i > 0
    struct.pack_into(">I", data, i + 4, 0x7FFFFFF0)     # its TIFF header "far away"
    p1.write_bytes(bytes(data))
    before = {p.name: p.read_bytes() for p in lib.glob("*.jxl")}
    rc, log = _in_place(hostile, lib)
    assert rc != 0, log[-3000:]
    assert "could not be read as stored" in log, log[-3000:]
    assert {p.name: p.read_bytes() for p in lib.glob("*.jxl")} == before


# ----------------------------------------------------------------- D-8
UNKNOWN_MAKER_NOTE = b"XYZMAKERNOTE\x00\x01\x02\x03" + bytes(range(200))


def _maker_note_jxl(folder, tmp_path):
    blob = _exif_block({271: A("TestCam"), 272: A("Model X")},
                       {33434: R((10, 2500)), 37500: U(UNKNOWN_MAKER_NOTE)})
    return _jxl_with_exif(folder, "mn", blob, tmp=tmp_path), blob


@needs_tools
def test_maker_notes_exiftool_cannot_parse_never_cost_the_edits(hostile, tmp_path):
    """Round 120's check, M-1: the visible Software copy of the encode record
    is an EXIF edit. dev21 wrote the block first and let ExifTool make the
    edit after it, and ExifTool 13.59 refuses every write to a file whose
    maker notes it cannot parse ("[minor] Maker notes could not be parsed"):
    the file was an error. The edit is made on the block itself now, and the
    block is the last write: written, no -m, the note as it was."""
    src, blob = _maker_note_jxl(hostile / "in", tmp_path)
    rc, log = _recompress(hostile, hostile / "in", hostile / "out0", "--distance", "1")
    assert rc == 0, log[-3000:]
    assert _block(hostile / "out0" / "mn.jxl") == blob
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1",
                          "--encode-tag", "software")
    assert rc == 0, log[-3000:]
    assert "UNCHECKED" not in log and "EXIF edited by ExifTool" not in log, log[-3000:]
    out = hostile / "out" / "mn.jxl"
    _bo, d = _c()._exif_blob_dirs(_block(out))
    _bo, ds = _c()._exif_blob_dirs(blob)
    assert d["ExifIFD"][37500].value == UNKNOWN_MAKER_NOTE
    assert d["ExifIFD"][37500].offset == ds["ExifIFD"][37500].offset
    assert d["IFD0"][305].value.startswith(b"gen=1 | cjxl d=1")
    assert not _exif_diffs(src, out)


def _turned_jxl(folder, tmp_path, name, blob):
    """A JXL made by cjxl from a JPEG whose EXIF says 6 (#623): the
    orientation goes into the codestream, the JPEG's block into a plain Exif
    box."""
    mk = tmp_path / f"mk_{name}"
    mk.mkdir()
    jpg = _jpeg_with_exif(mk / f"{name}.jpg", blob)
    jxl = mk / f"{name}.jxl"
    r = subprocess.run(["cjxl", str(jpg), str(jxl), "-d", "1", "--lossless_jpeg=0",
                        "--compress_boxes=0"], capture_output=True)
    assert r.returncode == 0, r.stderr
    folder.mkdir(parents=True, exist_ok=True)
    src = Path(shutil.move(str(jxl), str(folder / jxl.name)))
    assert _c()._exif_blob_of(_rec()._G, str(src), "jxl") == blob
    return src


def _turned_block():
    """Orientation 6, the sizes as LONGs, a firmware's padded Software, a
    maker note ExifTool cannot parse and an IFD1 thumbnail."""
    w = _W()
    exif = {33434: R((10, 2500)), 40962: L(64), 40963: L(48),
            37500: U(UNKNOWN_MAKER_NOTE), 0xa430: A("Camera Owner")}
    tags = {271: A("TestCam"), 274: S(6), 305: A("FW 1.33        "), 34665: L(0)}
    tags[34665] = L(w.ifd(exif)[0])
    off, nxt = w.ifd(tags)
    struct.pack_into("<I", w.buf, 4, off)
    thumb = b"\xff\xd8" + bytes(300) + b"\xff\xd9"
    t_at = w.add(thumb)
    ifd1, _n1 = w.ifd({259: S(6), 513: L(t_at), 514: L(len(thumb))})
    struct.pack_into("<I", w.buf, nxt, ifd1)
    return bytes(w.buf)


@needs_tools
@pytest.mark.parametrize("run", ["resize", "software", "in_place"])
def test_a_turned_jxl_with_such_maker_notes_is_written_with_its_edits(hostile, tmp_path,
                                                                     run):
    """Round 120's check, M-1/M-2/N-3, on the three runs it measured: the
    orientation reset, a derivative's size and the visible record made on
    the block itself -- the maker note the same bytes at the same offset,
    the sizes still LONGs, Software's padding kept before the record, the
    IFD1 thumbnail (still in the stored order) gone; dev21 refused the file
    (a derivative and in place) or rebuilt the maker note."""
    blob = _turned_block()
    src = _turned_jxl(hostile / "in", tmp_path, "t6", blob)
    before = src.read_bytes()
    if run == "in_place":
        keep = tmp_path / "t6_before.jxl"
        shutil.copyfile(src, keep)
        rc, log = _in_place(hostile, hostile / "in", "--jbrd-policy", "convert")
        out, ref, route = src, keep, "jxl->jxl"
        assert out.read_bytes() != before, "not replaced"
    else:
        extra = (("--resize-long", "32") if run == "resize"
                 else ("--encode-tag", "software"))
        rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1",
                              *extra)
        out, ref = hostile / "out" / "t6.jxl", src
        route = "jxl->jxl:derived" if run == "resize" else "jxl->jxl"
    assert rc == 0, log[-3000:]
    assert "EXIF edited by ExifTool" not in log, log[-3000:]
    got = _block(out)
    assert got[:len(blob)] != blob                 # edited ...
    _bo, d = _c()._exif_blob_dirs(got)
    _bo, ds = _c()._exif_blob_dirs(blob)
    mn, mn0 = d["ExifIFD"][37500], ds["ExifIFD"][37500]
    assert (mn.offset, mn.value) == (mn0.offset, mn0.value)      # ... the note untouched
    assert got[mn0.offset:mn0.offset + mn0.size] == blob[mn0.offset:mn0.offset + mn0.size]
    assert struct.unpack("<H", d["IFD0"][274].value[:2])[0] == 1
    w, h = d["ExifIFD"][40962], d["ExifIFD"][40963]
    assert (w.type, h.type) == (4, 4)
    if run == "resize":
        assert (struct.unpack("<I", w.value)[0], struct.unpack("<I", h.value)[0]) == (24, 32)
    else:
        assert (struct.unpack("<I", w.value)[0], struct.unpack("<I", h.value)[0]) == (48, 64)
    sw = d["IFD0"][305].value
    if run == "software":
        assert sw.startswith(b"FW 1.33         | gen=1 | cjxl d=1"), sw
    else:
        assert sw == b"FW 1.33        \x00"
    assert struct.unpack_from("<I", got, struct.unpack_from("<I", got, 4)[0] + 2
                              + 12 * len(d["IFD0"]))[0] == 0       # no IFD1
    assert not _exif_diffs(ref, out, route), _exif_diffs(ref, out, route)
    rd = _read(out, "-MakerNotes:all", "-warning")
    assert "Bogus" not in rd


@needs_tools
def test_a_block_that_cannot_be_edited_keeps_the_dev21_route_and_its_flag(hostile,
                                                                         tmp_path):
    """The one case left to ExifTool: a block that would outgrow a JPEG's
    EXIF segment once edited, with nothing in it that can be proven free
    (here: a large maker note whose directory is not found). The edit is
    ExifTool's after the block, as dev21 did; on such maker notes that is
    the file's error naming --exiftool-ignore-minor, and the flag writes it."""
    big = b"XYZBIGNOTE\x00\x01" + bytes(range(256)) * 250
    blob = _exif_block({271: A("TestCam"), 305: A("FW")},
                       {33434: R((10, 2500)), 37500: U(big)})
    pad = _c()._EXIF_BLOCK_JPEG_MAX - 8 - len(blob)
    assert pad > 0
    blob = blob + bytes(pad // 2) + b"\x01" * (pad - pad // 2)     # no zero tail
    src = _jxl_with_exif(hostile / "in", "big", blob, tmp=tmp_path)
    with pytest.raises(_c()._RawTiffError):
        _c()._exif_block_edited(blob, software=b"FW | gen=1 | cjxl d=1.0 e=7")
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1",
                          "--encode-tag", "software")
    assert "EXIF edited by ExifTool after the block" in log, log[-3000:]
    assert rc == 1, log[-3000:]
    assert "--exiftool-ignore-minor" in log, log[-3000:]
    assert not (hostile / "out" / "big.jxl").exists()
    rc, log = _recompress(hostile, hostile / "in", hostile / "out2", "--distance", "1",
                          "--encode-tag", "software", "--exiftool-ignore-minor")
    assert rc == 0, log[-3000:]
    assert "METADATA WRITTEN UNCHECKED (-m)" in log, log[-3000:]


@needs_tools
def test_an_empty_exif_box_is_no_exif(hostile, tmp_path):
    """Round 120's check, N-2: an Exif box holding its offset and nothing
    after it is recompressed as a master without EXIF (dev20 did; dev21 made
    it the file's error). Content that is not a TIFF header stays an error."""
    src = _jxl_with_exif(hostile / "in", "empty", None, tmp=tmp_path)
    data = src.read_bytes()
    box = struct.pack(">I4s", 12, b"Exif") + b"\x00\x00\x00\x00"
    src.write_bytes(data + box)                         # after the codestream
    assert _c()._exif_blob_of(_rec()._G, str(src), "jxl") is None
    rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1")
    assert rc == 0, log[-3000:]
    assert _block(hostile / "out" / "empty.jxl") is None
    # the re-check's N-7: the verifier reads it as no EXIF too
    assert "metadata check: 0 difference(s) (jxl->jxl) | empty.jxl" in log, log[-3000:]
    assert not _exif_diffs(src, hostile / "out" / "empty.jxl")
    bad = _jxl_with_exif(hostile / "in2", "notiff", None, tmp=tmp_path)
    data = bad.read_bytes()
    box = struct.pack(">I4s", 16, b"Exif") + b"\x00\x00\x00\x00" + b"ABCD"
    bad.write_bytes(data + box)
    rc, log = _recompress(hostile, hostile / "in2", hostile / "out2", "--distance", "1")
    assert rc == 1, log[-3000:]
    assert "no TIFF header" in log, log[-3000:]


# ------------------------------------------------- the block edited in Python
def _ifd1_block(pad=0, tail=b""):
    w = _W()
    exif = {33434: R((10, 2500)), 40962: L(4000), 40963: S(3000)}
    tags = {271: A("Cam"), 274: S(8), 305: A("FW 1.33    "), 34665: L(0)}
    tags[34665] = L(w.ifd(exif)[0])
    off, nxt = w.ifd(tags)
    struct.pack_into("<I", w.buf, 4, off)
    thumb = b"\xff\xd8" + bytes(500) + b"\xff\xd9"
    t_at = w.add(thumb)
    ifd1, _n = w.ifd({259: S(6), 513: L(t_at), 514: L(len(thumb))})
    struct.pack_into("<I", w.buf, nxt, ifd1)
    return bytes(w.buf) + bytes(pad) + tail


def _dirs(blob):
    return _c()._exif_blob_dirs(blob)[1]


def _num(t):
    return struct.unpack("<" + ("H" if t.type == 3 else "I"), t.value[:2 if t.type == 3 else 4])[0]


def test_the_edits_keep_every_other_byte_where_it_was():
    c = _c()
    blob = _ifd1_block()
    out = c._exif_block_edited(blob, orientation_one=True, drop_ifd1=True, swap_sizes=True)
    assert len(out) == len(blob)               # all in place: nothing appended
    d = _dirs(out)
    assert _num(d["IFD0"][274]) == 1 and d["IFD0"][274].type == 3
    # The swap carries each value's own type: width SHORT 3000, height LONG 4000.
    assert (d["ExifIFD"][40962].type, _num(d["ExifIFD"][40962])) == (3, 3000)
    assert (d["ExifIFD"][40963].type, _num(d["ExifIFD"][40963])) == (4, 4000)
    first = struct.unpack_from("<I", out, 4)[0]
    assert struct.unpack_from("<I", out, first + 2 + 12 * len(d["IFD0"]))[0] == 0
    changed = [i for i in range(len(blob)) if blob[i] != out[i]]
    # Only the entries' fields and the next pointer moved.
    assert len(changed) <= 12, changed


def test_one_size_alone_takes_the_other_s_code_and_an_absent_orientation_stays_absent():
    c = _c()
    blob = _exif_block({271: A("Cam")}, {40962: L(4000), 33434: R((1, 2))})
    out = c._exif_block_edited(blob, orientation_one=True, swap_sizes=True)
    d = _dirs(out)
    assert 274 not in d["IFD0"]
    assert 40962 not in d["ExifIFD"] and _num(d["ExifIFD"][40963]) == 4000


def test_sizes_are_added_where_absent_and_keep_their_type_where_present():
    c = _c()
    blob = _exif_block({271: A("Cam")}, {33434: R((1, 2)), 40962: L(4000)})
    out = c._exif_block_edited(blob, sizes=(512, 384))
    assert out[:len(blob)] != blob and len(out) > len(blob)
    d = _dirs(out)
    assert (d["ExifIFD"][40962].type, _num(d["ExifIFD"][40962])) == (4, 512)
    assert (d["ExifIFD"][40963].type, _num(d["ExifIFD"][40963])) == (3, 384)
    assert d["ExifIFD"][33434].value == struct.pack("<II", 1, 2)
    # No ExifIFD at all: one is made, IFD0 points at it.
    out = c._exif_block_edited(_exif_block({271: A("Cam")}), sizes=(70000, 384))
    d = _dirs(out)
    assert (d["ExifIFD"][40962].type, _num(d["ExifIFD"][40962])) == (4, 70000)
    assert d["IFD0"][271].value == b"Cam\x00"


def test_software_is_set_added_and_removed():
    c = _c()
    blob = _exif_block({271: A("Cam"), 305: A("FW")}, {33434: R((1, 2))})
    d = _dirs(c._exif_block_edited(blob, software=b"FW | gen=1 | cjxl d=1.0 e=7"))
    assert d["IFD0"][305].value == b"FW | gen=1 | cjxl d=1.0 e=7\x00"
    d = _dirs(c._exif_block_edited(blob, software=b""))
    assert 305 not in d["IFD0"] and d["IFD0"][271].value == b"Cam\x00"
    d = _dirs(c._exif_block_edited(_exif_block({271: A("Cam")}), software=b"gen=1"))
    assert d["IFD0"][305].value == b"gen=1\x00"


def test_a_block_that_would_outgrow_a_jpeg_segment_uses_its_free_tail():
    """djxl cannot write a JPEG whose EXIF is larger than an APP1 holds
    ("Bogus marker length", measured): a block that fitted keeps fitting --
    written over its zero padding, or over the IFD1 thumbnail it drops --,
    else refused (the caller then leaves the edits to ExifTool)."""
    c = _c()
    top = c._EXIF_BLOCK_JPEG_MAX
    base = _ifd1_block()
    padded = base + bytes(top - len(base))            # a camera's zero padding
    assert len(padded) == top
    out = c._exif_block_edited(padded, software=b"FW 1.33     | gen=1 | cjxl d=1.0 e=7")
    assert len(out) <= top
    assert _dirs(out)["IFD0"][305].value.startswith(b"FW 1.33     | gen=1")
    # The thumbnail is kept (still referenced): the tail starts after it.
    assert out[len(base) - 40:len(base)] == base[-40:]
    # The thumbnail it drops is free too: the edits go over it.
    out = c._exif_block_edited(padded, drop_ifd1=True, orientation_one=True,
                               software=b"FW 1.33     | gen=1 | cjxl d=1.0 e=7")
    assert len(out) < len(base)
    # A tail that is not zeros is not free, the thumbnail dropped or not
    # (round 120's re-check, M-3: with drop_ifd1 nothing was checked and a
    # Nikon preview past its note was written over): the fallback.
    noisy = base + b"\x01" * (top - len(base))
    for drop in (False, True):
        with pytest.raises(c._RawTiffError):
            c._exif_block_edited(noisy, drop_ifd1=drop, orientation_one=drop,
                                 software=b"FW 1.33     | gen=1 | cjxl d=1.0 e=7")
    # A maker note whose directory points outside it: nothing is free.
    mn = struct.pack("<H", 2) + struct.pack("<HHII", 1, 2, 8, 60000) \
        + struct.pack("<HHII", 2, 2, 8, 60010) + b"\0\0\0\0"
    blob = _exif_block({271: A("Cam"), 305: A("FW")}, {37500: U(mn)})
    blob = blob + bytes(top - len(blob))
    with pytest.raises(c._RawTiffError):
        c._exif_block_edited(blob, software=b"FW | gen=1 | cjxl d=1.0 e=7")


def test_the_free_tail_never_takes_a_byte_that_is_not_zero_or_the_dropped_ifd1():
    """Round 120's re-check, M-3: data past every structure the block's
    directories describe -- a Nikon maker note's preview, which its note's
    directory does not say -- was taken as the dropped IFD1's and written
    over. Every byte that is neither zero nor IFD1's own stays where it was;
    the edits go over the zeros after it, else the block is refused."""
    c = _c()
    top = c._EXIF_BLOCK_JPEG_MAX
    base = _ifd1_block()
    data = bytes(range(1, 256)) * 40                  # 10 200 bytes nobody points at
    blob = base + data
    blob += bytes(top - len(blob))
    sw = b"FW 1.33     | gen=1 | cjxl d=1.0 e=7"
    out = c._exif_block_edited(blob, drop_ifd1=True, orientation_one=True, software=sw)
    assert len(out) <= top
    assert out[:len(base) + len(data)][len(base):] == data      # kept, in place
    assert _dirs(out)["IFD0"][305].value == sw + b"\x00"
    # No zeros after it: nothing is free, the caller leaves it to ExifTool.
    tight = base + data + b"\x07" * (top - len(base) - len(data))
    with pytest.raises(c._RawTiffError):
        c._exif_block_edited(tight, drop_ifd1=True, orientation_one=True, software=sw)


def test_the_editor_refuses_a_loop_into_ifd0_and_an_orientation_of_two_values():
    """Round 120's re-check, N-9: an ExifIFD pointer back into IFD0 and an
    Orientation of count 2 were edited; both go to the fallback now."""
    c = _c()
    blob = bytearray(_exif_block({271: A("Cam"), 274: S(6)}, {40962: S(64), 40963: S(48)}))
    first = struct.unpack_from("<I", blob, 4)[0]
    n = struct.unpack_from("<H", blob, first)[0]
    for i in range(n):
        e = first + 2 + 12 * i
        if struct.unpack_from("<H", blob, e)[0] == 34665:
            struct.pack_into("<I", blob, e + 8, first)
    with pytest.raises(c._RawTiffError):
        c._exif_block_edited(bytes(blob), swap_sizes=True)
    two = _exif_block({271: A("Cam"), 274: S(6, 6)})
    with pytest.raises(c._RawTiffError):
        c._exif_block_edited(two, orientation_one=True)


def test_a_second_software_record_keeps_the_firmware_s_padding():
    """Round 120's re-check, N-6: the first --encode-tag software kept the
    padding spaces of the camera's Software before " | <record>", the
    second took them out with the old record."""
    m = _rec()
    once = "645D Ver 1.33           | gen=1 | cjxl d=1.0 e=7"
    new, _o = m._record_field_value("software", "gen=2 | cjxl d=1.0 e=7 | cjxl d=2.0 e=7",
                                    once, "software")
    assert new == "645D Ver 1.33           | gen=2 | cjxl d=1.0 e=7 | cjxl d=2.0 e=7"
    # the record taken away (another mode): the value as the camera wrote it
    new, _o = m._record_field_value("history", "gen=2 | cjxl d=2.0 e=7", once, "software")
    assert new == "645D Ver 1.33          "
    # one space only: the separator's, nothing kept
    new, _o = m._record_field_value("history", "", "FW | gen=1 | cjxl d=1.0 e=7", "software")
    assert new == "FW"


WINDOW = OWNER / "JPEG_varied"


@needs_tools
@pytest.mark.parametrize("src", ["nikon_srgb_profile__DSC_1242.JPG",
                                 "nikon_adobergb__DSC_5525_NXstudio_01.JPG"])
def test_a_real_nikon_block_at_the_segment_s_limit_keeps_its_preview_in_place(
        hostile, tmp_path, src):
    """Round 120's re-check, M-3, its repro: a real Nikon block turned (6)
    and padded with zeros to 65526 bytes, recompressed in place with
    --encode-tag software. d196597 swapped the master with its maker-note
    preview (40 200 / 50 905 bytes, past the note) overwritten and
    NEFBitDepth changed. Now: replaced with 0 EXIF differences, the note's
    bytes and the preview the same."""
    path = WINDOW / src
    if not path.exists():
        pytest.skip("the owner's fixtures")
    c = _c()
    blob = bytearray(c._exif_blob_of(_rec()._G, str(path), "jpeg"))
    bo = "<" if blob[:2] == b"II" else ">"
    first = struct.unpack_from(bo + "I", blob, 4)[0]
    for i in range(struct.unpack_from(bo + "H", blob, first)[0]):
        e = first + 2 + 12 * i
        if struct.unpack_from(bo + "H", blob, e)[0] == 274:
            struct.pack_into(bo + "H", blob, e + 8, 6)
    top = c._EXIF_BLOCK_JPEG_MAX - 1
    assert len(blob) <= top
    blob = bytes(blob) + bytes(top - len(blob))
    lib = hostile / "lib"
    jxl = _turned_jxl(lib, tmp_path, "win", blob)
    keep = tmp_path / "win_before.jxl"
    shutil.copyfile(jxl, keep)
    prev0 = _read(keep, "-b", "-PreviewIFD:PreviewImage")
    assert len(prev0) > 30000
    rc, log = _in_place(hostile, lib, "--encode-tag", "software")
    assert rc == 0, log[-3000:]
    assert jxl.read_bytes() != keep.read_bytes(), "not replaced"
    assert "EXIF edited by ExifTool" not in log, log[-3000:]
    assert "metadata check: 0 difference(s)" in log, log[-3000:]
    got = _block(jxl)
    assert len(got) <= c._EXIF_BLOCK_JPEG_MAX
    _bo, ds = c._exif_blob_dirs(blob)
    _bo, d = c._exif_blob_dirs(got)
    mn0, mn = ds["ExifIFD"][37500], d["ExifIFD"][37500]
    assert (mn.offset, mn.value) == (mn0.offset, mn0.value)
    # every byte that is not zero is where it was, but the edited entries
    edited = {i for i in range(len(blob)) if i < len(got) and got[i] != blob[i]}
    assert all(blob[i] == 0 or i < mn0.offset for i in edited), sorted(edited)[:20]
    assert _read(jxl, "-b", "-PreviewIFD:PreviewImage") == prev0
    assert not _exif_diffs(keep, jxl), _exif_diffs(keep, jxl)


def test_the_block_s_own_software_value_is_the_one_edited(monkeypatch):
    """N-3: the reading had lost a firmware's padding spaces; the record goes
    after the value AS STORED. With no Software in the block, the metadata
    command's value is the one added."""
    m = _rec()
    blob = _exif_block({271: A("Cam"), 305: A("645D Ver 1.33   ")}, {33434: R((1, 2))})
    args = ["-overwrite_original", "-Software=645D Ver 1.33 | gen=1 | cjxl d=1.0 e=7",
            "out.jxl"]
    out = m._edited_exif_block(blob, args, "software", "gen=1 | cjxl d=1.0 e=7")
    assert _dirs(out)["IFD0"][305].value == b"645D Ver 1.33    | gen=1 | cjxl d=1.0 e=7\x00"
    out = m._edited_exif_block(_exif_block({271: A("Cam")}), args, "software",
                               "gen=1 | cjxl d=1.0 e=7")
    assert _dirs(out)["IFD0"][305].value == b"645D Ver 1.33 | gen=1 | cjxl d=1.0 e=7\x00"
    # An EXIF edit it does not know: left to ExifTool.
    edits, other = m._exif_edits_of(["-overwrite_original", "-EXIF:Artist=x", "out.jxl"])
    assert other == ["-EXIF:Artist=x"]


@needs_tools
def test_padding_spaces_before_the_record_are_not_a_difference(hostile, tmp_path):
    """The verifier reads a Software that holds the record without the spaces
    before " | "; a field without the record still compares exactly."""
    a = _jxl_with_exif(hostile / "a", "a", _exif_block({305: A("FW 1.33   ")}), tmp=tmp_path)
    b = _jxl_with_exif(hostile / "b", "b",
                       _exif_block({305: A("FW 1.33    | gen=1 | cjxl d=1.0 e=7")}),
                       tmp=tmp_path)
    assert not [x for x in _exif_diffs(a, b) if str(x[1]) == "305"]
    c = _jxl_with_exif(hostile / "c", "c", _exif_block({305: A("FW 1.33")}), tmp=tmp_path)
    assert [x for x in _exif_diffs(a, c) if str(x[1]) == "305"]
    e = _jxl_with_exif(hostile / "e", "e",
                       _exif_block({305: A("FW 1.34    | gen=1 | cjxl d=1.0 e=7")}),
                       tmp=tmp_path)
    assert [x for x in _exif_diffs(a, e) if str(x[1]) == "305"]


@needs_tools
@pytest.mark.parametrize("how", ["delete", "in_place"])
def test_the_flag_is_refused_with_a_delete_and_in_place(hostile, tmp_path, how):
    src, _blob = _maker_note_jxl(hostile / "in", tmp_path)
    before = src.read_bytes()
    if how == "delete":
        rc, log = _recompress(hostile, hostile / "in", hostile / "out", "--distance", "1",
                              "--exiftool-ignore-minor", "--delete-source",
                              "--delete-confirm-off")
    else:
        rc, log = _in_place(hostile, hostile / "in", "--exiftool-ignore-minor")
    assert rc == 2, log[-3000:]
    assert "ignore minor errors" in log, log[-3000:]
    assert src.read_bytes() == before
    assert not (hostile / "out").exists() or not any((hostile / "out").iterdir())


def test_minus_m_reaches_exiftool_only_with_the_setting(monkeypatch):
    m = _rec()
    seen = []

    def fake_run(cmd, timeout, *a, **k):
        argfile = Path(cmd[cmd.index("-@") + 1])
        seen.append(argfile.read_text(encoding="utf-8").splitlines())

        class Res:
            returncode, stdout, stderr = 0, "", ""
        return Res()

    monkeypatch.setattr(m, "_run_captured", fake_run)
    assert m.EXIFTOOL_IGNORE_MINOR is False
    assert "EXIFTOOL_IGNORE_MINOR" not in m._OVERLAY_SETTINGS
    m._run_exiftool_argfile(["-ver"])
    assert "-m" not in seen[-1]
    monkeypatch.setattr(m, "EXIFTOOL_IGNORE_MINOR", True)
    m._run_exiftool_argfile(["-ver"])
    assert "-m" in seen[-1]


# ----------------------------------------------------------------- real files
REAL = [OWNER / "TIFF16_varied" / n for n in (
    "E990__DSCN0835_ProPhoto-g22_v1.tif",                # Nikon, a type-1 maker note
    "FinePixS5Pro___DSF5249_ProPhoto-g22_v1.tif",        # Fuji
    "C5050Z_omworkspace_srgb_iptc__P1010028.tif")] + [   # Olympus, IPTC
    OWNER / "TIFF_scans_varied" / n for n in (
        "rgb8_silverfast_orientation3__0010.tif",        # SilverFast
        "gray8_silverfast_2page_be__0017.tif")]           # SilverFast, MM, 2 pages


@needs_tools
@pytest.mark.skipif(not all(p.exists() for p in REAL), reason="the owner's fixtures")
def test_real_masters_keep_every_exif_tag(tmp_path):
    """The owner's real files, encoded by this version, recompressed lossy
    (direct route), lossless (from a lossy master: the decode route where the
    profile asks it) and as a resized derivative: nothing in the EXIF groups,
    the maker note's bytes or only its offsets moved."""
    root = tmp_path / HOSTILE / LONG.strip()
    syn = tmp_path / "in"
    syn.mkdir(parents=True)
    for f in REAL:
        shutil.copyfile(f, syn / f.name)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", syn, root / "m", "--mode", "0",
                   "--workers", "4", timeout=1800)
    assert rc == 0, log[-3000:]
    masters = sorted((root / "m").glob("*.jxl"))
    assert len(masters) >= len(REAL)
    found = {}
    for tag, extra, route in (("d2", ("--distance", "2"), "jxl->jxl"),
                              ("d0", ("--distance", "0"), "jxl->jxl"),
                              ("rs", ("--distance", "1", "--resize-long", "256"),
                               "jxl->jxl:derived")):
        # --on-scan convert: the SilverFast masters are lossless scans, which
        # a plain run copies as they are (round 120's check, N-1).
        rc, log = _run(root, "jxl_recompressor.py", root / "m", root / tag, "--mode", "0",
                       "--workers", "4", "--no-keep-smaller", "--on-downgrade", "convert",
                       "--on-regeneration", "convert", "--on-scan", "convert", *extra,
                       timeout=1800)
        assert rc == 0, log[-3000:]
        for mst in masters:
            out = root / tag / mst.name
            if not out.exists():
                # Only a derivative leaves pages out (#552, #642): never the
                # main page of a TIFF.
                assert tag == "rs" and mst.stem not in {f.stem for f in REAL}, \
                    (tag, mst.name, log[-3000:])
                continue
            # Re-encoded, never a copy of the master (a copy proves nothing).
            assert out.read_bytes() != mst.read_bytes(), (tag, mst.name)
            d = _exif_diffs(mst, out, route)
            if d:
                found[(tag, mst.name)] = d
    assert not found, found


# ----------------------------------------------------- the wizard (N-4)
def _wizard():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import jxl_photo
    return jxl_photo


class _GateMenu:
    def __init__(self):
        self.errors = []

    def _print_error(self, msg):
        self.errors.append(msg)


def _jxl_wf(**over):
    wf = {"origin_format": "jxl", "dest_format": "jxl", "conversion_type": "jxl_recompress",
          "mode": 8, "advanced_options": {}, "expert_flags": "", "extra_options": {},
          "input_dir": "x"}
    wf.update(over)
    return wf


@pytest.mark.parametrize("where", ["option", "flags", "script"])
def test_the_wizard_refuses_minus_m_in_place_wherever_it_comes_from(monkeypatch, where):
    """Round 120's check, N-4: the option, the expert flags and the
    recompressor's own EXIFTOOL_IGNORE_MINOR = True are refused before the
    HHMM for a run in place, a direct run and every in-place manifest row."""
    wp = _wizard()
    over = {"option": {"extra_options": {"exiftool_ignore_minor": True}},
            "flags": {"expert_flags": "--exiftool-ignore-minor"},
            "script": {}}[where]
    real = wp._child_bool_setting
    monkeypatch.setattr(wp, "_child_bool_setting",
                        lambda mod, name, fb: (where == "script")
                        if name == "EXIFTOOL_IGNORE_MINOR" else real(mod, name, fb))
    m = _GateMenu()
    assert wp._job_gates(m, _jxl_wf(**over), "direct") is True
    assert any("cannot run in place" in e for e in m.errors), m.errors
    # Another folder: written beside, nothing replaced -- allowed.
    m = _GateMenu()
    assert wp._job_gates(m, _jxl_wf(mode=1, **over), "direct") is False, m.errors
    # A manifest: the rows in place are named.
    m = _GateMenu()
    ctx = {"origin": "jxl", "dest": "jxl", "advanced": {},
           "row_effs": [({}, {}), ({}, {})],
           "resolved_entries": [("a", "b", 1), ("c", "", 8)]}
    assert wp._gate_manifest_derivatives(m, _jxl_wf(mode=99, **over), ctx) is True
    assert any("row(s) 2" in e for e in m.errors), m.errors
    m = _GateMenu()
    ctx["resolved_entries"] = [("a", "b", 1)]
    ctx["row_effs"] = [({}, {})]
    assert wp._gate_manifest_derivatives(m, _jxl_wf(mode=99, **over), ctx) is False, m.errors
