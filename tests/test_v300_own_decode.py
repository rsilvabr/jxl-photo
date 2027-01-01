#!/usr/bin/env python3
"""3.0.0-dev7 (item 6 of round L1): a TIFF that was decoded back beside its JXL is
newer than it, and the next sync made a new master from it: a lossless one was
replaced by one at 0.1, a lossy one by its own next generation. What is this
toolkit's own decode of that very JXL, unchanged, holds nothing new: skipped. What
somebody changed in it (pixels or metadata) is a new version, encoded as asked.

Real tools, a hostile folder. The control of every rule is a run that encodes.

The second look found that the FIRST caption block somebody adds was not seen: the
comparison asked what of the JXL is in the TIFF. _decode_additions asks from the TIFF's
side: every tag of every page is one the decoder writes, or it is an addition.
"""
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import tifffile

import jxl_photo_common as common
import jxl_tiff_encoder as enc
from _r128_helpers import HOSTILE, env, needs_tools, profile, run, tag
from _r130_helpers import pixels, scene, write_jpeg, write_tiff

pytestmark = needs_tools
SKIP = "decoded from this JXL and not changed"
FAST = ("--effort", 3, "--workers", 2)


class Lib:
    def __init__(self, tmp, name=HOSTILE):
        self.tmp, self.d = tmp, tmp / name
        self.tif, self.jxl = self.d / "DSC_1 (2).tif", self.d / "DSC_1 (2).jxl"

    def encode(self, *args, code=0, **k):
        rc, out = run(self.tmp, "jxl_tiff_encoder", self.d, "--mode", 0, *FAST, *args, **k)
        assert rc == code, out[-3000:]
        return out

    def back(self, *args):
        """The masters an hour old, their TIFFs gone and decoded again beside them."""
        for f in self.d.glob("*.jxl"):
            os.utime(f, (time.time() - 3600,) * 2)
        for f in self.d.glob("*.tif"):
            f.unlink()
        rc, out = run(self.tmp, "jxl_tiff_decoder", self.d, "--mode", 0, *args)
        assert rc == 0, out[-3000:]

    def masters(self):
        return {f.name: f.read_bytes() for f in self.d.glob("*.jxl")}


@pytest.fixture
def lib(tmp_path):
    x = Lib(tmp_path)
    write_tiff(x.tif, 1, taken="2024:01:01 10:00:00")
    tag(x.tif, "-XMP-dc:Title=桜", "-IFD0:Artist=Somebody", "-overwrite_original")
    return x


@pytest.mark.parametrize("made,then", [(0, 0.1), (0, 0), (0.1, 0.1), (0.1, 1)])
def test_a_tiff_that_came_back_never_replaces_its_master(lib, made, then):
    lib.encode("--distance", made)
    lib.back()
    before, there = lib.masters(), lib.tif.read_bytes()
    for how in ((), ("--sync",), ("--sync", "--dry-run"), ("--sync",)):
        out = lib.encode("--distance", then, *how)
        assert lib.masters() == before and lib.tif.read_bytes() == there, out[-3000:]
        assert how[-1:] == ("--dry-run",) or SKIP in out
        assert "1 newer TIFF(s) were decoded from their own JXL" in out
    # Asked in so many words, it is encoded all the same.
    lib.encode("--distance", then, "--overwrite")
    assert lib.masters() != before


def _retouch(f):
    """One bit of one sample, in place: every tag stays as the decoder wrote it."""
    with tifffile.TiffFile(f) as t:
        page = t.pages[0]
        assert page.compression == 1
        at = page.dataoffsets[0] + 400
    raw = bytearray(f.read_bytes())
    raw[at] ^= 1
    f.write_bytes(raw)


CHANGED = {
    "one sample": _retouch,
    "a rating": lambda f: tag(f, "-XMP-xmp:Rating=5"),
    "a title": lambda f: tag(f, "-XMP-dc:Title=other"),
    "a name in the EXIF": lambda f: tag(f, "-IFD0:Artist=another"),
    "a tag taken out": lambda f: tag(f, "-ExifIFD:DateTimeOriginal="),
    "a new export": lambda f: tag(write_tiff(f, 1, date=0), "-XMP-dc:Title=桜 2"),
    "another photo": lambda f: write_tiff(f, 2, date=0),
    "the decoder's record gone": lambda f: tag(f, "-XMP-dc:Relation="),
}


@pytest.mark.parametrize("what", list(CHANGED))
def test_what_somebody_changed_is_a_new_version(lib, what):
    lib.encode("--distance", 0)
    lib.back("--compression", "none")
    before = lib.masters()
    assert SKIP in lib.encode("--distance", 0.1, "--sync")      # the control
    CHANGED[what](lib.tif)
    os.utime(lib.tif)
    out = lib.encode("--distance", 0.1, "--sync")
    assert SKIP not in out and lib.masters() != before, out[-3000:]


def test_a_decode_of_an_earlier_master(lib):
    """The master was made anew since, at 1: the TIFF, from the one without loss, holds more."""
    first = lib.tif.read_bytes()
    lib.encode("--distance", 0)
    lib.back()
    decoded = lib.tif.read_bytes()
    lib.tif.write_bytes(first)
    time.sleep(1.1)                         # the History counts in seconds
    lib.encode("--distance", 1, "--overwrite")
    os.utime(lib.jxl, (time.time() - 3600,) * 2)
    before = lib.masters()
    lib.tif.write_bytes(decoded)
    out = lib.encode("--distance", 0.1, "--sync")
    assert SKIP not in out and lib.masters() != before, out[-3000:]


def test_the_pages_of_one_tiff(tmp_path):
    lib = Lib(tmp_path)
    lib.d.mkdir()
    with tifffile.TiffWriter(lib.tif) as t:
        for seed in (1, 2, 3):
            t.write(pixels(scene(seed)), photometric="rgb", metadata=None)
    lib.encode("--distance", 0)
    assert len(lib.masters()) == 3
    lib.back()
    assert [f.name for f in lib.d.glob("*.tif")] == [lib.tif.name]
    before = lib.masters()
    out = lib.encode("--distance", 0.1, "--sync")
    assert lib.masters() == before and out.count(SKIP) == 3, out[-3000:]
    # One page changed: all of them, as ever.
    with tifffile.TiffFile(lib.tif) as t:
        n = len(t.pages)
        third = t.pages[2].dataoffsets[0]
    assert n >= 3
    raw = bytearray(lib.tif.read_bytes())
    raw[third + 40] ^= 0xFF
    lib.tif.write_bytes(raw)
    out = run(
        tmp_path, "jxl_tiff_encoder", lib.d, "--mode", 0, *FAST, "--distance", 0.1, "--sync")[1]
    assert SKIP not in out


def test_a_page_whose_jxl_is_of_another_photo(tmp_path):
    lib = Lib(tmp_path)
    lib.d.mkdir()
    for name, seeds in (("a", (1, 2)), ("b", (1, 3))):
        with tifffile.TiffWriter(lib.d / f"{name}.tif") as t:
            for seed in seeds:
                t.write(pixels(scene(seed)), photometric="rgb", metadata=None)
    lib.encode("--distance", 0)
    lib.back()
    shutil.copy(lib.d / "b_page1.jxl", lib.d / "a_page1.jxl")
    os.utime(lib.d / "a_page1.jxl", (time.time() - 3600,) * 2)
    out = run(tmp_path, "jxl_tiff_encoder", lib.d, "--mode", 0, *FAST, "--distance", 0.1, "--sync")[1]
    assert out.count(f"{SKIP}, JXL kept) | b.tif") == 2 and f"{SKIP}, JXL kept) | a.tif" not in out, out[-3000:]


def test_with_a_profile_in_another_folder(tmp_path):
    lib = Lib(tmp_path)
    lib.d.mkdir()
    tifffile.imwrite(lib.tif, pixels(scene(1)), photometric="rgb", metadata=None, iccprofile=profile())
    out_dir = tmp_path / "masters 桜"
    run(tmp_path, "jxl_tiff_encoder", lib.d, out_dir, "--mode", 2, *FAST, "--distance", 0)
    jxl = out_dir / lib.jxl.name
    os.utime(jxl, (time.time() - 3600,) * 2)
    lib.tif.unlink()
    assert run(tmp_path, "jxl_tiff_decoder", out_dir, lib.d, "--mode", 2)[0] == 0
    before = jxl.read_bytes()
    out = run(tmp_path, "jxl_tiff_encoder", lib.d, out_dir, "--mode", 2, *FAST, "--distance", 0.1, "--sync")[1]
    assert SKIP in out and jxl.read_bytes() == before, out[-3000:]


def test_a_run_that_deletes_keeps_it(lib):
    """Skipped is not proven: its bytes are not those the master was made from."""
    lib.encode("--distance", 0)
    lib.back()
    before = lib.masters()
    out = run(lib.tmp, "jxl_tiff_encoder", lib.d, "--mode", 0, *FAST, "--distance", 0.1, "--sync",
              "--delete-source", "--delete-skipped", "--delete-confirm-off")[1]
    assert lib.masters() == before and lib.tif.is_file(), out[-3000:]


def test_a_reduced_decode_is_refused_as_before(lib):
    lib.encode("--distance", 0)
    lib.back("--depth", 8)
    before = lib.masters()
    rc, out = run(lib.tmp, "jxl_tiff_encoder", lib.d, "--mode", 0, *FAST, "--distance", 0.1, "--sync")
    assert rc == 1 and SKIP not in out and lib.masters() == before, out[-3000:]


def test_an_export_of_another_program_starts_nothing(tmp_path, monkeypatch):
    f = write_tiff(tmp_path / "a.tif", 1)
    tag(f, "-XMP-dc:Title=x")
    monkeypatch.setattr(enc, "_run_exiftool_argfile", lambda *a, **k: pytest.fail("ExifTool"))
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("a program"))
    assert enc._own_decode(f, [(Path(tmp_path / "a.jxl"), 0)]) is False


# ---- from the TIFF's side: every kind of tag -----------------------------------

def add_tag(f, code, typ, count, value, page=0, instead=False):
    """A tag more in a page's IFD (or another value), everything else as it was."""
    raw, d = common._raw_tiff(f), bytearray(f.read_bytes())
    p, bo = raw.pages[page], raw.byteorder
    n = struct.unpack_from(bo + "H", d, p.offset)[0]
    entries = {struct.unpack_from(bo + "H", d, p.offset + 2 + 12 * i)[0]:
               bytes(d[p.offset + 2 + 12 * i:p.offset + 14 + 12 * i]) for i in range(n)}
    assert (code in entries) == instead, code
    if len(value) > 4:
        d += b"\0" * (len(d) % 2)
        at, field = len(d), struct.pack(bo + "I", len(d))
        d += value
        assert at
    else:
        field = value.ljust(4, b"\0")
    entries[code] = struct.pack(bo + "HHI", code, typ, count) + field
    d += b"\0" * (len(d) % 2)
    new = len(d)
    d += struct.pack(bo + "H", len(entries)) + b"".join(entries[k] for k in sorted(entries))
    d += struct.pack(bo + "I", p.next_offset)
    struct.pack_into(bo + "I", d, p.pointer_at, new)
    f.write_bytes(d)


SHORT = lambda *v: (3, len(v), struct.pack(f"<{len(v)}H", *v))
BYTES = lambda v: (7, len(v), v)
# Said, these say what a page without them says.
SAYS_NOTHING = {254: (4, 1, struct.pack("<I", 0)), 284: SHORT(1), 317: SHORT(1), 339: SHORT(1, 1, 1)}
FIRST = {33723: BYTES(b"\x1c\x02\x19\x00\x03abc"), 34377: BYTES(b"8BIM\x04\x04\x00\x00\x00\x00\x00\x00"),
         37724: BYTES(b"Adobe Photoshop Document Data Block\0"), 270: (2, 4, b"new\0"), 18246: SHORT(4),
         33432: (2, 4, b"me!\0"), 40094: (1, 4, b"k\0\0\0"), 65000: BYTES(b"abcd"), 34665: None, 34853: None,
         330: (4, 1, struct.pack("<I", 8)), 338: SHORT(0)}


@pytest.fixture(scope="module")
def decoded(tmp_path_factory):
    x = Lib(tmp_path_factory.mktemp("d"))
    x.d.mkdir()
    tifffile.imwrite(x.tif, pixels(scene(1)), photometric="rgb", metadata=None)
    x.encode("--distance", 0)
    x.back("--compression", "none")
    return x


def test_every_tag_of_a_page_is_the_decoders_or_an_addition(decoded, tmp_path):
    """One by one, every code the comparison passes over, and one of every other kind,
    also codes that nobody has a name for."""
    f, js = tmp_path / decoded.tif.name, [(decoded.jxl, 0)]
    whole = decoded.tif.read_bytes()
    f.write_bytes(whole)
    assert enc._own_decode(f, js) is True and common._decode_additions(enc._G, f, js) == []
    there = set(common._raw_tiff(f).pages[0].tags)
    blind = (set(common._TIFF_STRUCTURAL_TAGS) | set(common._VERIFY_TIFF_ELSEWHERE)
             | set(common._VERIFY_EXIF_POINTERS) | set(common._VERIFY_OTHER_POINTERS) | set(FIRST) | {52000, 299})
    seen = 0
    for code in sorted(blind - there - {34665, 34853}):
        f.write_bytes(whole)
        add_tag(f, code, *(SAYS_NOTHING.get(code) or FIRST.get(code) or SHORT(7)))
        assert enc._own_decode(f, js) is (code in SAYS_NOTHING), code
        seen += 1
        # The preview page's too.
        if code not in common._PREVIEW_PAGE_TAGS:
            f.write_bytes(whole)
            add_tag(f, code, *(FIRST.get(code) or SHORT(7)), page=1)
            assert common._decode_additions(enc._G, f, js), code
    assert seen > 20


@pytest.mark.parametrize("code,value", [(262, SHORT(6)), (262, SHORT(1)), (254, (4, 1, struct.pack("<I", 1))),
                                        (254, (4, 1, struct.pack("<I", 4)))])
def test_what_the_layout_means(decoded, tmp_path, code, value):
    f, js = tmp_path / decoded.tif.name, [(decoded.jxl, 0)]
    f.write_bytes(decoded.tif.read_bytes())
    add_tag(f, code, *value, instead=code == 262)
    assert common._decode_additions(enc._G, f, js) and enc._own_decode(f, js) is False


def test_the_meaning_of_the_fourth_channel(tmp_path):
    x = Lib(tmp_path)
    x.d.mkdir()
    a = pixels(scene(1))
    tifffile.imwrite(x.tif, np.dstack([a, a[..., :1]]), photometric="rgb", metadata=None, extrasamples=["unassalpha"])
    x.encode("--distance", 0)
    x.back("--compression", "none")
    js = [(x.jxl, 0)]
    assert enc._own_decode(x.tif, js) is True
    add_tag(x.tif, 338, *SHORT(1), instead=True)
    assert common._decode_additions(enc._G, x.tif, js) and enc._own_decode(x.tif, js) is False


@pytest.mark.parametrize("what", ["-IPTC:Keywords=Hochzeit", "-IPTC:Caption-Abstract=東京の夜", "-Photoshop:URL=http://x"])
def test_the_first_caption_reaches_the_master(lib, what):
    lib.encode("--distance", 0)
    lib.back()
    tag(lib.tif, "-codedcharacterset=utf8", what)
    os.utime(lib.tif)
    before = lib.masters()
    out = lib.encode("--distance", 0, "--sync")
    assert SKIP not in out and lib.masters() != before, out[-3000:]
    code = 34377 if "Photoshop" in what else 33723
    relation = common._xmp_text_map(common._xmp_packets(enc._G, "jxl", str(lib.jxl), {}))[0][common._DC_NS, "relation"]
    assert bytes(common._tifftag_tokens(relation)[code][1]) == bytes(common._raw_tiff(lib.tif).pages[0].tags[code].value)


def test_a_picture_that_was_turned(tmp_path):
    """Of a JPEG with Orientation 6 the decoder writes the picture upright: its own
    values pass, any other is somebody's (the comparison allows them all)."""
    f = write_jpeg(tmp_path / "a.jpg", 1)
    tag(f, "-n", "-IFD0:Orientation=6", "-ExifIFD:ExifImageWidth=300", "-ExifIFD:ExifImageHeight=200", "-XMP-tiff:Orientation=6")
    rc, out = run(tmp_path, "jxl_jpeg_transcoder", tmp_path, "--mode", 0, "--from-jpeg", "--force-transcode")
    assert rc == 0, out[-2000:]
    rc, out = run(tmp_path, "jxl_tiff_decoder", tmp_path, "--mode", 0, "--compression", "none")
    assert rc == 0, out[-2000:]
    t, js = tmp_path / "a.tif", [(tmp_path / "a.jxl", 0)]
    good = t.read_bytes()
    assert common._decode_additions(enc._G, t, js) == []
    for change in ("-IFD0:Orientation=3", "-XMP-tiff:Orientation=3", "-ExifIFD:ExifImageWidth=77"):
        t.write_bytes(good)
        tag(t, "-n", change)
        assert len(common._decode_additions(enc._G, t, js)) == 1, change


def test_the_datasets_of_a_caption_record():
    one = b"\x1c\x02\x19\x00\x03abc"
    versions = b"\x1c\x01\x5a\x00\x03\x1b%G\x1c\x02\x00\x00\x02\x00\x04"
    assert common._iim_datasets(versions + one * 2 + b"\0\0") == {(2, 25): 2}
    assert common._iim_datasets(b"\x1c\x02\x78\x80\x04\x00\x00\x00\x02hi" + one) == {(2, 120): 1, (2, 25): 1}
    for bad in (one + b"x", one[:-1], b"abc"):
        with pytest.raises(ValueError):
            common._iim_datasets(bad)


def test_a_reduced_decode_is_never_said_to_be_whole(lib):
    lib.encode("--distance", 0)
    lib.back("--depth", 8)
    assert common._decode_additions(enc._G, lib.tif, [(lib.jxl, 0)])


def test_a_page_more(decoded, tmp_path):
    f, js = tmp_path / decoded.tif.name, [(decoded.jxl, 0)]
    f.write_bytes(decoded.tif.read_bytes())
    tifffile.imwrite(f, pixels(scene(2)), photometric="rgb", append=True)
    assert common._decode_additions(enc._G, f, js) and enc._own_decode(f, js) is False


# ---- pages the decoder makes itself ----------------------------------------------

def grey(f):
    tifffile.imwrite(f, pixels(scene(1))[..., 0], photometric="minisblack", metadata=None)


def small_page_left_out(f):
    a = pixels(scene(1))
    with tifffile.TiffWriter(f) as t:
        t.write(a, photometric="rgb", metadata=None, software="Capture One")
        t.write((a[::4, ::4] >> 8).astype(np.uint8), photometric="rgb", subfiletype=1, metadata=None)


@pytest.mark.parametrize("how", [("--multipage-mode", "split_all"), ("--thumbnail-mode", "include"), ()])
@pytest.mark.parametrize("make", [None, grey, small_page_left_out])
def test_the_decoders_own_small_page_is_no_photo(tmp_path, make, how):
    x = Lib(tmp_path)
    if make is None:
        write_tiff(x.tif, 1)
    else:
        x.d.mkdir()
        make(x.tif)
    x.encode("--distance", 0)
    assert len(x.masters()) == 1
    x.back()
    with tifffile.TiffFile(x.tif) as t:
        assert len(t.pages) == 2
    before = x.masters()
    for more in (("--dry-run",), (), ()):
        out = x.encode("--distance", 0.5, "--sync", *how, *more)
        assert x.masters() == before, out[-3000:]
    # Changed, it is encoded, its small preview is still no photo.
    tag(x.tif, "-IPTC:Keywords=k")
    os.utime(x.tif)
    out = x.encode("--distance", 0.5, "--sync", *how)
    assert x.masters() != before
    if make is None:
        assert len(x.masters()) == 1, out[-3000:]


def test_a_small_page_of_the_person_is_kept_as_asked(tmp_path):
    """include and split_all: a JPEG page of another program is planned as ever."""
    x = Lib(tmp_path)
    x.d.mkdir()
    a = pixels(scene(1))
    with tifffile.TiffWriter(x.tif) as t:
        t.write(a, photometric="rgb", metadata=None)
        t.write((a[..., 0] >> 8).astype(np.uint8), photometric="minisblack", subfiletype=1, metadata=None, compression="jpeg")
    assert not common._has_decoder_preview(x.tif)
    x.encode("--distance", 0, "--thumbnail-mode", "include")
    assert len(x.masters()) == 2


def test_a_small_page_nobody_has_a_jxl_of(lib):
    """Planned, without its JXL, and not one the decoder made: somebody's."""
    lib.encode("--distance", 0)
    lib.back()
    js = [(lib.jxl, 0)]
    assert common._decode_additions(enc._G, lib.tif, js, [1]) == []        # its own preview
    assert common._decode_additions(enc._G, lib.tif, js, [2]) and enc._own_decode(lib.tif, js, None, [2]) is False


# ---- several pages ------------------------------------------------------------------

def pages_of(f, *kinds):
    """photo: 16 bits; small: an 8-bit thumbnail; infrared: 16-bit grey, not flagged as small.
    Only page 0 names its program: up to 2.31.0 the decoder left out what a later page has."""
    with tifffile.TiffWriter(f) as t:
        for i, kind in enumerate(kinds):
            a = pixels(scene(i + 1))
            if kind == "small":
                t.write((a[::4, ::4] >> 8).astype(np.uint8), photometric="rgb", subfiletype=1, metadata=None)
            elif kind == "8 bits":
                t.write((a >> 8).astype(np.uint8), photometric="rgb", metadata=None, software="" if i else "SilverFast 8.8")
            else:
                t.write(a[..., 0] if kind == "infrared" else a, metadata=None, software="" if i else "SilverFast 8.8",
                        photometric="minisblack" if kind == "infrared" else "rgb")


@pytest.mark.parametrize("kinds", [("photo", "small", "infrared"), ("8 bits", "8 bits"), ("photo", "8 bits"), ("photo", "photo")])
def test_a_scan_of_several_pages_that_nobody_touched(tmp_path, kinds):
    """What each JXL records (its bits, its integrity) is asked of its own marks."""
    x = Lib(tmp_path)
    x.d.mkdir()
    pages_of(x.tif, *kinds)
    x.encode("--distance", 0)
    x.back()
    before = x.masters()
    assert len(before) == len(kinds)
    out = x.encode("--distance", 0.5, "--sync")
    assert x.masters() == before and out.count(SKIP) == len(kinds), out[-3000:]


def test_the_size_of_a_split(tmp_path):
    """Two JXLs of three are not what this TIFF was made from."""
    x = Lib(tmp_path)
    x.d.mkdir()
    pages_of(x.tif, "photo", "photo", "infrared")
    x.encode("--distance", 0)
    x.back()
    js = [(j, i) for i, j in enumerate(sorted(x.d.glob("*.jxl"), key=lambda f: (len(f.name), f.name)))]
    assert enc._own_decode(x.tif, js) is True and enc._own_decode(x.tif, js[:2]) is False


@pytest.mark.parametrize("which", [0, 1])
def test_one_damaged_page_of_two(tmp_path, which):
    x = Lib(tmp_path)
    x.d.mkdir()
    pages_of(x.tif, "photo", "photo")
    x.encode("--distance", 0)
    x.back()
    j = sorted(x.d.glob("*.jxl"), key=lambda f: len(f.name))[which]
    raw = bytearray(j.read_bytes())
    raw[len(raw) * 3 // 4] ^= 0x55
    j.write_bytes(raw)
    os.utime(j, (time.time() - 3600,) * 2)
    out = x.encode("--distance", 0, "--sync")
    assert SKIP not in out and all(common._codesum_problem(enc._G, f)[0] == "ok" for f in x.d.glob("*.jxl")), out[-3000:]


# ---- masters and TIFFs of older versions -------------------------------------------

@pytest.fixture(scope="module", params=["v2.8.1", "v2.12.0", "v2.20.0", "v2.31.0"])
def older(request, tmp_path_factory):
    """That version's own scripts (git archive of the tag): no History before 2.15; up to
    2.31.0 the decoder wrote a resolution of 1/1 and left out YCbCrPositioning."""
    d = tmp_path_factory.mktemp(request.param)
    if shutil.which("git") is None:
        pytest.skip("needs git")
    r = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent.parent), "archive", "-o", str(d / "a.tar"),
                        request.param], capture_output=True, timeout=120)
    if r.returncode:
        pytest.skip(f"the tag {request.param} is not in this checkout")
    subprocess.run(["tar", "-xf", str(d / "a.tar"), "-C", str(d)], check=True, timeout=120)

    def go(tmp, script, *args):
        r = subprocess.run([sys.executable, str(d / f"{script}.py"), *map(str, args)], capture_output=True, encoding="utf-8",
                           errors="replace", env=env(tmp), stdin=subprocess.DEVNULL, timeout=600)
        assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    return go


@pytest.fixture
def plain(tmp_path):
    """In a folder without a %: with one, the versions before 2.15 lost all metadata."""
    x = Lib(tmp_path, "lib 旅")
    write_tiff(x.tif, 1, taken="2024:01:01 10:00:00")
    tag(x.tif, "-XMP-dc:Title=桜", "-IFD0:Artist=Somebody", "-overwrite_original")
    return x


def came_back(lib, encoder, decoder):
    encoder(lib.tmp, "jxl_tiff_encoder", lib.d, "--mode", 0, "--effort", 3, "--distance", 0)
    for f in lib.d.glob("*.jxl"):
        os.utime(f, (time.time() - 3600,) * 2)
    lib.tif.unlink()
    decoder(lib.tmp, "jxl_tiff_decoder", lib.d, "--mode", 0, "--compression", "none")


def today(tmp, script, *args):
    rc, out = run(tmp, script, *args)
    assert rc == 0, out[-3000:]


@pytest.mark.parametrize("pages", [1, 3])
def test_a_master_or_a_tiff_of_an_older_version(tmp_path, older, pages):
    for n, (encoder, decoder) in enumerate(((older, older), (older, today), (today, older))):
        if pages == 3 and n == 0:
            continue        # up to 2.31.0 the encoder gave each page page 0's tags, and the decoder left them out
        x = Lib(tmp_path / str(n), "lib 旅")
        x.d.mkdir(parents=True)
        if pages == 1:
            tifffile.imwrite(x.tif, pixels(scene(1)), photometric="rgb", metadata=None, software="Capture One")
        else:
            pages_of(x.tif, "photo", "8 bits", "infrared")
        tag(x.tif, "-XMP-dc:Title=桜", "-IFD0:Artist=Somebody", "-ExifIFD:ExposureTime=1/250")
        came_back(x, encoder, decoder)
        before = x.masters()
        assert len(before) == pages
        out = x.encode("--distance", 0.5, "--sync")
        assert x.masters() == before and out.count(SKIP) == pages, (n, out[-3000:])


OLD_CHANGED = {**{k: v for k, v in CHANGED.items() if k != "the decoder's record gone"},
               "a first Photoshop block": lambda f: tag(f, "-Photoshop:URL=http://x"),
               "a real resolution": lambda f: tag(f, "-IFD0:XResolution=300", "-IFD0:YResolution=300"),
               "a line in the History": lambda f: tag(f, "-XMP-xmpMM:HistoryAction+=saved", "-XMP-xmpMM:HistorySoftwareAgent+=Adobe Photoshop Lightroom")}


@pytest.mark.parametrize("what", list(OLD_CHANGED))
def test_what_somebody_changed_in_a_tiff_of_an_older_version(plain, older, what):
    lib = plain
    came_back(lib, older, older)
    js = [(lib.jxl, 0)]
    assert enc._own_decode(lib.tif, js) is True                         # the control
    OLD_CHANGED[what](lib.tif)
    assert enc._own_decode(lib.tif, js) is False


def test_another_master_than_the_one_an_older_tiff_names(plain, older, monkeypatch):
    """Its bytes are others. Damaged so that it cannot be decoded: no answer, so it stays, and
    that is said (a master since 2.31.1 has a record that tells). Tagged since: its pixels tell,
    and the tag is not lost. Made again since with loss: not this TIFF's."""
    lib = plain
    first = lib.tif.read_bytes()
    came_back(lib, older, older)
    back, js = lib.tif.read_bytes(), [(lib.jxl, 0)]
    good = lib.jxl.read_bytes()
    assert enc._own_decode(lib.tif, js) is True
    raw = bytearray(good)
    raw[len(raw) * 3 // 4] ^= 0x55
    lib.jxl.write_bytes(raw)
    said = []
    monkeypatch.setattr(enc.logger, "warning", lambda m, *a: said.append(m))
    assert enc._own_decode(lib.tif, js) is bool(said)
    assert not said or "--overwrite makes it again" in said[0]
    lib.jxl.write_bytes(good)
    tag(lib.jxl, "-XMP-xmp:Rating=3")
    assert enc._own_decode(lib.tif, js) is True
    lib.tif.write_bytes(first)
    older(lib.tmp, "jxl_tiff_encoder", lib.d, "--mode", 0, "--effort", 3, "--distance", 1, "--overwrite")
    lib.tif.write_bytes(back)
    assert enc._own_decode(lib.tif, js) is False


def test_an_older_tiff_that_lost_a_tag_is_no_copy_of_its_master(tmp_path, older):
    """The later page's program: that decoder left it out. It cannot be told from
    somebody's taking it out: a change, as the documents say."""
    x = Lib(tmp_path, "lib 旅")
    x.d.mkdir()
    with tifffile.TiffWriter(x.tif) as t:
        for i in (1, 2):
            t.write(pixels(scene(i)), photometric="rgb", metadata=None, software="SilverFast 8.8")
    came_back(x, today, older)
    js = [(x.jxl, 0), (x.jxl.with_name(f"{x.jxl.stem}_page1.jxl"), 1)]
    assert enc._own_decode(x.tif, js) is False


def test_the_history_where_the_bytes_do_not_tell(lib):
    """The JXL was written again since with nothing changed in it that a TIFF holds."""
    lib.encode("--distance", 0)
    lib.back()
    js = [(lib.jxl, 0)]
    was = enc._file_content_id([lib.jxl])
    tag(lib.jxl, "-XMP-dc:Relation+=jxlphoto-none:x")
    enc._content_id_cache.clear()
    assert enc._file_content_id([lib.jxl]) != was and enc._own_decode(lib.tif, js) is True


# ---- a master that is damaged, and the look ----------------------------------------

def test_a_damaged_master_is_made_again(lib):
    lib.encode("--distance", 0)
    lib.back()
    assert SKIP in lib.encode("--distance", 0, "--sync")
    raw = bytearray(lib.jxl.read_bytes())
    raw[len(raw) * 3 // 4] ^= 0x55
    lib.jxl.write_bytes(raw)
    os.utime(lib.jxl, (time.time() - 3600,) * 2)
    out = lib.encode("--distance", 0, "--sync")
    assert SKIP not in out and common._codesum_problem(enc._G, lib.jxl)[0] == "ok", out[-3000:]


def test_the_look_says_at_once_that_it_changed_since(lib):
    lib.encode("--distance", 0)
    lib.back()
    out = lib.tmp / "look.json"
    said = lib.encode("--distance", 0, "--sync", "--set-aside-look", out)
    assert '"changed_since"' in out.read_text("utf-8") and "decoded from their own JXL" not in said


def test_what_the_scripts_know_is_not_asked_twice(lib, monkeypatch):
    """What it costs: one call of ExifTool for a TIFF of one page, when the marks are read."""
    lib.encode("--distance", 0)
    lib.back()
    marks, calls, real = enc._read_source_markers_batch([lib.jxl]), [], enc._run_exiftool_argfile
    monkeypatch.setattr(enc, "_run_exiftool_argfile", lambda *a, **k: calls.append(a) or real(*a, **k))
    monkeypatch.setattr(enc, "_read_source_markers_batch", lambda *a, **k: pytest.fail("read again"))
    assert enc._own_decode(lib.tif, [(lib.jxl, 0)], marks) is True and len(calls) == 1
