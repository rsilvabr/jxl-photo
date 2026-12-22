"""Round 119's check (2026-12-08): what the checker found in 2.31.1-dev20 and
the fixes that went into the same version.

- B-1: _maker_notes_landed refused page 0's maker note whenever ExifTool had
  REBUILT it on its copy (values reordered, padding gone, a preview kept
  outside the note not carried): 14 camera JPEGs -> JXL -> TIFF became
  METADATA COPY FAILED. A rebuilt note on page 0 is now judged by
  ExifTool's reading of both sides; the same bytes with offsets pointing
  outside the note (round 118's broken E990) stay an error.
- M-1: IFD0 tags that describe another kind of image (530, the old JPEG
  tables, FreeOffsets) are never patched into the decoded TIFF.
- M-2: a maker note whose offsets may count from its own start is never
  moved to a later page (left out instead).
- N-4: an inherited page with no page 0 to compare with keeps its own
  directories. N-9: a pointer's tag code inside an EXIF directory is left
  out, never a failed page.

Real cjxl, djxl and exiftool in a hostile folder (Japanese, [ ], a space,
%). Every test here fails at 44de7f0 (2.31.1-dev20 before the check) but
the two that pin what stays strict (the same bytes pointing outside, a later
page's note), which pass on both.
"""
import collections
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crossfix_r117_metadata_verifier import (  # noqa: E402
    HOSTILE, OWNER, _TOOLS, _load, _run)


def _dec():
    return _load("jxl_tiff_decoder")


def _c():
    return _dec()._common


needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason="needs cjxl, djxl, exiftool")

# B-1: camera JPEGs whose maker note ExifTool rebuilds on its copy (Sony,
# Nikon, both Olympus kinds -- one with a preview outside the note --, Canon,
# Ricoh): every one decoded in 2.31.1-dev19 and failed in dev20.
CAMERA_JPEGS = ("makernote_offsets__DSC03715", "nikon_srgb_profile__DSC_1242",
                "olympus_optical__P1280012", "olympus_imaging__P9230179",
                "baseline422__IMG_3483", "ricoh_caplio__R0010107")
CAMERA_DIR = OWNER / "JPEG_varied"


def _decoded(root, src):
    """JPEG folder -> lossless JXLs -> TIFFs; returns (rc, log, tiff folder)."""
    rc, log = _run(root, "jxl_jpeg_transcoder.py", src, root / "m", "--mode", "0",
                   "--workers", "2")
    assert rc == 0, log
    rc, log = _run(root, "jxl_tiff_decoder.py", root / "m", root / "b", "--mode", "0",
                   "--workers", "2", "--no-preview")
    return rc, log, root / "b"


@needs_tools
@pytest.mark.skipif(not all((CAMERA_DIR / (n + ".jpg")).is_file() for n in CAMERA_JPEGS),
                    reason="the owner's fixtures")
def test_B_1_a_maker_note_exiftool_rebuilt_is_no_failed_copy(tmp_path):
    root = tmp_path / HOSTILE
    src = root / "src"
    src.mkdir(parents=True)
    for n in CAMERA_JPEGS:
        shutil.copy2(CAMERA_DIR / (n + ".jpg"), src / (n + ".jpg"))
    rc, log, out = _decoded(root, src)
    assert "the camera's maker note" not in log, log
    assert rc == 0, log
    c = _c()
    for n in CAMERA_JPEGS:
        tif = out / (n + ".tif")
        assert tif.is_file(), n
        _bo, jd = c._exif_dirs(str(src / (n + ".jpg")), 0)
        _bo, td = c._exif_dirs(str(tif), 0)
        assert 37500 in jd["ExifIFD"], n
        assert 37500 in td["ExifIFD"], f"{n}: no maker note in the TIFF"


# ---------------------------------------------- B-1: the rule, without files
Tag = collections.namedtuple("Tag", "type count value offset size")


def _plans(a, jxl="x.jxl", page=0):
    return {page: {"mn0": a if page == 0 else None, "mn": None if page == 0 else a,
                   "src_bo": "<", "jxl": jxl}}


def _fake_tiff_note(monkeypatch, c, b):
    monkeypatch.setattr(c, "_exif_dirs", lambda path, page=0: ("<", {"ExifIFD": {37500: b}}))


def _fake_readings(monkeypatch, c, src, dst):
    monkeypatch.setattr(c, "_exiftool_readings",
                        lambda g, sides: [{"x.jxl": src}, {"t.tif": dst}])


def test_B_1_a_rebuilt_page_0_note_read_alike_passes(monkeypatch):
    dec = _dec()
    c = dec._common
    a = Tag(7, 40, b"\x01" + b"A" * 39, 300, 40)
    b = Tag(7, 36, b"B" * 36, 900, 36)
    _fake_tiff_note(monkeypatch, c, b)
    same = {"MakerNotes:Sony:Quality": "2", "MakerNotes:Sony:PreviewImageStart": "1",
            "MakerNotes:Sony:PreviewImageLength": "9000"}
    moved = dict(same, **{"MakerNotes:Sony:PreviewImageStart": "77",
                          "MakerNotes:Sony:PreviewImageLength": "0"})
    _fake_readings(monkeypatch, c, same, moved)
    assert dec._maker_notes_landed("t.tif", _plans(a)) is None
    # Another value read: the file's error.
    _fake_readings(monkeypatch, c, same, dict(moved, **{"MakerNotes:Sony:Quality": "3"}))
    assert "Quality" in dec._maker_notes_landed("t.tif", _plans(a))
    # No maker note read at all in the TIFF: an error.
    _fake_readings(monkeypatch, c, same, {"EXIF:ExifIFD:Make": "Sony"})
    assert "none of the JXL's maker note" in dec._maker_notes_landed("t.tif", _plans(a))

    # A reading that fails: "cannot tell" is an error (N-3).
    def broken(g, sides):
        raise RuntimeError("planted")
    monkeypatch.setattr(c, "_exiftool_readings", broken)
    assert "could not be compared" in dec._maker_notes_landed("t.tif", _plans(a))


def test_B_1_the_same_bytes_pointing_outside_stay_an_error(monkeypatch):
    """Round 118's broken E990: the JXL's bytes at another place, offsets
    inside counted for the old place -- never judged by a reading."""
    dec = _dec()
    c = dec._common
    note, _inner = _ifd_note(5000)
    a = Tag(7, len(note), note, 5000, len(note))
    b = Tag(7, len(note), note, 9000, len(note))
    _fake_tiff_note(monkeypatch, c, b)
    _fake_readings(monkeypatch, c, {}, {})
    assert dec._maker_notes_landed("t.tif", _plans(a))


def test_B_1_a_later_page_s_rebuilt_note_is_not_judged_by_a_reading(monkeypatch):
    dec = _dec()
    c = dec._common
    a = Tag(7, 40, b"\x01" + b"A" * 39, 300, 40)
    _fake_tiff_note(monkeypatch, c, Tag(7, 36, b"B" * 36, 900, 36))
    _fake_readings(monkeypatch, c, {}, {})
    assert dec._maker_notes_landed("t.tif", _plans(a, page=1))


def _ifd_note(base, bo="<"):
    payload = b"HELLO MAKER NOTE"
    ifd = struct.pack(bo + "H", 2)
    ifd += struct.pack(bo + "HHI", 1, 3, 1) + struct.pack(bo + "HH", 7, 0)
    ifd += struct.pack(bo + "HHI", 2, 2, len(payload)) + struct.pack(bo + "I", 0)
    ifd += struct.pack(bo + "I", 0)
    at = len(ifd)
    note = bytearray(ifd + payload)
    struct.pack_into(bo + "I", note, 2 + 12 + 8, base + at)
    return bytes(note), at


# ------------------------------------------------------------------- M-1
@needs_tools
def test_M_1_a_jpeg_s_ycbcr_subsampling_never_reaches_the_tiff(tmp_path):
    from PIL import Image
    root = tmp_path / HOSTILE
    src = root / "src"
    src.mkdir(parents=True)
    jpg = src / "cam [1].jpg"
    rng = np.random.default_rng(7)
    Image.fromarray(rng.integers(0, 255, (64, 96, 3), dtype=np.uint8)).save(jpg, quality=90)
    r = subprocess.run(["exiftool", "-q", "-overwrite_original", "-Make=Cam",
                        "-IFD0:YCbCrSubSampling=2 2", "-IFD0:YCbCrPositioning=2", "-"],
                       input=jpg.read_bytes(), capture_output=True)
    assert r.returncode == 0 and r.stdout[:2] == b"\xff\xd8", r.stderr
    jpg.write_bytes(r.stdout)
    rc, log, out = _decoded(root, src)
    assert rc == 0, log
    tif = out / "cam [1].tif"
    import tifffile
    with tifffile.TiffFile(str(tif)) as t:
        assert 530 not in t.pages[0].tags
        assert t.pages[0].tags[271].value == "Cam"
        t.pages[0].asarray()


def _plan(dirs, page_no=1, first=None):
    dec = _dec()
    c = dec._common
    tags = {n: {code: c._RawTag(*v) for code, v in d.items()} for n, d in dirs.items()}
    for n in ("IFD0", "ExifIFD", "GPS", "Interop"):
        tags.setdefault(n, {})
    return dec._page_patch_plan("x.jxl", ("<", tags), page_no, 3, first)


def test_M_1_foreign_layout_tags_are_not_in_the_patch():
    asc = lambda s: (2, len(s) + 1, s.encode() + b"\0", 0, len(s) + 1)  # noqa: E731
    ifd0 = {271: asc("Cam"), 530: (3, 2, struct.pack("<2H", 2, 2), 0, 4),
            519: (4, 1, struct.pack("<I", 1234), 0, 4), 288: (4, 1, b"\0\0\0\0", 0, 4)}
    plan = _plan({"IFD0": ifd0}, page_no=0)
    assert set(plan["set_tags"]) == {271}
    assert not plan["left_out"]


# ------------------------------------------------------------------- N-9
def test_N_9_a_pointer_s_code_inside_a_directory_is_left_out():
    exif = {36867: (2, 20, b"2025:01:01 00:00:00\0", 0, 20),
            514: (4, 1, struct.pack("<I", 4000), 0, 4)}
    plan = _plan({"ExifIFD": exif}, page_no=0)
    assert set(plan["subdirs"]["ExifIFD"]) == {36867}
    assert ("ExifIFD", 514) in {(d, code) for d, code, _w in plan["left_out"]}


# ------------------------------------------------------------------- M-2
def test_M_2_a_note_whose_offsets_may_count_from_itself_is_never_moved():
    c = _c()
    v1 = b"MAKERNOTE-VALUE-ONE\0"
    v2 = struct.pack("<4I", 1, 2, 3, 4)
    n, hl = 60, 10
    body = hl + 2 + 12 * n + 4
    note = b"PENTAX \0II" + struct.pack("<H", n)
    note += struct.pack("<HHI", 1, 2, len(v1)) + struct.pack("<I", body)
    for i in range(n - 2):
        note += struct.pack("<HHI", 2 + i, 3, 1) + struct.pack("<H", 7) + b"\0\0"
    note += struct.pack("<HHI", 500, 4, 4) + struct.pack("<I", body + len(v1))
    note += struct.pack("<I", 0) + v1 + v2
    assert not c._maker_note_self_relative(note)
    assert c._maker_note_moved(note, "<", 400, 400) is None
    assert c._maker_note_moved(note, "<", 400, 9000) is None
    # The plan leaves it out of a later page, said.
    plan = _plan({"ExifIFD": {37500: (7, len(note), note, 400, len(note))}}, page_no=1)
    assert plan["maker_note"] is None
    assert ("ExifIFD", 37500) in {(d, code) for d, code, _w in plan["left_out"]}
    # A note whose offsets can only count from the TIFF's start still moves.
    good, inner = _ifd_note(5000)
    moved = c._maker_note_moved(good, "<", 5000, 6000)
    assert struct.unpack("<I", moved[2 + 12 + 8:2 + 12 + 12])[0] == 6000 + inner


# ------------------------------------------------------------------- N-4
def test_N_4_an_inherited_page_without_page_0_keeps_its_own_directories():
    c = _c()
    dirs = {"ExifIFD": {36867: c._RawTag(2, 20, b"2025:01:01 00:00:00\0", 0, 20)},
            "GPS": {1: c._RawTag(2, 2, b"N\0", 0, 2)}, "Interop": {}, "IFD0": {}}
    assert c._exif_dirs_inherited(dirs, "<", None, None) == set()
