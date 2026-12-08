"""Round 116 (U-08, U-09, U-10, the delete part of U-16/U-17; the owner's
decisions D-3, D-4 and D-9; M-1 and M-5 of the round 114 review): what a
conversion does not carry is said per file and keeps the source.

- A lossy JPEG -> JXL (a pixel re-encode) carries the picture, the EXIF, the
  XMP, the profile and the IPTC; any other header segment (a comment, FLIR or
  JUMBF data, a phone's private APPn, Photoshop resources other than IPTC) is
  named per file and the JPEG is never deleted. ONE table decides
  (_JPEG_SEGMENT_POLICY); a segment it does not know is left out.
- An MPF index explains the data after the picture only when every image it
  lists after the first is a preview ("Large Thumbnail"); images appended
  without an index are previews only when smaller than the picture and no
  XMP container announces them.
- A PNG -> JXL carries the pixels, the colour, the EXIF and the XMP; any other
  chunk (pHYs, tIME, a text chunk) keeps the PNG (_PNG_CHUNK_POLICY).
- The encoder says per file, with or without a delete, what a TIFF holds that
  its JXL does not (layers, an oversized Photoshop block, DNG private data),
  and a read that fails holds the TIFF.
- A lossy JXL that keeps its source's ICC profile as a blob is compared after
  its decode is converted to that profile (littleCMS), instead of being kept
  on every run.

Synthetic files in a hostile folder (Japanese, [ ], a space, %), REAL cjxl,
djxl and exiftool; the owner's real files when present.
"""
import importlib.util
import io
import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)

HOSTILE = "\u5199\u771f [\u4e00\u6642] 100%off %d (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
OWNER = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")

XMP_HEAD = b"http://ns.adobe.com/xap/1.0/\x00"
SMALL_XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
             b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
             b'rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"/></rdf:RDF>'
             b'</x:xmpmeta>')
CONTAINER_XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
                 b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
                 b'rdf:about="" xmlns:Container="http://ns.google.com/photos/1.0/container/">'
                 b'<Container:Directory/></rdf:Description></rdf:RDF></x:xmpmeta>')


# ----------------------------------------------------------------- modules
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r116_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def _tr():
    return _load("jxl_jpeg_transcoder")


def _enc():
    return _load("jxl_tiff_encoder")


# ----------------------------------------------------------------- builders
def _picture(seed=1, h=120, w=160):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.stack([(xx * 1.5) % 255, (yy * 2) % 255, (xx + yy) % 255], -1)
    return np.clip(img + rng.integers(0, 12, img.shape), 0, 255).astype(np.uint8)


def _jpeg_bytes(seed=1, w=160, h=120, icc=None):
    buf = io.BytesIO()
    kw = {"icc_profile": icc} if icc else {}
    Image.fromarray(_picture(seed, h, w)).save(buf, "JPEG", quality=92, **kw)
    return buf.getvalue()


def _seg(marker, payload):
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def _with_segments(jpeg: bytes, segments) -> bytes:
    """`jpeg` with the (marker, payload) segments put right after its JFIF
    APP0 (cjxl 0.13's JPEG reader refuses a file whose APP0 is not first)."""
    at = 2
    if jpeg[2:4] == b"\xff\xe0":
        at = 4 + struct.unpack(">H", jpeg[4:6])[0]
    return jpeg[:at] + b"".join(_seg(m, p) for m, p in segments) + jpeg[at:]


def _irb(*records):
    out = b""
    for rid, data in records:
        out += b"8BIM" + struct.pack(">H", rid) + b"\x00\x00" + struct.pack(">I", len(data))
        out += data + (b"\x00" if len(data) % 2 else b"")
    return b"Photoshop 3.0\x00" + out


IPTC_RECORD = b"\x1c\x02\x00\x00\x02\x00\x04\x1c\x02\x78\x00\x05hello"


def _mpf(types_sizes_offsets, number=None, bo="<"):
    """An APP2 MPF payload listing (type, size, offset) entries."""
    entries = b"".join(struct.pack(bo + "IIIHH", t, s, o, 0, 0)
                       for t, s, o in types_sizes_offsets)
    n = len(types_sizes_offsets) if number is None else number
    ifd = (struct.pack(bo + "H", 3)
           + struct.pack(bo + "HHI4s", 0xB000, 7, 4, b"0100")
           + struct.pack(bo + "HHII", 0xB001, 4, 1, n)
           + struct.pack(bo + "HHII", 0xB002, 7, len(entries), 8 + 2 + 3 * 12 + 4)
           + struct.pack(bo + "I", 0))
    head = b"II*\x00" if bo == "<" else b"MM\x00*"
    return b"MPF\x00" + head + struct.pack(bo + "I", 8) + ifd + entries


def _mpo(path, second_type, extra_tail=b"", second_size=(40, 30), number=None):
    """A JPEG followed by a second JPEG its MPF index lists as `second_type`,
    with real offsets; `extra_tail` appended after the second image."""
    first = _jpeg_bytes(1)
    second = _jpeg_bytes(2, *second_size)
    size = len(_seg(0xE2, _mpf([(0, 0, 0), (0, 0, 0)])))
    off = len(first) + size - (2 + 8)
    app2 = _seg(0xE2, _mpf([(0x030000, len(first) + size, 0),
                            (second_type, len(second), off)], number=number))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(first[:2] + app2 + first[2:] + second + extra_tail)
    return path


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def _png(extra_chunks=(), h=40, w=50, seed=3):
    """An 8-bit RGB PNG with `extra_chunks` ((type, data)) after IHDR."""
    img = _picture(seed, h, w)
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr)
            + b"".join(_png_chunk(k, d) for k, d in extra_chunks)
            + _png_chunk(b"IDAT", zlib.compress(raw)) + _png_chunk(b"IEND", b""))


def _folder(tmp_path, name="shoot"):
    d = tmp_path / HOSTILE / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _run(tmp_path, script, *args, timeout=600):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
           "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_NO_UPDATE_CHECK": "1", "APPDATA": str(tmp_path / "appdata")}
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env,
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


DELETE = ("--delete-source", "--delete-confirm-off")


def _lossy(tmp_path, folder, *extra):
    return _run(tmp_path, "jxl_jpeg_transcoder.py", folder, "--mode", "1", "--force-convert",
                "--from-jpeg", "--distance", "1", *extra)


def _png_convert(tmp_path, folder, *extra):
    return _run(tmp_path, "jxl_jpeg_transcoder.py", folder, "--mode", "1", "--force-convert",
                "--distance", "1", *extra)


def _flat(text):
    return " ".join(text.split())


# ======================================================= the policy tables
# One case per entry of each table: (marker, payload) -> the class expected.
JPEG_CASES = {
    (0xE0, b"JFIF\x00"): ((0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"), "structure"),
    (0xE0, b"JFXX\x00"): ((0xE0, b"JFXX\x00\x10" + b"\x00" * 30), "preview"),
    (0xE1, b"Exif\x00\x00"): ((0xE1, b"Exif\x00\x00II*\x00\x08\x00\x00\x00\x00\x00\x00\x00\x00\x00"),
                              "carried"),
    (0xE1, XMP_HEAD): ((0xE1, XMP_HEAD + SMALL_XMP), "carried"),
    (0xE1, b"http://ns.adobe.com/xmp/extension/\x00"):
        ((0xE1, b"http://ns.adobe.com/xmp/extension/\x00" + b"0" * 32 + b"\x00" * 8 + b"<x/>"),
         "carried"),
    (0xE1, b"FLIR\x00"): ((0xE1, b"FLIR\x00\x01\x01\x00" + b"\x00" * 64), "left_out"),
    (0xE2, b"ICC_PROFILE\x00"): ((0xE2, b"ICC_PROFILE\x00\x01\x01" + b"\x00" * 128), "carried"),
    (0xE2, b"MPF\x00"): ((0xE2, _mpf([(0x030000, 100, 0), (0x010001, 50, 100)])), "mpf"),
    (0xE2, b"FPXR\x00"): ((0xE2, b"FPXR\x00\x00\x01" + b"\x00" * 20), "left_out"),
    (0xE2, b"urn:iso:std:iso:ts:21496:-1"):
        ((0xE2, b"urn:iso:std:iso:ts:21496:-1\x00\x00\x00\x00\x00"), "left_out"),
    (0xE6, b"GoPro"): ((0xE6, b"GoPro\x00" + b"\x01" * 40), "left_out"),
    (0xEB, b"JP"): ((0xEB, b"JP\x00\x01\x00\x00\x00\x01" + b"jumb" * 10), "left_out"),
    (0xEC, b"Ducky"): ((0xEC, b"Ducky\x00\x01\x00\x04\x00\x00\x00\x50\x00\x00"), "ignored"),
    (0xED, b"Photoshop 3.0\x00"): ((0xED, _irb((0x0404, IPTC_RECORD))), "irb"),
    (0xEE, b"Adobe"): ((0xEE, b"Adobe\x00\x64\x00\x00\x00\x00\x01"), "structure"),
}
PNG_CASES = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"acTL", b"fcTL", b"fdAT", b"iDOT",
             b"iCCP", b"cICP", b"sRGB", b"gAMA", b"cHRM", b"sBIT", b"eXIf",
             b"tEXt", b"zTXt", b"iTXt",
             # Round 123 (U-16, D-4): carried as jxlphoto-pngchunk tokens.
             b"pHYs", b"tIME", b"bKGD"}
PNG_TEXT_CASES = {b"XML:com.adobe.xmp", b"Raw profile type exif", b"Raw profile type APP1",
                  b"Raw profile type xmp"}
IRB_CASES = {0x0404: "carried", 0x0425: "structure", 0x0409: "preview", 0x040C: "preview"}


def test_every_entry_of_the_policy_tables_has_a_test_case():
    tr = _tr()
    jpeg = {(m, sig) for m, sig, _c, _n in tr._JPEG_SEGMENT_POLICY}
    assert jpeg == set(JPEG_CASES), sorted(jpeg ^ set(JPEG_CASES))
    assert set(tr._PNG_CHUNK_POLICY) == PNG_CASES, set(tr._PNG_CHUNK_POLICY) ^ PNG_CASES
    assert set(tr._PNG_TEXT_POLICY) == PNG_TEXT_CASES
    assert set(tr._IRB_POLICY) == set(IRB_CASES)


@pytest.mark.parametrize("key", list(JPEG_CASES), ids=lambda k: f"{k[0]:02X}-{k[1][:12]!r}")
def test_each_jpeg_segment_is_classed_by_the_table(key):
    tr = _tr()
    (marker, payload), want = JPEG_CASES[key]
    cls, _name = tr._jpeg_segment_class(marker, payload)
    assert cls == want


@pytest.mark.parametrize("key", list(JPEG_CASES), ids=lambda k: f"{k[0]:02X}-{k[1][:12]!r}")
def test_each_jpeg_segment_is_named_only_when_left_out(tmp_path, key):
    tr = _tr()
    (marker, payload), want = JPEG_CASES[key]
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(marker, payload)]))
    got = tr._jpeg_left_out(p)
    if want == "left_out":
        assert len(got) == 1 and f"({len(payload):,} bytes)" in got[0], got
    else:
        assert got == [], got


@pytest.mark.parametrize("marker,payload,words", [
    (0xFE, b"File written by Adobe Photoshop", "COM comment (31 bytes)"),
    (0xE3, b"\x00" * 40, "APP3 (40 bytes)"),
    (0xE4, b"XIAOMI_CUSTOMIZE\x00" + b"\x01" * 8, "APP4 'XIAOMI_CUSTOMIZE'"),
    (0xE5, b"\x01" * 12, "APP5"),
    (0xE6, b"SomeVendor\x00", "APP6 'SomeVendor'"),
    (0xE7, b"<SIEMENS THUMBNAIL>", "APP7 '<SIEMENS THUMBNA'"),
    (0xE9, b"ZZZZ\x00made up", "APP9 'ZZZZ'"),
    (0xEF, b"anything", "APP15 'anything'"),
])
def test_a_segment_the_table_does_not_know_is_left_out(tmp_path, marker, payload, words):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(marker, payload)]))
    got = tr._jpeg_left_out(p)
    assert len(got) == 1 and got[0].startswith(words), got


def test_photoshop_resources_iptc_digest_and_thumbnail_are_not_named(tmp_path):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    for rid, cls in IRB_CASES.items():
        p.write_bytes(_with_segments(_jpeg_bytes(), [(0xED, _irb((rid, b"\x01" * 16)))]))
        assert tr._jpeg_left_out(p) == [], (hex(rid), cls)


def test_photoshop_resources_other_than_iptc_are_named(tmp_path):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(0xED, _irb(
        (0x0404, IPTC_RECORD), (0x07D0, b"\x00" * 26), (0x0BB7, b"\x00\x05Path1"),
        (0x03ED, b"\x00" * 16)))]))
    got = tr._jpeg_left_out(p)
    assert got == ["APP13 Photoshop resources other than IPTC (0x07D0, 0x0BB7, 0x03ED)"], got


def test_a_photoshop_block_that_does_not_parse_is_left_out(tmp_path):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(0xED, _irb((0x0404, IPTC_RECORD))
                                                  + b"8BIM\x04\x04\x00")]))
    assert tr._jpeg_left_out(p) == ["APP13 Photoshop block that could not be read whole"]


@pytest.mark.parametrize("name", sorted(PNG_CASES))
def test_each_png_chunk_is_classed_by_the_table(tmp_path, name):
    tr = _tr()
    p = _folder(tmp_path) / "a.png"
    data = {b"tEXt": b"Raw profile type exif\x00x", b"zTXt": b"XML:com.adobe.xmp\x00\x00x",
            b"iTXt": b"XML:com.adobe.xmp\x00\x00\x00\x00\x00<x/>"}.get(name, b"\x00" * 9)
    extra = [] if name in (b"IHDR", b"IDAT", b"IEND") else [(name, data)]
    p.write_bytes(_png(extra))
    assert tr._png_left_out(p) == []


@pytest.mark.parametrize("key", sorted(PNG_TEXT_CASES))
def test_png_text_chunks_ExifTool_reads_as_exif_or_xmp_are_carried(tmp_path, key):
    tr = _tr()
    p = _folder(tmp_path) / "a.png"
    p.write_bytes(_png([(b"tEXt", key + b"\x00data")]))
    assert tr._png_left_out(p) == []


@pytest.mark.parametrize("chunks,words", [
    # Round 123 (U-16, D-4): pHYs, tIME, bKGD and the other text chunks ride
    # as tokens up to 4 KB; past it, or an unknown chunk, is left out.
    ([(b"pHYs", b"\x00\x00\x0b\x13\x00\x00\x0b\x13\x01")], []),
    ([(b"tIME", b"\x07\xea\x0c\x08\x01\x02\x03")], []),
    ([(b"tEXt", b"Comment\x00made with care")], []),
    ([(b"tEXt", b"Raw profile type iptc\x00x")], []),
    ([(b"bKGD", b"\x00\x01\x00\x02\x00\x03")], []),
    ([(b"prVt", b"private")], ["prVt (7 bytes)"]),
    ([(b"tEXt", b"Comment\x00" + b"x" * 5000)],
     ["tEXt 'Comment' (past what the JXL carries) (5,008 bytes)"]),
])
def test_png_chunks_the_jxl_does_not_carry_are_named(tmp_path, chunks, words):
    tr = _tr()
    p = _folder(tmp_path) / "a.png"
    p.write_bytes(_png(chunks))
    assert tr._png_left_out(p) == words


def test_a_png_cut_inside_its_chunks_cannot_be_inventoried(tmp_path):
    tr = _tr()
    p = _folder(tmp_path) / "a.png"
    p.write_bytes(_png([(b"pHYs", b"\x00" * 9)])[:60])
    with pytest.raises(RuntimeError):
        tr._png_left_out(p)
    final = p.with_suffix(".jxl")
    final.write_bytes(b"\xff\x0a")
    assert "could not read the PNG's chunks" in tr._png_chunks_keep_reason(p, final)


# ============================================================ MPF and tails
@pytest.mark.parametrize("t,keep", [
    (0x010001, False), (0x010002, False), (0x020001, True), (0x020002, True),
    (0x020003, True), (0x000000, True), (0x030000, True), (0x123456, True),
])
def test_mpf_only_large_thumbnails_explain_the_tail(tmp_path, t, keep):
    tr = _tr()
    p = _mpo(_folder(tmp_path) / "a.jpg", t)
    why = tr._jpeg_trailer_reason(p)
    assert bool(why) == keep, why
    named = tr._jpeg_left_out(p)
    assert bool(named) == keep, named


@pytest.mark.parametrize("bo", ["<", ">"])
def test_mpf_types_are_read_in_either_byte_order(bo):
    tr = _tr()
    payload = _mpf([(0x030000, 10, 0), (0x020002, 5, 9), (0x010002, 5, 14)], bo=bo)
    assert tr._mpf_image_types(payload) == [0x030000, 0x020002, 0x010002]


@pytest.mark.parametrize("payload", [
    b"MPF\x00II*\x00",                                       # cut short
    _mpf([(0x030000, 10, 0), (0x010001, 5, 9)], number=3),   # count does not match
    _mpf([(0x030000, 10, 0)])[:-8],                          # entry list cut
    b"MPF\x00XX*\x00\x08\x00\x00\x00",                       # no byte order
])
def test_a_malformed_mpf_index_is_content(tmp_path, payload):
    tr = _tr()
    with pytest.raises(ValueError):
        tr._mpf_image_types(payload)
    p = _folder(tmp_path) / "a.jpg"
    first = _jpeg_bytes(1)
    p.write_bytes(_with_segments(first, [(0xE2, payload)]) + _jpeg_bytes(2, 40, 30))
    assert "MPF index that could not be read" in tr._jpeg_trailer_reason(p)


def test_mpf_previews_followed_by_other_data_keep_the_jpeg(tmp_path):
    tr = _tr()
    p = _mpo(_folder(tmp_path) / "a.jpg", 0x010001, extra_tail=b"DEPTHDATA" * 50)
    assert "after the images its MPF index lists" in tr._jpeg_trailer_reason(p)
    q = _mpo(_folder(tmp_path) / "b.jpg", 0x010001, extra_tail=b"\x00" * 64)
    assert tr._jpeg_trailer_reason(q) is None


def test_appended_jpegs_are_previews_only_when_smaller_and_unannounced(tmp_path):
    tr = _tr()
    d = _folder(tmp_path)
    small = d / "small.jpg"
    small.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 40, 30))
    assert tr._jpeg_trailer_reason(small) is None
    two = d / "two.jpg"
    two.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 40, 30) + b"\x00\x00" + _jpeg_bytes(3, 20, 16))
    assert tr._jpeg_trailer_reason(two) is None
    big = d / "big.jpg"
    big.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 320, 240))
    assert "no MPF index explains" in tr._jpeg_trailer_reason(big)
    same = d / "same.jpg"
    same.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 160, 60))
    assert "no MPF index explains" in tr._jpeg_trailer_reason(same)
    told = d / "told.jpg"
    told.write_bytes(_with_segments(_jpeg_bytes(1), [(0xE1, XMP_HEAD + CONTAINER_XMP)])
                     + _jpeg_bytes(2, 40, 30))
    assert "no MPF index explains" in tr._jpeg_trailer_reason(told)
    cut = d / "cut.jpg"
    cut.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 40, 30)[:-40])
    assert "no MPF index explains" in tr._jpeg_trailer_reason(cut)


# ================================================== end to end: the transcoder
@needs_tools
def test_lossy_convert_keeps_jpegs_with_segments_it_does_not_carry(tmp_path):
    """Before: every one of them deleted, without a word. Now: one warning per
    file naming what is left out, and KEEP on the delete; the JPEGs whose
    segments are all carried, structure or previews are deleted as before."""
    d = _folder(tmp_path, "lossy")
    keep = {
        "com (1).jpg": [(0xFE, b"a comment only this file has")],
        "flir [a].jpg": [(0xE1, b"FLIR\x00\x01\x01\x00" + b"\x07" * 300)],
        "jumbf.jpg": [(0xEB, b"JP\x00\x01\x00\x00\x00\x01" + b"jumb" * 40)],
        "app9 zz.jpg": [(0xE9, b"ZZZZ\x00made up data")],
        "paths.jpg": [(0xED, _irb((0x0404, IPTC_RECORD), (0x07D0, b"\x00" * 26)))],
        "ducky com.jpg": [(0xEC, b"Ducky\x00\x01\x00\x04\x00\x00\x00\x50\x00\x00"),
                          (0xFE, b"x")],
    }
    gone = {
        "plain.jpg": [],
        "ducky.jpg": [(0xEC, b"Ducky\x00\x01\x00\x04\x00\x00\x00\x50\x00\x00")],
        "iptc adobe jfxx.jpg": [(0xED, _irb((0x0404, IPTC_RECORD), (0x0425, b"\x01" * 16))),
                                (0xEE, b"Adobe\x00\x64\x00\x00\x00\x00\x01"),
                                (0xE0, b"JFXX\x00\x10" + b"\x00" * 30),
                                (0xE1, XMP_HEAD + SMALL_XMP)],
    }
    for name, segs in {**keep, **gone}.items():
        (d / name).write_bytes(_with_segments(_jpeg_bytes(len(name)), segs))
    rc, out = _lossy(tmp_path, d, *DELETE)
    flat = _flat(out)
    assert rc == 0, out[-4000:]
    for name in keep:
        assert (d / name).exists(), (name, out[-4000:])
        assert f"Not carried | {name} |" in flat, (name, out[-4000:])
        assert f"which this JXL does not -- only the lossless transcode" in flat
        assert (d / "converted_jxl" / name).with_suffix(".jxl").exists()
    assert "Not carried | ducky com.jpg | COM comment (1 bytes)" in flat, out[-4000:]
    assert "Ducky" not in flat, out[-4000:]
    for name in gone:
        assert not (d / name).exists(), (name, out[-4000:])
        assert f"Not carried | {name} |" not in flat
    assert flat.count("Not carried | com (1).jpg |") == 1


@needs_tools
def test_the_warning_is_said_without_a_delete_and_the_second_run_keeps(tmp_path):
    """The line comes with every conversion; a later --delete-skipped run that
    finds the JXL already there keeps the JPEG for the same reason."""
    d = _folder(tmp_path, "skipped")
    jpg = d / "com.jpg"
    jpg.write_bytes(_with_segments(_jpeg_bytes(), [(0xFE, b"kept for its comment")]))
    rc, out = _lossy(tmp_path, d)
    assert rc == 0 and "Not carried | com.jpg | COM comment (20 bytes)" in _flat(out), out
    rc, out = _lossy(tmp_path, d, *DELETE, "--delete-skipped")
    assert rc == 0 and jpg.exists(), out[-4000:]
    assert "KEEP (the JPEG holds COM comment (20 bytes)" in _flat(out), out[-4000:]


@needs_tools
def test_the_lossless_transcode_is_not_judged_by_segments(tmp_path):
    """The jbrd archive keeps every byte: no new KEEP there."""
    d = _folder(tmp_path, "lossless")
    jpg = d / "com.jpg"
    jpg.write_bytes(_with_segments(_jpeg_bytes(), [(0xFE, b"a comment"), (0xE9, b"ZZZZ\x00x")]))
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", d, "--mode", "1", *DELETE)
    assert rc == 0 and not jpg.exists(), out[-4000:]
    assert "Not carried" not in out


@needs_tools
@pytest.mark.parametrize("kind", ["stereo", "malformed", "big preview", "announced"])
def test_lossy_convert_keeps_a_jpeg_whose_tail_is_not_a_preview(tmp_path, kind):
    d = _folder(tmp_path, kind)
    p = d / "DSC_0001 (2).jpg"
    if kind == "stereo":
        _mpo(p, 0x020002)
    elif kind == "malformed":
        _mpo(p, 0x010001, number=5)
    elif kind == "big preview":
        p.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 320, 240))
    else:
        p.write_bytes(_with_segments(_jpeg_bytes(1), [(0xE1, XMP_HEAD + CONTAINER_XMP)])
                      + _jpeg_bytes(2, 40, 30))
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0 and p.exists(), out[-4000:]
    assert "KEEP (the JPEG holds" in _flat(out), out[-4000:]


@needs_tools
def test_lossy_convert_still_deletes_a_camera_mpo_and_small_previews(tmp_path):
    d = _folder(tmp_path, "previews")
    a = _mpo(d / "mpo.jpg", 0x010002)
    b = d / "olympus.jpg"
    b.write_bytes(_jpeg_bytes(1) + _jpeg_bytes(2, 40, 30))
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0 and not a.exists() and not b.exists(), out[-4000:]


@needs_tools
def test_png_convert_keeps_a_png_with_chunks_it_does_not_carry(tmp_path):
    d = _folder(tmp_path, "png")
    kept = d / "phys text.png"
    # Round 123 (U-16): pHYs and a short caption ride as tokens now; a private
    # chunk and a caption past the 4 KB budget do not.
    kept.write_bytes(_png([(b"pHYs", b"\x00\x00\x0b\x13\x00\x00\x0b\x13\x01"),
                           (b"prVt", b"private"),
                           (b"tEXt", b"Comment\x00" + b"x" * 5000)]))
    gone = d / "plain.png"
    gone.write_bytes(_png([(b"sRGB", b"\x00"), (b"gAMA", struct.pack(">I", 45455)),
                           (b"pHYs", b"\x00\x00\x0b\x13\x00\x00\x0b\x13\x01"),
                           (b"tEXt", b"Comment\x00a caption")]))
    rc, out = _png_convert(tmp_path, d, *DELETE)
    flat = _flat(out)
    assert rc == 0, out[-4000:]
    assert kept.exists() and not gone.exists(), out[-4000:]
    _what = "prVt (7 bytes); tEXt 'Comment' (past what the JXL carries) (5,008 bytes)"
    assert f"Not carried | phys text.png | {_what}" in flat, out
    assert f"KEEP (the PNG holds {_what}" in flat, out
    assert "Not carried | plain.png" not in flat


@needs_tools
def test_owner_jpegs(tmp_path):
    """The owner's real files: a Sony Xperia's private APP3-APP5 are kept; a
    Nikon Z8 MPO and a Panasonic MPO (Large Thumbnail previews) are deleted,
    as the owner decided for previews, and so is the Pixel 7a whose APP11
    holds two NUL bytes only (an empty segment, the owner's D-3)."""
    src = OWNER / "JPEG_varied"
    names = {"jumbf_app11_pixel7a__PXL_20240324_094956956.jpg": False,
             "xperia_app3_app4_app5__20251224_094554.JPG": True,
             "nikonz8_mpo3_422_o6___DSC_1606.JPG": False,
             "tz10_mpo_o3__P1000348.JPG": False}
    if not all((src / n).exists() for n in names):
        pytest.skip("owner's fixtures not present")
    d = _folder(tmp_path, "owner")
    for n in names:
        shutil.copyfile(src / n, d / n)
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0, out[-4000:]
    for n, kept in names.items():
        assert (d / n).exists() == kept, (n, out[-4000:])


# ===================================================== M-1: lossy ICC blobs
def _lut_profile(grey=False):
    import imagecodecs
    lut = (np.linspace(0, 1, 256) ** 1.8 * 65535).astype(np.uint16)
    if grey:
        return bytes(imagecodecs.cms_profile("gray", whitepoint=[0.3127, 0.3290],
                                             transferfunction=lut))
    return bytes(imagecodecs.cms_profile("rgb", whitepoint=[0.3127, 0.3290],
                                         primaries=[0.68, 0.32, 0.265, 0.69, 0.15, 0.06],
                                         transferfunction=lut))


def _cjxl(src, dst, *extra):
    subprocess.run(["cjxl", str(src), str(dst), "-d", "1", "--lossless_jpeg=0",
                    "--container=1", *extra], check=True, capture_output=True)


@needs_tools
def test_m1_a_lossy_icc_blob_is_compared_in_its_own_profile(tmp_path):
    tr = _tr()
    tr.setup_logger()
    d = _folder(tmp_path, "blob")
    jpg = d / "blob.jpg"
    jpg.write_bytes(_jpeg_bytes(icc=_lut_profile()))
    jxl = d / "blob.jxl"
    _cjxl(jpg, jxl)
    # The case: djxl reports another profile for its output than the file's.
    r = subprocess.run(["djxl", str(jxl), str(d / "o.png"), f"--icc_out={d / 'o.icc'}",
                        f"--orig_icc_out={d / 'g.icc'}"], capture_output=True)
    assert r.returncode == 0 and (d / "o.icc").read_bytes() != (d / "g.icc").read_bytes()
    assert tr._converted_pixels_keep_reason(jpg, jxl) is None
    # Another picture with the same profile is still not this picture.
    other = d / "other.jpg"
    other.write_bytes(_jpeg_bytes(seed=9, icc=_lut_profile()))
    img = np.asarray(Image.open(other))
    Image.fromarray(255 - img).save(other, "JPEG", quality=92, icc_profile=_lut_profile())
    wrong = d / "wrong.jxl"
    _cjxl(other, wrong)
    why = tr._converted_pixels_keep_reason(jpg, wrong)
    assert why and why.startswith("KEEP (the JXL is not this picture"), why


@needs_tools
def test_m1_a_grey_blob_and_one_with_alpha_are_compared_too(tmp_path):
    tr = _tr()
    tr.setup_logger()
    d = _folder(tmp_path, "blob2")
    grey = d / "grey.jpg"
    buf = io.BytesIO()
    Image.fromarray(_picture()[..., 0]).save(buf, "JPEG", quality=92,
                                             icc_profile=_lut_profile(grey=True))
    grey.write_bytes(buf.getvalue())
    _cjxl(grey, d / "grey.jxl")
    assert tr._converted_pixels_keep_reason(grey, d / "grey.jxl") is None
    rgba = d / "alpha.png"
    px = np.dstack([_picture(), (np.arange(120 * 160).reshape(120, 160) % 200 + 40)
                    .astype(np.uint8)])
    Image.fromarray(px, "RGBA").save(rgba, icc_profile=_lut_profile())
    _cjxl(rgba, d / "alpha.jxl", "--strip_alpha=0") if _strip_alpha_flag() else \
        _cjxl(rgba, d / "alpha.jxl")
    assert tr._converted_pixels_keep_reason(rgba, d / "alpha.jxl") is None


def _strip_alpha_flag():
    r = subprocess.run(["cjxl", "--help", "-v", "-v", "-v", "-v"], capture_output=True,
                       text=True, errors="replace")
    return "strip_alpha" in (r.stdout + r.stderr)


@needs_tools
def test_m1_a_failed_conversion_keeps_the_source(tmp_path, monkeypatch):
    tr = _tr()
    tr.setup_logger()
    d = _folder(tmp_path, "blob3")
    jpg = d / "blob.jpg"
    jpg.write_bytes(_jpeg_bytes(icc=_lut_profile()))
    _cjxl(jpg, d / "blob.jxl")
    import imagecodecs

    def boom(*a, **k):
        raise RuntimeError("no CMS here")
    monkeypatch.setattr(imagecodecs, "cms_transform", boom)
    why = tr._converted_pixels_keep_reason(jpg, d / "blob.jxl")
    assert why and why.startswith("KEEP (the picture could not be compared"), why
    assert "could not be converted to that profile" in why and "no CMS here" in why


@needs_tools
def test_m1_end_to_end_a_blob_jpeg_is_deleted_after_its_comparison(tmp_path):
    """Before: KEEP (could not be compared) on every run. Now deleted."""
    d = _folder(tmp_path, "blob run")
    jpg = d / "DSC_0001 (2).jpg"
    jpg.write_bytes(_jpeg_bytes(icc=_lut_profile()))
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0 and not jpg.exists(), out[-4000:]


@needs_tools
def test_m1_the_owners_blob_files(tmp_path):
    tr = _tr()
    tr.setup_logger()
    names = [("JPEG_varied", "camera_rgb_profile__IMG_0556.jpg"),
             ("JPEG_varied", "display_profile_iphone4s__IMG_0251.JPG"),
             ("PNG_varied", "rgba8_iccp_xmp_mac_screenshot__Screen Shot 2014-11-03 at 00.18.40.png")]
    if not all((OWNER / a / b).exists() for a, b in names):
        pytest.skip("owner's fixtures not present")
    d = _folder(tmp_path, "owner blob")
    for a, b in names:
        src = d / b
        shutil.copyfile(OWNER / a / b, src)
        jxl = d / (src.stem + ".jxl")
        _cjxl(src, jxl, *(["--strip_alpha=0"] if _strip_alpha_flag() else []))
        assert tr._converted_pixels_keep_reason(src, jxl) is None, b


# ============================================================== the encoder
def _tiff(path, extratags=()):
    import tifffile
    path.parent.mkdir(parents=True, exist_ok=True)
    img = (np.indices((48, 64)).sum(0) * 300 % 60000).astype(np.uint16)
    tifffile.imwrite(str(path), np.dstack([img, img // 2, img // 3]), photometric="rgb",
                     extratags=list(extratags))
    return path


def _encode(tmp_path, folder, *extra):
    return _run(tmp_path, "jxl_tiff_encoder.py", folder, "--mode", "1", "--distance", "0",
                "--effort", "1", "--workers", "1", *extra)


@needs_tools
def test_encoder_says_layers_per_file_without_a_delete(tmp_path):
    """Before: the line came only with --delete-source. Now: always, once."""
    d = _folder(tmp_path, "layers")
    blob = b"Adobe Photoshop Document Data Block\x00" + bytes(200)
    _tiff(d / "LAY_layers (1).tif", [(37724, 7, len(blob), blob, True)])
    rc, out = _encode(tmp_path, d)
    flat = _flat(out)
    assert rc == 0, out[-4000:]
    assert flat.count("Not carried | LAY_layers (1).tif | this TIFF holds Photoshop layers") == 1, out
    assert "a delete would keep this TIFF" in flat


@needs_tools
def test_encoder_keeps_a_tiff_with_dng_private_data(tmp_path):
    d = _folder(tmp_path, "dng")
    data = b"Adobe\x00MakN" + bytes(64)
    tif = _tiff(d / "DSC_0001 (2).tif", [(50740, 1, len(data), data, True)])
    rc, out = _encode(tmp_path, d, *DELETE)
    flat = _flat(out)
    assert rc == 0 and tif.exists(), out[-4000:]
    assert "KEEP source (DNG private data (TIFF tag 50740)" in flat, out[-4000:]


class _BrokenPages:
    @property
    def pages(self):
        raise OSError("the page chain could not be read")


def test_encoder_a_content_check_that_fails_holds_the_tiff(tmp_path):
    enc = _enc()
    enc.setup_logger()
    p = tmp_path / "a.tif"
    enc._unarchived_content_sources.clear()
    enc._note_unarchivable_content(_BrokenPages(), p)
    held = enc._unarchived_content_sources.get(os.path.normcase(str(p)))
    assert held and held.startswith("content that could not be checked"), held


def test_encoder_a_subifd_check_that_fails_holds_the_tiff(tmp_path):
    enc = _enc()
    enc.setup_logger()
    p = tmp_path / "b.tif"
    enc._discarded_real_page_sources.discard(os.path.normcase(str(p)))
    enc._note_subifd_images(_BrokenPages(), p)
    assert os.path.normcase(str(p)) in enc._discarded_real_page_sources


# ================================================== the checker's corrections
# Round 116's checker (M-1, M-2, N-1 to N-6): each case below was deleted, or
# said badly, by c141b61.
def _mpo_case(path, gap=b"", second_type=0x010002, size_override=None, second=None,
              extra=b""):
    """A JPEG and its MPF-listed second image, with `gap` between them (the
    offset follows it), `second` instead of a small JPEG, a declared size of
    `size_override`, and `extra` after it."""
    first = _jpeg_bytes(1)
    second = _jpeg_bytes(2, 40, 30) if second is None else second
    size = len(_seg(0xE2, _mpf([(0, 0, 0), (0, 0, 0)])))
    off = len(first) + size - (2 + 8) + len(gap)
    app2 = _seg(0xE2, _mpf([(0x030000, len(first) + size, 0),
                            (second_type, size_override or len(second), off)]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(first[:2] + app2 + first[2:] + gap + second + extra)
    return path


_NOISE = bytes((i * 7919 + 13) % 251 for i in range(5000))
M1_CASES = {
    "A_gap_before_preview": (dict(gap=b"DEPTHMAPDATA" + _NOISE), "before the images"),
    "B_size_past_eof": (dict(size_override=0x00FFFFFF, extra=b"SECRET" + _NOISE),
                        "outside the file"),
    "C_preview_not_jpeg": (dict(second=b"NOTAJPEG" + _NOISE), "not a complete JPEG"),
    "D_preview_same_size": (dict(second=_jpeg_bytes(7, 160, 120)), "not smaller than"),
}


@pytest.mark.parametrize("name", sorted(M1_CASES))
def test_m1_an_mpf_preview_must_be_one_to_explain_the_tail(tmp_path, name):
    tr = _tr()
    kw, words = M1_CASES[name]
    p = _mpo_case(_folder(tmp_path) / f"{name}.jpg", **kw)
    why = tr._jpeg_trailer_reason(p)
    assert why and words in why, why


def test_m1_a_short_fill_before_an_mpf_preview_is_the_cameras(tmp_path):
    """A Panasonic TZ10 leaves 200 bytes of a leftover buffer between the
    picture and its preview: still a camera's MPO. A longer gap is content."""
    tr = _tr()
    d = _folder(tmp_path)
    fill = _mpo_case(d / "fill.jpg", gap=b"\xff" * 8 + _NOISE[:192])
    assert tr._jpeg_trailer_reason(fill) is None
    pad = _mpo_case(d / "pad.jpg", gap=b"\x00" * 3000)
    assert tr._jpeg_trailer_reason(pad) is None
    long = _mpo_case(d / "long.jpg", gap=_NOISE[:600])
    assert "before the images" in tr._jpeg_trailer_reason(long)


def test_m1_the_owners_tz10_stays_deletable():
    tr = _tr()
    p = OWNER / "JPEG_varied" / "tz10_mpo_o3__P1000348.JPG"
    if not p.exists():
        pytest.skip("owner's fixtures not present")
    assert tr._jpeg_trailer_reason(p) is None
    assert tr._jpeg_left_out(p) == []


@needs_tools
def test_m1_end_to_end_the_four_cases_keep_their_jpeg(tmp_path):
    d = _folder(tmp_path, "mpf cases")
    for name, (kw, _w) in M1_CASES.items():
        _mpo_case(d / f"{name}.jpg", **kw)
    ok = _mpo_case(d / "camera mpo.jpg", gap=b"\x00" * 200)
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0, out[-4000:]
    for name in M1_CASES:
        assert (d / f"{name}.jpg").exists(), (name, out[-4000:])
    assert not ok.exists(), out[-4000:]


def _progressive_with_segments(segments):
    buf = io.BytesIO()
    Image.fromarray(_picture(1)).save(buf, "JPEG", quality=90, progressive=True)
    pj = buf.getvalue()
    first = pj.find(b"\xff\xda")
    second = pj.find(b"\xff\xda", first + 4)
    assert second > first > 0
    return pj[:second] + b"".join(_seg(m, p) for m, p in segments) + pj[second:]


def test_m2_segments_between_the_scans_are_inventoried(tmp_path):
    tr = _tr()
    p = _folder(tmp_path) / "progressive.jpg"
    p.write_bytes(_progressive_with_segments(
        [(0xFE, b"comment between scans"),
         (0xEB, b"JP\x00\x01\x00\x00\x00\x01" + b"jumb" * 50)]))
    got = tr._jpeg_left_out(p)
    assert got == ["COM comment (21 bytes)", "APP11 JUMBF (C2PA or other) (208 bytes)"], got
    plain = _folder(tmp_path) / "plain progressive.jpg"
    plain.write_bytes(_progressive_with_segments([]))
    assert tr._jpeg_left_out(plain) == []


@needs_tools
def test_m2_end_to_end_a_comment_between_the_scans_keeps_the_jpeg(tmp_path):
    d = _folder(tmp_path, "progressive")
    p = d / "DSC_0001 (2).jpg"
    p.write_bytes(_progressive_with_segments([(0xFE, b"comment between scans")]))
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0 and p.exists(), out[-4000:]
    assert "KEEP (the JPEG holds COM comment (21 bytes)" in _flat(out), out[-4000:]


@needs_tools
def test_n1_a_photoshop_block_of_another_type_keeps_the_tiff(tmp_path):
    d = _folder(tmp_path, "ps short")
    tif = _tiff(d / "PS short (1).tif", [(34377, 3, 30, tuple(range(30)), True)])
    rc, out = _encode(tmp_path, d, *DELETE)
    flat = _flat(out)
    assert rc == 0 and tif.exists(), out[-4000:]
    assert "Photoshop image resources in a type the JXL does not carry" in flat, out[-4000:]
    assert "KEEP source (Photoshop image resources in a type" in flat, out[-4000:]


@needs_tools
def test_n2_one_warning_per_jpeg_whatever_it_holds(tmp_path):
    """A stereo pair (data after the picture AND an MPF segment of other
    images) with a comment: one line, which names both."""
    d = _folder(tmp_path, "one line")
    first = _jpeg_bytes(1)
    second = _jpeg_bytes(2, 40, 30)
    app2 = _seg(0xE2, _mpf([(0, 0, 0), (0, 0, 0)]))
    off = len(first) + len(app2) + len(_seg(0xFE, b"note")) - (2 + 8)
    app2 = _seg(0xE2, _mpf([(0x030000, 0, 0), (0x020002, len(second), off)]))
    p = d / "stereo [1].jpg"
    p.write_bytes(first[:2] + app2 + _seg(0xFE, b"note") + first[2:] + second)
    rc, out = _lossy(tmp_path, d)
    assert rc == 0, out[-4000:]
    lines = [ln for ln in out.splitlines() if "stereo [1].jpg" in ln and "ot carried" in ln]
    assert len(lines) == 1, lines
    assert "Multi-Frame Disparity" in lines[0] and "COM comment (4 bytes)" in lines[0], lines
    assert "APP2 MPF index of other images" not in lines[0], lines


def test_n2_the_owners_hdr_jpeg_gets_one_line(tmp_path):
    src = OWNER / "JPEG_varied" / "xiaomi17t_ultrahdr_mpf_app4__IMG_20260719_211148.jpg"
    if not src.exists() or not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("owner's fixtures or tools not present")
    d = _folder(tmp_path, "hdr")
    shutil.copyfile(src, d / src.name)
    rc, out = _lossy(tmp_path, d)
    lines = [ln for ln in out.splitlines() if src.name in ln and "ot carried" in ln]
    assert rc == 0 and len(lines) == 1, (rc, lines, out[-3000:])
    assert lines[0].split(">", 1)[1].startswith("HDR gain map not carried"), lines
    assert "XIAOMI_CUSTOMIZE" in lines[0], lines


N3_CASES = {
    "srgb absolute": ([(b"sRGB", b"\x03")], ["Primaries: sRGB", "Transfer function: sRGB",
                                              "Rendering intent: Absolute"]),
    "gama linear": ([(b"gAMA", struct.pack(">I", 100000))], ["Transfer function: Linear"]),
    "gama 1.8": ([(b"gAMA", struct.pack(">I", 55556))], ["Transfer function: gamma(0.555560)"]),
    "chrm adobe": ([(b"gAMA", struct.pack(">I", 45455)),
                    (b"cHRM", struct.pack(">8I", 31270, 32900, 64000, 33000, 21000, 71000,
                                          15000, 6000))],
                   ["red(x=0.640000,y=0.330000)", "green(x=0.210000,y=0.710000)",
                    "Transfer function: gamma(0.454550)"]),
    "cicp pq 2020": ([(b"cICP", bytes([9, 16, 0, 1]))], ["Primaries: Rec.2100",
                                                         "Transfer function: PQ"]),
    "cicp p3": ([(b"cICP", bytes([12, 13, 0, 1]))], ["Primaries: P3",
                                                     "Transfer function: sRGB"]),
}


@needs_tools
@pytest.mark.skipif(not shutil.which("jxlinfo"), reason="needs jxlinfo")
def test_n3_the_colour_chunks_reach_the_jxl(tmp_path):
    """The colour chunks the table calls carried (sRGB, gAMA, cHRM, cICP)
    become the JXL's colour encoding: measured with libjxl 0.13 through the
    convert route, read back with jxlinfo."""
    d = _folder(tmp_path, "colour")
    for name, (chunks, _want) in N3_CASES.items():
        (d / f"{name}.png").write_bytes(_png(chunks, seed=len(name)))
    rc, out = _png_convert(tmp_path, d)
    assert rc == 0, out[-4000:]
    for name, (_c, want) in N3_CASES.items():
        jxl = d / "converted_jxl" / f"{name}.jxl"
        info = subprocess.run(["jxlinfo", str(jxl)], capture_output=True, text=True,
                              errors="replace").stdout
        for w in want:
            assert w in info, (name, w, info)


def test_n4_data_after_iend_is_left_out(tmp_path):
    tr = _tr()
    d = _folder(tmp_path)
    p = d / "after.png"
    p.write_bytes(_png() + b"APPENDED DATA AFTER IEND" + _NOISE[:100])
    assert tr._png_left_out(p) == ["data after IEND (124 bytes)"]
    q = d / "padded.png"
    q.write_bytes(_png() + b"\x00" * 64)
    assert tr._png_left_out(q) == []
    # Re-check R-4: whitespace after IEND is data, not padding.
    q.write_bytes(_png() + b"\x00" * 64 + b"\r\n")
    assert tr._png_left_out(q) == ["data after IEND (66 bytes)"]
    q.write_bytes(_png() + b" \t" * 3000)
    assert tr._png_left_out(q) == ["data after IEND (6,000 bytes)"]


def test_n5_a_subifd_check_that_fails_says_so(tmp_path, monkeypatch):
    enc = _enc()
    enc.setup_logger()
    said = []
    monkeypatch.setattr(enc, "_capped_discard_warning", said.append)
    p = tmp_path / "c.tif"
    enc._discarded_real_page_sources.discard(os.path.normcase(str(p)))
    enc._note_subifd_images(_BrokenPages(), p)
    assert os.path.normcase(str(p)) in enc._discarded_real_page_sources
    assert len(said) == 1 and said[0].startswith("SubIFD check failed | c.tif |"), said
    assert "this TIFF keeps image data" not in said[0]


@needs_tools
def test_n6_auto_mode_goes_through_the_same_reasons(tmp_path):
    """Auto mode: a PNG with a private chunk is kept, a plain PNG deleted; a
    JPEG with a comment goes the lossless route and is deleted; a second run
    with --delete-skipped keeps the PNG for the same reason. (Round 123: a
    pHYs rides as a token now, so the kept PNG holds a private chunk.)"""
    d = _folder(tmp_path, "auto")
    phys = d / "phys.png"
    phys.write_bytes(_png([(b"pHYs", struct.pack(">IIB", 2835, 2835, 1)),
                           (b"prVt", b"private")], seed=8))
    plain = d / "plain.png"
    plain.write_bytes(_png(seed=9))
    com = d / "com.jpg"
    com.write_bytes(_with_segments(_jpeg_bytes(6), [(0xFE, b"hello")]))
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", d, "--mode", "1", *DELETE)
    flat = _flat(out)
    assert rc == 0, out[-4000:]
    assert phys.exists() and not plain.exists() and not com.exists(), out[-4000:]
    assert "KEEP (the PNG holds prVt (7 bytes)" in flat, out[-4000:]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", d, "--mode", "1", "--delete-skipped",
                   *DELETE)
    assert rc == 0 and phys.exists(), out[-4000:]
    assert "KEEP (the PNG holds prVt (7 bytes)" in _flat(out), out[-4000:]


# ======================================================= the owner's D-3
# Round 116, checker round: a Photoshop ResolutionInfo (0x03ED) that says what
# the EXIF says is carried; an empty COM/APP11 is not content.
def _exif_res(x=300, y=300, unit=2, bo="<"):
    """An APP1 Exif payload whose IFD0 holds XResolution, YResolution and
    (unit not None) ResolutionUnit."""
    tags = [(0x011A, 5, 1, None), (0x011B, 5, 1, None)]
    if unit is not None:
        tags.append((0x0128, 3, 1, unit))
    n = len(tags)
    data_at = 8 + 2 + 12 * n + 4
    ifd = struct.pack(bo + "H", n)
    blob = b""
    for tag, typ, cnt, val in tags:
        if typ == 5:
            num = {0x011A: x, 0x011B: y}[tag]
            ifd += struct.pack(bo + "HHII", tag, typ, cnt, data_at + len(blob))
            blob += struct.pack(bo + "II", int(round(num * 1000)), 1000)
        else:
            ifd += struct.pack(bo + "HHI", tag, typ, cnt) + struct.pack(bo + "HH", val, 0)
    ifd += b"\x00\x00\x00\x00"
    head = (b"II*\x00" if bo == "<" else b"MM\x00*") + struct.pack(bo + "I", 8)
    return b"Exif\x00\x00" + head + ifd + blob


def _res_info(h=300.0, v=300.0, hu=1, vu=1, wu=None, hgu=None, extra=b""):
    return struct.pack(">IHHIHH", int(round(h * 65536)), hu, hu if wu is None else wu,
                       int(round(v * 65536)), vu, vu if hgu is None else hgu) + extra


def _ps_with_res(res):
    """An APP13 like the owner's real ones: IPTC, its digest, a thumbnail and
    the resolution resource."""
    return _irb((0x03ED, res), (0x0404, IPTC_RECORD), (0x040C, b"\x00" * 28),
                (0x0425, b"\x00" * 16))


def test_d3_the_tables_of_the_decision():
    tr = _tr()
    assert tr._IRB_RESOLUTION_INFO == 0x03ED
    assert set(tr._EMPTY_SEGMENT_MARKERS) == {0xFE, 0xEB}
    assert tr._EMPTY_SEGMENT_MAX == 4


@pytest.mark.parametrize("exif,res,left", [
    (_exif_res(300, 300, 2), _res_info(300, 300), False),
    (_exif_res(72, 72, None), _res_info(72, 72), False),            # unit absent = inch
    (_exif_res(72, 72, 2, bo=">"), _res_info(72, 72), False),
    (_exif_res(28.346, 28.346, 3), _res_info(72.0, 72.0, 2, 2), False),  # cm, held per inch
    (_exif_res(300, 300, 2), _res_info(72, 72), True),              # another resolution
    (_exif_res(300, 240, 2), _res_info(300, 300), True),            # Y differs
    (_exif_res(300, 300, 3), _res_info(300, 300), True),            # another unit
    (_exif_res(300, 300, 2), _res_info(300, 300, 2, 2), True),
    (None, _res_info(300, 300), True),                              # no EXIF
    (_exif_res(300, 300, 2), b"\x00\x01\x2c", True),                # cannot be read
    (b"Exif\x00\x00XX*\x00", _res_info(300, 300), True),            # EXIF cannot be read
], ids=["same", "unit-default", "big-endian", "cm", "other-res", "y-differs", "other-unit",
        "cm-vs-inch", "no-exif", "short-resource", "bad-exif"])
def test_d3_resolution_info_is_carried_only_when_it_is_the_exifs(tmp_path, exif, res, left):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    segs = ([(0xE1, exif)] if exif else []) + [(0xED, _ps_with_res(res))]
    p.write_bytes(_with_segments(_jpeg_bytes(), segs))
    got = tr._jpeg_left_out(p)
    if left:
        assert got == ["APP13 Photoshop resources other than IPTC (0x03ED)"], got
    else:
        assert got == [], got


def test_d3_resolution_info_with_another_resource_is_still_named(tmp_path):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [
        (0xE1, _exif_res()), (0xED, _irb((0x03ED, _res_info()), (0x0BB7, b"\x00\x05Path1")))]))
    assert tr._jpeg_left_out(p) == ["APP13 Photoshop resources other than IPTC (0x03ED, 0x0BB7)"]


@pytest.mark.parametrize("marker,payload,left", [
    (0xFE, b"", None),
    (0xFE, b"\x00", None),
    (0xFE, b"\x00" * 4, None),
    (0xFE, b"\x00" * 5, "COM comment (5 bytes)"),          # re-check R-4
    (0xFE, b" \t\r\n\x00", "COM comment (5 bytes)"),
    (0xFE, b" ", "COM comment (1 bytes)"),
    (0xFE, bytes(b" \t"[i % 3 == 0] for i in range(60000)), "COM comment (60,000 bytes)"),
    (0xEB, b"\x00" * 8, "APP11 (8 bytes)"),
    (0xEB, b"\x00\x00", None),                     # the owner's Pixel 7a
    (0xEB, b"", None),
    (0xFE, b"*", "COM comment (1 bytes)"),
    (0xFE, b"*\x00", "COM comment (2 bytes)"),
    (0xEB, b"\x00\x01", "APP11 (2 bytes)"),
], ids=["com-0", "com-nul", "com-nul4", "com-nul5", "com-blank", "com-space",
        "com-60000-blank", "app11-nul8", "app11-nul2", "app11-0", "com-1byte", "com-star-nul",
        "app11-byte"])
def test_d3_an_empty_com_or_app11_is_not_content(tmp_path, marker, payload, left):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(marker, payload)]))
    got = tr._jpeg_left_out(p)
    assert got == ([left] if left else []), got


@needs_tools
def test_d3_end_to_end(tmp_path):
    d = _folder(tmp_path, "d3 [res]")
    same = d / "DSC_0001 (same).jpg"
    same.write_bytes(_with_segments(_jpeg_bytes(1), [(0xE1, _exif_res(300, 300, 2)),
                                                     (0xED, _ps_with_res(_res_info(300, 300)))]))
    other = d / "DSC_0002 (other).jpg"
    other.write_bytes(_with_segments(_jpeg_bytes(2), [(0xE1, _exif_res(300, 300, 2)),
                                                      (0xED, _ps_with_res(_res_info(72, 72)))]))
    unread = d / "DSC_0003 (unread).jpg"
    unread.write_bytes(_with_segments(_jpeg_bytes(3), [(0xE1, _exif_res(300, 300, 2)),
                                                       (0xED, _ps_with_res(b"\x00\x01"))]))
    empty = d / "DSC_0004 (empty).jpg"
    empty.write_bytes(_with_segments(_jpeg_bytes(4), [(0xFE, b"\x00"), (0xEB, b"\x00\x00")]))
    onebyte = d / "DSC_0005 (one).jpg"
    onebyte.write_bytes(_with_segments(_jpeg_bytes(5), [(0xFE, b"*")]))
    rc, out = _lossy(tmp_path, d, *DELETE)
    flat = _flat(out)
    assert rc == 0, out[-4000:]
    assert not same.exists() and not empty.exists(), out[-4000:]
    assert other.exists() and unread.exists() and onebyte.exists(), out[-4000:]
    assert "KEEP (the JPEG holds APP13 Photoshop resources other than IPTC (0x03ED)" in flat
    assert "KEEP (the JPEG holds COM comment (1 bytes)" in flat, out[-4000:]


def test_d3_the_owners_files(tmp_path):
    """The four real JPEGs kept only by their 0x03ED before D-3 and the Pixel
    7a whose APP11 is two NUL bytes now leave nothing out."""
    tr = _tr()
    folder = Path(os.environ.get("JXLPHOTO_FIXTURES", r"E:\TESTE")) / "JPEG_varied"
    names = ["ms_photo_uri__DSCN7301.jpg", "baseline420__DSCN9990.jpg",
             "baseline444_srgb__20130818_184453.jpg", "adobergb_444__IMG_0014.jpg",
             "jumbf_app11_pixel7a__PXL_20240324_094956956.jpg"]
    found = [folder / n for n in names if (folder / n).is_file()]
    if not found:
        pytest.skip("the owner's JPEG_varied fixtures are not here")
    for p in found:
        assert tr._jpeg_left_out(p) == [], p.name


def test_d3_ducky_is_ignored_and_a_comment_beside_it_still_keeps_the_jpeg(tmp_path):
    tr = _tr()
    ducky = (0xEC, b"Ducky\x00\x01\x00\x04\x00\x00\x00\x50\x00\x00")
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [ducky]))
    assert tr._jpeg_left_out(p) == []
    p.write_bytes(_with_segments(_jpeg_bytes(), [ducky, (0xFE, b"x")]))
    assert tr._jpeg_left_out(p) == ["COM comment (1 bytes)"]
    # Only the signature frees it: any other APP12 is left out.
    p.write_bytes(_with_segments(_jpeg_bytes(), [(0xEC, b"PictureInfo\x00 abc")]))
    assert tr._jpeg_left_out(p) == ["APP12 'PictureInfo' (16 bytes)"]


# ===================================================== the checker's re-check
# R-1, R-3: its counterexamples (E:\TEMP\r116_check\probes\p13.py, p14.py).
_DUCKY_Q80 = b"Ducky\x00\x01\x00\x04\x00\x00\x00\x50\x00\x00"


@pytest.mark.parametrize("payload,left", [
    (_DUCKY_Q80, None),
    (b"Ducky\x00\x01\x00\x04\x00\x00\x00\x32\x00\x00", None),       # 50 %
    (b"Ducky" + _NOISE[:5000], "APP12 Ducky (Photoshop Save for Web) (5,005 bytes)"),
    (_DUCKY_Q80 + b"x", "APP12 Ducky (Photoshop Save for Web) (16 bytes)"),
    (_DUCKY_Q80[:-2], "APP12 Ducky (Photoshop Save for Web) (13 bytes)"),  # no end tag
    (b"Ducky\x00\x01\x00\x02\x00\x50\x00\x00\x00\x00",
     "APP12 Ducky (Photoshop Save for Web) (15 bytes)"),                 # wrong length
    (b"Ducky\x00\x02\x00\x04\x00\x00\x00\x50\x00\x00",
     "APP12 Ducky (Photoshop Save for Web) (15 bytes)"),                 # a Comment tag
    (b"ducky\x00\x01", "APP12 'ducky' (7 bytes)"),
], ids=["q80", "q50", "noise", "trailing", "no-end", "bad-length", "comment-tag", "lowercase"])
def test_r1_a_ducky_is_ignored_only_as_its_quality_alone(tmp_path, payload, left):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(0xEC, payload)]))
    assert tr._jpeg_left_out(p) == ([left] if left else [])


@needs_tools
def test_r1_a_ducky_with_comment_and_copyright_keeps_the_jpeg(tmp_path):
    """The checker's d4.jpg: ExifTool writes a Ducky with Quality, Comment and
    Copyright; the JXL carries neither text, so the JPEG stays."""
    d = _folder(tmp_path, "ducky [text]")
    p = d / "DSC_0004 (d4).jpg"
    p.write_bytes(_jpeg_bytes(9))
    r = subprocess.run(["exiftool", "-overwrite_original", "-Ducky:Quality=80",
                        "-Ducky:Comment=A caption only Ducky holds",
                        "-Ducky:Copyright=(c) 2026 The Owner", p.name],
                       cwd=d, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    tr = _tr()
    got = tr._jpeg_left_out(p)
    assert len(got) == 1 and got[0].startswith("APP12 Ducky (Photoshop Save for Web) ("), got
    q = d / "DSC_0005 (q only).jpg"
    q.write_bytes(_with_segments(_jpeg_bytes(10), [(0xEC, _DUCKY_Q80)]))
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0, out[-4000:]
    assert p.exists() and not q.exists(), out[-4000:]
    assert "KEEP (the JPEG holds APP12 Ducky (Photoshop Save for Web)" in _flat(out)


def _irb_named(rid, data, name):
    nm = bytes([len(name)]) + name
    if len(nm) % 2:
        nm += b"\x00"
    return (b"8BIM" + struct.pack(">H", rid) + nm + struct.pack(">I", len(data)) + data
            + (b"\x00" if len(data) % 2 else b""))


@pytest.mark.parametrize("res_block,left", [
    (_irb((0x03ED, _res_info(300, 300))), False),
    (_irb((0x03ED, _res_info(300, 300, extra=b"HIDDEN" + _NOISE[:5000]))), True),   # r1
    (b"Photoshop 3.0\x00" + _irb_named(0x03ED, _res_info(300, 300), b"N" * 201), True),  # r2
    (_irb((0x03ED, _res_info(300, 300, wu=2, hgu=4))), True),                       # r3
    (_irb((0x03ED, _res_info(300, 300, wu=1, hgu=2))), True),
    (_irb((0x03ED, _res_info(300, 300)), (0x03ED, _res_info(72, 72))), True),        # r4
    (_irb((0x03ED, _res_info(300, 300)[:15])), True),
], ids=["exact", "extra-bytes", "named", "units-cm-picas", "height-unit", "two", "short"])
def test_r3_resolution_info_must_be_exactly_the_exifs(tmp_path, res_block, left):
    tr = _tr()
    p = _folder(tmp_path) / "a.jpg"
    p.write_bytes(_with_segments(_jpeg_bytes(), [(0xE1, _exif_res(300, 300, 2)),
                                                 (0xED, res_block)]))
    got = tr._jpeg_left_out(p)
    assert got == (["APP13 Photoshop resources other than IPTC (0x03ED)"] if left else []), got


@needs_tools
def test_r3_r4_end_to_end_the_checkers_files_keep_their_jpeg(tmp_path):
    d = _folder(tmp_path, "recheck [r1 r3 c2]")
    files = {
        "r1 (extra).jpg": [(0xE1, _exif_res(72, 72, 2)),
                           (0xED, _irb((0x03ED, _res_info(72, 72, extra=b"HIDDEN" + _NOISE[:5000]))))],
        "r3 (units).jpg": [(0xE1, _exif_res(72, 72, 2)),
                           (0xED, _irb((0x03ED, _res_info(72, 72, wu=2, hgu=4))))],
        "c2 (blank).jpg": [(0xFE, bytes(b" \t"[i % 3 == 0] for i in range(60000)))],
    }
    for k, (name, segs) in enumerate(files.items()):
        (d / name).write_bytes(_with_segments(_jpeg_bytes(20 + k), segs))
    rc, out = _lossy(tmp_path, d, *DELETE)
    assert rc == 0, out[-4000:]
    for name in files:
        assert (d / name).exists(), (name, out[-4000:])
        assert f"Not carried | {name} |" in _flat(out), (name, out[-4000:])
