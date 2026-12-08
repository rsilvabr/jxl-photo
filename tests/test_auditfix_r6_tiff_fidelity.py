#!/usr/bin/env python3
"""R6 of the 2026-11-30 audit fixes (2.31.1-dev9): the TIFF that comes back is
the TIFF that went in.

Part A — per page, and the decoder:
  A-023  decoder: a page after the first came back without its IFD tags
  A-024  (resolution 1/1 NONE; Orientation, PageNumber, WhitePoint, X/YPosition
         gone), and a resolution without ResolutionUnit came back "per
         nothing" (TIFF 6.0 says inch). Now each page gets the fixed list of
         the owner's decision #18 from its own JXL; a page whose tags the batch
         read could not read makes the group an error.
  A-032  encoder: every page got page 0's XMP. Now a page's OWN tag 700.
  A-029  encoder: every master of a multi-page TIFF got the ExifIFD of the
         LAST page and IFD0 tags only other pages had. Now its own page's.
  A-034  '%' route: the MIE container wrote the IFD0 OwnerName (Adobe Camera
         Raw's 65000) over the camera's ExifIFD:OwnerName.
  A-031  InteropIndex / InteropVersion / CompressedBitsPerPixel never reached
         the master (exiftool's "unsafe" tags): named now, and the decoder
         gives them back.
  A-033  --matrix: djxl 0.13 ignores --color_space for a lossless master and
         the original ICC was pasted on its pixels (a stop darker, OK). Now an
         error; P-32: --target-icc without --matrix is a usage error (exit 2).
  A-045  a MINISBLACK page of 3/4 samples was archived as "RGB": refused.
  A-064  a lossless encode whose ICC the PNG reader refused never became a
         master: once more without the iCCP, the profile in XMP only.
  A-107  a v2.18 master's CreatorTool holding only the ICC came back as
         "jxl_tiff_decoder": the tag goes.
  #25    the decoder's DEPTH_POLICY default is preserve_original.

Real cjxl/djxl/exiftool; every fixture in a hostile folder (Japanese, [ ], a
space), and every metadata copy in a folder with '%' AND one without (the two
routes differ: _exiftool_source's MIE container).

Pre-fix proof: extract the base commit whole (scripts + jxl_photo_common.py)
into a folder, copy this file into its tests/, run it there (AI_tools plan,
Bloco A).
"""

import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")

ROUTES = {"plain": "250118_吾妻山公園_菜の花 [FINAL] (2)",
          "pct": "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"}


# ----------------------------------------------------------------- helpers
def _folder(tmp_path, route, *parts) -> Path:
    d = tmp_path / ROUTES[route] / "01_Z7"
    for p in parts:
        d = d / p
    d.mkdir(parents=True, exist_ok=True)
    return d


def _env(tmp_path):
    for sub in ("logs", "appdata"):
        (tmp_path / sub).mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
            "APPDATA": str(tmp_path / "appdata"), "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1"}


def _run(tmp_path, script, *args):
    r = subprocess.run([sys.executable, str(REPO / script)] + [str(a) for a in args],
                       env=_env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=900)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def _encode(tmp_path, src, out, distance="0"):
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                   "--distance", distance, "--scan-distance", distance,
                   "--eight-bit-distance", distance, "--workers", "1")
    return rc, log


def _decode(tmp_path, src, out, *extra):
    return _run(tmp_path, "jxl_tiff_decoder.py", src, out, "--mode", "0", "--workers", "1",
                "--no-preview", *extra)


def _exiftool(tmp_path, path, *args):
    """exiftool -j <args> <path> through a UTF-8 argfile (hostile names)."""
    af = tmp_path / "et.args"
    af.write_text("-charset\nfilename=utf8\n-charset\nUTF8\n-j\n"
                  + "".join(f"{a}\n" for a in args) + f"{path}\n", encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", str(af)], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=120)
    return json.loads(r.stdout.decode("utf-8", "replace") or "[{}]")[0]


def _et_write(tmp_path, path, *args):
    af = tmp_path / "etw.args"
    af.write_text("-charset\nfilename=utf8\n-charset\nUTF8\n-overwrite_original\n"
                  + "".join(f"{a}\n" for a in args) + f"{path}\n", encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", str(af)], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=120)
    assert r.returncode == 0, r.stderr


def _pixels(h, w, c=3, seed=0, dtype=np.uint16):
    """Gradient + grain (lesson L5: noise alone falls under the 20 dB check)."""
    rng = np.random.default_rng(seed)
    mx = 65535 if dtype == np.uint16 else 255
    y = np.linspace(0.1, 0.9, h)[:, None, None]
    x = np.linspace(0.0, 0.08, w)[None, :, None]
    a = (y + x) * mx + rng.normal(0, mx * 0.004, (h, w, c))
    a = a.clip(0, mx).astype(dtype)
    return a[:, :, 0] if c == 1 else a


def _ratio(v):
    return v[0] / v[1] if isinstance(v, tuple) else float(v)


def _relation(tmp_path, path):
    rel = _exiftool(tmp_path, path, "-XMP-dc:Relation").get("Relation") or []
    return rel if isinstance(rel, list) else [rel]


# ---------------------------------------------------------- A-023 / A-024
_PAGE_TAGS = (274, 282, 283, 286, 296, 297, 318)


def _page_tag_values(tif_path):
    out = []
    with tifffile.TiffFile(str(tif_path)) as t:
        for p in t.pages:
            d = {}
            for code in _PAGE_TAGS:
                tag = p.tags.get(code)
                if tag is None:
                    continue
                v = tag.value
                if code in (282, 283, 286):
                    v = round(_ratio(v), 6)
                elif code == 318:
                    v = tuple(round(v[i] / v[i + 1], 6) for i in range(0, len(v), 2))
                elif code in (274, 296):
                    v = int(v)
                elif code == 297:
                    v = tuple(int(x) for x in v)
                d[code] = v
            out.append(d)
    return out


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a023_each_page_gets_back_its_own_ifd_tags(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0001 (2).tif"
    with tifffile.TiffWriter(str(tif), byteorder="<") as w:
        for i in range(3):
            w.write(_pixels(48 + i, 40 + i, seed=i), photometric="rgb", metadata=None,
                    software="", resolution=(300 + i, 300 + i), resolutionunit="INCH",
                    extratags=[(274, 3, 1, (1, 6, 8)[i], True), (297, 3, 2, (i, 3), True),
                               (286, 5, 1, (10 + i, 1), True),
                               (318, 5, 2, (3127, 10000, 3290, 10000), True)])
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back, "--depth-policy", "preserve_original")
    assert rc == 0, log
    orig, got = _page_tag_values(tif), _page_tag_values(back / tif.name)
    assert len(got) == 3
    for i in range(3):
        assert got[i] == orig[i], (i, orig[i], got[i])


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a024_a_resolution_without_a_unit_comes_back_in_inches(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0002 (2).tif"
    tifffile.imwrite(str(tif), _pixels(40, 32), photometric="rgb", metadata=None,
                     resolution=(2400, 2400), resolutionunit="INCH")
    _et_write(tmp_path, tif, "-IFD0:ResolutionUnit=")
    with tifffile.TiffFile(str(tif)) as t:
        assert 296 not in t.pages[0].tags
    jxl = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl)[0] == 0
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    from PIL import Image
    with Image.open(str(back / tif.name)) as im:
        assert im.info.get("dpi") == pytest.approx((2400.0, 2400.0))


@real
def test_a023_page_tags_that_could_not_be_read_make_the_group_an_error(tmp_path, monkeypatch):
    import jxl_tiff_decoder as dec
    src = _folder(tmp_path, "plain", "TIFF16")
    tif = src / "DSC_0003 (2).tif"
    tifffile.imwrite(str(tif), _pixels(32, 24), photometric="rgb", metadata=None)
    jxl_dir = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl_dir)[0] == 0
    jxl = jxl_dir / "DSC_0003 (2).jxl"

    def failing_batch(paths, head, label, on_data, on_no_output=None, on_error=None,
                      on_done=None, **k):
        on_error(list(paths), RuntimeError("stalled"))

    monkeypatch.setattr(dec, "_exiftool_batch", failing_batch)
    monkeypatch.setattr(dec, "TEMP_DIR", str(tmp_path))
    groups = dec.collect_multipage_groups([jxl])
    (main, entries), = groups.items()
    out = tmp_path / "out [x]" / "DSC_0003 (2).tif"
    out.parent.mkdir()
    res = dec.convert_multipage_jxl_group(main, entries, out, out)
    assert res[1] == "error", res
    assert "could not be read" in res[2]
    assert not out.exists()


# ---------------------------------------------------------------- A-032
def _xmp_title(title):
    return (b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta '
            b'xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-'
            b'rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/'
            b'elements/1.1/"><dc:title><rdf:Alt><rdf:li xml:lang="x-default">' + title
            + b'</rdf:li></rdf:Alt></dc:title></rdf:Description></rdf:RDF></x:xmpmeta>'
            b'<?xpacket end="w"?>')


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a032_each_page_keeps_its_own_xmp(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0004 (2).tif"
    x0, x1 = _xmp_title(b"PAGE ZERO"), _xmp_title(b"PAGE ONE")
    with tifffile.TiffWriter(str(tif)) as w:
        w.write(_pixels(40, 30), photometric="rgb", metadata=None,
                extratags=[(700, 1, len(x0), x0, True)])
        w.write(_pixels(40, 30, seed=1), photometric="rgb", metadata=None,
                extratags=[(700, 1, len(x1), x1, True)])
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out)
    assert rc == 0, log
    assert _exiftool(tmp_path, out / "DSC_0004 (2).jxl", "-XMP-dc:Title")["Title"] == "PAGE ZERO"
    assert _exiftool(tmp_path, out / "DSC_0004 (2)_page1.jxl",
                     "-XMP-dc:Title")["Title"] == "PAGE ONE"


# ---------------------------------------------------------------- A-029
def _stack_tiff(path, w=32, h=24):
    """A 3-page TIFF whose every page has its OWN ExifIFD (DateTimeOriginal,
    FNumber, UserComment) and Artist (F2-1/p07, written by hand: tifffile
    writes no ExifIFD per page). Page 0 alone has a Make."""
    buf = bytearray(b"II*\x00" + struct.pack("<I", 0))
    prev_next_ptr = 4
    for i in range(3):
        pix = _pixels(h, w, seed=i, dtype=np.uint8).tobytes()
        pix_off = len(buf); buf += pix
        bps_off = len(buf); buf += struct.pack("<HHH", 8, 8, 8)
        dto = f"2020:01:0{i + 1} 10:00:0{i}\x00".encode()
        dto_off = len(buf); buf += dto
        uc = b"ASCII\x00\x00\x00" + f"exif of page {i}".encode()
        uc_off = len(buf); buf += uc
        fn_off = len(buf); buf += struct.pack("<II", 2 + i, 1)
        artist = f"artist {i}\x00".encode()
        art_off = len(buf); buf += artist
        make = b"MAKER ZERO\x00"
        make_off = len(buf); buf += make
        if len(buf) % 2:
            buf += b"\x00"
        exif_entries = [(0x829D, 5, 1, fn_off), (0x9003, 2, len(dto), dto_off),
                        (0x9286, 7, len(uc), uc_off)]
        exif_off = len(buf)
        buf += struct.pack("<H", len(exif_entries))
        for tag, typ, cnt, val in exif_entries:
            buf += struct.pack("<HHII", tag, typ, cnt, val)
        buf += struct.pack("<I", 0)
        entries = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 3, bps_off), (259, 3, 1, 1),
                   (262, 3, 1, 2)]
        if i == 0:
            entries.append((271, 2, len(make), make_off))
        entries += [(273, 4, 1, pix_off), (277, 3, 1, 3), (278, 3, 1, h),
                    (279, 4, 1, w * h * 3), (284, 3, 1, 1), (315, 2, len(artist), art_off),
                    (34665, 4, 1, exif_off)]
        ifd_off = len(buf)
        buf += struct.pack("<H", len(entries))
        for tag, typ, cnt, val in entries:
            if typ == 3 and cnt == 1:
                buf += struct.pack("<HHIHH", tag, typ, cnt, val, 0)
            else:
                buf += struct.pack("<HHII", tag, typ, cnt, val)
        next_ptr = len(buf); buf += struct.pack("<I", 0)
        struct.pack_into("<I", buf, prev_next_ptr, ifd_off)
        prev_next_ptr = next_ptr
    path.write_bytes(bytes(buf))


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a029_each_master_takes_the_exif_of_its_own_page(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "stack (2).tif"
    _stack_tiff(tif)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out)
    assert rc == 0, log
    for i in range(3):
        m = out / ("stack (2).jxl" if i == 0 else f"stack (2)_page{i}.jxl")
        e = _exiftool(tmp_path, m, "-G1", "-ExifIFD:DateTimeOriginal", "-ExifIFD:UserComment",
                      "-ExifIFD:FNumber", "-IFD0:Artist", "-IFD0:Make")
        assert e.get("ExifIFD:DateTimeOriginal") == f"2020:01:0{i + 1} 10:00:0{i}", (i, e)
        assert e.get("ExifIFD:UserComment") == f"exif of page {i}", (i, e)
        assert e.get("IFD0:Artist") == f"artist {i}", (i, e)
        # No IFD0 tag that only another page has (A-029 a.).
        assert ("IFD0:Make" in e) == (i == 0), (i, e)


# ---------------------------------------------------------------- A-034
@real
@pytest.mark.parametrize("pages", [1, 2])
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a034_the_camera_owner_name_survives_the_acr_tag(tmp_path, route, pages):
    src = _folder(tmp_path, route, "TIFF")
    tif = src / "私有タグ [65000] test.tif"
    with tifffile.TiffWriter(str(tif)) as w:
        w.write(_pixels(30, 40), photometric="rgb", metadata=None, software="",
                extratags=[(65000, "s", 0, "ACR Owner", True)])
        if pages == 2:
            w.write(_pixels(30, 40, c=1, seed=2), photometric="minisblack", metadata=None,
                    software="", extratags=[(254, 4, 1, 4, True)])
    _et_write(tmp_path, tif, "-IFD0:Make=NIKON", "-ExifIFD:ExposureTime=0.004")
    _et_write(tmp_path, tif, "-wm", "cg", "-ExifIFD:OwnerName=Camera Owner")
    assert _exiftool(tmp_path, tif, "-G1", "-ExifIFD:OwnerName")["ExifIFD:OwnerName"] == "Camera Owner"
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    m = _exiftool(tmp_path, jxl / (tif.stem + ".jxl"), "-G1", "-ExifIFD:OwnerName", "-IFD0:Make")
    assert m.get("ExifIFD:OwnerName") == "Camera Owner", m
    assert m.get("IFD0:Make") == "NIKON", m
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    b = _exiftool(tmp_path, back / tif.name, "-G1", "-ExifIFD:OwnerName", "-IFD0:Make")
    assert b.get("ExifIFD:OwnerName") == "Camera Owner", b
    with tifffile.TiffFile(str(back / tif.name)) as t:
        assert t.pages[0].tags[65000].value == "ACR Owner"


# ---------------------------------------------------------------- A-031
@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a031_interop_and_compressed_bits_reach_the_master_and_come_back(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0005 (2).tif"
    tifffile.imwrite(str(tif), _pixels(30, 40), photometric="rgb", metadata=None)
    _et_write(tmp_path, tif, "-IFD0:Make=NIKON", "-ExifIFD:CompressedBitsPerPixel=4",
              "-InteropIFD:InteropIndex=R03", "-InteropIFD:InteropVersion=0100")
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    want = {"InteropIFD:InteropIndex": "R03", "InteropIFD:InteropVersion": "0100",
            "ExifIFD:CompressedBitsPerPixel": 4}
    args = ["-G1", "-n"] + [f"-{k}" for k in want]
    assert {k: _exiftool(tmp_path, jxl / (tif.stem + ".jxl"), *args).get(k)
            for k in want} == want
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    assert {k: _exiftool(tmp_path, back / tif.name, *args).get(k) for k in want} == want


# ---------------------------------------------------------------- A-033 / P-32
def _srgb_icc():
    from PIL import ImageCms
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


@real
def test_a033_matrix_on_a_lossless_master_is_an_error_not_a_darker_ok(tmp_path):
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0006 (2).tif"
    tifffile.imwrite(str(tif), _pixels(48, 64), photometric="rgb", metadata=None,
                     iccprofile=_srgb_icc())
    jxl = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl, "0")[0] == 0
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back, "--matrix")
    assert rc != 0, log
    assert "did not decode into the requested linear space" in log
    assert not (back / tif.name).exists()


@real
def test_a033_matrix_on_a_lossy_master_stays_close_to_the_normal_decode(tmp_path):
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0007 (2).tif"
    tifffile.imwrite(str(tif), _pixels(48, 64), photometric="rgb", metadata=None,
                     iccprofile=_srgb_icc())
    jxl = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl, "1")[0] == 0
    rc, log = _decode(tmp_path, jxl, src.parent / "MATRIX", "--matrix")
    assert rc == 0, log
    rc, log = _decode(tmp_path, jxl, src.parent / "NORMAL")
    assert rc == 0, log
    a = tifffile.imread(str(src.parent / "MATRIX" / tif.name)).astype(np.float64)
    b = tifffile.imread(str(src.parent / "NORMAL" / tif.name)).astype(np.float64)
    psnr = 10 * np.log10(65535.0 ** 2 / max(((a - b) ** 2).mean(), 1e-9))
    assert psnr >= 40, psnr


def test_p32_target_icc_without_matrix_is_a_usage_error(tmp_path):
    src = _folder(tmp_path, "plain", "JXL")
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", src, "--mode", "0", "--target-icc", "sRGB")
    assert rc == 2, log
    assert "--target-icc applies only with --matrix" in log


# ---------------------------------------------------------------- A-045
@real
def test_a045_grey_with_two_extra_samples_is_refused(tmp_path):
    src = _folder(tmp_path, "plain", "TIFF16")
    tif = src / "DSC_0008 (2).tif"
    tifffile.imwrite(str(tif), _pixels(30, 20), photometric="minisblack",
                     extrasamples=[0, 0], planarconfig="contig", metadata=None)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out)
    assert rc != 0, log
    assert "MINISBLACK" in log
    assert not list(out.glob("*.jxl")) if out.exists() else True


# ---------------------------------------------------------------- A-064
@real
def test_a064_a_profile_the_png_reader_refuses_still_gives_a_lossless_master(tmp_path):
    from PIL import ImageCms
    lab = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB")).tobytes()
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0009 (2).tif"
    px = _pixels(40, 48)
    tifffile.imwrite(str(tif), px, photometric="rgb", metadata=None, iccprofile=lab)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out, "0")
    assert rc == 0, log
    assert "refused the page's ICC profile" in log
    m = out / "DSC_0009 (2).jxl"
    import base64
    tok = [t for t in _relation(tmp_path, m) if str(t).startswith("jxlphoto-iccprofile:")]
    assert tok and base64.b64decode(tok[0].split(":", 1)[1]) == lab
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, out, back)
    assert rc == 0, log
    assert np.array_equal(tifffile.imread(str(back / tif.name)), px)


# ---------------------------------------------------------------- A-107
@real
def test_a107_a_creator_tool_that_held_only_the_icc_is_removed(tmp_path):
    src = _folder(tmp_path, "plain", "TIFF16")
    tif = src / "DSC_0010 (2).tif"
    tifffile.imwrite(str(tif), _pixels(24, 32), photometric="rgb", metadata=None)
    jxl = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl)[0] == 0
    # A master of v2.18 or older: the profile as "ICC:<base64>" in CreatorTool.
    _et_write(tmp_path, jxl / (tif.stem + ".jxl"),
              "-XMP-xmp:CreatorTool=ICC:" + "QUJD" * 40)
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    assert "CreatorTool" not in _exiftool(tmp_path, back / tif.name, "-XMP-xmp:CreatorTool")


# ---------------------------------------------------------------- #25
def test_decision25_the_decoder_keeps_each_pages_depth_by_default():
    import jxl_tiff_decoder as dec
    import jxl_photo as jp
    assert dec.DEPTH_POLICY == "preserve_original"
    assert jp._CHILD_OPTION_DEFAULTS["jxl_tiff_decoder"]["depth_policy"] == (
        "DEPTH_POLICY", "preserve_original")


@real
def test_decision25_an_8bit_page_comes_back_8bit_by_default(tmp_path):
    src = _folder(tmp_path, "plain", "TIFF16")
    tif = src / "DSC_0011 (2).tif"
    with tifffile.TiffWriter(str(tif)) as w:
        w.write(_pixels(40, 30), photometric="rgb", metadata=None)
        w.write(_pixels(40, 30, seed=3, dtype=np.uint8), photometric="rgb", metadata=None)
    jxl = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl)[0] == 0
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    with tifffile.TiffFile(str(back / tif.name)) as t:
        assert [p.dtype for p in t.pages] == [np.uint16, np.uint8]


# ================================================================ Part B
def _iim_of(tmp_path, *fields):
    """The IIM stream exiftool writes for these IPTC fields (a scratch TIFF's
    tag 33723, read back as stored)."""
    scratch = tmp_path / "iim_scratch.tif"
    tifffile.imwrite(str(scratch), np.zeros((2, 2), np.uint8), metadata=None)
    _et_write(tmp_path, scratch, "-IPTC:CodedCharacterSet=UTF8", *fields)
    return _tag_bytes(scratch, 33723)


def _tag_bytes(path, code, page=0):
    with tifffile.TiffFile(str(path)) as t:
        tag = t.pages[page].tags.get(code)
        if tag is None:
            return None
        t.filehandle.seek(tag.valueoffset)
        return t.filehandle.read(int(tag.valuebytecount))


_BIG_IPTC = ["-IPTC:Writer-Editor=編集者 太郎", "-IPTC:By-lineTitle=写真家"] + [
    f"-IPTC:Keywords=菜の花のキーワード{i:03d}" for i in range(300)]


# ---------------------------------------------------------------- A-030
@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a030_an_iptc_block_over_4kb_rides_whole_and_comes_back(tmp_path, route):
    import jxl_tiff_encoder as enc
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0020 (2).tif"
    tifffile.imwrite(str(tif), _pixels(30, 40), photometric="rgb", metadata=None)
    _et_write(tmp_path, tif, "-IPTC:CodedCharacterSet=UTF8", *_BIG_IPTC)
    iim = _tag_bytes(tif, 33723)
    assert iim and len(iim) > enc.PRIVATE_TAG_MAX_BYTES
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    toks = [t for t in _relation(tmp_path, jxl / (tif.stem + ".jxl"))
            if str(t).startswith("jxlphoto-tifftag:33723:7:")]
    assert toks == [f"jxlphoto-tifftag:33723:7:{iim.hex()}"]
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    assert _tag_bytes(back / tif.name, 33723) == iim
    e = _exiftool(tmp_path, back / tif.name, "-IPTC:Writer-Editor")
    assert e.get("Writer-Editor") == "編集者 太郎", e


def _irb(*resources):
    out = b""
    for rid, data in resources:
        out += b"8BIM" + struct.pack(">H", rid) + b"\x00\x00" + struct.pack(">I", len(data))
        out += data + (b"\x00" if len(data) % 2 else b"")
    return out


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a030_an_iim_only_inside_a_big_photoshop_block_rides_apart(tmp_path, route,
                                                                   monkeypatch):
    """Since round 123 (U-17) a block up to PRIVATE_TAG_BOX_MAX_BYTES rides
    whole in the tag box, its IPTC with it (no 33723 token taken out of it);
    only a block over that limit still sends its IIM apart (lowered here, in
    process)."""
    import jxl_tiff_encoder as enc
    src = _folder(tmp_path, route, "TIFF16")
    iim = _iim_of(tmp_path, "-IPTC:Writer-Editor=編集者 花子", "-IPTC:Keywords=菜の花")
    block = _irb((0x0404, iim), (0x0409, bytes(range(256)) * 24))      # a 6 KB "preview"
    tif = src / "DSC_0021 (2).tif"
    tifffile.imwrite(str(tif), _pixels(30, 40), photometric="rgb", metadata=None,
                     extratags=[(34377, 7, len(block), block, True)])
    monkeypatch.setattr(enc, "PRIVATE_TAG_BOX_MAX_BYTES", len(block) - 1)
    with tifffile.TiffFile(str(tif)) as t:
        tags, _why = enc._private_tiff_tags(t, t.pages[0])
    assert [(c, ty, raw) for c, ty, raw in tags] == [(33723, 7, iim)]
    monkeypatch.undo()
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    assert "carried apart" not in " ".join(log.split()), log[-2000:]
    rel = _relation(tmp_path, jxl / (tif.stem + ".jxl"))
    assert not any(str(t).startswith("jxlphoto-tifftag:") for t in rel), rel
    assert [(c, r) for c, _t, r, _o in enc._tagbox_records(jxl / (tif.stem + ".jxl"))] \
        == [(34377, block)]
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    assert _tag_bytes(back / tif.name, 34377) == block
    assert _tag_bytes(back / tif.name, 33723) is None
    e = _exiftool(tmp_path, back / tif.name, "-IPTC:Writer-Editor")
    assert e.get("Writer-Editor") == "編集者 花子", e


# ---------------------------------------------------------------- #22
_GEO = [(33550, 12, 3, (0.5, 0.25, 0.0)),
        (33922, 12, 6, (0.0, 0.0, 0.0, 139.75, 35.68, 0.0)),
        (34735, 3, 8, (1, 1, 0, 1, 1024, 0, 1, 2)),
        (34737, 2, 0, "WGS 84|"),
        (40001, 5, 2, (1, 3, 22, 7)),
        (40002, 9, 2, (-5, 70000)),
        (40003, 11, 1, (1.5,))]


def _private_values(path):
    with tifffile.TiffFile(str(path)) as t:
        out = {}
        for code, *_ in _GEO:
            tag = t.pages[0].tags.get(code)
            if tag is not None:
                v = tag.value
                out[code] = (int(tag.dtype), tuple(v) if isinstance(v, (tuple, list)) else v)
        return out


@real
@pytest.mark.parametrize("order", ["<", ">"], ids=["II", "MM"])
def test_decision22_numeric_private_tags_come_back_with_their_values(tmp_path, order):
    import jxl_tiff_encoder as enc
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "geo (2).tif"
    with tifffile.TiffWriter(str(tif), byteorder=order) as w:
        w.write(_pixels(30, 40), photometric="rgb", metadata=None,
                extratags=[(c, t, n, v, True) for c, t, n, v in _GEO])
    orig = _private_values(tif)
    assert len(orig) == len(_GEO)
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    want = "II" if order == "<" else "MM"
    toks = [t for t in _relation(tmp_path, jxl / "geo (2).jxl")
            if str(t).startswith("jxlphoto-tifftag:")]
    assert {t.split(":")[1] for t in toks} == {str(c) for c, *_ in _GEO}, toks
    assert all(t.endswith(":" + want) for t in toks if t.split(":")[2] != "2"), toks
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    assert _private_values(back / "geo (2).tif") == orig


@real
def test_decision22_a_pointer_tag_is_left_out_with_an_info_line(tmp_path):
    src = _folder(tmp_path, "plain", "TIFF16")
    tif = src / "kdc (2).tif"
    tifffile.imwrite(str(tif), _pixels(30, 40), photometric="rgb", metadata=None,
                     extratags=[(65024, 4, 1, 8, True), (40005, 3, 1, 7, True)])
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    assert "private tag 65024 points to another place of the file" in " ".join(log.split())
    rel = _relation(tmp_path, jxl / "kdc (2).jxl")
    assert not any(str(t).startswith("jxlphoto-tifftag:65024:") for t in rel), rel
    assert any(str(t).startswith("jxlphoto-tifftag:40005:3:") for t in rel), rel


def test_decision22_a_bad_numeric_token_is_skipped_never_a_failed_decode():
    import jxl_tiff_decoder as dec
    p = dec.TIFFTAG_PREFIX
    assert dec._parse_tifftag(p + "40001:3:00070008:MM") == (40001, 3, (7, 8))
    assert dec._parse_tifftag(p + "40001:3:07000800:II") == (40001, 3, (7, 8))
    assert dec._parse_tifftag(p + "40001:5:0000000100000003:MM") == (40001, 5, (1, 3))
    for bad in ("40001:3:000700:MM",          # half a SHORT
                "40001:3:00070008:XX",        # no byte order
                "40001:3:00070008",           # numeric without one
                "40001:5:00000001:MM",        # half a RATIONAL
                "40001:13:00000008:II",       # a pointer type
                "40001:3:zz:II", "40001", "100:3:0007:II"):
        assert dec._parse_tifftag(p + bad) is None, bad
    # The byte tokens of before: unchanged.
    assert dec._parse_tifftag(p + "35243:7:010203") == (35243, 7, b"\x01\x02\x03")
    # A BigTIFF LONG8 parses, but a classic TIFF cannot hold it: left out.
    assert dec._parse_tifftag(p + "40004:16:0000010000000000:MM") == (40004, 16, (2 ** 40,))


def test_decision22_a_long8_tag_is_not_written_into_a_classic_tiff(monkeypatch):
    import jxl_tiff_decoder as dec
    key = os.path.normcase(str(Path("x [1].jxl")))
    monkeypatch.setitem(dec._tifftags_by_jxl, key, [(40004, 16, (2 ** 40,)),
                                                    (40001, 5, (1, 3, 22, 7)),
                                                    (35243, 7, b"\x01")])
    assert dec._tifftag_extratags(Path("x [1].jxl")) == [
        (40001, 5, 2, (1, 3, 22, 7), True), (35243, 7, 1, b"\x01", True)]


# ---------------------------------------------------------------- A-026
def _c1_tiff(path):
    with tifffile.TiffWriter(str(path)) as w:
        w.write(_pixels(300, 400), photometric="rgb", metadata=None,
                software="Capture One Windows")
        w.write(_pixels(120, 160, seed=4, dtype=np.uint8), photometric="rgb",
                metadata=None, subfiletype=1, software="")


def _wrapper(tmp_path, *args):
    return _run(tmp_path, "jxl_photo.py", *args)


@real
def test_a026_the_capture_one_thumbnail_page_comes_back_rebuilt(tmp_path):
    """photo-backup's command lines (JP-2, JP-10): one JXL carrying the record,
    a TIFF of two pages back, the second 160x120, 8-bit, SubfileType 1."""
    import jxl_photo_common as common
    prefix = getattr(common, "DROPPEDPAGE_PREFIX", "jxlphoto-droppedpage:")
    assert not prefix.startswith("jxlphoto-thumb")      # a thumbnail JXL's mark
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0030 (2).tif"
    _c1_tiff(tif)
    jxl = src.parent / "JXL"
    rc, log = _wrapper(tmp_path, "encode", tif, jxl, "--mode", "0", "--distance", "0.05",
                       "--scan-distance", "0", "--eight-bit-distance", "0", "--effort", "7",
                       "--workers", "1", "--verify-roundtrip")
    assert rc == 0, log
    assert sorted(p.name for p in jxl.glob("*.jxl")) == ["DSC_0030 (2).jxl"]
    # The log file's lines photo-backup counts against the JXLs written.
    logs = "".join(p.read_text(encoding="utf-8", errors="replace")
                   for p in (tmp_path / "logs").rglob("*.log"))
    assert logs.count(">Round-trip verified page") == 1, logs[-3000:]
    rel = _relation(tmp_path, jxl / "DSC_0030 (2).jxl")
    assert "jxlphoto-droppedpage:1:160x120:8:3:1" in rel, rel
    back = src.parent / "BACK"
    rc, log = _wrapper(tmp_path, "decode", jxl, back, "--mode", "0", "--workers", "1",
                       "--depth-policy", "preserve_original", "--no-preview")
    assert rc == 0, log
    with tifffile.TiffFile(str(back / tif.name)) as t:
        pages = [(p.shape, p.dtype, int(p.subfiletype)) for p in t.pages]
    assert pages == [((300, 400, 3), np.uint16, 0), ((120, 160, 3), np.uint8, 1)], pages
    assert not any("droppedpage" in str(v) for v in _relation(tmp_path, back / tif.name))
    # Archived again: the same record, one JXL.
    jxl2 = src.parent / "JXL2"
    rc, log = _wrapper(tmp_path, "encode", back / tif.name, jxl2, "--mode", "0",
                       "--distance", "0.05", "--workers", "1")
    assert rc == 0, log
    assert sorted(p.name for p in jxl2.glob("*.jxl")) == ["DSC_0030 (2).jxl"]
    assert "jxlphoto-droppedpage:1:160x120:8:3:1" in _relation(tmp_path, jxl2 / "DSC_0030 (2).jxl")


@real
def test_a026_thumbnail_mode_include_is_unchanged(tmp_path):
    src = _folder(tmp_path, "plain", "TIFF16")
    tif = src / "DSC_0031 (2).tif"
    _c1_tiff(tif)
    jxl = src.parent / "JXL"
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src, jxl, "--mode", "0", "--distance", "0",
                   "--workers", "1", "--thumbnail-mode", "include")
    assert rc == 0, log
    names = sorted(p.name for p in jxl.glob("*.jxl"))
    assert len(names) == 2, names
    for n in names:
        assert not any("droppedpage" in str(v) for v in _relation(tmp_path, jxl / n))
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back, "--depth-policy", "preserve_original")
    assert rc == 0, log
    with tifffile.TiffFile(str(back / tif.name)) as t:
        assert [(p.shape, int(p.subfiletype)) for p in t.pages] == [
            ((300, 400, 3), 0), ((120, 160, 3), 1)]


# ------------------------------------------- A-026, the review of R6 (Fable)
def _colourful(h, w):
    """Saturated colour bars with a gradient and grain: a wide-gamut profile's
    numbers and their sRGB conversion are far apart on it."""
    rng = np.random.default_rng(7)
    y = np.linspace(0.25, 0.9, h)[:, None]
    bars = np.array([(0.9, 0.2, 0.2), (0.2, 0.85, 0.25), (0.2, 0.3, 0.9), (0.85, 0.8, 0.2)])
    a = bars[(np.arange(w) * len(bars)) // w][None, :, :] * y[:, :, None]
    a = a * 65535 + rng.normal(0, 65535 * 0.004, (h, w, 3))
    return a.clip(0, 65535).astype(np.uint16)


@real
def test_a026_the_rebuilt_page_is_srgb_as_capture_ones_is(tmp_path):
    """The rebuilt page has no ICC tag, so its numbers must be sRGB — what
    Capture One's own thumbnail page holds (measured on real exports) and what
    the decoder's preview page, which it stands in for, has always held. The
    main image's ProPhoto numbers under no profile came out visibly flat."""
    pytest.importorskip("PIL.ImageCms")
    import io
    from PIL import Image, ImageCms
    import jxl_recompressor as rec
    icc = rec._build_matrix_trc_icc(
        "ProPhoto g2.2 (test)", [(0.7347, 0.2653), (0.1596, 0.8404), (0.0366, 0.0001)],
        (0.3457, 0.3585), 563 / 256)
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0032 (2).tif"
    main = _colourful(300, 400)
    with tifffile.TiffWriter(str(tif)) as w:
        w.write(main, photometric="rgb", metadata=None, iccprofile=icc,
                software="Capture One Windows")
        w.write(_pixels(120, 160, seed=4, dtype=np.uint8), photometric="rgb",
                metadata=None, subfiletype=1, software="")
    jxl = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, jxl)
    assert rc == 0, log
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, jxl, back)
    assert rc == 0, log
    with tifffile.TiffFile(str(back / tif.name)) as t:
        assert len(t.pages) == 2
        assert np.array_equal(t.pages[0].asarray(), main)          # the image itself: as it was
        assert 34675 in t.pages[0].tags and 34675 not in t.pages[1].tags
        thumb = t.pages[1].asarray().astype(int)
    assert thumb.shape == (120, 160, 3)
    small = Image.fromarray(np.rint(main / 257).astype(np.uint8)).resize(
        (160, 120), Image.Resampling.LANCZOS)
    own = np.array(small).astype(int)
    srgb = np.array(ImageCms.profileToProfile(
        small, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
        ImageCms.createProfile("sRGB"))).astype(int)
    assert np.abs(own - srgb).mean() > 8          # the two readings really differ here
    assert np.abs(thumb - srgb).mean() < 1.5, (np.abs(thumb - srgb).mean(),
                                               np.abs(thumb - own).mean())


@real
@pytest.mark.parametrize("software, grey", [("", False), ("Capture One Windows", False),
                                            ("Capture One Windows", True)],
                         ids=["plain", "c1", "c1-grey"])
def test_a026_the_decoders_own_preview_is_never_recorded_as_a_page_left_out(tmp_path, software,
                                                                            grey):
    """A TIFF of ONE page, decoded (the decoder appends its JPEG preview) and
    archived again: the master must not name a page the original never had.
    Recorded, every later decode rebuilt it as "the original's thumbnail" in
    place of the preview, even under --no-preview. A GREY image's preview is
    a MINISBLACK JPEG page (the second review: the photometric alone took it
    for a page of the original)."""
    pytest.importorskip("imagecodecs")
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0033 (2).tif"
    px = _pixels(300, 400)
    tifffile.imwrite(str(tif), px[:, :, 0] if grey else px,
                     photometric="minisblack" if grey else "rgb", metadata=None,
                     software=software)
    jxl = src.parent / "JXL"
    assert _encode(tmp_path, src, jxl)[0] == 0
    back = src.parent / "BACK"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl, back, "--mode", "0", "--workers", "1")
    assert rc == 0, log
    with tifffile.TiffFile(str(back / tif.name)) as t:
        first = [(p.shape, int(p.subfiletype), int(p.compression)) for p in t.pages]
    assert len(first) == 2 and first[1][1:] == (1, 7), first     # its own JPEG preview
    jxl2 = src.parent / "JXL2"
    rc, log = _encode(tmp_path, back, jxl2)
    assert rc == 0, log
    assert sorted(p.name for p in jxl2.glob("*.jxl")) == [tif.stem + ".jxl"]
    rel = _relation(tmp_path, jxl2 / (tif.stem + ".jxl"))
    assert not any("droppedpage" in str(v) for v in rel), rel
    # ... so the TIFF comes back as the first decode gave it, and as one page
    # when no preview is asked for.
    back2 = src.parent / "BACK2"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl2, back2, "--mode", "0", "--workers", "1")
    assert rc == 0, log
    with tifffile.TiffFile(str(back2 / tif.name)) as t:
        assert [(p.shape, int(p.subfiletype), int(p.compression)) for p in t.pages] == first
    back3 = src.parent / "BACK3"
    assert _decode(tmp_path, jxl2, back3)[0] == 0                # --no-preview
    with tifffile.TiffFile(str(back3 / tif.name)) as t:
        assert len(t.pages) == 1


def test_a026_a_record_larger_than_the_main_image_is_not_rebuilt(monkeypatch, caplog):
    """A record no thumbnail gives (a damaged token naming a huge page) must
    not be resized to: it is left out with a WARNING, never a failed group."""
    import logging
    import jxl_tiff_decoder as dec
    jxl = Path("吾妻山 [x] 100%off") / "a (2).jxl"
    monkeypatch.setitem(dec._dropped_pages_by_jxl, os.path.normcase(str(jxl)),
                        [(1, 400, 300, 8, 3, 1), (2, 20, 15, 8, 3, 1)])
    monkeypatch.setattr(dec, "THUMBNAIL_HANDLING", "include")
    main = (_pixels(30, 40), 0, False, None, False, 0, False, 16)
    entry = (jxl, 0, False, False, 0, False, 16)
    with caplog.at_level(logging.WARNING, logger=dec.logger.name):
        out = dec._rebuild_dropped_pages([main], [entry], "a (2).jxl")
    assert [(a[0].shape, a[1]) for a in out] == [((15, 20, 3), 2)]
    assert "larger than the main image" in caplog.text