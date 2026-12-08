"""Round 118, the checker's corrections (B-1, M-1, M-2, N-1 to N-3, N-6).

B-1: a maker note whose inner offsets count from the TIFF header (Nikon's
first kind, Canon, Olympus "OLYMP", Sony...) must never land with its
pointers outside it. The writer: a '%' in the path copies it through a link
(or a copy) of the TIFF with a plain name -- the same ExifTool command as a
plain folder, so the same master; a raw maker note (D-8) sits at its own
offset in the block, else anywhere only when it provably holds no such
offset, else it is left out and the TIFF held. The verifier: the same bytes
at another place are a difference when its offsets now point outside it,
and ExifTool's reading of the maker note is compared in that state too.

M-1: the provenance tokens and the record of a TIFF page >= 1 are the
FILE's (page 0's XMP), as the encoder reads them.
M-2: a derivative keeps YCbCrPositioning and ComponentsConfiguration.
N-1: the EXIF byte order is compared. N-2: the inherited flag on page 0.
N-3: Windows' Padding may go only when it is padding.

Real cjxl, djxl and exiftool; hostile folders (Japanese, [ ], a space, and
a '%' where the route differs); the owner's files when present.
"""
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("r118_raw_exif_helpers",
                                               str(HERE / "test_crossfix_r118_encoder_raw_exif.py"))
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

HOSTILE, HOSTILE_PCT, OWNER = T.HOSTILE, T.HOSTILE_PCT, T.OWNER
needs_tools = T.needs_tools
A, S, L, R, U = T.A, T.S, T.L, T.R, T.U
_c, _enc, _diff, _keys, _exif_only, _encode, _exiftool = (
    T._c, T._enc, T._diff, T._keys, T._exif_only, T._encode, T._exiftool)


# ------------------------------------------------------------ a Nikon-style note
_NIKON_VALUES = ((3, b"COLOR\x00"), (4, b"FINE  \x00"), (5, b"AUTO  \x00"),
                 (6, b"NORMAL\x00"), (7, b"AF-S  \x00"))


def nikon_note(base):
    """A maker note of Nikon's first kind (no header, an IFD at its start
    whose values follow it, pointed at by offsets counted from the TIFF
    header) for a note that sits at `base`."""
    n = len(_NIKON_VALUES)
    ifd_len = 2 + 12 * n + 4
    entries, data = bytearray(), bytearray()
    for tag, v in _NIKON_VALUES:
        entries += struct.pack("<HHII", tag, 2, len(v), base + ifd_len + len(data))
        data += v + (b"\x00" if len(v) % 2 else b"")
    return struct.pack("<H", n) + bytes(entries) + b"\x00" * 4 + bytes(data)


def nikon_tiff(path, w=64, h=48, second_page=True):
    """Page 0: Make NIKON and that maker note; page 1 (when asked): no Make,
    no ExifIFD of its own -- the E990's layout (D-6)."""
    page = T.camera_page(maker_note=bytes(len(nikon_note(0))))
    page["ifd"][271] = A("NIKON")
    page["ifd"][272] = A("E990")
    page.update(w=w, h=h)
    pages = [page] + ([dict(ifd={305: A("page one")})] if second_page else [])
    T.build_tiff(path, pages)
    c = _c()
    _bo, dirs = c._exif_dirs(str(path), 0)
    off = dirs["ExifIFD"][37500].offset
    data = bytearray(Path(path).read_bytes())
    note = nikon_note(off)
    data[off:off + len(note)] = note
    Path(path).write_bytes(bytes(data))
    return Path(path), off


def _ifd0_pointers(value):
    """The out-of-line offsets of a little-endian IFD at the start of a
    maker note (Nikon's first kind: the synthetic note and the E990's),
    read here, not by the code under test."""
    value = bytes(value)
    n = struct.unpack("<H", value[:2])[0]
    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}
    out = []
    for i in range(n):
        _tag, typ, cnt, field = struct.unpack("<HHII", value[2 + 12 * i:14 + 12 * i])
        if sizes.get(typ, 1) * cnt > 4:
            out.append(field)
    return out


def _note_outside(path, page=0):
    """How many of the output's maker-note offsets point outside it."""
    c = _c()
    _bo, dirs = c._exif_dirs(str(path), page, _enc()._G)
    mn = dirs["ExifIFD"].get(37500)
    assert mn is not None, path
    ptrs = _ifd0_pointers(mn.value)
    assert ptrs, path
    return mn, sum(1 for v in ptrs if not mn.offset <= v < mn.offset + mn.size)


# ------------------------------------------------------------ B-1, the writer
@needs_tools
def test_b1_a_percent_folder_gives_the_same_master_as_a_plain_one(tmp_path):
    """The E990 case, synthetic: page 1 inherits page 0's ExifIFD and has no
    Make. Both folders copy the note with ExifTool (offsets corrected, all
    inside it); no note goes in raw; the two masters' notes are the same."""
    got = {}
    for label, folder in (("pct", HOSTILE_PCT), ("plain", HOSTILE)):
        root = tmp_path / label / folder
        tif, _off = nikon_tiff(root / "in" / "nikon.tif")
        log = _encode(root, root / "in", root / "out")
        assert "Maker note as stored" not in log and "Not carried" not in log, log[-3000:]
        for page, name in ((0, "nikon.jxl"), (1, "nikon_page1.jxl")):
            mn, outside = _note_outside(root / "out" / name)
            assert outside == 0, (label, name)
            d = [x for x in _diff(tif, root / "out" / name, sp=page) if x[0] == "MakerNotes"]
            assert not d, (label, name, d)
            got.setdefault(name, {})[label] = (mn.offset, bytes(mn.value))
    for name, v in got.items():
        assert v["pct"] == v["plain"], name


@needs_tools
def test_b1_the_owner_s_e990_is_the_same_master_in_a_percent_folder(tmp_path):
    src = OWNER / "TIFF_tagless" / "E990" / "DSCN0834_in_camera.TIF"
    if not src.is_file():
        pytest.skip("the owner's fixture is not here")
    got = {}
    for label, folder in (("pct", HOSTILE_PCT), ("plain", HOSTILE)):
        root = tmp_path / label / folder
        (root / "in").mkdir(parents=True)
        shutil.copy2(src, root / "in" / src.name)
        log = _encode(root, root / "in", root / "out", "--multipage-mode", "split_all")
        assert "Maker note as stored" not in log, log[-3000:]
        for jxl in sorted((root / "out").glob("*.jxl")):
            mn, outside = _note_outside(jxl)
            assert outside == 0, (label, jxl.name)
            got.setdefault(jxl.name, {})[label] = (mn.offset, bytes(mn.value))
    assert len(got) == 2, got.keys()
    for name, v in got.items():
        assert v["pct"] == v["plain"], name


def test_b1_a_raw_maker_note_sits_where_it_sat(tmp_path):
    c = _c()
    tif, off = nikon_tiff(tmp_path / HOSTILE / "n.tif")
    for page in (0, 1):
        blob, left_out, info = c._exif_blob_from_tiff_page(str(tif), page, raw_maker_note=True)
        bo, dirs = c._exif_blob_dirs(blob)
        mn = dirs["ExifIFD"][37500]
        assert mn.offset == off and bytes(mn.value) == nikon_note(off), (page, mn.offset, off)
        assert all(off <= v < off + mn.size for v in _ifd0_pointers(mn.value))
        assert info.get("maker_note_placement") == "original"
        assert not [x for x in left_out if x[1] == 37500]
    # Without the raw maker note the block is as before (no padding).
    blob, _l, info = c._exif_blob_from_tiff_page(str(tif), 0)
    assert info.get("maker_note_placement") is None
    assert c._exif_blob_dirs(blob)[1]["ExifIFD"].get(37500) is None


def test_b1_a_raw_maker_note_that_cannot_sit_there_is_left_out(tmp_path, monkeypatch):
    c = _c()
    tif, off = nikon_tiff(tmp_path / HOSTILE / "n.tif")
    monkeypatch.setattr(c, "_RAW_MN_PLACE_MAX", off, raising=False)   # past the limit
    blob, left_out, info = c._exif_blob_from_tiff_page(str(tif), 0, raw_maker_note=True)
    assert 37500 not in c._exif_blob_dirs(blob)[1]["ExifIFD"]
    assert [x for x in left_out if x[:2] == ("ExifIFD", 37500)], left_out
    assert info.get("maker_note_placement") == "dropped"
    # A note with its own TIFF header (Nikon's third kind) may go anywhere;
    # one that is not an IFD at all cannot be judged: left out.
    for note, want in ((b"Nikon\x00\x02\x10\x00\x00II*\x00\x08\x00\x00\x00" + bytes(60),
                        "anywhere"),
                       (T.UNKNOWN_MAKER_NOTE, "dropped")):
        page = T.camera_page(maker_note=note)
        t2 = T.build_tiff(tmp_path / HOSTILE / f"{want}.tif", [page])
        blob, _l, info = c._exif_blob_from_tiff_page(str(t2), 0, raw_maker_note=True)
        held = c._exif_blob_dirs(blob)[1]["ExifIFD"].get(37500)
        assert (held is not None and bytes(held.value) == note) == (want == "anywhere")
        assert info.get("maker_note_placement") == want, note[:12]


def _tiny_jxl(folder):
    folder.mkdir(parents=True, exist_ok=True)
    png = folder / "t.png"
    Image.fromarray(np.zeros((8, 8, 3), np.uint8)).save(png)
    jxl = folder / "t.jxl"
    r = subprocess.run(["cjxl", str(png), str(jxl), "-d", "0", "--container=1"],
                       capture_output=True)
    assert r.returncode == 0, r.stderr
    return jxl


@needs_tools
@pytest.mark.parametrize("limit", ["fits", "past"])
def test_b1_the_d8_fallback_never_writes_offsets_outside_the_note(tmp_path, monkeypatch, limit):
    """ExifTool's copy fails (forced): the raw block goes in last. At its own
    offset its offsets point inside it; past the limit it is left out and
    the TIFF held (Not carried), never written at another place."""
    enc = _enc()
    c = enc._common
    root = tmp_path / HOSTILE_PCT
    tif, off = nikon_tiff(root / "in" / "n.tif")
    if limit == "past":
        monkeypatch.setattr(c, "_RAW_MN_PLACE_MAX", off, raising=False)
    jxl = _tiny_jxl(root / "out")
    work = tmp_path / HOSTILE / "work"          # the scripts refuse a temp folder with '%'
    work.mkdir(parents=True)
    monkeypatch.setattr(enc, "_unarchived_content_sources", {})
    said = []
    monkeypatch.setattr(enc.logger, "warning", lambda m, *a, **k: said.append(m))
    monkeypatch.setattr(enc, "_exiftool_commands", lambda cmds, *a, **k: [
        SimpleNamespace(returncode=1, stdout="", stderr="Error: forced")] * len(cmds))
    plan = enc._exif_block_plan(tif, 1, work)
    enc._write_exif_block(plan, jxl, "n_page1.jxl")
    _bo, dirs = c._exif_dirs(str(jxl), 0, enc._G)
    if limit == "fits":
        mn, outside = _note_outside(jxl)
        assert outside == 0 and bytes(mn.value) == nikon_note(off)
        assert any("Maker note as stored" in m and "at its own offset" in m for m in said), said
        assert not enc._unarchived_content_sources
    else:
        assert 37500 not in dirs["ExifIFD"]
        assert 36867 in dirs["ExifIFD"]                  # the rest of the EXIF is there
        assert any("Not carried" in m and "maker note" in m for m in said), said
        assert os.path.normcase(str(tif)) in enc._unarchived_content_sources


# ------------------------------------------------------------ B-1, the verifier
def _write_block(jxl, blob):
    path = Path(jxl).parent / "mut.exif.bin"
    path.write_bytes(blob)
    r = _exiftool(["-overwrite_original", "-api", "NoMandatory=1", f"-Exif<={path}"], jxl)
    assert r.returncode == 0 and b"Error" not in r.stderr, r.stderr


def _moved_raw_block(c, tif, page, monkeypatch):
    """dev19's raw block: the note right after the IFDs (another place)."""
    with monkeypatch.context() as m:
        m.setattr(c, "_RAW_MN_PLACE_MAX", 0, raising=False)
        m.setattr(c, "_maker_note_pointers_outside", lambda *a, **k: 0, raising=False)
        blob, _l, info = c._exif_blob_from_tiff_page(str(tif), page, raw_maker_note=True)
    assert info.get("maker_note_placement", "anywhere") == "anywhere"
    return blob


@needs_tools
def test_b1_the_verifier_sees_the_same_bytes_at_another_place(tmp_path, monkeypatch):
    enc = _enc()
    c = enc._common
    root = tmp_path / HOSTILE
    tif, off = nikon_tiff(root / "in" / "n.tif")
    jxl = _tiny_jxl(root / "out")
    _write_block(jxl, _moved_raw_block(c, tif, 0, monkeypatch))
    d = _diff(tif, jxl)
    mn = [x for x in d if x[:3] == ("MakerNotes", "37500", "changed")]
    assert mn and "point outside it" in mn[0][3], d
    # Page 0 has its Make: ExifTool's reading of the note is compared too.
    assert [x for x in d if x[0] == "MakerNotes" and x[1].startswith("MakerNotes:")], d
    # The same block with the note at its own place: no difference.
    blob, _l, _i = c._exif_blob_from_tiff_page(str(tif), 0, raw_maker_note=True)
    _write_block(jxl, blob)
    assert not [x for x in _diff(tif, jxl) if x[0] == "MakerNotes"]


@needs_tools
def test_b1_the_verifier_sees_the_owner_s_e990_note_moved(tmp_path, monkeypatch):
    src = OWNER / "TIFF_tagless" / "E990" / "DSCN0834_in_camera.TIF"
    if not src.is_file():
        pytest.skip("the owner's fixture is not here")
    c = _c()
    root = tmp_path / HOSTILE                  # `-Exif<=` cannot read a '%' path (#550)
    (root / "in").mkdir(parents=True)
    tif = root / "in" / src.name
    shutil.copy2(src, tif)
    for page in (0, 1):
        jxl = _tiny_jxl(root / f"out{page}")
        if page:
            r = _exiftool(["-overwrite_original",
                           f"-XMP-dc:Relation+={c.EXIF_INHERITED_FLAG}"], jxl)
            assert r.returncode == 0, r.stderr
        _write_block(jxl, _moved_raw_block(c, tif, page, monkeypatch))
        d = _diff(tif, jxl, sp=page)
        mn = [x for x in d if x[:3] == ("MakerNotes", "37500", "changed")]
        assert mn and "13 offset(s)" in mn[0][3] if page else mn, (page, d)


def test_b1_pointer_count_units():
    c = _c()
    note = nikon_note(1000)
    raw = lambda off: c._RawTag(7, len(note), note, off, len(note))
    assert c._maker_note_pointers_outside(raw(1000), "<", raw(1000)) == 0
    assert c._maker_note_pointers_outside(raw(1000), "<", raw(400)) == len(_NIKON_VALUES)
    assert c._maker_note_inner_pointers(b"Nikon\x00\x02\x10\x00\x00II*\x00" + bytes(40),
                                        "<") == []
    assert c._maker_note_inner_pointers(b"FUJIFILM\x0c\x00\x00\x00" + bytes(40), "<") == []
    assert c._maker_note_inner_pointers(T.UNKNOWN_MAKER_NOTE, "<") is None


# ------------------------------------------------------------ M-1
def _token_diffs(tif, jxl, page):
    return [x for x in _diff(tif, jxl, sp=page) if x[0] == "tokens"]


@needs_tools
def test_m1_a_decoded_multipage_tiff_encoded_again_keeps_its_origin(tmp_path):
    """Page 0 of a TIFF the decoder wrote names the origin (tiff16) in its
    XMP; page 1 (8-bit) has no XMP. The encoder reads the FILE's origin for
    both pages, and so does the verifier: no token difference."""
    root = tmp_path / HOSTILE
    T.build_tiff(root / "a" / "two.tif", [T.camera_page(maker_note=None),
                                          dict(bits=8, ifd={305: A("p1")})])
    _encode(root, root / "a", root / "b")
    rc, log = T._run(root, "jxl_tiff_decoder.py", root / "b", root / "c", "--mode", "0",
                     "--workers", "1", "--depth-policy", "preserve_original", "--no-preview")
    assert rc == 0, log[-3000:]
    (tif,) = list((root / "c").glob("*.tif"))
    c = _c()
    p0 = c._tiff_page_tags(str(tif), 0)[0]
    assert b"jxlphoto-origin:tiff16" in bytes(p0[700].value)
    _encode(root, root / "c", root / "d")
    jxls = sorted((root / "d").glob("*.jxl"))
    assert len(jxls) == 2, jxls
    for page, jxl in enumerate(jxls):
        assert "jxlphoto-origin:tiff16" in T._tokens(jxl), (jxl.name, T._tokens(jxl))
        assert not _token_diffs(tif, jxl, page), (jxl.name, _token_diffs(tif, jxl, page))
    # A page whose origin really changed is still seen.
    bad = root / "e"
    bad.mkdir()
    shutil.copy2(jxls[1], bad / "x.jxl")
    r = _exiftool(["-overwrite_original", "-XMP-dc:Relation-=jxlphoto-origin:tiff16",
                   "-XMP-dc:Relation+=jxlphoto-origin:tiff8"], bad / "x.jxl")
    assert r.returncode == 0, r.stderr
    assert ("tokens", "jxlphoto-origin", "changed") in _keys(_diff(tif, bad / "x.jxl", sp=1))


@needs_tools
def test_m1_the_owner_s_capture_one_thumbnail_keeps_the_file_s_origin(tmp_path):
    src = (OWNER / "TIFF16_varied" /
           "NIKONZf_c1deflate_thumb_xpcomment__DSC_8320_ProPhoto-g22_v1.tif")
    if not src.is_file():
        pytest.skip("the owner's fixture is not here")
    root = tmp_path / HOSTILE_PCT
    (root / "in").mkdir(parents=True)
    tif = root / "in" / src.name
    shutil.copy2(src, tif)
    _encode(root, root / "in", root / "out", "--thumbnail-mode", "include")
    jxls = sorted((root / "out").glob("*.jxl"))
    assert len(jxls) == 2, jxls
    for jxl in jxls:
        m = re.search(r"_page(\d+)", jxl.name)
        page = int(m.group(1)) if m else 0
        assert not _token_diffs(tif, jxl, page), (jxl.name, _token_diffs(tif, jxl, page))


# ------------------------------------------------------------ M-2
@needs_tools
@pytest.mark.parametrize("folder", [HOSTILE, HOSTILE_PCT])
def test_m2_a_derivative_keeps_ycbcrpositioning_and_componentsconfiguration(tmp_path, folder):
    root = tmp_path / folder
    page = T.camera_page(maker_note=None)
    page["ifd"][531] = S(1)
    page["exif"][37121] = U(b"\x01\x02\x03\x00")
    bare = T.camera_page(maker_note=None)                 # neither: none invented
    T.build_tiff(root / "a" / "cam.tif", [page])
    T.build_tiff(root / "a" / "bare.tif", [bare])
    _encode(root, root / "a", root / "b")
    rc, log = T._run(root, "jxl_recompressor.py", root / "b", root / "c", "--mode", "0",
                     "--workers", "1", "--resize-long", "32")
    assert rc == 0, log[-3000:]
    c = _c()
    for name, has in (("cam", True), ("bare", False)):
        (jxl,) = list((root / "c").rglob(f"{name}*.jxl"))
        _bo, dirs = c._exif_dirs(str(jxl), 0, _enc()._G)
        if has:
            assert dirs["IFD0"][531].value == b"\x01\x00", dirs["IFD0"].get(531)
            assert bytes(dirs["ExifIFD"][37121].value) == b"\x01\x02\x03\x00"
        else:
            assert 531 not in dirs["IFD0"] and 37121 not in dirs["ExifIFD"]
        assert 40961 not in dirs["ExifIFD"]               # ColorSpace: never invented
        lost = [x for x in _diff(root / "b" / f"{name}.jxl", jxl, "jxl->jxl:derived")
                if x[1] in ("531", "37121")]
        assert not lost, lost


# ------------------------------------------------------------ N-1, N-2, N-3
@needs_tools
def test_n1_the_exif_byte_order_is_compared(tmp_path):
    root = tmp_path / HOSTILE
    page = T.camera_page(maker_note=None)
    le = T.build_tiff(root / "le.tif", [page])
    be = T.build_tiff(root / "be.tif", [page], bo=">")
    assert ("EXIF", "byteorder", "changed") in _keys(_diff(le, be, "tiff->tiff"))
    assert not [x for x in _diff(le, le, "tiff->tiff") if x[0] == "EXIF"]


@needs_tools
def test_n2_the_inherited_flag_on_page_0_is_said(tmp_path):
    root = tmp_path / HOSTILE
    T.build_tiff(root / "in" / "one.tif", [T.camera_page(maker_note=None)])
    _encode(root, root / "in", root / "out")
    jxl = root / "out" / "one.jxl"
    c = _c()
    assert not [x for x in _diff(root / "in" / "one.tif", jxl) if x[0] == "tokens"]
    r = _exiftool(["-overwrite_original", f"-XMP-dc:Relation+={c.EXIF_INHERITED_FLAG}"], jxl)
    assert r.returncode == 0, r.stderr
    assert ("tokens", c.EXIF_INHERITED_FLAG, "added") in _keys(_diff(root / "in" / "one.tif",
                                                                    jxl))


@needs_tools
@pytest.mark.parametrize("value, said", [
    (b"\x1c\xea\x00\x00\x00\x08" + bytes(40), False),   # Windows Photos' own
    (bytes(32), False),                                 # zeros only
    (b"\x1c\xea\x00\x00\x00\x08" + b"not padding" + bytes(20), True),
    (b"something else entirely", True),
])
def test_n3_windows_padding_goes_only_when_it_is_padding(tmp_path, value, said):
    root = tmp_path / HOSTILE
    page = T.camera_page(maker_note=None)
    page["ifd"][59932] = U(value)
    tif = T.build_tiff(root / "pad.tif", [page])
    jxl = _tiny_jxl(root / "out")
    d = _diff(tif, jxl)
    assert (("tifftag", "59932", "lost") in _keys(d)) == said, d


def test_n3_the_owner_s_windows_padding_is_padding():
    src = OWNER / "TIFF_scans_varied" / "rgb16_lzw_winphoto_padding__000015990007.tif"
    if not src.is_file():
        pytest.skip("the owner's fixture is not here")
    c = _c()
    assert c._windows_padding(c._tiff_page_tags(str(src), 0)[0][59932])
