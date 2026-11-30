#!/usr/bin/env python3
"""R7 of the 2026-11-30 audit fixes (2.31.1-dev10): the exports of the
transcoder, the derivatives and the lineage of the recompressor.

  A-025  an 8-bit export with a colour conversion was converted from an 8-bit
         decode in the master's space (up to 19 levels off): from 16 bits now
         (the owner's decision #19).
  #20    (control only, the owner's option A) a JPEG through ImageMagick
         below quality 90 is 4:2:0, djxl's direct JPEG 4:4:4 — unchanged.
  A-035  a lossy JPEG -> JXL lost the IPTC fields the XMP did not hold: the
         encoder's fill (#640) runs on that route too.
  A-036  an upright output kept the EXIF thumbnail lying down and the EXIF
         dimensions of the stored pixels.
  A-037  the transcoder's lossy JXL carries its encode record; an older one
         without it counts as one generation of unknown distance (#24).
  A-038  a derivative of an animation is refused (it kept the first frame).
  A-039  a distance below 0.0001 is recorded without an exponent; the readers
         take the old form too.
  A-046  a caption starting "cjxl d=1 e=7 ..." is the user's text.
  A-040  dc:Relation values come back as the text they were ("1.50", "true").
  #23    a recompression puts the old file's other boxes back (not the ones of
         the old codestream: jbrd, jhgm, jumb), a WARNING per box left out.
  #25    a PNG with no --bit-depth follows the master's depth.
  A-065  /b<depth> (PNG) and /upright (JPEG) in the recipe label, compared
         only when both labels carry them.
  A-109  a grey derivative is labelled GREY_LABEL (not "sRGB"), keeps its grey
  A-110  profile, and a PNG has no date chunks; a re-run leaves it alone.

Real cjxl/djxl/exiftool/magick; every fixture in a hostile folder (Japanese,
[ ], a space), and every path that reaches ExifTool or ImageMagick in a
folder with '%' too.

Pre-fix proof: extract the base commit whole (scripts + jxl_photo_common.py)
into a folder, copy this file into its tests/, run it there (AI_tools plan,
Bloco A). The controls (pass on both sides) are named test_control_*.
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import jxl_photo_common as common          # noqa: E402
import jxl_jpeg_transcoder as tr           # noqa: E402
import jxl_recompressor as rec             # noqa: E402
import jxl_tiff_encoder as enc             # noqa: E402

_TOOLS = ("cjxl", "djxl", "exiftool", "magick")
real = pytest.mark.skipif(any(shutil.which(t) is None for t in _TOOLS),
                          reason="needs cjxl, djxl, exiftool and magick")

ROUTES = {"plain": "250118_吾妻山公園_菜の花 [FINAL] (2)",
          "pct": "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"}
# The grey label (common.GREY_LABEL); spelled out for the pre-fix proof, where
# the base has no such name and the test must fail on the behaviour.
GREY = getattr(common, "GREY_LABEL", "grey")
PROPHOTO = ([(0.7347, 0.2653), (0.1596, 0.8404), (0.0366, 0.0001)], (0.3457, 0.3585))


# ----------------------------------------------------------------- helpers
def _folder(tmp_path, route, *parts) -> Path:
    d = tmp_path / ROUTES[route] / "01_Z7"
    for p in parts:
        d = d / p
    d.mkdir(parents=True, exist_ok=True)
    return d


def _env(tmp_path):
    for sub in ("logs", "appdata", "temp"):
        (tmp_path / sub).mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
            "APPDATA": str(tmp_path / "appdata"), "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1"}


def _run(tmp_path, script, *args, script_dir=None):
    r = subprocess.run([sys.executable, str((script_dir or REPO) / script)]
                       + [str(a) for a in args],
                       env=_env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=900)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def _flat(text):
    return " ".join(text.split())


def _encode(tmp_path, src, out, distance="0"):
    return _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                "--distance", distance, "--scan-distance", distance,
                "--eight-bit-distance", distance, "--workers", "1")


def _transcode(tmp_path, *args):
    return _run(tmp_path, "jxl_jpeg_transcoder.py", *args, "--workers", "1")


def _recompress(tmp_path, *args):
    return _run(tmp_path, "jxl_recompressor.py", *args, "--workers", "1",
                "--no-preflight")


def _argfile(tmp_path, name, lines):
    af = tmp_path / name
    af.write_text("-charset\nfilename=utf8\n-charset\nUTF8\n"
                  + "".join(f"{a}\n" for a in lines), encoding="utf-8")
    return af


def _exiftool(tmp_path, path, *args):
    af = _argfile(tmp_path, "et.args", ["-j", *args, str(path)])
    r = subprocess.run(["exiftool", "-@", str(af)], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=120)
    return json.loads(r.stdout.decode("utf-8", "replace") or "[{}]")[0]


def _exiftool_text(tmp_path, path, tag):
    """One tag as exiftool prints it, list items joined by '@@' — never JSON
    (an argfile line starting with '#' is a comment)."""
    af = _argfile(tmp_path, "et3.args", ["-s3", "-sep", "@@", tag, str(path)])
    r = subprocess.run(["exiftool", "-@", str(af)], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=120)
    return r.stdout.decode("utf-8", "replace").strip()


def _et_write(tmp_path, path, *args):
    af = _argfile(tmp_path, "etw.args", ["-overwrite_original", *args, str(path)])
    r = subprocess.run(["exiftool", "-@", str(af)], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=120)
    assert r.returncode == 0, r.stderr


def _pixels(h, w, c=3, seed=0, dtype=np.uint16):
    """Gradient + grain (lesson L5)."""
    rng = np.random.default_rng(seed)
    mx = 65535 if dtype == np.uint16 else 255
    y = np.linspace(0.1, 0.9, h)[:, None, None]
    x = np.linspace(0.0, 0.08, w)[None, :, None]
    a = (y + x) * mx + rng.normal(0, mx * 0.004, (h, w, c))
    a = a.clip(0, mx).astype(dtype)
    return a[:, :, 0] if c == 1 else a


def _saturated(h=96, w=128, seed=3):
    """16-bit RGB of saturated colours from dark to bright: where a ProPhoto ->
    sRGB conversion of an 8-bit decode loses the most."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0.02, 1.0, w)[None, :]
    rows = []
    for k in range(h):
        hue = k / h
        r = np.clip(np.abs(hue * 6 - 3) - 1, 0, 1)
        g = np.clip(2 - np.abs(hue * 6 - 2), 0, 1)
        b = np.clip(2 - np.abs(hue * 6 - 4), 0, 1)
        rows.append(np.stack([r * v[0], g * v[0], b * v[0]], axis=-1))
    a = np.stack(rows) * 65535 + rng.normal(0, 40, (h, w, 3))
    return a.clip(0, 65535).astype(np.uint16)


def _prophoto_icc() -> bytes:
    return rec._build_matrix_trc_icc("ProPhoto g2.2 (test)", PROPHOTO[0], PROPHOTO[1], 563 / 256)


def _read_image(path) -> np.ndarray:
    """Pixels of a PNG/JPEG as decoded by ImageMagick (raw RGB of its depth)."""
    r = subprocess.run(["magick", str(path), "-depth", "8", "rgb:-"], capture_output=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr
    return np.frombuffer(r.stdout, dtype=np.uint8).astype(int)


def _png_chunks(path):
    data = Path(path).read_bytes()
    i, out = 8, []
    while i + 8 <= len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        name = data[i + 4:i + 8].decode("latin-1")
        body = data[i + 8:i + 8 + n]
        out.append((name, body[:16]))
        i += 12 + n
    return out


def _png_depth(path) -> int:
    return Path(path).read_bytes()[24]


def _boxes(path):
    data = Path(path).read_bytes()
    i, out = 0, []
    while i + 8 <= len(data):
        size, typ = struct.unpack(">I4s", data[i:i + 8])
        hdr = 8
        if size == 1:
            size, hdr = struct.unpack(">Q", data[i + 8:i + 16])[0], 16
        elif size == 0:
            size = len(data) - i
        out.append((typ, data[i:i + size]))
        i += size
    return out


def _derived_label(tmp_path, path):
    rel = _exiftool(tmp_path, path, "-XMP-dc:Relation").get("Relation") or []
    rel = rel if isinstance(rel, list) else [rel]
    return [str(t)[len("jxlphoto-derived:"):] for t in rel
            if str(t).startswith("jxlphoto-derived:")]


def _prophoto_master(tmp_path, route, name="DSC_0031 (2).tif", distance="0"):
    """A 16-bit ProPhoto TIFF of saturated colours and its master."""
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / name
    tifffile.imwrite(str(tif), _saturated(), photometric="rgb", metadata=None,
                     iccprofile=_prophoto_icc())
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out, distance)
    assert rc == 0, log[-3000:]
    jxl = out / (Path(name).stem + ".jxl")
    assert jxl.exists(), log[-3000:]
    return tif, jxl


# ================================================== item 1 — A-025 (#19)
def _reference_8bit(tmp_path, tif, fmt, quality=None):
    """The independent conversion: ImageMagick at 16 bits from the TIFF (the
    master is lossless: the same pixels), its profile assigned explicitly,
    to the transcoder's sRGB profile, quantized to 8 bits at the end."""
    ref = tmp_path / ("ref." + fmt)
    icc = tmp_path / "pro.icc"
    icc.write_bytes(_prophoto_icc())
    cmd = ["magick", str(tif), "+profile", "*", "-profile", str(icc),
           "-profile", tr._get_srgb_icc_path(), "-depth", "8"]
    if quality:
        cmd += ["-quality", str(quality)]
    r = subprocess.run(cmd + [str(ref)], capture_output=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return ref


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a025_an_8bit_png_with_a_colour_conversion_is_converted_from_16_bits(tmp_path, route):
    tif, jxl = _prophoto_master(tmp_path, route)
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "png", "--bit-depth", "8", "--to-srgb")
    assert rc == 0, log[-3000:]
    out = jxl.with_suffix(".png")
    assert out.exists() and _png_depth(out) == 8, log[-3000:]
    diff = np.abs(_read_image(out) - _read_image(_reference_8bit(tmp_path, tif, "png")))
    assert diff.max() <= 1, f"max {diff.max()}, >=2 in {np.mean(diff >= 2):.2%}"


@real
def test_a025_an_8bit_jpeg_with_a_colour_conversion_is_converted_from_16_bits(tmp_path):
    tif, jxl = _prophoto_master(tmp_path, "pct")
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "jpeg", "--quality", "95", "--to-srgb")
    assert rc == 0, log[-3000:]
    out = jxl.with_suffix(".jpg")
    assert out.exists(), log[-3000:]
    ref = _reference_8bit(tmp_path, tif, "jpg", quality=95)
    diff = np.abs(_read_image(out) - _read_image(ref))
    assert diff.max() <= 1, f"max {diff.max()}, >=2 in {np.mean(diff >= 2):.2%}"


# ================================================ item 2 — #20 (controls)
def _sampling(path) -> str:
    r = subprocess.run(["magick", "identify", "-format", "%[jpeg:sampling-factor]",
                        str(path)], capture_output=True, timeout=60)
    return r.stdout.decode().strip()


@real
def test_control_a_jpeg_through_imagemagick_below_q90_is_420_and_djxl_is_444(tmp_path):
    _tif, jxl = _prophoto_master(tmp_path, "pct")
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "jpeg", "--quality", "80", "--to-srgb")
    assert rc == 0, log[-3000:]
    assert _sampling(jxl.with_suffix(".jpg")).startswith("2x2"), _sampling(jxl.with_suffix(".jpg"))
    jxl.with_suffix(".jpg").unlink()
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "jpeg", "--quality", "80")
    assert rc == 0, log[-3000:]
    assert _sampling(jxl.with_suffix(".jpg")).startswith("1x1"), _sampling(jxl.with_suffix(".jpg"))


# ==================================================== item 3 — A-035
_CAPTION = "吾妻山公園の菜の花 [FINAL] 100%"
_KEYWORDS = ["菜の花", "吾妻山"]
_BYLINE = "山田 太郎"


def _iptc_only_jpeg(tmp_path, folder, name="DSC_0001 (2).jpg"):
    jpg = folder / name
    r = subprocess.run(["magick", "-size", "96x64", "gradient:orange-navy", "-quality", "92",
                        str(tmp_path / "plain.jpg")], capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr
    shutil.copyfile(tmp_path / "plain.jpg", jpg)
    _et_write(tmp_path, jpg, "-IPTC:CodedCharacterSet=UTF8",
              f"-IPTC:Caption-Abstract={_CAPTION}",
              *[f"-IPTC:Keywords={k}" for k in _KEYWORDS], f"-IPTC:By-line={_BYLINE}")
    got = _exiftool(tmp_path, jpg, "-XMP:all", "-IPTC:Caption-Abstract")
    assert got.get("Caption-Abstract") == _CAPTION
    assert not any(k.startswith("Description") or k == "Subject" for k in got), got
    return jpg


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a035_a_lossy_jpeg_to_jxl_keeps_its_iptc_fields_in_the_xmp(tmp_path, route):
    d = _folder(tmp_path, route, "JPG")
    jpg = _iptc_only_jpeg(tmp_path, d)
    rc, log = _transcode(tmp_path, jpg, "--force-convert", "--mode", "0", "--distance", "1",
                         "--delete-source", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    jxl = d / "DSC_0001 (2).jxl"
    assert jxl.exists(), log[-3000:]
    xmp = _exiftool(tmp_path, jxl, "-XMP-dc:Description", "-XMP-dc:Subject",
                    "-XMP-dc:Creator")
    assert xmp.get("Description") == _CAPTION, xmp
    subj = xmp.get("Subject")
    assert (subj if isinstance(subj, list) else [subj]) == _KEYWORDS, xmp
    assert xmp.get("Creator") == _BYLINE, xmp


@real
def test_a035_the_xmp_already_there_wins(tmp_path):
    d = _folder(tmp_path, "pct", "JPG")
    jpg = _iptc_only_jpeg(tmp_path, d)
    _et_write(tmp_path, jpg, "-XMP-dc:Description=the XMP's own caption")
    rc, log = _transcode(tmp_path, jpg, "--force-convert", "--mode", "0", "--distance", "1")
    assert rc == 0, log[-3000:]
    xmp = _exiftool(tmp_path, d / "DSC_0001 (2).jxl", "-XMP-dc:Description", "-XMP-dc:Creator")
    assert xmp.get("Description") == "the XMP's own caption", xmp
    assert xmp.get("Creator") == _BYLINE, xmp


def test_a035_iptc_segments_are_found_in_python(tmp_path):
    p = tmp_path / ROUTES["plain"]
    p.mkdir(parents=True)
    plain = p / "x.jpg"
    plain.write_bytes(tr._IPTC_CARRIER_JPEG)
    assert tr._jpeg_iptc_segments(plain) == []


# ==================================================== item 4 — A-036
def _rotated_jpeg(tmp_path, folder):
    """A 640x480 stored JPEG, EXIF Orientation 6, a 160x120 IFD1 thumbnail,
    ExifImageWidth/Height of the stored pixels; and its lossy JXL."""
    jpg = folder / "DSC_0006 (2).jpg"
    th = tmp_path / "th.jpg"
    for cmd in (["magick", "-size", "640x480", "gradient:red-blue", "-quality", "90",
                 str(tmp_path / "o.jpg")],
                ["magick", "-size", "160x120", "xc:green", str(th)]):
        assert subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0
    shutil.copyfile(tmp_path / "o.jpg", jpg)
    _et_write(tmp_path, jpg, "-Orientation#=6", "-ExifImageWidth=640",
              "-ExifImageHeight=480", f"-ThumbnailImage<={th}")
    rc, log = _transcode(tmp_path, jpg, "--force-convert", "--mode", "0", "--distance", "1")
    assert rc == 0, log[-3000:]
    jxl = folder / "DSC_0006 (2).jxl"
    assert jxl.exists()
    jpg.unlink()                           # the decode writes its JPEG there
    return jxl


def _exif_shape(tmp_path, path):
    e = _exiftool(tmp_path, path, "-IFD0:Orientation#", "-ExifIFD:ExifImageWidth",
                  "-ExifIFD:ExifImageHeight", "-IFD1:ThumbnailLength")
    return (e.get("Orientation"), e.get("ExifImageWidth"), e.get("ExifImageHeight"),
            e.get("ThumbnailLength"))


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
@pytest.mark.parametrize("fmt", ["png", "jpeg"])
def test_a036_an_upright_output_drops_the_lying_thumbnail_and_swaps_the_size(
        tmp_path, route, fmt):
    d = _folder(tmp_path, route, "JPG")
    jxl = _rotated_jpeg(tmp_path, d)
    extra = (["--format", "png", "--bit-depth", "16"] if fmt == "png"
             else ["--format", "jpeg", "--jpeg-orientation", "upright"])
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0", *extra)
    assert rc == 0, log[-3000:]
    out = jxl.with_suffix(".png" if fmt == "png" else ".jpg")
    assert _exif_shape(tmp_path, out) == (1, 480, 640, None), _exif_shape(tmp_path, out)


@real
def test_control_a_jpeg_in_its_stored_orientation_keeps_its_thumbnail_and_size(tmp_path):
    d = _folder(tmp_path, "pct", "JPG")
    jxl = _rotated_jpeg(tmp_path, d)
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "jpeg")
    assert rc == 0, log[-3000:]
    o, w, h, th = _exif_shape(tmp_path, jxl.with_suffix(".jpg"))
    assert (o, w, h) == (6, 640, 480) and th, (o, w, h, th)


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a036_the_recompressor_and_the_decoder_follow_the_upright_pixels(tmp_path, route):
    d = _folder(tmp_path, route, "JPG")
    jxl = _rotated_jpeg(tmp_path, d)
    out = d.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "convert", "--on-unknown", "convert",
                          "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    re_jxl = out / jxl.name
    assert re_jxl.exists(), log[-3000:]
    assert _exif_shape(tmp_path, re_jxl) == (1, 480, 640, None), _exif_shape(tmp_path, re_jxl)
    back = d.parent / "TIFF_back"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl, back, "--mode", "0", "--workers", "1",
                   "--no-preview")
    assert rc == 0, log[-3000:]
    o, w, h, _th = _exif_shape(tmp_path, back / (jxl.stem + ".tif"))
    assert (o, w, h) == (1, 480, 640), (o, w, h)


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a036_a_jpeg_in_its_stored_order_from_a_recompressed_copy_keeps_the_stored_size(
        tmp_path, route):
    """Review of R7: the recompressed copy is upright and its EXIF sizes are
    now the upright image's; the JPEG the transcoder turns back into the
    stored order (the default) carried them as they were — 640x480 pixels,
    Orientation 6, ExifImageWidth 480."""
    d = _folder(tmp_path, route, "JPG")
    jxl = _rotated_jpeg(tmp_path, d)
    out = d.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "convert", "--on-unknown", "convert",
                          "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    re_jxl = out / jxl.name
    assert _exif_shape(tmp_path, re_jxl)[:3] == (1, 480, 640), _exif_shape(tmp_path, re_jxl)
    rc, log = _transcode(tmp_path, re_jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "jpeg")
    assert rc == 0, log[-3000:]
    jpg = re_jxl.with_suffix(".jpg")
    size = _exiftool(tmp_path, jpg, "-File:ImageWidth", "-File:ImageHeight")
    assert (size.get("ImageWidth"), size.get("ImageHeight")) == (640, 480), size
    assert _exif_shape(tmp_path, jpg)[:3] == (6, 640, 480), _exif_shape(tmp_path, jpg)


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a036_a_resized_jpeg_in_its_stored_order_from_a_recompressed_copy_has_its_own_size(
        tmp_path, route):
    """Second review of R7: the resized JPEG writes its own sizes (320x240,
    the stored order); the swap of the copied tags — the master's full size —
    was written over them: 320x240 pixels, ExifImageWidth 640."""
    d = _folder(tmp_path, route, "JPG")
    jxl = _rotated_jpeg(tmp_path, d)
    out = d.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "convert", "--on-unknown", "convert",
                          "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    re_jxl = out / jxl.name
    rc, log = _transcode(tmp_path, re_jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "jpeg", "--resize-long", "320")
    assert rc == 0, log[-3000:]
    jpg = re_jxl.with_suffix(".jpg")
    size = _exiftool(tmp_path, jpg, "-File:ImageWidth", "-File:ImageHeight")
    assert (size.get("ImageWidth"), size.get("ImageHeight")) == (320, 240), size
    assert _exif_shape(tmp_path, jpg)[:3] == (6, 320, 240), _exif_shape(tmp_path, jpg)


# ==================================================== item 5 — A-037 (#24)
def _lossy_jxl_of_a_jpeg(tmp_path, d, name="DSC_0007 (2).jpg", script_dir=None):
    jpg = d / name
    made = tmp_path / "made.jpg"           # ImageMagick formats a '%' in a name it writes
    assert subprocess.run(["magick", "-size", "120x80", "gradient:teal-maroon", "-quality",
                           "92", str(made)], capture_output=True, timeout=60).returncode == 0
    shutil.copyfile(made, jpg)
    rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", jpg, "--force-convert", "--mode", "0",
                   "--distance", "1", "--workers", "1", script_dir=script_dir)
    assert rc == 0, log[-3000:]
    return jpg.with_suffix(".jxl")


@real
def test_a037_the_transcoders_lossy_jxl_carries_its_encode_record(tmp_path):
    d = _folder(tmp_path, "pct", "JPG")
    jxl = _lossy_jxl_of_a_jpeg(tmp_path, d)
    hist = _exiftool(tmp_path, jxl, "-XMP-xmpMM:HistoryParameters").get("HistoryParameters")
    assert common._history_record(hist) == "gen=1 | cjxl d=1.0 e=7", hist


@real
def test_a037_a_recompression_of_it_meets_the_regeneration_guard(tmp_path):
    d = _folder(tmp_path, "pct", "JPG")
    jxl = _lossy_jxl_of_a_jpeg(tmp_path, d)
    out = d.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "skip", "--on-unknown", "convert")
    assert not (out / jxl.name).exists(), "recompressed with no guard | " + log[-3000:]
    assert "SKIP" in log and "--on-regeneration" in log, log[-3000:]


def _strip_record(tmp_path, jxl):
    """The History entry of the transcoder as versions before 2.31.1-dev10
    wrote it: the same entry without its record."""
    hist = _exiftool(tmp_path, jxl, "-XMP-xmpMM:HistoryParameters").get("HistoryParameters")
    hist = hist if isinstance(hist, list) else [hist]
    assert hist and str(hist[-1]).startswith("jxl_jpeg_transcoder: from image/jpeg to image/jxl")
    # Two commands: a list cleared and appended to in ONE command keeps what
    # the file holds (_collapse_list_reset).
    _et_write(tmp_path, jxl, "-XMP-xmpMM:History=")
    _et_write(tmp_path, jxl, "-XMP-xmpMM:History+={Action=converted,"
              "Parameters=jxl_jpeg_transcoder: from image/jpeg to image/jxl}")
    hist = _exiftool(tmp_path, jxl, "-XMP-xmpMM:HistoryParameters").get("HistoryParameters")
    assert common._history_record(hist) == "", hist


@real
def test_a037_an_older_lossy_jxl_without_a_record_counts_one_generation(tmp_path):
    d = _folder(tmp_path, "pct", "JPG")
    jxl = _lossy_jxl_of_a_jpeg(tmp_path, d)
    _strip_record(tmp_path, jxl)
    out = d.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "skip", "--on-unknown", "convert")
    assert not (out / jxl.name).exists(), "recompressed with no guard | " + log[-3000:]
    # Without the guard, the record written does not start at gen=1.
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "convert", "--on-unknown", "convert",
                          "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    hist = _exiftool(tmp_path, out / jxl.name,
                     "-XMP-xmpMM:HistoryParameters").get("HistoryParameters")
    assert common._history_record(hist) == "gen=2 | cjxl d=2.0 e=7", hist


@real
def test_a037_a_jxl_of_the_dev9_transcoder_counts_one_generation(tmp_path):
    """The fixture made by the previous version itself (git archive of the tag)."""
    if shutil.which("git") is None:
        pytest.skip("needs git")
    old = tmp_path / "dev9"
    old.mkdir()
    tar = tmp_path / "dev9.tar"
    r = subprocess.run(["git", "-C", str(REPO), "archive", "-o", str(tar), "v2.31.1-dev9",
                        "jxl_jpeg_transcoder.py", "jxl_photo_common.py"],
                       capture_output=True, timeout=120)
    if r.returncode != 0:
        pytest.skip("the tag v2.31.1-dev9 is not in this checkout")
    subprocess.run(["tar", "-xf", str(tar), "-C", str(old)], check=True, timeout=120)
    d = _folder(tmp_path, "pct", "JPG")
    jxl = _lossy_jxl_of_a_jpeg(tmp_path, d, script_dir=old)
    hist = _exiftool(tmp_path, jxl, "-XMP-xmpMM:HistoryParameters").get("HistoryParameters")
    assert common._history_record(hist) == "", hist
    out = d.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "2",
                          "--on-regeneration", "skip", "--on-unknown", "convert")
    assert not (out / jxl.name).exists(), "recompressed with no guard | " + log[-3000:]


def test_a037_the_rule_is_pure():
    rel = ["jxlphoto-src:abc", "jxlphoto-origin:jpeg"]
    entry = "jxl_jpeg_transcoder: from image/jpeg to image/jxl"
    assert rec._transcoder_unrecorded(rel, [entry])
    assert rec._transcoder_unrecorded(rel, entry)
    assert not rec._transcoder_unrecorded(["jxlphoto-origin:jpeg"], [entry])
    assert not rec._transcoder_unrecorded(rel, ["jxl_tiff_encoder: from image/tiff to image/jxl"])
    assert rec._regeneration_action(0, 1.0, "jpeg", 1) == rec.ON_REGENERATION
    assert rec._regeneration_action(0, 1.0, "png16", 1) is None


# ==================================================== item 6 — A-038
def _animation(tmp_path, folder):
    frames = []
    for i, col in enumerate(("red", "blue")):
        f = tmp_path / f"f{i}.png"
        assert subprocess.run(["magick", "-size", "64x48", f"xc:{col}", str(f)],
                              capture_output=True, timeout=60).returncode == 0
        frames.append(str(f))
    apng = tmp_path / "anim.gif"           # ImageMagick writes a GIF animation itself
    assert subprocess.run(["magick", "-delay", "20", *frames, str(apng)],
                          capture_output=True, timeout=60).returncode == 0
    jxl = folder / "anim 2 frames.jxl"
    made = tmp_path / "anim.jxl"
    r = subprocess.run(["cjxl", str(apng), str(made), "-d", "1", "--container=1"],
                       capture_output=True, timeout=120)
    assert r.returncode == 0, r.stderr
    shutil.copyfile(made, jxl)
    if shutil.which("jxlinfo"):
        info = subprocess.run(["jxlinfo", str(made)], capture_output=True, timeout=60)
        assert b"animation" in info.stdout, info.stdout
    return jxl


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a038_a_derivative_of_an_animation_is_refused(tmp_path, route):
    d = _folder(tmp_path, route, "ANIM")
    jxl = _animation(tmp_path, d)
    out = d.parent / "sRGB_JXL"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--output-icc", "sRGB",
                          "--distance", "1")
    assert not (out / jxl.name).exists(), log[-3000:]
    assert "an animation" in _flat(log) and "ERROR" in log, log[-3000:]
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "png", "--to-srgb")
    assert not jxl.with_suffix(".png").exists(), log[-3000:]
    assert "an animation" in _flat(log), log[-3000:]


# ==================================================== item 7 — A-046, A-039
def test_a046_a_caption_starting_like_a_record_is_the_users_text():
    caption = "cjxl d=1 e=7 was my export setting"
    assert common._strip_encode_params(caption) == (caption, 0)
    assert common._reconcile_gen(caption) == (0, 0, 0)
    assert enc._chain_max_distance([caption]) is None
    assert common._strip_encode_params(caption + " | gen=1 | cjxl d=0.1 e=7") == (caption, 0)
    # A segment that IS only a malformed entry stays "cannot tell" (R2-S1).
    assert enc._chain_max_distance(["x | gen=1 | cjxl d=1.2.3 e=7"]) is False
    assert enc._chain_max_distance(["gen=1 | cjxl d=abc e=7"]) is False


def test_a039_a_tiny_distance_is_written_without_an_exponent_and_read_in_both_forms():
    record = common._append_encode_entry("", 1e-05, 7)[0]
    assert record == "gen=1 | cjxl d=0.00001 e=7"
    assert common._history_record(["x | " + record]) == record
    assert common._history_record(["x | gen=1 | cjxl d=1e-05 e=7"]) == "gen=1 | cjxl d=1e-05 e=7"
    assert enc._chain_max_distance(["gen=1 | cjxl d=1e-05 e=7"]) == 1e-05
    assert common._reconcile_gen("gen=1 | cjxl d=1e-05 e=7 | cjxl d=1 e=7")[2] == 2
    assert common._append_encode_entry("gen=1 | cjxl d=1e-05 e=7", 1.0, 7)[0] == \
        "gen=2 | cjxl d=0.00001 e=7 | cjxl d=1.0 e=7"
    # Nothing else changes form.
    assert common._append_encode_entry("", 0.1, 7)[0] == "gen=1 | cjxl d=0.1 e=7"
    assert common._append_encode_entry("", 0, 7)[0] == "gen=0 | cjxl d=0 e=7"


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a046_the_caption_survives_and_the_first_recompression_is_one(tmp_path, route):
    caption = "cjxl d=1 e=7 was my export setting"
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0046 (2).tif"
    tifffile.imwrite(str(tif), _pixels(48, 64), photometric="rgb", metadata=None)
    _et_write(tmp_path, tif, f"-XMP-dc:Description={caption}")
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out, "0.1")
    assert rc == 0, log[-3000:]
    jxl = out / "DSC_0046 (2).jxl"
    got = _exiftool(tmp_path, jxl, "-XMP-dc:Description", "-XMP-xmpMM:HistoryParameters")
    assert got.get("Description") == caption, got
    assert common._history_record(got.get("HistoryParameters")) == "gen=1 | cjxl d=0.1 e=7"
    re_out = src.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, re_out, "--mode", "0", "--distance", "1",
                          "--on-regeneration", "skip", "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    assert "RECOMPRESS" in log and (re_out / jxl.name).exists(), log[-3000:]
    got = _exiftool(tmp_path, re_out / jxl.name, "-XMP-dc:Description",
                    "-XMP-xmpMM:HistoryParameters")
    assert got.get("Description") == caption, got
    assert common._history_record(got.get("HistoryParameters")) == \
        "gen=2 | cjxl d=0.1 e=7 | cjxl d=1.0 e=7", got


# ==================================================== item 8 — A-040
_VALUES = ["1.50", "1e3", "007", "true", "True", "null"]


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_a040_relation_values_come_back_as_the_text_they_were(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0040 (2).tif"
    tifffile.imwrite(str(tif), _pixels(40, 48), photometric="rgb", metadata=None)
    _et_write(tmp_path, tif, *[f"-XMP-dc:Relation+={v}" for v in _VALUES])
    assert _exiftool_text(tmp_path, tif, "-XMP-dc:Relation").split("@@") == _VALUES
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out)
    assert rc == 0, log[-3000:]
    jxl = out / "DSC_0040 (2).jxl"
    got = [v for v in _exiftool_text(tmp_path, jxl, "-XMP-dc:Relation").split("@@")
           if not v.startswith("jxlphoto-")]
    assert got == _VALUES, got
    back = src.parent / "BACK"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl, back, "--mode", "0", "--workers", "1",
                   "--no-preview")
    assert rc == 0, log[-3000:]
    got = [v for v in _exiftool_text(tmp_path, back / tif.name, "-XMP-dc:Relation").split("@@")
           if not v.startswith("jxlphoto-")]
    assert got == _VALUES, got


def test_a040_the_reader_keeps_the_text():
    data = common._json_text('[{"Relation": [1.50, 1e3, "007", true, false, null, 3]}]')
    assert [common._json_word(v) for v in data[0]["Relation"]] == \
        ["1.50", "1e3", "007", "true", "false", "null", "3"]


# ==================================================== item 9 — #23
def _box(typ: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


_FOREIGN_UUID = bytes.fromhex("0123456789abcdef0123456789abcdef") + "他社のデータ".encode()


def _c2pa_jumb() -> bytes:
    """A small well-formed JUMBF superbox (a C2PA manifest store's shape):
    ExifTool reads it without an error, as it reads a real one."""
    jumd = _box(b"jumd", bytes.fromhex("6332706100110010800000AA00389B71") + b"\x03c2pa\x00")
    in_d = _box(b"jumd", bytes.fromhex("6a736f6e00110010800000AA00389B71") + b"\x03m.json\x00")
    return _box(b"jumb", jumd + _box(b"jumb", in_d + _box(b"json", b'{"a":1}')))


def _master_with_foreign_boxes(tmp_path, route):
    src = _folder(tmp_path, route, "TIFF16")
    tif = src / "DSC_0023 (2).tif"
    tifffile.imwrite(str(tif), _pixels(48, 64), photometric="rgb", metadata=None)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out, "0.1")
    assert rc == 0, log[-3000:]
    jxl = out / "DSC_0023 (2).jxl"
    data = jxl.read_bytes() + _box(b"uuid", _FOREIGN_UUID) + _c2pa_jumb()
    jxl.write_bytes(data)
    assert rec._verify_jxl_integrity(jxl)
    return jxl


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_23_a_recompression_puts_another_programs_box_back(tmp_path, route):
    jxl = _master_with_foreign_boxes(tmp_path, route)
    out = jxl.parent.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "1",
                          "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    new = out / jxl.name
    assert new.exists(), log[-3000:]
    boxes = _boxes(new)
    uuids = [b for t, b in boxes if t == b"uuid"]
    assert _box(b"uuid", _FOREIGN_UUID) in uuids, [t for t, _b in boxes]
    assert b"jumb" not in _inner_types(new), _inner_types(new)
    assert "box 'jumb'" in _flat(log) and "WARNING" in log, log[-3000:]
    assert rec._verify_jxl_integrity(new)
    types = [t for t, _b in boxes]
    assert types.index(b"Exif") < types.index(b"xml "), types          # #561
    r = subprocess.run(["djxl", str(new), str(tmp_path / "chk.png")], capture_output=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr


def _inner_types(path):
    """The type of every box, a `brob` by the box it holds: cjxl copies a JXL
    input's jumb and jhgm into its output as brob boxes."""
    return [raw[8:12] if typ == b"brob" else typ for typ, raw in _boxes(path)]


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
def test_23_the_old_codestreams_boxes_are_out_of_the_new_file_not_only_uncarried(
        tmp_path, route):
    """Review of R7: cjxl copies the jumb and the jhgm of a JXL input itself,
    as brob boxes — the WARNING said "left out" and both were in the new file
    (the first test read the box types, where they are `brob`)."""
    jxl = _master_with_foreign_boxes(tmp_path, route)
    jxl.write_bytes(jxl.read_bytes() + _box(b"jhgm", b"\x00" * 40))
    assert rec._verify_jxl_integrity(jxl)
    out = jxl.parent.parent / "JXL_re"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "1",
                          "--no-keep-smaller")
    assert rc == 0, log[-3000:]
    new = out / jxl.name
    assert new.exists(), log[-3000:]
    inner = _inner_types(new)
    assert b"jumb" not in inner and b"jhgm" not in inner, inner
    assert "box 'jumb'" in _flat(log) and "box 'jhgm'" in _flat(log), log[-3000:]
    assert _box(b"uuid", _FOREIGN_UUID) in [b for _t, b in _boxes(new)], inner
    assert inner.index(b"Exif") < inner.index(b"xml "), inner              # #561
    assert rec._verify_jxl_integrity(new)
    r = subprocess.run(["djxl", str(new), str(tmp_path / "chk.png")], capture_output=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr


@real
def test_23_a_source_whose_boxes_stop_early_says_what_is_not_carried(tmp_path):
    """A malformed header ends the walk of the source's boxes: what follows
    is not carried, and the log says so (a box never goes missing in silence)."""
    import logging
    jxl = _master_with_foreign_boxes(tmp_path, "pct")
    clean = jxl.read_bytes()
    dst = jxl.with_name("new (2).jxl")
    # The "new encode": the master without the two foreign boxes.
    dst.write_bytes(b"".join(raw for typ, raw in _boxes(jxl) if typ not in (b"uuid", b"jumb")))
    assert _box(b"uuid", _FOREIGN_UUID) not in [b for _t, b in _boxes(dst)]
    jxl.write_bytes(clean + struct.pack(">I4s", 5, b"abcd") + b"x" * 30)
    seen = []

    class _Keep(logging.Handler):
        def emit(self, record):
            seen.append(record.getMessage())

    handler = _Keep(level=logging.WARNING)
    rec.logger.addHandler(handler)
    try:
        rec._carry_source_boxes(jxl, dst)
    finally:
        rec.logger.removeHandler(handler)
    assert any("could be read up to byte" in m and jxl.name in m for m in seen), seen
    assert rec._verify_jxl_integrity(dst)
    assert _box(b"uuid", _FOREIGN_UUID) in [b for _t, b in _boxes(dst)]


@real
def test_23_a_derivative_takes_no_other_box_and_says_so(tmp_path):
    jxl = _master_with_foreign_boxes(tmp_path, "pct")
    out = jxl.parent.parent / "sRGB_JXL"
    rc, log = _recompress(tmp_path, jxl, out, "--mode", "0", "--distance", "1",
                          "--output-icc", "sRGB")
    assert rc == 0, log[-3000:]
    new = out / jxl.name
    assert new.exists(), log[-3000:]
    assert not [b for t, b in _boxes(new) if t == b"uuid" and _FOREIGN_UUID in b]
    assert "box 'uuid'" in _flat(log) and "box 'jumb'" in _flat(log), log[-3000:]


# ==================================================== item 10 — #25
@real
@pytest.mark.parametrize("bits", [8, 16])
def test_25_a_png_follows_the_masters_depth(tmp_path, bits):
    src = _folder(tmp_path, "pct", f"TIFF{bits}")
    tif = src / "DSC_0025 (2).tif"
    dt = np.uint8 if bits == 8 else np.uint16
    tifffile.imwrite(str(tif), _pixels(40, 48, dtype=dt), photometric="rgb", metadata=None)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out)
    assert rc == 0, log[-3000:]
    jxl = out / "DSC_0025 (2).jxl"
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "png")
    assert rc == 0, log[-3000:]
    assert _png_depth(jxl.with_suffix(".png")) == bits, log[-3000:]


@real
def test_25_a_typed_depth_wins(tmp_path):
    src = _folder(tmp_path, "pct", "TIFF8")
    tif = src / "DSC_0025 (3).tif"
    tifffile.imwrite(str(tif), _pixels(40, 48, dtype=np.uint8), photometric="rgb",
                     metadata=None)
    out = src.parent / "JXL"
    assert _encode(tmp_path, src, out)[0] == 0
    jxl = out / "DSC_0025 (3).jxl"
    rc, log = _transcode(tmp_path, jxl, "--force-convert", "--decode", "--mode", "0",
                         "--format", "png", "--bit-depth", "16")
    assert rc == 0, log[-3000:]
    assert _png_depth(jxl.with_suffix(".png")) == 16


# ==================================================== item 11 — A-065, A-109, A-110
def test_a065_the_label_parts_are_compared_only_when_both_carry_them():
    assert tr._recipe_changed("sRGB/b16", "sRGB/b8")
    assert not tr._recipe_changed("sRGB", "sRGB/b8"), "an older label never redoes"
    assert not tr._recipe_changed("sRGB/b8", "sRGB")
    assert tr._recipe_changed("sRGB@long2048/q70", "sRGB@long2048/q80")
    assert not tr._recipe_changed("sRGB@long2048/q70", "sRGB@long2048/q70/upright")
    assert tr._recipe_changed("sRGB@long2048/q70", "AdobeRGB@long2048/q70")
    # A grey master's label matches any colour target; never the size.
    assert not tr._recipe_changed("grey@long2048/q70", "sRGB@long2048/q70", "sRGB")
    assert not tr._recipe_changed("grey/b16", "keep/b16", None)
    assert tr._recipe_changed("grey@long2048/q70", "sRGB@long1024/q70", "sRGB")


@real
def test_a065_a_typed_png_depth_remakes_a_derivative_of_another_depth(tmp_path):
    _tif, jxl = _prophoto_master(tmp_path, "pct")
    common_args = ["--force-convert", "--decode", "--mode", "0", "--format", "png",
                   "--to-srgb", "--sync"]
    rc, log = _transcode(tmp_path, jxl, *common_args, "--bit-depth", "16")
    assert rc == 0, log[-3000:]
    out = jxl.with_suffix(".png")
    assert _png_depth(out) == 16 and _derived_label(tmp_path, out) == ["sRGB/b16"]
    rc, log = _transcode(tmp_path, jxl, *common_args, "--bit-depth", "8")
    assert rc == 0, log[-3000:]
    assert _png_depth(out) == 8, log[-3000:]
    assert _derived_label(tmp_path, out) == ["sRGB/b8"]


def _grey_master(tmp_path, route):
    src = _folder(tmp_path, route, "SCAN")
    tif = src / "scan 0001 (2).tif"
    from _icc_fixtures import grey_toe_icc
    tifffile.imwrite(str(tif), _pixels(48, 64, c=1), photometric="minisblack", metadata=None,
                     iccprofile=grey_toe_icc())
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out)
    assert rc == 0, log[-3000:]
    return out / "scan 0001 (2).jxl"


@real
@pytest.mark.parametrize("route", ["plain", "pct"])
@pytest.mark.parametrize("fmt", ["jpeg", "png"])
def test_a109_a_grey_derivative_is_labelled_grey_keeps_its_profile_and_stays_done(
        tmp_path, route, fmt):
    jxl = _grey_master(tmp_path, route)
    args = ["--force-convert", "--decode", "--mode", "0", "--format", fmt, "--to-srgb",
            "--resize-long", "32", "--sync"]
    rc, log = _transcode(tmp_path, jxl, *args)
    assert rc == 0, log[-3000:]
    out = jxl.with_suffix(".png" if fmt == "png" else ".jpg")
    label = _derived_label(tmp_path, out)
    assert label and label[0].startswith(GREY + "@long32"), label
    desc = _exiftool(tmp_path, out, "-ICC_Profile:ColorSpaceData").get("ColorSpaceData")
    assert desc and "GRAY" in str(desc).upper(), desc
    if fmt == "png":
        names = [n for n, _b in _png_chunks(out)]
        assert "tIME" not in names, names
        assert not [b for n, b in _png_chunks(out) if n == "tEXt" and b.startswith(b"date:")]
    before = out.stat().st_mtime_ns
    rc, log = _transcode(tmp_path, jxl, *args)
    assert rc == 0, log[-3000:]
    assert out.stat().st_mtime_ns == before, "re-derived again | " + log[-3000:]


@real
def test_a110_the_recompressors_grey_derivative_is_labelled_grey_and_stays_done(tmp_path):
    jxl = _grey_master(tmp_path, "pct")
    out = jxl.parent.parent / "sRGB_JXL"
    args = ["--mode", "0", "--distance", "1", "--output-icc", "sRGB"]
    rc, log = _recompress(tmp_path, jxl, out, *args)
    assert rc == 0, log[-3000:]
    new = out / jxl.name
    label = _derived_label(tmp_path, new)
    assert label and label[0].startswith(GREY + "/"), label
    before = new.stat().st_mtime_ns
    rc, log = _recompress(tmp_path, jxl, out, *args)
    assert rc == 0, log[-3000:]
    assert new.stat().st_mtime_ns == before, "re-derived again | " + log[-3000:]
