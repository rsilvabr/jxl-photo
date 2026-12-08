"""Round 119 (U-14, U-21, U-23, U-24; the cross-review's B-2b, B-3a, B-3b,
B-4a, B-4b, B-5; revokes the owner's decision #18): the decoder gives each
page of the TIFF exactly the tags its master's EXIF block holds, AS STORED,
written into the page by _tiff_patch_page (common) right after tifffile and
before ExifTool -- no tag-by-tag copy, no tifffile resolution, no clean-up of
Software/ImageDescription.

- The cycle TIFF -> JXL -> TIFF gives back every page's metadata:
  _metadata_diff(original, decoded, "tiff->tiff", p, p) == [] page by page,
  on synthetic pages (here) and on the owner's real files (when present).
- _tiff_patch_page: II and MM, strips and tiles, 2+ pages, a value inline
  and out of line, a tag replaced and removed, the EXIF directories with
  their pointers, a maker note moved with its offsets; every other page and
  every value already in the file left where it was; a failure leaves the
  file as it was.

Synthetic files in a hostile folder (Japanese, [ ], a space, %, a long
path), REAL cjxl, djxl and exiftool. Every test here fails at 474b09c (the
decoder copied the EXIF tag by tag; the patcher did not exist).
"""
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
    A, R, S, HOSTILE, OWNER, SCRIPTS, _TOOLS, _diff, _load, _run, build_tiff,
    needs_tools)

LONG = "long folder name " * 4          # ~70 characters more in every path


def _dec():
    return _load("jxl_tiff_decoder")


def _c():
    return _dec()._common


# ----------------------------------------------------------------- the cases
def _cases(folder):
    folder.mkdir(parents=True, exist_ok=True)
    # B-4a, B-4b, B-2b: three pages, each with tags of its own -- page 1 and
    # page 2 an ImageDescription, a PageName and an ExifIFD of their own;
    # a resolution that is no simple fraction; a program whose name holds
    # "tifffile" and a caption that starts like tifffile's JSON (B-4b).
    build_tiff(folder / "pages3.tif", [
        dict(ifd={271: A("TestCam"), 272: A("Model X"),
                  305: A("FilmLab 3.1 (tifffile 2024.8)"),
                  270: A('{"shape": "my caption, not tifffile\'s"}'),
                  282: R((2540001, 1000)), 283: R((2540001, 1000)), 296: S(2),
                  318: R((3127, 10000), (3290, 10000)), 315: A("Ana \u677e\u7530")},
             exif={33434: R((1, 250)), 36867: A("2025:02:28 10:11:12"),
                   42036: A("lens one")},
             gps={1: A("N"), 2: R((35, 1), (20, 1), (1234, 100))}),
        dict(subfiletype=1, w=32, h=24, ifd={270: A("page one"), 285: A("p1"),
                                             282: R((72, 1)), 283: R((72, 1)), 296: S(2)},
             exif={36867: A("2025:03:01 01:01:01")}),
        dict(ifd={270: A("page two"), 285: A("p2"), 282: R((1181, 10)),
                  283: R((1181, 10)), 296: S(3), 318: R((3127, 10000), (3290, 10000))},
             exif={36867: A("2025:03:02 02:02:02"), 33434: R((10, 2500))}),
    ])
    # U-23 (B-3b): a page with no resolution comes back without one.
    build_tiff(folder / "nores.tif", [dict(ifd={271: A("NoRes")},
                                          exif={36867: A("2025:01:01 00:00:00")})])
    # U-24 (B-5): SampleFormat 4 (void) comes back.
    build_tiff(folder / "sfvoid.tif", [dict(ifd={339: S(4, 4, 4), 271: A("Void")})])
    # D-6: page 1 has no ExifIFD and no GPS IFD of its own (its JXL carries
    # page 0's, jxlphoto-exif:inherited): it comes back without them.
    build_tiff(folder / "inherit.tif", [
        dict(ifd={271: A("Inh")}, exif={36867: A("2025:04:04 04:04:04")},
             gps={1: A("S")}),
        dict(ifd={270: A("second page")}),
    ])
    # B-3a: no ExifVersion, ComponentsConfiguration nor ColorSpace in the
    # ExifIFD: none comes back.
    build_tiff(folder / "nomandatory.tif", [dict(ifd={271: A("Bare")},
                                                 exif={33437: R((28, 10))})])
    return sorted(folder.glob("*.tif"))


@pytest.fixture(scope="module")
def cyc(tmp_path_factory):
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs cjxl, djxl, exiftool")
    root = tmp_path_factory.mktemp("r119") / HOSTILE / LONG.strip()
    syn = root / "syn"
    files = _cases(syn)
    # Lossless for every case (a TIFF with no camera EXIF is taken for a
    # film scan otherwise: its own distance).
    rc, log = _run(root, "jxl_tiff_encoder.py", syn, root / "masters", "--mode", "0",
                   "--workers", "2", "--distance", "0", "--scan-distance", "same")
    assert rc == 0, log
    rc2, log2 = _run(root, "jxl_tiff_decoder.py", root / "masters", root / "back",
                     "--mode", "0", "--workers", "2", "--no-preview")
    return {"root": root, "files": files, "encode": (rc, log), "decode": (rc2, log2)}


def _pages(path):
    return len(_c()._raw_tiff(path).pages)


def _ifd0(path, page=0):
    bo, dirs = _c()._exif_dirs(str(path), page)
    return bo, dirs


# ----------------------------------------------------------------- the cycle
@needs_tools
def test_the_cycle_gives_back_every_page_s_metadata(cyc):
    """The round's acceptance: original against decoded, page by page,
    nothing differs (EXIF raw, XMP, IPTC, ICC, private tags). And the TIFF
    the patch made is byte-valid: every IFD and value at an even offset,
    every strip inside the file, the pixels the original's."""
    import tifffile
    c = _c()
    assert cyc["decode"][0] == 0, cyc["decode"][1]
    found = {}
    for f in cyc["files"]:
        back = cyc["root"] / "back" / f.name
        assert back.is_file(), (f.name, cyc["decode"][1])
        assert _pages(back) == _pages(f)
        raw = c._raw_tiff(back)
        for page in raw.pages:
            assert page.offset % 2 == 0
            for code, t in page.tags.items():
                assert t.size <= 4 or t.offset % 2 == 0, (f.name, code)
            offs = c._raw_ints(page, 273, raw.byteorder) or c._raw_ints(page, 324, raw.byteorder)
            cnts = c._raw_ints(page, 279, raw.byteorder) or c._raw_ints(page, 325, raw.byteorder)
            assert all(o + n <= raw.file_size for o, n in zip(offs, cnts))
        with tifffile.TiffFile(str(f)) as ta, tifffile.TiffFile(str(back)) as tb:
            for pa, pb in zip(ta.pages, tb.pages):
                assert np.array_equal(pa.asarray(), pb.asarray()), f.name
        for p in range(_pages(f)):
            d = _diff(f, back, "tiff->tiff", p, p, mod=_dec())
            if d:
                found[(f.name, p)] = d
    assert not found, found


@needs_tools
def test_B_4a_later_pages_keep_their_own_tags_and_page_0_takes_none_of_theirs(cyc):
    back = cyc["root"] / "back" / "pages3.tif"
    bo, d1 = _ifd0(back, 1)
    assert bytes(d1["IFD0"][270].value).rstrip(b"\0") == b"page one"
    assert bytes(d1["IFD0"][285].value).rstrip(b"\0") == b"p1"
    assert bytes(d1["ExifIFD"][36867].value).rstrip(b"\0") == b"2025:03:01 01:01:01"
    _bo, d2 = _ifd0(back, 2)
    assert bytes(d2["IFD0"][270].value).rstrip(b"\0") == b"page two"
    assert bytes(d2["ExifIFD"][36867].value).rstrip(b"\0") == b"2025:03:02 02:02:02"
    _bo, d0 = _ifd0(back, 0)
    assert bytes(d0["ExifIFD"][36867].value).rstrip(b"\0") == b"2025:02:28 10:11:12"


@needs_tools
def test_B_2b_rationals_keep_their_numerator_and_denominator_on_every_page(cyc):
    back = cyc["root"] / "back" / "pages3.tif"
    for page, (num, den) in ((0, (2540001, 1000)), (1, (72, 1)), (2, (1181, 10))):
        bo, d = _ifd0(back, page)
        for code in (282, 283):
            t = d["IFD0"][code]
            assert t.type == 5 and struct.unpack(bo + "II", t.value) == (num, den), (page, code)
    bo, d = _ifd0(back, 2)
    assert struct.unpack(bo + "4I", d["IFD0"][318].value) == (3127, 10000, 3290, 10000)
    assert struct.unpack(bo + "II", d["ExifIFD"][33434].value) == (10, 2500)


@needs_tools
def test_B_4b_software_and_description_come_back_as_they_were(cyc):
    back = cyc["root"] / "back" / "pages3.tif"
    _bo, d = _ifd0(back, 0)
    assert bytes(d["IFD0"][305].value).rstrip(b"\0") == b"FilmLab 3.1 (tifffile 2024.8)"
    assert bytes(d["IFD0"][270].value).rstrip(b"\0").startswith(b'{"shape"')


@needs_tools
def test_U_23_a_page_without_resolution_comes_back_without(cyc):
    _bo, d = _ifd0(cyc["root"] / "back" / "nores.tif", 0)
    assert not {282, 283, 296} & set(d["IFD0"]), sorted(d["IFD0"])


@needs_tools
def test_U_24_sample_format_void_comes_back(cyc):
    bo, d = _ifd0(cyc["root"] / "back" / "sfvoid.tif", 0)
    t = d["IFD0"].get(339)
    assert t is not None and struct.unpack(bo + "3H", t.value) == (4, 4, 4)
    # Its master carries it in the EXIF block.
    mbo, md = _c()._exif_dirs(str(cyc["root"] / "masters" / "sfvoid.jxl"), 0)
    assert struct.unpack(mbo + "3H", md["IFD0"][339].value) == (4, 4, 4)


@needs_tools
def test_B_3a_no_mandatory_tag_is_invented(cyc):
    _bo, d = _ifd0(cyc["root"] / "back" / "nomandatory.tif", 0)
    assert not {36864, 37121, 40961} & set(d["ExifIFD"]), sorted(d["ExifIFD"])
    assert not {282, 283, 296, 531} & set(d["IFD0"]), sorted(d["IFD0"])


@needs_tools
def test_an_inherited_exif_is_not_written_on_the_later_page(cyc):
    back = cyc["root"] / "back" / "inherit.tif"
    raw = _c()._raw_tiff(back)
    assert 34665 in raw.pages[0].tags and 34853 in raw.pages[0].tags
    assert 34665 not in raw.pages[1].tags and 34853 not in raw.pages[1].tags
    # The verifier knows it: the page's JXL against the page, nothing lost.
    j1 = next((cyc["root"] / "masters").glob("inherit_page1*.jxl"))
    d = _diff(j1, back, "jxl->tiff", 0, 1, mod=_dec())
    assert not [x for x in d if x[0] in ("ExifIFD", "GPS", "Interop", "IFD0")], d


@needs_tools
def test_the_verifier_counts_nothing_on_jxl_to_tiff_for_the_exif(cyc):
    """The decoder's own report line: no EXIF difference on any page."""
    log = cyc["decode"][1]
    c = _c()
    for f in cyc["files"]:
        back = cyc["root"] / "back" / f.name
        masters = sorted((cyc["root"] / "masters").glob(f.stem + "*.jxl"))
        for i, j in enumerate(masters):
            d = c._metadata_diff(_dec()._G, str(j), str(back), "jxl->tiff", 0, i)
            assert not [x for x in d if x[0] in ("IFD0", "ExifIFD", "GPS", "Interop",
                                                 "MakerNotes", "EXIF")], (j.name, d)
    assert "metadata check:" in log


# ----------------------------------------------------------------- the patcher
def _tifffile_tiff(path, pages=2, byteorder="<", tile=None):
    import tifffile
    with tifffile.TiffWriter(str(path), byteorder=byteorder) as w:
        for i in range(pages):
            a = (np.arange(48 * 64 * 3, dtype=np.uint16).reshape(48, 64, 3) * (i + 3)) % 65535
            w.write(a.astype(np.uint16), photometric="rgb", metadata=None, software="",
                    tile=tile, compression="zlib")
    return path


def _arrays(path):
    import tifffile
    with tifffile.TiffFile(str(path)) as t:
        return [p.asarray() for p in t.pages]


@pytest.fixture
def hostile(tmp_path):
    d = tmp_path / HOSTILE / LONG.strip()
    d.mkdir(parents=True)
    return d


@pytest.mark.parametrize("bo", ["<", ">"])
@pytest.mark.parametrize("tile", [None, (16, 16)])
def test_patch_a_later_page_keeps_every_other_page_and_value(hostile, bo, tile):
    c = _c()
    f = _tifffile_tiff(hostile / "a.tif", pages=3, byteorder=bo, tile=tile)
    before = c._raw_tiff(f)
    pix = _arrays(f)
    sw = b"my program\0"
    c._tiff_patch_page(f, 1, {305: (2, len(sw), sw), 274: (3, 1, struct.pack(bo + "H", 6)),
                              282: (5, 1, struct.pack(bo + "II", 3001, 10))},
                       remove={283, 296},
                       subdirs={"ExifIFD": {36867: (2, 20, b"2025:01:02 03:04:05\0")},
                                "GPS": {1: (2, 2, b"N\0")},
                                "Interop": {1: (2, 4, b"R98\0")}})
    after = c._raw_tiff(f)
    assert len(after.pages) == 3 and after.byteorder == bo
    # Page 0 and page 2 untouched; page 0 now points at page 1's new IFD,
    # which points at page 2 as before.
    assert after.pages[0].offset == before.pages[0].offset
    assert after.pages[0].next_offset == after.pages[1].offset != before.pages[1].offset
    assert after.pages[1].next_offset == before.pages[2].offset == after.pages[2].offset
    for i in (0, 2):
        assert after.pages[i].tags == before.pages[i].tags
    p1 = after.pages[1].tags
    for code in (273, 324, 279, 325, 256, 257, 258, 259, 262, 277):
        if code in before.pages[1].tags:
            a, b = p1[code], before.pages[1].tags[code]
            # The same value; one out of line stays where it was.
            assert (a.type, a.count, a.value) == (b.type, b.count, b.value), code
            assert a.size <= 4 or a.offset == b.offset, code
    assert bytes(p1[305].value) == sw and 283 not in p1 and 296 not in p1
    assert struct.unpack(bo + "II", p1[282].value) == (3001, 10)
    _bo, d = c._exif_dirs(str(f), 1)
    assert bytes(d["ExifIFD"][36867].value) == b"2025:01:02 03:04:05\0"
    assert bytes(d["GPS"][1].value) == b"N\0" and bytes(d["Interop"][1].value) == b"R98\0"
    assert all(np.array_equal(a, b) for a, b in zip(pix, _arrays(f)))
    _jhove(f)


def test_patch_page_0_and_values_given_in_the_other_byte_order(hostile):
    c = _c()
    f = _tifffile_tiff(hostile / "b.tif", pages=1, byteorder=">")
    c._tiff_patch_page(f, 0, {282: (5, 1, struct.pack("<II", 300, 1)),
                              318: (5, 2, struct.pack("<4I", 3127, 10000, 3290, 10000))},
                       src_bo="<")
    raw = c._raw_tiff(f)
    assert struct.unpack(">II", raw.pages[0].tags[282].value) == (300, 1)
    assert struct.unpack(">4I", raw.pages[0].tags[318].value) == (3127, 10000, 3290, 10000)


def _ifd_maker_note(base, bo="<"):
    """A maker note that is an IFD at its start with a value out of line,
    its offset counted from the TIFF header (the note sits at `base`)."""
    payload = b"HELLO MAKER NOTE"
    ifd = struct.pack(bo + "H", 2)
    ifd += struct.pack(bo + "HHI", 1, 3, 1) + struct.pack(bo + "HH", 7, 0)
    ifd += struct.pack(bo + "HHI", 2, 2, len(payload)) + struct.pack(bo + "I", 0)
    ifd += struct.pack(bo + "I", 0)
    at = len(ifd)
    note = bytearray(ifd + payload)
    struct.pack_into(bo + "I", note, 2 + 12 + 8, base + at)
    return bytes(note), at


def test_patch_a_maker_note_moves_with_its_offsets(hostile):
    c = _c()
    f = _tifffile_tiff(hostile / "mn.tif", pages=2)
    note, inner = _ifd_maker_note(5000)
    c._tiff_patch_page(f, 1, subdirs={"ExifIFD": {36867: (2, 20, b"2025:01:02 03:04:05\0")}},
                       maker_note=(7, len(note), note, 5000))
    _bo, d = c._exif_dirs(str(f), 1)
    t = d["ExifIFD"][37500]
    got = bytes(t.value)
    # Its value field now points inside the note where it sits now.
    assert struct.unpack("<I", got[2 + 12 + 8:2 + 12 + 12])[0] == t.offset + inner
    assert got[inner:] == b"HELLO MAKER NOTE"
    old = c._RawTag(7, len(note), note, 5000, len(note))
    assert c._maker_note_relocated(old, t)


def test_a_maker_note_whose_offsets_cannot_follow_is_refused(hostile):
    c = _c()
    f = _tifffile_tiff(hostile / "mn2.tif", pages=1)
    note, inner = _ifd_maker_note(5000)
    bad = bytearray(note)
    struct.pack_into("<I", bad, 2 + 12 + 8, 99999)        # points outside the note
    data = f.read_bytes()
    with pytest.raises(c._RawTiffError):
        c._tiff_patch_page(f, 0, subdirs={"ExifIFD": {}},
                           maker_note=(7, len(bad), bytes(bad), 5000))
    assert f.read_bytes() == data
    assert c._maker_note_moved(bytes(bad), "<", 5000, 6000) is None


def test_a_failed_read_back_puts_the_file_back_as_it_was(hostile, monkeypatch):
    c = _c()
    f = _tifffile_tiff(hostile / "c.tif", pages=2)
    data = f.read_bytes()

    def broken(*a, **k):
        raise c._RawTiffError("planted")
    monkeypatch.setattr(c, "_verify_patched", broken)
    with pytest.raises(c._RawTiffError, match="planted"):
        c._tiff_patch_page(f, 1, {305: (2, 3, b"ab\0")})
    assert f.read_bytes() == data


def test_a_file_that_would_pass_the_offset_limit_is_refused_untouched(hostile, monkeypatch):
    c = _c()
    f = _tifffile_tiff(hostile / "d.tif", pages=1)
    data = f.read_bytes()
    monkeypatch.setattr(c, "_PATCH_SIZE_LIMIT", len(data) + 16)
    with pytest.raises(c._RawTiffError, match="beyond"):
        c._tiff_patch_page(f, 0, {305: (2, 40, b"x" * 39 + b"\0")})
    assert f.read_bytes() == data


def test_a_bigtiff_a_pointer_and_a_64_bit_type_are_refused(hostile):
    import tifffile
    c = _c()
    big = hostile / "big.tif"
    tifffile.imwrite(str(big), np.zeros((8, 8), np.uint8), bigtiff=True)
    with pytest.raises(c._RawTiffError, match="BigTIFF"):
        c._tiff_patch_page(big, 0, {305: (2, 2, b"a\0")})
    f = _tifffile_tiff(hostile / "e.tif", pages=1)
    data = f.read_bytes()
    for tags in ({34665: (4, 1, b"\0\0\0\0")}, {700: (16, 1, b"\0" * 8)}):
        with pytest.raises(c._RawTiffError):
            c._tiff_patch_page(f, 0, tags)
    assert f.read_bytes() == data


def test_the_decoder_s_patch_failure_is_the_file_s_error(tmp_path, monkeypatch):
    """A patch that fails: the metadata copy failed, no TIFF, the JXL kept
    (in-process run of the decoder on a real master)."""
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs cjxl, djxl, exiftool")
    root = tmp_path / HOSTILE
    syn = root / "syn"
    syn.mkdir(parents=True)
    build_tiff(syn / "one.tif", [dict(ifd={271: A("Cam")}, exif={36867: A("2025:01:01 00:00:00")})])
    rc, log = _run(root, "jxl_tiff_encoder.py", syn, root / "m", "--mode", "0", "--workers", "1")
    assert rc == 0, log
    dec = _dec()

    def refuse(*a, **k):
        raise dec._common._RawTiffError("planted patch failure")
    monkeypatch.setattr(dec._common, "_tiff_patch_page", refuse)
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(root / "logs"))
    monkeypatch.setattr(sys, "argv", ["jxl_tiff_decoder.py", str(root / "m"), str(root / "b"),
                                      "--mode", "0", "--workers", "1", "--no-preview"])
    try:
        dec.main()
    except SystemExit:
        pass
    assert not (root / "b" / "one.tif").exists()
    assert (root / "m" / "one.jxl").is_file()


def _jhove(path):
    """JHOVE's TIFF module, when JXLPHOTO_JHOVE names its launcher."""
    jhove = os.environ.get("JXLPHOTO_JHOVE")
    if not jhove:
        return
    r = subprocess.run([jhove, "-m", "TIFF-hul", "-h", "text", str(path)],
                       capture_output=True, text=True, timeout=300)
    assert "Well-Formed and valid" in r.stdout or "Well-Formed" in r.stdout, r.stdout


# ----------------------------------------------------------------- real files
REAL = [Path(p) for p in (os.environ.get("JXLPHOTO_R119_REAL") or "").split(os.pathsep) if p]
REAL += [OWNER / "silverfast_xmp" / "provia_slide.tif", OWNER / "TIFF_camera_thumb"]
# What a TIFF -> JXL -> TIFF cycle does not carry on purpose, each said per
# file by the encoder ("Not carried", the TIFF kept by a delete): Photoshop
# image resources over 4 KB (round 116, D-9) and Windows Photos' padding.
_NOT_CARRIED = {("Photoshop", "34377", "lost"), ("tifftag", "59932", "lost")}


@needs_tools
@pytest.mark.skipif(not all(p.exists() for p in REAL[-2:]), reason="the owner's fixtures")
def test_real_files_come_back_whole(tmp_path):
    """The owner's real files (a 3-page SilverFast scan, camera TIFFs with a
    thumbnail page and a maker note; JXLPHOTO_R119_REAL adds folders): every
    page with a JXL comes back with nothing lost or added but what the
    encoder says it does not carry; #548/#549 (provia_slide's three pages)."""
    root = tmp_path / HOSTILE / LONG.strip()
    syn = root / "in"
    syn.mkdir(parents=True)
    for s in REAL:
        for f in ([s] if s.is_file() else sorted({x for x in s.iterdir()
                                                  if x.suffix.lower() in (".tif", ".tiff")})):
            shutil.copyfile(f, syn / f.name)
    rc, log = _run(root, "jxl_tiff_encoder.py", syn, root / "m", "--mode", "0", "--workers", "4",
                   timeout=1800)
    assert rc == 0, log
    rc, log = _run(root, "jxl_tiff_decoder.py", root / "m", root / "b", "--mode", "0",
                   "--workers", "4", "--no-preview", timeout=1800)
    assert rc == 0, log
    found = {}
    for f in sorted(syn.iterdir()):
        back = root / "b" / (f.stem + ".tif")
        assert back.is_file(), f.name
        assert _pages(back) == _pages(f), f.name
        for p in range(_pages(f)):
            d = [x for x in _diff(f, back, "tiff->tiff", p, p, mod=_dec())
                 if x[:3] not in _NOT_CARRIED]
            if d:
                found[(f.name, p)] = d
    assert not found, found


# ----------------------------------------------------------------- the verifier's new rules
# Each allowance this round adds to _metadata_diff, and the SAME key still
# reported when it changes for another reason (AGENTS.md: never an entry
# that only makes a count go to zero).
def _headline_xmp(text):
    return ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
            '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
            'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description rdf:about="" '
            'xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/" '
            f'photoshop:Headline="{text}"/></rdf:RDF></x:xmpmeta>'
            '<?xpacket end="w"?>').encode("utf-8")


@needs_tools
def test_the_iptc_fill_s_twin_in_a_decoded_tiff_is_no_difference_but_another_value_is(hostile):
    from test_crossfix_r117_metadata_verifier import _iim
    iptc = (7, 0, _iim((1, 90, b"\x1b%G"), (2, 0, b"\x00\x04"), (2, 105, b"sakura")))
    iptc = (7, len(iptc[2]), iptc[2])
    src = build_tiff(hostile / "src.tif", [dict(ifd={271: A("Cam"), 33723: iptc})])
    x1, x2 = _headline_xmp("sakura"), _headline_xmp("another headline")
    same = build_tiff(hostile / "same.tif", [dict(ifd={
        271: A("Cam"), 33723: iptc, 700: (1, len(x1), x1)})])
    other = build_tiff(hostile / "other.tif", [dict(ifd={
        271: A("Cam"), 33723: iptc, 700: (1, len(x2), x2)})])
    assert _diff(src, same, "tiff->tiff", mod=_dec()) == []
    d = _diff(src, other, "tiff->tiff", mod=_dec())
    assert ("XMP-photoshop", "XMP-photoshop:Headline", "added") in {x[:3] for x in d}, d
    # The other routes between two TIFFs are not widened.
    assert _c()._MAY_CHANGE["tiff->tiff"] == {}


@needs_tools
def test_an_inherited_exif_that_is_not_page_0_s_is_still_lost(cyc, tmp_path):
    back = tmp_path / "inherit.tif"
    shutil.copyfile(cyc["root"] / "back" / "inherit.tif", back)
    c = _c()
    bo, d0 = c._exif_dirs(str(back), 0)
    sub = {n: {k: (t.type, t.count, bytes(t.value)) for k, t in d0[n].items()
               if k != 40965} for n in ("ExifIFD", "GPS", "Interop")}
    sub["ExifIFD"][36867] = (2, 20, b"1999:09:09 09:09:09\0")
    c._tiff_patch_page(back, 0, subdirs=sub)
    j1 = next((cyc["root"] / "masters").glob("inherit_page1*.jxl"))
    d = _diff(j1, back, "jxl->tiff", 0, 1, mod=_dec())
    assert ("ExifIFD", "36867", "lost") in {x[:3] for x in d}, d
    assert ("GPS", "1", "lost") not in {x[:3] for x in d}, d      # still page 0's


@needs_tools
def test_a_sample_format_kept_is_compared_and_one_of_1_is_not(cyc, tmp_path):
    c = _c()
    src = cyc["root"] / "syn" / "sfvoid.tif"
    gone = tmp_path / "gone.tif"
    shutil.copyfile(cyc["root"] / "back" / "sfvoid.tif", gone)
    c._tiff_patch_page(gone, 0, remove={339})
    d = _diff(src, gone, "tiff->tiff", mod=_dec())
    assert ("IFD0", "339", "lost") in {x[:3] for x in d}, d
    one = tmp_path / "one.tif"
    shutil.copyfile(gone, one)
    c._tiff_patch_page(one, 0, {339: (3, 3, struct.pack(c._raw_tiff(one).byteorder + "3H",
                                                         1, 1, 1))})
    nores = cyc["root"] / "back" / "nores.tif"
    assert not [x for x in _diff(one, gone, "tiff->tiff", mod=_dec()) if x[1] == "339"]
    assert _diff(nores, nores, "tiff->tiff", mod=_dec()) == []
